"""Memory-free calls for the baselines (all parallel, no stream dependence).

  refs      benchmark refs-in-prompt answer (cache hit on runs/brainstorm_A/refsprompt__<model>__f1.0.jsonl)
  rev       same prompt with the candidate list reversed (2-order control; yields mapped back)
  sc        3 samples at temperature 0.7 of the refs-in-prompt prompt (self-consistency control,
            and the E6 "already knew it" probe: >= 2 of 3 samples correct)
  cot       dual-stream stream B: step-by-step text reasoning, then {"best": k, "rationale": ...}

Usage: python run_stateless.py --model glm-4.5-air [--parts refs rev sc cot] [--workers 4]
Writes runs/baselines/stateless__<model>.jsonl (contains benchmark ids; not committed).
"""
from __future__ import annotations

import argparse
import json
import time

from common import (MAX_WORKERS, RAW, LLM, bl_spend_usd, choose, cot_messages, load_stream, parse_cot, parse_yields,
                    refs_messages, reversed_item, rxnopt, usage_of)

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="glm-4.5-air")
ap.add_argument("--parts", nargs="+", default=["refs", "rev", "sc", "cot"])
ap.add_argument("--n_sc", type=int, default=3)
ap.add_argument("--workers", type=int, default=MAX_WORKERS)
ap.add_argument("--limit", type=int, default=0, help="rev/sc/cot only for the first N stream questions (refs always all)")
args = ap.parse_args()
assert args.workers <= MAX_WORKERS

llm = LLM()
S = load_stream()
print(f"{len(S)} questions in the stream")
out_path = RAW / f"stateless__{args.model}.jsonl"
SP = S[: args.limit] if args.limit else S  # prefix for the paid parts
recs = {it.id: {"id": it.id, "subset": it.subset, "paper": it.doi, "pos": t, "n": it.n} for t, it in enumerate(S)}
if out_path.exists():
    for line in open(out_path):
        r = json.loads(line)
        if r["id"] in recs:
            recs[r["id"]].update(r)


def run(label, jobs, tag):
    t0 = time.time()
    res = llm.batch(args.model, [{**j, "tag": tag} for j in jobs], workers=args.workers,
                    progress=lambda d, n: print(f"  [{label}] {d}/{n} ({time.time() - t0:.0f}s)", flush=True))
    nerr = sum(1 for r in res if r.error)
    ncached = sum(1 for r in res if r.cached)
    print(f"  [{label}] {len(res)} calls, cached {ncached}, errors {nerr}", flush=True)
    if nerr:
        print("  first error:", next(r.error for r in res if r.error))
    return res


def part_refs():
    res = run("refs", [dict(messages=refs_messages(it), max_tokens=1500, temperature=0.0, seed=0) for it in S], "bl_refs")
    for it, r in zip(S, res):
        ys, best = parse_yields(r.text, it.n)
        recs[it.id]["refs"] = {"yields": ys, "best": best, "choice": choose(ys, best, it.n), "tok": usage_of(r),
                               "cached": r.cached, "error": r.error}

def part_rev():
    RV = [reversed_item(it) for it in SP]
    res = run("rev", [dict(messages=refs_messages(it), max_tokens=1500, temperature=0.0, seed=0) for it in RV], "bl_rev")
    for it, r in zip(SP, res):
        ys, best = parse_yields(r.text, it.n)
        # map back to the original option order
        ys_o = list(reversed(ys)) if ys is not None else None
        best_o = (it.n - 1 - best) if best is not None else None
        recs[it.id]["rev"] = {"yields": ys_o, "best": best_o, "choice": choose(ys_o, best_o, it.n), "tok": usage_of(r),
                              "cached": r.cached, "error": r.error}

def part_sc():
    jobs, idx = [], []
    for it in SP:
        for s in range(1, args.n_sc + 1):
            jobs.append(dict(messages=refs_messages(it), max_tokens=1500, temperature=0.7, seed=s))
            idx.append((it, s))
    res = run("sc", jobs, "bl_sc")
    for it in SP:
        recs[it.id]["sc"] = []
    for (it, s), r in zip(idx, res):
        ys, best = parse_yields(r.text, it.n)
        recs[it.id]["sc"].append({"seed": s, "yields": ys, "best": best, "choice": choose(ys, best, it.n),
                                  "tok": usage_of(r), "cached": r.cached, "error": r.error})

def part_cot():
    res = run("cot", [dict(messages=cot_messages(it), max_tokens=1500, temperature=0.0, seed=0) for it in SP], "bl_cot")
    for it, r in zip(SP, res):
        b, rat = parse_cot(r.text, it.n)
        recs[it.id]["cot"] = {"best": b, "rationale": rat, "tok": usage_of(r), "cached": r.cached, "error": r.error,
                              "len": len(r.text or "")}

def save():
    with open(out_path, "w") as f:
        for it in S:
            f.write(json.dumps(recs[it.id], ensure_ascii=False) + "\n")
    print("wrote", out_path, flush=True)


for part in args.parts:
    globals()["part_" + part]()
    save()
print("bl_* spend:", json.dumps(bl_spend_usd(), indent=1))
