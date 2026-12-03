"""Test L2 loader (research/prereg/test_L2_prereg.md): the four public tables S, R, B, A.

Step 2 of the pre-registration ("metadata"): factors, levels, tasks, completeness, attributes and similarity of every
table, by the design rules of section 4. NOTHING in the metadata path reads, prints or writes an outcome value or an
outcome statistic: completeness only asks whether an outcome value is recorded for a reaction. The constant-outcome
task rule needs outcomes; it is applied by the question builder (scripts/test_L2/build.py, step 3), which reads outcomes
anyway (near-optimal options), as test L's builder did.

  S  Cernak Suzuki informer        ORD ord_dataset-3b8a2ef300e145468579027f206a3ac8   task = (aryl halide, boron reagent)
  R  Cernak reductive amination    ORD ord_dataset-2be11f57f3304e678ea8469baf6dd1bc   task = carbonyl compound
                                   ('optimisation' experiment set only)
  B  Nippa late-stage borylation   ETHmodlab/lsfml lsfml/data/experimental_rxndata.csv task = substrate
  A  AIChemEco amide coupling      ORD ord_dataset-47eaacc46c3a4487bbdf99adb1a15e41   task = (amine, carboxylic acid)

Data files are untrusted: they are passed by path, read with pyarrow / csv only, and Python runs with -I.
Usage: .venv/bin/python -I scripts/test_L2/load.py metadata
"""
from __future__ import annotations

import csv
import itertools
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts" / "holdout_v2"):
    sys.path.insert(0, str(_p))
import ord_load as OL  # noqa: E402

RAW = ROOT / "data" / "raw" / "l2"
FILES = {"S": RAW / "S_cernak_suzuki" / "ord_dataset-3b8a2ef300e145468579027f206a3ac8.parquet",
         "R": RAW / "R_cernak_redam" / "ord_dataset-2be11f57f3304e678ea8469baf6dd1bc.parquet",
         "B": RAW / "B_nippa_borylation" / "experimental_rxndata.csv",
         "A": RAW / "A_aichemeco_amide" / "ord_dataset-47eaacc46c3a4487bbdf99adb1a15e41.parquet"}
TABLES = ("S", "R", "B", "A")
TITLE = {"S": "Cernak Suzuki informer", "R": "Cernak reductive amination (optimisation set)",
         "B": "Nippa late-stage C-H borylation", "A": "AIChemEco amide coupling"}
OUT = ROOT / "runs" / "results" / "test_L2"
META_JSON, META_MD = OUT / "metadata.json", OUT / "metadata.md"
SEED = 20261205
MIN_TASKS = {"S": 30, "R": 12, "B": 30, "A": 30}
MIN_CELLS, COMPLETE, CAP = 12, 0.9, 120


def budget_rule(N: int) -> int:
    """Test B / test L (K, C) budget rule: B = 8 if N <= 24; 10 if 24 < N <= 64; 20 if N > 64 (walk cap = B + 1)."""
    return 8 if N <= 24 else (10 if N <= 64 else 20)


def _one(xs, what):
    xs = list(xs)
    if len(xs) != 1:
        raise ValueError(f"expected exactly one {what}, got {xs}")
    return xs[0]


def _ident(r: dict, details: str):
    return next((i.get("value") for i in r.get("identifiers", []) if i.get("details") == details), None)


def _amt(c: dict) -> str:
    a = c.get("amount") or {}
    for k in ("moles", "volume", "mass"):
        if k in a:
            v = a[k].get("value")
            u = a[k].get("units", "").lower()
            u = {"nanomole": "nmol", "micromole": "µmol", "millimole": "mmol", "nanoliter": "nL",
                 "microliter": "µL"}.get(u, u)
            return f"{v:g} {u}"
    return ""


def _desired_products(r: dict) -> set:
    out = set()
    for o in r.get("outcomes", []):
        for p in OL.outcome_structure(o)["products"]:
            if p["is_desired_product"] and p["reaction_role"] == "PRODUCT":
                out.update(v for ty, v in p["identifiers"] if ty == "SMILES")
    return out


