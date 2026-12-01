"""Memory-free calls for the baselines (all parallel, no stream dependence).

  refs      benchmark refs-in-prompt answer (cache hit on runs/brainstorm_A/refsprompt__<model>__f1.0.jsonl for GLM)
  rev       same prompt with the candidate list reversed (2-order control; yields mapped back)
  sc        3 samples at temperature 0.7 of the refs-in-prompt prompt (self-consistency control,
            and the E6 "already knew it" probe: >= 2 of 3 samples correct)
  cot       dual-stream stream B: step-by-step text reasoning, then {"best": k, "rationale": ...}
  ctl       stateless prior on the *_reference_control twin (no precedent rows; DSD's prior) for models that have
            no runs/brainstorm_A/prior_refctl__<model>.jsonl; written to runs/baselines/prior_refctl__<model>.jsonl

Generation parameters come from common.gen_params (GLM: the values of the cached GLM runs; frontier reasoning models:
max_tokens 8000 because hidden reasoning counts). API errors are re-tried (common.chat_retry), never scored.

Usage: python run_stateless.py --model glm-4.5-air [--parts refs rev sc cot ctl] [--limit N] [--workers 2]
Writes runs/baselines/stateless__<model>.jsonl (contains benchmark ids; not committed). Several processes may run
different parts for the same model at once: each save merges only the parts this process produced, under a file lock.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os

from common import (MAX_WORKERS, RAW, LLM, bl_spend_usd, chat_retry, choose, cot_messages, extract_json, gen_params,
                    load_stream, parse_cot, parse_yields, refs_messages, reversed_item, run_pool, rxnopt, usage_of)

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="glm-4.5-air")
ap.add_argument("--parts", nargs="+", default=["refs", "rev", "sc", "cot"])
ap.add_argument("--n_sc", type=int, default=3)
ap.add_argument("--workers", type=int, default=2)
ap.add_argument("--limit", type=int, default=0, help="only the first N stream questions")
args = ap.parse_args()
assert args.workers <= MAX_WORKERS

llm = LLM()
S = load_stream()
SP = S[: args.limit] if args.limit else S
print(f"{len(SP)} of {len(S)} stream questions", flush=True)
out_path = RAW / f"stateless__{args.model}.jsonl"
recs = {it.id: {} for it in S}           # only what this process produces
produced: set[str] = set()


def call(kind: str, it, messages, tag: str, temperature=None, seed: int = 0):
    gp = gen_params(args.model, kind)
    if temperature is not None:
        gp["temperature"] = temperature
    return chat_retry(llm, args.model, messages, tag=tag, seed=seed, **gp)


def run(label, fn, items):
    res = run_pool(fn, [(it,) for it in items], workers=args.workers, label=label)
    print(f"  [{label}] {len(res)} calls, cached {sum(r.cached for r in res)}", flush=True)
    return res


def part_refs():
    res = run("refs", lambda it: call("answer", it, refs_messages(it), "bl_refs"), SP)
    for it, r in zip(SP, res):
        ys, best = parse_yields(r.text, it.n)
        recs[it.id]["refs"] = {"yields": ys, "best": best, "choice": choose(ys, best, it.n), "tok": usage_of(r),
                               "cached": r.cached, "error": r.error}
    produced.add("refs")


def part_rev():
    res = run("rev", lambda it: call("answer", it, refs_messages(reversed_item(it)), "bl_rev"), SP)
    for it, r in zip(SP, res):
        ys, best = parse_yields(r.text, it.n)
        ys_o = list(reversed(ys)) if ys is not None else None        # back to the original option order
        best_o = (it.n - 1 - best) if best is not None else None
        recs[it.id]["rev"] = {"yields": ys_o, "best": best_o, "choice": choose(ys_o, best_o, it.n), "tok": usage_of(r),
                              "cached": r.cached, "error": r.error}
    produced.add("rev")


def part_sc():
    jobs = [(it, s) for it in SP for s in range(1, args.n_sc + 1)]
    res = run_pool(lambda it, s: call("answer", it, refs_messages(it), "bl_sc", temperature=0.7, seed=s), jobs,
                   workers=args.workers, label="sc")
    for it in SP:
        recs[it.id]["sc"] = []
    for (it, s), r in zip(jobs, res):
        ys, best = parse_yields(r.text, it.n)
        recs[it.id]["sc"].append({"seed": s, "yields": ys, "best": best, "choice": choose(ys, best, it.n),
                                  "tok": usage_of(r), "cached": r.cached, "error": r.error})
    produced.add("sc")


def part_cot():
    res = run("cot", lambda it: call("cot", it, cot_messages(it), "bl_cot"), SP)
    for it, r in zip(SP, res):
        b, rat = parse_cot(r.text, it.n)
        recs[it.id]["cot"] = {"best": b, "rationale": rat, "tok": usage_of(r), "cached": r.cached, "error": r.error,
                              "len": len(r.text or "")}
    produced.add("cot")


def part_ctl():
    """Control-twin prior (same prompt as brainstorm_A/s6, without precedent rows), for DSD."""
    ctl = {it.id: it for it in rxnopt.load(("single_refctl", "all_refctl"))}
    pairs = [(it, ctl[it.id.replace("_ref", "_ref_control")]) for it in SP if it.id.replace("_ref", "_ref_control") in ctl]
    res = run_pool(lambda it, c: call("answer", c, rxnopt.prior_messages(c), "bl_ctl"), pairs, workers=args.workers,
                   label="ctl")
    p = RAW / f"prior_refctl__{args.model}.jsonl"
    old = {}
    if p.exists():
        old = {json.loads(l)["id"]: l for l in open(p)}
    for (it, c), r in zip(pairs, res):
        ys, best = parse_yields(r.text, c.n)
        old[c.id] = json.dumps({"id": c.id, "subset": c.subset, "yields": ys, "best": best, "usage": r.usage,
                                "error": r.error}) + "\n"
    with open(p, "w") as f:
        f.writelines(old.values())
    print("wrote", p, flush=True)


def save():
    """Merge this process's parts into the shared per-model file under an exclusive lock."""
    if not produced:
        return
    with open(str(out_path) + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        cur = {it.id: {"id": it.id, "subset": it.subset, "paper": it.doi, "pos": t, "n": it.n} for t, it in enumerate(S)}
        if out_path.exists():
            for line in open(out_path):
                r = json.loads(line)
                if r["id"] in cur:
                    cur[r["id"]].update(r)
        for iid, d in recs.items():
            cur[iid].update({k: v for k, v in d.items() if k in produced})
        tmp = str(out_path) + ".tmp"
        with open(tmp, "w") as f:
            for it in S:
                f.write(json.dumps(cur[it.id], ensure_ascii=False) + "\n")
        os.replace(tmp, out_path)
        fcntl.flock(lk, fcntl.LOCK_UN)
    print("wrote", out_path, flush=True)


for part in args.parts:
    globals()["part_" + part]()
    save()
print("bl_* spend:", json.dumps(bl_spend_usd(), indent=1), flush=True)
