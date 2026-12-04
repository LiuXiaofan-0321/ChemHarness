"""Test L3 loader (research/prereg/test_L3_prereg.md): inclusion rules of section 3 on the seven candidate ORD files.

Step 2 of the pre-registration ("outcome-blind metadata and addendum, with inclusion decisions"). NOTHING here reads,
prints or writes an outcome value or an outcome statistic: completeness only asks whether an outcome value is recorded
for a reaction (the key of the value field, never the value), and the outcome kind is read from the measurement type.

Design extraction, the same for every candidate (a candidate holding several reaction types is split into sub-tables,
one per recorded reaction type; each sub-table is judged on its own; an input absent from some reactions, e.g. no
ligand, is a level of the condition, not a new sub-table):
  task       the reactants whose identity varies over the sub-table (section 3 rule 1: "varying substrates or substrate
             pairs"); a task is one combination of them.
  condition  everything else that varies over the sub-table: identity and amount of every non-reactant component,
             the amount of reactants whose identity is constant (e.g. 150 / 300 nmol piperidine), the temperature and
             the other reaction conditions. One distinct condition = one grid cell.
  rule 1     at least 8 tasks share one grid of at least 12 cells;
  rule 2     completeness >= 90% of the cells; if fewer than 8 tasks qualify, cells are dropped greedily (the cell
             measured for the fewest tasks first), as in test L2, keeping at least 12 cells; otherwise the sub-table fails;
  rule 3     the outcome is non-negative by kind (yield, conversion or area ratio), read from the measurement type of the
             desired product;
  rule 4     no overlap with a table already used (T1-T5, H1-H3, K, C, S, R, B, A): ORD dataset id, source DOI and shared
             reaction ids with the ORD files of K, C, S, R and A.

Data files are untrusted: they are passed by path, read with pyarrow only, and Python runs with -I.
Usage: .venv/bin/python -I scripts/test_L3/load.py metadata
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts" / "holdout_v2"):
    sys.path.insert(0, str(_p))
import ord_load as OL  # noqa: E402

RAW = ROOT / "data" / "raw" / "l3"
OUT = ROOT / "runs" / "results" / "test_L3"
META_JSON, META_MD = OUT / "metadata.json", OUT / "metadata.md"
MIN_TASKS, MIN_CELLS, COMPLETE = 8, 12, 0.9

CANDIDATES = {  # id8: (full ORD dataset id, name in the pre-registration table)
    "a12fa15d": ("ord_dataset-a12fa15d036d489c971b0b514caeae52",
                 "Fig 7 data from Golden paper (3-(1-chloroethyl)pyridine with a range of nucleophiles)"),
    "eeba974d": ("ord_dataset-eeba974d3c284aed86d1c1d442260a1e", "HTE Suzuki coupling dataset (JACS 2022, Figure 2)"),
    "10b940e7": ("ord_dataset-10b940e7982c4622b1e1ac879394aba6", "Imidazopyridines dataset (3-component reaction)"),
    "ac784568": ("ord_dataset-ac78456835404910b3a4c840248b6ac9", "Nano CN Photochemistry Informers Library"),
    "3b5db90e": ("ord_dataset-3b5db90e337942ea886b8f5bc5e3aa72",
                 "Ni-catalysed Suzuki-Miyaura (aryl chlorides x boronic acids x phosphine ligands)"),
    "cbcc4048": ("ord_dataset-cbcc4048add7468e850b6ec42549c70d",
                 "Pd-catalysed Buchwald-Hartwig C-N (precatalysts, ligands, bases)"),
    "d319c2a2": ("ord_dataset-d319c2a22ecf4ce59db1a18ae71d529c", "Pd CN Coupling Informer Library"),
}

# Tables already used (rule 4): ORD dataset id where the table came from ORD, and the source publication.
USED = {
    "T1": (None, "Perera et al., Science 2018 (Suzuki flow HTE; EDBO suzuki/experiment_index.csv)"),
    "T2": (None, "10.1126/science.aar5169 (Ahneman et al. 2018, Buchwald-Hartwig)"),
    "T3": (None, "10.1038/s41586-024-07021-y (Wang et al. 2024, amidation)"),
    "T4": (None, "10.1021/jacs.8b01523 (Nielsen et al. 2018, deoxyfluorination)"),
    "T5": (None, "10.1038/s41586-024-07021-y (Wang et al. 2024, C-H arylation aryl scope / ligand)"),
    "H1": (None, "10.1126/science.1259203 (Santanilla et al. 2015, Merck C-N; bandit-optimization merck-cn.csv)"),
    "H2": (None, "Stevens et al., Organometallics 2022 (Ni borylation; bandit-optimization nib-etoh / nib-meoh)"),
    "H3": (None, "Shields et al., Nature 2021 (EDBO direct arylation experiment_index.csv)"),
    "K": ("ord_dataset-ac635aec48874e5baa28470ea59f0996", "indazol-3-amine C6 Suzuki / Buchwald-Hartwig HTE (ORD)"),
    "C": ("ord_dataset-5c9a10329a8a48968d18879a48bb8ab2", "10.26434/chemrxiv-2024-22jrq (Chan-Lam, ORD)"),
    "S": ("ord_dataset-3b8a2ef300e145468579027f206a3ac8", "10.1038/s44160-023-00351-1 (Cernak Suzuki informer, ORD)"),
    "R": ("ord_dataset-2be11f57f3304e678ea8469baf6dd1bc", "10.1038/s44160-023-00351-1 (Cernak reductive amination)"),
    "B": (None, "Nippa et al. (ETHmodlab/lsfml experimental_rxndata.csv, late-stage borylation)"),
    "A": ("ord_dataset-47eaacc46c3a4487bbdf99adb1a15e41", "10.1039/d5sc03364k (AIChemEco amide coupling, ORD)"),
}
USED_ORD_FILES = {"K": ROOT / "data" / "raw" / "ord_v2" / "ord_dataset-ac635aec48874e5baa28470ea59f0996.parquet",
                  "C": ROOT / "data" / "raw" / "ord_v2" / "ord_dataset-5c9a10329a8a48968d18879a48bb8ab2.parquet",
                  "S": ROOT / "data" / "raw" / "l2" / "S_cernak_suzuki" /
                  "ord_dataset-3b8a2ef300e145468579027f206a3ac8.parquet",
                  "R": ROOT / "data" / "raw" / "l2" / "R_cernak_redam" /
                  "ord_dataset-2be11f57f3304e678ea8469baf6dd1bc.parquet",
                  "A": ROOT / "data" / "raw" / "l2" / "A_aichemeco_amide" /
                  "ord_dataset-47eaacc46c3a4487bbdf99adb1a15e41.parquet"}
NONNEG_KINDS = {"YIELD": "yield", "AREA": "area / area ratio", "CONVERSION": "conversion",
                "SELECTIVITY": None, "PURITY": None}
VALUE_KEYS = ("percentage", "float_value")


def path_of(id8: str) -> Path:
    return RAW / id8 / f"{CANDIDATES[id8][0]}.parquet"


def dataset_meta(path: Path) -> dict:
    import pyarrow.parquet as pq
    md = pq.read_metadata(str(path)).metadata or {}
    g = lambda k: md.get(k, b"").decode("utf-8", "replace")   # noqa: E731
    return {"ord_id": g(b"ord.dataset_id"), "ord_name": g(b"ord.name"), "ord_description": g(b"ord.description")}


# ================================================================================================ compounds
def _ident(c: dict) -> str:
    """Identity of a component: SMILES, else NAME, else canonical SMILES of a MOLBLOCK (RDKit), else CUSTOM."""
    s = OL.smiles_of(c)
    if s:
        return s.strip()
    n = OL.name_of(c)
    if n:
        return n.strip()
    for i in c.get("identifiers", []):
        if i.get("type") == "MOLBLOCK":
            from rdkit import Chem, RDLogger
            RDLogger.DisableLog("rdApp.*")
            m = Chem.MolFromMolBlock(i["value"], sanitize=False)
            if m is not None:
                return Chem.MolToSmiles(m)
    return "|".join(f"{i.get('type')}:{i.get('value')}" for i in c.get("identifiers", []))


def _amount(c: dict) -> str:
    a = c.get("amount") or {}
    for k in ("moles", "volume", "mass"):
        if k in a:
            return f"{a[k].get('value'):.6g} {a[k].get('units', '').lower()}"
    return ""


# ================================================================================================ outcome blindness
def outcome_kind_and_presence(r: dict) -> tuple:
    """(measurement type, value present?) of the desired product's primary measurement. Only the presence of a value
    key is checked; the value is never read."""
    best = None
    for o in r.get("outcomes", []):
        prods = o.get("products", [])
        des = [p for p in prods if p.get("is_desired_product")] or \
              [p for p in prods if p.get("reaction_role") in (None, "PRODUCT") and p.get("is_desired_product") is None]
        for p in des:
            for m in p.get("measurements", []):
                t = m.get("type", "UNSPECIFIED")
                if t not in NONNEG_KINDS:
                    continue
                rank = list(NONNEG_KINDS).index(t)
                pres = any(k in m for k in VALUE_KEYS)
                if best is None or rank < best[0]:
                    best = (rank, t, pres)
    return (best[1], best[2]) if best else (None, False)


# ================================================================================================ design
def records(path: Path) -> dict:
    """Outcome-blind design records, split into sub-tables by the recorded reaction type (REACTION_TYPE identifiers;
    one sub-table if none is recorded)."""
    rows = OL.read_rows(path)
    subs: dict = {}
    for rid, r in rows:
        inp = r.get("inputs", {})
        key = tuple(sorted(i.get("value") for i in r.get("identifiers", []) if i.get("type") == "REACTION_TYPE"))
        reac, other = [], []
        for k in sorted(inp):
            j = 0
            for c in inp[k].get("components", []):
                role = c.get("reaction_role")
                if role == "REACTANT":       # reactant slot = (input name, position among that input's reactants)
                    reac.append((f"{k}#{j}" if j else k, _ident(c), _amount(c)))
                    j += 1
                elif role not in ("INTERNAL_STANDARD", "WORKUP"):
                    other.append(f"{k}: {role} {_ident(c)} ({_amount(c)})")
        cond = r.get("conditions", {})
        cstr = json.dumps({k: cond[k] for k in sorted(cond) if k != "details"}, sort_keys=True)
        kind, present = outcome_kind_and_presence(r)
        subs.setdefault(key, []).append({"rid": rid, "inputs": sorted(inp), "reac": reac, "other": sorted(other),
                                         "cond": cstr, "kind": kind, "present": present,
                                         "rtype": tuple(i.get("value") for i in r.get("identifiers", [])
                                                        if i.get("type") == "REACTION_TYPE")})
    out = {}
    for key, recs in subs.items():
        slots = sorted({k for x in recs for k, _, _ in x["reac"]})
        # reactant slots: varying identity -> task component; constant identity -> its amount is a condition component
        by_input: dict = {}
        for x in recs:
            for k, ident, amt in x["reac"]:
                by_input.setdefault(k, set()).add(ident)
        task_inputs = sorted(k for k, v in by_input.items() if len(v) > 1)
        for x in recs:
            x["task"] = tuple(sorted(ident for k, ident, _ in x["reac"] if k in task_inputs))
            x["cell"] = tuple(sorted(x["other"]) + sorted(f"{k}: REACTANT amount {amt}" for k, _, amt in x["reac"]
                                                        if k not in task_inputs) + [x["cond"]])
        out[key] = {"recs": recs, "task_inputs": task_inputs, "n_reactant_slots": len(slots)}
    return {"rows": len(rows), "subtables": out, "reaction_ids": {rid for rid, _ in rows}}


def grid(recs: list) -> dict:
    """Rules 1-2: grid of the distinct conditions; completeness; the L2 greedy cell drop (minimum 8 tasks, at least
    12 cells kept)."""
    tasks = sorted({x["task"] for x in recs})
    cells = sorted({x["cell"] for x in recs})
    tc = {t: set() for t in tasks}
    reps = Counter()
    for x in recs:
        reps[(x["task"], x["cell"])] += 1
        if x["present"]:
            tc[x["task"]].add(x["cell"])
    kept = list(cells)
    dropped = []

    def qual_of(cs):
        s = set(cs)
        comp = {t: len(tc[t] & s) / len(cs) for t in tasks}
        return comp, [t for t in tasks if comp[t] >= COMPLETE - 1e-12]

    status = None
    if len(cells) < MIN_CELLS:
        comp, qual = qual_of(kept) if kept else ({}, [])
        status = f"fails rule 1: the grid has {len(cells)} cells (< {MIN_CELLS})"
    else:
        comp, qual = qual_of(kept)
        while len(qual) < MIN_TASKS:
            if len(kept) - 1 < MIN_CELLS:
                status = (f"fails rules 1-2: fewer than {MIN_TASKS} tasks reach {COMPLETE:.0%} completeness even with the"
                          f" greedy cell drop down to {MIN_CELLS} cells ({len(tasks)} tasks in all)")
                break
            cnt = {c: sum(c in tc[t] for t in tasks) for c in kept}
            worst = min(kept, key=lambda c: (cnt[c], kept.index(c)))
            kept.remove(worst)
            dropped.append(cnt[worst])
            comp, qual = qual_of(kept)
    if status is None:
        status = "passes rules 1-2"
    cells_per_task = Counter(len(tc[t]) for t in tasks)
    return {"n_tasks": len(tasks), "n_cells": len(cells), "n_cells_kept": len(kept),
            "dropped_cells_n_tasks_measured": dropped, "n_qualifying": len(qual), "status": status,
            "passes": status == "passes rules 1-2",
            "measured_cells_per_task": dict(sorted(cells_per_task.items())),
            "runs_per_task_cell": dict(sorted(Counter(reps.values()).items())),
            "completeness_counts": dict(sorted(Counter(round(v, 4) for v in comp.values()).items()))}


def factor_view(recs: list) -> dict:
    """Candidate condition factors: the cell components grouped by input name / condition; complete factorial?"""
    comps = {}
    for x in recs:
        parts = {}
        for s in x["cell"][:-1]:
            k = s.split(":", 1)[0]
            parts.setdefault(k, []).append(s.split(":", 1)[1].strip())
        parts["conditions"] = [x["cell"][-1]]
        for k, v in parts.items():
            comps.setdefault(k, set()).add(tuple(sorted(v)))
    var = {k: len(v) for k, v in comps.items() if len(v) > 1}
    n_cells = len({x["cell"] for x in recs})
    full = math.prod(var.values()) if var else 1
    return {"varying_components": var, "full_factorial_size": full, "complete_factorial": len(var) >= 2 and
            full == n_cells}


# ================================================================================================ rules
def overlap(id8: str, meta: dict, rids: set) -> dict:
    used_ids = {v[0]: k for k, v in USED.items() if v[0]}
    shared = {}
    for k, p in USED_ORD_FILES.items():
        if p.exists():
            import pyarrow.parquet as pq
            other = set(pq.read_table(str(p), columns=["reaction_id"]).column("reaction_id").to_pylist())
            n = len(rids & other)
            if n:
                shared[k] = n
    desc = meta["ord_description"].lower()
    doi_hits = [k for k, (_, src) in USED.items() if src.split(" ")[0].startswith("10.") and src.split(" ")[0].lower()
                in desc]
    clash = meta["ord_id"] in used_ids or bool(shared) or bool(doi_hits)
    return {"same_ord_id_as": used_ids.get(meta["ord_id"]), "shared_reaction_ids": shared, "same_doi_as": doi_hits,
            "passes": not clash}


def judge(id8: str) -> dict:
    path = path_of(id8)
    meta = dataset_meta(path)
    assert meta["ord_id"] == CANDIDATES[id8][0], (id8, meta["ord_id"])
    R = records(path)
    subs = []
    for key, S in R["subtables"].items():
        recs = S["recs"]
        G = grid(recs)
        kinds = Counter(x["kind"] for x in recs)
        kind = kinds.most_common(1)[0][0]
        nonneg = len(kinds) == 1 and kind is not None and NONNEG_KINDS.get(kind) is not None
        subs.append({"inputs": sorted({k for x in recs for k in x["inputs"]}), "reaction_type_key": list(key),
                     "n_reactions": len(recs),
                     "reaction_types": sorted({" / ".join(x["rtype"]) for x in recs}),
                     "task_inputs": S["task_inputs"], "grid": G, "factors": factor_view(recs),
                     "outcome_kind": dict(kinds), "rule3_nonnegative_kind": nonneg,
                     "n_outcome_recorded": int(sum(x["present"] for x in recs))})
    ov = overlap(id8, meta, R["reaction_ids"])
    ok_subs = [s for s in subs if s["grid"]["passes"] and s["rule3_nonnegative_kind"]]
    qualifies = bool(ok_subs) and ov["passes"]
    reasons = []
    for s in subs:
        r = s["grid"]["status"]
        if not s["rule3_nonnegative_kind"]:
            r += "; fails rule 3 (outcome kind)"
        reasons.append(f"sub-table [{', '.join(s['inputs'])}] ({s['n_reactions']} reactions; task = "
                       f"{' + '.join(s['task_inputs']) or 'none varies'}; {s['grid']['n_tasks']} tasks x "
                       f"{s['grid']['n_cells']} cells): {r}")
    if not ov["passes"]:
        reasons.append(f"fails rule 4 (overlap): {ov}")
    return {"id8": id8, "ord_id": meta["ord_id"], "prereg_name": CANDIDATES[id8][1], "ord_name": meta["ord_name"],
            "ord_description": meta["ord_description"], "n_reactions": R["rows"], "subtables": subs,
            "rule4_overlap": ov, "qualifies": qualifies, "reasons": reasons}


# ================================================================================================ metadata (step 2)
def metadata():
    OUT.mkdir(parents=True, exist_ok=True)
    js = {c: judge(c) for c in CANDIDATES}
    n_q = sum(v["qualifies"] for v in js.values())
    md = ["# Test L3: outcome-blind metadata and inclusion decisions of the seven candidates (step 2)", "",
          "Generated by `scripts/test_L3/load.py metadata`. Tasks, condition cells, completeness (presence of a recorded"
          " outcome value only), outcome kind (measurement type) and overlap. No outcome value or outcome statistic was "
          "read or printed.", "",
          "| id | ORD name | reactions | sub-table: task inputs | tasks | cells | qualifying tasks (>= 90%) | outcome "
          "kind | overlap | qualifies |", "|---|---|---|---|---|---|---|---|---|---|"]
    for c, v in js.items():
        for s in v["subtables"]:
            md.append(f"| `{c}` | {v['ord_name']} | {s['n_reactions']} / {v['n_reactions']} | "
                      f"{' + '.join(s['task_inputs']) or '(none varies)'} | {s['grid']['n_tasks']} | "
                      f"{s['grid']['n_cells']} | {s['grid']['n_qualifying']} | "
                      f"{', '.join(f'{k} ({n})' for k, n in s['outcome_kind'].items())} | "
                      f"{'none' if v['rule4_overlap']['passes'] else 'yes'} | {'**yes**' if v['qualifies'] else 'no'} |")
    md += ["", f"**Candidates qualifying: {n_q} of {len(js)}.**", ""]
    for c, v in js.items():
        md += [f"## `{c}`: {v['ord_name']}", "", f"- ORD id `{v['ord_id']}`; description: {v['ord_description']}",
               f"- Decision: {'QUALIFIES' if v['qualifies'] else 'excluded'}."]
        md += [f"- {r}" for r in v["reasons"]]
        for s in v["subtables"]:
            md.append(f"- Sub-table [{', '.join(s['inputs'])}]: reaction type {s['reaction_types']}; varying condition "
                      f"components {s['factors']['varying_components']} (full factorial {s['factors']['full_factorial_size']}"
                      f", complete: {s['factors']['complete_factorial']}); measured cells per task -> tasks "
                      f"{s['grid']['measured_cells_per_task']}; runs per (task, cell) -> count "
                      f"{s['grid']['runs_per_task_cell']}; greedy drops {len(s['grid']['dropped_cells_n_tasks_measured'])}"
                      f"; outcome value recorded for {s['n_outcome_recorded']} of {s['n_reactions']} reactions "
                      f"(presence only).")
        md.append(f"- Overlap check (rule 4): {json.dumps(v['rule4_overlap'])}")
        md.append("")
    META_MD.write_text("\n".join(md) + "\n")
    META_JSON.write_text(json.dumps(js, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o)))
    print(META_MD.read_text())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "metadata":
        metadata()
    else:
        print(__doc__)
