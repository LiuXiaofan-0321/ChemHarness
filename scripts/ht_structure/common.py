"""Shared core for the ht_structure experiments (LLM roles that supply structure on three HTE tables).

Tables (scripts/hte3/hte3_data.py): SUZUKI 12 campaigns x 308, BH 15 x 264, AMIDE 10 x 96. A completed source
campaign is its full measured grid (as in runs/results/hte3/forms.md). The target campaign is run with the packaged
chemharness.acquire.SequentialPlanner (online centred ridge corrector, alpha 10, budget 20); arms differ only in the
prior. Steps = first experiment reaching >= 95% of the campaign maximum (21 = not reached).

Speed: every prior used here is a weighted sum of per-source vectors over the target's candidates (main effects per
factor, two-factor interaction tables per pair, whole-condition table, interaction residual). The vectors are computed
once per (target, source) with the packaged classes (FactorRoutedTransfer, PairRoutedTransfer, ConditionTransfer) and
combined with the same normalisation; check_against_harness() verifies equality with ChemHarness.transfer_prior.
"""
from __future__ import annotations

import hashlib
import itertools
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "hte3"))
import hte3_data as D  # noqa: E402
from chemharness.acquire import SequentialPlanner  # noqa: E402
from chemharness.interaction import PairRoutedTransfer, all_pairs  # noqa: E402
from chemharness.memory import ConditionTransfer, FactorRoutedTransfer, main_effects  # noqa: E402

OUT = ROOT / "runs" / "results" / "ht_structure"
TABLES = ("SUZUKI", "BH", "AMIDE")
BUDGET, HIT, CENSOR, SEEDS = 20, 0.95, 21, 10
B_BOOT = 4000


def stable_seed(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest(), 16) % (2 ** 31)


def few_source_draws(names: list[str], target: str, k: int, n_draws: int = 30, salt: str = "ht_structure") -> list[tuple]:
    """Up to n_draws distinct k-subsets of the other campaigns, chosen by a sha256-seeded RNG (deterministic)."""
    others = [n for n in names if n != target]
    combos = list(itertools.combinations(others, k))
    if len(combos) <= n_draws:
        return combos
    rng = np.random.default_rng(stable_seed(salt, target, k))
    idx = rng.choice(len(combos), n_draws, replace=False)
    return [combos[i] for i in sorted(idx)]


class Table:
    def __init__(self, name: str):
        self.name = name
        self.cs = D.load_table(name)
        self.by = {c.name: c for c in self.cs}
        self.names = [c.name for c in self.cs]
        self.factors = list(self.cs[0].factors)
        self.attrs = list(D.TABLE_ATTRS[name])
        self.pairs = all_pairs(self.factors)
        self.src = {c.name: c.source() for c in self.cs}
        self._vec = {}
        self._planner = {}
        self._me = {n: main_effects(self.src[n].observations, self.factors) for n in self.names}
        self._ct = ConditionTransfer.from_campaigns([self.src[n] for n in self.names], self.factors)
        self._pt = PairRoutedTransfer.from_campaigns([self.src[n] for n in self.names], self.factors, self.pairs)

    # -------------------------------------------------------------- per-(target, source) vectors
    def vec(self, t: str, s: str) -> dict:
        key = (t, s)
        if key not in self._vec:
            cands = self.by[t].cands
            frt = FactorRoutedTransfer({s: self._me[s]})
            main = {f: frt.prior(cands, {f: {s: 1.0}}) for f in self.factors}
            pair = {p: self._pt.prior(cands, {p: {s: 1.0}}) for p in self.pairs}
            full = self._ct.prior(cands, {s: 1.0}, "full")
            res = self._ct.prior(cands, {s: 1.0}, "residual")
            self._vec[key] = {"main": main, "pair": pair, "full": full, "res": res}
        return self._vec[key]

    def planner(self, t: str) -> SequentialPlanner:
        if t not in self._planner:
            self._planner[t] = SequentialPlanner(self.by[t].cands, alpha=10.0, seed=0)
        return self._planner[t]

    # -------------------------------------------------------------- priors
    def main_prior(self, t: str, W: dict) -> np.ndarray:
        """W[factor][source] (unnormalised, >= 0), as FactorRoutedTransfer.prior."""
        out = np.zeros(len(self.by[t].cands))
        for f, wf in W.items():
            tot = sum(max(w, 0.0) for w in wf.values())
            if tot <= 0:
                continue
            for s, w in wf.items():
                if w > 0:
                    out += (w / tot) * self.vec(t, s)["main"][f]
        return out

    def pair_prior(self, t: str, PW: dict, shrink: dict | None = None) -> np.ndarray:
        out = np.zeros(len(self.by[t].cands))
        for p, ws in PW.items():
            tot = sum(w for w in ws.values() if w > 0)
            lam = 1.0 if shrink is None else float(shrink.get(p, 1.0))
            if tot <= 0 or lam <= 0:
                continue
            for s, w in ws.items():
                if w > 0:
                    out += lam * (w / tot) * self.vec(t, s)["pair"][p]
        return out

    def cond_prior(self, t: str, per_source: dict, what: str) -> np.ndarray:
        out = np.zeros(len(self.by[t].cands))
        tot = sum(w for w in per_source.values() if w > 0)
        if tot <= 0:
            return out
        for s, w in per_source.items():
            if w > 0:
                out += (w / tot) * self.vec(t, s)["full" if what == "full" else "res"]
        return out

    def form_prior(self, t: str, W: dict, form: str, sources: list[str]) -> np.ndarray:
        """Same as ChemHarness.transfer_prior with structure weights W."""
        if form == "main":
            return self.main_prior(t, W)
        per_source = {s: float(np.mean([W[f].get(s, 0.0) for f in self.factors])) for s in sources}
        if form == "full":
            return self.cond_prior(t, per_source, "full")
        return self.main_prior(t, W) + self.cond_prior(t, per_source, "residual")

    # -------------------------------------------------------------- campaign objects
    def target_campaign(self, t: str):
        return self.by[t].target()

    def sources(self, names) -> list:
        return [self.src[n] for n in names]

    # -------------------------------------------------------------- running
    def run(self, t: str, prior: np.ndarray, seeds=range(SEEDS), first: list[int] | None = None) -> list[int]:
        """Steps to >= 95% of the max for each seed. `first`: optional fixed first experiments (a design batch);
        the planner then continues from them (implemented by a prior that ranks them first, see run_with_batch)."""
        rel = self.by[t].rel
        pl = self.planner(t)
        out = []
        for sd in seeds:
            pl.rng = np.random.default_rng(sd)
            if first is None:
                tr = pl.run(prior, lambda j: float(rel[j]), budget=BUDGET)
            else:
                tr = run_with_batch(pl, prior, rel, first if not callable(first) else first(sd), BUDGET)
            out.append(tr.steps_to(HIT, CENSOR))
        return out


