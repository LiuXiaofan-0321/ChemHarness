"""Adsorption-site descriptors and relaxation-anomaly checks for OC20-Dense configurations.

Features (format of gpu_tasks/common/policy_api.py):
  adsorbate class   N (any N) | C2 | C1 | O/H (O without C/N) | H
  binding atom      element(s) marked with '*' in the OC20 adsorbate string ('*CH2*O' -> C, O)
  site type         number of slab atoms bonded to the binding atom: 0 none, 1 top, 2 bridge, 3 hollow3, >=4 hollow4
  site coordination mean slab coordination number of those slab atoms (low = step/edge/adatom)
  site elements     element groups of the bonded slab atoms; metal family of the majority element
  surface           group fractions of the tag-1 (surface) atoms; bulk class (intermetallic / metalloid / nonmetal / halide)
Hierarchical keys go from the adsorbate class to adsorbate x site x site metal family.

The site is the nearest-neighbour shell of the binding atom (slab atoms within 15% of the
shortest distance), counted only if that distance is at most 1.6 x the covalent-radius sum
(ASE radii); slab coordination numbers use ASE natural cutoffs x 1.1. Descriptors are
computed on the MLIP-relaxed structure when available (what the agent has paid
for) and otherwise on the initial placement; never on DFT-relaxed structures.

The anomaly checks re-implement fairchem's DetectTrajAnomaly
(fairchem-data-oc, MIT licence): adsorbate dissociated / desorbed, surface
changed, adsorbate intercalated.
"""
from __future__ import annotations

import re
from collections import Counter

import numpy as np
from ase.data import covalent_radii
from ase.neighborlist import NeighborList, natural_cutoffs, neighbor_list

NOBLE_TM = {"Cu", "Ag", "Au", "Pd", "Pt", "Rh", "Ir", "Ru", "Os", "Re"}
MAGNETIC_TM = {"Fe", "Co", "Ni", "Mn", "Cr"}
EARLY_TM = {"Sc", "Ti", "V", "Y", "Zr", "Nb", "Hf", "Ta", "La"}
MID_TM = {"Mo", "W", "Tc"}
ZN_GROUP = {"Zn", "Cd", "Hg"}
ALKALI_AE = {"Li", "Na", "K", "Rb", "Cs", "Be", "Mg", "Ca", "Sr", "Ba"}
P_METAL = {"Al", "Ga", "In", "Tl", "Sn", "Pb", "Bi"}
METALLOID = {"B", "Si", "Ge", "As", "Sb", "Te"}
NONMETAL = {"H", "C", "N", "O", "P", "S", "Se"}
HALOGEN = {"F", "Cl", "Br", "I"}
LANTHANIDE = {"Ce", "Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu"}


def metal_family(el: str) -> str:
    for name, s in (("noble_tm", NOBLE_TM), ("magnetic_tm", MAGNETIC_TM), ("early_tm", EARLY_TM),
                    ("mid_tm", MID_TM), ("zn_group", ZN_GROUP), ("alkali_ae", ALKALI_AE), ("p_metal", P_METAL),
                    ("metalloid", METALLOID), ("nonmetal", NONMETAL), ("halogen", HALOGEN),
                    ("lanthanide", LANTHANIDE)):
        if el in s:
            return name
    return "other"


def bulk_class(elements: set[str]) -> str:
    """OC20's four bulk classes, assigned from the slab elements."""
    if elements & HALOGEN:
        return "halide"
    if elements & NONMETAL:
        return "nonmetal"
    if elements & METALLOID:
        return "metalloid"
    return "intermetallic"


def parse_adsorbate(ads: str) -> tuple[Counter, list[str]]:
    """'*CH2*O' -> (Counter({'C':1,'H':2,'O':1}), ['C','O'])."""
    toks = re.findall(r"(\*?)([A-Z][a-z]?)(\d*)", ads)
    comp, binding = Counter(), []
    for star, el, n in toks:
        comp[el] += int(n) if n else 1
        if star:
            binding.append(el)
    if not binding and toks:
        binding = [toks[0][1]]
    return comp, binding


def adsorbate_class(ads: str) -> str:
    comp, _ = parse_adsorbate(ads)
    if comp.get("N"):
        return "N"
    if comp.get("C", 0) >= 2:
        return "C2"
    if comp.get("C", 0) == 1:
        return "C1"
    if comp.get("O"):
        return "O/H"
    return "H"


