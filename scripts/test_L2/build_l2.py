"""Test L2 question builder (research/prereg/test_L2_prereg.md; rules in research/prereg/test_L2_addendum.md).

The per-question loop is test L's frozen builder, imported and run unchanged (scripts/test_L/build.py `build()`): this
file only supplies, through that module's globals,
  - the four L2 tables in run_holdout.table_data format (load_tables),
  - their prompt text (RendererL2, a subclass of test L's Renderer: same message layout, table-specific pieces only),
  - the similarity ranking (test L's Morgan-Tanimoto branch, the one K and C use),
  - the L2 seed (20261205) and table order (S, R, B, A).

Table construction (section 4 of the pre-registration; outcome-reading step):
  tasks     the qualifying tasks of scripts/test_L2/load.py (completeness >= 90%); constant-outcome tasks dropped; if
            more than 120 qualify, the first 120 non-constant tasks of the fixed permutation (load.py) are used, then
            put back in loader order.
  outcomes  replicates averaged. Missing cells: ARC-GP and the contextual GP get NaN and impute additively inside
            (arcgp.prepare_sources), as on the development tables; NN-copy, kNN-mean and the retrieval prompt use the
            same additive imputation (arcgp.impute_additive), and the prompt marks such a value as not measured.
  attributes those of load.py; attributes constant over the retained tasks are dropped.

Writes runs/test_L2/questions.json (per-question; git-ignored) and runs/results/test_L2/build_summary.json (counts
only). Prints only counts (no outcome statistic).
Usage: .venv/bin/python -I scripts/test_L2/build_l2.py            (real outcomes; step 3)
       .venv/bin/python -I scripts/test_L2/build_l2.py --synthetic 1 --out <dir outside the repo>   (pipeline check:
       every outcome replaced by a random surface; no recorded outcome is read)
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import json
import sys
import warnings
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT / "scripts" / "test_L2", ROOT, ROOT / "scripts" / "mech_role", ROOT / "scripts" / "arcgp",
           ROOT / "scripts" / "holdout_v2", ROOT / "scripts" / "test_L"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
sys.path.insert(0, str(ROOT / "scripts" / "test_L2"))

import build as BLD  # noqa: E402   (scripts/test_L/build.py, frozen)
import load as LD  # noqa: E402     (scripts/test_L2/load.py)
import tables as T  # noqa: E402    (scripts/mech_role/tables.py)

from chemharness import arcgp as A  # noqa: E402

assert Path(BLD.__file__).resolve() == ROOT / "scripts" / "test_L" / "build.py"
assert Path(LD.__file__).resolve() == ROOT / "scripts" / "test_L2" / "load.py"

QDIR = ROOT / "runs" / "test_L2"
QFILE = QDIR / "questions.json"
RES = ROOT / "runs" / "results" / "test_L2"
SUMMARY = RES / "build_summary.json"
TABLES = LD.TABLES
SEED = 20261205
CAP = LD.CAP
fmt_num = BLD.fmt_num


# ================================================================================================ tables
def table(tb: str, synthetic: int | None = None) -> dict:
    dz = LD.design(tb)
    G = dz["grid"]
    factors, cells = G["factors"], G["cells"]
    cellset = set(cells)
    vals = {}
    if synthetic is None:
        for x, (rid, raw) in zip(dz["recs"], dz["raw"]):
            assert x["rid"] == rid
            if x["cell"] not in cellset:
                continue
            v = LD.outcome(tb, raw)
            if v is None:
                continue
            vals.setdefault((x["task"], x["cell"]), []).append(float(v))
    else:       # SMOKE TEST ONLY: random main-effect + interaction surface on the measured (task, cell) pattern
        rng = np.random.default_rng([synthetic, TABLES.index(tb)])
        eff = {c: rng.normal(size=3) for c in cells}
        for x in dz["recs"]:
            if x["present"] and x["cell"] in cellset and (x["task"], x["cell"]) not in vals:
                w = np.random.default_rng([synthetic, zlib.crc32(str(x["task"]).encode())]).normal(size=3)
                vals[(x["task"], x["cell"])] = [float(np.exp(w @ eff[x["cell"]]) + 0.1 * rng.random())]
    pos = {t: k for k, t in enumerate(dz["order"])}
    sel, dropped_const = [], []
    for t in G["cap_order"]:
        obs = [c for c in cells if (t, c) in vals]
        y = np.array([np.mean(vals[(t, c)]) for c in obs])
        if y.std() < 1e-9:
            dropped_const.append(dz["names"][t])
            continue
        sel.append((t, obs, y))
        if len(sel) == CAP:
            break
    sel.sort(key=lambda z: pos[z[0]])
    cs = []
    for t, obs, y in sel:
        cands = [T._cond(factors, tuple(str(v) for v in c)) for c in obs]
        cs.append(T.TCampaign(tb, dz["names"][t], dict(dz["attrs"][t]), list(factors), cands, y,
                              dict(dz["tasks"][t]["components"]),
                              {"task": t, "product": dz["tasks"][t]["product"]}))
    akeys = list(cs[0].attrs)
    const_attrs = [a for a in akeys if len({c.attrs[a] for c in cs}) == 1]
    for c in cs:
        for a in const_attrs:
            c.attrs.pop(a)
    lev = {f: sorted({next(iter(x[f])) for c in cs for x in c.cands}) for f in factors}
    shape = tuple(len(lev[f]) for f in factors)
    basis = A.AnovaBasis(shape, factors)
    Y = np.full((len(cs), basis.N), np.nan)
    idx = []
    for i, c in enumerate(cs):
        ii = np.array([np.ravel_multi_index(tuple(lev[f].index(next(iter(x[f]))) for f in factors), shape)
                       for x in c.cands])
        Y[i, ii] = c.y
        idx.append(ii)
    Yimp = np.stack([A.impute_additive(r, basis) for r in Y])
    attrs = {a: [c.attrs[a] for c in cs] for a in akeys if a not in const_attrs}
    sim = LD.similarity(tb, [c.meta["task"] for c in cs])
    D = A.build_dictionary(attrs, sim)
    unit = None
    if tb == "B":       # pre-declared rule (addendum): fraction if every recorded value <= 1, else percent
        unit = "fraction" if max(float(np.max(c.y)) for c in cs) <= 1.0 else "%"
    return {"cs": cs, "factors": factors, "shape": shape, "basis": basis, "Y": Yimp, "Y_nan": Y, "idx": idx, "D": D,
            "const": np.zeros(len(cs), bool), "names": [c.name for c in cs], "attrs": attrs, "sim": sim,
            "fixed": dz["fixed"],
            "_info": {"budget": G["budget"], "N": G["N"], "n_tasks": len(cs), "dropped_constant": dropped_const,
                      "n_qualifying": len(G["qualifying"]), "capped": G["capped"],
                      "dropped_attributes_constant": const_attrs, "dictionary": D.names,
                      "dictionary_dropped": D.dropped, "missing_cells": int(np.isnan(Y).sum()),
                      "missing_per_task": dict(sorted({str(k): int(v) for k, v in zip(
                          *np.unique(np.isnan(Y).sum(1), return_counts=True))}.items())),
                      "unit": unit, "factors": factors, "shape": list(shape)}}


_TABLE_CACHE: dict = {}


def load_tables(synthetic: int | None = None) -> dict:
    key = synthetic
    if key not in _TABLE_CACHE:
        _TABLE_CACHE[key] = {tb: table(tb, synthetic) for tb in TABLES}
    return _TABLE_CACHE[key]


# ================================================================================================ prompts
R_EQUIV = {"100 nmol": "1 equiv", "200 nmol": "2 equiv", "300 nmol": "3 equiv", "500 nmol": "5 equiv"}
R_VOL = {"200 nL": "200 nL (total reaction volume about 1.0 µL)", "1200 nL": "1200 nL (total reaction volume about 2.0 µL)"}
R_SOLV = {"DMA": "DMA (N,N-dimethylacetamide)", "NMP": "NMP (N-methyl-2-pyrrolidone)"}


class RendererL2(BLD.Renderer):
    """Test L's renderer (message layout unchanged) with the L2 tables' reaction text."""

    def __init__(self, tb: str, d: dict, ctx=None):
        super().__init__(tb, d, ctx)

    def _task(self, i):
        return self.cs[i].meta["task"]

    def reaction_type(self, i) -> str:
        return {"S": "Pd-catalysed Suzuki-Miyaura cross-coupling of an aryl halide with an organoboron reagent",
                "R": "reductive amination of staurosporine (secondary amine) with an aldehyde or ketone, Ti(OiPr)4-"
                     "mediated, with sodium triacetoxyborohydride",
                "B": "Ir-catalysed aromatic C-H borylation with B2pin2 (late-stage functionalisation)",
                "A": "amide coupling of a carboxylic acid with an amine"}[self.tb]

    def reactants(self, i) -> list:
        t = self._task(i)
        if self.tb == "S":
            return [f"{t[0]} (aryl halide, limiting)", f"{t[1]} (boron reagent)"]
        if self.tb == "R":
            return [f"{self.d['fixed']['staurosporine']} (staurosporine, limiting)", f"{t} (carbonyl compound)"]
        if self.tb == "B":
            return [f"{t} (substrate, limiting)", f"{self.d['fixed']['reagent']} (B2pin2)"]
        return [f"{t[0]} (amine)", f"{t[1]} (carboxylic acid)"]

    def product(self, i) -> str:
        if self.tb == "B":
            return "the borylated substrate (aryl/heteroaryl-Bpin; mono- or di-borylation; the site is not given in " \
                   "the data file)"
        p = self.cs[i].meta["product"]
        return p if p else "not given in the source record"

    def outcome_label(self) -> str:
        if self.tb in ("S", "R"):
            return ("outcome: UPLC-MS (UV 254 nm) peak area of the product divided by that of the internal standard "
                    "biphenyl (product/IS area ratio; relative, not an absolute yield; unitless)")
        if self.tb == "B":
            u = self.d["_info"]["unit"]
            return ("outcome: LC-MS yield of borylated product (mono- plus di-borylated), "
                    + ("recorded as a fraction (0-1)" if u == "fraction" else "%"))
        return "outcome: UPLC yield of the amide (%)"

    def fixed(self, i) -> list:
        tb = self.tb
        if tb == "S":
            L = ["scale: 1536-well plate (nanomole scale)",
                 "amounts: aryl halide 100 nmol (limiting), boron reagent 150 nmol, Pd precatalyst 10 nmol, base "
                 "200 nmol, water 400 nmol (added with the aryl halide)",
                 "solvent: DMSO (250 nL each from the aryl halide, boron reagent and precatalyst stock solutions) plus "
                 "250 nL of the base stock solvent (see options)",
                 "temperature: ambient", "time: 22 h", "atmosphere: nitrogen (glovebox)",
                 "work-up: diluted with acetic acid in DMSO containing the internal standard before analysis"]
        elif tb == "R":
            L = ["scale: 1536-well plate (nanomole scale)",
                 "amounts: staurosporine 100 nmol (limiting), carbonyl compound 120 nmol, sodium triacetoxyborohydride "
                 "150 nmol; Ti(OiPr)4 and acetic acid as in the options",
                 "solvent: every stock solution in the same solvent (see options); the staurosporine stock volume sets "
                 "the total volume (see options)",
                 "temperature: 22 °C", "time: 18 h", "atmosphere: glovebox"]
        elif tb == "B":
            f = self.d["fixed"]
            L = [f"catalyst: [Ir(OMe)(cod)]2 [{f['catalyst']}], {float(f['catalyst_eq']):g} equiv",
                 f"ligand: {float(f['ligand_eq']):g} equiv (see options)",
                 f"boron reagent: B2pin2, {float(f['reagent_eq']):g} equiv",
                 f"scale: {float(f['rxn_scale_mol']) * 1000:g} mmol substrate", f"concentration: {float(f['rxn_c_moll']):g} M",
                 f"temperature: {f['rxn_temp_C']} °C", f"time: {f['rxn_time_h']} h", f"atmosphere: {f['rxn_atm']}"]
        else:
            L = ["amounts as recorded in the source record: amine 1.0 mmol, carboxylic acid 1.0 mmol; activation agent, "
                 "additive and base as in the options", "solvent: DMF", "temperature: 25 °C (stirred HTE plate)",
                 "time: 2 h", "atmosphere: air"]
        return L + [self.outcome_label()]

    def factor_label(self, f: str) -> str:
        return f

    def level(self, i, f: str, v: str) -> str:
        if self.tb == "R":
            if f in ("Ti(OiPr)4", "acetic acid"):
                return f"{v} ({R_EQUIV[v]})"
            if f == "staurosporine stock volume":
                return R_VOL[v]
            if f == "solvent":
                return R_SOLV[v]
        return v

    def outcome_text(self, v: float) -> str:
        if self.tb in ("S", "R"):
            return f"product/IS area ratio={fmt_num(v)}"
        if self.tb == "B":
            return f"yield={fmt_num(v)}" + ("" if self.d["_info"]["unit"] == "fraction" else "%")
        return f"yield={fmt_num(v)}%"

    def source_header(self) -> str:
        what = {"S": "other aryl halide-boron reagent pairs", "R": "other aldehydes and ketones",
                "B": "other substrates", "A": "other amine-carboxylic acid pairs"}[self.tb]
        return (f"Measured outcomes of the option conditions for {what} from the same screening table "
                "(most similar first):")

    def source_desc(self, s: int, i: int) -> str:
        t = self.cs[s].meta["task"]
        if self.tb == "S":
            return f"aryl halide {t[0]} + boron reagent {t[1]}"
        if self.tb == "R":
            return f"carbonyl compound {t}"
        if self.tb == "B":
            return f"substrate {t}"
        return f"amine {t[0]} + carboxylic acid {t[1]}"

    def source_note(self, s: int, i: int, pos: int) -> str:
        g = int(self.d["idx"][i][pos])
        if np.isnan(self.d["Y_nan"][s, g]):
            return " (not measured for this entry; value imputed additively from its measured cells)"
        return ""


def ranking(tb: str, d: dict, i: int) -> tuple:
    """Morgan Tanimoto ranking: test L's branch for K / C (sim matrix, ties by loader order)."""
    return _RANKING_TL("C", d, i)


