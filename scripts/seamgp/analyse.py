"""SEAM-GP phase 1 analysis of the development rows (runs/results/seamgp/dev_rows.jsonl): per-table means, paired
comparisons, the pre-registered 2^4 Shapley split, lambda / ESS / learnability diagnostics and the go/no-go gates
G1-G4 (spec §8.7) with the stated fallbacks. Definitions are the ones logged in config_log.jsonl ("preregistration")
before the run. Merges the static (G6) and atlas (G5) results if present. Writes runs/results/seamgp/phase1.{json,md}.

Usage: .venv/bin/python -I scripts/seamgp/analyse.py
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seamcommon as CM  # noqa: E402
import pipeline as PL  # noqa: E402

ROWS = CM.OUT / "dev_rows.jsonl"
OUT_JSON, OUT_MD = CM.OUT / "phase1.json", CM.OUT / "phase1.md"
TABLES = ("SUZUKI", "BH", "AMIDE", "DEOXYF", "ARYL")
ARC = CM.ROOT / "runs" / "results" / "arcgp"
NAMES = {**PL.ALIASES, "seam_map": "seam_map", "seam_shared": "seam_shared"}


def load_rows() -> dict:
    by = {tb: [] for tb in TABLES}
    for line in ROWS.read_text().splitlines():
        r = json.loads(line)
        by[r["table"]].append(r)
    return {tb: sorted(v, key=lambda r: r["ti"]) for tb, v in by.items() if v}


def references(tb: str, names: list) -> dict:
    """target -> steps for the stored comparators."""
    import run_dev as RD                        # scripts/arcgp/run_dev.py
    out = {}
    rows = {r["target"]: r for r in json.loads((ARC / "dev_v3.json").read_text())["raw"][tb]["arc"]}
    out["v3_stored"] = [rows[n]["res"]["v3"]["steps"] for n in names]
    out["_v3_seeds"] = [rows[n]["res"]["v3"]["per_seed"] for n in names]
    cg = {r["target"]: r for r in json.loads((ARC / "contextual.json").read_text())["dev"]["rows"][tb]}
    out["contextual_gp"] = [cg[n]["steps"] for n in names]
    rf = RD.refs(tb)
    out["rgpe"] = [rf["rgpe"][n] for n in names]
    out["mtgp"] = [rf["mtgp"][n] for n in names]
    heur = RD.heuristic_names(rf)
    best = min(heur, key=lambda a: np.mean([rf[a][n] for n in names]))
    out["best_heuristic"] = [rf[best][n] for n in names]
    out["_best_heuristic_arm"] = best
    out["data_corner"] = [rf["data"][n] for n in names]
    return out


def pair(a, b, rng, prng) -> dict:
    dd = np.asarray(a, float) - np.asarray(b, float)
    return {"d": float(dd.mean()), "ci": CM.boot(dd, rng), "p_wilcoxon": CM.wilcoxon_p(dd), "p_boot": CM.boot_p(dd, prng),
            "n_fewer": int((dd < 0).sum()), "n_more": int((dd > 0).sum()), "n_tie": int((dd == 0).sum())}


def shapley(vals: dict) -> dict:
    """Exact Shapley values of the 4 factors for per-target value arrays vals[code] (code = 4-letter cube name)."""
    F = ("W", "A", "H", "L")
    out = {}
    for i, f in enumerate(F):
        acc = 0.0
        others = [x for x in range(4) if x != i]
        for k in range(4):
            for S in itertools.combinations(others, k):
                w = math.factorial(k) * math.factorial(4 - k - 1) / math.factorial(4)
                on_with = tuple((j in S) or (j == i) for j in range(4))
                on_wo = tuple(j in S for j in range(4))
                acc = acc + w * (np.asarray(vals[cube(on_with)]) - np.asarray(vals[cube(on_wo)]))
        out[f] = acc
    return out


def cube(on: tuple) -> str:
    return "".join(f if b else f.lower() for f, b in zip(("W", "A", "H", "L"), on))


def analyse(rows: dict) -> dict:
    rng, prng = np.random.default_rng(0), np.random.default_rng(1)
    cfgs = list(rows[next(iter(rows))][0]["res"])
    res = {"tables": {}, "pooled": {}, "gates": {}, "shapley": {}}
    per = {}                                                  # table -> name -> per-target steps
    for tb, rs in rows.items():
        names = [r["target"] for r in rs]
        ref = references(tb, names)
        steps = {c: [r["res"][c]["steps"] for r in rs] for c in cfgs}
        steps.update({k: v for k, v in ref.items() if not k.startswith("_")})
        per[tb] = steps
        T = {"n": len(rs), "best_heuristic_arm": ref["_best_heuristic_arm"], "means": {}, "paired": {}, "diag": {}}
        T["v3_corner_equal_stored"] = int(sum(r["res"]["Wahl"]["per_seed"] == s for r, s in zip(rs, ref["_v3_seeds"])))
        T["v3_loss_equal"] = int(sum(bool(r["check"].get("v3_loss_equal")) for r in rs))
        for c, v in steps.items():
            T["means"][c] = {"mean": float(np.mean(v)), "ci": CM.boot(v, rng)}
        for c in [x for x in steps if x != "WAHL"]:
            T["paired"][c] = pair(steps["WAHL"], steps[c], rng, prng)
        for a, b in (("seam_map", "WAHL"), ("seam_shared", "WAHL"), ("WaHL", "waHl"), ("WaHL", "Wahl"),
                     ("WAhL", "WAHL"), ("WahL", "WaHL"), ("Wahl", "wahl")):
            T["paired"][f"{a}-{b}"] = pair(steps[a], steps[b], rng, prng)
        for c in cfgs:
            T["diag"][c] = {k: float(np.mean([r["res"][c][k] for r in rs])) for k in
                            ("lambda", "eta", "K", "ess", "walk", "first_rel", "mean_walk_w", "min_mean_walk")}
            T["diag"][c]["lambda_counts"] = {str(x): int(sum(r["res"][c]["lambda"] == x for r in rs))
                                             for x in (0.0, 0.25, 0.5, 1.0)}
        # Shapley (per target), mean + CI
        sh = shapley(steps)
        T["shapley"] = {f: {"mean": float(np.mean(v)), "ci": CM.boot(v, rng)} for f, v in sh.items()}
        T["shapley"]["total"] = {"mean": float(np.mean(np.array(steps["WAHL"]) - np.array(steps["wahl"]))),
                                 "ci": CM.boot(np.array(steps["WAHL"]) - np.array(steps["wahl"]), rng)}
        T["_shapley_values"] = {f: np.asarray(v).tolist() for f, v in sh.items()}
        # learnability per term (hierarchical Stage A, MAP context mode)
        lam = {}
        for r in rs:
            for tn, e in r["diag"]["stageA_hier"]["terms"].items():
                x = lam.setdefault(tn, {"kind": e["kind"], "d": e["d"], "lam": [], "lam_active": [], "lam_pool": [],
                                        "p_ctx": [], "p_private": []})
                if "lam" in e:
                    x["lam"].append(e["lam"])
                    x["lam_active"].append(e["lam_active"])
                x["lam_pool"].append(e.get("lam_pool", float("nan")))
                x["p_ctx"].append(sum(v for k, v in e["p_A"].items() if k.startswith("r")))
                x["p_private"].append(e["p_A"].get("private", 0.0))
        T["learnability"] = {tn: {"kind": x["kind"], "d": x["d"],
                                  "lam_all_median": float(np.median(x["lam"])) if x["lam"] else float("nan"),
                                  "lam_active_median": float(np.median(x["lam_active"])) if x["lam_active"] else float("nan"),
                                  "lam_pool_median": float(np.nanmedian(x["lam_pool"])),
                                  "p_context_mean": float(np.mean(x["p_ctx"])),
                                  "p_private_mean": float(np.mean(x["p_private"]))} for tn, x in lam.items()}
        T["omega"] = {str(k): int(v) for k, v in zip(*np.unique([r["diag"]["stageA_hier"]["omega"] for r in rs],
                                                               return_counts=True))}
        T["sec_mean"] = float(np.mean([r["sec"] for r in rs]))
        res["tables"][tb] = T
    # Holm over tables (Wilcoxon) per comparison
    comps = list(res["tables"][next(iter(res["tables"]))]["paired"])
    for c in comps:
        tbs = [tb for tb in res["tables"] if c in res["tables"][tb]["paired"]]
        adj = CM.holm([res["tables"][tb]["paired"][c]["p_wilcoxon"] for tb in tbs])
        for tb, q in zip(tbs, adj):
            res["tables"][tb]["paired"][c]["p_holm"] = q
    # pooled
    def pooled(a: str, b: str | None) -> dict:
        groups = {tb: (np.asarray(per[tb][a], float) - (np.asarray(per[tb][b], float) if b else 0.0)) for tb in per}
        allv = np.concatenate(list(groups.values()))
        return {"d": float(allv.mean()), "ci_cluster": CM.cluster_boot(groups, rng),
                "ci_stratified": CM.strat_boot(groups, rng, equal=False),
                "d_table_mean": float(np.mean([g.mean() for g in groups.values()])),
                "ci_table_mean": CM.strat_boot(groups, rng, equal=True), "n": int(len(allv))}
    for c in comps:
        a, b = (c.split("-") if "-" in c else ("WAHL", c))
        res["pooled"][c] = pooled(a, b)
    # pooled Shapley
    sv = {f: {tb: np.asarray(res["tables"][tb]["_shapley_values"][f]) for tb in per} for f in ("W", "A", "H", "L")}
    for f, g in sv.items():
        allv = np.concatenate(list(g.values()))
        res["shapley"][f] = {"mean": float(allv.mean()), "ci_cluster": CM.cluster_boot(g, rng),
                             "ci_stratified": CM.strat_boot(g, rng, equal=False),
                             "table_mean": float(np.mean([v.mean() for v in g.values()]))}
    tot = {tb: np.asarray(per[tb]["WAHL"]) - np.asarray(per[tb]["wahl"]) for tb in per}
    res["shapley"]["total"] = {"mean": float(np.concatenate(list(tot.values())).mean()),
                               "ci_cluster": CM.cluster_boot(tot, rng)}
    res["gates"] = gates(res)
    return res


def g1_like(res, comp: str) -> dict:
    """G1 criterion for d = (left - right) in `comp`."""
    p = res["pooled"][comp]
    tabs = res["tables"]
    sig = [tb for tb in tabs if tabs[tb]["paired"][comp]["p_holm"] < 0.05 and tabs[tb]["paired"][comp]["d"] < 0]
    worse = [tb for tb in tabs if tabs[tb]["paired"][comp]["d"] > 0.5]
    ok = p["d"] <= -1.0 and len(sig) >= 2 and not worse
    return {"pooled_d": p["d"], "ci_cluster": p["ci_cluster"], "tables_sig_better": sig, "tables_worse_gt_0.5": worse,
            "pass": bool(ok)}


def gates(res) -> dict:
    tabs = res["tables"]
    G = {}
    G["G1"] = {"comparison": "WAHL - wAHl (seam_evidence)", **g1_like(res, "wAHl")}
    p = res["pooled"]["Wahl"]
    imp = [tb for tb in tabs if tabs[tb]["paired"]["Wahl"]["d"] < 0]
    worse = [tb for tb in tabs if tabs[tb]["paired"]["Wahl"]["d"] > 0.25]
    c1 = p["d"] <= -0.5 and (p["ci_cluster"][1] < 0)
    c2 = p["d"] <= -0.25 and len(imp) >= 3 and not worse
    G["G2"] = {"comparison": "WAHL - Wahl (ARC-GP v3)", "pooled_d": p["d"], "ci_cluster": p["ci_cluster"],
               "tables_improved": imp, "tables_worse_gt_0.25": worse, "pass": bool(c1 or c2)}
    p3 = res["pooled"]["seam_map-WAHL"]
    G["G3"] = {"comparison": "seam_map - WAHL", "pooled_d": p3["d"], "ci_cluster": p3["ci_cluster"],
               "pass": bool(p3["d"] >= 0.5)}
    d4 = {tb: tabs[tb]["paired"]["seam_shared"]["d"] for tb in tabs}
    within = all(abs(v) <= 0.25 for v in d4.values())
    lam_max = {tb: max([x["lam_active_median"] for x in tabs[tb]["learnability"].values()
                        if x["kind"] == "main" and np.isfinite(x["lam_active_median"])] or [0.0]) for tb in tabs}
    validated = [tb for tb in tabs if d4[tb] <= -0.5 and lam_max[tb] >= 10]
    G["G4"] = {"comparison": "WAHL - seam_shared per table", "d": d4, "max_active_learnability_main": lam_max,
               "verdict": ("routing not separable at these sizes" if within else
                           ("validated choice on " + ", ".join(validated) if validated else "neither: report as is")),
               "pass": bool(within or validated)}
    # fallbacks
    if not G["G1"]["pass"]:
        G["fallback_A"] = {"comparison": "WaHL - waHl (v3's member set, SEAM-GP Stage B)", **g1_like(res, "WaHL-waHl"),
                           "ess": {tb: {c: tabs[tb]["diag"][c]["ess"] for c in ("WAHL", "WaHL", "Wahl", "wAHl")}
                                   for tb in tabs}}
    if not G["G2"]["pass"]:
        pb = res["pooled"]["WaHL-Wahl"]
        ph = res["pooled"]["WAhL-WAHL"]
        G["fallback_B"] = {"v3 member set + SEAM Stage B (WaHL) - v3 (Wahl)": {"pooled_d": pb["d"],
                                                                             "ci_cluster": pb["ci_cluster"]},
                           "seam_flat - seam (hierarchy kept only if > 0)": {"pooled_d": ph["d"],
                                                                            "ci_cluster": ph["ci_cluster"]},
                           "lattice flat - lattice hier (WahL - WaHL)": res["pooled"]["WahL-WaHL"]["d"]}
    return G


# ------------------------------------------------------------------------------------------------ report
def f2(x, k=2):
    return "–" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{k}f}"


def ci(e, k=2):
    return f"{f2(e['mean'], k)} [{f2(e['ci'][0], k)}, {f2(e['ci'][1], k)}]"


def dfmt(p, holm=True):
    s = f"{p['d']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}]"
    if holm and "p_holm" in p:
        s += f" (W p {p['p_wilcoxon']:.3f}; Holm {p['p_holm']:.3f})"
    return s + f" {p['n_fewer']}/{p['n_more']}/{p['n_tie']}"


def write_md(res: dict):
    tabs = res["tables"]
    tbs = list(tabs)
    L = ["# SEAM-GP phase 1: development run on T1-T5, Shapley split, go/no-go gates", "",
         "Generated by `scripts/seamgp/analyse.py` from `dev_rows.jsonl` (`scripts/seamgp/run_dev.py`). Leave-one-task-"
         "out on T1-T5 with the budgets, seeds, metric and tie-break of `dev_v3`; Stage-D hyperparameters fitted "
         "leave-one-table-out (`meta_loto.json`); lambda by nested LOSO inside each target's sources. Development "
         "tables, post hoc for every earlier ARC-GP version; the gate definitions were logged before this run "
         "(`config_log.jsonl`, entry 'preregistration'). Steps to 95 % (lower is better); 95 % campaign-bootstrap CIs; "
         "per-table tests Wilcoxon signed-rank with Holm over the 5 tables; pooled = mean over all targets with a "
         "table-cluster bootstrap CI (5 clusters: crude) and, in brackets, the equal-weight table mean.", "",
         "Configurations: 4-letter codes over W (decision vs evidence weights), A (continuous Stage-A members vs v3's "
         "lattice), H (hierarchy vs flat), L (lambda learned vs fixed at its corner value); upper case = on. WAHL = "
         "SEAM-GP; Wahl = ARC-GP v3 (bit for bit); wahl = v3_evidence; wAHl = seam_evidence; WaHL = seam_lattice; "
         "WAhL = seam_flat; WAHl = seam_lambda0; seam_map = argmax member; seam_shared = one relevance vector for "
         "every term (omega -> 0).", ""]
    L += ["## Steps to 95 % (mean [95 % CI])", "",
          "| config | " + " | ".join(f"{CM.SHORT[tb]} (n={tabs[tb]['n']})" for tb in tbs) + " |",
          "|---|" + "---|" * len(tbs)]
    order = ["WAHL", "Wahl", "wahl", "wAHl", "WaHL", "WAhL", "WAHl", "seam_map", "seam_shared"] + \
            [c for c in PL.CUBE_NAMES if c not in ("WAHL", "Wahl", "wahl", "wAHl", "WaHL", "WAhL", "WAHl")] + \
            ["v3_stored", "contextual_gp", "rgpe", "mtgp", "best_heuristic", "data_corner"]
    for c in order:
        lab = f"**{c}** ({NAMES[c]})" if c in NAMES else c
        L.append(f"| {lab} | " + " | ".join(ci(tabs[tb]["means"][c]) for tb in tbs) + " |")
    L += ["", "Best heuristic arm per table (post hoc minimum of the recorded arms, as in dev_v3): " +
          ", ".join(f"{CM.SHORT[tb]} {tabs[tb]['best_heuristic_arm']}" for tb in tbs) + ". "
          "v3 corner reproduction (seed-identical to dev_v3.json / identical loss table): " +
          ", ".join(f"{CM.SHORT[tb]} {tabs[tb]['v3_corner_equal_stored']}/{tabs[tb]['n']} / "
                    f"{tabs[tb]['v3_loss_equal']}/{tabs[tb]['n']}" for tb in tbs) + ".", ""]
    L += ["## Paired differences SEAM-GP (WAHL) minus comparator", "",
          "d [95 % CI] (Wilcoxon p; Holm over tables) faster/slower/tied; pooled over all targets [table-cluster CI] "
          "(equal-weight table mean).", "",
          "| comparator | " + " | ".join(CM.SHORT[tb] for tb in tbs) + " | pooled |", "|---|" + "---|" * (len(tbs) + 1)]
    for c in ["Wahl", "contextual_gp", "rgpe", "mtgp", "best_heuristic", "wAHl", "seam_map", "seam_shared", "WaHL",
              "WAhL", "WAHl", "wahl"]:
        p = res["pooled"][c]
        L.append(f"| {c} | " + " | ".join(dfmt(tabs[tb]["paired"][c]) for tb in tbs) +
                 f" | {p['d']:+.2f} [{p['ci_cluster'][0]:+.2f}, {p['ci_cluster'][1]:+.2f}] ({p['d_table_mean']:+.2f}) |")
    L += ["", "Other contrasts (left minus right):", "", "| contrast | " + " | ".join(CM.SHORT[tb] for tb in tbs) +
          " | pooled |", "|---|" + "---|" * (len(tbs) + 1)]
    for c in ("seam_map-WAHL", "seam_shared-WAHL", "WaHL-waHl", "WaHL-Wahl", "WAhL-WAHL", "WahL-WaHL", "Wahl-wahl"):
        p = res["pooled"][c]
        L.append(f"| {c} | " + " | ".join(dfmt(tabs[tb]["paired"][c]) for tb in tbs) +
                 f" | {p['d']:+.2f} [{p['ci_cluster'][0]:+.2f}, {p['ci_cluster'][1]:+.2f}] ({p['d_table_mean']:+.2f}) |")
    L += ["", "## Pre-registered 2^4 Shapley split of WAHL - wahl (SEAM-GP minus v3_evidence)", "",
          "Exact Shapley values per target over the factors W (decision vs evidence weights), A (continuous members "
          "vs lattice), H (hierarchy vs flat), L (lambda learned vs fixed); they sum to the total. Mean [95 % "
          "campaign-bootstrap CI] per table; pooled over targets [table-cluster CI].", "",
          "| factor | " + " | ".join(CM.SHORT[tb] for tb in tbs) + " | pooled |", "|---|" + "---|" * (len(tbs) + 1)]
    for f in ("W", "A", "H", "L", "total"):
        s = res["shapley"][f]
        L.append(f"| {f} | " + " | ".join(ci(tabs[tb]["shapley"][f]) for tb in tbs) +
                 f" | {s['mean']:+.2f} [{s['ci_cluster'][0]:+.2f}, {s['ci_cluster'][1]:+.2f}] |")
    L += ["", "## Diagnostics", "", "Chosen lambda (counts 0 / 1/4 / 1/2 / 1), mean ESS / K, eta of the main "
          "configurations:", ""]
    for c in ("WAHL", "WaHL", "wAHL", "seam_shared"):
        L.append(f"- {c}: " + "; ".join(
            f"{CM.SHORT[tb]} λ {'/'.join(str(v) for v in tabs[tb]['diag'][c]['lambda_counts'].values())}, "
            f"ESS {tabs[tb]['diag'][c]['ess']:.0f}/{tabs[tb]['diag'][c]['K']:.0f}, η {tabs[tb]['diag'][c]['eta']:.2f}"
            for tb in tbs))
    L += ["", "Zero-shot walk (mean) WAHL / Wahl / wAHl: " + "; ".join(
        f"{CM.SHORT[tb]} {tabs[tb]['diag']['WAHL']['walk']:.2f} / {tabs[tb]['diag']['Wahl']['walk']:.2f} / "
        f"{tabs[tb]['diag']['wAHl']['walk']:.2f}" for tb in tbs), ""]
    L += ["### Learnability index Λ_e per term (median over targets; hierarchical Stage A, MAP context mode)", "",
          "Λ (spec, all p parameters) is 0 whenever a relevance weight sits at 0 (that direction is unidentified), so "
          "Λ_active (shares + relevance entries carrying ≥ 1 % of the exponent) is reported next to it; Λ_pool is the "
          "one-parameter universal-share model. p_ctx = mean Stage-A mass on context modes.", "",
          "| table | term | kind | d_e | Λ | Λ_active | Λ_pool | p_ctx | p_private |", "|---|---|---|---|---|---|---|---|---|"]
    for tb in tbs:
        for tn, x in tabs[tb]["learnability"].items():
            L.append(f"| {CM.SHORT[tb]} | {tn} | {x['kind']} | {x['d']} | {f2(x['lam_all_median'], 3)} | "
                     f"{f2(x['lam_active_median'], 3)} | {f2(x['lam_pool_median'], 1)} | {f2(x['p_context_mean'])} | "
                     f"{f2(x['p_private_mean'])} |")
    L += ["", "## Go/no-go gates (spec §8.7)", ""]
    for g, v in res["gates"].items():
        L.append(f"- **{g}**: " + json.dumps({k: (round(x, 3) if isinstance(x, float) else x) for k, x in v.items()},
                                             default=str))
    for extra in ("G5", "G6"):
        if extra in res:
            L.append(f"- **{extra}**: " + json.dumps(res[extra]["summary"], default=str))
    OUT_MD.write_text("\n".join(L) + "\n")


def main():
    rows = load_rows()
    res = analyse(rows)
    for extra, f in (("G5", CM.OUT / "atlas_checks.json"), ("G6", CM.OUT / "static.json")):
        if f.exists():
            res[extra] = {"summary": json.loads(f.read_text()).get("gate", {})}
    if "fallback_A" in res["gates"]:
        rc = {}
        for f in (CM.OUT / "refit_check.json", CM.OUT / "refit_check_T4T5.json"):
            if f.exists():
                js_ = json.loads(f.read_text())
                rc.update({tb: {k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()}
                           for tb, s in js_["summary"].items()})
                if "paired" in js_:
                    rc.setdefault("paired", {}).update(js_["paired"])
        if rc:
            res["gates"]["fallback_A"]["refit_check (post hoc diagnostic, lambda = 0)"] = rc
    js = json.loads(json.dumps(res, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    for tb in js["tables"].values():
        tb.pop("_shapley_values", None)
    OUT_JSON.write_text(json.dumps(js, indent=1))
    write_md(res)
    print(OUT_MD.read_text()[:6000])


if __name__ == "__main__":
    main()
