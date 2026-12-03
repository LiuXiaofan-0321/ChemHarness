"""ARC-GP v2 / v3 development run on T1-T5 (leave-one-task-out; post hoc by construction: these tables motivated v2).

Protocol (constants imported from scripts/mech_role/seq_eval.py, not copied): five tables, leave-one-campaign-out,
budget seq_eval.BUDGET, seeds seq_eval.SEEDS, metric seq_eval.steps on the target's relative response, campaign-
bootstrap CIs seq_eval.boot (4000). ARC arms observe raw responses; sources = every other non-constant campaign; ties
broken by transfer_bo.pick (first maximum in a seeded random order), as in phase 1 and the v2 development check.

Arms
  v2        preset('v2'): C1 lattice + C2 size prior + C3 CSL interaction gate + C4 wide beta grid + C5 EI
  v2_amls   v2 with the argmax-log-score gate
  v3        preset('v3'): decision-focused Gibbs structure weights w(S) ∝ pi(S) exp(-eta L_dec(S)), eta = sqrt(8 log K / n)
  v3_llm    v3 with the inclusion-tilt LLM prior (pooled role votes, runs/results/mech_role/llm_roles); rho by leave-one-
            table-out empirical Bayes on the other four tables (default 0.25 if the optimum is on the grid boundary)
  v3_hard   ablation: v3 with eta = inf (hard argmin of the LOSO walk loss)
  corner:<arm>  every recorded heuristic arm of runs/results/mech_role/seq/<T>.json re-run as an ARC-GP corner
            (CORNERS: source weights in a BLUP limit, transfer form, ridge Stage 2, relative observations, the harness's
            tie-break); checked per campaign against the recorded steps.
References: recorded heuristic arms (seq/<T>.json), RGPE and MTGP (transfer_bo.json), paired by campaign name.

Usage: .venv/bin/python -I scripts/arcgp/run_dev.py --workers 8            (all arms, all tables)
       .venv/bin/python -I scripts/arcgp/run_dev.py --tables SUZUKI --arms v2 --limit 3   (smoke, not saved)
Writes runs/results/arcgp/dev_v3.json and dev_v3.md.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import json
import multiprocessing as mp
import sys
import time
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "mech_role"))
sys.path.insert(0, str(ROOT / "scripts" / "arcgp"))
import kernel as K  # noqa: E402
import run_loco as R  # noqa: E402
import seq_eval as SE  # noqa: E402
import tables as T  # noqa: E402
import transfer_bo as TB  # noqa: E402

from chemharness import arcgp as A  # noqa: E402

OUT = ROOT / "runs" / "results" / "arcgp"
OUT_JSON, OUT_MD = OUT / "dev_v3.json", OUT / "dev_v3.md"
ROLES = T.OUT / "llm_roles"
SHORT = R.SHORT
ARC_ARMS = ("v2", "v2_amls", "v3", "v3_llm", "v3_hard")
NOT_HEURISTIC = ("random", "cold")
HOLDOUT_CORNERS = ("uniform", "flat", "data")          # corners that need neither roles nor structures


def arc_cfg(arm: str) -> A.ARCConfig:
    return {"v2": A.preset("v2"), "v2_amls": A.preset("v2-amls"), "v3": A.preset("v3"), "v3_llm": A.preset("v3"),
            "v3_hard": A.preset("v3", eta_dec=float("inf"))}[arm]


# ------------------------------------------------------------------------------------------------ ARC arms
def run_campaigns(tm, cfg, y, rel, budget, seeds):
    Na = len(y)
    cache, st, first = {}, [], []
    for s in range(seeds):
        order = np.random.default_rng(s).permutation(Na)
        meas = []
        for _ in range(min(budget, Na)):
            k = tuple(meas)
            if k not in cache:
                cache[k] = A.acquire(tm, meas, y[meas], cfg.acquisition)
            meas.append(TB.pick(cache[k], meas, order))
        st.append(SE.steps(rel[meas], budget))
        first.append(float(rel[meas[0]]))
    return st, first


def arc_job(args):
    tb, ti, arms, rho_llm = args
    warnings.simplefilter("ignore", RuntimeWarning)
    t0 = time.time()
    d = R.table_data(tb)
    cs, basis = d["cs"], d["basis"]
    t = cs[ti]
    budget, seeds = SE.BUDGET[tb], SE.SEEDS[tb]
    src = [i for i in range(len(cs)) if i != ti and not d["const"][i]]
    Dt = d["D"].restrict(src, ti)
    Y = d["Y"][src]
    need_held = any(a.startswith("v3") for a in arms) or basis.m >= 2
    held = A.nested_loso(Y, basis, Dt, A.preset("v2")) if need_held else None
    votes = A.load_role_votes(tb, ROLES)
    avail = d["idx"][ti]
    y, rel = t.y, t.rel
    out = {"target": t.name, "n_sources": len(src), "res": {}, "sec_held": round(time.time() - t0, 1)}
    for arm in arms:
        t1 = time.time()
        cfg = arc_cfg(arm)
        kw = {"votes": votes, "rho": rho_llm} if arm == "v3_llm" else {}
        arc = A.ARCGP(basis, cfg).fit(Y, Dt, walk_cap=budget + 1, held=held, **kw)
        tm = arc.target_model(avail)
        pm = tm.prior_mean()
        o0 = np.argsort(-pm, kind="stable")
        hit = np.where(rel[o0] >= 0.95)[0]
        walk = int(hit[0] + 1) if len(hit) and hit[0] < budget else budget + 1
        st, first = run_campaigns(tm, cfg, y, rel, budget, seeds)
        r = {"steps": float(np.mean(st)), "per_seed": st, "walk": walk, "first_rel": float(np.mean(first)),
             "n_structures": tm.n_structures, "sec": round(time.time() - t1, 1)}
        if arc.gate_weights:
            r["gate"] = arc.gate_weights
        if arc.decision is not None:
            dd = arc.decision
            r["decision"] = {k: dd[k] for k in ("eta", "K", "n", "map", "map_w", "map_loss", "min_mean_walk", "ess",
                                                "kept_mass")}
            r["decision"]["marginals"] = {tn: {h: round(p, 4) for h, p in m.items() if p >= 0.01}
                                          for tn, m in dd["marginals"].items()}
        if arm == "v3_llm":
            r["rho"] = rho_llm
        out["res"][arm] = r
    out["sec"] = round(time.time() - t0, 1)
    return out


# ------------------------------------------------------------------------------------------------ corners
def corner_arms(tb: str, cs) -> dict:
    """Recorded heuristic arm name -> CornerSpec (without the form), mirroring seq_eval.build_arms."""
    attrs = tuple(T.ATTRS[tb])
    arms = {"uniform": A.corner_spec("uniform"), "flat": A.corner_spec("flat", attrs=attrs),
            "data": A.corner_spec("data", attrs=attrs), "chem_role": A.corner_spec("route", route=T.chem_route(tb))}
    if tb in T.HTE3_RULES and T.HTE3_RULES[tb] != T.chem_route(tb):
        arms["hte3_rule"] = A.corner_spec("route", route=dict(T.HTE3_RULES[tb]))
    for m, tbs in K.llm_routes().items():
        if tb in tbs:
            arms[f"llm_role:{m}"] = A.corner_spec("route", route={f: a for f, a in tbs[tb].items() if a is not None})
    sims = {"tanimoto": K.tanimoto_matrices(cs)[0], "dft": K.dft_matrix(cs), "text": K.text_matrix(cs)}
    for nm, M in sims.items():
        if M is not None:
            arms[nm] = (A.corner_spec("similarity"), M)
    return arms


def corner_job(args):
    tb, ti, name = args
    warnings.simplefilter("ignore", RuntimeWarning)
    d = R.table_data(tb)
    cs, basis = d["cs"], d["basis"]
    t = cs[ti]
    budget, seeds = SE.BUDGET[tb], SE.SEEDS[tb]
    base, form = (name[:-5], "main") if name.endswith("|main") else (name, "gate")
    spec = corner_arms(tb, cs)[base]
    sim = None
    if isinstance(spec, tuple):
        spec, sim = spec
    spec = A.CornerSpec(**{**spec.__dict__, "form": form if basis.m > 1 else "main"})
    attrs = {a: [c.attrs[a] for c in cs] for a in T.ATTRS[tb]}
    co = A.Corner(spec, basis, d["Y"], attrs, sim, d["idx"])
    src = [i for i in range(len(cs)) if i != ti]                  # seq_eval: every other campaign
    prior, used, _ = co.target_prior(ti, src)
    rel = t.rel
    st = [SE.steps(rel[co.campaign(ti, src, rel, budget, s, prior)], budget) for s in range(seeds)]
    return {"target": t.name, "arm": name, "steps": float(np.mean(st)), "per_seed": st, "form": used}


# ------------------------------------------------------------------------------------------------ references
def refs(tb: str) -> dict:
    seq = json.loads((T.OUT / "seq" / f"{tb}.json").read_text())
    tbo = json.loads((T.OUT / "transfer_bo.json").read_text())["tables"][tb]
    out = {}
    for r in seq["rows"]:
        for a, v in r["res"].items():
            out.setdefault(a, {})[r["target"]] = v["steps"]
        for a, f in r["form"].items():
            out.setdefault("_form:" + a, {})[r["target"]] = f
    for r in tbo["rows"]:
        for a in ("rgpe", "mtgp"):
            out.setdefault(a, {})[r["target"]] = r["res"][a]["steps"]
    return out


def heuristic_names(rf: dict) -> list:
    return [a for a in rf if not a.startswith("_form:") and a not in NOT_HEURISTIC + ("rgpe", "mtgp")]


def boot_p(dd, rng) -> float:
    return R.boot_p(np.asarray(dd, float), rng)


def holm(items: list) -> list:
    """items: list of p; returns Holm-adjusted p in the same order."""
    order = sorted(range(len(items)), key=lambda i: items[i])
    m, run, out = len(items), 0.0, [1.0] * len(items)
    for k, i in enumerate(order):
        run = max(run, min(1.0, (m - k) * items[i]))
        out[i] = run
    return out


def rho_eb() -> dict:
    """Leave-one-table-out empirical-Bayes trust for the inclusion tilt (records: full-table Stage-1 evidence of every
    voted main term of the other tables, v2 lattice)."""
    recs = {}
    cfg = A.preset("v2")
    for tb in T.TABLES:
        d = R.table_data(tb)
        src = [i for i in range(len(d["cs"])) if not d["const"][i]]
        Dall = d["D"].restrict(src)
        arc = A.ARCGP(d["basis"], A.preset("v2", gate="none")).fit(d["Y"][src], Dall)
        votes = A.load_role_votes(tb, ROLES)
        recs[tb] = [(f.hyps, f.log_ev, votes[f.term.name]) for f in arc.fits
                    if f.term.kind == "main" and f.term.name in votes]
    del cfg
    out = {}
    for tb in T.TABLES:
        rr = [r for t2 in T.TABLES if t2 != tb for r in recs[t2]]
        rho, deg = A.fit_rho(rr)
        out[tb] = {"rho": rho, "degenerate": deg}
    return out


# ------------------------------------------------------------------------------------------------ summary
def summarise(tb: str, arc_rows: list, corner_rows: list) -> dict:
    rng = np.random.default_rng(0)
    prng = np.random.default_rng(1)
    rf = refs(tb)
    names = [r["target"] for r in arc_rows] if arc_rows else sorted({r["target"] for r in corner_rows})
    heur = heuristic_names(rf)
    out = {"table": tb, "budget": SE.BUDGET[tb], "seeds": SE.SEEDS[tb], "n": len(names), "arms": {}, "refs": {},
           "paired": {}, "corners": {}}
    for a in heur + ["rgpe", "mtgp", "random", "cold"]:
        w = np.array([rf[a][nm] for nm in names])
        out["refs"][a] = {"mean": float(w.mean()), "ci": SE.boot(w, rng)}
    arms = [a for a in ARC_ARMS if arc_rows and a in arc_rows[0]["res"]]
    for a in arms:
        v = np.array([r["res"][a]["steps"] for r in arc_rows])
        e = {"mean": float(v.mean()), "ci": SE.boot(v, rng), "per_campaign": v.tolist(),
             "walk": float(np.mean([r["res"][a]["walk"] for r in arc_rows])),
             "first_rel": float(np.mean([r["res"][a]["first_rel"] for r in arc_rows]))}
        out["arms"][a] = e
        out["paired"][a] = {}
        for ref in heur + ["rgpe", "mtgp"]:
            w = np.array([rf[ref][nm] for nm in names])
            dd = v - w
            out["paired"][a][ref] = {"d": float(dd.mean()), "ci": SE.boot(dd, rng), "p": boot_p(dd, prng),
                                     "n_fewer": int((dd < 0).sum()), "n_more": int((dd > 0).sum()),
                                     "n_tie": int((dd == 0).sum())}
    # target check: v3 (and v2) vs the best heuristic arm
    best = min(heur, key=lambda a: out["refs"][a]["mean"])
    gated = [a for a in heur if not a.endswith("|main")]
    best_g = min(gated, key=lambda a: out["refs"][a]["mean"])
    out["best_heuristic"] = {"arm": best, "mean": out["refs"][best]["mean"],
                             "best_gated_arm": best_g, "best_gated_mean": out["refs"][best_g]["mean"]}
    out["target_check"] = {a: {"d_best": out["arms"][a]["mean"] - out["refs"][best]["mean"],
                               "met": bool(out["arms"][a]["mean"] - out["refs"][best]["mean"] <= 0.3 + 1e-9),
                               "d_best_gated": out["arms"][a]["mean"] - out["refs"][best_g]["mean"]} for a in arms}
    # selected structures (v3 variants)
    for a in [x for x in arms if x.startswith("v3")]:
        maps, mw, pt = {}, [], {}
        for r in arc_rows:
            dd = r["res"][a]["decision"]
            key = "; ".join(f"{k}={v}" for k, v in dd["map"].items())
            maps[key] = maps.get(key, 0) + 1
            mw.append(dd["map_w"])
            for tn, m in dd["marginals"].items():
                if " x " in tn:                                    # interaction terms only
                    pt.setdefault(tn, []).append(m.get("transfer", 0.0))
        out["arms"][a]["selected"] = {"map_counts": dict(sorted(maps.items(), key=lambda kv: -kv[1])),
                                      "mean_map_weight": float(np.mean(mw)),
                                      "mean_p_transfer": {k: float(np.mean(v)) for k, v in pt.items()},
                                      "eta": float(np.mean([r["res"][a]["decision"]["eta"] for r in arc_rows])),
                                      "K": int(arc_rows[0]["res"][a]["decision"]["K"]),
                                      "ess": float(np.mean([r["res"][a]["decision"]["ess"] for r in arc_rows]))}
    for a in [x for x in arms if x.startswith("v2")]:
        g = {}
        for r in arc_rows:
            for k, w in r["res"][a].get("gate", {}).items():
                g.setdefault(k, []).append(w)
        out["arms"][a]["gate_mean"] = {k: float(np.mean(v)) for k, v in g.items()}
    # corner reproduction
    by = {}
    for r in corner_rows:
        by.setdefault(r["arm"], {})[r["target"]] = r
    for arm, rows in by.items():
        nm = [x for x in names if x in rows]
        v = np.array([rows[x]["steps"] for x in nm])
        w = np.array([rf[arm][x] for x in nm])
        fm = [rows[x]["form"] == rf["_form:" + arm][x] for x in nm]
        out["corners"][arm] = {"mean": float(v.mean()), "recorded": float(w.mean()), "max_abs_diff": float(np.abs(v - w).max()),
                               "n_equal": int((v == w).sum()), "n": len(nm), "form_agree": int(sum(fm))}
    return out


def holdout_reference(res: dict) -> dict:
    """Pre-declared rule (written before any holdout run): among the corners applicable to every holdout
    (uniform, flat, data) x (gated, main-only), the one with the lowest mean rank over T1-T5 (recorded means); ties by
    the lower mean of steps / best-heuristic steps."""
    cands = [a for c in HOLDOUT_CORNERS for a in (c, c + "|main")]
    ranks, ratio = {a: [] for a in cands}, {a: [] for a in cands}
    for tb, s in res["tables"].items():
        m = {a: s["refs"][a]["mean"] for a in cands}
        order = sorted(cands, key=lambda a: m[a])
        for a in cands:
            ranks[a].append(np.mean([i + 1 for i, b in enumerate(order) if abs(m[b] - m[a]) < 1e-12]))
            ratio[a].append(m[a] / s["best_heuristic"]["mean"])
    score = {a: (float(np.mean(ranks[a])), float(np.mean(ratio[a]))) for a in cands}
    best = min(cands, key=lambda a: score[a])
    return {"rule": holdout_reference.__doc__.strip(), "scores": score, "chosen": best}


def fmt(e):
    return f"{e['mean']:.2f} [{e['ci'][0]:.2f}, {e['ci'][1]:.2f}]"


def fmt_d(p):
    star = "" if p.get("p_holm", 1.0) < 0.05 else " n.s."
    return f"{p['d']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}]{star}"


def write_md(res: dict):
    tbs = list(res["tables"])
    L = ["# ARC-GP v2 / v3: development run on T1-T5 (post hoc)", "",
         "Generated by `scripts/arcgp/run_dev.py`. **Development, post hoc**: T1-T5 motivated every v2 change "
         "(DIAGNOSIS_v2) and were seen before v3 was written; nothing here certifies a method. v3's eta was fixed by a "
         "stated rule (eta = sqrt(8 log K / n)) before this run; no setting was changed after it. Protocol: leave-one-"
         "task-out, budgets / seeds / metric of `seq_eval.py`; per-campaign means over seeds; 95% campaign-bootstrap "
         "CIs (4000). Lower is better.", ""]
    hdr = "| arm | " + " | ".join(f"{SHORT[tb]} {tb} (n={res['tables'][tb]['n']})" for tb in tbs) + " |"
    L += ["## Means", "", hdr, "|---|" + "---|" * len(tbs)]
    arms = [a for a in ARC_ARMS if all(a in res["tables"][tb]["arms"] for tb in tbs)]
    for a in arms:
        L.append(f"| **{a}** | " + " | ".join(fmt(res["tables"][tb]["arms"][a]) for tb in tbs) + " |")
    L.append("| best heuristic (recorded) | " + " | ".join(
        f"{res['tables'][tb]['best_heuristic']['mean']:.2f} ({res['tables'][tb]['best_heuristic']['arm']})" for tb in tbs) + " |")
    for a in ("rgpe", "mtgp"):
        L.append(f"| {a} | " + " | ".join(fmt(res["tables"][tb]["refs"][a]) for tb in tbs) + " |")
    L += ["", "## Target check: arm - best heuristic arm <= +0.3", "",
          "| arm | " + " | ".join(SHORT[tb] for tb in tbs) + " | met |", "|---|" + "---|" * (len(tbs) + 1)]
    for a in arms:
        tc = [res["tables"][tb]["target_check"][a] for tb in tbs]
        L.append(f"| {a} | " + " | ".join(f"{x['d_best']:+.2f}{' ok' if x['met'] else ''}" for x in tc) +
                 f" | {sum(x['met'] for x in tc)}/{len(tc)} |")
    L += ["", "Best arm = minimum over every recorded heuristic arm (gated and main-only forms, all oracles); "
          "best gated arm in parentheses of the JSON (`best_gated_arm`).", ""]
    for a in arms:
        L += [f"## Paired differences: {a} minus reference", "",
              "Mean [95% CI]; 'n.s.' = Holm-adjusted bootstrap p >= 0.05 (family: every reference x 5 tables for this "
              "arm).", "", "| reference | " + " | ".join(SHORT[tb] for tb in tbs) + " |", "|---|" + "---|" * len(tbs)]
        allref = []
        for tb in tbs:
            for ref in res["tables"][tb]["paired"][a]:
                if ref not in allref:
                    allref.append(ref)
        for ref in allref:
            cells = [fmt_d(res["tables"][tb]["paired"][a][ref]) if ref in res["tables"][tb]["paired"][a] else "-"
                     for tb in tbs]
            L.append(f"| {ref} | " + " | ".join(cells) + " |")
        L.append("")
    L += ["## Structures selected by v3 (MAP structure of the Gibbs weights; counts over LOTO targets)", ""]
    for a in [x for x in arms if x.startswith("v3")]:
        L.append(f"### {a}")
        L.append("")
        for tb in tbs:
            s = res["tables"][tb]["arms"][a]["selected"]
            top = list(s["map_counts"].items())[:3]
            L.append(f"- **{SHORT[tb]}** (K = {s['K']}, mean eta {s['eta']:.2f}, mean MAP weight "
                     f"{s['mean_map_weight']:.2f}, ESS {s['ess']:.1f}): " +
                     "; ".join(f"`{k}` x{v}" for k, v in top) +
                     ("; P(transfer) " + ", ".join(f"{k} {v:.2f}" for k, v in s["mean_p_transfer"].items())
                      if s["mean_p_transfer"] else ""))
        L.append("")
    L += ["## v2 interaction gate weights (mean over targets)", ""]
    for a in [x for x in arms if x.startswith("v2")]:
        L.append(f"- {a}: " + "; ".join(f"{SHORT[tb]} " + ", ".join(f"{k} {v:.2f}" for k, v in
                                                                    res["tables"][tb]["arms"][a]["gate_mean"].items())
                                       for tb in tbs if res["tables"][tb]["arms"][a]["gate_mean"]))
    L += ["", "## Heuristic arms reproduced as ARC-GP corners", "",
          "Each recorded arm re-run through `arcgp.Corner` (source weights in a BLUP limit, transfer form, ridge "
          "Stage 2 in GP form, relative observations, harness tie-break). Columns: corner mean / recorded mean / "
          "campaigns with identical steps / max |diff| / transfer form agreeing.", "",
          "| arm | " + " | ".join(SHORT[tb] for tb in tbs) + " |", "|---|" + "---|" * len(tbs)]
    allc = []
    for tb in tbs:
        for c in res["tables"][tb]["corners"]:
            if c not in allc:
                allc.append(c)
    for c in allc:
        cells = []
        for tb in tbs:
            x = res["tables"][tb]["corners"].get(c)
            cells.append("-" if x is None else f"{x['mean']:.2f} / {x['recorded']:.2f} / {x['n_equal']}/{x['n']} / "
                                               f"{x['max_abs_diff']:.2f} / {x['form_agree']}")
        L.append(f"| {c} | " + " | ".join(cells) + " |")
    if "holdout_reference" in res:
        h = res["holdout_reference"]
        L += ["", "## Pre-declared holdout comparator", "", h["rule"], "",
              "Scores (mean rank, mean ratio to best): " + ", ".join(f"{k} {v[0]:.1f}/{v[1]:.2f}" for k, v in h["scores"].items()),
              "", f"Chosen: **{h['chosen']}**."]
    if "rho_eb" in res:
        L += ["", "LLM trust rho (LOTO empirical Bayes; default 0.25 if degenerate): " +
              ", ".join(f"{SHORT[tb]} {v['rho']:.2f}{' (deg.)' if v['degenerate'] else ''}" for tb, v in res["rho_eb"].items())]
    L += ["", THEORY]
    OUT_MD.write_text("\n".join(L) + "\n")


THEORY = """## Theory hook for v3 (stated, not proven here)

