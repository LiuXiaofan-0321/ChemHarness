"""Study 1 — LLM-declared interaction structure vs the transfer-form gate and data-only choices.

Every arm uses the same factor-routed main-effects prior with the no-LLM flat-attribute structure
(chemharness.structure.FlatAttributeStructure) and the same packaged SequentialPlanner; arms differ only in which
INTERACTION structure is added on top:
  flat/main        no interactions                                 (packaged form "main")
  flat/hybrid      all interactions incl. three-way (whole-condition residuals)      (best no-LLM arm in forms.md)
  flat/auto        packaged transfer-form gate over main/full/hybrid; "main" below 3 sources
  flat/allpairs    main + every two-factor interaction             (chemharness.interaction.AllPairs)
  flat/datapairs   main + pairs selected by leave-one-source-out gain (DataSelectedPairs; none below 2 sources)
  nollm/gate       gate over main/full/hybrid/datapairs; "hybrid" below 3 sources (strongest no-LLM rule we found)
  llm:<m>/sheet    the LLM structure sheet at every k: landscape -> form (all sheets said "pairwise"), declared
                   pairs routed by the declared attribute (DeclaredPairs, base = flat)
  llm:<m>/sheet-noroute   same pairs, flat source weights (ablation of the pair routing)
  llm:<m>/gatedpairs      GatedPairs(proposal = sheet pairs, fallback = DataSelectedPairs): per-pair LOO verdicts
  llm:<m>/gate     gate over main/full/hybrid/<sheet form>; the sheet form below 3 sources (InteractionHarness with
                   default_form from the LLM)
LLM-removal ablations (no model): rand/sheet and rand/gate replace the declared pair set by a uniformly random one
(exact expectation over all 2^3 pair subsets, flat weights); subset:<...> rows keep each subset's result, so the
hindsight-best subset per (table, k) is an in-sample reference, not a method.
Protocol: LOCO (all other campaigns) and few-source k = 1..5 (<= 30 sha256-seeded distinct draws per target and k),
10 seeds, budget 20; per-target means; campaign-clustered bootstrap CIs (4000), paired deltas.
Writes runs/results/ht_structure/interaction/<TABLE>__<regime>.json (resumable).
Usage: .venv/bin/python -I scripts/ht_structure/eval_interaction.py --tables SUZUKI BH AMIDE --workers 2
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
import elicit_structure as E  # noqa: E402
from chemharness.interaction import AllPairs, DataSelectedPairs, DeclaredPairs, GatedPairs  # noqa: E402
from chemharness.structure import FlatAttributeStructure  # noqa: E402

MODELS = ("glm-4.7", "glm-4.5-air")
KS = (1, 2, 3, 4, 5)


def sheet_pairs(model: str, table: str) -> tuple[str, dict]:
    agg = E.load(model, table)["aggregate"]
    dec = {tuple(k.split("|")): v for k, v in agg["declared_pairs"].items()}
    return agg["form"], dec


class Ctx:
    """Per-table evaluation context (structure oracles, caches)."""

    def __init__(self, table: str):
        self.T = C.Table(table)
        T = self.T
        self.flat = FlatAttributeStructure(T.attrs)
        self.cache = {}
        self.data_pairs = DataSelectedPairs(AllPairs(self.flat), min_sources=2, cache=self.cache)
        self.sheets = {}
        for m in MODELS:
            form, dec = sheet_pairs(m, table)
            self.sheets[m] = {"form": form, "routed": DeclaredPairs(dec, base=self.flat),
                              "noroute": DeclaredPairs({p: None for p in dec}, base=self.flat), "declared": dec}
        self.subsets = [tuple(s) for r in range(0, 4) for s in itertools.combinations(T.pairs, r)]

    def W(self, t, srcn):
        return self.flat.weights(self.T.target_campaign(t), self.T.sources(srcn), self.T.factors)

    def pairs_prior(self, oracle, t, srcn):
        T = self.T
        pw = oracle.pair_weights(T.target_campaign(t), T.sources(srcn), T.factors)
        return T.main_prior(t, self.W(t, srcn)) + T.pair_prior(t, pw)

    def subset_prior(self, sub, t, srcn):
        T = self.T
        W = self.W(t, srcn)
        per = {s: float(np.mean([W[f][s] for f in T.factors])) for s in srcn}
        return T.main_prior(t, W) + T.pair_prior(t, {p: dict(per) for p in sub})

    def gate(self, t, srcn, extra_fn, default_form, default_fn=None):
        """Extended transfer-form gate (InteractionHarness.select_form) -> (form, prior)."""
        T = self.T
        if len(srcn) < 3:
            form = default_form
        else:
            form, _ = C.select_form_fast(T, lambda tt, rest: self.W(tt, rest), list(srcn),
                                         extra_priors={"pairs": extra_fn})
        if form == "pairs":
            return form, extra_fn(t, list(srcn))
        return form, T.form_prior(t, self.W(t, srcn), form, list(srcn))

    def priors(self, t, srcn) -> dict:
        T = self.T
        srcn = list(srcn)
        W = self.W(t, srcn)
        out = {"flat/main": T.form_prior(t, W, "main", srcn), "flat/hybrid": T.form_prior(t, W, "hybrid", srcn),
               "flat/full": T.form_prior(t, W, "full", srcn)}
        form, _ = C.select_form_fast(T, lambda tt, rest: self.W(tt, rest), srcn)
        out["flat/auto"] = T.form_prior(t, W, form, srcn)
        out["flat/allpairs"] = self.pairs_prior(AllPairs(self.flat), t, srcn)
        out["flat/datapairs"] = self.pairs_prior(self.data_pairs, t, srcn)
        _, out["nollm/gate"] = self.gate(t, srcn, lambda tt, rest: self.pairs_prior(self.data_pairs, tt, rest), "hybrid")
        for m, sh in self.sheets.items():
            sheet_fn = (lambda tt, rest, o=sh["routed"]: self.pairs_prior(o, tt, rest))
            if sh["form"] == "pairs":
                out[f"llm:{m}/sheet"] = sheet_fn(t, srcn)
            else:
                out[f"llm:{m}/sheet"] = T.form_prior(t, W, sh["form"], srcn)
            out[f"llm:{m}/sheet-noroute"] = self.pairs_prior(sh["noroute"], t, srcn)
            gp = GatedPairs(sh["routed"], fallback=self.data_pairs, min_sources=2, cache=self.cache)
            out[f"llm:{m}/gatedpairs"] = self.pairs_prior(gp, t, srcn)
            _, out[f"llm:{m}/gate"] = self.gate(t, srcn, sheet_fn, sh["form"])
        for sub in self.subsets:
            lab = "+".join(f"{a}x{b}" for a, b in sub) or "none"
            fn = (lambda tt, rest, s=sub: self.subset_prior(s, tt, rest))
            out[f"subset:{lab}"] = fn(t, srcn)
            _, out[f"randgate:{lab}"] = self.gate(t, srcn, fn, "pairs")
        return out


def evaluate_regime(job) -> str:
    """One (table, regime); resumable: skipped when its output file exists."""
    table, reg, k = job
    fp = C.OUT / "interaction" / f"{table}__{reg}.json"
    if fp.exists():
        return str(fp)
    t0 = time.time()
    ctx = Ctx(table)
    T = ctx.T
    per = {}
    for t in T.names:
        draws = [tuple(n for n in T.names if n != t)] if k is None else C.few_source_draws(T.names, t, k)
        acc = {}
        for d in draws:
            for arm, p in ctx.priors(t, d).items():
                acc.setdefault(arm, []).append(float(np.mean(T.run(t, p))))
        for arm, v in acc.items():
            per.setdefault(arm, []).append(float(np.mean(v)))
    # LLM-removal: random declared pair set = mean over all subsets
    subs = [a for a in per if a.startswith("subset:")]
    rgs = [a for a in per if a.startswith("randgate:")]
    per["rand/sheet"] = list(np.mean([per[a] for a in subs], 0))
    per["rand/gate"] = list(np.mean([per[a] for a in rgs], 0))
    rec = {"table": table, "regime": reg, "k": k, "targets": T.names, "per_target": per, "seconds": time.time() - t0,
           "sheets": {m: {"form": s["form"], "declared": {"|".join(p): r for p, r in s["declared"].items()}}
                      for m, s in ctx.sheets.items()}}
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(json.dumps(rec, indent=1))
    print(f"{table} {reg} ({rec['seconds']:.0f}s): " + ", ".join(f"{a}={np.mean(v):.2f}" for a, v in per.items()
                                                              if not a.startswith(("subset:", "randgate:"))), flush=True)
    return str(fp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=list(C.TABLES))
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    jobs = [(tb, reg, k) for reg, k in [("loco", None)] + [(f"k{k}", k) for k in KS] for tb in args.tables]
    with Pool(min(args.workers, 2)) as pool:
        for _ in pool.imap_unordered(evaluate_regime, jobs):
            pass


if __name__ == "__main__":
    main()
