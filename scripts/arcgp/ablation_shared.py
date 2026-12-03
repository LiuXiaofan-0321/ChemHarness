"""ARC-GP per-term-routing ablation: does per-factor (per-term) routing carry v3's gains, or does the rest of the model?

The rest of the model = support lattice, closed-form evidence (kriging weights averaged over the simplex), decision-
focused structure weights, the per-term private (no-transfer) option, the Stage-2 target update and EI. Every arm below
is chemharness/arcgp.py's v3 code path (ARCGP.fit -> decision_weights -> StructurePlan -> TargetModel -> acquire) with
the structure space or the structure loss restricted (ARCConfig.main_share / main_private / struct_loss / terms):

  v3                    preset('v3'); re-run only to check that the generalised code path reproduces the stored rows
                        (dev_v3.json, holdout.json) seed by seed; not a new arm
  shared_support        every main term on ONE common support S (each main term S or private); kriging weights per term
                        inside S; K = ((|H| - 1)(2^m - 1) + 1) x 2^(#interactions); same eta rule with the arm's own K
  shared_no_private     one common support (S may be 'private' = all main terms private); no per-term opt-out
  shared_tied           one common support AND one common simplex posterior (tied_fit): identical source weights for
                        every main term (context-ICM on the main effects); no per-term opt-out
  shared_tied_evidence  shared_tied, structures weighted by Stage-1 evidence (eta = 1) instead of the walk loss
  v3_no_private         per-term supports without the per-term private option
  v3_evidence           v3's structure space weighted by Stage-1 evidence (eta = 1)
  v3_main               v3 with every interaction term private (no interaction transfer)
Interaction terms keep v3's transfer forms (private / transferred with their own evidence-averaged support) in every
arm except v3_main. On single-factor tables (T5, H2) every common-support arm equals v3 exactly (unit-tested).

Protocol: development T1-T5 as run_dev (leave-one-task-out, non-constant other campaigns as sources, seq_eval budgets /
seeds / metric, transfer_bo.pick tie-break; post hoc); holdouts H1, H2, H2a, H3 as run_holdout (loaders, budgets,
5 seeds), run once under ablation_manifest.txt (PROTOCOL below). References: v2 / v3_hard / v3_llm (dev_v3.json), the
pre-selected corner 'data' and RGPE (holdout.json), the contextual GP (contextual.json). Campaign-bootstrap CIs (4000).

Subcommands
  dev      run every arm on T1-T5; writes ablation_shared_dev.json (rows, hashed by the manifest) and
           ablation_shared.{json,md}
  freeze   writes ablation_manifest.txt (sha256 of code, data, the dev rows and the paired reference results; PROTOCOL)
  holdout  verifies the manifest, refuses if holdout rows exist, runs every arm once on H1, H2, H2a, H3
  report   rewrites ablation_shared.{json,md} from the stored rows

Usage: .venv/bin/python -I scripts/arcgp/ablation_shared.py dev --workers 8
       .venv/bin/python -I scripts/arcgp/ablation_shared.py freeze
       .venv/bin/python -I scripts/arcgp/ablation_shared.py holdout --workers 8
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import hashlib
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
import run_holdout as H  # noqa: E402
import run_loco as R  # noqa: E402
import seq_eval as SE  # noqa: E402
import tables as T  # noqa: E402
import transfer_bo as TB  # noqa: E402

from chemharness import arcgp as A  # noqa: E402

OUT = ROOT / "runs" / "results" / "arcgp"
OUT_JSON, OUT_MD = OUT / "ablation_shared.json", OUT / "ablation_shared.md"
DEV_ROWS = OUT / "ablation_shared_dev.json"
MANIFEST = OUT / "ablation_manifest.txt"
SHORT = {**R.SHORT, "H1": "H1", "H2": "H2", "H2a": "H2a", "H3": "H3"}

ARMS = {
    "v3": ("v3", {}),
    "shared_support": ("shared_support", {}),
    "shared_no_private": ("shared_no_private", {}),
    "shared_tied": ("shared_tied", {}),
    "shared_tied_evidence": ("shared_tied", {"struct_loss": "evidence"}),
    "v3_no_private": ("v3", {"main_private": False}),
    "v3_evidence": ("v3", {"struct_loss": "evidence"}),
    "v3_main": ("v3", {"terms": "main"}),
}
NEW = [a for a in ARMS if a != "v3"]
PRIMARY = ("shared_support", "shared_tied")             # the two routing ablations (holdout test family)
FAMILY = ("H1", "H2", "H3")
CHAIN = (("v3", "shared_support", "a1", "per-term support routing (hard)"),
         ("shared_support", "shared_no_private", "b", "per-term private option"),
         ("shared_no_private", "shared_tied", "a2", "per-term simplex weights (soft routing)"),
         ("shared_tied", "shared_tied_evidence", "c", "decision (walk-loss) vs evidence structure weights"),
         ("shared_tied_evidence", "contextual_gp", "r", "rest: lattice/evidence BMA, ANOVA-term model, Stage 2 + EI "
                                                        "vs contextual GP"))
ALT = (("v3_no_private", "shared_no_private", "a1'", "support routing, no private option in either arm"),
       ("v3", "v3_no_private", "b'", "private option under per-term routing"),
       ("v3", "v3_evidence", "c'", "decision vs evidence weights in v3's own structure space"),
       ("v3", "v3_hard", "eta", "eta rule vs eta = inf (existing arm)"),
       ("v3", "v2", "v2", "v3 vs v2 (evidence BMA + CSL gate; existing arm)"),
       ("v3", "v3_main", "int", "interaction transfer forms vs all interactions private"),
       ("v3", "shared_tied", "a1+b+a2", "all per-term main-term structure (routing + private) at once"),
       ("v3_evidence", "shared_tied_evidence", "a(ev)", "all per-term main-term structure, evidence weights"))


def cfg_of(arm: str) -> A.ARCConfig:
    name, kw = ARMS[arm]
    return A.preset(name, **kw)


# ------------------------------------------------------------------------------------------------ one target
def job(args):
    kind, tb, ti, arms = args
    warnings.simplefilter("ignore", RuntimeWarning)
    t0 = time.time()
    if kind == "dev":
        d = R.table_data(tb)
        budget, seeds = SE.BUDGET[tb], SE.SEEDS[tb]
        src = [i for i in range(len(d["cs"])) if i != ti and not d["const"][i]]
    else:
        d = H.table_data(tb)
        budget, seeds = H.BUDGET[tb], 5
        src = [i for i in range(len(d["cs"])) if i != ti]
    cs, basis = d["cs"], d["basis"]
    t = cs[ti]
    Dt = d["D"].restrict(src, ti)
    Y = d["Y"][src]
    held = A.nested_loso(Y, basis, Dt, A.preset("v2"))
    avail = d["idx"][ti]
    y, rel = t.y, t.rel
    Na = len(y)
    out = {"target": t.name, "n_sources": len(src), "res": {}}
    for arm in arms:
        t1 = time.time()
        cfg = cfg_of(arm)
        arc = A.ARCGP(basis, cfg).fit(Y, Dt, walk_cap=budget + 1, held=held)
        tm = arc.target_model(avail)
        pm = tm.prior_mean()
        o0 = np.argsort(-pm, kind="stable")
        hit = np.where(rel[o0] >= 0.95)[0]
        walk = int(hit[0] + 1) if len(hit) and hit[0] < budget else budget + 1
        cache, st, rg, fr = {}, [], [], []
        for s in range(seeds):
            order = np.random.default_rng(s).permutation(Na)
            meas = []
            for _ in range(min(budget, Na)):
                k = tuple(meas)
                if k not in cache:
                    cache[k] = A.acquire(tm, meas, y[meas], cfg.acquisition)
                meas.append(TB.pick(cache[k], meas, order))
            st.append(SE.steps(rel[meas], budget))
            rg.append(H.regret(rel[meas], budget))
            fr.append(float(rel[meas[0]]))
        dd = arc.decision
        main = [f.term.name for f in arc.fits if f.term.kind == "main"]
        r = {"steps": float(np.mean(st)), "per_seed": st, "regret": float(np.mean(rg)), "first_rel": float(np.mean(fr)),
             "walk": walk, "n_structures": tm.n_structures, "sec": round(time.time() - t1, 2),
             "decision": {k: dd[k] for k in ("eta", "K", "n", "map", "map_w", "map_loss", "min_mean_walk", "ess",
                                             "kept_mass", "common_mass", "common_np_mass", "prior_common_mass",
                                             "prior_common_np_mass", "mean_walk_w")}}
        r["decision"]["marginals"] = {tn: {h: round(p, 4) for h, p in m.items() if p >= 0.01}
                                      for tn, m in dd["marginals"].items() if tn in main}
        r["decision"]["p_transfer"] = {tn: round(m.get("transfer", 0.0), 4) for tn, m in dd["marginals"].items()
                                       if tn not in main}
        out["res"][arm] = r
    out["sec"] = round(time.time() - t0, 1)
    return out


def run_rows(kind: str, tb: str, workers: int, limit=None) -> list:
    d = R.table_data(tb) if kind == "dev" else H.table_data(tb)
    n = len(d["cs"]) if limit is None else limit
    with mp.get_context("fork").Pool(workers) as p:
        return p.map(job, [(kind, tb, i, tuple(ARMS)) for i in range(n)], chunksize=1)


# ------------------------------------------------------------------------------------------------ references
def references(kind: str, tb: str) -> dict:
    """arm -> {target: steps} (and '_seeds:v3' -> per-seed steps of the stored v3 rows) from the frozen result files."""
    out = {}
    cg = json.loads((OUT / "contextual.json").read_text())
    out["contextual_gp"] = {r["target"]: r["steps"] for r in cg[kind]["rows"][tb]}
    if kind == "dev":
        rows = json.loads((OUT / "dev_v3.json").read_text())["raw"][tb]["arc"]
        for a in ("v3", "v2", "v2_amls", "v3_hard", "v3_llm"):
            out[a] = {r["target"]: r["res"][a]["steps"] for r in rows}
        out["_seeds:v3"] = {r["target"]: r["res"]["v3"]["per_seed"] for r in rows}
    else:
        rows = json.loads((OUT / "holdout.json").read_text())["tables"][tb]["rows"]
        for a in ("v3", "v2", "data", "rgpe"):
            if a in rows[0]["res"]:
                out[a] = {r["target"]: r["res"][a]["steps"] for r in rows}
        out["_seeds:v3"] = {r["target"]: r["res"]["v3"]["per_seed"] for r in rows}
    return out


# ------------------------------------------------------------------------------------------------ analysis
def _pair(a: np.ndarray, b: np.ndarray, rng, prng) -> dict:
    dd = a - b
    return {"d": float(dd.mean()), "ci": SE.boot(dd, rng), "p": R.boot_p(dd, prng), "n_fewer": int((dd < 0).sum()),
            "n_more": int((dd > 0).sum()), "n_tie": int((dd == 0).sum()), "identical": bool(np.all(dd == 0))}


def summarise(kind: str, tb: str, rows: list) -> dict:
    rng, prng = np.random.default_rng(0), np.random.default_rng(1)
    names = [r["target"] for r in rows]
    ref = references(kind, tb)
    steps = {a: np.array([r["res"][a]["steps"] for r in rows]) for a in ARMS}
    for a, m in ref.items():
        if not a.startswith("_"):
            steps.setdefault(a, np.array([m[nm] for nm in names]))
    rep = [r["res"]["v3"]["per_seed"] == ref["_seeds:v3"][r["target"]] for r in rows]
    out = {"n": len(rows), "factors": len(R.table_data(tb)["shape"]) if kind == "dev" else len(H.table_data(tb)["shape"]),
           "reproduction": {"v3_per_seed_equal": int(sum(rep)), "n": len(rep),
                            "v3_stored_mean": float(steps["v3"].mean())},
           "means": {}, "paired": {}, "chain": {}, "alt": {}, "diag": {}}
    for a, v in steps.items():
        out["means"][a] = {"mean": float(v.mean()), "ci": SE.boot(v, rng)}
        if a in ARMS:
            out["means"][a].update({k: float(np.mean([r["res"][a][k] for r in rows])) for k in ("walk", "first_rel",
                                                                                               "regret")})
    for a in [x for x in steps if x != "v3"]:
        out["paired"][a] = _pair(steps["v3"], steps[a], rng, prng)
    for left, right, key, lab in CHAIN:
        out["chain"][key] = {"from": left, "to": right, "label": lab, **_pair(steps[left], steps[right], rng, prng)}
    tot = steps["v3"] - steps["contextual_gp"]
    out["chain"]["total"] = {"from": "v3", "to": "contextual_gp", "label": "v3 - contextual GP",
                             **_pair(steps["v3"], steps["contextual_gp"], rng, prng)}
    assert np.isclose(sum(out["chain"][k]["d"] for k in ("a1", "b", "a2", "c", "r")), tot.mean())
    out["chain"]["a1+a2"] = {"label": "all per-term routing (a1 + a2)", **_pair(
        steps["v3"] - steps["shared_support"] + steps["shared_no_private"], steps["shared_tied"], rng, prng)}
    for left, right, key, lab in ALT:
        if left in steps and right in steps:
            out["alt"][key] = {"from": left, "to": right, "label": lab, **_pair(steps[left], steps[right], rng, prng)}
    # order-free 2 x 2 (Shapley) split of v3 - shared_tied_evidence into S = per-term main-term structure (v3 vs
    # shared_tied) and W = decision vs evidence weights; per-campaign Shapley values are linear in the steps
    v3, st, v3e, ste = steps["v3"], steps["shared_tied"], steps["v3_evidence"], steps["shared_tied_evidence"]
    z = np.zeros(len(v3))
    out["shapley"] = {
        "S": {"label": "per-term main-term structure (routing + private): 1/2[(v3 - shared_tied) + (v3_evidence - "
                       "shared_tied_evidence)]", **_pair(0.5 * ((v3 - st) + (v3e - ste)), z, rng, prng)},
        "W": {"label": "decision vs evidence weights: 1/2[(v3 - v3_evidence) + (shared_tied - shared_tied_evidence)]",
              **_pair(0.5 * ((v3 - v3e) + (st - ste)), z, rng, prng)},
        "SxW": {"label": "interaction: (v3 - shared_tied) - (v3_evidence - shared_tied_evidence)",
                **_pair((v3 - st) - (v3e - ste), z, rng, prng)},
        "rest": {"label": "shared_tied_evidence - contextual GP", **_pair(ste, steps["contextual_gp"], rng, prng)},
        "total": {"label": "v3 - contextual GP", **_pair(v3, steps["contextual_gp"], rng, prng)}}
    for a in ARMS:
        dg = [r["res"][a]["decision"] for r in rows]
        maps = {}
        for x in dg:
            kk = "; ".join(f"{k}={v}" for k, v in x["map"].items() if " x " not in k)
            maps[kk] = maps.get(kk, 0) + 1
        out["diag"][a] = {k: float(np.nanmean([x[k] for x in dg])) for k in
                          ("eta", "K", "map_w", "ess", "common_mass", "common_np_mass", "prior_common_mass",
                           "prior_common_np_mass", "mean_walk_w", "min_mean_walk")}
        out["diag"][a]["map_main_counts"] = dict(sorted(maps.items(), key=lambda kv: -kv[1])[:3])
    return out


def holm(ps: list) -> list:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    run, out = 0.0, [1.0] * len(ps)
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


def add_holm(block: dict, tables: tuple):
    items = [(tb, a) for tb in tables if tb in block["tables"] for a in PRIMARY]
    for (tb, a), q in zip(items, holm([block["tables"][tb]["paired"][a]["p"] for tb, a in items])):
        block["tables"][tb]["paired"][a]["p_holm"] = q
    block["holm_family"] = [f"v3 - {a} on {tb}" for tb, a in items]


# ------------------------------------------------------------------------------------------------ manifest
PROTOCOL = """\
ARC-GP per-term-routing ablation: holdout protocol (fixed after the development run on T1-T5 and before any ablation
arm was run on a holdout table)
Question: does per-term (per-factor) routing carry v3's gains, or does the rest of the model?
Arms (new; each run once on H1, H2, H2a, H3 with run_holdout's loaders, budgets 10 / 8 / 10 / 20, 5 seeds, every other
  task as a source, transfer_bo.pick tie-break; metric = steps to the first relative response >= 0.95, budget + 1 if
  never; secondary: mean simple regret, first-pick relative response, zero-shot walk):
  shared_support        preset('shared_support'): v3 with every main term on ONE common support (each main term that
                        support or private), per-term kriging weights inside it; same lattice, size prior, LOSO walk
                        loss, eta = sqrt(8 log K / n) with the arm's own K, Stage 2 and EI as v3.
  shared_no_private     preset('shared_no_private'): one common support, no per-term private option.
  shared_tied           preset('shared_tied'): one common support and one common simplex posterior (identical source
                        weights for every main term), no per-term private option.
  shared_tied_evidence  shared_tied with Stage-1 evidence weights (eta = 1) instead of the walk loss.
  v3_no_private         v3 without the per-term private option of the main terms.
  v3_evidence           v3's structure space with Stage-1 evidence weights (eta = 1).
  v3_main               v3 with every interaction term private.
  v3 is re-run only as a reproduction check of the stored holdout.json rows (must agree seed by seed); not a new arm.
