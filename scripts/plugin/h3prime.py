"""H3' (research/prereg/plugin_h3prime_prereg.md): rule U5 vs the plug-in alone on the RxnOptBench test-split papers.

U5: if the five API LLMs, answering without the rows (cached outputs), all choose the same single option, answer it;
otherwise answer the plug-in's choice (expected accuracy over exact ties of P(best)). Run once.
Outputs (aggregates only): runs/results/plugin/h3prime.{json,md}.
Usage: .venv/bin/python -I scripts/plugin/h3prime.py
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
import h3_dev2 as D  # noqa: E402

SEED, NB = 20261208, 4000


def boot(d, papers, rng):
    up = np.unique(papers)
    idx = {u: np.flatnonzero(papers == u) for u in up}
    bs = np.array([d[np.concatenate([idx[u] for u in rng.choice(up, len(up))])].mean() for _ in range(NB)])
    return {"est": float(d.mean()), "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)),
            "p": float(min(1, 2 * min((bs <= 0).mean(), (bs >= 0).mean()))), "n": int(len(d))}


def main():
    meta, plug = A.load_inputs()
    rx = [r for r in plug if r["src"] == "rxnopt"]
    V = D.api_votes({r["qid"] for r in rx})
    a0, a1 = {}, {}
    for tag in A.TAGS:
        dist, _ = A.llm_dists(meta, C.GPU_OUT / "out" / f"scores__{tag}.jsonl")
        a0[tag] = {k[1]: int(np.argmax(v["A0"])) for k, v in dist.items() if k[0] == "rxnopt"}
        a1[tag] = {k[1]: int(np.argmax(v["A1"])) for k, v in dist.items() if k[0] == "rxnopt"}
    rows = []
    for r in rx:
        ans = np.zeros(r["n"], bool)
        ans[r["answer"]] = True
        tied = np.zeros(r["n"], bool)
        tied[r["tied"]] = True
        pacc = float((tied & ans).sum() / tied.sum())
        tops = [set(np.flatnonzero(row > 0)) for row in V[r["qid"]]]
        unan = all(len(t) == 1 for t in tops) and len(set.union(*tops)) == 1
        o = next(iter(tops[0])) if unan else None
        x = {"paper": r["paper"], "split": r["split"], "fam": r["fam_k"], "P": pacc,
             "U5": float(ans[o]) if unan else pacc, "switch": int(unan)}
        for tag in A.TAGS:
            u6 = unan and a0[tag][r["qid"]] == o
            x[f"U6|{tag}"] = float(ans[o]) if u6 else pacc
            x[f"A1|{tag}"] = float(ans[a1[tag][r["qid"]]])
        rows.append(x)
    rng = np.random.default_rng(SEED)

    def V_(sel, k):
        return np.array([x[k] for x in sel])

    test = [x for x in rows if x["split"] == "test"]
    pp = np.array([x["paper"] for x in test])
    prim = boot(V_(test, "U5") - V_(test, "P"), pp, rng)
    res = {"primary": {"H3prime U5 - P (test papers)": prim, "holds": bool(prim["est"] > 0 and prim["p"] < 0.05)},
           "acc_test": {"P": float(V_(test, "P").mean()), "U5": float(V_(test, "U5").mean())},
           "secondary": {}}
    S = res["secondary"]
    S["U5 - P (all 1,160)"] = boot(V_(rows, "U5") - V_(rows, "P"), np.array([x["paper"] for x in rows]), rng)
    for lab, cond in (("familiar", lambda x: (x["fam"] or 0) >= 4), ("unfamiliar", lambda x: x["fam"] == 0)):
        sel = [x for x in test if cond(x)]
        S[f"U5 - P (test, {lab})"] = boot(V_(sel, "U5") - V_(sel, "P"), np.array([x["paper"] for x in sel]), rng)
    sw = [x for x in test if x["switch"]]
    S["switch share (test)"] = len(sw) / len(test)
    S["accuracy on switched questions (test): U5 / P"] = [float(V_(sw, "U5").mean()), float(V_(sw, "P").mean())]
    for tag in A.TAGS:
        S[f"U6|{tag} - P (test)"] = boot(V_(test, f"U6|{tag}") - V_(test, "P"), pp, rng)
        S[f"U5 - A1|{tag} (test)"] = boot(V_(test, "U5") - V_(test, f"A1|{tag}"), pp, rng)
    C.RES.mkdir(parents=True, exist_ok=True)
    (C.RES / "h3prime.json").write_text(json.dumps(res, indent=1))

    def f(e):
        return f"{100 * e['est']:+.1f} [{100 * e['lo']:+.1f}, {100 * e['hi']:+.1f}] (p {e['p']:.3f}, n {e['n']})"

    L = ["# H3': LLM consensus on top of the plug-in (pre-registered, run once)", "",
         "Pre-registration: `research/prereg/plugin_h3prime_prereg.md`. Points [95% paper-clustered bootstrap CI].", "",
         f"**Primary (817 test-split questions): U5 - P = {f(prim)} -> {'holds' if res['primary']['holds'] else 'not established'}.**",
         f"Accuracy: P {100 * res['acc_test']['P']:.1f}%, U5 {100 * res['acc_test']['U5']:.1f}%.", "", "Secondary:"]
    for k, v in S.items():
        L.append(f"- {k}: " + (f(v) if isinstance(v, dict) else (f"{100 * v:.1f}%" if isinstance(v, float)
                                                                 else " / ".join(f"{100 * x:.1f}%" for x in v))))
    (C.RES / "h3prime.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