def run_with_batch(pl: SequentialPlanner, prior, rel, batch: list[int], budget: int):
    """Run the batch first (a fixed design), then continue with the planner's greedy corrected-prior rule.
    Same corrector and jitter as SequentialPlanner.run."""
    from chemharness.acquire import Trace
    prior = np.asarray(prior, float)
    measured: dict[int, float] = {}
    tr = Trace()
    jit = pl.rng.random(len(pl.cands)) * pl.jitter
    batch = [j for j in batch][:budget]
    for j in batch:
        measured[j] = float(rel[j])
        tr.picks.append(j)
        tr.values.append(float(rel[j]))
    for _ in range(budget - len(batch)):
        score = np.round(pl.corr.correct(prior, measured), 12) + jit
        score[list(measured)] = -np.inf
        j = int(np.argmax(score))
        measured[j] = float(rel[j])
        tr.picks.append(j)
        tr.values.append(float(rel[j]))
    return tr


def select_form_fast(T: Table, W_of, sources: list[str], forms=("main", "full", "hybrid"), top: int = 5,
                     extra_priors: dict | None = None) -> tuple[str, dict]:
    """ChemHarness.select_form on precomputed vectors. W_of(target_name, source_names) -> structure weights.
    extra_priors: {form_name: fn(target_name, rest) -> prior} for additional candidate forms (e.g. 'pairs')."""
    if len(sources) < 3:
        return "main", {}
    score = {}
    allf = list(forms) + list((extra_priors or {}).keys())
    for form in allf:
        rs = []
        for t in sources:
            rest = [s for s in sources if s != t]
            if form in forms:
                p = T.form_prior(t, W_of(t, rest), form, rest)
            else:
                p = extra_priors[form](t, rest)
            y = T.by[t].y
            if y.max() > 0:
                rs.append(float(np.mean(y[np.argsort(-p)[:top]]) / y.max()))
        score[form] = float(np.mean(rs)) if rs else float("-inf")
    return max(score, key=score.get), score


def boot_ci(v: np.ndarray, rng, B: int = B_BOOT) -> tuple[float, float]:
    v = np.asarray(v, float)
    idx = rng.integers(0, len(v), (B, len(v)))
    m = v[idx].mean(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def check_against_harness(table: str = "AMIDE", n: int = 3) -> float:
    """Max abs difference between fast priors and ChemHarness.transfer_prior (main/full/hybrid, flat structure)."""
    from chemharness.harness import ChemHarness
    from chemharness.structure import FlatAttributeStructure
    T = Table(table)
    orc = FlatAttributeStructure(T.attrs)
    h = ChemHarness(structure=orc)
    md = 0.0
    for t in T.names[:n]:
        srcn = [s for s in T.names if s != t]
        S = T.sources(srcn)
        W = orc.weights(T.target_campaign(t), S, T.factors)
        for form in ("main", "full", "hybrid"):
            a = h.transfer_prior(T.target_campaign(t), T.by[t].cands, S, T.factors, form)
            b = T.form_prior(t, W, form, srcn)
            md = max(md, float(np.abs(a - b).max()))
    return md
