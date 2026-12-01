"""E3-A: Δ-Ledger on the task-stream protocol (online write stream, frozen held-out test).

For each backbone prior, feature set, split (rotating held-out transformation classes), paper
order (date + 2 shuffles) and feedback mode (full table / bandit), run chemharness.stream.run_stream
and store per-question records in runs/stream/<model>/<featset>__<feedback>__split<k>__<order>.json.
No API calls (priors are cached files).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from chemharness import rxnopt, stream  # noqa: E402
from e2_crossfit import cache_features, get_feature_sets  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs" / "stream"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True, help="prior tags, e.g. deepseek-flash__s0")
    ap.add_argument("--featsets", nargs="+", default=["chem", "text", "none"])
    ap.add_argument("--splits", nargs="+", type=int, default=[0, 1, 2])
    ap.add_argument("--orders", nargs="+", default=["date", "shuffle0", "shuffle1"])
    ap.add_argument("--feedback", nargs="+", default=["full", "bandit"])
    args = ap.parse_args()

    items = rxnopt.load(("single", "all"))
    sets, ctx_fn = get_feature_sets()
    fcache = {fs: cache_features(items, sets[fs]) for fs in args.featsets}
    splits = stream.make_splits(items)
    for m in args.models:
        prior = stream.load_prior(m)
        (OUT / m).mkdir(parents=True, exist_ok=True)
        for fs in args.featsets:
            ff = fcache[fs]
            for fb in args.feedback:
                for k in args.splits:
                    for order in args.orders:
                        res = stream.run_stream(items, prior, lambda it, j: ff[(it.id, j)], ctx_fn, splits[k],
                                                order=order, feedback=fb, seed=k)
                        (OUT / m / f"{fs}__{fb}__split{k}__{order}.json").write_text(json.dumps(res))
                        on = res["online"]
                        msg = (f"{m:24s} {fs:6s} {fb:6s} split{k} {order:8s} online Δacc="
                               f"{np.mean([r['acc'] - r['acc_prior'] for r in on]):+.3f} ")
                        for h in ("near", "far"):
                            d, ci, n = stream.paired_ci(res[h], "acc_gate", "acc@0.0")
                            msg += f"{h} Δacc(gate)={d:+.3f}[{ci[0]:+.3f},{ci[1]:+.3f}] n={n} "
                        print(msg + f"κ*={res['final_kappa']}", flush=True)


if __name__ == "__main__":
    main()
