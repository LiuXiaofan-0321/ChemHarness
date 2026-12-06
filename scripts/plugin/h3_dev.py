"""H3' design study on the DEVELOPMENT papers only (RxnOptBench earliest 30% of papers, 343 questions).

Question: is the LLM's order consistency (same argmax when the options are shown forward and reversed) a usable
test-time signal of when its knowledge should override the plug-in? Every statistic here is computed on dev-split
questions only; test-split questions are filtered out before anything is computed.
Usage: .venv/bin/python -I scripts/plugin/h3_dev.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.special import logsumexp

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze as A  # noqa: E402
import common as C  # noqa: E402


def load_orders(meta, path):
    got = {json.loads(l)["pid"]: json.loads(l) for l in path.read_text().splitlines()}
    out = {}
    for pid, m in meta.items():
        if m["src"] != "rxnopt" or m["arm"] != "A0":
            continue
        lp = np.full(m["n"], np.nan)
        lp[np.asarray(m["perm"])] = got[pid]["lp"]
        lp = lp - logsumexp(lp)
        out.setdefault(m["qid"], {})[m["order"]] = lp
    return out


def main():
    meta, plug = A.load_inputs()
    dev = [r for r in plug if r["src"] == "rxnopt" and r["split"] == "dev"]
    print(f"dev questions: {len(dev)}  (test questions are not loaded)")
    for tag in A.TAGS:
        O = load_orders(meta, C.GPU_OUT / "out" / f"scores__{tag}.jsonl")
        rows = []
        for r in dev:
            f, b = O[r["qid"]]["fwd"], O[r["qid"]]["rev"]
            ans = np.zeros(r["n"], bool)
            ans[r["answer"]] = True
            avg = (f + b) / 2
            avg -= logsumexp(avg)
            tied = np.zeros(r["n"], bool)
            tied[r["tied"]] = True
            pf, pb = np.exp(f), np.exp(b)
            mm = (pf + pb) / 2
            js = 0.5 * (pf * (f - np.log(mm))).sum() + 0.5 * (pb * (b - np.log(mm))).sum()
            rows.append({"agree": int(np.argmax(f) == np.argmax(b)), "js": float(js),
                         "a0": float(ans[np.argmax(avg)]), "P": float((tied & ans).sum() / tied.sum()),
                         "fam": r["fam_k"], "chance": len(r["answer"]) / r["n"], "n": r["n"]})
        a = np.array([x["agree"] for x in rows])
        a0 = np.array([x["a0"] for x in rows])
        P = np.array([x["P"] for x in rows])
        ch = np.array([x["chance"] for x in rows])
        print(f"\n== {tag}: order agreement {a.mean():.2f}")
        for lab, sel in (("agree", a == 1), ("disagree", a == 0)):
            print(f"  {lab:9s} n={sel.sum():3d}  A0 acc {a0[sel].mean():.3f}  P acc {P[sel].mean():.3f}  "
                  f"chance {ch[sel].mean():.3f}  A0-P {100 * (a0[sel] - P[sel]).mean():+.1f}")
        fam = np.array([(x["fam"] or 0) for x in rows])
        print(f"  agreement rate among familiar (k>=4) {a[fam >= 4].mean():.2f}, unfamiliar (k=0) {a[fam == 0].mean():.2f}")
        js = np.array([x["js"] for x in rows])
        q = np.quantile(js, [1 / 3, 2 / 3])
        for lab, sel in (("JS low", js <= q[0]), ("JS mid", (js > q[0]) & (js <= q[1])), ("JS high", js > q[1])):
            print(f"  {lab:8s} n={sel.sum():3d}  A0 acc {a0[sel].mean():.3f}  P acc {P[sel].mean():.3f}")


if __name__ == "__main__":
    main()