By construction: on H2 (one factor) every common-support arm equals v3 exactly; on H2a (dictionary {0, I}, lattice
  {private, pool}) shared_support has v3's structure space. Per-term routing can matter only on H1 and H3.
Primary comparisons: d = v3 - shared_support and d = v3 - shared_tied on H1, H2, H3, paired by task; campaign-bootstrap
  95% CIs (4000 resamples) and two-sided bootstrap p; Holm over these 6 tests. H2a and every other comparison
  (other arms, the decomposition chain, references v2 / data / RGPE from holdout.json and the contextual GP from
  contextual.json) are descriptive (raw CIs). Faster / slower / tied task counts reported for every comparison.
Reading rule: per-term routing carries a measurable gain on a holdout table iff v3 - shared_support < 0 or
  v3 - shared_tied < 0 with Holm-adjusted p < 0.05. Otherwise no gain from per-term routing is claimed for that table.
Decomposition (descriptive): telescoping chain v3 -> shared_support (a1) -> shared_no_private (b) -> shared_tied (a2)
  -> shared_tied_evidence (c) -> contextual GP (r), per table; alternative orders as listed in ablation_shared.py ALT.
No re-runs after results are seen; a documented bug fix needs --rerun-reason and a new manifest (freeze --reason).
"""


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def manifest_files() -> list:
    extra = ["scripts/arcgp/ablation_shared.py", "tests/test_arcgp_shared.py", "scripts/arcgp/contextual_gp.py",
             "runs/results/arcgp/ablation_shared_dev.json", "runs/results/arcgp/holdout.json",
             "runs/results/arcgp/holdout_manifest.txt", "runs/results/arcgp/contextual.json",
             "runs/results/arcgp/contextual_manifest.txt"]
    return list(dict.fromkeys(H.CODE + extra + H.DATA))


def write_manifest(reason):
    L = ["# ARC-GP per-term-routing ablation manifest (sha256). Written by scripts/arcgp/ablation_shared.py freeze.",
         f"# created {time.strftime('%Y-%m-%d %H:%M:%S')}" + (f"; re-freeze reason: {reason}" if reason else ""),
         "# A new entry next to holdout_manifest.txt and contextual_manifest.txt (both left unchanged). chemharness/"
         "arcgp.py differs from the hash in those two manifests: the ablation options were added to decision_weights; "
         "v3 itself is reproduced seed by seed (checked on T1-T5 before this freeze and again in the holdout run).", ""]
    for f in manifest_files():
        L.append(f"{sha(ROOT / f)}  {f}")
    L += ["", PROTOCOL]
    MANIFEST.write_text("\n".join(L) + "\n")


def check_manifest():
    txt = MANIFEST.read_text()
    bad = []
    for line in txt.splitlines():
        parts = line.split("  ", 1)
        if len(parts) == 2 and len(parts[0]) == 64:
            if not (ROOT / parts[1]).exists() or sha(ROOT / parts[1]) != parts[0]:
                bad.append(parts[1])
    if bad:
        raise SystemExit(f"ablation manifest mismatch, refusing to run: {bad}")
    if PROTOCOL not in txt:
        raise SystemExit("protocol text changed since freeze, refusing to run")


# ------------------------------------------------------------------------------------------------ report
def _ci(e):
    return f"{e['mean']:.2f} [{e['ci'][0]:.2f}, {e['ci'][1]:.2f}]"


def _d(p, holm_=False):
    s = f"{p['d']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}]"
    if p.get("identical"):
        return s + " (identical)"
    s += f" (p {p['p']:.3f}" + (f"; Holm {p['p_holm']:.3f}" if holm_ and "p_holm" in p else "") + ")"
    return s


def _cnt(p):
    return f"{p['n_fewer']}/{p['n_more']}/{p['n_tie']}"


def block_md(kind: str, blk: dict) -> list:
    tbs = list(blk["tables"])
    L = []
    hdr = "| arm | " + " | ".join(f"{SHORT[tb]} (n={blk['tables'][tb]['n']}, m={blk['tables'][tb]['factors']})"
                                   for tb in tbs) + " |"
    L += ["### Steps to 95 % (mean [95% CI]; lower is better)", "", hdr, "|---|" + "---|" * len(tbs)]
    allarms = list(ARMS) + [a for a in blk["tables"][tbs[0]]["means"] if a not in ARMS]
    for a in allarms:
        cells = [_ci(blk["tables"][tb]["means"][a]) if a in blk["tables"][tb]["means"] else "-" for tb in tbs]
        L.append(f"| {'**' + a + '**' if a in ARMS else a + ' (stored)'} | " + " | ".join(cells) + " |")
    L += ["", "Reproduction check (re-run v3 = stored v3 seed by seed): " + ", ".join(
        f"{SHORT[tb]} {blk['tables'][tb]['reproduction']['v3_per_seed_equal']}/{blk['tables'][tb]['reproduction']['n']}"
        for tb in tbs), ""]
    L += ["### Paired differences v3 - arm", "",
          "d [95% CI] (bootstrap p; Holm for " + ("the pre-declared family" if kind == "holdout" else
                                                   "shared_support / shared_tied over T1-T5, post hoc") +
          "); counts = v3 faster / slower / tied (tasks). '(identical)' = equal on every task.", "",
          "| arm | " + " | ".join(SHORT[tb] for tb in tbs) + " |", "|---|" + "---|" * len(tbs)]
    for a in [x for x in allarms if x != "v3"]:
        cells = []
        for tb in tbs:
            p = blk["tables"][tb]["paired"].get(a)
            cells.append("-" if p is None else f"{_d(p, a in PRIMARY)} {_cnt(p)}")
        L.append(f"| {a} | " + " | ".join(cells) + " |")
    L += ["", "### Telescoping decomposition of v3 - contextual GP (per table)", "",
          "Each row is the paired difference between consecutive arms (left minus right; negative = the left arm, which "
          "has the component, needs fewer steps). Rows a1..r sum to the total exactly.", "",
          "| step | component | " + " | ".join(SHORT[tb] for tb in tbs) + " |", "|---|---|" + "---|" * len(tbs)]
    for key in ("a1", "b", "a2", "c", "r", "total", "a1+a2"):
        c0 = blk["tables"][tbs[0]]["chain"][key]
        lab = f"{c0.get('from', '')} - {c0.get('to', '')}" if "from" in c0 else ""
        L.append(f"| {key} {lab} | {c0['label']} | " + " | ".join(
            f"{_d(blk['tables'][tb]['chain'][key])} {_cnt(blk['tables'][tb]['chain'][key])}" for tb in tbs) + " |")
    L += ["", "Alternative orders / contexts:", "", "| contrast | meaning | " + " | ".join(SHORT[tb] for tb in tbs) + " |",
          "|---|---|" + "---|" * len(tbs)]
    for key, *_ in [(k,) for _, _, k, _ in ALT]:
        c0 = next((blk["tables"][tb]["alt"].get(key) for tb in tbs if key in blk["tables"][tb]["alt"]), None)
        if c0 is None:
            continue
        L.append(f"| {key}: {c0['from']} - {c0['to']} | {c0['label']} | " + " | ".join(
            (f"{_d(blk['tables'][tb]['alt'][key])} {_cnt(blk['tables'][tb]['alt'][key])}"
             if key in blk["tables"][tb]["alt"] else "-") for tb in tbs) + " |")
    L += ["", "Order-free 2 x 2 (Shapley) split: S = per-term main-term structure, W = decision vs evidence weights; "
          "S + W + rest = total.", "", "| part | meaning | " + " | ".join(SHORT[tb] for tb in tbs) + " |",
          "|---|---|" + "---|" * len(tbs)]
    for key in ("S", "W", "SxW", "rest", "total"):
        c0 = blk["tables"][tbs[0]]["shapley"][key]
        L.append(f"| {key} | {c0['label']} | " + " | ".join(
            f"{_d(blk['tables'][tb]['shapley'][key])} {_cnt(blk['tables'][tb]['shapley'][key])}" for tb in tbs) + " |")
    L += ["", "### How much of v3's structure weight uses per-term routing", "",
          "Mean over targets of the Gibbs-weight mass on structures whose main terms all share one support ('common'), "
          "or whose non-private main terms share one support ('common, non-private' = the shared_support space); prior "
          "mass in parentheses. Effective number of structures (ESS) and eta of each arm.", "",
          "| table | v3 common | v3 common, non-private | v3 ESS / K | shared_support ESS / K | shared_tied ESS / K |",
          "|---|---|---|---|---|---|"]
    for tb in tbs:
        g = blk["tables"][tb]["diag"]
        v = g["v3"]
        L.append(f"| {SHORT[tb]} | {v['common_mass']:.3f} ({v['prior_common_mass']:.3f}) | {v['common_np_mass']:.3f} "
                 f"({v['prior_common_np_mass']:.3f}) | {v['ess']:.1f} / {v['K']:.0f} | "
                 f"{g['shared_support']['ess']:.1f} / {g['shared_support']['K']:.0f} | "
                 f"{g['shared_tied']['ess']:.1f} / {g['shared_tied']['K']:.0f} |")
    L += ["", "Most frequent MAP main-term structures (counts over targets):", ""]
    for tb in tbs:
        g = blk["tables"][tb]["diag"]
        L.append(f"- **{SHORT[tb]}** v3: " + "; ".join(f"`{k}` x{v}" for k, v in g["v3"]["map_main_counts"].items()) +
                 " | shared_support: " + "; ".join(f"`{k}` x{v}" for k, v in
                                                   g["shared_support"]["map_main_counts"].items()))
    return L


def write_md(res: dict):
    L = ["# Does per-term routing carry ARC-GP's gains? Shared-support ablations of v3", "",
         "Generated by `scripts/arcgp/ablation_shared.py`. Every arm is the v3 code path of `chemharness/arcgp.py` with "
         "the structure space or structure loss restricted (`ARCConfig.main_share`, `main_private`, `struct_loss`, "
         "`terms`):", "",
         "- **shared_support**: every main term on one common support S (each main term S or private); kriging "
         "weights per term inside S; same lattice, size prior, LOSO walk loss, eta rule (with the arm's own K), "
         "Stage 2, EI.",
         "- **shared_no_private**: one common support (S = private means all main terms private); no per-term opt-out.",
         "- **shared_tied**: one common support and one common simplex posterior: identical source weights for every "
         "main term (a context-ICM on the main effects); no per-term opt-out.",
         "- **shared_tied_evidence**: shared_tied weighted by Stage-1 evidence (eta = 1) instead of the walk loss.",
         "- **v3_no_private**, **v3_evidence**, **v3_main**: v3 without the per-term private option / with evidence "
         "weights / with every interaction private.",
         "", "Interaction terms keep v3's transfer forms in every arm except v3_main. On single-factor tables (T5, H2) "
         "every common-support arm equals v3 exactly (unit-tested; shown as 'identical'). Protocol: development T1-T5 "
         "as `run_dev.py` (post hoc: T1-T5 shaped v3); holdouts as `run_holdout.py`, run once under "
         "`ablation_manifest.txt`. Campaign-bootstrap 95% CIs (4000). LOSO targets share sources, so the bootstrap "
         "treats dependent tasks as independent (CIs are optimistic).", ""]
    if "dev" in res:
        L += ["## Development tables T1-T5 (post hoc)", "",
              f"Holm family (post hoc, development): {', '.join(res['dev']['holm_family'])}.", ""] + \
            block_md("dev", res["dev"]) + [""]
    if "holdout" in res:
        h = res["holdout"]
        L += ["## Holdout tables (new arms run once under ablation_manifest.txt)", "",
              f"Pre-declared test family (Holm): {', '.join(h['holm_family'])}. H2a is descriptive.", ""]
        L += block_md("holdout", h) + [""]
        if h.get("deviations"):
            L += ["Disclosures: " + " ".join(h["deviations"]), ""]
    if res.get("reading"):
        L += ["## Reading (rule-based, regenerated)", ""] + [f"- {x}" for x in res["reading"]] + [""]
    if res.get("summary_note"):
        L += ["## Summary (hand-written after the holdout run; not regenerated)", ""] + \
             [f"- {x}" for x in res["summary_note"]] + [""]
    OUT_MD.write_text("\n".join(L) + "\n")


def reading(res: dict) -> list:
    out = []
    for kind in ("dev", "holdout"):
        if kind not in res:
            continue
        for tb, s in res[kind]["tables"].items():
            for a in PRIMARY:
                p = s["paired"][a]
                if p["identical"]:
                    out.append(f"{kind} {tb}: v3 - {a} = 0 on every task (identical by construction or in effect).")
                    continue
                sig = (f"Holm p = {p['p_holm']:.3f}" if "p_holm" in p else
                       ("CI excludes 0" if p["ci"][1] < 0 or p["ci"][0] > 0 else "CI includes 0"))
                out.append(f"{kind} {tb}: v3 - {a} = {p['d']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}] ({sig}); "
                           f"v3 faster on {p['n_fewer']}, slower on {p['n_more']}, tied on {p['n_tie']}.")
    return out


def save(res: dict):
    res["reading"] = reading(res)
    OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    write_md(res)


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    dv = sub.add_parser("dev")
    dv.add_argument("--workers", type=int, default=8)
    dv.add_argument("--tables", nargs="+", default=None)
    dv.add_argument("--limit", type=int, default=None, help="smoke test: first n targets, not saved")
    fz = sub.add_parser("freeze")
    fz.add_argument("--reason", default=None)
    ho = sub.add_parser("holdout")
    ho.add_argument("--workers", type=int, default=8)
    ho.add_argument("--rerun-reason", default=None)
    sub.add_parser("report")
    a = ap.parse_args()
    warnings.simplefilter("ignore", RuntimeWarning)
    res = json.loads(OUT_JSON.read_text()) if OUT_JSON.exists() else {}
    if a.cmd == "dev":
        tbs = a.tables or list(T.TABLES)
        if a.limit is not None:
            for tb in tbs:
                rows = run_rows("dev", tb, a.workers, a.limit)
                print(tb, {arm: [r["res"][arm]["steps"] for r in rows] for arm in ARMS}, flush=True)
            return
        dev = json.loads(DEV_ROWS.read_text()) if DEV_ROWS.exists() else {"rows": {}}
        for tb in tbs:
            t0 = time.time()
            dev["rows"][tb] = run_rows("dev", tb, a.workers)
            s = summarise("dev", tb, dev["rows"][tb])
            print(f"[ablation dev] {tb}: " + " ".join(f"{k} {v['mean']:.2f}" for k, v in s["means"].items() if k in ARMS)
                  + f" | repro {s['reproduction']['v3_per_seed_equal']}/{s['reproduction']['n']}  {time.time() - t0:.0f}s",
                  flush=True)
        dev["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        dev["arms"] = {k: {"preset": v[0], **v[1]} for k, v in ARMS.items()}
        DEV_ROWS.write_text(json.dumps(dev, indent=1, default=str))
        res["dev"] = {"tables": {tb: summarise("dev", tb, rows) for tb, rows in dev["rows"].items()},
                      "finished": dev["finished"]}
        add_holm(res["dev"], tuple(T.TABLES))
        save(res)
        return
    if a.cmd == "freeze":
        if MANIFEST.exists() and not a.reason:
            raise SystemExit("ablation manifest exists; re-freezing needs --reason")
        write_manifest(a.reason)
        print(MANIFEST.read_text()[:3000])
        return
    if a.cmd == "report":
        dev = json.loads(DEV_ROWS.read_text())
        res["dev"] = {"tables": {tb: summarise("dev", tb, rows) for tb, rows in dev["rows"].items()},
                      "finished": dev["finished"]}
        add_holm(res["dev"], tuple(T.TABLES))
        if "holdout" in res:
            res["holdout"]["tables"] = {tb: summarise("holdout", tb, rows) for tb, rows in res["holdout"]["rows"].items()}
            add_holm(res["holdout"], FAMILY)
        save(res)
        return
    # holdout: run once
    check_manifest()
    if "holdout" in res and not a.rerun_reason:
        raise SystemExit("ablation holdout results exist: run once (a documented bug fix needs --rerun-reason)")
    res["holdout"] = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "manifest_sha256": sha(MANIFEST),
                      "rerun_reason": a.rerun_reason, "rows": {}, "tables": {},
                      "deviations": ["The ablation arms were defined after the v3 holdout run and after the contextual-"
                                     "GP holdout run (whose holdout results, v3 included, were known); this run is "
                                     "the first and only one of the new arms on H1, H2, H2a, H3."]}
    for tb in H.TABLES:
        t0 = time.time()
        H.table_data(tb)
        res["holdout"]["rows"][tb] = run_rows("holdout", tb, a.workers)
        s = summarise("holdout", tb, res["holdout"]["rows"][tb])
        res["holdout"]["tables"][tb] = s
        print(f"[ablation holdout] {tb}: " + " ".join(f"{k} {v['mean']:.2f}" for k, v in s["means"].items()
                                                     if k in ARMS)
              + f" | repro {s['reproduction']['v3_per_seed_equal']}/{s['reproduction']['n']}  {time.time() - t0:.0f}s",
              flush=True)
    add_holm(res["holdout"], FAMILY)
    res["holdout"]["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save(res)
    print("STAGE ablation-holdout-done", flush=True)


if __name__ == "__main__":
    main()