# ================================================================================================ outcomes
# Used ONLY by the question builder (step 3); never by the metadata path.
def _norm_area(r: dict):
    """Product UPLC-MS area divided by the internal-standard area ('Pdt-to-IS Ratio': AREA with uses_internal_standard
    and is_normalized) of the desired product; None if absent."""
    vals = [m for o in r.get("outcomes", []) for p in o.get("products", [])
            if p.get("is_desired_product") and p.get("reaction_role") == "PRODUCT"
            for m in p.get("measurements", []) if m.get("type") == "AREA" and m.get("uses_internal_standard")
            and m.get("is_normalized")]
    m = _one(vals, "normalised product AREA measurement")
    return m.get("float_value", {}).get("value")


def _yield_pct(r: dict):
    vals = [m for o in r.get("outcomes", []) for p in o.get("products", []) if p.get("is_desired_product")
            for m in p.get("measurements", []) if m.get("type") == "YIELD"]
    m = _one(vals, "desired-product YIELD measurement")
    return m.get("percentage", {}).get("value")


def _b_outcome(row: dict):
    """B: LC-MS yield as the authors' regression target ('mono' target of lsfml/experimental/net_utils.py:
    mono_bo + di_bo); None if either is blank."""
    a, b = row.get("mono_bo", ""), row.get("di_bo", "")
    if a.strip() == "" or b.strip() == "":
        return None
    return float(a) + float(b)


def _present(tb: str, raw) -> bool:
    """Completeness only: is an outcome value recorded (the value is not returned)."""
    if tb in ("S", "R"):
        return _norm_area(raw) is not None
    if tb == "A":
        return _yield_pct(raw) is not None
    return _b_outcome(raw) is not None


def outcome(tb: str, raw):
    if tb in ("S", "R"):
        return _norm_area(raw)
    if tb == "A":
        return _yield_pct(raw)
    return _b_outcome(raw)


# ================================================================================================ raw records
def read_raw(tb: str) -> list:
    """[(reaction id, raw record)] of the table, in file order (R: the 'optimisation' experiment set only)."""
    path = FILES[tb]
    if tb == "B":
        with open(path, newline="") as f:
            return [(r["rxn_id"], r) for r in csv.DictReader(f)]
    rows = OL.read_rows(path)
    if tb == "R":
        rows = [(i, r) for i, r in rows if _ident(r, "experiment set") == "optimisation"]
    return rows


B_LIGAND = {"N=1C=CC(=CC1C=2N=CC=C(C2)C(C)(C)C)C(C)(C)C": "dtbpy (4,4'-di-tert-butyl-2,2'-bipyridine)",
            "N=1C=CC(=CC1C=2N=CC=C(C2)C)C": "dmbpy (4,4'-dimethyl-2,2'-bipyridine)",
            "N=1C=CC=C2C=CC=3C=CC=NC3C12": "phen (1,10-phenanthroline)",
            "N=1C=C(C(=C2C=CC3=C(N=CC(=C3C)C)C12)C)C": "Me4phen (3,4,7,8-tetramethyl-1,10-phenanthroline)",
            "N1=CC=CC2=CC=CC(N)=C12": "8-aminoquinoline",
            "N=1C=CC=CC1C=NN(CC=2C=CC=CC2)CC=3C=CC=CC3": "picolinaldehyde N,N-dibenzylhydrazone"}
B_SOLVENT = {"C1CCCCC1": "cyclohexane", "N#CC": "MeCN", "O(C)C1CCCC1": "CPME (cyclopentyl methyl ether)",
             "O1CCCC1C": "2-MeTHF"}
B_FIXED_COLS = ("rxn_scale_mol", "rxn_temp_C", "rxn_time_h", "rxn_atm", "rxn_c_moll", "catalyst", "catalyst_eq",
                "ligand_eq", "reagent", "reagent_eq", "solvent_ratio")


