"""H3' design study, part 2, on the DEVELOPMENT papers only: does agreement among LLMs answering WITHOUT data
(a label-free, test-time signal) identify questions where LLM knowledge beats the plug-in?

LLM no-data choices: the five API backbones of the earlier runs (cached outputs only; no new calls) and the open
backbone's A0. Test-split questions are filtered out before anything is computed.
Usage: .venv/bin/python -I scripts/plugin/h3_dev2.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (HERE, ROOT, ROOT / "scripts", ROOT / "scripts" / "brainstorm_A", ROOT / "scripts" / "arcgp"):
    sys.path.insert(0, str(p))

import analyze as A  # noqa: E402
import common as C  # noqa: E402

API5 = ("deepseek-flash", "glm-4.5-air", "glm-4.7", "gpt-6.2-sol", "gpt-6-luna")


def api_votes(dev_ids: set) -> dict:
    """qid -> (5, n) array: each API backbone's no-data choice as a distribution (ties split)."""
    from chemharness import rxnopt
    from chemharness.ledger import prior_relative
    import importlib.util
    spec = importlib.util.spec_from_file_location("arc_static", ROOT / "scripts" / "arcgp" / "static.py")
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    items = [it for it in rxnopt.load(("single_ref", "all_ref")) if it.id in dev_ids]
    mine = sys.modules["common"]                     # static.load_backbone imports brainstorm_A's `common`
    spec_b = importlib.util.spec_from_file_location("common", ROOT / "scripts" / "brainstorm_A" / "common.py")
    sys.modules["common"] = importlib.util.module_from_spec(spec_b)
    spec_b.loader.exec_module(sys.modules["common"])
    V = {}
    for k, m in enumerate(API5):
        for it, ys, _ in S.load_backbone(m, items):
            p = prior_relative(ys, it.n) if ys is not None else np.full(it.n, 0.5)
            top = (p >= p.max() - 1e-9).astype(float)
            V.setdefault(it.id, np.zeros((len(API5), it.n)))[k] = top / top.sum()
    sys.modules["common"] = mine
    return V


def main():
    meta, plug = A.load_inputs()
    dev = [r for r in plug if r["src"] == "rxnopt" and r["split"] == "dev"]
    V = api_votes({r["qid"] for r in dev})
    print(f"dev questions: {len(dev)}; with all five API no-data answers: {sum(r['qid'] in V for r in dev)}")
    rows = []
    for r in dev:
        if r["qid"] not in V:
            continue
        ans = np.zeros(r["n"], bool)
        ans[r["answer"]] = True
        v = V[r["qid"]].mean(0)
        top = v >= v.max() - 1e-9
        tied = np.zeros(r["n"], bool)
        tied[r["tied"]] = True
        rows.append({"share": float(v.max()), "vote_acc": float((top & ans).sum() / top.sum()),
                     "P": float((tied & ans).sum() / tied.sum()), "ptop": bool(top[tied].any()),
                     "chance": len(r["answer"]) / r["n"]})
    s = np.array([x["share"] for x in rows])
    va = np.array([x["vote_acc"] for x in rows])
    P = np.array([x["P"] for x in rows])
    ch = np.array([x["chance"] for x in rows])
    pt = np.array([x["ptop"] for x in rows])
    print("share of the plurality no-data option among the 5 API LLMs:")
    for lo, hi in ((0, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.01)):
        sel = (s >= lo) & (s < hi)
        if sel.any():
            print(f"  share [{lo:.1f},{hi:.1f})  n={sel.sum():3d}  plurality acc {va[sel].mean():.3f}  P acc "
                  f"{P[sel].mean():.3f}  chance {ch[sel].mean():.3f}  plurality-P {100 * (va[sel] - P[sel]).mean():+.1f}"
                  f"  P's choice = plurality {pt[sel].mean():.2f}")


if __name__ == "__main__":
    main()