Setting. A finite structure set S (support of every main term x transfer form of every interaction term; K = |S|), a
prior pi (size prior x 1/2 per interaction term, optionally LLM-tilted), and for every held-out source s a loss
l_s(S) = (min(walk_s(S), B + 1) - 1) / B in [0, 1], where walk_s(S) is the expected position of s's first near-optimal
cell when s is visited in the order of S's zero-shot mean fitted on the other sources. v3 uses the Gibbs posterior
rho_eta(S) ∝ pi(S) exp(-eta sum_s l_s(S)) with eta = sqrt(8 log K / n).

1. **Generalised Bayes (Bissiri, Holmes & Walker 2016, JRSS-B).** If the target of inference is the structure that
   minimises the expected decision loss on a new task, S* = argmin_S E_task[l(S)], the coherent update of a prior
   belief pi by data is pi(S) exp(-eta sum_s l_s(S)). The evidence weights of v2 are the special case
   l = -log p(source contrasts | S); they target the Kullback-Leibler projection of the source data (the bulk of the
   response surface), which on these tables is not the decision-optimal structure (DIAGNOSIS_v2 §2.2, §4). v3 keeps
   the likelihood for everything *within* a structure (kriging weights, simplex weights, scale) and changes only the
   loss that weights structures.
2. **PAC-Bayes / exponential weights (Catoni 2007; McAllester 1999; Cesa-Bianchi & Lugosi 2006, Thm 2.2).** For n
   i.i.d. held-out tasks and losses in [0, 1], with probability >= 1 - delta, for every rho:
   E_rho R <= E_rho R_n + eta/8 + (KL(rho || pi) + log(1/delta)) / (eta n), R_n = mean held-out loss. The right side is
   minimised over rho by rho_eta; with KL <= log K, eta = sqrt(8 log K / n) gives
   E_rho R <= min_S R_n(S) + sqrt(log K / (2 n)) + log(1/delta) / sqrt(8 n log K). The same eta minimises the
   exponential-weights regret bound log K / eta + eta n / 8. This is the stated rule; it was fixed before the
   development run and is not tuned.