def records(tb: str, raw: list) -> dict:
    """Outcome-blind design records: per reaction the task key, the candidate condition factors (components that vary
    over the table) and the presence flag; per task its components, desired product and display data."""
    recs, tasks, fixed = [], {}, {}
    if tb == "S":
        cand = ["precatalyst", "base", "base stock solvent"]
        for rid, r in raw:
            inp = r["inputs"]
            hal = _one([c for c in inp["Aryl Halide Core Solution"]["components"] if c.get("reaction_role") == "REACTANT"],
                       "aryl halide")
            bor = _one([c for c in inp["Boronic Acid/Ester Solution"]["components"]
                        if c.get("reaction_role") == "REACTANT"], "boron reagent")
            cat = _one([OL.name_of(c) for c in inp["Catalyst Solution"]["components"]
                        if c.get("reaction_role") == "CATALYST"], "precatalyst")
            base = _one([OL.name_of(c) for c in inp["Base Solution"]["components"] if c.get("reaction_role") != "SOLVENT"],
                        "base")
            bsol = _one([OL.name_of(c) for c in inp["Base Solution"]["components"] if c.get("reaction_role") == "SOLVENT"],
                        "base solvent")
            key = (OL.smiles_of(hal), OL.smiles_of(bor))
            e = tasks.setdefault(key, {"components": {"aryl halide": key[0], "boron reagent": key[1]},
                                       "product": set(), "core_id": set()})
            e["product"].update(_desired_products(r))
            e["core_id"].add(next((i["value"] for i in hal["identifiers"] if i.get("details") == "Core ID"), None))
            recs.append({"rid": rid, "task": key, "levels": {"precatalyst": cat, "base": base,
                                                             "base stock solvent": {"H2O": "water"}.get(bsol, bsol)},
                         "present": _present(tb, r)})
        order = sorted(tasks, key=lambda k: (sorted(tasks[k]["core_id"])[0], k[1]))
        cores = sorted({sorted(tasks[k]["core_id"])[0] for k in order})
        bors = sorted({k[1] for k in order})
        names = {k: f"{sorted(tasks[k]['core_id'])[0].replace('Core_', 'X')}+B{bors.index(k[1]) + 1:02d}" for k in order}
        fixed["n_halides"], fixed["n_boron"] = len(cores), len(bors)
    elif tb == "R":
        cand = ["solvent", "Ti(OiPr)4", "acetic acid", "staurosporine stock volume"]
        core = None
        for rid, r in raw:
            inp = r["inputs"]
            carb = _one([OL.smiles_of(c) for c in inp["aldehyde/ketone solution"]["components"]
                         if c.get("reaction_role") == "REACTANT"], "carbonyl").strip()
            core_c = _one([c for c in inp["core solution"]["components"] if c.get("reaction_role") == "REACTANT"], "core")
            core = OL.smiles_of(core_c)
            solv = _one(sorted({OL.name_of(c) for k in inp for c in inp[k]["components"]
                                if c.get("reaction_role") == "SOLVENT"}), "solvent")
            ti = _one([_amt(c) for c in inp["Ti(OiPr)4 solution"]["components"] if c.get("reaction_role") == "REAGENT"],
                      "Ti amount")
            ac = _one([_amt(c) for c in inp["acetic acid"]["components"] if c.get("reaction_role") == "REAGENT"],
                      "AcOH amount")
            cv = _one([_amt(c) for c in inp["core solution"]["components"] if c.get("reaction_role") == "SOLVENT"],
                      "core stock volume")
            tot = sum(c["amount"]["volume"]["value"] for k in inp for c in inp[k]["components"]
                      if c.get("reaction_role") == "SOLVENT")
            e = tasks.setdefault(carb, {"components": {"carbonyl compound": carb}, "product": set(), "total_nL": {}})
            e["product"].update(_desired_products(r))
            e["total_nL"].setdefault(cv, set()).add(tot)
            recs.append({"rid": rid, "task": carb, "levels": {"solvent": solv, "Ti(OiPr)4": ti, "acetic acid": ac,
                                                              "staurosporine stock volume": cv},
                         "present": _present(tb, r)})
        order = sorted(tasks)
        names = {k: f"c{j + 1:02d}" for j, k in enumerate(order)}
        fixed["staurosporine"] = core
    elif tb == "B":
        cand = ["ligand", "solvent"]
        for c in B_FIXED_COLS:
            fixed[c] = _one(sorted({r[c] for _, r in raw}), c)
        for rid, r in raw:
            key = r["educt"]
            tasks.setdefault(key, {"components": {"substrate": key}, "product": set(),
                                   "drug": set()})["drug"].add(r["drug"])
            recs.append({"rid": rid, "task": key,
                         "levels": {"ligand": f"{B_LIGAND[r['ligand']]} [{r['ligand']}]",
                                    "solvent": f"{B_SOLVENT[r['solvent']]} [{r['solvent']}]"},
                         "present": _present(tb, r)})
        order = sorted(tasks)
        names = {k: f"s{j + 1:02d}" for j, k in enumerate(order)}
    else:   # A
        cand = ["activation agent", "additive", "base"]
        for rid, r in raw:
            inp = r["inputs"]
            am = _one([OL.smiles_of(c) for c in inp["amine"]["components"] if c.get("reaction_role") == "REACTANT"], "amine")
            ac = _one([OL.smiles_of(c) for c in inp["carboxylic acid"]["components"]
                       if c.get("reaction_role") == "REACTANT"], "acid")
            lv = {}
            for k in cand:
                cs_ = [c for c in inp.get(k, {}).get("components", []) if c.get("reaction_role") == "REAGENT"]
                lv[k] = " + ".join(f"{OL.name_of(c) or OL.smiles_of(c)} ({_amt(c)})" for c in cs_) if cs_ else "none"
            key = (am, ac)
            e = tasks.setdefault(key, {"components": {"amine": am, "carboxylic acid": ac}, "product": set()})
            e["product"].update(_desired_products(r))
            recs.append({"rid": rid, "task": key, "levels": lv, "present": _present(tb, r),
                         "condition_id": _ident(r, "Condition ID")})
        order = sorted(tasks)
        ams = sorted({k[0] for k in order})
        acs = sorted({k[1] for k in order})
        names = {k: f"N{ams.index(k[0]) + 1:02d}+C{acs.index(k[1]) + 1:02d}" for k in order}
        fixed["n_amines"], fixed["n_acids"] = len(ams), len(acs)
    for k, e in tasks.items():
        p = sorted(e["product"])
        assert len(p) <= 1, (tb, k, p)
        e["product"] = p[0] if p else None
    return {"recs": recs, "cand": cand, "tasks": tasks, "order": order, "names": names, "fixed": fixed}


