"""Sequential HTE evaluation of the packaged harness: structure oracle x transfer form, three tables.

Tables: SUZUKI (Perera 2018, 12 campaigns), BH (Ahneman 2018, 15), AMIDE (Wang 2024, 10 anilines x 96).
Leave-one-campaign-out, budget 20, 10 seeds, steps to >= 95% of the campaign max (21 = not reached).
Arms: structure in {uniform, flat, data-learned, chemist rule (pre-registered for AMIDE)} x form in
{main, full, hybrid, auto (transfer-form gate)}; plus random. Campaign-clustered bootstrap CIs.
Writes runs/results/hte3/forms.{json,md}.   Usage: .venv/bin/python -I scripts/eval_transfer_forms.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "hte3"))
sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_B"))
import hte3_data as D  # noqa: E402
from chemharness.harness import ChemHarness  # noqa: E402
from chemharness.structure import AttributeRouting, DataLearnedStructure, FlatAttributeStructure, UniformStructure  # noqa: E402

OUT = ROOT / "runs" / "results" / "hte3"
SEEDS, BUDGET, B = 10, 20, 4000


def boot(per_campaign: np.ndarray, rng) -> tuple[float, float]:
    idx = rng.integers(0, len(per_campaign), (B, len(per_campaign)))
    m = per_campaign[idx].mean(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def main():
    rng = np.random.default_rng(0)
    res = {}
    for tb in ("SUZUKI", "BH", "AMIDE"):
        cs = D.load_table(tb)
        attrs = sorted({a for c in cs for a in c.source().attributes})
        arms = {"uniform": UniformStructure(), "flat": FlatAttributeStructure(attrs),
                "data": DataLearnedStructure(attrs), "rule": AttributeRouting(dict(D.CHEMIST_RULE[tb]))}
        per = {}
        rnd = []
        for t in cs:
            rel = np.asarray(t.rel)
            r = []
            for s in range(SEEDS):
                order = np.random.default_rng(1000 + s).permutation(len(rel))[:BUDGET]
                hit = np.where(rel[order] >= 0.95)[0]
                r.append(int(hit[0] + 1) if len(hit) else BUDGET + 1)
            rnd.append(np.mean(r))
        per["random"] = np.array(rnd)
        for name, orc in arms.items():
            for form in ("main", "full", "hybrid", "auto"):
                vals, picks = [], {}
                for t in cs:
                    S = [c.source() for c in cs if c.name != t.name]
                    rel = np.asarray(t.rel)
                    st = []
                    for s in range(SEEDS):
                        h = ChemHarness(structure=orc)
                        tr = h.optimise(t.target(), t.cands, lambda j: float(rel[j]), S, t.factors, budget=BUDGET,
                                        seed=s, form=form)
                        st.append(tr.steps_to(0.95, BUDGET + 1))
                        f = h.log[-1]["form"]
                        picks[f] = picks.get(f, 0) + 1
                    vals.append(np.mean(st))
                per[f"{name}/{form}"] = np.array(vals)
                if form == "auto":
                    res.setdefault(tb, {}).setdefault("auto_picks", {})[name] = picks
        base = per["uniform/main"]
        tab = {}
        for k, v in per.items():
            lo, hi = boot(v, rng)
            dlo, dhi = boot(v - base, rng)
            tab[k] = {"mean": float(v.mean()), "ci": [lo, hi], "d_vs_uniform_main": float((v - base).mean()),
                      "d_ci": [dlo, dhi], "per_campaign": v.tolist()}
        res.setdefault(tb, {})["arms"] = tab
        res[tb]["n_campaigns"] = len(cs)
        print(tb, {k: round(v["mean"], 2) for k, v in tab.items()})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "forms.json").write_text(json.dumps(res, indent=1))
    lines = ["# Structure × transfer form, packaged harness (leave-one-campaign-out, 10 seeds, budget 20)", "",
             "Steps to ≥95% of the campaign maximum (21 = not reached); mean [95% CI over campaigns]; Δ vs uniform/main.", ""]
    for tb in ("SUZUKI", "BH", "AMIDE"):
        lines += [f"## {tb} ({res[tb]['n_campaigns']} campaigns)", "", "| arm | steps | Δ vs uniform/main |", "|---|---|---|"]
        for k, v in res[tb]["arms"].items():
            lines.append(f"| {k} | {v['mean']:.2f} [{v['ci'][0]:.1f}, {v['ci'][1]:.1f}] | "
                         f"{v['d_vs_uniform_main']:+.2f} [{v['d_ci'][0]:+.1f}, {v['d_ci'][1]:+.1f}] |")
        lines += ["", f"auto picks: {res[tb]['auto_picks']}", ""]
    (OUT / "forms.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
