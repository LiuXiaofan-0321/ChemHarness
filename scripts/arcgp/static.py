"""ARC-GP-static on the RxnOptBench v0.2.6 precedent subsets (850 single-varying, 310 all-varying questions).

ARC-GP in the zero-source limit (chemharness/arcgp_static.py) against the design-structured decoder (DSD), the
model-free rule and precedents in the prompt, for five backbones from cached LLM outputs only (no API calls).

Split. Papers of the precedent subsets ordered by publication date (data/derived/paper_dates.json, as in the stream
experiments); the earliest 30 % of papers are the development split, the rest the test split. Every hyperparameter
(scope of the design, definition of the centre score, s, sigma, gate g, alpha, alpha_r, beta) is chosen on the
development questions only, separately
per backbone and subset, by the highest expected accuracy (ties: higher mean posterior probability on the answer set,
then grid order). Test accuracy is reported on the remaining 70 % of papers and, for reference, on the full set (which
contains the development questions).

Variants (all ARC-GP-static; decision = P(best), the posterior mean is the ablation)
  prior   m = alpha z_llm + beta c                 (the LLM prior without precedents; the method as specified)
  refs    m = alpha z_llm + alpha_r z_refs + beta c (adds the with-precedents output DSD falls back to)
  nollm   m = beta c                               (alpha = alpha_r = 0)
Comparators (as published: s8_final / s11_partial_eval, decode.DesignStructuredDecoder)
  model-free rule  level rule / design centre with random tie-breaks, uniform guess where undefined (expected acc.)
  DSD              single: level rule with 5-point margin, else the with-precedents output; all: centre unless the
                   prior prefers another option by > 0.2
  in prompt        the with-precedents output (argmax, prior tie-break)
ARC-GP-static accuracies are expected accuracies over exact ties of the decision score; DSD and the LLM arms use their
published deterministic tie-breaks.
v1 / v2. The first run offered only the candidate-only centre score (DSD's centre). v2 (this script) adds the
table-design centre (candidates and measured rows) as a second definition, after a development-split diagnosis made
once the v1 test numbers had been seen; v1 is reproduced exactly as the restriction of the grid to the candidate
centre ('|v1' arms).

Outputs: per-question records only under runs/arcgp_static/ (git-ignored); aggregates without question text or ids in
runs/results/arcgp/static.{json,md}. CPU only, at most 8 processes.
Usage: .venv/bin/python -I scripts/arcgp/static.py run --workers 8
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
import time
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):   # one thread per worker process
    os.environ.setdefault(_v, "1")

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "scripts", ROOT / "scripts" / "brainstorm_A"):
    sys.path.insert(0, str(p))

from chemharness import rxnopt, stream  # noqa: E402
from chemharness import arcgp_static as S  # noqa: E402
from chemharness.decode import DesignStructuredDecoder, DSDConfig, argmax_tb  # noqa: E402
from chemharness.design import DesignCompiler, design_centre, matches  # noqa: E402
from chemharness.ledger import prior_relative  # noqa: E402

RECS = ROOT / "runs" / "arcgp_static"
OUT = ROOT / "runs" / "results" / "arcgp"
BACKBONES = {"deepseek-flash": "DeepSeek-V4.1-Flash", "glm-4.7": "GLM-4.7", "glm-4.5-air": "GLM-4.5-Air",
             "gpt-6-luna": "GPT-6-Luna", "gpt-6.2-sol": "GPT-6.2-Sol"}
SUBSETS = ("single_ref", "all_ref")
DEV_FRAC = 0.30

# hyperparameter grid (yield points; feature weights per sd of the feature)
SCOPES = ("question", "table")
CENTRES = ("cand", "table")          # design-centre score over the candidates (v1, DSD's) or the whole table design
S_GRID = (5.0, 10.0, 20.0, 40.0)
SIG_GRID = (1.0, 3.0, 10.0, 30.0)
GATE_GRID = (0.0, 0.5, 1.0)
W_GRID = (0.0, 1.0, 3.0, 10.0, 30.0, 100.0)
WCOMB = np.array(list(itertools.product(W_GRID, W_GRID, W_GRID)))          # (alpha, alpha_r, beta)
VARIANTS = {"prior": WCOMB[:, 1] == 0, "refs": np.ones(len(WCOMB), bool), "nollm": (WCOMB[:, 0] == 0) & (WCOMB[:, 1] == 0)}
STRUCTS = list(itertools.product(SCOPES, CENTRES, S_GRID, SIG_GRID, GATE_GRID))
N_DEV_DRAWS, N_TEST_DRAWS = 1000, 4000


# ================================================================================================ data
def split_papers(items) -> set:
    dates = stream.paper_dates()
    papers = stream.order_papers(sorted({it.doi for it in items}), dates, "date")
    return set(papers[: int(round(DEV_FRAC * len(papers)))])


def load_backbone(model: str, items):
    """[(item, prior yields or None, with-precedents yields or None)] from the call cache only."""
    import common as A                                   # brainstorm A: cache-only client and reply parser
    cl = A.Client()
    out = []
    if model == "deepseek-flash":                        # as tests/test_design_repro.py
        from s4_refs_structured import load_refctl_prior
        pr = load_refctl_prior(model)
        for it in items:
            ys = pr.get(it.id)
            if ys is None:
                continue
            txt = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
            out.append((it, ys, A.parse_prior(txt, it.n) if txt else None))
        return out
    from s11_partial_eval import remap                  # as scripts/brainstorm_A/s11_partial_eval.py
    ctl = {it.id: it for it in rxnopt.load(("single_refctl", "all_refctl"))}
    mt = 8000 if model.startswith(("gpt", "o1", "o3", "o4", "claude", "gemini")) else 1500
    for it in items:
        c = ctl.get(it.id.replace("_ref", "_ref_control"))
        if c is None:
            continue
        tc = cl.cached(model, rxnopt.prior_messages(c), max_tokens=mt, temperature=0.0)
        tp = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=mt, temperature=0.0)
        if tc is None or tp is None:
            continue
        yc = A.parse_prior(tc, c.n)
        ys = remap(c, it, yc) if yc is not None else None
        out.append((it, ys, A.parse_prior(tp, it.n)))
    return out


def model_free(design, answer) -> float:
    """Expected accuracy of the model-free rule: level rule (single) / design centre (all) with random tie-breaks,
    uniform guess where the level rule is undefined."""
    A = set(answer)
    if design.kind == "single":
        if not design.observed:
            return len(A) / design.n
        best = design.observed[int(np.argmax([o.value for o in design.observed]))]
        Sm = matches(design, best)
        T = Sm if 0 < len(Sm) < design.n else list(range(design.n))
    else:
        from chemharness.design import centre_scores
        sc = centre_scores(design)
        T = list(np.flatnonzero(sc >= sc.max() - 1e-9))
    return sum(j in A for j in T) / len(T)


def single_case(design) -> str:
    if not design.observed:
        return "no_obs"
    best = design.observed[int(np.argmax([o.value for o in design.observed]))]
    Sm = matches(design, best)
    if 0 < len(Sm) < design.n:
        return "defined"
    if len(Sm) == design.n:
        return "all_match"
    meas = any(c.distance(o.condition) == 0 for c in design.candidates for o in design.observed)
    return "offcand_some_measured" if meas else "offcand_none_measured"


def prepare(model: str, subset: str):
    items = rxnopt.load(SUBSETS)
    dev_papers = split_papers(items)
    rows = load_backbone(model, [it for it in items if it.subset == subset])
    comp = DesignCompiler()
    dsd = DesignStructuredDecoder(DSDConfig(margin=5.0))
    rule0 = DesignStructuredDecoder(DSDConfig(margin=0.0, rule_only=True))
    Q = []
    for k, (it, ys, yp) in enumerate(rows):
        p = prior_relative(ys, it.n)
        jp = argmax_tb(p)
        jr = argmax_tb(np.asarray(yp), p) if yp is not None else jp
        dq = comp.compile(it)
        ans = np.zeros(it.n, bool)
        ans[list(it.answer)] = True
        j_dsd = dsd.decide(dq, p, np.asarray(yp) if yp is not None else None).choice
        j_rule0 = rule0.decide(dq, p, None).choice
        m_c, _ = design_centre(dq, tiebreak=p)
        extra = {"prior_rel": p, "centre_ind": (np.arange(it.n) == m_c).astype(float)}
        qs = {sc: S.StaticQuestion.from_design(dq if sc == "question" else S.compile_question(it, sc, comp),
                                               llm=ys, refs=yp, extra=extra) for sc in SCOPES}
        rec = {"id": it.id, "paper": it.doi, "subset": subset, "split": "dev" if it.doi in dev_papers else "test",
               "n": it.n, "n_obs": len(dq.observed), "random": len(it.answer) / it.n,
               "prior_parsed": int(ys is not None), "refs_parsed": int(yp is not None),
               "acc_prior": int(jp in it.answer), "acc_refs_prompt": int(jr in it.answer),
               "acc_DSD": int(j_dsd in it.answer), "acc_rule0": int(j_rule0 in it.answer),
               "acc_model_free": model_free(dq, it.answer), "case": single_case(dq) if subset == "single_ref" else "all",
               "_j": {"jp": jp, "jr": jr, "dsd": j_dsd, "rule0": j_rule0, "centre": m_c}}
        Q.append({"rec": rec, "qs": qs, "ans": ans, "seed": k})
    return Q


# ================================================================================================ grid search
def grid_eval(q: dict, n_draws: int) -> dict:
    """Expected accuracy (P(best) and posterior-mean decisions) and posterior mass on the answer set for every
    (structure, weight) pair: arrays (len(STRUCTS), len(WCOMB))."""
    ans = q["ans"]
    n = len(ans)
    eps = np.random.default_rng([7, q["seed"]]).standard_normal((n_draws, n))
    accp = np.zeros((len(STRUCTS), len(WCOMB)))
    accm, pm = np.zeros_like(accp), np.zeros_like(accp)
    memo = {}
    for i, (scope, centre, s, sig, g) in enumerate(STRUCTS):
        sq = q["qs"][scope]
        key = (scope, centre, s, sig, g if sq.K_pair.any() else 0.0)
        if key in memo:
            j = memo[key]
            accp[i], accm[i], pm[i] = accp[j], accm[j], pm[j]
            continue
        memo[key] = i
        H, Sig = S.posterior(sq, s, sig, g)
        base, G = S.mean_parts(sq, H, ("llm", "refs", "centre" if centre == "cand" else "centre_table"))
        MU = base[None] + WCOMB @ G
        P = S.p_best(MU, Sig, eps)
        Tp = S.tied_sets(P, 1e-12)
        Tm = S.tied_sets(MU)
        accp[i] = (Tp & ans).sum(-1) / Tp.sum(-1)
        accm[i] = (Tm & ans).sum(-1) / Tm.sum(-1)
        pm[i] = P[:, ans].sum(-1)
    return {"pbest": accp, "mean": accm, "pmass": pm}


def select(dev: list, decision: str, wmask: np.ndarray, smask: np.ndarray | None = None):
    acc = np.mean([g[decision] for g in dev], 0)
    pm = np.mean([g["pmass"] for g in dev], 0)
    ok = wmask[None, :] & (np.ones(len(STRUCTS), bool) if smask is None else smask)[:, None]
    acc = np.where(ok, acc, -np.inf)
    best = acc.max()
    cand = np.argwhere(acc >= best - 1e-12)
    i, w = max(cand, key=lambda t: (pm[t[0], t[1]], -t[0], -t[1]))
    scope, centre, s, sig, g = STRUCTS[i]
    a, ar, b = WCOMB[w]
    cfg = S.StaticConfig(scope=scope, s=s, sigma=sig, gate=g, alpha=float(a), alpha_refs=float(ar), beta=float(b),
                         centre=centre, decision=decision, n_samples=N_TEST_DRAWS)
    return cfg, float(best), int(len(cand))


def evaluate(q: dict, cfg: S.StaticConfig) -> float:
    sq = q["qs"][cfg.scope]
    sc = S.ARCGPStatic(cfg).scores(sq, seed=q["seed"])
    score = sc["pbest"] if cfg.decision == "pbest" else sc["mean"]
    T = S.tied_sets(score, 1e-12 if cfg.decision == "pbest" else S.TIE_TOL)[0]
    return float((T & q["ans"]).sum() / T.sum())


def level_stratum(sq: S.StaticQuestion, case: str) -> str:
    """Where the level corner must equal DSD's level rule exactly ('exact'), and the three documented exceptions."""
    if case in ("offcand_none_measured", "all_match", "no_obs"):
        return "exact"
    if case == "offcand_some_measured":
        return "best_row_off_candidate"
    if not sq.codes.shape[1]:
        return "exact"
    ob = sq.codes[sq.n:, 0]
    if len(set(ob[sq.y == sq.y.max()])) > 1:
        return "tied_best_rows"
    b = ob[int(np.argmax(sq.y))]
    if len(set(ob)) > 1 and np.ptp(sq.y[ob == b]) > 0:
        return "replicated_best_level"
    return "exact"