# ================================================================================================ grid rule (section 4)
def grid(tb: str, R: dict) -> dict:
    """Section 4 grid and completeness rules. Candidate factors that are constant over the table are not factors."""
    recs, order = R["recs"], R["order"]
    cand = [f for f in R["cand"] if len({x["levels"][f] for x in recs}) > 1]
    levels = {f: sorted({x["levels"][f] for x in recs}) for f in cand}
    cells_all = sorted({tuple(x["levels"][f] for f in cand) for x in recs})
    n_full = math.prod(len(v) for v in levels.values())
    factorial = len(cand) >= 2 and n_full == len(cells_all)
    if factorial:
        factors = cand
        cell_of = {c: c for c in cells_all}
        grid_levels = levels
    else:
        factors = ["condition"]
        cell_of = {c: (", ".join(f"{f}: {v}" for f, v in zip(cand, c) if not (tb == "A" and v == "none")),)
                   for c in cells_all}
        grid_levels = {"condition": sorted(set(cell_of.values()))}
    for x in recs:
        x["cell"] = cell_of[tuple(x["levels"][f] for f in cand)]
    cells = sorted(set(cell_of.values()))
    assert len(cells) == len(cells_all), "two candidate cells map to one label"
    task_cells, reps = {t: set() for t in order}, {t: Counter() for t in order}
    for x in recs:
        reps[x["task"]][x["cell"]] += 1
        if x["present"]:
            task_cells[x["task"]].add(x["cell"])
    # completeness and the greedy cell-drop rule
    kept_cells = list(cells)
    dropped_cells = []

    def comp_of(cs):
        s = set(cs)
        return {t: len(task_cells[t] & s) / len(cs) for t in order}

    comp = comp_of(kept_cells)
    qual = [t for t in order if comp[t] >= COMPLETE - 1e-12]
    status = "kept"
    while len(qual) < MIN_TASKS[tb]:
        if len(kept_cells) - 1 < MIN_CELLS:
            status = "dropped (fewer than the minimum tasks even with the greedy cell drop)"
            break
        cnt = {c: sum(c in task_cells[t] for t in order) for c in kept_cells}
        worst = min(kept_cells, key=lambda c: (cnt[c], kept_cells.index(c)))
        kept_cells.remove(worst)
        dropped_cells.append({"cell": worst, "n_tasks_measured": cnt[worst]})
        comp = comp_of(kept_cells)
        qual = [t for t in order if comp[t] >= COMPLETE - 1e-12]
    if dropped_cells and factorial:
        factorial = False          # never happens on these tables (reported if it did)
    # size cap: a fixed random permutation of the qualifying tasks; the builder takes the first CAP non-constant ones
    rng = np.random.default_rng(SEED)
    perm = [qual[i] for i in rng.permutation(len(qual))] if len(qual) > CAP else list(qual)
    N = len(kept_cells)
    return {"factors": factors, "factorial": factorial, "candidate_factors": cand, "candidate_levels": levels,
            "n_candidate_full": n_full, "levels": grid_levels if not dropped_cells else
            {f: sorted({c[k] for c in kept_cells}) for k, f in enumerate(factors)},
            "cells": kept_cells, "N": N, "dropped_cells": dropped_cells, "completeness": comp, "qualifying": qual,
            "cap_order": perm, "capped": len(qual) > CAP, "status": status, "task_cells": task_cells, "reps": reps,
            "budget": budget_rule(N)}


