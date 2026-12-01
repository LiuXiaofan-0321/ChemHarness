"""Learning curve over the number of completed source campaigns k (experience) for held-out campaigns.
For each held-out t and k in K, draw 8 random subsets of k sources; build uniform / LLM axis-wise /
LLM no-axis / hand-rule / oracle priors; run the budgeted search (3 seeds); report steps to >=95% vs k.
Usage: .venv/bin/python -I scripts/brainstorm_B/learning_curve.py --model deepseek-flash --variant named --table SUZUKI
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte_data as H  # noqa: E402
import cast_eval as C  # noqa: E402
from headroom import additive_prior, uniform, oracle_axis_weights, boot  # noqa: E402

K = (1, 2, 3, 5, 8, 11)


def stable_seed(*parts) -> int:
    """Deterministic 31-bit seed from the string form of parts (process-independent, unlike hash())."""
    import hashlib
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest(), 16) % (2 ** 31)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--variant", default="named")
    ap.add_argument("--table", default="SUZUKI")
    ap.add_argument("--draws", type=int, default=8)
    ap.add_argument("--seeds", type=int, default=3)
    args = ap.parse_args()
    cs = H.suzuki_campaigns() if args.table == "SUZUKI" else H.bh_campaigns()
    sim = C.load_llm_sim(args.model, args.variant, args.table)
    res = defaultdict(lambda: defaultdict(dict))   # k -> method -> campaign -> mean steps
    for t in cs:
        others = [s for s in cs if s.id != t.id]
        Phi, _ = H.onehot(t)
        cold = np.mean([C.search_static(t.rel, np.zeros(t.n), Phi, sd)["steps"] for sd in range(args.seeds)])
        res[0]["cold"][t.id] = cold
        for k in K:
            if k > len(others):
                continue
            # v6 fix: hash() of a str is salted per process (PYTHONHASHSEED), so source subsets differed
            # between runs; use a deterministic seed from sha256 instead.
            rng = np.random.default_rng(stable_seed(args.table, t.id, k))
            acc = defaultdict(list)
            for d in range(args.draws if k < len(others) else 1):
                S = [others[i] for i in sorted(rng.choice(len(others), k, replace=False))]
                W = {"uniform": {a: uniform(k) for a in t.axes}, "rule": C.rule_weights(t, S), "oracle": oracle_axis_weights(t, S)}
                gd = C.calibrate_gamma(C.data_struct_scores, S) if k >= 4 else 8.0
                W["data_struct"] = {a: C.power_weights(v, gd) for a, v in C.data_struct_scores(t, S).items()}
                if sim is not None:
                    g = C.calibrate_gamma(lambda tt, SS: C.llm_scores(sim, tt, SS), S) if k >= 3 else 8.0
                    sc = C.llm_scores(sim, t, S)
                    W["llm"] = {a: C.power_weights(sc[a], g) for a in t.axes}
                    m = np.mean([sc[a] for a in t.axes], axis=0)
                    W["llm_noaxis"] = {a: C.power_weights(m, g) for a in t.axes}
                    fn = lambda tt, SS: C.llm_cal_scores(sim, tt, SS, False)
                    gc = C.calibrate_gamma(fn, S) if k >= 4 else 8.0
                    W["llm_cal"] = {a: C.power_weights(v, gc) for a, v in fn(t, S).items()}
                for name, w in W.items():
                    p = additive_prior(t, S, w)
                    acc[name].append(np.mean([C.search_static(t.rel, p, Phi, sd)["steps"] for sd in range(args.seeds)]))
            for name, v in acc.items():
                res[k][name][t.id] = float(np.mean(v))
    out = {}
    print(f"\n### {args.table} learning curve ({args.model}, {args.variant}): steps to >=95% vs number of completed source campaigns k")
    print("| k | cold | uniform | data_struct (learned, no LLM) | llm_noaxis | llm (axis-wise) | llm_cal (experience-calibrated) | rule | oracle |")
    print("|---|---|---|---|---|---|---|---|---|")
    for k in (0,) + K:
        if k not in res:
            continue
        row = {m: boot(list(v.values())) for m, v in res[k].items()}
        out[k] = row
        cells = []
        for m in ("cold", "uniform", "data_struct", "llm_noaxis", "llm", "llm_cal", "rule", "oracle"):
            cells.append(f"{row[m]['mean']:.2f} [{row[m]['lo']:.1f}, {row[m]['hi']:.1f}]" if m in row else "–")
        print(f"| {k} | " + " | ".join(cells) + " |")
    (C.OUT / f"learning_curve__{args.model}__{args.variant}__{args.table}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
