"""Sequential evaluation of structure oracles with the packaged harness on HTE tables (AMIDE, SUZUKI, BH).

Every arm runs chemharness.harness.ChemHarness.optimise (FactorRoutedTransfer prior + SequentialPlanner with the
online ridge corrector, alpha 10, budget 20); arms differ only in the StructureOracle:
  random        20 random conditions (no harness)
  cold          no transfer (no sources -> zero prior; online correction only)
  uniform       UniformStructure
  rule          AttributeRouting(chemist rule)  (AMIDE: pre-registered, runs/results/hte3/prereg_chemist_rule.md)
  data          DataLearnedStructure(attributes)
  flat          FlatAttributeStructure(attributes)
  llm:<m>       AttributeRouting(LLM-declared routing; AMIDE: one GLM call per model, SUZUKI/BH: cached brainstorm-B
                struct declarations, highest-weight attribute per factor)
  gated:<m>     GatedStructure(proposal=llm:<m>, fallback=flat); per-factor verdicts recorded
  oracle_route  best AttributeRouting per factor chosen on the TARGET's own data (cheating reference)
  oracle_nnls   per-factor NNLS source weights fitted to the TARGET's own main effects (cheating reference)
Measured value returned by run_experiment = yield / campaign max (relative yield, as in brainstorm B / cast_eval);
metric: steps to the first relative yield >= 0.95 (21 = not reached in 20), best@5, reached.
Main: holdouts loco + unseen-attribute-value holdouts, 10 seeds. Few-source: k = 2..5 sources drawn from the other
campaigns, 30 distinct draws per (target, k) chosen by a sha256-seeded RNG, 3 seeds per draw.
CIs: per-campaign means, bootstrap over held-out campaigns (4000 resamples, campaign-clustered); paired deltas.
--corrector centred (sensitivity analysis only): at run time, inside this process, chemharness.acquire.OnlineCorrector is
replaced by CentredCorrector (same ridge on one-hot levels + prior, but on centred features/residuals, i.e. unpenalised
intercept, as in brainstorm B's search). chemharness/ itself is not modified. Outputs get the suffix _centred.
Usage: .venv/bin/python -I scripts/hte3/eval_harness.py --tables AMIDE --mode main few --workers 8
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import sys
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.optimize import nnls
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte3_data as D  # noqa: E402
import elicit_routing as E  # noqa: E402
import chemharness.acquire as _acquire  # noqa: E402
from chemharness.harness import ChemHarness  # noqa: E402
from chemharness.memory import FactorRoutedTransfer, OnlineCorrector, main_effects  # noqa: E402
from chemharness.structure import (AttributeRouting, DataLearnedStructure, FlatAttributeStructure,  # noqa: E402
                                   GatedStructure, UniformStructure)

OUT = D.ROOT / "runs" / "results" / "hte3"
BUDGET, HIT, CENSOR = 20, 0.95, 21
K_FEW, N_DRAWS, FEW_SEEDS = (2, 3, 4, 5), 30, 3


class CentredCorrector(OnlineCorrector):
    """Sensitivity variant of the packaged OnlineCorrector: centre the measured rows' features and residuals before the
    ridge solve (intercept not penalised), so the correction is invariant to a constant shift of the measured values."""

    def correct(self, prior, measured):
        if len(measured) < self.start_after:
            return prior.copy()
        idx = np.array(list(measured))
        r = np.array([measured[i] for i in idx]) - prior[idx]
        Xall = np.column_stack([self.X[:, :-1], prior])
        mu = Xall[idx].mean(0)
        Xc, rc = Xall[idx] - mu, r - r.mean()
        theta = np.linalg.solve(Xc.T @ Xc + self.alpha * np.eye(Xc.shape[1]), Xc.T @ rc)
        return prior + (Xall - mu) @ theta + r.mean()


def set_corrector(kind: str):
    _acquire.OnlineCorrector = CentredCorrector if kind == "centred" else OnlineCorrector


def stable_seed(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest(), 16) % (2 ** 31)


# ------------------------------------------------------------------ LLM routings per table
def llm_routes(table: str) -> dict:
    """arm label -> routing dict. Identical routings are kept once (label lists the configs that declared it)."""
    raw = {}
    if table == "AMIDE":
        for m in E.ALLOWED:
            r = E.load_routing(m, table)
            if r is not None:
                raw[m] = r
    else:
        for m in ("glm-4.7", "deepseek-v4-pro", "deepseek-flash"):
            for v in ("named", "masked"):
                r = E.cached_routing(m, v, table)
                if r is not None:
                    raw[f"{m}/{v}"] = r
    groups = defaultdict(list)
    for lab, r in raw.items():
        groups[json.dumps(r, sort_keys=True)].append(lab)
    return {"+".join(labs): json.loads(k) for k, labs in groups.items()}


# ------------------------------------------------------------------ cheating references
class OracleRouting:
    """Per factor, the AttributeRouting (one attribute or none) whose transferred main effects correlate best with the
    target's TRUE main effects. Uses the target's data: an upper reference, not a method."""

    def __init__(self, attrs, truth_obs):
        self.attrs, self.truth = list(attrs), truth_obs
        self.choice = {}

    def weights(self, target, sources, factors):
        true = main_effects(self.truth, factors)
        effs = {s.name: main_effects(s.observations, factors) for s in sources}
        out = {}
        for f in factors:
            lv = list(true[f])
            best, best_w, best_r = -np.inf, None, None
            for r in [None] + self.attrs:
                w = AttributeRouting({f: r} if r else {}).weights(target, sources, [f])[f]
                tot = sum(w.values())
                pred = np.array([sum(w[s] * effs[s][f].get(x, 0.0) for s in w) / tot for x in lv])
                y = np.array([true[f][x] for x in lv])
                c = float(np.corrcoef(pred, y)[0, 1]) if pred.std() > 0 and y.std() > 0 else -1.0
                if c > best + 1e-12:
                    best, best_w, best_r = c, w, r
            out[f], self.choice[f] = best_w, best_r
        return out


class OracleNNLS:
    """Per factor, non-negative source weights fitted to the target's TRUE main effects (cheating reference)."""

    def __init__(self, truth_obs):
        self.truth = truth_obs

    def weights(self, target, sources, factors):
        true = main_effects(self.truth, factors)
        effs = [main_effects(s.observations, factors) for s in sources]
        out = {}
        for f in factors:
            lv = list(true[f])
            A = np.array([[e[f].get(x, 0.0) for e in effs] for x in lv])
            w, _ = nnls(A, np.array([true[f][x] for x in lv]))
            if w.sum() <= 0:
                w = np.ones(len(sources))
            out[f] = {s.name: float(v) for s, v in zip(sources, w)}
        return out