# ================================================================================================ attributes (RDKit)
def _mol(s):
    from rdkit import Chem
    m = Chem.MolFromSmiles(s)
    if m is None:
        raise ValueError(f"RDKit cannot parse {s}")
    return m


def _alpha_branched(mol, carbonyl_c: int) -> bool:
    """Some carbon alpha to the carbonyl carbon bears >= 2 carbon substituents other than the carbonyl carbon."""
    for a in mol.GetAtomWithIdx(carbonyl_c).GetNeighbors():
        if a.GetSymbol() != "C":
            continue
        if sum(n.GetSymbol() == "C" and n.GetIdx() != carbonyl_c for n in a.GetNeighbors()) >= 2:
            return True
    return False


def attrs_S(halide: str, boron: str, product: str) -> dict:
    """Halide type of the reacting C-X (the halogen lost between the aryl halide and the desired product); heteroaryl
    halide (smallest ring holding the C-X carbon contains N, O or S); boron species; boron-bearing ring heteroaromatic
    (smallest all-aromatic ring holding the C-B carbon contains N, O or S)."""
    from rdkit import Chem
    m, p = _mol(halide), _mol(product)
    cnt = lambda mol, el: sum(a.GetSymbol() == el for a in mol.GetAtoms())   # noqa: E731
    lost = [el for el in ("F", "Cl", "Br", "I") if cnt(m, el) > cnt(p, el)]
    if len(lost) == 1 and lost[0] in ("Cl", "Br", "I"):
        el = lost[0]
        cx = [n.GetIdx() for a in m.GetAtoms() if a.GetSymbol() == el for n in a.GetNeighbors() if n.GetSymbol() == "C"]
        het = {OL._ring_has_hetero(m, c) for c in cx}
        htype = el
    else:
        htype, het = "other", set()
    assert len(het) == 1, (halide, het)
    b = _mol(boron)
    acid = b.HasSubstructMatch(Chem.MolFromSmarts("[BX3]([OX2H1])[OX2H1]"))
    bc = _one([n.GetIdx() for a in b.GetAtoms() if a.GetSymbol() == "B" for n in a.GetNeighbors()
               if n.GetSymbol() == "C"], "C-B carbon")
    bhet = b.GetAtomWithIdx(bc).GetIsAromatic() and OL._ring_has_hetero(b, bc, aromatic_only=True)
    return {"halide": htype, "heteroaryl_halide": "yes" if het.pop() else "no",
            "boron_species": "boronic acid" if acid else "boronate ester",
            "boron_ring_heteroaromatic": "yes" if bhet else "no"}


def attrs_R(carbonyl: str) -> dict:
    from rdkit import Chem
    m = _mol(carbonyl)
    ald = [x[0] for x in m.GetSubstructMatches(Chem.MolFromSmarts("[CX3H1](=O)[#6]"))]
    ket = [x[1] for x in m.GetSubstructMatches(Chem.MolFromSmarts("[#6][CX3](=O)[#6]"))]
    c = _one(set(ald) | set(ket), f"aldehyde / ketone carbon in {carbonyl}")
    return {"carbonyl": "aldehyde" if c in ald else "ketone",
            "aryl_carbonyl": "yes" if any(n.GetIsAromatic() for n in m.GetAtomWithIdx(c).GetNeighbors()) else "no",
            "alpha_branched": "yes" if _alpha_branched(m, c) else "no"}


