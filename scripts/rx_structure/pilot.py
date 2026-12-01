"""Pilot: render prompts (dry) or run a small subset for one model/role."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rxs import *  # noqa

ap = argparse.ArgumentParser()
ap.add_argument("--role", default="S"); ap.add_argument("--model", default="glm-4.7"); ap.add_argument("--n", type=int, default=0)
ap.add_argument("--dry", action="store_true"); ap.add_argument("--orders", type=int, nargs="+", default=[0])
args = ap.parse_args()

if args.role == "S":
    items = [it for it in rxnopt.load(("single_ref",))]
    sel = []
    for it in items:
        d = compile_with_raw(it)
        if not d.observed: continue
        best = d.observed[int(np.argmax([o.value for o in d.observed]))]
        if len(matches(d, best)) == 0: sel.append(it)
else:
    items = rxnopt.load(("all_ref",))
    sel = []
    for it in items:
        d = COMP.compile(it, with_precedents=False); sc = centre_scores(d)
        if (sc >= sc.max() - 1e-9).sum() > 1: sel.append(it)
print(len(sel), "selected")
if args.dry:
    it = sel[3]
    if args.role == "S":
        msgs, pc, pt, tl = s_messages(it, compile_with_raw(it), args.orders[0]); print(msgs[1]["content"]); print("pc", pc, "pt", pt)
    else:
        msgs, pc = d_messages(it, args.orders[0]); print(msgs[1]["content"]); print("pc", pc)
    sys.exit()
sel = sel[: args.n] if args.n else sel
res = run_role(args.role, args.model, sel, orders=tuple(args.orders))
ok = 0
for (iid, od), r in res.items():
    it = next(x for x in sel if x.id == iid)
    if args.role == "S":
        d = compile_with_raw(it); msgs, pc, pt, tl = s_messages(it, d, od)
        M = parse_similarity(r.text, it.n, len(tl)); ok += M is not None
    else:
        msgs, pc = d_messages(it, od); ok += parse_design(r.text, it.n, pc) is not None
print("parsed", ok, "of", len(res)); print("spend", spend_cny())