_RANKING_TL = BLD.ranking


def install(synthetic: int | None = None):
    """Point test L's builder at the L2 tables (module globals only; its code is unchanged)."""
    BLD.TABLES = TABLES
    BLD.SEED = SEED
    BLD.load_tables = lambda: load_tables(synthetic)
    BLD.ord_context = lambda tb: None
    BLD.Renderer = RendererL2
    BLD.ranking = ranking


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", type=int, default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    warnings.simplefilter("ignore", RuntimeWarning)
    if a.synthetic is not None and not a.out:
        raise SystemExit("--synthetic needs --out outside the repository")
    install(a.synthetic)
    qs, summ = BLD.build()
    data = load_tables(a.synthetic)
    for tb in TABLES:
        summ[tb].update({k: data[tb]["_info"][k] for k in ("dropped_constant", "n_qualifying", "capped", "N",
                                                           "dropped_attributes_constant", "dictionary",
                                                           "dictionary_dropped", "missing_cells", "missing_per_task",
                                                           "unit", "factors", "shape")})
    qdir = Path(a.out) if a.out else QDIR
    qfile, sfile = qdir / "questions.json", (Path(a.out) / "build_summary.json" if a.out else SUMMARY)
    qdir.mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)
    if not a.out and QFILE.exists():
        raise SystemExit(f"{QFILE} exists: the questions are built once")
    qfile.write_text(json.dumps({"seed": SEED, "tables": TABLES, "synthetic": a.synthetic, "questions": qs},
                                indent=0, ensure_ascii=False))
    tot = {"n_questions_Z": sum(s["n_questions_Z"] for s in summ.values()),
           "n_questions_R": sum(s["n_questions_R"] for s in summ.values()),
           "dropped_R": sum(s["dropped_R"] for s in summ.values())}
    sfile.write_text(json.dumps({"tables": summ, "total": tot}, indent=1, default=str))
    print(json.dumps({"tables": summ, "total": tot}, indent=1, default=str))
    print(f"wrote {qfile} ({len(qs)} questions)")


if __name__ == "__main__":
    main()