def corner_checks(Q: list, subset: str) -> dict:
    """Agreement of ARC-GP-static corners with DSD's components on the real questions (identical choice)."""
    out = defaultdict(lambda: [0, 0])
    for q in Q:
        sq, j, rec = q["qs"]["question"], q["rec"]["_j"], q["rec"]

        def pick(name):
            return S.ARCGPStatic(S.corner_config(name)).decide(sq).choice
        tests = [("llm", pick("llm"), j["jp"]), ("refs", pick("refs"), j["jr"])]
        if subset == "single_ref":
            jl = pick("level")
            rec["acc_level_corner"] = int(bool(q["ans"][jl]))
            rec["level_stratum"] = level_stratum(sq, rec["case"])
            tests.append((f"level|{rec['level_stratum']}", jl, j["rule0"]))
        else:
            tests += [("centre", pick("centre"), j["centre"]), ("dsd_all", pick("dsd_all"), j["dsd"])]
        for name, got, target in tests:
            out[name][0] += int(got == target)
            out[name][1] += 1
    return {k: {"identical": v[0], "n": v[1]} for k, v in out.items()}


def run_task(args):
    model, subset = args
    t0 = time.time()
    Q = prepare(model, subset)
    dev = [q for q in Q if q["rec"]["split"] == "dev"]
    G = [grid_eval(q, N_DEV_DRAWS) for q in dev]
    sel = {}
    scope_mask = {sc: np.array([st[0] == sc for st in STRUCTS]) for sc in SCOPES}
    cand_centre = np.array([st[1] == "cand" for st in STRUCTS])
    main_only = np.array([st[4] == 0.0 for st in STRUCTS])
    for var, wm in VARIANTS.items():
        for dec in ("pbest", "mean"):
            sel[f"{var}|{dec}"] = select(G, dec, wm)
        sel[f"{var}|pbest|v1"] = select(G, "pbest", wm, cand_centre)   # v1: candidate-only centre (first run)
    for sc in SCOPES:                                      # ablations: scope fixed, gate fixed to 0
        sel[f"prior|pbest|scope={sc}"] = select(G, "pbest", VARIANTS["prior"], scope_mask[sc])
    sel["prior|pbest|gate=0"] = select(G, "pbest", VARIANTS["prior"], main_only)
    for q in Q:
        for k, (cfg, _, _) in sel.items():
            q["rec"][f"acc_arc:{k}"] = evaluate(q, cfg)
    corners = corner_checks(Q, subset)
    if subset == "all_ref":                                # the centre corner is the design-centre rule itself
        for q in Q:
            q["rec"]["acc_level_corner"] = q["rec"]["acc_rule0"]
    recs = [q["rec"] for q in Q]
    sel_out = {k: {"config": {f: getattr(c, f) for f in ("scope", "centre", "s", "sigma", "gate", "alpha", "alpha_refs",
                                                         "beta", "decision")}, "dev_acc": a, "n_tied_configs": nt}
               for k, (c, a, nt) in sel.items()}
    print(f"[{model} {subset}] {len(Q)} questions ({len(dev)} dev) in {time.time() - t0:.0f}s", flush=True)
    return model, subset, recs, sel_out, corners


