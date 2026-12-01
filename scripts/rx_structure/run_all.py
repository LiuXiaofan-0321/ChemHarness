"""Run the structural prompts (cached) for one model: S on the single_ref fallback strata, D on all_ref and all."""
from __future__ import annotations
import argparse, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rxs import *  # noqa

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True); ap.add_argument("--orders", type=int, nargs="+", default=[0, 1])
ap.add_argument("--roles", nargs="+", default=["S", "D_all_ref", "D_all"]); ap.add_argument("--workers", type=int, default=2)
ap.add_argument("--max_tokens", type=int, default=600)
args = ap.parse_args()

def fallback_items():
    sel = []
    for it in rxnopt.load(("single_ref",)):
        d = compile_with_raw(it)
        if len(d.factors) != 1 or not d.observed: continue
        best = d.observed[int(np.argmax([o.value for o in d.observed]))]
        S = matches(d, best)
        lv = {}
        for j, c in enumerate(d.candidates):
            same = [o.value for o in d.observed if c.distance(o.condition) == 0]
            if same: lv[j] = max(same)
        lvs = sorted(lv.values(), reverse=True)
        mg = (lvs[0] - lvs[1]) if len(lvs) >= 2 else float("inf")
        if not (0 < len(S) < it.n and mg >= 5.0): sel.append(it)
    return sel

for role in args.roles:
    if role == "S":
        items = fallback_items(); r = "S"
    else:
        items = rxnopt.load((role.split("_", 1)[1],)); r = role[0]
    print(f"== {role} {args.model}: {len(items)} questions x {len(args.orders)} orders", flush=True)
    res = run_role(r, args.model, items, orders=tuple(args.orders), workers=args.workers, max_tokens=args.max_tokens, label=f"{role} {args.model}")
    print("  errors:", sum(1 for x in res.values() if x.error), " spend so far:", spend_cny(), flush=True)