def site_descriptor(atoms, tags: np.ndarray, ads: str, mult: float = 1.25, shell: float = 1.15,
                    mult_far: float = 1.6) -> dict:
    tags = np.asarray(tags).astype(int)
    z = atoms.get_atomic_numbers()
    sym = np.array(atoms.get_chemical_symbols())
    ads_idx = np.where(tags == 2)[0]
    slab_idx = np.where(tags != 2)[0]
    surf_idx = np.where(tags == 1)[0]
    _, binding = parse_adsorbate(ads)
    cand = [i for i in ads_idx if sym[i] in set(binding)] or list(ads_idx)
    # Site = nearest-neighbour shell of the binding atom: slab atoms within 15% of the shortest
    # binding-atom/slab distance (robust to partly relaxed geometries), provided that distance is a
    # plausible bond (<= mult_far x covalent-radius sum); otherwise the adsorbate is unbound ("none").
    best = None
    for b in cand:
        d = atoms.get_distances(b, slab_idx, mic=True)
        rsum = covalent_radii[z[b]] + covalent_radii[z[slab_idx]]
        jmin = int(np.argmin(d))
        dmin = float(d[jmin])
        if dmin > mult_far * rsum[jmin]:
            nb = slab_idx[:0]
        else:
            nb = slab_idx[(d <= shell * dmin) & (d <= mult_far * rsum)]
        key = (dmin / rsum[jmin], -len(nb))  # the binding atom closest to the surface (relative to radii)
        if best is None or key < best[0]:
            best = (key, b, nb, dmin)
    _, b, nb, dmin = best
    n = len(nb)
    site = {0: "none", 1: "top", 2: "bridge", 3: "hollow3"}.get(n, "hollow4")
    # slab coordination numbers (slab-only neighbour list)
    slab = atoms[slab_idx]
    ii = neighbor_list("i", slab, natural_cutoffs(slab, mult=1.1))
    cn_slab = np.bincount(ii, minlength=len(slab))
    pos_in_slab = {int(g): k for k, g in enumerate(slab_idx)}
    cn_site = [int(cn_slab[pos_in_slab[int(j)]]) for j in nb]
    site_els = sorted(str(sym[j]) for j in nb)
    major = Counter(site_els).most_common(1)[0][0] if site_els else (
        str(sym[slab_idx[np.argmin(atoms.get_distances(b, slab_idx, mic=True))]]))
    surf_els = [str(s) for s in sym[surf_idx]] if len(surf_idx) else [str(s) for s in sym[slab_idx]]
    fam_counts = Counter(metal_family(e) for e in surf_els)
    zmax_surf = float(atoms.positions[surf_idx, 2].max()) if len(surf_idx) else float(atoms.positions[slab_idx, 2].max())
    return {
        "binding_el": str(sym[b]), "site": site, "n_site": n, "site_elements": "+".join(site_els) or "-",
        "site_family": metal_family(major), "site_major_el": major,
        "cn_site_mean": float(np.mean(cn_site)) if cn_site else 0.0,
        "cn_site_min": float(min(cn_site)) if cn_site else 0.0,
        "height": float(atoms.positions[b, 2] - zmax_surf), "dmin_slab": dmin,
        "surface_family_frac": {k: v / len(surf_els) for k, v in fam_counts.items()},
        "bulk_class": bulk_class(set(str(s) for s in sym[slab_idx])),
        "n_ads_atoms": int(len(ads_idx)),
    }


def features(ads: str, desc: dict, config_id: str, ml: dict | None = None) -> dict:
    cls = adsorbate_class(ads)
    _, binding = parse_adsorbate(ads)
    bind = desc["binding_el"]
    cat = {"adsorbate": ads, "ads_class": cls, "binding_el": bind, "denticity": str(len(binding)),
           "site": desc["site"], "site_family": desc["site_family"], "site_elements": desc["site_elements"],
           "bulk_class": desc["bulk_class"], "placement": "heur" if config_id.startswith("heur") else "rand"}
    num = {"n_site": float(desc["n_site"]), "cn_site_mean": desc["cn_site_mean"], "cn_site_min": desc["cn_site_min"],
           "height": desc["height"], "dmin_slab": desc["dmin_slab"], "n_ads_atoms": float(desc["n_ads_atoms"])}
    for k, v in desc["surface_family_frac"].items():
        num[f"surf_frac_{k}"] = float(v)
    if ml:
        cat["ml_anomaly"] = "+".join(ml.get("anomalies") or []) or "none"
        num["ml_rank"] = float(ml.get("rank", -1))
        num["ml_gap"] = float(ml.get("gap", 0.0))
        num["ml_converged"] = float(bool(ml.get("converged", True)))
    cn_bin = "lowcn" if desc["cn_site_mean"] < 7 else ("midcn" if desc["cn_site_mean"] < 10 else "highcn")
    keys = [
        "all",
        f"ads={cls}",
        f"ads={cls}|bind={bind}",
        f"ads={cls}|bind={bind}|site={desc['site']}",
        f"ads={cls}|bind={bind}|site={desc['site']}|fam={desc['site_family']}",
        f"ads={cls}|bind={bind}|site={desc['site']}|fam={desc['site_family']}|{cn_bin}|bulk={desc['bulk_class']}",
    ]
    return {"keys": keys, "cat": cat, "num": num}


