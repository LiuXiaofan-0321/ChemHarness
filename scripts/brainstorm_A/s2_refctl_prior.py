"""Brainstorm A, step 2: plain stateless prior on the reference-control twins (same questions as the
official *_reference subsets, no reference rows). Same prompt/params as scripts/run_prior.py so the
records are interchangeable. Writes runs/brainstorm_A/prior_refctl__<model>.jsonl
"""
from __future__ import annotations

import argparse
import json

from common import RAWOUT, Client, parse_prior, rxnopt, extract_json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    items = rxnopt.load(("single_refctl", "all_refctl"))
    if args.limit:
        items = items[: args.limit]
    cl = Client()
    jobs = [dict(messages=rxnopt.prior_messages(it), tag="prior", max_tokens=1500, temperature=0.0, seed=0) for it in items]
    res = cl.run(args.model, jobs, label="refctl-prior")
    out = RAWOUT / f"prior_refctl__{args.model.replace(':', '_')}.jsonl"
    nbad = 0
    with open(out, "w") as f:
        for it, r in zip(items, res):
            ys = parse_prior(r.text, it.n)
            best = None
            d = extract_json(r.text) or {}
            try:
                best = int(d.get("best")) - 1
            except (TypeError, ValueError):
                best = None
            nbad += ys is None
            f.write(json.dumps({"id": it.id, "subset": it.subset, "yields": ys, "best": best, "usage": r.usage,
                                "error": r.error, "cached": r.cached}) + "\n")
    print(f"wrote {out}, unparsed {nbad}")
    print("spend:", [r for r in cl.spend() if r[0] == "deepseek"])


if __name__ == "__main__":
    main()