3. **Consistency of selection by held-out decision loss.** For fixed finite S and i.i.d. tasks, eta_n n -> infinity
   (here eta_n n = sqrt(8 n log K)) makes rho concentrate on argmin_S R(S), the decision-risk minimiser, even when every
   member is misspecified; evidence-based selection concentrates on the KL projection instead (Theorem 1, remark a).
   Caveats: leave-one-source-out losses are exchangeable but not independent (each inner fit shares n - 2 sources), so
   the bound is exact only for a validation split; with near-ties between structures (e.g. nested correct supports,
   Shao 1993) rho splits its mass, which changes the mixture mean little.
4. **The gates are the 0/1 limits.** For finite S and pi > 0, lim_{eta -> inf} rho_eta(S) =
   pi(S) 1[S in argmin L] / pi(argmin L) (`gibbs_weights(eta=inf)`). The transfer-form gate (ChemHarness.select_form)
   is this limit on S = {main, full, hybrid} (one form for all interaction terms) with uniform pi, loss = -(LOO top-5
   mean relative outcome) and a first-in-order tie-break; the structure gate (GatedStructure) is the limit on
   S_f = {proposal, fallback} per factor with loss = -(LOO main-effect profile correlation), ties to the proposal.
   Verified in tests: test_corner_priors_equal_heuristic_priors, test_structure_gate_and_data_corner_weights,
   test_gibbs_limits. v3 replaces their ad hoc losses by the metric itself, their 2-3 candidates by the full lattice x
   form space, and the hard limit by the PAC-Bayes temperature.
