"""Stochastic self-consistency samples (T=0.7, E6 NL prompt, seeds 100.. so E6 cached samples are reused)
and the no-LLM null baseline.

Usage: python scripts/scibench_harness/run_baselines.py --model glm-4.7 --samples 6
Writes runs/raw/scibench_harness/<model>/sc.jsonl
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sbh import MAX_WORKERS, RAW, parse_nl_answer, parse_number, prompt_units, stream_keys, usage_of, user_msg, write_jsonl  # noqa: E402
from prompts import DUAL_NL_SYS as NL_SYS  # noqa: E402  (identical to E6 NL_SYS)

from chemharness.llm import LLM  # noqa: E402


def null_baseline(text: str) -> float | None:
    """No LLM structure: the last number that appears in the problem text (what is left of the pipeline when the
    model supplies no structure is a parser and a unit system; a parser alone cannot know which equation applies)."""
    t = text.replace("$", " ").replace("\\mathrm", " ").replace("~", " ")
    nums = re.findall(r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?:\s*\\times\s*10\^\{?-?\d+\}?)?", t)
    for n in reversed(nums):
        v = parse_number(n)
        if v is not None:
            return v
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--samples", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=MAX_WORKERS)
    args = ap.parse_args()
    prompts = prompt_units()
    keys = stream_keys()
    if args.limit:
        keys = keys[: args.limit]
    llm = LLM()
    jobs, meta = [], []
    for k in keys:
        msgs = [{"role": "system", "content": NL_SYS}, {"role": "user", "content": user_msg(prompts[k])}]
        for s in range(100, 100 + args.samples):
            jobs.append(dict(messages=msgs, tag="sb_sc", max_tokens=3000, temperature=0.7, seed=s))
            meta.append((k, s))
    t0 = time.time()
    res = llm.batch(args.model, jobs, workers=args.workers,
                    progress=lambda d, n: print(f"  sc {d}/{n} ({time.time()-t0:.0f}s)", flush=True))
    recs = []
    for (k, s), r in zip(meta, res):
        recs.append({"key": k, "seed": s, "error": r.error, "cached": r.cached, "usage": usage_of(r),
                     "pred": parse_nl_answer(r.text) if not r.error else None})
    write_jsonl(RAW / args.model.replace(":", "_") / "sc.jsonl", recs)
    print(f"done {len(recs)} api_errors={sum(1 for r in recs if r['error'])} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
