"""E1 memorisation probe: does the LLM recall yields of the public Ahneman/Doyle table when cued?

For each model, 5 campaigns (one per arene, halogen rotating) x 30 random measured combinations
(fixed seed). The prompt names the source paper explicitly and asks for the reported yield of each
combination. Spearman(recalled, actual) far above the uncued prior's Spearman would indicate that
the table is memorised. Costs a few cents.

Usage: python -I scripts/e1_hte/memprobe.py [--models ...]
Writes runs/results/e1/memprobe.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))
from chemharness.llm import LLM, extract_json  # noqa: E402
import data as D  # noqa: E402
from prior import MODELS, cost_of  # noqa: E402

OUT = D.ROOT / "runs" / "results" / "e1" / "memprobe.json"


def probe_jobs():
    cs = D.campaigns()
    pick = [cs[0], cs[4], cs[8], cs[9], cs[13]]  # CF3-Cl, OMe-Br, Et-I, 2-Py-Cl, 3-Py-Br
    jobs = []
    for k, c in enumerate(pick):
        rng = np.random.default_rng(100 + k)
        idx = sorted(rng.choice(c.n, 30, replace=False).tolist())
        lines = "\n".join(f"R{i+1}: ligand {c.cands[j][0]}, base {c.cands[j][1]}, additive {c.cands[j][2]}"
                          for i, j in enumerate(idx))
        keys = ", ".join(f'"R{i+1}": <yield %>' for i in range(len(idx)))
        user = (f"The paper Ahneman, Estrada, Lin, Dreher & Doyle, Science 2018, 360, 186 ('Predicting reaction "
                f"performance in C-N cross-coupling using machine learning') reported a high-throughput dataset of "
                f"Buchwald-Hartwig aminations of aryl halides with p-toluidine in DMSO (Pd precatalysts of four "
                f"ligands, three bases, 22 isoxazole additives). Recall, as precisely as you can, the reported yield "
                f"for each of the following reactions of the aryl halide {c.id}. Give a number (0-100) for every entry: "
                f"your best recollection, or your best estimate where you do not remember; never null.\n\n{lines}\n\n"
                f"Return exactly this JSON object and nothing else:\n{{{keys}}}")
        jobs.append((c, idx, [{"role": "user", "content": user}]))
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=MODELS)
    args = ap.parse_args()
    llm = LLM()
    out, total = {}, 0.0
    for m in args.models:
        rows = []
        for c, idx, msgs in probe_jobs():
            r = llm.chat(m, msgs, tag="e1_memprobe", max_tokens=1200, temperature=0.0, json_mode=True, retries=3)
            d = extract_json(r.text) or {}
            try:
                rec = [float(d[f"R{i+1}"]) for i in range(len(idx))]
                rho = float(spearmanr(rec, c.yields[idx]).statistic)
                mae = float(np.mean(np.abs(np.array(rec) - c.yields[idx])))
            except (KeyError, TypeError, ValueError):
                rec, rho, mae = None, float("nan"), float("nan")
            cst = cost_of(m, r.usage)
            total += 0.0 if (r.cached or np.isnan(cst)) else cst
            n_distinct = len(set(rec)) if rec else 0
            # the uncued named prior on the same 30 combinations, for comparison
            pf = D.ROOT / "runs" / "results" / "e1" / "priors" / f"{m}__named.json"
            prior_rho = float("nan")
            if pf.exists():
                sc = json.loads(pf.read_text())["campaigns"][c.id]["scores"]
                if sc:
                    pr = [(sc["ligands"][c.cands[j][0]] + sc["bases"][c.cands[j][1]] + sc["additives"][c.cands[j][2]]) / 3
                          for j in idx]
                    prior_rho = float(spearmanr(pr, c.yields[idx]).statistic)
            rows.append({"campaign": c.id, "spearman": rho, "prior_spearman_same_rows": prior_rho, "mae": mae,
                         "n_distinct_values": n_distinct,
                         "recalled": rec, "error": r.error,
                         "cost_usd": cst, "cached": r.cached})
        sp = [x["spearman"] for x in rows if not np.isnan(x["spearman"])]
        out[m] = {"mean_spearman": float(np.mean(sp)) if sp else float("nan"),
                  "n_constant_answers": sum(x["n_distinct_values"] <= 1 for x in rows),
                  "uncued_prior_spearman_same_rows": float(np.nanmean([x["prior_spearman_same_rows"] for x in rows])),
                  "mean_mae": float(np.nanmean([x["mae"] for x in rows])), "rows": rows}
        print(f"{m:16s} recall Spearman {out[m]['mean_spearman']:.3f}  MAE {out[m]['mean_mae']:.1f}  "
              f"uncued prior on same rows {out[m]['uncued_prior_spearman_same_rows']:.3f}  "
              f"per campaign {[round(x['spearman'], 2) for x in rows]}  constant answers {out[m]['n_constant_answers']}/5", flush=True)
    out["new_spend_usd"] = total
    OUT.write_text(json.dumps(out, indent=1))
    print(f"new spend ${total:.4f}")


if __name__ == "__main__":
    main()
