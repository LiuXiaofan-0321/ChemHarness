"""Chemistry features of a MADE candidate (composition + prototype), via pymatgen.

Output format follows gpu_tasks/common/policy_api.py:
    {"keys": [...coarse -> fine...], "cat": {...}, "num": {...}}

Keys deliberately avoid element identities above the finest level so that a
residual learned on Al-Li-V can transfer to, say, Ga-Pt-Tm through shared
element groups, valence-electron bins and prototype families.
"""
from __future__ import annotations

import math

from pymatgen.core import Composition, Element

ALKALI = {"Li", "Na", "K", "Rb", "Cs"}
ALKALINE_EARTH = {"Be", "Mg", "Ca", "Sr", "Ba"}
LANTHANIDE = {"La", "Ce", "Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu"}
P_METAL = {"Al", "Ga", "In", "Tl", "Sn", "Pb", "Bi"}
METALLOID = {"B", "Si", "Ge", "As", "Sb"}
CHALCOGEN = {"O", "S", "Se", "Te"}
HALOGEN = {"F", "Cl", "Br", "I"}
PNICTOGEN = {"N", "P"}


def element_group(el: str) -> str:
    if el in ALKALI:
        return "alkali"
    if el in ALKALINE_EARTH:
        return "alkaline_earth"
    if el in LANTHANIDE or el in {"Sc", "Y"}:
        return "rare_earth"
    if el in P_METAL:
        return "p_metal"
    if el in METALLOID:
        return "metalloid"
    if el in CHALCOGEN:
        return "chalcogen"
    if el in HALOGEN:
        return "halogen"
    if el in PNICTOGEN:
        return "pnictogen"
    e = Element(el)
    if e.is_transition_metal:
        g = e.group
        if el in {"Zn", "Cd", "Hg"}:
            return "zn_group"
        if g <= 5:
            return "early_tm"
        if g <= 8:
            return "mid_tm"
        return "late_tm"
    return "other"


def d_row(el: str) -> str:
    e = Element(el)
    if e.is_transition_metal and el not in LANTHANIDE:
        return {4: "3d", 5: "4d", 6: "5d"}.get(e.row, "d?")
    return "-"


def valence_electrons(el: str) -> int:
    """Valence-electron count used for VEC (Hume-Rothery convention)."""
    if el in LANTHANIDE:
        return 3
    e = Element(el)
    g = e.group
    if g <= 12:
        return g
    return g - 10


def _bin(x: float, edges: list[float], labels: list[str]) -> str:
    for e, lab in zip(edges, labels):
        if x < e:
            return lab
    return labels[-1]


def composition_features(comp: Composition) -> dict:
    comp = comp.reduced_composition if comp.num_atoms else comp
    els = [str(e) for e in comp.elements]
    fr = {str(e): comp.get_atomic_fraction(e) for e in comp.elements}
    X = {e: (Element(e).X if Element(e).X == Element(e).X else 1.5) for e in els}  # NaN-safe
    R = {e: float(Element(e).atomic_radius or 1.5) for e in els}
    vec = sum(fr[e] * valence_electrons(e) for e in els)
    xbar = sum(fr[e] * X[e] for e in els)
    rbar = sum(fr[e] * R[e] for e in els)
    delta = math.sqrt(sum(fr[e] * (1 - R[e] / rbar) ** 2 for e in els)) if rbar else 0.0
    groups = sorted(element_group(e) for e in els)
    anon = comp.anonymized_formula
    return {
        "cat": {
            "group_sig": "+".join(groups),
            "anon_formula": anon,
            "reduced_formula": comp.reduced_formula,
            "has_anion": str(any(g in ("chalcogen", "halogen", "pnictogen") for g in groups)),
            "d_rows": "+".join(sorted({d_row(e) for e in els if d_row(e) != "-"})) or "-",
            "vec_bin": _bin(vec, [2.5, 4.0, 5.5, 7.0, 8.5], ["<2.5", "2.5-4", "4-5.5", "5.5-7", "7-8.5", ">=8.5"]),
            "dchi_bin": _bin(max(X.values()) - min(X.values()), [0.3, 0.7, 1.2, 2.0], ["<0.3", "0.3-0.7", "0.7-1.2", "1.2-2", ">=2"]),
        },
        "num": {
            "n_elements": float(len(els)),
            "vec": vec,
            "chi_mean": xbar,
            "chi_spread": max(X.values()) - min(X.values()),
            "chi_std": math.sqrt(sum(fr[e] * (X[e] - xbar) ** 2 for e in els)),
            "r_mean": rbar,
            "r_ratio": max(R.values()) / min(R.values()),
            "size_mismatch": delta,
            "max_fraction": max(fr.values()),
        },
    }


def candidate_features(structure, proto_id: str, family: str, spacegroup: str, source: str,
                       system_elements: list[str]) -> dict:
    comp = structure.composition
    f = composition_features(comp)
    cat, num = f["cat"], f["num"]
    cat.update({"prototype": proto_id, "family": family, "proto_spacegroup": spacegroup, "source": source,
                "system_size": str(len(system_elements))})
    num.update({"n_sites": float(len(structure)), "vol_per_atom": float(structure.volume / len(structure)),
                "frac_system_elements_used": len(comp.elements) / max(1, len(system_elements))})
    fam = family if source == "builtin" else "h0"
    keys = [
        "all",
        f"fam={fam}",
        f"fam={fam}|grp={cat['group_sig']}",
        f"proto={proto_id if source == 'builtin' else 'h0'}|grp={cat['group_sig']}|vec={cat['vec_bin']}",
        f"proto={proto_id if source == 'builtin' else 'h0'}|anon={cat['anon_formula']}|grp={cat['group_sig']}"
        f"|vec={cat['vec_bin']}|dchi={cat['dchi_bin']}",
    ]
    return {"keys": keys, "cat": cat, "num": num}