def attrs_B(substrate: str) -> dict:
    m = _mol(substrate)
    rings = [r for r in m.GetRingInfo().AtomRings() if all(m.GetAtomWithIdx(i).GetIsAromatic() for i in r)]
    n = len(rings)
    return {"aromatic_N": "yes" if any(a.GetIsAromatic() and a.GetSymbol() == "N" for a in m.GetAtoms()) else "no",
            "aromatic_O_or_S": "yes" if any(a.GetIsAromatic() and a.GetSymbol() in ("O", "S") for a in m.GetAtoms())
            else "no",
            "aromatic_rings": str(n) if n < 3 else ">=3"}


AMIDE_SULFONAMIDE_N = "[NX3;H1,H2;!a]-[SX4](=O)=O"


def attrs_A(amine: str, acid: str) -> dict:
    """Acid: the carboxyl carbon's alpha atom aromatic or not; alpha-branched (as R). Amine: the nucleophilic N is the
    unique basic N-H amine N (ord_load.AMINE); where there is none (primary sulfonamides) the sulfonamide N; primary =
    2 H, secondary = 1 H; aniline = N bonded to an aromatic carbon."""
    from rdkit import Chem
    a = _mol(acid)
    cc = _one([x[0] for x in a.GetSubstructMatches(Chem.MolFromSmarts("[CX3](=O)[OX2H1,OX1-]"))], f"COOH in {acid}")
    alpha = _one([n for n in a.GetAtomWithIdx(cc).GetNeighbors() if n.GetSymbol() != "O"], "alpha atom")
    m = _mol(amine)
    hits = [x[0] for x in m.GetSubstructMatches(Chem.MolFromSmarts(OL.AMINE))]
    if not hits:
        hits = [x[0] for x in m.GetSubstructMatches(Chem.MolFromSmarts(AMIDE_SULFONAMIDE_N))]
    n = m.GetAtomWithIdx(_one(hits, f"nucleophilic N in {amine}"))
    return {"acid_carbon": "aromatic" if alpha.GetIsAromatic() else "aliphatic",
            "acid_alpha_branched": "yes" if _alpha_branched(a, cc) else "no",
            "amine_class": "primary" if n.GetTotalNumHs() == 2 else "secondary",
            "aniline": "yes" if any(x.GetSymbol() == "C" and x.GetIsAromatic() for x in n.GetNeighbors()) else "no"}


def attributes(tb: str, R: dict) -> dict:
    out = {}
    for t in R["order"]:
        e = R["tasks"][t]
        if tb == "S":
            out[t] = attrs_S(t[0], t[1], e["product"])
        elif tb == "R":
            out[t] = attrs_R(t)
        elif tb == "B":
            out[t] = attrs_B(t)
        else:
            out[t] = attrs_A(t[0], t[1])
    return out


def similarity(tb: str, tasks: list) -> np.ndarray:
    """Morgan Tanimoto (r = 2, 2048 bits) of the varying substrate; two-component tasks (S, A): mean over components."""
    if tb in ("R", "B"):
        return OL.tanimoto(list(tasks))
    a = sorted({t[0] for t in tasks})
    b = sorted({t[1] for t in tasks})
    Sa, Sb = OL.tanimoto(a), OL.tanimoto(b)
    ia, ib = [a.index(t[0]) for t in tasks], [b.index(t[1]) for t in tasks]
    return 0.5 * (Sa[np.ix_(ia, ia)] + Sb[np.ix_(ib, ib)])


# ================================================================================================ design
def design(tb: str) -> dict:
    raw = read_raw(tb)
    R = records(tb, raw)
    G = grid(tb, R)
    at = attributes(tb, R)
    return {"table": tb, "raw": raw, **R, "grid": G, "attrs": at, "n_rows": len(raw),
            "n_present": int(sum(x["present"] for x in R["recs"]))}