# ----------------------------------------------------------------------------- anomalies
def _connectivity(atoms, mult=1.0):
    nl = NeighborList(natural_cutoffs(atoms, mult=mult), self_interaction=False, bothways=True)
    nl.update(atoms)
    from ase.neighborlist import get_connectivity_matrix

    return get_connectivity_matrix(nl.nl).toarray()


def detect_anomalies(init_atoms, final_atoms, tags, final_slab_atoms=None, surface_mult=1.5,
                     desorption_mult=1.5) -> list[str]:
    tags = np.asarray(tags).astype(int)
    ads = [i for i, t in enumerate(tags) if t == 2]
    slab = [i for i, t in enumerate(tags) if t != 2]
    frozen = [i for i, t in enumerate(tags) if t == 0]
    if final_slab_atoms is None:
        final_slab_atoms = init_atoms[slab]
    out = []
    if not np.array_equal(_connectivity(init_atoms[ads]), _connectivity(final_atoms[ads])):
        out.append("adsorbate_dissociated")
    conn = _connectivity(final_atoms, desorption_mult)
    if all(conn[i][slab].sum() < 1 for i in ads):
        out.append("adsorbate_desorbed")
    a1 = _connectivity(final_atoms[slab])
    s1 = _connectivity(final_slab_atoms, surface_mult)
    a2 = _connectivity(final_atoms[slab], surface_mult)
    s2 = _connectivity(final_slab_atoms)
    if (1 in (a1 - s1)) or (1 in (s2 - a2)):
        out.append("surface_changed")
    conn1 = _connectivity(final_atoms)
    if frozen and any(conn1[i][frozen].sum() >= 1 for i in ads):
        out.append("adsorbate_intercalated")
    return out


# ----------------------------------------------------------------------------- batch builder / CLI
def build_feature_file(data_dir, mlip_tag: str | None, out_path, mult: float = 1.25) -> int:
    """Descriptors for every configuration -> jsonl.gz rows {"sid", "basis", "desc", "adsorbate", "config_id"}.

    basis = "ml_relaxed" if an MLIP-relaxed structure exists for the configuration, else "initial"."""
    import gzip
    import json
    from pathlib import Path

    from ase.io import read

    data_dir = Path(data_dir)
    relaxed = {}
    if mlip_tag:
        for p in sorted((data_dir / "mlip" / mlip_tag / "relaxed").glob("*.extxyz.gz")):
            with gzip.open(p, "rt") as f:
                for a in read(f, index=":", format="extxyz"):
                    relaxed[int(a.info["sid"])] = a
    ads_of = {}
    import csv

    with open(data_dir / "index.csv") as f:
        for r in csv.DictReader(f):
            ads_of[int(r["sid"])] = r["adsorbate"]
    n = 0
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out_path, "wt") as w:
        for p in sorted((data_dir / "structures").glob("*.extxyz.gz")):
            with gzip.open(p, "rt") as f:
                frames = read(f, index=":", format="extxyz")
            for a in frames:
                sid = int(a.info["sid"])
                use, basis = (relaxed[sid], "ml_relaxed") if sid in relaxed else (a, "initial")
                try:
                    desc = site_descriptor(use, a.arrays["tags_oc"], ads_of[sid], mult=mult)
                except Exception as ex:  # noqa: BLE001
                    desc = {"error": str(ex)}
                w.write(json.dumps({"sid": sid, "basis": basis, "adsorbate": ads_of[sid],
                                    "config_id": a.info["config_id"], "desc": desc}) + "\n")
                n += 1
    return n


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    ap = argparse.ArgumentParser(description="precompute site descriptors (CPU)")
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--mlip-tag", default=None, help="e.g. orb-v3-conservative-inf-omat_relax; default: initial structures")
    a = ap.parse_args()
    out = a.data / "features" / f"{a.mlip_tag or 'initial'}.jsonl.gz"
    print(build_feature_file(a.data, a.mlip_tag, out), "rows ->", out)