5. **Safety is unchanged.** The cold-start structure keeps mass eps0 and the target re-weights structures by its own
   likelihood, so Theorem 3(b) (mixture log loss <= cold start + log(1/eps0)) holds: it needs only fixed prior mass on
   S_bot, whatever source-side rule produced the other weights.
"""


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=list(T.TABLES))
    ap.add_argument("--arms", nargs="+", default=list(ARC_ARMS))
    ap.add_argument("--corners", action="store_true", help="also re-run every recorded heuristic arm as a corner")
    ap.add_argument("--no-arc", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=None, help="smoke test: first n targets, not saved")
    ap.add_argument("--merge", action="store_true", help="merge into an existing dev_v3.json")
    ap.add_argument("--report-only", action="store_true", help="rewrite dev_v3.md from dev_v3.json")
    a = ap.parse_args()
    warnings.simplefilter("ignore", RuntimeWarning)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.report_only:
        res = json.loads(OUT_JSON.read_text())
        for tb, raw in res["raw"].items():                  # re-summarise from the stored raw rows (no re-run)
            keep = {k: res["tables"][tb]["paired"][k] for k in res["tables"][tb]["paired"]}
            res["tables"][tb] = summarise(tb, raw["arc"], raw["corners"])
            for arm, refs_ in keep.items():
                for ref, e in refs_.items():
                    if "p_holm" in e:
                        res["tables"][tb]["paired"][arm][ref]["p_holm"] = e["p_holm"]
        OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
        write_md(res)
        return
    ctx = mp.get_context("fork")
    res = json.loads(OUT_JSON.read_text()) if (a.merge and OUT_JSON.exists()) else {}
    res.setdefault("tables", {})
    res.setdefault("raw", {})
    res["config"] = {k: A.PRESETS[k] for k in ("v2", "v2-amls", "v3")}
    rho = rho_eb() if "v3_llm" in a.arms and not a.no_arc else res.get("rho_eb", {})
    if rho:
        res["rho_eb"] = rho
    for tb in a.tables:
        t0 = time.time()
        d = R.table_data(tb)
        n = len(d["cs"]) if a.limit is None else a.limit
        raw = res["raw"].setdefault(tb, {"arc": [], "corners": []})
        if not a.no_arc:
            jobs = [(tb, i, tuple(a.arms), rho.get(tb, {}).get("rho", 0.25)) for i in range(n)]
            with ctx.Pool(a.workers) as p:
                rows = p.map(arc_job, jobs, chunksize=1)
            if raw["arc"]:
                old = {r["target"]: r for r in raw["arc"]}
                for r in rows:
                    old.setdefault(r["target"], {"target": r["target"], "res": {}})["res"].update(r["res"])
                raw["arc"] = [old[k] for k in [r["target"] for r in rows]]
            else:
                raw["arc"] = rows
        if a.corners:
            rf = refs(tb)
            arms = [x for x in heuristic_names(rf)]
            with ctx.Pool(a.workers) as p:
                crow = p.map(corner_job, [(tb, i, nm) for nm in arms for i in range(n)], chunksize=2)
            raw["corners"] = crow
        s = summarise(tb, raw["arc"], raw["corners"])
        res["tables"][tb] = s
        msg = " ".join(f"{k} {v['mean']:.2f}" for k, v in s["arms"].items())
        if s["corners"]:
            msg += f" | corners equal {sum(c['n_equal'] for c in s['corners'].values())}/" \
                   f"{sum(c['n'] for c in s['corners'].values())}"
        print(f"[dev] {tb}: {msg}  best heur {s['best_heuristic']['arm']} {s['best_heuristic']['mean']:.2f}  "
              f"{time.time() - t0:.0f}s", flush=True)
    if a.limit is not None:
        print(json.dumps({tb: res["tables"][tb]["arms"] for tb in a.tables}, indent=0, default=str)[:3000])
        return
    # Holm per ARC arm over (references x tables)
    for arm in ARC_ARMS:
        items = [(tb, ref) for tb in res["tables"] for ref in res["tables"][tb]["paired"].get(arm, {})]
        if not items:
            continue
        adj = holm([res["tables"][tb]["paired"][arm][ref]["p"] for tb, ref in items])
        for (tb, ref), q in zip(items, adj):
            res["tables"][tb]["paired"][arm][ref]["p_holm"] = q
    if set(res["tables"]) == set(T.TABLES):
        res["holdout_reference"] = holdout_reference(res)
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    write_md(res)
    print("STAGE dev-done", flush=True)


if __name__ == "__main__":
    main()