# ================================================================================================ metadata (step 2)
def metadata():
    OUT.mkdir(parents=True, exist_ok=True)
    md = ["# Test L2: metadata of the four tables (step 2, outcome-blind)", "",
          "Generated by `scripts/test_L2/load.py metadata`. Factors, levels, tasks, completeness, attributes and "
          "similarity only. No outcome value or outcome statistic was read or printed: completeness counts whether an "
          "outcome value is recorded, nothing else. The constant-outcome rule is applied by the question builder "
          "(step 3).", ""]
    js = {}
    for tb in TABLES:
        dz = design(tb)
        G = dz["grid"]
        if tb == "S":
            dup = {t: {c: n for c, n in dz["grid"]["reps"][t].items() if n > 1} for t in dz["order"]}
            short = [t for t in dz["order"] if len(G["task_cells"][t]) < G["N"]]
        qual = G["qualifying"]
        sel_note = (f"more than {CAP} qualify: the builder takes the first {CAP} non-constant tasks of a fixed random "
                    f"permutation of the qualifying tasks (numpy default_rng({SEED}).permutation)") if G["capped"] else \
            "at most 120 qualify: all are used (minus constant tasks, step 3)"
        sim = similarity(tb, qual)
        iu = np.triu_indices(len(qual), 1)
        att_c = {k: dict(Counter(dz["attrs"][t][k] for t in qual)) for k in next(iter(dz["attrs"].values()))}
        comps = Counter(round(G["completeness"][t], 4) for t in dz["order"])
        reps = Counter()
        for t in qual:
            reps.update(G["reps"][t][c] for c in G["cells"])
        missing = sum(len(set(G["cells"]) - G["task_cells"][t]) for t in qual)
        js[tb] = {"title": TITLE[tb], "file": str(FILES[tb].relative_to(ROOT)), "n_rows": dz["n_rows"],
                  "n_outcome_recorded": dz["n_present"], "candidate_factors": G["candidate_factors"],
                  "candidate_levels": G["candidate_levels"], "n_candidate_full_factorial": G["n_candidate_full"],
                  "factorial": G["factorial"], "factors": G["factors"], "levels": G["levels"], "N": G["N"],
                  "budget": G["budget"], "dropped_cells": G["dropped_cells"], "status": G["status"],
                  "n_tasks": len(dz["order"]), "n_qualifying": len(qual), "capped": G["capped"],
                  "missing_cells_in_qualifying": missing,
                  "replicates_in_qualifying": {str(k): v for k, v in sorted(reps.items())},
                  "completeness_counts": {str(k): v for k, v in sorted(comps.items())},
                  "attribute_counts_qualifying": att_c, "fixed": dz["fixed"],
                  "similarity_offdiag": {"median": float(np.median(sim[iu])), "min": float(sim[iu].min()),
                                         "max": float(sim[iu].max())},
                  "tasks": [{"name": dz["names"][t], "task": t, "attrs": dz["attrs"][t],
                             "product": dz["tasks"][t]["product"], "completeness": G["completeness"][t],
                             "qualifies": t in set(qual),
                             "cap_rank": (G["cap_order"].index(t) if t in set(G["cap_order"]) else None)}
                            for t in dz["order"]]}
        if tb == "A":
            ids = {}
            for x in dz["recs"]:
                ids.setdefault(x["cell"], set()).add(x["condition_id"])
            js[tb]["condition_ids_per_cell"] = {c[0]: sorted(v, key=int) for c, v in ids.items() if len(v) > 1}
            js[tb]["tasks_per_cell"] = {c[0]: sum(c in G["task_cells"][t] for t in dz["order"]) for c in G["cells"]}
        if tb == "R":
            js[tb]["total_volume_nL_by_stock_volume"] = {
                cv: sorted({v for t in dz["order"] for v in dz["tasks"][t]["total_nL"].get(cv, ())})
                for cv in G["levels"].get("staurosporine stock volume", [])}
        if tb == "S":
            js[tb]["tasks_below_full_grid"] = {dz["names"][t]: {"distinct_cells_measured": len(G["task_cells"][t]),
                                                               "replicated_cells": [list(c) for c in dup[t]]}
                                               for t in short}
        md += [f"## {tb}: {TITLE[tb]}", "",
               f"- File `{js[tb]['file']}`: {dz['n_rows']} reactions; an outcome value is recorded for {dz['n_present']}"
               " of them (presence only).",
               f"- Candidate condition factors (components that vary): " +
               "; ".join(f"**{f}** ({len(v)}): " + ", ".join(f"`{x}`" for x in v) for f, v in G["candidate_levels"].items()),
               f"- Distinct condition cells: {len(G['cells']) + len(G['dropped_cells'])}; full factorial of the candidate "
               f"factors would have {G['n_candidate_full']} -> "
               + ("**complete factorial: the factors are used**." if G["factorial"] else
                  "**not a complete factorial: one factor `condition`, one level per distinct condition**."),
               f"- Grid N = {G['N']} cells; dropped cells (greedy rule): {len(G['dropped_cells'])}; ARC-GP budget "
               f"(test-B / test-L rule) B = {G['budget']} (walk cap {G['budget'] + 1}).",
               f"- Tasks: {len(dz['order'])}; completeness (share of the N cells with a recorded outcome) -> tasks: "
               f"{dict(sorted(comps.items()))}. Qualifying (>= 90%): {len(qual)} (minimum {MIN_TASKS[tb]}); {sel_note}.",
               f"- Missing (task, cell) pairs among qualifying tasks (imputed additively): {missing}. Replicates per "
               f"(task, cell) among qualifying tasks -> count: {dict(sorted(reps.items()))} (replicates are averaged).",
               "- Attributes over qualifying tasks: " + "; ".join(f"{k}: " + ", ".join(f"{a} {n}" for a, n in v.items())
                                                                  for k, v in att_c.items()) +
               " (attributes constant over the retained tasks are dropped by the builder).",
               f"- Similarity (Morgan r=2, 2048 bits, Tanimoto{'; mean over the two components' if tb in ('S', 'A') else ''})"
               f" over qualifying tasks, off-diagonal: median {np.median(sim[iu]):.3f}, min {sim[iu].min():.3f}, "
               f"max {sim[iu].max():.3f}.", f"- Fixed: {json.dumps(dz['fixed'], ensure_ascii=False)}", ""]
        if tb == "S" and short:
            md.append(f"- {len(short)} tasks have fewer distinct cells than N (with replicated cells instead): "
                      + "; ".join(f"{dz['names'][t]} {len(G['task_cells'][t])}/{G['N']}" for t in short) + ".")
            md.append("")
        if tb == "R":
            md.append(f"- Total solvent volume per reaction by staurosporine stock volume (nL): "
                      f"{js[tb]['total_volume_nL_by_stock_volume']}.")
            md.append("")
        if tb == "A":
            md.append(f"- Condition IDs merged because their reagent sets are identical: "
                      f"{js[tb]['condition_ids_per_cell']}.")
            md.append(f"- Tasks with a recorded outcome per cell (min / median / max): "
                      f"{min(js[tb]['tasks_per_cell'].values())} / {int(np.median(list(js[tb]['tasks_per_cell'].values())))}"
                      f" / {max(js[tb]['tasks_per_cell'].values())}.")
            md.append("")
        if tb != "A":
            hdr = list(next(iter(dz["attrs"].values())))
            md += ["| task | " + " | ".join(dz["tasks"][dz["order"][0]]["components"]) + " | " + " | ".join(hdr) +
                   " | completeness |", "|---" * (len(hdr) + len(dz["tasks"][dz["order"][0]]["components"]) + 2) + "|"]
            for t in dz["order"]:
                md.append(f"| {dz['names'][t]} | " + " | ".join(f"`{v}`" for v in dz["tasks"][t]["components"].values())
                          + " | " + " | ".join(dz["attrs"][t][h] for h in hdr) + f" | {G['completeness'][t]:.3f} |")
            md.append("")
        else:
            md.append(f"- Per-task listing (632 tasks, attributes, completeness, permutation rank) is in "
                      f"`metadata.json`.")
            md.append("")
    META_MD.write_text("\n".join(md) + "\n")
    META_JSON.write_text(json.dumps(js, indent=1, default=lambda o: list(o) if isinstance(o, (set, tuple)) else str(o),
                                    ensure_ascii=False))
    print(META_MD.read_text())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "metadata":
        metadata()
    else:
        print(__doc__)
