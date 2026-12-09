"""Aggregate the plug-in experiment over the gate's two coordinates (for Figure 5a).

For every RxnOptBench question and each open-weight backbone this recomputes, with the code of
scripts/plugin/analyze.py, the engine margin g = z(1) - z(2), the LLM certainty c = 1 - H(p_LLM) / log n (from the
no-data prompt, as the Logit Gate uses), whether the LLM alone and the engine alone are right, and the weight
lambda = exp(t0 + t1 g + t2 c) that the cross-fitted gate of the question's own fold assigned.
It then bins the questions over (g, c) and writes aggregates only (no benchmark text, no question ids):

    runs/results/plugin/gate_phase.json

The per-question inputs (runs/plugin/prompts.jsonl, plugin_scores.jsonl, gpu_out/) are git-ignored, so the figure
script reads the JSON; rerun this file only where those inputs exist.
Usage: .venv/bin/python -I scripts/figures/gate_phase.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "plugin"))
import analyze as A  # noqa: E402
import common as C  # noqa: E402

OUT = ROOT / "runs" / "results" / "plugin" / "gate_phase.json"
G_EDGES = [0.0, 0.5, 2.25, np.inf]            # engine margin: tie (data do not decide) | moderate (mostly g = 2) | decisive
C_EDGES = [0.0, 0.25, 0.5, 0.75, 1.0 + 1e-9]  # LLM certainty quartile bands


def main():
    meta, plug = A.load_inputs()
    out = {"g_edges": [0.0, 0.5, 2.25, None], "c_edges": [0.0, 0.25, 0.5, 0.75, 1.0], "population": "RxnOptBench, all 1,160",
           "backbones": {}}
    for tag in A.TAGS:
        dist, _ = A.llm_dists(meta, C.GPU_OUT / "out" / f"scores__{tag}.jsonl")
        Q = A.build_questions(plug, dist)
        rx = [q for q in Q if q["src"] == "rxnopt"]
        papers = sorted({q["rec"]["paper"] for q in rx})
        perm = np.random.default_rng(C.SEED).permutation(len(papers))
        pfold = {p: int(perm[i]) % 5 for i, p in enumerate(papers)}
        choice, gates = A.crossfit(rx, "A0", lambda q: pfold[q["rec"]["paper"]])
        folds = sorted(set(pfold.values()))
        gate_of = dict(zip(folds, gates))
        g = np.array([q["feat"]["A0"][0] for q in rx])
        c = np.array([q["feat"]["A0"][1] for q in rx])
        llm = np.array([float(q["ans"][int(np.argmax(q["lp"]["A0"]))]) for q in rx])
        eng = np.array([q["P"] for q in rx])
        fused = np.array([float(q["ans"][choice[q["key"]]]) for q in rx])
        loglam = np.empty(len(rx))
        for i, q in enumerate(rx):
            th = gate_of[pfold[q["rec"]["paper"]]]
            if th[0] == "mix":
                loglam[i] = th[1] + th[2] * g[i] + th[3] * c[i]
            else:
                loglam[i] = np.inf if th[0] == "plug" else -np.inf
        cells = []
        for a in range(len(C_EDGES) - 1):
            for b in range(len(G_EDGES) - 1):
                m = (c >= C_EDGES[a]) & (c < C_EDGES[a + 1]) & (g >= G_EDGES[b]) & (g < G_EDGES[b + 1])
                n = int(m.sum())
                cells.append({"c_bin": a, "g_bin": b, "n": n,
                              "llm": float(llm[m].mean()) if n else None, "engine": float(eng[m].mean()) if n else None,
                              "fused": float(fused[m].mean()) if n else None,
                              "share_lambda_gt1": float((loglam[m] > 0).mean()) if n else None,
                              "g_mean": float(g[m].mean()) if n else None, "c_mean": float(c[m].mean()) if n else None})
        out["backbones"][tag] = {"n": len(rx), "gates_rxnopt_folds": gates, "cells": cells,
                                 "acc": {"llm": float(llm.mean()), "engine": float(eng.mean()), "fused": float(fused.mean())},
                                 "share_g_tie": float((g < 0.5).mean()), "share_lambda_gt1": float((loglam > 0).mean())}
        print(tag, "n", len(rx), "acc", {k: round(v, 3) for k, v in out["backbones"][tag]["acc"].items()},
              "lambda>1 share", round(out["backbones"][tag]["share_lambda_gt1"], 3))
        for a in range(len(C_EDGES) - 1)[::-1]:
            row = [x for x in cells if x["c_bin"] == a]
            print("   c bin", a, " | ".join("n=%3d eng-llm %+5.1f lam>1 %3.0f%%" % (x["n"], 100 * (x["engine"] - x["llm"]) if x["n"] else np.nan,
                                                                                  100 * x["share_lambda_gt1"] if x["n"] else np.nan) for x in row))
    OUT.write_text(json.dumps(out, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
