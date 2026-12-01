"""Why does the packaged harness give different Suzuki loco numbers from brainstorm B (rule 3.50 / uniform 10.50 in
REPORT.md, quoted in chemharness/structure.py)? Swap one component at a time (Suzuki, loco, 10 seeds):
  A  packaged harness: AttributeRouting (non-matching weight eps=0.02) + SequentialPlanner (start_after=3, uncentred ridge)
  B  same prior, SequentialPlanner(start_after=2)
  C  same prior, brainstorm-B search (headroom.search: centred kernel ridge from 2 measurements)
  D  prior with non-matching weight 0 (cast_eval mask_weights), brainstorm-B search  (= brainstorm-B protocol)
Shift test: the packaged harness run with run_experiment returning rel - c (c = 0, 0.5, 1; steps still counted on rel)
for rule and uniform on SUZUKI and AMIDE; a correction that is invariant to a constant offset would give identical steps.
Writes runs/results/hte3/repro_check.json.  Usage: .venv/bin/python -I scripts/hte3/repro_check.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "brainstorm_B"))
import hte3_data as D  # noqa: E402
from eval_harness import OUT, boot, summ  # noqa: E402
import headroom as HR  # noqa: E402
import hte_data as HB  # noqa: E402
from chemharness.acquire import SequentialPlanner  # noqa: E402
from chemharness.memory import FactorRoutedTransfer, main_effects  # noqa: E402
from chemharness.structure import AttributeRouting, UniformStructure  # noqa: E402


def main():
    cs = D.load_table("SUZUKI")
    bcs = {c.id: c for c in HB.suzuki_campaigns()}
    res = {}
    for arm, orc_eps in (("rule", AttributeRouting(dict(D.CHEMIST_RULE["SUZUKI"]))),
                         ("rule", AttributeRouting(dict(D.CHEMIST_RULE["SUZUKI"]), eps=0.0)),
                         ("uniform", UniformStructure())):
        eps = getattr(orc_eps, "eps", None)
        for t in cs:
            S = [c.source() for c in cs if c.name != t.name]
            w = orc_eps.weights(t.target(), S, t.factors)
            p = FactorRoutedTransfer({s.name: main_effects(s.observations, t.factors) for s in S}).prior(t.cands, w)
            rel = t.rel
            bt = bcs[t.name]
            assert all(tuple(next(iter(x[f])) for f in t.factors) == bc for x, bc in zip(t.cands, bt.cands))
            Phi, _ = HB.onehot(bt)
            variants = {}
            for sa in (3, 2):
                variants[f"planner_start{sa}"] = [summ(SequentialPlanner(t.cands, alpha=10.0, start_after=sa, seed=s)
                                                       .run(p, lambda j: float(rel[j]), budget=20).values)["steps"] for s in range(10)]
            variants["bB_search"] = [HR.search(rel, p, Phi, s)["steps"] for s in range(10)]
            for v, st in variants.items():
                key = f"{arm}|eps={eps}|{v}"
                res.setdefault(key, {})[t.name] = float(np.mean(st))
    for tb in ("SUZUKI", "AMIDE"):
        tcs = D.load_table(tb)
        for arm, orc in (("rule", AttributeRouting(dict(D.CHEMIST_RULE[tb]))), ("uniform", UniformStructure())):
            for shift in (0.0, 0.5, 1.0):
                for t in tcs:
                    S = [c.source() for c in tcs if c.name != t.name]
                    w = orc.weights(t.target(), S, t.factors)
                    p = FactorRoutedTransfer({s.name: main_effects(s.observations, t.factors) for s in S}).prior(t.cands, w)
                    rel = t.rel
                    st = [summ(np.asarray(SequentialPlanner(t.cands, alpha=10.0, seed=sd).run(
                        p, lambda j: float(rel[j] - shift), budget=20).values) + shift)["steps"] for sd in range(10)]
                    res.setdefault(f"shift|{tb}|{arm}|measured=rel-{shift}", {})[t.name] = float(np.mean(st))
    out = {k: {"per_campaign": v, "steps": boot(list(v.values()))} for k, v in res.items()}
    (OUT / "repro_check.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(f"{k:40s} {v['steps']['mean']:.2f} [{v['steps']['lo']:.1f}, {v['steps']['hi']:.1f}]")


if __name__ == "__main__":
    main()