class Memo:
    """Computes the wrapped oracle's weights once per (target, sources) and reuses them across seeds (weights are
    deterministic); keeps GatedStructure verdicts / OracleRouting choices for the audit."""

    def __init__(self, inner):
        self.inner, self.cache, self.audit = inner, {}, {}

    def weights(self, target, sources, factors):
        key = (target.name, tuple(s.name for s in sources), tuple(factors))
        if key not in self.cache:
            self.cache[key] = self.inner.weights(target, sources, factors)
            if hasattr(self.inner, "verdicts"):
                self.audit = {f: list(v) for f, v in self.inner.verdicts.items()}
            if hasattr(self.inner, "choice"):
                self.audit = dict(self.inner.choice)
        return self.cache[key]


def build_arms(table: str, target, routes: dict, with_oracle_nnls: bool = True) -> dict:
    attrs = D.TABLE_ATTRS[table]
    arms = {"uniform": UniformStructure(), "rule": AttributeRouting(dict(D.CHEMIST_RULE[table])),
            "data": DataLearnedStructure(list(attrs)), "flat": FlatAttributeStructure(list(attrs))}
    for lab, r in routes.items():
        arms[f"llm:{lab}"] = AttributeRouting(dict(r))
        arms[f"gated:{lab}"] = GatedStructure(AttributeRouting(dict(r)), fallback=FlatAttributeStructure(list(attrs)))
    truth = target.source().observations
    arms["oracle_route"] = OracleRouting(attrs, truth)
    if with_oracle_nnls:
        arms["oracle_nnls"] = OracleNNLS(truth)
    return {k: Memo(v) for k, v in arms.items()}