# ================================================================================================ report
ARMS = [("random", "random"), ("acc_model_free", "model-free rule"), ("acc_prior", "LLM prior"),
        ("acc_refs_prompt", "in prompt"), ("acc_DSD", "DSD"), ("acc_arc:nollm|pbest", "ARC-GP-static, no LLM"),
        ("acc_arc:prior|pbest", "ARC-GP-static (LLM prior)"), ("acc_arc:refs|pbest", "ARC-GP-static (+ in-prompt output)")]
ABL = [("acc_arc:prior|pbest|v1", "v1 prior (candidate centre)"), ("acc_arc:refs|pbest|v1", "v1 +in-prompt"),
       ("acc_arc:nollm|pbest|v1", "v1 no LLM"), ("acc_arc:prior|mean", "prior, posterior mean"), ("acc_arc:refs|mean", "+in-prompt, posterior mean"),
       ("acc_arc:nollm|mean", "no LLM, posterior mean"), ("acc_arc:prior|pbest|scope=question", "prior, question scope"),
       ("acc_arc:prior|pbest|scope=table", "prior, table scope"), ("acc_arc:prior|pbest|gate=0", "prior, main effects only"),
       ("acc_rule0", "DSD rule only, no margin"), ("acc_level_corner", "ARC-GP corner of that rule")]
