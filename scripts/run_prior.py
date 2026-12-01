"""Elicit the stateless prior (per-option yield estimates) from one model on RxnOptBench.

Usage: python scripts/run_prior.py --model deepseek-flash [--subsets single all] [--seed 0]
Writes runs/priors/<model>__s<seed>.jsonl with one record per item.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chemharness.llm import LLM, extract_json  # noqa: E402
from chemharness import rxnopt  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "runs" / "priors"


def parse(text: str, n: int):
    d = extract_json(text)
    if not d or not isinstance(d.get("yields"), list) or len(d["yields"]) != n:
        return None, None
    try:
        ys = [max(0.0, min(100.0, float(v))) for v in d["yields"]]
    except (TypeError, ValueError):
        return None, None
    best = d.get("best")
    try:
        best = int(best) - 1
    except (TypeError, ValueError):
        best = None
    if best is not None and not (0 <= best < n):
        best = None
    return ys, best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--subsets", nargs="+", default=["single", "all"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--refs", action="store_true", help="show same-table reference entries in the prompt")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=0)
    args = ap.parse_args()

    items = rxnopt.load(tuple(args.subsets))
    if args.limit:
        items = items[: args.limit]
    llm = LLM()
    thinking = ":" in args.model and not args.model.endswith(":nothink")
    jobs = [dict(messages=rxnopt.prior_messages(it, with_refs=args.refs), tag="prior",
                 max_tokens=(16000 if thinking else 1500), temperature=(None if thinking else 0.0),
                 seed=args.seed) for it in items]
    t0 = time.time()
    res = llm.batch(args.model, jobs, workers=args.workers or None,
                    progress=lambda d, n: print(f"  {d}/{n} ({time.time()-t0:.0f}s)", flush=True))
    OUT.mkdir(parents=True, exist_ok=True)
    tag = args.model.replace(":", "_") + ("__refs" if args.refs else "") + f"__s{args.seed}"
    nbad = nerr = 0
    cost = 0.0
    with open(OUT / f"{tag}.jsonl", "w") as f:
        for it, r in zip(items, res):
            ys, best = parse(r.text, it.n)
            nbad += ys is None
            nerr += bool(r.error)
            cost += r.cost_usd or 0.0
            f.write(json.dumps({"id": it.id, "subset": it.subset, "yields": ys, "best": best,
                                "model_reported": r.model_reported, "usage": r.usage,
                                "error": r.error, "cached": r.cached}) + "\n")
    print(f"{args.model}: {len(items)} items, unparsed {nbad}, errors {nerr}, est. cost ${cost:.2f}, "
          f"{time.time()-t0:.0f}s -> {OUT / (tag + '.jsonl')}")


if __name__ == "__main__":
    main()