# ------------------------------------------------------------------ runs
def summ(values) -> dict:
    v = np.asarray(values, float)
    hit = np.where(v >= HIT)[0]
    best = np.maximum.accumulate(v)
    return {"steps": int(hit[0] + 1) if len(hit) else CENSOR, "reached": float(len(hit) > 0),
            "best5": float(best[4]), "best10": float(best[9])}


def run_harness(oracle, target, sources_h, seed) -> dict:
    rel = target.rel
    h = ChemHarness(structure=oracle)
    tr = h.optimise(target.target(), target.cands, lambda j: float(rel[j]), sources_h, target.factors,
                    budget=BUDGET, seed=seed)
    assert len(h.ledger) == len(tr.picks) == BUDGET
    return summ(tr.values)


def run_random(target, seed) -> dict:
    rng = np.random.default_rng(1000 + seed)
    return summ(target.rel[rng.permutation(len(target.cands))[:BUDGET]])


def prior_diag(oracle, target, sources_h) -> dict:
    w = oracle.weights(target.target(), sources_h, target.factors)
    p = FactorRoutedTransfer({s.name: main_effects(s.observations, target.factors) for s in sources_h}).prior(target.cands, w)
    if p.std() == 0:
        return {"spearman": 0.0, "top1": float(np.mean(target.rel))}
    top = np.flatnonzero(p >= p.max() - 1e-12)
    return {"spearman": float(spearmanr(p, target.rel).statistic), "top1": float(target.rel[top].mean())}


def mean_dicts(rs: list) -> dict:
    return {k: float(np.mean([r[k] for r in rs])) for k in rs[0]}


def job_main(args):
    table, holdout, ti, seeds, corr = args
    set_corrector(corr)
    cs = D.load_table(table)
    t = cs[ti]
    if holdout == "loco":
        S = [c for c in cs if c.name != t.name]
    else:
        a = D.HOLDOUTS[table][holdout]
        S = [c for c in cs if c.attrs[a] != t.attrs[a]]
    if not S:
        return None
    Sh = [c.source() for c in S]
    res, diag, audit = {}, {}, {}
    res["random"] = mean_dicts([run_random(t, s) for s in range(seeds)])
    res["cold"] = mean_dicts([run_harness(Memo(UniformStructure()), t, [], s) for s in range(seeds)])
    for name, orc in build_arms(table, t, llm_routes(table)).items():
        res[name] = mean_dicts([run_harness(orc, t, Sh, s) for s in range(seeds)])
        diag[name] = prior_diag(orc, t, Sh)
        if orc.audit:
            audit[name] = orc.audit
    return {"table": table, "holdout": holdout, "target": t.name, "n_sources": len(S), "res": res, "diag": diag,
            "audit": audit}


def job_few(args):
    table, k, ti, corr = args
    set_corrector(corr)
    cs = D.load_table(table)
    t = cs[ti]
    others = [c for c in cs if c.name != t.name]
    combos = list(itertools.combinations(range(len(others)), k))
    rng = np.random.default_rng(stable_seed(table, t.name, k))
    draws = [combos[i] for i in rng.permutation(len(combos))[:N_DRAWS]]
    hsrc = {c.name: c.source() for c in others}
    routes = llm_routes(table)
    per = defaultdict(list)       # arm -> list over draws of mean over seeds
    verd = defaultdict(lambda: defaultdict(list))
    for dr in draws:
        S = [others[i] for i in dr]
        Sh = [hsrc[c.name] for c in S]
        for name, orc in build_arms(table, t, routes, with_oracle_nnls=False).items():
            per[name].append(mean_dicts([run_harness(orc, t, Sh, s) for s in range(FEW_SEEDS)]))
            if name.startswith("gated:"):
                for f, v in orc.audit.items():
                    verd[name][f].append(v[0])
    return {"table": table, "k": k, "target": t.name, "draws": [[others[i].name for i in dr] for dr in draws],
            "per_draw": {a: v for a, v in per.items()},
            "res": {a: mean_dicts(v) for a, v in per.items()},
            "verdicts": {a: {f: dict(zip(*np.unique(v, return_counts=True))) for f, v in d.items()} for a, d in verd.items()}}