CMP = [("acc_arc:prior|pbest", "acc_DSD"), ("acc_arc:prior|pbest", "acc_model_free"),
       ("acc_arc:refs|pbest", "acc_DSD"), ("acc_arc:refs|pbest", "acc_model_free"),
       ("acc_arc:nollm|pbest", "acc_DSD"), ("acc_arc:nollm|pbest", "acc_model_free"),
       ("acc_arc:prior|pbest", "acc_refs_prompt"), ("acc_DSD", "acc_model_free"),
       ("acc_arc:prior|pbest|v1", "acc_DSD")]


def summarise(recs: list) -> dict:
    from common import paired
    out = {"n": len(recs), "papers": len({r["paper"] for r in recs})}
    for k, _ in ARMS + ABL:
        out[k] = float(np.mean([r[k] for r in recs]))
    out["diff"] = {}
    for a, b in CMP:
        m, lo, hi, n = paired(recs, a, b)
        out["diff"][f"{a} - {b}"] = {"mean": m, "lo": lo, "hi": hi, "n": n}
    return out


def pts(d: dict) -> str:
    return f"{100 * d['mean']:+.1f} [{100 * d['lo']:+.1f}, {100 * d['hi']:+.1f}]"


def write_report(results: dict, selections: dict, corners: dict, split_info: dict):
    OUT.mkdir(parents=True, exist_ok=True)
    js = {"split": split_info, "grid": {"scope": SCOPES, "s": S_GRID, "sigma": SIG_GRID, "gate": GATE_GRID,
                                        "weights": W_GRID, "dev_draws": N_DEV_DRAWS, "test_draws": N_TEST_DRAWS},
          "results": results, "selected": selections, "corners": corners}
    (OUT / "static.json").write_text(json.dumps(js, indent=1))
    L = ["# ARC-GP-static: the static benchmark as the zero-source limit of ARC-GP", "",
         "RxnOptBench v0.2.6 precedent subsets. Development split = earliest 30 % of papers by publication date "
         f"({split_info['dev_papers']} papers; {split_info['dev_q']}); test = the remaining papers "
         f"({split_info['test_papers']}; {split_info['test_q']}). All hyperparameters chosen on development questions "
         "only, per backbone and subset. Accuracy in %, single / all-varying; differences in points with paired "
         "paper-clustered bootstrap 95 % CIs (2,000 resamples). ARC-GP-static accuracies are expected accuracies over "
         "exact ties; DSD and the LLM arms use their published deterministic tie-breaks. Cached LLM outputs only.", "",
         "**Protocol note (post hoc change).** The first run (v1) defined the design-centre score over the candidates "
         "only (DSD's centre). Its test numbers were seen. A diagnosis on the development split alone then showed that in "
         "104 of 247 development single-varying questions every precedent row sits at one candidate level: DSD transfers "
         "that level (80 % correct) while the vague GP gives it the same posterior mean as every unmeasured level (the "
         "GLS intercept), so the choice falls to the LLM (53 %). v2 adds the centre of the whole compiled table "
         "(candidates and measured rows; Proposition A.2 applied to the table) as a second definition of c, chosen on "
         "the development split like every other hyperparameter. v1 is reproduced exactly as the restriction of the "
         "same grid to the candidate centre (rows 'v1' below). The v2 test numbers are therefore not a clean held-out "
         "test of the design choice, only of its hyperparameters.", ""]
    for split in ("test", "full"):
        title = "Test split (70 % of papers)" if split == "test" else "Full set (includes the development questions)"
        L += [f"## {title}", "", "| Backbone | " + " | ".join(lbl for _, lbl in ARMS) + " |",
              "|---" * (len(ARMS) + 1) + "|"]
        for m, name in BACKBONES.items():
            r = results.get(m, {})
            cells = []
            for k, _ in ARMS:
                cells.append(" / ".join(f"{100 * r[s][split][k]:.1f}" if s in r else "—" for s in SUBSETS))
            L.append(f"| {name} | " + " | ".join(cells) + " |")
        L += ["", f"Paired differences ({split}; points; single / all-varying):", "",
              "| Backbone | " + " | ".join(f"{a.replace('acc_arc:', '').replace('|pbest', '').replace('acc_', '').replace('|', ' ')}"
                                           f" − {b.replace('acc_', '')}" for a, b in CMP) + " |", "|---" * (len(CMP) + 1) + "|"]
        for m, name in BACKBONES.items():
            r = results.get(m, {})
            cells = [" / ".join(pts(r[s][split]["diff"][f"{a} - {b}"]) if s in r else "—" for s in SUBSETS) for a, b in CMP]
            L.append(f"| {name} | " + " | ".join(cells) + " |")
        L.append("")
    L += ["## Ablations (test split; accuracy in %, single / all-varying)", "",
          "| Backbone | " + " | ".join(lbl for _, lbl in ABL) + " |", "|---" * (len(ABL) + 1) + "|"]
    for m, name in BACKBONES.items():
        r = results.get(m, {})
        L.append(f"| {name} | " + " | ".join(" / ".join(f"{100 * r[s]['test'][k]:.1f}" if s in r else "—" for s in SUBSETS)
                                            for k, _ in ABL) + " |")
    L += ["", "## Selected hyperparameters (development split)", "",
          "| Backbone | subset | variant | scope | centre | s | sigma | gate | alpha | alpha_r | beta | dev acc | tied configs |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m, name in BACKBONES.items():
        for s in SUBSETS:
            for v in ("prior|pbest", "refs|pbest", "nollm|pbest", "prior|mean", "prior|pbest|v1"):
                d = selections.get(m, {}).get(s, {}).get(v)
                if d:
                    c = d["config"]
                    L.append(f"| {name} | {s} | {v} | {c['scope']} | {c['centre']} | {c['s']:g} | {c['sigma']:g} | {c['gate']:g} | "
                             f"{c['alpha']:g} | {c['alpha_refs']:g} | {c['beta']:g} | {100 * d['dev_acc']:.1f} | "
                             f"{d['n_tied_configs']} |")
    L += ["", "## Corner equivalences on the real questions (identical choices / questions)", "",
          "level = vague main-effect GP, posterior mean, table-centre then LLM tie-break vs DSD's level rule (rule "
          "only, no margin), by stratum: 'exact' = where the corner must agree; the other strata are the documented "
          "exceptions (best row off-candidate while another candidate level was measured; best value tied across "
          "levels; rows of the best level disagree while other levels were measured: GP level mean vs DSD best row); centre = beta dominant vs the design centre (prior tie-break); llm / refs = alpha / alpha_r "
          "dominant vs the argmax of the prior / of the with-precedents output; dsd_all = indicator-centre corner "
          "with beta / alpha = 0.2 vs DSD on all-varying questions.", "",
          "| Backbone | " + " | ".join(sorted({k for m in corners for s in corners[m] for k in corners[m][s]})) + " |"]
    keys = sorted({k for m in corners for s in corners[m] for k in corners[m][s]})
    L.append("|---" * (len(keys) + 1) + "|")
    for m, name in BACKBONES.items():
        cm = {k: v for s in corners.get(m, {}) for k, v in corners[m][s].items()}
        L.append(f"| {name} | " + " | ".join(f"{cm[k]['identical']}/{cm[k]['n']}" if k in cm else "—" for k in keys) + " |")
    (OUT / "static.md").write_text("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--models", nargs="+", default=list(BACKBONES))
    args = ap.parse_args()
    RECS.mkdir(parents=True, exist_ok=True)
    (RECS / ".gitignore").write_text("*\n")
    tasks = [(m, s) for m in args.models for s in SUBSETS]
    tasks.sort(key=lambda t: t[1] != "all_ref")            # heavier tasks first
    with Pool(min(args.workers, 8, len(tasks))) as pool:
        res = pool.map(run_task, tasks, chunksize=1)
    by = defaultdict(list)
    selections, corners = defaultdict(dict), defaultdict(dict)
    for model, subset, recs, sel, cor in res:
        by[model] += recs
        selections[model][subset] = sel
        corners[model][subset] = cor
    results = defaultdict(dict)
    for model, recs in by.items():
        with open(RECS / f"records__{model}.jsonl", "w") as f:
            for r in recs:
                f.write(json.dumps({k: v for k, v in r.items() if k != "_j"}) + "\n")
        for s in SUBSETS:
            rs = [r for r in recs if r["subset"] == s]
            results[model][s] = {sp: summarise([r for r in rs if sp == "full" or r["split"] == sp])
                                 for sp in ("test", "full", "dev")}
    items = rxnopt.load(SUBSETS)
    dev = split_papers(items)
    papers = {it.doi for it in items}
    nq = Counter((it.subset, it.doi in dev) for it in items)
    split_info = {"dev_frac": DEV_FRAC, "dev_papers": len(dev), "test_papers": len(papers - dev),
                  "dev_q": f"{nq[('single_ref', True)]} / {nq[('all_ref', True)]} questions",
                  "test_q": f"{nq[('single_ref', False)]} / {nq[('all_ref', False)]} questions"}
    write_report(dict(results), dict(selections), dict(corners), split_info)
    print((OUT / "static.md").read_text())


if __name__ == "__main__":
    main()
