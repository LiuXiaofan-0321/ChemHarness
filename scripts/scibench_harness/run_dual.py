"""Faithful re-implementation of the ICLR'27 "ChemHarness" dual-stream memory on SciBench chemistry.

Streaming over the fixed prompt order. For each problem:
  * retrieve the top-3 admitted memory entries by TF-IDF cosine over problem text (entries = problem + NL solution);
  * NL stream: chain-of-thought with the retrieved entries as worked examples;
  * program stream: program-of-thought with the same examples; code runs in the sandbox;
  * admission: the two answers agree within 5% -> (problem, NL solution) enters the memory;
  * reported answer: the NL answer (program answer as fallback when NL is unparsable).
With an empty memory the prompts are identical to the E6 direct / PoT prompts, so those calls hit the cache.
Items are processed in windows of `workers` items; items inside a window see the memory as of the window start.

Usage: python scripts/scibench_harness/run_dual.py --model glm-4.7 [--runs 1] [--limit N]
Writes runs/raw/scibench_harness/<model>/dual.jsonl
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sbh import (MAX_WORKERS, mt, RAW, Retriever, extract_code, isclose, parse_nl_answer, parse_number,  # noqa: E402
                 program_answer, prompt_units, run_code, stream_keys, usage_of, user_msg, write_jsonl)
from prompts import DUAL_MEMORY_PREFIX, DUAL_NL_SYS, DUAL_POT_SYS  # noqa: E402

from chemharness.llm import LLM  # noqa: E402


def solve(llm, model, key, p, seed, examples: list[tuple[str, str]]) -> dict:
    base = user_msg(p)
    if examples:
        ex = "\n\n".join(f"Problem: {q}\nSolution: {a}" for q, a in examples)
        umsg = DUAL_MEMORY_PREFIX.format(examples=ex) + base
    else:
        umsg = base
    rec = {"key": key, "seed": seed, "n_retrieved": len(examples), "calls": []}
    r_nl = llm.chat(model, [{"role": "system", "content": DUAL_NL_SYS}, {"role": "user", "content": umsg}],
                    tag="sb_dual_nl", max_tokens=mt(model, 3000), temperature=0.0, seed=seed)
    rec["calls"].append({"stage": "nl", "usage": usage_of(r_nl), "cached": r_nl.cached, "error": r_nl.error})
    r_pot = llm.chat(model, [{"role": "system", "content": DUAL_POT_SYS}, {"role": "user", "content": umsg}],
                     tag="sb_dual_pot", max_tokens=mt(model, 2500), temperature=0.0, seed=seed)
    rec["calls"].append({"stage": "pot", "usage": usage_of(r_pot), "cached": r_pot.cached, "error": r_pot.error})
    nl_pred = parse_nl_answer(r_nl.text) if not r_nl.error else None
    code = extract_code(r_pot.text) if not r_pot.error else None
    pot_pred = None
    if code:
        o = run_code(code)
        last = program_answer(o["stdout"]) if o["ok"] else None
        pot_pred = parse_number(last) if last else None
    rec.update(nl_pred=nl_pred, pot_pred=pot_pred, agree=isclose(nl_pred, pot_pred),
               pred=nl_pred if nl_pred is not None else pot_pred, nl_text=r_nl.text)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=MAX_WORKERS)
    args = ap.parse_args()
    prompts = prompt_units()
    keys = stream_keys()
    if args.limit:
        keys = keys[: args.limit]
    retr = Retriever(prompts)
    llm = LLM()
    out = RAW / args.model.replace(":", "_") / "dual.jsonl"
    recs = []
    t0 = time.time()
    for s in range(args.runs):
        memory: dict[str, str] = {}   # key -> stored NL solution
        i = 0
        while i < len(keys):
            chunk = keys[i:i + args.workers]
            def job(k):
                tops = retr.top(k, list(memory), k=3)
                return solve(llm, args.model, k, prompts[k], s, [(prompts[c]["text"].strip(), memory[c]) for c, _ in tops])
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                rs = list(pool.map(job, chunk))
            for r in rs:
                r["nl_text"] = r["nl_text"][-3000:]
                recs.append(r)
                if r["agree"] and r["nl_pred"] is not None:
                    memory[r["key"]] = r["nl_text"]
            i += len(chunk)
            if i % 30 < args.workers:
                print(f"  run {s}: {i}/{len(keys)} mem={len(memory)} ({time.time()-t0:.0f}s)", flush=True)
                write_jsonl(out, recs)
    for r in recs:
        r.pop("nl_text", None)
    write_jsonl(out, recs)
    print(f"done {len(recs)} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