# ------------------------------------------------------------------ aggregation
def boot(vals, B=4000, seed=0) -> dict:
    v = np.asarray(vals, float)
    rng = np.random.default_rng(seed)
    bs = v[rng.integers(0, len(v), (B, len(v)))].mean(1)
    return {"mean": float(v.mean()), "lo": float(np.quantile(bs, 0.025)), "hi": float(np.quantile(bs, 0.975)), "n": int(len(v))}


def aggregate(rows: list, refs=("uniform", "data", "flat", "rule")) -> dict:
    """rows: list of {target, res: arm -> metrics}. Returns arm -> metric -> CI, plus paired deltas on steps."""
    arms = list(rows[0]["res"])
    agg = {}
    for a in arms:
        agg[a] = {m: boot([r["res"][a][m] for r in rows]) for m in ("steps", "reached", "best5")}
        for ref in refs:
            if ref in rows[0]["res"] and ref != a:
                agg[a][f"d_steps_vs_{ref}"] = boot([r["res"][a]["steps"] - r["res"][ref]["steps"] for r in rows])
    return agg


def fmt(ci, d=2, signed=False):
    s = "+" if signed else ""
    return f"{ci['mean']:{s}.{d}f} [{ci['lo']:{s}.1f}, {ci['hi']:{s}.1f}]"


def star(ci):
    return "*" if (ci["lo"] > 0 or ci["hi"] < 0) else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=["AMIDE"])
    ap.add_argument("--mode", nargs="+", default=["main", "few"])
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--tag", default="")
    ap.add_argument("--corrector", choices=["packaged", "centred"], default="packaged")
    args = ap.parse_args()
    if args.corrector == "centred":
        args.tag += "_centred"
    OUT.mkdir(parents=True, exist_ok=True)
    for table in args.tables:
        n = len(D.load_table(table))
        print(f"{table}: llm routes {llm_routes(table)}", flush=True)
        if "main" in args.mode:
            t0 = time.time()
            jobs = [(table, ho, ti, args.seeds, args.corrector) for ho in ["loco"] + list(D.HOLDOUTS[table]) for ti in range(n)]
            with Pool(args.workers) as pool:
                rows = [r for r in pool.map(job_main, jobs, chunksize=1) if r is not None]
            out = {"table": table, "corrector": args.corrector, "routes": llm_routes(table), "rule": D.CHEMIST_RULE[table], "seeds": args.seeds,
                   "budget": BUDGET, "rows": rows, "agg": {}}
            for ho in ["loco"] + list(D.HOLDOUTS[table]):
                rr = [r for r in rows if r["holdout"] == ho]
                out["agg"][ho] = aggregate(rr)
                for a in rr[0]["diag"]:
                    out["agg"][ho][a]["prior_spearman"] = boot([r["diag"][a]["spearman"] for r in rr])
                    out["agg"][ho][a]["prior_top1"] = boot([r["diag"][a]["top1"] for r in rr])
            fp = OUT / f"main__{table}{args.tag}.json"
            fp.write_text(json.dumps(out, indent=1))
            print(f"wrote {fp} ({time.time() - t0:.0f}s)", flush=True)
        if "few" in args.mode:
            t0 = time.time()
            jobs = [(table, k, ti, args.corrector) for k in K_FEW for ti in range(n)]
            with Pool(args.workers) as pool:
                rows = pool.map(job_few, jobs, chunksize=1)
            out = {"table": table, "corrector": args.corrector, "routes": llm_routes(table), "rule": D.CHEMIST_RULE[table], "k": K_FEW,
                   "draws": N_DRAWS, "seeds_per_draw": FEW_SEEDS, "rows": rows,
                   "agg": {k: aggregate([r for r in rows if r["k"] == k]) for k in K_FEW}}
            fp = OUT / f"few__{table}{args.tag}.json"
            fp.write_text(json.dumps(out, indent=1, default=lambda o: int(o) if isinstance(o, np.integer) else str(o)))
            print(f"wrote {fp} ({time.time() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
