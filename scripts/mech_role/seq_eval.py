"""Sequential evaluation (tasks 3-4): routing by mechanistic roles (chemist / LLM) vs whole-substrate similarity
(Tanimoto, DFT) vs text similarity vs uniform / flat-attribute / data-learned structure, with the packaged harness.

Every arm runs chemharness.harness.ChemHarness.optimise (SequentialPlanner + online ridge corrector, alpha 10); arms
differ only in the StructureOracle. Transfer form: the harness's transfer-form gate (ChemHarness.select_form on the
completed campaigns, leave-one-out; computed once per (target, arm) and reused across seeds, which is identical to
form="auto" because the gate is deterministic). Single-factor tables (ARYL) have main = full, so the gate is skipped.
Leave-one-campaign-out; budget 20 (SUZUKI, BH, AMIDE) or 8 (DEOXYF, ARYL: 20- and 24-condition grids); metric = steps
to the first relative yield >= 0.95 (budget + 1 if not reached); seeds tie-break only.
CIs: per-campaign means, campaign bootstrap (4000); paired deltas.
Arms
  random, cold                        no structure / no transfer
  uniform                             UniformStructure
  flat                                FlatAttributeStructure(attributes)
  data                                DataLearnedStructure(attributes)
  chem_role                           AttributeRouting from tables.CHEM_ROLES (post hoc for SUZUKI/BH/AMIDE;
                                      pre-registered for DEOXYF/ARYL)
  hte3_rule                           the earlier rule (AMIDE: pre-registered in runs/results/hte3) where it differs
  llm_role:<model>                    AttributeRouting from the LLM's majority role annotation
  tanimoto / dft / text               chemharness.mechrole.SimilarityStructure (one weight per source)
Usage: .venv/bin/python -I scripts/mech_role/seq_eval.py --tables SUZUKI BH AMIDE --workers 6
Writes runs/results/mech_role/seq/<TABLE>.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tables as T  # noqa: E402
import kernel as K  # noqa: E402
from chemharness.harness import ChemHarness  # noqa: E402
from chemharness.mechrole import SimilarityStructure  # noqa: E402
from chemharness.structure import (AttributeRouting, DataLearnedStructure, FlatAttributeStructure,  # noqa: E402
                                   UniformStructure)

OUTDIR = T.OUT / "seq"
BUDGET = {"SUZUKI": 20, "BH": 20, "AMIDE": 20, "DEOXYF": 8, "ARYL": 8}
SEEDS = {"SUZUKI": 5, "BH": 5, "AMIDE": 10, "DEOXYF": 10, "ARYL": 5}
NB = 4000


class Memo:
    def __init__(self, inner):
        self.inner, self.cache = inner, {}

    def weights(self, target, sources, factors):
        key = (target.name, tuple(s.name for s in sources), tuple(factors))
        if key not in self.cache:
            self.cache[key] = self.inner.weights(target, sources, factors)
        return self.cache[key]


def sim_lookup(cs, M):
    pos = {c.name: i for i, c in enumerate(cs)}
    return lambda a, b: float(M[pos[a], pos[b]])


def build_arms(table: str, cs) -> dict:
    attrs = list(T.ATTRS[table])
    arms = {"uniform": UniformStructure(), "flat": FlatAttributeStructure(attrs), "data": DataLearnedStructure(attrs),
            "chem_role": AttributeRouting(T.chem_route(table))}
    if table in T.HTE3_RULES and T.HTE3_RULES[table] != T.chem_route(table):
        arms["hte3_rule"] = AttributeRouting(dict(T.HTE3_RULES[table]))
    for m, tbs in K.llm_routes().items():
        if table in tbs:
            arms[f"llm_role:{m}"] = AttributeRouting({f: a for f, a in tbs[table].items() if a is not None})
    B, _ = K.tanimoto_matrices(cs)
    arms["tanimoto"] = SimilarityStructure(sim_lookup(cs, B))
    D = K.dft_matrix(cs)
    if D is not None:
        arms["dft"] = SimilarityStructure(sim_lookup(cs, D))
    arms["text"] = SimilarityStructure(sim_lookup(cs, K.text_matrix(cs)))
    return arms


def steps(values, budget):
    v = np.asarray(values)
    hit = np.where(v >= 0.95)[0]
    return int(hit[0] + 1) if len(hit) else budget + 1


def job(args):
    table, ti = args
    cs = T.load(table)
    t = cs[ti]
    budget, seeds = BUDGET[table], SEEDS[table]
    S = [c.source() for c in cs if c.name != t.name]
    rel = t.rel
    out = {"target": t.name, "res": {}, "form": {}, "route": {}}
    r = []
    for s in range(seeds):
        order = np.random.default_rng(1000 + s).permutation(len(rel))[:budget]
        r.append(steps(rel[order], budget))
    out["res"]["random"] = {"steps": float(np.mean(r))}
    h = ChemHarness(structure=UniformStructure())
    out["res"]["cold"] = {"steps": float(np.mean([steps(ChemHarness(structure=UniformStructure()).optimise(
        t.target(), t.cands, lambda j: float(rel[j]), [], t.factors, budget=budget, seed=s).values, budget)
        for s in range(seeds)]))}
    del h
    for name, orc in build_arms(table, cs).items():
        mo = Memo(orc)
        for mode in ("gate", "main"):
            h = ChemHarness(structure=mo)
            if mode == "gate" and len(t.factors) > 1:
                form, sc = h.select_form(S, t.factors)
            else:
                form, sc = "main", {}
            st, b3 = [], []
            for s in range(seeds):
                h = ChemHarness(structure=mo)
                tr = h.optimise(t.target(), t.cands, lambda j: float(rel[j]), S, t.factors, budget=budget, seed=s, form=form)
                st.append(steps(tr.values, budget))
                b3.append(tr.best_at(3))
            key = name if mode == "gate" else f"{name}|main"
            out["res"][key] = {"steps": float(np.mean(st)), "best3": float(np.mean(b3))}
            out["form"][key] = form
            if mode == "main" and len(t.factors) == 1:
                break                     # single factor: gate == main, keep one entry
        if hasattr(orc, "last_gamma"):
            out["route"][name] = {"gamma": orc.last_gamma}
    return out


def boot(v, rng):
    idx = rng.integers(0, len(v), (NB, len(v)))
    m = v[idx].mean(1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def summarise(table, rows) -> dict:
    rng = np.random.default_rng(0)
    arms = list(rows[0]["res"])
    per = {a: np.array([r["res"][a]["steps"] for r in rows]) for a in arms}
    refs = [x for x in ("uniform", "flat", "tanimoto", "text", "chem_role") if x in per]
    tab = {}
    for a in arms:
        e = {"mean": float(per[a].mean()), "ci": boot(per[a], rng), "per_campaign": per[a].tolist()}
        for ref in refs:
            d = per[a] - per[ref]
            e[f"d_{ref}"] = float(d.mean())
            e[f"d_{ref}_ci"] = boot(d, rng)
        forms = [r["form"].get(a) for r in rows if a in r["form"]]
        if forms:
            e["forms"] = {f: forms.count(f) for f in set(forms)}
        tab[a] = e
    gam = {}
    for r in rows:
        for k, v in r["route"].items():
            gam.setdefault(k, []).append(v["gamma"])
    return {"table": table, "budget": BUDGET[table], "seeds": SEEDS[table], "n_campaigns": len(rows), "arms": tab,
            "gammas": gam}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=["SUZUKI", "BH", "AMIDE"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    for tb in a.tables:
        t0 = time.time()
        n = len(T.load(tb)) if a.limit is None else a.limit
        with Pool(a.workers) as p:
            rows = p.map(job, [(tb, i) for i in range(n)], chunksize=1)
        res = summarise(tb, rows)
        res["rows"] = rows
        (OUTDIR / f"{tb}.json").write_text(json.dumps(res, indent=1))
        print(f"{tb} done in {time.time() - t0:.0f}s: " + ", ".join(f"{k} {v['mean']:.2f}" for k, v in res["arms"].items()),
              flush=True)
    print("STAGE seq-done", flush=True)


if __name__ == "__main__":
    main()
