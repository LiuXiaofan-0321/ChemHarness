"""Write runs/priors/<model>__shuf__s<seed>.jsonl from cached shuffled-order calls (same prompts as
scripts/run_prior.py --shuffle; cache hits only, so no API cost), plus an order-averaged prior
<model>__avg2__s0.jsonl = mean of the original-order and shuffled-order yield estimates.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
from chemharness import rxnopt, stream  # noqa: E402
from chemharness.llm import LLM  # noqa: E402

sys.path.insert(0, str(C.ROOT / "scripts"))
from run_prior import parse  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    items = C.load_items()
    llm = LLM()
    jobs, perms = [], {}
    for it in items:
        rng = np.random.default_rng(int(hashlib.sha256(f"{it.id}|{args.seed}".encode()).hexdigest()[:8], 16))
        perm = [int(k) for k in rng.permutation(it.n)]
        perms[it.id] = perm
        it2 = copy.copy(it)
        it2.options = [it.options[k] for k in perm]
        jobs.append(dict(messages=rxnopt.prior_messages(it2), tag="prior", max_tokens=1500, temperature=0.0, seed=args.seed))
    res = llm.batch(args.model, jobs)
    miss = sum(not r.cached for r in res)
    cost = sum(r.cost_usd or 0.0 for r in res if not r.cached)
    print(f"cache misses {miss}, new cost ${cost:.3f}")
    tag = args.model.replace(":", "_")
    base = stream.load_prior(f"{tag}__s0")
    out_shuf = stream.PRIORS / f"{tag}__shuf__s{args.seed}.jsonl"
    out_avg = stream.PRIORS / f"{tag}__avg2__s0.jsonl"
    nbad = 0
    with open(out_shuf, "w") as f, open(out_avg, "w") as g:
        for it, r in zip(items, res):
            ys, best = parse(r.text, it.n)
            if ys is not None:
                perm = perms[it.id]
                orig = [0.0] * it.n
                for i, k in enumerate(perm):
                    orig[k] = ys[i]
                ys = orig
                best = perm[best] if best is not None else None
            else:
                nbad += 1
            f.write(json.dumps({"id": it.id, "subset": it.subset, "yields": ys, "best": best, "perm": perms[it.id],
                                "model_reported": r.model_reported, "error": r.error, "cached": r.cached}) + "\n")
            b = base.get(it.id)
            if ys is not None and b is not None:
                avg = [(a + c) / 2 for a, c in zip(ys, b)]
            else:
                avg = ys if ys is not None else b
            g.write(json.dumps({"id": it.id, "subset": it.subset, "yields": avg, "best": None}) + "\n")
    print(f"unparsed {nbad}; wrote {out_shuf} and {out_avg}")


if __name__ == "__main__":
    main()
