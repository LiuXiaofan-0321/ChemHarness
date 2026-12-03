"""Decoding of the two ORD datasets of test B (research/prereg/holdout_v2_prereg.md) and outcome-blind structure views.

The parquet files (columns reaction_id, reaction = serialized ord.Reaction) are untrusted data: they are read with
pyarrow only (never executed or imported), paths are passed in by the caller, and Python runs with -I.

Blindness. Until the V1 step of the pre-registration, nothing in this module that is used by the metadata step returns
an outcome value: `redact` replaces every ReactionOutcome by a structural summary (product identifiers and roles,
measurement types, analysis keys / types, which value field is present), and observations by their count.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import protodec as P  # noqa: E402

PROTO = HERE / "reaction.proto"
_DEC = None


def decoder() -> P.Decoder:
    global _DEC
    if _DEC is None:
        _DEC = P.Decoder(P.load_schema(PROTO))
    return _DEC


def read_rows(path) -> list:
    """[(reaction_id, decoded ord.Reaction dict)] in file order."""
    import pyarrow.parquet as pq
    tbl = pq.read_table(str(path), columns=["reaction_id", "reaction"])
    ids = tbl.column("reaction_id").to_pylist()
    blobs = tbl.column("reaction").to_pylist()
    dec = decoder()
    out = []
    for rid, b in zip(ids, blobs):
        r = dec.decode(b, "Reaction")
        if r.get("reaction_id", rid) != rid:
            raise ValueError(f"reaction_id mismatch {rid}")
        out.append((rid, r))
    return out


# ------------------------------------------------------------------------------------------------ outcome blindness
VALUE_FIELDS = ("percentage", "float_value", "string_value", "amount")


def outcome_structure(outcome: dict) -> dict:
    """Structure of one ReactionOutcome without any measured value."""
    prods = []
    for p in outcome.get("products", []):
        ms = []
        for m in p.get("measurements", []):
            ms.append({"type": m.get("type", "UNSPECIFIED"), "analysis_key": m.get("analysis_key", ""),
                       "value_field": next((k for k in VALUE_FIELDS if k in m), None),
                       "uses_internal_standard": m.get("uses_internal_standard"),
                       "is_normalized": m.get("is_normalized"), "has_details": bool(m.get("details")),
                       "has_retention_time": "retention_time" in m})
        prods.append({"identifiers": [(i.get("type"), i.get("value")) for i in p.get("identifiers", [])],
                      "is_desired_product": p.get("is_desired_product"), "reaction_role": p.get("reaction_role"),
                      "measurements": ms})
    return {"has_reaction_time": "reaction_time" in outcome, "has_conversion": "conversion" in outcome,
            "analyses": {k: a.get("type", "UNSPECIFIED") for k, a in outcome.get("analyses", {}).items()},
            "products": prods}


def redact(r: dict) -> dict:
    """Copy of a decoded reaction with every outcome replaced by its structure and observations by their count."""
    r = copy.deepcopy(r)
    r["outcomes"] = [outcome_structure(o) for o in r.get("outcomes", [])]
    if "observations" in r:
        r["observations"] = f"<{len(r['observations'])} observations redacted>"
    if "provenance" in r:
        r["provenance"] = sorted(r["provenance"])
    return r


# ------------------------------------------------------------------------------------------------ compounds
def smiles_of(comp: dict) -> str | None:
    for i in comp.get("identifiers", []):
        if i.get("type") == "SMILES":
            return i.get("value")
    return None


def name_of(comp: dict) -> str | None:
    for i in comp.get("identifiers", []):
        if i.get("type") == "NAME":
            return i.get("value")
    return None


def components(r: dict) -> list:
    """[(input key, compound dict)] over every input of a reaction."""
    return [(k, c) for k, inp in r.get("inputs", {}).items() for c in inp.get("components", [])]


# ================================================================================================ design records
# A design record holds the task, the condition levels and bookkeeping; never an outcome value.
K_FILE_ID = "ord_dataset-ac635aec48874e5baa28470ea59f0996"
C_FILE_ID = "ord_dataset-5c9a10329a8a48968d18879a48bb8ab2"
K_FACTORS = ["catalyst", "base", "solvent"]
C_FACTORS = ["copper", "base", "solvent"]
C_CU_NAMES = {"CC(=O)[O-].CC(=O)[O-].[Cu+2]": "Cu(OAc)2",
              "CN(C)CCN(C)C.CN(C)CCN(C)C.[Cl-].[Cl-].[Cu+2].[Cu+2].[OH-].[OH-]": "[Cu(OH)(TMEDA)]2Cl2",
              "CC#N.CC#N.CC#N.CC#N.F[P-](F)(F)(F)(F)F.[Cu+]": "Cu(MeCN)4PF6",
              "O=S(=O)([O-])C(F)(F)F.O=S(=O)([O-])C(F)(F)F.[Cu+2]": "Cu(OTf)2"}
C_BASE_NAMES = {"O=C([O-])[O-].[K+].[K+]": "K2CO3", "[O-]P([O-])([O-])=O.[K+].[K+].[K+]": "K3PO4",
                "CC(C)N(CC)C(C)C": "DIPEA", "CCN(CC)CC": "Et3N", "CN(C)C1=CC=NC=C1": "DMAP", "none": "none",
                "[F-].[Cs+]": "CsF", "[OH-].[K+]": "KOH", "C[Si](C)([O-])C.[K+]": "KOTMS",
                "C[Si](C)([O-])C.[Na+]": "NaOTMS", "CC([O-])=O.[K+]": "KOAc", "CC(C)([O-])C.[K+]": "KOtBu",
                "CC(C)([O-])C.[Na+]": "NaOtBu", "CC(C)(C([O-])=O)C.[Cs+]": "CsOPiv",
                "O=C([O-])[O-].[Cs+].[Cs+]": "Cs2CO3", "O=C([O-])[O-].[Li+].[Li+]": "Li2CO3",
                "O=C([O-])[O-].[Na+].[Na+]": "Na2CO3", "O=C(N)N": "urea", "C12=NCCCN1CCCCC2": "DBU",
                "CC1=CC=CC(C)=N1": "2,6-lutidine", "CC1=CC=NC=C1": "4-picoline"}
C_SOLVENT_NAMES = {"ClCCCl": "DCE", "CC#N": "MeCN", "CCOC(C)=O": "EtOAc", "CO": "MeOH"}
C_BA_NAMES = {"OB(O)C1=CC=C(OC)C=C1": "4-OMe", "OB(O)C1=CC=C(C(F)(F)F)C=C1": "4-CF3"}


def _one(xs, what):
    xs = list(xs)
    if len(xs) != 1:
        raise ValueError(f"expected exactly one {what}, got {xs}")
    return xs[0]


def design_k(rows) -> list:
    """One record per reaction of K: partner, reaction type, electrophile, catalyst, base, solvent, subset label."""
    out = []
    for rid, r in rows:
        inp = r["inputs"]
        idents = {i.get("type"): i.get("value") for i in r.get("identifiers", [])}
        partner = _one([smiles_of(c) for c in inp["Coupling Partner Stock Solution"]["components"]
                        if c.get("reaction_role") == "REACTANT"], "partner")
        electro = _one([smiles_of(c) for c in inp["Indazole Stock solution"]["components"]
                        if c.get("reaction_role") == "REACTANT"], "electrophile")
        cat = _one([name_of(c) for c in inp["Catalyst Stock Solution"]["components"]
                    if c.get("reaction_role") == "CATALYST"], "catalyst")
        base = _one([name_of(c) for c in inp["Base"]["components"] if c.get("reaction_role") == "REAGENT"], "base")
        solv = _one(sorted({name_of(c) for k in ("Catalyst Stock Solution", "Coupling Partner Stock Solution",
                                                  "Indazole Stock solution")
                            for c in inp[k]["components"] if c.get("reaction_role") == "SOLVENT"}), "solvent")
        water = any(c.get("reaction_role") == "SOLVENT" for c in inp["Base"]["components"])
        out.append({"rid": rid, "task": partner, "rtype": idents.get("REACTION_TYPE"), "electrophile": electro,
                    "catalyst_name": cat, "base": base, "solvent": solv, "aqueous_base": water,
                    "subset": idents.get("CUSTOM")})
    return out


def design_c(rows) -> list:
    """One record per reaction of C: (sulfonamide, boronic acid), copper source, base (or none), solvent."""
    out = []
    for rid, r in rows:
        inp = r["inputs"]
        sulf = _one([smiles_of(c) for c in inp["Sulfonamide"]["components"] if c.get("reaction_role") == "REACTANT"],
                    "sulfonamide")
        ba = _one([smiles_of(c) for c in inp["Boronic Acid"]["components"] if c.get("reaction_role") == "REACTANT"],
                  "boronic acid")
        cu = _one([smiles_of(c) for c in inp["Catalyst"]["components"]], "copper source")
        bases = [smiles_of(c) for k in ("Base_Solid", "Base_Liquid") if k in inp for c in inp[k]["components"]]
        if len(bases) > 1:
            raise ValueError(f"several bases in {rid}")
        solv = _one(sorted({smiles_of(c) for k in ("Sulfonamide", "Boronic Acid") for c in inp[k]["components"]
                            if c.get("reaction_role") == "SOLVENT"}), "solvent")
        out.append({"rid": rid, "sulfonamide": sulf, "boronic_acid": ba, "task": (sulf, ba),
                    "copper": C_CU_NAMES.get(cu, cu), "base": C_BASE_NAMES.get(bases[0] if bases else "none",
                                                                           bases[0] if bases else "none"),
                    "solvent": C_SOLVENT_NAMES.get(solv, solv)})
    return out


def k_catalyst_slots(recs) -> dict:
    """Rule-application note (addendum): K's catalyst factor = 6 positions per reaction type. Catalysts used with both
    reaction types keep their identity; the 3 type-specific catalysts of each type are aligned by case-insensitive
    alphabetical order of their names. Returns {(rtype, catalyst name): level label}."""
    by = {}
    for x in recs:
        by.setdefault(x["rtype"], set()).add(x["catalyst_name"])
    types = sorted(by)
    shared = set.intersection(*(by[t] for t in types))
    out = {}
    for t in types:
        for c in shared:
            out[(t, c)] = c
        spec = sorted(by[t] - shared, key=str.lower)
        for j, c in enumerate(spec):
            out[(t, c)] = f"type-specific {j + 1}"
    return out


# ================================================================================================ outcomes (step >= 4)
def outcome_k(r: dict):
    """K outcome as recorded: LC-MS peak area of the product normalised against the internal standard (the AREA
    measurement with uses_internal_standard and is_normalized). None if the value is absent."""
    vals = [m for o in r.get("outcomes", []) for p in o.get("products", []) if p.get("reaction_role") == "PRODUCT"
            for m in p.get("measurements", []) if m.get("type") == "AREA" and m.get("uses_internal_standard")
            and m.get("is_normalized")]
    m = _one(vals, "normalised product AREA measurement")
    return m.get("float_value", {}).get("value")


def outcome_c(r: dict):
    """C outcome as recorded: UPLC-MS assay yield (%) of the desired (mono-arylated) product."""
    vals = [m for o in r.get("outcomes", []) for p in o.get("products", []) if p.get("is_desired_product")
            for m in p.get("measurements", []) if m.get("type") == "YIELD"]
    m = _one(vals, "desired-product YIELD measurement")
    return m.get("percentage", {}).get("value")


def value_present_k(r: dict) -> bool:
    """Completeness only: is a K outcome value recorded (the value itself is not returned)."""
    return outcome_k(r) is not None


def value_present_c(r: dict) -> bool:
    return outcome_c(r) is not None


# ================================================================================================ attributes (RDKit)
HETERO = {"N", "O", "S"}
AMINE = "[NX3;H1,H2;!a;!$(N-[#6]=[#8,#16]);!$(N-[#16](=[#8])=[#8]);!$(N-[#7])]"


def _smallest_ring(mol, a: int):
    rings = [set(r) for r in mol.GetRingInfo().AtomRings() if a in r]
    if not rings:
        return None
    m = min(len(r) for r in rings)
    return sorted([r for r in rings if len(r) == m], key=lambda r: sorted(r))[0]


def _ortho(mol, a: int, x: int) -> bool:
    """A heavy-atom substituent ortho to attachment atom a (bonded to coupling atom x): some ring neighbour alpha of a
    (alpha != x, alpha in the smallest ring R holding a) has a heavy-atom neighbour outside R. Atoms not in a ring:
    False."""
    R = _smallest_ring(mol, a)
    if R is None:
        return False
    for al in mol.GetAtomWithIdx(a).GetNeighbors():
        i = al.GetIdx()
        if i == x or i not in R:
            continue
        if any(b.GetAtomicNum() > 1 and b.GetIdx() not in R for b in al.GetNeighbors()):
            return True
    return False


def _ring_has_hetero(mol, a: int, aromatic_only: bool = False) -> bool:
    if aromatic_only:
        rings = [set(r) for r in mol.GetRingInfo().AtomRings()
                 if a in r and all(mol.GetAtomWithIdx(i).GetIsAromatic() for i in r)]
        if not rings:
            return False
        m = min(len(r) for r in rings)
        R = sorted([r for r in rings if len(r) == m], key=lambda r: sorted(r))[0]
    else:
        R = _smallest_ring(mol, a)
        if R is None:
            return False
    return any(mol.GetAtomWithIdx(i).GetSymbol() in HETERO for i in R)


def k_coupling_site(smiles: str) -> dict:
    """Coupling atom X of a K partner (the B atom, or the unique basic N-H amine nitrogen) and the attachment atoms
    (carbons bonded to X)."""
    from rdkit import Chem
    mol = Chem.MolFromSmiles(smiles)
    bs = [a.GetIdx() for a in mol.GetAtoms() if a.GetSymbol() == "B"]
    if bs:
        x = _one(bs, "boron atom")
        kind = "boron"
    else:
        hits = [m[0] for m in mol.GetSubstructMatches(Chem.MolFromSmarts(AMINE))]
        x = _one(hits, f"coupling amine N in {smiles}")
        kind = "amine"
    att = [n.GetIdx() for n in mol.GetAtomWithIdx(x).GetNeighbors() if n.GetSymbol() == "C"]
    if kind == "boron":
        att = [_one(att, "carbon on boron")]
    if not att:
        raise ValueError(f"no attachment carbon in {smiles}")
    return {"mol": mol, "x": x, "att": att, "kind": kind}


def k_attributes(smiles: str) -> dict:
    """Pre-registered K attributes (a)-(d) of a coupling partner (any attachment atom decides for secondary amines)."""
    s = k_coupling_site(smiles)
    mol, x, att = s["mol"], s["x"], s["att"]
    return {"rtype": "boronate (Suzuki)" if s["kind"] == "boron" else "amine (Buchwald-Hartwig)",
            "carbon": "aromatic" if any(mol.GetAtomWithIdx(a).GetIsAromatic() for a in att) else "non-aromatic",
            "ring": "N/O/S in ring" if any(_ring_has_hetero(mol, a) for a in att) else "no N/O/S in ring",
            "ortho": "ortho substituent" if any(_ortho(mol, a, x) for a in att) else "no ortho substituent"}


SULFONAMIDE = "[SX4](=O)(=O)[NX3;H2]"


def c_sulfonamide_site(smiles: str) -> dict:
    from rdkit import Chem
    mol = Chem.MolFromSmiles(smiles)
    s = _one([m[0] for m in mol.GetSubstructMatches(Chem.MolFromSmarts(SULFONAMIDE))], f"primary sulfonamide S in {smiles}")
    a = _one([n.GetIdx() for n in mol.GetAtomWithIdx(s).GetNeighbors() if n.GetSymbol() == "C"], "carbon on S")
    return {"mol": mol, "x": s, "att": a}


def c_attributes(sulfonamide: str, boronic_acid: str) -> dict:
    """Pre-registered C attributes (a)-(d) of a (sulfonamide, boronic acid) task."""
    s = c_sulfonamide_site(sulfonamide)
    mol, x, a = s["mol"], s["x"], s["att"]
    arom = mol.GetAtomWithIdx(a).GetIsAromatic()
    return {"boronic_acid": C_BA_NAMES.get(boronic_acid, boronic_acid),
            "carbon": "aromatic" if arom else "non-aromatic",
            "hetaryl": "heteroaromatic ring" if (arom and _ring_has_hetero(mol, a, aromatic_only=True))
            else "no heteroaromatic ring",
            "ortho": "ortho substituent" if _ortho(mol, a, x) else "no ortho substituent"}


def tanimoto(smiles: list):
    """Morgan-fingerprint (radius 2, 2048 bits) Tanimoto matrix."""
    import numpy as np
    from rdkit import Chem, DataStructs
    from rdkit.Chem import rdFingerprintGenerator
    gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    fps = [gen.GetFingerprint(Chem.MolFromSmiles(s)) for s in smiles]
    n = len(fps)
    M = np.ones((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            M[i, j] = M[j, i] = DataStructs.TanimotoSimilarity(fps[i], fps[j])
    return M


# ================================================================================================ grid rule (C)
def _completeness(task_cells: dict, cells: list) -> list:
    return [sum(c in task_cells[t] for c in cells) / len(cells) for t in task_cells]


def largest_factorial(task_cells: dict, levels: dict, min_factors: int = 2, min_cells: int = 20,
                      cell_frac: float = 0.9, task_frac: float = 0.9) -> dict:
    """Pre-registered C grid rule: the largest fully crossed factorial of condition factors (>= min_factors factors with
    >= 2 levels each, >= min_cells cells) that is >= cell_frac complete for >= task_frac of the tasks; 'largest' = most
    factors, ties broken by more cells (the best by cells alone is reported too). Factors outside the factorial are held
    at one level (a sub-design). task_cells: task -> set of observed cells (tuples in the order of `levels`).
    Search: exhaustive over the level subsets of every included factor except the one with the most levels, whose
    levels are then added greedily in decreasing order of the mean completeness of their slice (each is kept if the
    factorial still meets the bar). Returns {'by_factors': best per number of factors, 'chosen': the rule's choice,
    'max_cells': best by cells alone} (None entries when nothing qualifies)."""
    import itertools
    fac = list(levels)
    F = len(fac)
    best_k = {}
    for k in range(F, min_factors - 1, -1):
        for fs in itertools.combinations(range(F), k):
            others = [i for i in range(F) if i not in fs]
            big = max(fs, key=lambda i: (len(levels[fac[i]]), -i))
            small = [i for i in fs if i != big]
            subsets = [[list(c) for r in range(2, len(levels[fac[i]]) + 1)
                        for c in itertools.combinations(levels[fac[i]], r)] for i in small]
            for fixed in itertools.product(*[levels[fac[i]] for i in others]):
                for combo in itertools.product(*subsets):
                    lv = {i: c for i, c in zip(small, combo)}
                    lv.update({i: [v] for i, v in zip(others, fixed)})

                    def cells_for(bls, lv=lv, big=big):
                        return list(itertools.product(*[lv[i] if i != big else bls for i in range(F)]))

                    def share_ok(cells):
                        comp = _completeness(task_cells, cells)
                        return sum(c >= cell_frac - 1e-12 for c in comp) / len(comp)

                    order = sorted(levels[fac[big]], key=lambda bl: (-sum(_completeness(task_cells, cells_for([bl]))),
                                                                     str(bl)))
                    chosen = []
                    for bl in order:
                        trial = chosen + [bl]
                        if len(trial) < 2 or share_ok(cells_for(trial)) >= task_frac - 1e-12:
                            chosen = trial
                    if len(chosen) < 2:
                        continue
                    cells = cells_for(chosen)
                    sh = share_ok(cells)
                    if len(cells) < min_cells or sh < task_frac - 1e-12:
                        continue
                    if k not in best_k or len(cells) > best_k[k]["n_cells"]:
                        best_k[k] = {"factors": [fac[i] for i in fs],
                                     "levels": {fac[i]: (lv[i] if i != big else sorted(chosen, key=str)) for i in fs},
                                     "held_fixed": {fac[i]: lv[i][0] for i in others}, "n_cells": len(cells),
                                     "share_tasks_complete": sh}
    chosen = best_k[max(best_k)] if best_k else None
    max_cells = max(best_k.values(), key=lambda b: b["n_cells"]) if best_k else None
    return {"by_factors": best_k, "chosen": chosen, "max_cells": max_cells}
