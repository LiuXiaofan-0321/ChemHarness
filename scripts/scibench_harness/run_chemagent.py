"""ChemAgent-style self-updating memory (ICLR'25) on SciBench chemistry, compact faithful version.

Three memories, all written by the model and admitted by the model's own judgement:
  planning memory  : (problem -> plan) of past problems whose solution the model graded >= 8/10;
  execution memory : (problem -> solution text) of the same problems;
  knowledge memory : one-line "lessons" the grader appends when it marks a solution (<8) as flawed.
Per problem (3 calls): plan (with top-2 retrieved plans) -> solve following the plan (with top-2 retrieved
solutions and all knowledge lines) -> self-grade (SCORE 0-10). Admission threshold 8, no gold involved.
Streaming order as in the other memory arms; items in a window of `workers` see the memory at window start.

Usage: python scripts/scibench_harness/run_chemagent.py --model glm-4.7 [--runs 1] [--limit N]
Writes runs/raw/scibench_harness/<model>/chemagent.jsonl
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sbh import (MAX_WORKERS, mt, RAW, Retriever, dev_prompts, load_dev, parse_nl_answer, prompt_units,  # noqa: E402
                 stream_keys, usage_of, user_msg, write_jsonl)
from prompts import CA_EVAL_SYS, CA_PLAN_MEMORY, CA_PLAN_SYS, CA_SOLVE_MEMORY, CA_SOLVE_SYS  # noqa: E402

from chemharness.llm import LLM  # noqa: E402

THRESH = 8


def solve(llm, model, key, p, seed, plans: list[tuple[str, str]], sols: list[tuple[str, str]], knowledge: list[str]) -> dict:
    base = user_msg(p)
    rec = {"key": key, "seed": seed, "n_plans": len(plans), "n_sols": len(sols), "n_knowledge": len(knowledge), "calls": []}
    pm = CA_PLAN_MEMORY.format(examples="\n\n".join(f"Problem: {q}\nPlan:\n{a}" for q, a in plans)) if plans else ""
    r1 = llm.chat(model, [{"role": "system", "content": CA_PLAN_SYS}, {"role": "user", "content": pm + "Problem: " + base}],
                  tag="sb_ca_plan", max_tokens=mt(model, 600), temperature=0.0, seed=seed)
    rec["calls"].append({"stage": "plan", "usage": usage_of(r1), "cached": r1.cached, "error": r1.error})
    plan = r1.text if not r1.error else ""
    mem = ""
    if sols or knowledge:
        ex = "\n\n".join(f"Problem: {q}\nSolution: {a}" for q, a in sols)
        if knowledge:
            ex += "\n\nLessons learned:\n" + "\n".join(f"- {k}" for k in knowledge[-12:])
        mem = CA_SOLVE_MEMORY.format(examples=ex)
    r2 = llm.chat(model, [{"role": "system", "content": CA_SOLVE_SYS},
                          {"role": "user", "content": mem + "Problem: " + base + "\n\nPlan:\n" + plan}],
                  tag="sb_ca_solve", max_tokens=mt(model, 3000), temperature=0.0, seed=seed)
    rec["calls"].append({"stage": "solve", "usage": usage_of(r2), "cached": r2.cached, "error": r2.error})
    sol = r2.text if not r2.error else ""
    r3 = llm.chat(model, [{"role": "system", "content": CA_EVAL_SYS},
                          {"role": "user", "content": "Problem: " + base + "\n\nSolution:\n" + sol[-6000:]}],
                  tag="sb_ca_eval", max_tokens=mt(model, 200), temperature=0.0, seed=seed)
    rec["calls"].append({"stage": "eval", "usage": usage_of(r3), "cached": r3.cached, "error": r3.error})
    m = re.search(r"SCORE\s*[:：]\s*(\d+(?:\.\d+)?)", r3.text or "", flags=re.I)
    sc = float(m.group(1)) if m else None
    just = (r3.text or "").split("\n", 1)[1].strip()[:200] if "\n" in (r3.text or "") else ""
    rec.update(pred=parse_nl_answer(sol), score=sc, admitted=bool(sc is not None and sc >= THRESH),
               plan=plan[-1500:], sol=sol[-3000:], lesson=just)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=MAX_WORKERS)
    ap.add_argument("--seeds", type=int, nargs="*", default=None,
                    help="explicit run seeds (default range(runs)); with --seeds the output file gets a _s<seed> suffix so that "
                         "runs can be produced in parallel processes; the analysis merges chemagent*.jsonl files")
    ap.add_argument("--seed-dev", action="store_true",
                    help="initialise the library from the 43 SciBench dev items (model-written plan + the dataset's worked "
                         "solution), as the ChemAgent paper builds its initial library from the development set")
    args = ap.parse_args()
    prompts = prompt_units()
    keys = stream_keys()
    if args.limit:
        keys = keys[: args.limit]
    dev = {it.key: it for it in load_dev()} if args.seed_dev else {}
    if dev:
        prompts = {**prompts, **dev_prompts()}
    retr = Retriever(prompts)
    llm = LLM()
    base = "chemagent_devlib" if args.seed_dev else "chemagent"
    seeds = list(range(args.runs)) if args.seeds is None else args.seeds
    out = RAW / args.model.replace(":", "_") / (f"{base}.jsonl" if args.seeds is None else f"{base}_s{'_'.join(map(str, seeds))}.jsonl")
    recs = []
    t0 = time.time()
    for s in seeds:
        plans: dict[str, str] = {}
        sols: dict[str, str] = {}
        knowledge: list[str] = []
        if dev:   # initial library: one plan call per dev item (no memory), solution = the dataset's worked solution
            def dev_plan(k):
                r = llm.chat(args.model, [{"role": "system", "content": CA_PLAN_SYS}, {"role": "user", "content": "Problem: " + user_msg(prompts[k])}],
                             tag="sb_ca_plan", max_tokens=mt(args.model, 600), temperature=0.0, seed=s)
                return k, (r.text if not r.error else "")
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                for k, pl in pool.map(dev_plan, list(dev)):
                    if pl:
                        plans[k] = pl[-1500:]
                        sols[k] = (dev[k].solution or "")[-3000:]
            print(f"  run {s}: dev library {len(plans)} plans/solutions ({time.time()-t0:.0f}s)", flush=True)
        i = 0
        while i < len(keys):
            chunk = keys[i:i + args.workers]
            def job(k):
                tops = retr.top(k, list(plans), k=2)
                return solve(llm, args.model, k, prompts[k], s,
                             [(prompts[c]["text"].strip(), plans[c]) for c, _ in tops],
                             [(prompts[c]["text"].strip(), sols[c]) for c, _ in tops], list(knowledge))
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                rs = list(pool.map(job, chunk))
            for r in rs:
                recs.append(r)
                if r["admitted"] and r["pred"] is not None:
                    plans[r["key"]] = r["plan"]
                    sols[r["key"]] = r["sol"]
                elif r["score"] is not None and r["lesson"]:
                    knowledge.append(r["lesson"])
            i += len(chunk)
            if i % 30 < args.workers:
                print(f"  run {s}: {i}/{len(keys)} mem={len(plans)} lessons={len(knowledge)} ({time.time()-t0:.0f}s)", flush=True)
                write_jsonl(out, recs)
    for r in recs:
        r.pop("plan", None); r.pop("sol", None)
    write_jsonl(out, recs)
    print(f"done {len(recs)} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
