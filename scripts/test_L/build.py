"""Test L question builder (research/prereg/similarity_vs_structure_prereg.md, section L; exact rules in
research/prereg/test_L_addendum.md).

One question per target task of the five held-out tables (H1, H2, H3, K, C), leave-one-task-out; every other retained
task of the table is a source. The tables are loaded with the frozen loaders of the sequential runs
(scripts/arcgp/run_holdout.table_data for H1 / H2 / H3, scripts/holdout_v2/run_v2.load_tables for K / C), so tasks,
grids, attributes and similarity kernels are exactly theirs (constant tasks dropped; K / C replicates averaged).

Per question (seed 20261204; one generator per (table, target)):
  options   N <= 24: every grid cell; otherwise 24 cells = every near-optimal cell (rel >= 0.95; at most 6, drawn at
            random if more) + uniform draws from the other cells; option order shuffled.
  setting Z no target rows.  setting R: 4 target cells drawn uniformly from all of the target's cells (separate
            generator), shown with their outcomes and removed from the option set; dropped from R when no
            near-optimal option remains.
  sources   ranked by the table's similarity rule (addendum section 2); the top 3 are retrieved.
  prompts   rendered here (RxnOptBench style, rxnopt.PRIOR_INSTR unchanged) for the two LLM arms x two settings, so the
            question file fixes every prompt before any LLM call.

Writes runs/test_L/questions.json (per-question; git-ignored) and runs/results/test_L/build_summary.json (counts only).
Prints only counts (no outcome statistic).
Usage: .venv/bin/python -I scripts/test_L/build.py
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json
import sys
import warnings
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts" / "mech_role", ROOT / "scripts" / "arcgp", ROOT / "scripts" / "holdout_v2"):
    sys.path.insert(0, str(_p))

import ord_load as OL  # noqa: E402
import run_holdout as H  # noqa: E402
import run_v2 as V  # noqa: E402

from chemharness import rxnopt  # noqa: E402

QDIR = ROOT / "runs" / "test_L"
QFILE = QDIR / "questions.json"
RES = ROOT / "runs" / "results" / "test_L"
SUMMARY = RES / "build_summary.json"
TABLES = ("H1", "H2", "H3", "K", "C")
SEED = 20261204
N_OPT, MAX_NEAR, N_ROWS_R, K_RET, HIT = 24, 6, 4, 3, 0.95
SYSTEM = "You are an expert synthetic organic chemist."          # = rxnopt.prior_messages
INTRO = "Reaction from a condition-screening table in a recent organic-chemistry paper."   # = rxnopt.render_question

H3_BASE = {"O=C([O-])C(C)(C)C.[Cs+]": "CsOPiv", "O=C([O-])C(C)(C)C.[K+]": "KOPiv", "O=C([O-])C.[Cs+]": "CsOAc",
           "O=C([O-])C.[K+]": "KOAc"}
H3_SOLV = {"CC(N(C)C)=O": "DMAc", "CC1=CC=C(C)C=C1": "p-xylene", "CCCC#N": "butyronitrile",
           "CCCCOC(C)=O": "butyl acetate"}
NOT_GIVEN = "as in the source table (not given in the data file)"


def fmt_num(v: float) -> str:
    return format(float(v), ".4g")


# ================================================================================================ tables
def load_tables() -> dict:
    data = {}
    for tb in ("H1", "H2", "H3"):
        data[tb] = H.table_data(tb)
    kc = V.load_tables({"K": V.DEFAULT["K"], "C": V.DEFAULT["C"]})
    data.update(kc)
    return data


def budget_of(tb: str, d: dict) -> int:
    return int(H.BUDGET[tb]) if tb in ("H1", "H2", "H3") else int(d["_info"]["budget"])


def ord_context(tb: str) -> dict:
    """Outcome-free per-task context of K / C from the ORD records: desired product SMILES, reaction type,
    electrophile, TFA work-up and aqueous base flags, and the real catalyst name of every K catalyst position."""
    path = V.DEFAULT[tb]
    rows = OL.read_rows(path)
    dz = V.design(tb, path)
    out = {"task": {}, "cat_name": {}}
    for x, (_, r) in zip(dz["records"], rows):
        t = x["task"]
        prods, custom = set(), set()
        for o in r.get("outcomes", []):
            s = OL.outcome_structure(o)
            for p in s["products"]:
                if p["is_desired_product"] and p["reaction_role"] == "PRODUCT":
                    prods.update(v for ty, v in p["identifiers"] if ty == "SMILES")
                elif p["reaction_role"] == "PRODUCT" and not any(ty == "SMILES" for ty, _ in p["identifiers"]):
                    custom.update(v for ty, v in p["identifiers"] if ty == "CUSTOM")
        if not prods and custom:            # K: two amino-alcohol partners, product not identified in the record
            prods = {f"coupling product not identified in the source record (recorded as '{sorted(custom)[0]}')"}
        tfa = any((OL.name_of(c) or "") == "TFA" for w in r.get("workups", [])
                  for c in w.get("input", {}).get("components", []))
        e = out["task"].setdefault(t, {"product": set(), "tfa": set(), "rtype": set(), "electrophile": set(),
                                       "water": set()})
        e["product"].update(prods)
        e["tfa"].add(tfa)
        if tb == "K":
            e["rtype"].add(x["rtype"])
            e["electrophile"].add(x["electrophile"])
            e["water"].add(any(c.get("reaction_role") == "SOLVENT" for c in r["inputs"]["Base"]["components"]))
    for t, e in out["task"].items():
        for k in list(e):
            vals = sorted(e[k], key=str)
            assert len(vals) <= 1, (tb, t, k, vals)
            e[k] = vals[0] if vals else None
    if tb == "K":
        slots = OL.k_catalyst_slots(dz["records"])
        out["cat_name"] = {(rt, slot): name for (rt, name), slot in slots.items()}
    out["names"] = dz["names"]
    return out


# ================================================================================================ rendering
class Renderer:
    """Table-specific pieces of the RxnOptBench-style question text."""

    def __init__(self, tb: str, d: dict, ctx: dict | None):
        self.tb, self.d, self.ctx = tb, d, ctx
        self.cs = d["cs"]
        self.factors = d["factors"]

    # ---------------------------------------------------------------- per task
    def _ktask(self, i):
        return self.ctx["task"][self.cs[i].meta["task"]]

    def reaction_type(self, i) -> str:
        tb = self.tb
        if tb == "H1":
            return "Pd-catalysed C-N cross-coupling"
        if tb == "H2":
            return "Ni-catalysed borylation"
        if tb == "H3":
            return "Pd-catalysed direct C-H arylation"
        if tb == "K":
            return self._ktask(i)["rtype"]
        return "Chan-Lam N-arylation of a primary sulfonamide with an arylboronic acid (copper-mediated)"

    def reactants(self, i) -> list:
        c, tb = self.cs[i], self.tb
        if tb == "H1":
            return [f"electrophile {c.attrs['electrophile']} (structure not given in the data file)",
                    f"nucleophile {c.attrs['nucleophile']} (structure not given in the data file)"]
        if tb == "H2":
            return [f"substrate {c.attrs['substrate']} (aryl electrophile; structure not given in the data file)"]
        if tb == "H3":
            return ["the same substrates throughout the table (structures not given in the data file)"]
        if tb == "K":
            e = self._ktask(i)
            return [f"{e['electrophile']} (limiting)", c.meta["task"]]
        sul, ba = c.meta["task"]
        return [sul, ba]

    def product(self, i) -> str:
        c, tb = self.cs[i], self.tb
        if tb == "H1":
            return f"C-N coupling product of {c.attrs['electrophile']} and {c.attrs['nucleophile']}"
        if tb == "H2":
            return f"borylation product of {c.attrs['substrate']}"
        if tb == "H3":
            return "the direct-arylation product (structure not given in the data file)"
        return self._ktask(i)["product"] if tb == "K" else self.ctx["task"][c.meta["task"]]["product"]

    def outcome_label(self) -> str:
        return {"H1": "outcome: relative_count = product MS ion count divided by a per-substrate-pair normaliser "
                      "(unitless)",
                "H2": "outcome: yield (%)", "H3": "outcome: yield (%)",
                "K": "outcome: LC-MS peak area of the product normalised against an internal standard (relative, "
                     "not an absolute yield; unitless)",
                "C": "outcome: UPLC-MS assay yield of the mono-N-arylated sulfonamide (%)"}[self.tb]

    def fixed(self, i) -> list:
        c, tb = self.cs[i], self.tb
        if tb == "H1":
            L = ["scale: nanomole-scale high-throughput plate", f"other conditions: {NOT_GIVEN}"]
        elif tb == "H2":
            L = [f"solvent: {c.attrs['solvent']}", f"nickel source, boron reagent, temperature, time: {NOT_GIVEN}"]
        elif tb == "H3":
            L = [f"concentration: {c.attrs['conc']} M", f"temperature: {c.attrs['temp']} °C",
                 f"palladium source, substrates, time: {NOT_GIVEN}"]
        elif tb == "K":
            e = self._ktask(i)
            L = ["temperature: 90 °C", "time: 16 h", "atmosphere: nitrogen (sealed)",
                 "amounts: aryl bromide 10 µmol (limiting), coupling partner 20 µmol, Pd precatalyst 1 µmol, base "
                 "20 µmol, solvent 200 µL"]
            if e["water"]:
                L.append("water: 50 µL added with the base")
            if e["tfa"]:
                L.append("work-up: TFA treatment (2 h) before analysis")
        else:
            L = ["temperature: 60 °C", "time: 18 h", "atmosphere: air", "amounts: sulfonamide 10 µmol, boronic acid "
                 "15 µmol, copper source 2 µmol, base 20 µmol (where present), solvent 200 µL"]
        return L + [self.outcome_label()]

    # ---------------------------------------------------------------- conditions
    def factor_label(self, f: str) -> str:
        return {"ligand_name": "ligand", "Base_SMILES": "base", "Ligand_SMILES": "ligand",
                "Solvent_SMILES": "solvent"}.get(f, f)

    def level(self, i, f: str, v: str) -> str:
        """Display of level v of factor f as run in task i."""
        tb = self.tb
        if tb == "H3":
            if f == "Base_SMILES":
                return f"{H3_BASE[v]} [{v}]"
            if f == "Solvent_SMILES":
                return f"{H3_SOLV[v]} [{v}]"
            return v
        if tb == "K" and f == "catalyst":
            return self.ctx["cat_name"][(self._ktask(i)["rtype"], v)]
        return v

    def cell_levels(self, i, pos: int) -> list:
        x = self.cs[i].cands[pos]
        return [(f, next(iter(x[f]))) for f in self.factors]

    def option_text(self, i, pos: int) -> str:
        return "; ".join(f"{self.factor_label(f)} = {self.level(i, f, v)}" for f, v in self.cell_levels(i, pos))

    def row_text(self, i, pos: int) -> str:
        return "; ".join(f"{self.factor_label(f)}={self.level(i, f, v)}" for f, v in self.cell_levels(i, pos))

    def outcome_text(self, v: float) -> str:
        if self.tb == "H1":
            return f"relative_count={fmt_num(v)}"
        if self.tb == "K":
            return f"normalised product LC-MS area={fmt_num(v)}"
        if self.tb == "C":
            return f"assay yield={fmt_num(v)}%"
        return f"yield={fmt_num(v)}%"

    # ---------------------------------------------------------------- sources
    def source_header(self) -> str:
        what = {"H1": "other electrophile-nucleophile pairs", "H2": "other substrate-solvent combinations",
                "H3": "other concentration-temperature settings", "K": "other coupling partners",
                "C": "other sulfonamide-boronic acid pairs"}[self.tb]
        return (f"Measured outcomes of the option conditions for {what} from the same screening table "
                "(most similar first):")

    def source_desc(self, s: int, i: int) -> str:
        c, tb = self.cs[s], self.tb
        if tb == "H1":
            return f"electrophile {c.attrs['electrophile']} + nucleophile {c.attrs['nucleophile']}"
        if tb == "H2":
            return f"substrate {c.attrs['substrate']} in {c.attrs['solvent']}"
        if tb == "H3":
            return f"concentration {c.attrs['conc']} M, temperature {c.attrs['temp']} °C"
        if tb == "K":
            es, et = self._ktask(s), self._ktask(i)
            txt = f"coupling partner {c.meta['task']} ({es['rtype']}"
            if es["electrophile"] != et["electrophile"]:
                txt += f" with aryl bromide {es['electrophile']}"
            return txt + ")"
        sul, ba = c.meta["task"]
        return f"sulfonamide {sul} + boronic acid {ba}"

    def source_note(self, s: int, i: int, pos: int) -> str:
        """K only: a source of the other reaction type ran a different catalyst in the same catalyst position."""
        if self.tb != "K":
            return ""
        rs, rt = self._ktask(s)["rtype"], self._ktask(i)["rtype"]
        if rs == rt:
            return ""
        slot = next(iter(self.cs[i].cands[pos]["catalyst"]))
        a, b = self.ctx["cat_name"][(rs, slot)], self.ctx["cat_name"][(rt, slot)]
        return "" if a == b else f" (catalyst in this run: {a})"

    # ---------------------------------------------------------------- question
    def messages(self, i: int, opts: list, setting: str, arm: str, rows: list, src: list) -> list:
        c = self.cs[i]
        L = [INTRO, f"Reaction type: {self.reaction_type(i)}.",
             "Reactants: " + "; ".join(self.reactants(i)), "Product: " + self.product(i), "Conditions held fixed:"]
        L += [f"- {x}" for x in self.fixed(i)]
        if setting == "R":
            L.append("Previously run entries for this reaction from the same screening table (conditions and "
                     "observed outcome; these conditions are not among the options):")
            for j, pos in enumerate(rows, 1):
                L.append(f"  R{j}: {self.row_text(i, pos)} -> {self.outcome_text(c.y[pos])}")
        L.append(f"The candidate condition sets differ in: {', '.join(self.factor_label(f) for f in self.factors)}.")
        for k, pos in enumerate(opts, 1):
            L.append(f"Option {k}: {self.option_text(i, pos)}")
        if arm == "retrieval":
            Y, idx = self.d["Y"], self.d["idx"][i]
            L.append(self.source_header())
            for s in src:
                desc = self.source_desc(s, i)
                for k, pos in enumerate(opts, 1):
                    v = Y[s, idx[pos]]
                    assert np.isfinite(v), (self.tb, s, pos)
                    L.append(f"{desc}: Option {k}{self.source_note(s, i, pos)} -> {self.outcome_text(v)}")
        user = "\n".join(L) + "\n\n" + rxnopt.PRIOR_INSTR % len(opts)
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


# ================================================================================================ similarity
def ranking(tb: str, d: dict, i: int) -> tuple:
    """Sources of target i in retrieval order, with the sort keys (addendum section 2)."""
    cs = d["cs"]
    src = [j for j in range(len(cs)) if j != i]
    if tb in ("H3", "K", "C"):
        S = d["sim"]
        key = {j: (float(S[i, j]),) for j in src}
    elif tb == "H1":
        a = cs[i].attrs
        key = {j: (sum(cs[j].attrs[k] == a[k] for k in ("electrophile", "nucleophile")),) for j in src}
    else:                                   # H2: shared components, then identical substrate (Tanimoto 1)
        a = cs[i].attrs
        key = {j: (sum(cs[j].attrs[k] == a[k] for k in ("substrate", "solvent")),
                   int(cs[j].attrs["substrate"] == a["substrate"])) for j in src}
    order = sorted(src, key=lambda j: tuple(-x for x in key[j]) + (j,))      # ties: loader order
    return order, {j: list(key[j]) for j in src}


# ================================================================================================ build
def build() -> tuple:
    warnings.simplefilter("ignore", RuntimeWarning)
    data = load_tables()
    ctx = {tb: ord_context(tb) for tb in ("K", "C")}
    qs, summ = [], {}
    for tno, tb in enumerate(TABLES):
        d = data[tb]
        rend = Renderer(tb, d, ctx.get(tb))
        cs = d["cs"]
        assert not np.isnan(d["Y"]).any(), tb
        s = {"n_tasks": len(cs), "cells_per_task": sorted({len(c.y) for c in cs}), "budget": budget_of(tb, d),
             "n_options_Z": Counter(), "n_options_R": Counter(), "dropped_R": 0, "near_options_capped": 0,
             "top1_ties_broken_by_loader_order": 0, "top3_boundary_ties_broken_by_loader_order": 0}
        if tb == "K":
            s["questions_with_cross_type_source_in_top3"] = 0
        if tb == "H2":
            s["questions_with_same_substrate_sibling_as_top1"] = 0
        for i, c in enumerate(cs):
            rel = c.rel
            Na = len(c.y)
            rng = np.random.default_rng(np.random.SeedSequence([SEED, tno, i]))
            if Na <= N_OPT:
                opts = np.arange(Na)
            else:
                near = np.flatnonzero(rel >= HIT)
                if len(near) > MAX_NEAR:
                    near = np.sort(rng.choice(near, MAX_NEAR, replace=False))
                    s["near_options_capped"] += 1
                other = np.setdiff1d(np.arange(Na), near)
                fill = np.sort(rng.choice(other, N_OPT - len(near), replace=False))
                opts = np.concatenate([near, fill])
            opts = [int(x) for x in rng.permutation(opts)]
            rng_r = np.random.default_rng(np.random.SeedSequence([SEED, tno, i, 1]))
            rows = [int(x) for x in rng_r.choice(Na, N_ROWS_R, replace=False)]
            opts_r = [p for p in opts if p not in set(rows)]
            drop_r = not any(rel[p] >= HIT for p in opts_r)
            order, key = ranking(tb, d, i)
            top = order[:K_RET]
            if key[order[0]] == key[order[1]]:
                s["top1_ties_broken_by_loader_order"] += 1
            if len(order) > K_RET and key[order[K_RET - 1]] == key[order[K_RET]]:
                s["top3_boundary_ties_broken_by_loader_order"] += 1
            if tb == "K":
                rt = ctx["K"]["task"][c.meta["task"]]["rtype"]
                s["questions_with_cross_type_source_in_top3"] += int(any(
                    ctx["K"]["task"][cs[j].meta["task"]]["rtype"] != rt for j in top))
            if tb == "H2":
                s["questions_with_same_substrate_sibling_as_top1"] += int(cs[order[0]].attrs["substrate"] ==
                                                                          c.attrs["substrate"])
            msgs = {"knowledge_Z": rend.messages(i, opts, "Z", "knowledge", rows, top),
                    "retrieval_Z": rend.messages(i, opts, "Z", "retrieval", rows, top)}
            if not drop_r:
                msgs["knowledge_R"] = rend.messages(i, opts_r, "R", "knowledge", rows, top)
                msgs["retrieval_R"] = rend.messages(i, opts_r, "R", "retrieval", rows, top)
            s["n_options_Z"][len(opts)] += 1
            if drop_r:
                s["dropped_R"] += 1
            else:
                s["n_options_R"][len(opts_r)] += 1
            qs.append({"qid": f"{tb}:{c.name}", "table": tb, "ti": i, "target": c.name, "n_cells": Na,
                       "budget": budget_of(tb, d), "options": {"Z": opts, "R": None if drop_r else opts_r},
                       "grid": {"Z": [int(d["idx"][i][p]) for p in opts],
                                "R": None if drop_r else [int(d["idx"][i][p]) for p in opts_r]},
                       "rel": {"Z": [float(rel[p]) for p in opts], "R": None if drop_r else [float(rel[p]) for p in opts_r]},
                       "R_rows": rows, "R_rows_y": [float(c.y[p]) for p in rows], "dropped_R": bool(drop_r),
                       "sources_ranked": order, "sim_key": {str(j): key[j] for j in order}, "top3": top,
                       "messages": msgs})
        s["n_options_Z"] = dict(sorted(s["n_options_Z"].items()))
        s["n_options_R"] = dict(sorted(s["n_options_R"].items()))
        s["n_questions_Z"] = len(cs)
        s["n_questions_R"] = len(cs) - s["dropped_R"]
        summ[tb] = s
    return qs, summ


def main():
    qs, summ = build()
    QDIR.mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)
    QFILE.write_text(json.dumps({"seed": SEED, "tables": TABLES, "questions": qs}, indent=0, ensure_ascii=False))
    tot = {"n_questions_Z": sum(s["n_questions_Z"] for s in summ.values()),
           "n_questions_R": sum(s["n_questions_R"] for s in summ.values()),
           "dropped_R": sum(s["dropped_R"] for s in summ.values())}
    SUMMARY.write_text(json.dumps({"tables": summ, "total": tot}, indent=1))
    print(json.dumps({"tables": summ, "total": tot}, indent=1))
    print(f"wrote {QFILE.relative_to(ROOT)} ({len(qs)} questions)")


if __name__ == "__main__":
    main()
