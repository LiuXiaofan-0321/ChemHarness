"""Render E1 result tables (markdown) from runs/results/e1/e1_results.json and assemble REPORT.md.

Usage: python -I scripts/e1_hte/make_tables.py
  writes runs/results/e1/tables.md and runs/results/e1/k0_verdict.json; if
  runs/results/e1/summary_zh.md exists, REPORT.md = summary_zh.md + tables.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
RES = HERE.parents[1] / "runs" / "results" / "e1"

R = json.loads((RES / "e1_results.json").read_text())
PC = json.loads((RES / "e1_per_campaign.json").read_text())
MODELS = ["deepseek-flash", "deepseek-v4-pro", "glm-4.7-flash", "glm-4.5-flash"]
PRETTY = {"deepseek-flash": "DeepSeek-V4.1-Flash", "deepseek-v4-pro": "DeepSeek-V4-Pro",
          "glm-4.7-flash": "GLM-4.7-Flash", "glm-4.5-flash": "GLM-4.5-Flash", "const": "none (constant prior)"}
KINDS = [("near", "near: held-out halogen (seen arenes)"), ("far", "far: held-out arenes"),
         ("loco", "loco: one campaign held out (arene and halogen seen)"),
         ("addcold", "addcold: held-out halogen and unseen additives")]
FS = ["chem", "chem_noid", "identity", "text"]
RHO_MIN = 0.10


def pkeys():
    ks = []
    for m in MODELS:
        for v in ("named", "masked"):
            if f"near|{m}|{v}|chem" in R["rho"]:
                ks.append(f"{m}|{v}")
    return ks + ["const|floor"]


def pname(pk):
    m, v = pk.split("|")
    return PRETTY.get(m, m) + ("" if v == "floor" else f" ({v})")


def f3(x):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.3f}"


def ci(d, k="mean"):
    return f"{d[k]:.3f} [{d['lo']:.3f}, {d['hi']:.3f}]"


def boot(vals: dict, n=4000, seed=0):
    keys = sorted(vals)
    v = np.array([vals[k] for k in keys])
    rng = np.random.default_rng(seed)
    bs = v[rng.integers(0, len(v), (n, len(v)))].mean(1)
    return {"mean": float(v.mean()), "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)), "n": len(v)}


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main():
    L = []
    meta = R["meta"]
    L.append("## 1. Data and setup\n")
    L.append(f"- Source: {meta['source_url']} (sheet `Plates1-3`), {meta['rows']} measured reactions, "
             f"{meta['campaigns']} campaigns (aryl halides: 5 arenes x Cl/Br/I), 4 ligands x 3 bases x 22 isoxazole "
             f"additives (262-264 measured combinations per campaign). Relative utility = yield / campaign max.")
    L.append(f"- Ledger: `chemharness.ledger.Ledger`, scopes {list(meta['scopes'])} with per-scope ridge penalties "
             f"{meta['lambdas']}, within-campaign centring, ridge strength by the Ledger's own grouped CV on the write "
             f"campaigns; kappa in {list(meta['kappas'])}. Primary features: `{meta['primary_fs']}`.")
    L.append(f"- Ties in the prior are broken uniformly at random ({meta['n_perm']} shared permutations); CIs are "
             f"percentile bootstraps over held-out campaigns ({meta['n_boot']} resamples; a campaign held out in several "
             f"rotations contributes its rotation average).")
    L.append(f"- Campaign-level ledger check (numpy vs chemharness Ledger): max |diff| = {meta['campaign_ridge_check']:.1e}.\n")
    cs = meta["campaign_stats"]
    L.append(table(["campaign", "halogen", "arene", "n", "max yield %", "# within 95% of max", "mean rel. utility"],
                   [[k, v["halogen"], v["arene"], v["n"], f"{v['max_yield']:.1f}", v["n_ge_95"], f"{v['mean_rel']:.3f}"]
                    for k, v in cs.items()]))

    # ---- prior quality
    L.append("\n## 2. Prior quality (no learning)\n")
    pdg = R["prior_diagnostics"]
    rows = []
    for pk in pkeys()[:-1]:
        d = pdg["per_prior"][pk]
        rows.append([pname(pk), ci(d["spearman_candidates"]), ci(d["spearman_additives"]), ci(d["prior_top1"])])
    L.append(table(["prior", "Spearman(prior, yield) over candidates", "Spearman over additives (additive score vs mean yield)",
                    "top-1 relative utility of the prior"], rows))
    L.append("\nNamed-vs-masked agreement (mean per-campaign Spearman between the two priors): " +
             ", ".join(f"{PRETTY[m]} {v:.2f}" for m, v in pdg["named_vs_masked_spearman"].items()))
    L.append("\nCorrelation of within-campaign residuals between models: " +
             "; ".join(f"{k.replace('|', ' ')}: {v:.2f}" for k, v in pdg["residual_corr_between_models"].items()) +
             ". Caution: because the priors carry little within-campaign signal, every residual is close to the "
             "relative yield itself, so this 'shared error' is high almost by construction.")
    L.append("\nCorrelation between the priors themselves (mean per-campaign Pearson): " +
             "; ".join(f"{k.replace('|', ' ')}: {v:.2f}" for k, v in pdg["prior_corr_between_models"].items()))
    L.append("\nWithin-campaign variance of the residual / variance of the relative yield (1 = prior explains nothing, "
             ">1 = prior adds variance): " + "; ".join(f"{pname(k)} {v:.2f}" for k, v in pdg["residual_var_over_yield_var"].items()))
    mp = RES / "memprobe.json"
    if mp.exists():
        M = json.loads(mp.read_text())
        L.append("\nCued-recall memorisation probe (paper cited explicitly, 5 campaigns x 30 combinations, asked for the "
                 "reported yields): " + "; ".join(
                     f"{PRETTY.get(m, m)}: constant/null answers in {v['n_constant_answers']}/5 campaigns, "
                     f"Spearman on the rest {v['mean_spearman']:.2f} (uncued prior on the same rows {v.get('uncued_prior_spearman_same_rows', float('nan')):.2f}), MAE {v['mean_mae']:.0f} points"
                     for m, v in M.items() if isinstance(v, dict)) + ".")

    # ---- rho
    L.append("\n## 3. rho: out-of-sample share of within-campaign residual variance explained\n")
    L.append("Pooled R^2 = 1 - SSE/SST over held-out campaigns, raw (can be negative) with 95% bootstrap CI; "
             "clip = max(0, R^2). For the constant prior the 'residual' is the relative yield itself.\n")
    rows = []
    for pk in pkeys():
        for fs in FS:
            r = []
            for kind, _ in KINDS:
                d = R["rho"].get(f"{kind}|{pk}|{fs}")
                r.append("–" if d is None else f"{d['r2']:.3f} [{d['lo']:.2f}, {d['hi']:.2f}] (clip {max(0, d['r2']):.3f}; med {d['median_campaign_r2']:.2f})")
            rows.append([pname(pk), fs] + r)
    L.append(table(["prior", "features"] + [k for _, k in KINDS], rows))

    # ---- decisions
    L.append("\n## 4. Decisions on held-out campaigns (primary features)\n")
    L.append("top-1 = relative utility of the single recommended combination; hit95 = top-1 within 95% of the campaign "
             "max; top-5 = best relative utility among the 5 highest-scored; top-5 hit95 = one of them within 95%. "
             "Delta = ledger - prior, paired by campaign. For the constant prior, 'prior' = random choice.\n")
    for kind, lab in KINDS[:3]:
        L.append(f"\n### {lab}\n")
        rows = []
        for pk in pkeys():
            d = R["decision"].get(f"{kind}|{pk}|chem")
            if not d:
                continue
            for meth in ("prior", "ledger_k0.5", "ledger_k1.0"):
                x = d[meth]
                rows.append([pname(pk), meth, ci(x["top1"]), f3(x["hit95"]["mean"]), f3(x["top5"]["mean"]),
                             f3(x["top5_hit95"]["mean"]),
                             ci(x["d_top1"]) if "d_top1" in x else "", ci(x["d_top5"]) if "d_top5" in x else ""])
        L.append(table(["prior", "method", "top-1 [CI]", "hit95", "top-5", "top-5 hit95", "Delta top-1 [CI]",
                        "Delta top-5 [CI]"], rows))

    # ---- LLM prior vs no-LLM floor (both with ledger)
    L.append("\n## 5. Does the LLM prior add anything over the features-only ledger?\n")
    L.append("Paired difference in top-1 relative utility, ledger(LLM prior, kappa=1) - ledger(constant prior), per campaign.\n")
    rows = []
    llm_vs_floor = {}
    for kind, lab in KINDS[:3]:
        fl = PC.get(f"{kind}|const|floor|chem|ledger_k1.0")
        if not fl:
            continue
        for pk in pkeys()[:-1]:
            a = PC.get(f"{kind}|{pk}|chem|ledger_k1.0")
            if not a:
                continue
            d1 = boot({c: a[c]["top1"] - fl[c]["top1"] for c in a})
            d5 = boot({c: a[c]["top5"] - fl[c]["top5"] for c in a})
            llm_vs_floor[f"{kind}|{pk}"] = {"d_top1": d1, "d_top5": d5}
            rows.append([kind, pname(pk), ci(d1), ci(d5)])
    L.append(table(["split", "prior", "Delta top-1 vs floor [CI]", "Delta top-5 vs floor [CI]"], rows))

    # ---- low-data learning curve
    L.append("\n## 5b. Low-data regime: ledger written on only k random campaigns (10 draws per k), tested on the rest\n")
    L.append("Top-1 relative utility. 'ledger (LLM)' = p + ê with kappa = 1; 'ledger (no LLM)' = constant prior + ê; "
             "Delta = paired per-campaign difference LLM - no-LLM.\n")
    rows = []
    for k in meta.get("low_k", []):
        kind = f"low{k}"
        fl = PC.get(f"{kind}|const|floor|chem|ledger_k1.0")
        if not fl:
            continue
        for pk in pkeys()[:-1]:
            a = PC.get(f"{kind}|{pk}|chem|ledger_k1.0")
            pr = PC.get(f"{kind}|{pk}|chem|prior")
            if not a:
                continue
            d1 = boot({c: a[c]["top1"] - fl[c]["top1"] for c in a})
            rows.append([k, pname(pk), f3(np.mean([v["top1"] for v in pr.values()])), f3(np.mean([v["top1"] for v in a.values()])),
                         f3(np.mean([v["top1"] for v in fl.values()])), ci(d1)])
    L.append(table(["k write campaigns", "prior", "prior alone", "ledger (LLM)", "ledger (no LLM)", "Delta LLM - no LLM [CI]"], rows))

    # ---- budgeted search
    L.append("\n## 6. Budgeted search (20 sequential picks per held-out campaign)\n")
    L.append("steps = picks until the first combination within 95% of the campaign max (21 = not reached within 20); "
             "reached = fraction of campaigns where that happened; best@k = best relative utility after k picks. "
             "random: 20 seeds; adaptive methods refit a campaign-level ledger (ridge alpha = "
             f"{meta['alpha_campaign']}) on top of the score after every pick.\n")
    for kind, lab in KINDS[:2]:
        L.append(f"\n### {lab}\n")
        rows = []
        for pk in pkeys():
            for meth in ("random", "prior_static", "prior+campaign", "prior+write_static", "prior+write+campaign"):
                d = R["search"].get(f"{kind}|{pk}|{meth}")
                if not d:
                    continue
                if pk.startswith("const") and meth in ("prior_static",):
                    continue
                if not pk.startswith("const") and meth == "random" and pk != pkeys()[0]:
                    continue
                label = meth
                if pk.startswith("const"):
                    label = {"random": "random", "prior+campaign": "campaign ledger only (cold start)",
                             "prior+write_static": "features-only write ledger (static)",
                             "prior+write+campaign": "features-only write + campaign ledger"}[meth]
                rows.append([("–" if meth == "random" else pname(pk)), label, ci(d["steps"]), f3(d["reached"]["mean"]),
                             f3(d["best1"]["mean"]), f3(d["best5"]["mean"]), f3(d["best10"]["mean"]), f3(d["best20"]["mean"])])
        L.append(table(["prior", "method", "steps to >=95% [CI]", "reached", "best@1", "best@5", "best@10", "best@20"], rows))

    # ---- K0
    L.append("\n## 7. K0 gate (pre-registered: rho_near >= 0.10 and the ledger beats the prior on held-out campaigns)\n")
    L.append("Operationalisation: rho_near = pooled raw R^2 on the near split with the primary features; 'beats' = "
             "paired Delta top-1 (kappa = 1, near split) > 0 with the 95% bootstrap CI excluding 0. Far split and the "
             "LOCO split are shown for context.\n")
    rows, verdict = [], {}
    for pk in pkeys()[:-1]:
        rn = R["rho"][f"near|{pk}|chem"]
        rf = R["rho"][f"far|{pk}|chem"]
        dn = R["decision"][f"near|{pk}|chem"]["ledger_k1.0"]["d_top1"]
        df = R["decision"][f"far|{pk}|chem"]["ledger_k1.0"]["d_top1"]
        dl = R["decision"].get(f"loco|{pk}|chem", {}).get("ledger_k1.0", {}).get("d_top1")
        ok_rho = rn["r2"] >= RHO_MIN
        ok_beat = dn["mean"] > 0 and dn["lo"] > 0
        passed = ok_rho and ok_beat
        verdict[pk] = {"rho_near": rn["r2"], "rho_far": rf["r2"], "d_top1_near": dn, "d_top1_far": df,
                       "d_top1_loco": dl, "rho_ok": ok_rho, "beats_ok": ok_beat, "K0": "PASS" if passed else "FAIL"}
        rows.append([pname(pk), f"{rn['r2']:.3f}", f"{rf['r2']:.3f}", ci(dn), ci(df), ci(dl) if dl else "–",
                     "**PASS**" if passed else "FAIL"])
    L.append(table(["prior", "rho_near", "rho_far", "Delta top-1 near [CI]", "Delta top-1 far [CI]",
                    "Delta top-1 loco [CI]", "K0"], rows))
    (RES / "k0_verdict.json").write_text(json.dumps({"verdict": verdict, "llm_vs_floor": llm_vs_floor}, indent=1))

    # ---- interpretation: top effects
    L.append("\n## 8. Largest learned residual effects (near split, DeepSeek-V4.1-Flash named prior, primary features)\n")
    L.append("Coefficients on the ledger's scaled design (sign: + = the prior under-rates this feature).\n")
    for k, eff in R["top_effects"].items():
        if not k.startswith("deepseek-flash|named"):
            continue
        L.append(f"- {k.split('|')[-1]}: " + "; ".join(f"`{n}` {w:+.3f}" for n, w in eff[:12]))
    L.append("\nSelected ridge strengths (Ledger CV), near/far, primary features: " + "; ".join(
        f"{pname(pk)}: near {R['alphas'][f'near|{pk}|chem']}, far {sorted(set(R['alphas'][f'far|{pk}|chem']))}"
        for pk in pkeys()))
    out = "\n".join(L) + "\n"
    (RES / "tables.md").write_text(out)
    summ = RES / "summary_zh.md"
    if summ.exists():
        (RES / "REPORT.md").write_text(summ.read_text().rstrip() + "\n\n---\n\n# Detailed tables\n\n" + out)
    print(out)


if __name__ == "__main__":
    main()
