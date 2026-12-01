"""Crystal prototypes that the LLM decorates with the elements of a chemical system.

Each built-in prototype is a space group plus Wyckoff representatives; every
Wyckoff site carries a label (A, B, C, X). A decoration maps labels to
elements. After decoration the cell is reduced to its primitive cell and its
volume is set from a radius-based estimate; the oracle's FIRE relaxation with
a relaxing cell (as in MADE) then finds the actual lattice parameters.

Besides the built-in list, the known (meta)stable structures of the current
system (H0) are offered as templates: their distinct species become labels
S1..Sk, and the LLM may substitute elements on them.

Coordinates are textbook Wyckoff positions for the structure types named in
`id`; free parameters (x, z) are those of the type compound. They only need to
be good starting points for relaxation. tests/test_made_offline.py builds every
prototype and checks its stoichiometry.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field

from pymatgen.core import Composition, Element, Lattice, Structure

T = 1.0 / 3.0
TT = 2.0 / 3.0


@dataclass(frozen=True)
class Prototype:
    id: str
    family: str
    spacegroup: str
    lattice: tuple  # ("cubic",) | ("hexagonal", c/a) | ("tetragonal", c/a)
    sites: tuple  # ((label, (x, y, z)), ...)
    template: str  # human-readable label stoichiometry, e.g. "A3B"
    note: str = ""

    @property
    def labels(self) -> list[str]:
        out = []
        for lab, _ in self.sites:
            if lab not in out:
                out.append(lab)
        return out


BUILTIN: list[Prototype] = [
    # --- elemental / simple metallic ---
    Prototype("A1_fcc", "fcc", "Fm-3m", ("cubic",), (("A", (0, 0, 0)),), "A", "Cu"),
    Prototype("A2_bcc", "bcc", "Im-3m", ("cubic",), (("A", (0, 0, 0)),), "A", "W"),
    Prototype("A3_hcp", "hcp", "P6_3/mmc", ("hexagonal", 1.633), (("A", (T, TT, 0.25)),), "A", "Mg"),
    # --- binary intermetallic ---
    Prototype("B2_CsCl", "bcc", "Pm-3m", ("cubic",), (("A", (0, 0, 0)), ("B", (0.5, 0.5, 0.5))), "AB", "CsCl"),
    Prototype("L1_2_Cu3Au", "fcc", "Pm-3m", ("cubic",), (("B", (0, 0, 0)), ("A", (0, 0.5, 0.5))), "A3B", "Cu3Au"),
    Prototype("L1_0_CuAu", "fcc", "P4/mmm", ("tetragonal", 1.414), (("A", (0, 0, 0)), ("B", (0.5, 0.5, 0.5))), "AB", "CuAu"),
    Prototype("D0_3_BiF3", "bcc", "Fm-3m", ("cubic",),
              (("B", (0, 0, 0)), ("A", (0.5, 0.5, 0.5)), ("A", (0.25, 0.25, 0.25))), "A3B", "Fe3Al"),
    Prototype("A15_Cr3Si", "A15", "Pm-3n", ("cubic",), (("B", (0, 0, 0)), ("A", (0.25, 0, 0.5))), "A3B", "Cr3Si"),
    Prototype("D0_19_Ni3Sn", "hcp", "P6_3/mmc", ("hexagonal", 0.80),
              (("B", (T, TT, 0.25)), ("A", (5 / 6, TT, 0.25))), "A3B", "Ni3Sn"),
    # Fd-3m: pymatgen's default setting is origin choice 1 (8a at 0,0,0; 16d at 5/8,5/8,5/8).
    Prototype("C15_MgCu2", "Laves", "Fd-3m", ("cubic",), (("A", (0, 0, 0)), ("B", (0.625, 0.625, 0.625))), "AB2", "MgCu2"),
    Prototype("C14_MgZn2", "Laves", "P6_3/mmc", ("hexagonal", 1.642),
              (("A", (T, TT, 0.0629)), ("B", (0, 0, 0)), ("B", (0.8305, 0.661, 0.25))), "AB2", "MgZn2"),
    Prototype("C32_AlB2", "hex-layered", "P6/mmm", ("hexagonal", 1.08), (("A", (0, 0, 0)), ("B", (T, TT, 0.5))), "AB2", "AlB2"),
    Prototype("C11b_MoSi2", "bct", "I4/mmm", ("tetragonal", 2.45), (("A", (0, 0, 0)), ("B", (0, 0, T))), "AB2", "MoSi2"),
    Prototype("B8_1_NiAs", "hex-layered", "P6_3/mmc", ("hexagonal", 1.39), (("A", (0, 0, 0)), ("X", (T, TT, 0.25))), "AX", "NiAs"),
    Prototype("Ni2In", "hex-layered", "P6_3/mmc", ("hexagonal", 1.23),
              (("B", (T, TT, 0.25)), ("A", (0, 0, 0)), ("A", (T, TT, 0.75))), "A2B", "Ni2In"),
    Prototype("D2_d_CaCu5", "hex-layered", "P6/mmm", ("hexagonal", 0.80),
              (("A", (0, 0, 0)), ("B", (T, TT, 0)), ("B", (0.5, 0, 0.5))), "AB5", "CaCu5"),
    # --- ternary intermetallic ---
    Prototype("L2_1_Cu2MnAl", "bcc", "Fm-3m", ("cubic",),
              (("A", (0.25, 0.25, 0.25)), ("B", (0, 0, 0)), ("C", (0.5, 0.5, 0.5))), "A2BC", "full Heusler"),
    Prototype("C1_b_MgAgAs", "tetrahedral", "F-43m", ("cubic",),
              (("A", (0, 0, 0)), ("B", (0.5, 0.5, 0.5)), ("C", (0.25, 0.25, 0.25))), "ABC", "half Heusler"),
    Prototype("C15b_MgCu4Sn", "Laves", "F-43m", ("cubic",),
              (("A", (0, 0, 0)), ("C", (0.25, 0.25, 0.25)), ("B", (0.625, 0.625, 0.625))), "AB4C", "MgCu4Sn"),
    Prototype("ThCr2Si2", "bct-layered", "I4/mmm", ("tetragonal", 2.6),
              (("A", (0, 0, 0)), ("B", (0, 0.5, 0.25)), ("C", (0, 0, 0.38))), "AB2C2", "ThCr2Si2 / BaAl4 if B=C"),
    Prototype("ZrNiAl", "hex", "P-62m", ("hexagonal", 0.50),
              (("A", (0.58, 0, 0)), ("B", (0, 0, 0.5)), ("B", (T, TT, 0)), ("C", (0.25, 0, 0.5))), "ABC", "ZrNiAl"),
    # --- ionic / covalent (needed for chalcogenides, halides, oxides) ---
    Prototype("B1_NaCl", "rocksalt", "Fm-3m", ("cubic",), (("A", (0, 0, 0)), ("X", (0.5, 0.5, 0.5))), "AX", "NaCl"),
    Prototype("B3_ZnS", "tetrahedral", "F-43m", ("cubic",), (("A", (0, 0, 0)), ("X", (0.25, 0.25, 0.25))), "AX", "zincblende"),
    Prototype("B4_ZnO", "tetrahedral", "P6_3mc", ("hexagonal", 1.633), (("A", (T, TT, 0)), ("X", (T, TT, 0.375))), "AX", "wurtzite"),
    Prototype("C1_CaF2", "fluorite", "Fm-3m", ("cubic",), (("A", (0, 0, 0)), ("X", (0.25, 0.25, 0.25))), "AX2", "fluorite / antifluorite"),
    Prototype("C4_TiO2", "rutile", "P4_2/mnm", ("tetragonal", 0.644), (("A", (0, 0, 0)), ("X", (0.305, 0.305, 0))), "AX2", "rutile"),
    Prototype("C6_CdI2", "layered", "P-3m1", ("hexagonal", 1.61), (("A", (0, 0, 0)), ("X", (T, TT, 0.25))), "AX2", "CdI2"),
    Prototype("C2_FeS2", "pyrite", "Pa-3", ("cubic",), (("A", (0, 0, 0)), ("X", (0.385, 0.385, 0.385))), "AX2", "pyrite"),
    Prototype("D5_1_Al2O3", "corundum", "R-3c", ("hexagonal", 2.73), (("A", (0, 0, 0.352)), ("X", (0.306, 0, 0.25))), "A2X3", "corundum"),
    Prototype("C33_Bi2Te3", "layered", "R-3m", ("hexagonal", 6.96),
              (("A", (0, 0, 0.4)), ("X", (0, 0, 0)), ("X", (0, 0, 0.79))), "A2X3", "tetradymite"),
    Prototype("E2_1_SrTiO3", "perovskite", "Pm-3m", ("cubic",),
              (("B", (0, 0, 0)), ("A", (0.5, 0.5, 0.5)), ("X", (0.5, 0, 0))), "ABX3", "cubic perovskite / antiperovskite"),
    Prototype("FeTiO3_ilmenite", "corundum", "R-3", ("hexagonal", 2.77),
              (("A", (0, 0, 0.355)), ("B", (0, 0, 0.146)), ("X", (0.317, 0.020, 0.245))), "ABX3", "ilmenite"),
    Prototype("NaFeO2_layered", "layered-rocksalt", "R-3m", ("hexagonal", 4.99),
              (("A", (0, 0, 0)), ("B", (0, 0, 0.5)), ("X", (0, 0, 0.24))), "ABX2", "alpha-NaFeO2 (LiCoO2)"),
    Prototype("CuFeO2_delafossite", "layered", "R-3m", ("hexagonal", 5.67),
              (("A", (0, 0, 0)), ("B", (0, 0, 0.5)), ("X", (0, 0, 0.107))), "ABX2", "delafossite"),
    Prototype("E1_1_CuFeS2", "tetrahedral", "I-42d", ("tetragonal", 1.97),
              (("A", (0, 0, 0)), ("B", (0, 0, 0.5)), ("X", (0.25, 0.25, 0.125))), "ABX2", "chalcopyrite"),
    Prototype("H1_1_MgAl2O4", "spinel", "Fd-3m", ("cubic",),
              (("A", (0, 0, 0)), ("B", (0.625, 0.625, 0.625)), ("X", (0.3875, 0.3875, 0.3875))), "AB2X4", "spinel"),
    Prototype("K2NiF4", "layered-perovskite", "I4/mmm", ("tetragonal", 3.26),
              (("A", (0, 0, 0.355)), ("B", (0, 0, 0)), ("X", (0, 0.5, 0)), ("X", (0, 0, 0.155))), "A2BX4", "Ruddlesden-Popper n=1"),
    Prototype("Cu2ZnSnS4_kesterite", "tetrahedral", "I-4", ("tetragonal", 2.0),
              (("A", (0, 0, 0)), ("A", (0, 0.5, 0.25)), ("B", (0, 0.5, 0.75)), ("C", (0, 0, 0.5)),
               ("X", (0.756, 0.757, 0.872))), "A2BCX4", "kesterite"),
    Prototype("K2PtCl6_elpasolite", "double-perovskite", "Fm-3m", ("cubic",),
              (("A", (0.25, 0.25, 0.25)), ("B", (0, 0, 0)), ("C", (0.5, 0.5, 0.5)), ("X", (0.25, 0, 0))), "A2BCX6",
              "elpasolite / double perovskite"),
]

BY_ID = {p.id: p for p in BUILTIN}

ANIONS = {"O", "S", "Se", "Te", "F", "Cl", "Br", "I", "N", "P"}
# Shannon-like radii (Angstrom) for common anions; cations use pymatgen's average ionic radius.
ANION_RADIUS = {"O": 1.40, "S": 1.84, "Se": 1.98, "Te": 2.21, "F": 1.33, "Cl": 1.81, "Br": 1.96, "I": 2.20,
                "N": 1.46, "P": 2.12}


def _lattice(spec: tuple, a: float = 4.0) -> Lattice:
    kind = spec[0]
    if kind == "cubic":
        return Lattice.cubic(a)
    if kind == "hexagonal":
        return Lattice.hexagonal(a, a * spec[1])
    if kind == "tetragonal":
        return Lattice.tetragonal(a, a * spec[1])
    raise ValueError(kind)


def _radius(el: str, ionic: bool) -> float:
    e = Element(el)
    if ionic:
        if el in ANION_RADIUS:
            return ANION_RADIUS[el]
        r = getattr(e, "average_cationic_radius", None)
        r = float(r) if r else float(e.average_ionic_radius or 0.0)
        if r > 0.1:
            return r
    r = e.metallic_radius if e.metallic_radius else (e.atomic_radius or 1.5)
    return float(r)


def estimate_volume(comp: Composition) -> float:
    """Rough cell volume (A^3): sum of atomic spheres divided by a packing fraction."""
    ionic = any(str(e) in ANIONS for e in comp.elements) and len(comp.elements) > 1
    pack = 0.62 if ionic else 0.68
    v = 0.0
    for el, n in comp.items():
        r = _radius(str(el), ionic)
        v += n * 4.0 / 3.0 * math.pi * r ** 3
    return v / pack


def min_distance(s: Structure) -> float:
    if len(s) < 2:
        # distance to its own periodic image
        return min(s.lattice.abc)
    d = s.distance_matrix.copy()
    for i in range(len(s)):
        d[i, i] = math.inf
    return float(d.min())


@dataclass
class Built:
    structure: Structure | None
    proto_id: str
    family: str
    spacegroup: str
    decoration: dict
    source: str  # "builtin" | "h0"
    error: str | None = None
    meta: dict = field(default_factory=dict)


def build_builtin(proto: Prototype, decoration: dict, max_atoms: int = 20) -> Built:
    missing = [lab for lab in proto.labels if lab not in decoration]
    if missing:
        return Built(None, proto.id, proto.family, proto.spacegroup, decoration, "builtin",
                     f"missing labels {missing}")
    species = [decoration[lab] for lab, _ in proto.sites]
    coords = [list(c) for _, c in proto.sites]
    try:
        s = Structure.from_spacegroup(proto.spacegroup, _lattice(proto.lattice), species, coords)
        s = s.get_primitive_structure()
    except Exception as e:  # noqa: BLE001
        return Built(None, proto.id, proto.family, proto.spacegroup, decoration, "builtin", f"build failed: {e}")
    return _finish(s, proto.id, proto.family, proto.spacegroup, decoration, "builtin", max_atoms)


def _finish(s: Structure, pid, fam, sg, deco, source, max_atoms) -> Built:
    if len(s) > max_atoms:
        return Built(None, pid, fam, sg, deco, source, f"{len(s)} atoms > {max_atoms}")
    try:
        s.scale_lattice(estimate_volume(s.composition))
    except Exception as e:  # noqa: BLE001
        return Built(None, pid, fam, sg, deco, source, f"volume scaling failed: {e}")
    return Built(s, pid, fam, sg, deco, source, meta={"min_dist": min_distance(s)})


@dataclass
class H0Template:
    id: str
    structure: Structure
    formula: str
    spacegroup: str
    label_to_element: dict  # S1 -> original element

    @property
    def labels(self):
        return list(self.label_to_element)


def h0_templates(structures: list[Structure], max_templates: int = 12, max_atoms: int = 20) -> list[H0Template]:
    """Known structures of the system as re-decoration templates (deterministic order)."""
    from pymatgen.symmetry.analyzer import SpacegroupAnalyzer

    seen, out = set(), []
    cands = []
    for s in structures:
        if len(s) > max_atoms or len(s.composition.elements) < 2:
            continue
        try:
            sg = SpacegroupAnalyzer(s, symprec=0.1).get_space_group_symbol()
        except Exception:  # noqa: BLE001
            sg = "?"
        key = (s.composition.reduced_formula, sg)
        if key in seen:
            continue
        seen.add(key)
        cands.append((-len(s.composition.elements), len(s), s.composition.reduced_formula, sg, s))
    cands.sort(key=lambda t: (t[0], t[1], t[2], t[3]))
    for n, (_, _, formula, sg, s) in enumerate(cands[:max_templates]):
        els = sorted({str(e) for e in s.composition.elements}, key=lambda e: Element(e).X)
        lab = {f"S{i + 1}": e for i, e in enumerate(els)}
        out.append(H0Template(f"H0_{n + 1}", s.copy(), formula, sg, lab))
    return out


def build_h0(t: H0Template, decoration: dict, max_atoms: int = 20) -> Built:
    missing = [lab for lab in t.labels if lab not in decoration]
    if missing:
        return Built(None, t.id, "h0:" + t.spacegroup, t.spacegroup, decoration, "h0", f"missing labels {missing}")
    mapping = {t.label_to_element[lab]: decoration[lab] for lab in t.labels}
    s = t.structure.copy()
    _replace_many(s, mapping)  # site by site, so swaps and merges are both safe
    try:
        s = s.get_primitive_structure()
    except Exception:  # noqa: BLE001
        pass
    return _finish(s, t.id, "h0:" + t.spacegroup, t.spacegroup, decoration, "h0", max_atoms)


def _replace_many(s: Structure, mapping: dict) -> None:
    for i, site in enumerate(s):
        s.replace(i, mapping[str(site.specie)])


def structure_key(s: Structure) -> str:
    """Stable hash of a structure (lattice, species, fractional coordinates rounded)."""
    parts = [f"{x:.5f}" for row in s.lattice.matrix for x in row]
    for site in sorted(s, key=lambda x: (str(x.specie), *[round(c % 1.0, 4) for c in x.frac_coords])):
        parts.append(str(site.specie))
        parts += [f"{c % 1.0:.5f}" for c in site.frac_coords]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()


def menu_lines(elements: list[str], h0: list[H0Template]) -> list[str]:
    lines = []
    for p in BUILTIN:
        sites = ", ".join(f"{lab}" for lab in p.labels)
        lines.append(f"- {p.id}: {p.template} [{p.spacegroup}, {p.family}; {p.note}] labels: {sites}")
    for t in h0:
        lab = ", ".join(f"{k}(now {v})" for k, v in t.label_to_element.items())
        lines.append(f"- {t.id}: known {t.formula} [{t.spacegroup}] labels: {lab} (substitute elements; "
                     f"the unchanged decoration is already known)")
    return lines
