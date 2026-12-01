"""Learned trust in the LLM's structural claims, in a streaming protocol (respects Prop. 1).

Papers arrive in publication-date order. For each paper, all its questions are answered with the arm picked
by a Hedge gate over K experts (e.g. {model-free rule, LLM-structure arm}); only after the paper's questions
are answered are its outcomes revealed (full feedback: the utility of every option), and the gate is
updated with every expert's utility on that paper. Nothing model-generated is stored; the only state is the
gate's cumulative measured utility per expert. Optionally one gate per stratum.

Reads the per-question records written by evaluate.py (every arm is deterministic per question, so the
stream only needs those records) and reports online accuracy/utility of the gated arm against each fixed arm.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rxs import OUT, RAW  # noqa: E402
from chemharness.ledger import Hedge  # noqa: E402
from chemharness.stream import paired_ci, paper_dates  # noqa: E402


def run(recs, arms, stratum_key=None, eta=None):
    dates = paper_dates()
    by_paper = defaultdict(list)
    for r in recs:
        by_paper[r["paper"]].append(r)
    papers = sorted(by_paper, key=lambda p: (dates.get(p, "2025"), p))
    gates = defaultdict(lambda: Hedge(list(range(len(arms)))))
    out = []
    for ep, p in enumerate(papers):
        qs = by_paper[p]
        picks = {}
        for r in qs:
            s = r.get(stratum_key, "all") if stratum_key else "all"
            k = picks.setdefault(s, gates[s].pick())  # one pick per paper per stratum, before anything is revealed
            a = arms[k]
            out.append({**r, "ep": ep, "gate_arm": a, "acc_gate": r[f"acc_{a}"], "u_gate": r[f"u_{a}"]})
        # reveal: update each stratum's gate with the mean utility of each expert on this paper's questions
        for s in picks:
            qs_s = [r for r in qs if (r.get(stratum_key, "all") if stratum_key else "all") == s]
            gates[s].update([float(np.mean([r[f"u_{arms[k]}"] for r in qs_s])) for k in range(len(arms))])
    weights = {s: [float(w) for w in g.weights()] for s, g in gates.items()} if hasattr(Hedge, "weights") else {}
    return out, weights


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", required=True, help="jsonl in runs/rx_structure/")
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--stratum", default=None)
    ap.add_argument("--label", default="")
    args = ap.parse_args()
    recs = [json.loads(l) for l in open(RAW / args.records)]
    recs = [r for r in recs if all(f"acc_{a}" in r for a in args.arms)]
    txt = f"### Streaming trust gate: {args.records}  arms={args.arms}  stratum={args.stratum}  (n={len(recs)})\n\n"
    for strat in (None, args.stratum):
        if strat is None and args.stratum is None and strat is not None:
            continue
        out, _ = run(recs, args.arms, strat)
        tag = "global gate" if strat is None else f"per-{strat} gate"
        txt += f"{tag}: online acc {np.mean([r['acc_gate'] for r in out]):.3f} util {np.mean([r['u_gate'] for r in out]):.3f}; "
        txt += "fixed arms: " + ", ".join(f"{a} {np.mean([r[f'acc_{a}'] for r in out]):.3f}/{np.mean([r[f'u_{a}'] for r in out]):.3f}" for a in args.arms) + "\n"
        for a in args.arms:
            m, (lo, hi), n = paired_ci(out, "acc_gate", f"acc_{a}")
            mu, (lou, hiu), _ = paired_ci(out, "u_gate", f"u_{a}")
            txt += f"  gate - {a}: acc {100*m:+.1f} [{100*lo:+.1f}, {100*hi:+.1f}]  util {100*mu:+.1f} [{100*lou:+.1f}, {100*hiu:+.1f}]\n"
        # share of papers on which each arm was picked, by thirds of the stream
        eps = sorted(set(r["ep"] for r in out)); n3 = max(len(eps) // 3, 1)
        for t in range(3):
            sub = [r for r in out if t * n3 <= r["ep"] < ((t + 1) * n3 if t < 2 else 10**9)]
            share = {a: round(np.mean([r["gate_arm"] == a for r in sub]), 2) for a in args.arms}
            txt += f"  third {t+1}: picked {share}; gate acc {np.mean([r['acc_gate'] for r in sub]):.3f}\n"
        if args.stratum is None:
            break
    print(txt)
    name = f"trust__{args.records.replace('.jsonl', '')}__{'_'.join(args.arms)}{'__' + args.stratum if args.stratum else ''}.md"
    (OUT / name).write_text(txt)


if __name__ == "__main__":
    main()
