"""E1 data: Ahneman et al. 2018 (Science 360:186) Buchwald-Hartwig HTE table.

Source (data only, never executed): rxn4chemistry/rxn_yields on GitHub,
  data/Buchwald-Hartwig/Dreher_and_Doyle_input_data.xlsx, sheet "Plates1-3"
downloaded to data/raw/hte/ (URL recorded in data/raw/hte/SOURCE_URL.txt).

A campaign is one aryl halide; its candidates are the measured (ligand, base, additive)
combinations (262-264 per campaign, 3955 in total). Relative utility = yield / campaign max.

This module also builds the reagent registry (names, SMILES, chemical descriptors) and the
three candidate feature sets used by the ledger: chemical, text (hashed character n-grams of
the reagent names) and identity-only. No feature uses any outcome information.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "hte" / "Dreher_and_Doyle_input_data.xlsx"
SOURCE_URL = ROOT / "data" / "raw" / "hte" / "SOURCE_URL.txt"
DERIVED = ROOT / "data" / "derived" / "e1_hte"
SHEET = "Plates1-3"

# ---------------------------------------------------------------- reagent registry
LIGANDS = {
    "CC(C)C(C=C(C(C)C)C=C1C(C)C)=C1C2=C(P(C3CCCCC3)C4CCCCC4)C=CC=C2": "XPhos",
    "CC(C)C(C=C(C(C)C)C=C1C(C)C)=C1C2=C(P(C(C)(C)C)C(C)(C)C)C=CC=C2": "t-BuXPhos",
    "CC(C)C(C=C(C(C)C)C=C1C(C)C)=C1C2=C(P(C(C)(C)C)C(C)(C)C)C(OC)=CC=C2OC": "t-BuBrettPhos",
    "CC(C)C(C=C(C(C)C)C=C1C(C)C)=C1C2=C(P([C@@]3(C[C@@H]4C5)C[C@H](C4)C[C@H]5C3)[C@]6(C7)C[C@@H](C[C@@H]7C8)C[C@@H]8C6)C(OC)=CC=C2OC": "AdBrettPhos",
}
# Hand-coded ligand properties (ordinal, from structure): P-substituent, 3,6-dimethoxy (Brett) motif,
# steric bulk rank and electron-richness rank (Cy < tBu ~ Ad; OMe on the lower ring adds donation).
LIGAND_PROPS = {
    "XPhos": dict(p_alkyl="Cy", brett_ome=0, bulk=1, erich=1),
    "t-BuXPhos": dict(p_alkyl="tBu", brett_ome=0, bulk=2, erich=2),
    "t-BuBrettPhos": dict(p_alkyl="tBu", brett_ome=1, bulk=3, erich=3),
    "AdBrettPhos": dict(p_alkyl="Ad", brett_ome=1, bulk=4, erich=3),
}
BASES = {
    "CN(C)P(N(C)C)(N(C)C)=NP(N(C)C)(N(C)C)=NCC": "P2Et",
    "CC(C)(C)/N=C(N(C)C)/N(C)C": "BTMG",
    "CN1CCCN2C1=NCCC2": "MTBD",
}
# Approximate pKaH in MeCN (literature-scale values; only the ordering P2Et >> BTMG >~ MTBD matters).
BASE_PROPS = {
    "P2Et": dict(cls="phosphazene", pkah=33.0, bicyclic=0, hindered=0),
    "BTMG": dict(cls="guanidine", pkah=26.0, bicyclic=0, hindered=1),
    "MTBD": dict(cls="guanidine", pkah=25.5, bicyclic=1, hindered=0),
}
ARYL_HALIDES = {
    "ClC1=CC=C(C(F)(F)F)C=C1": ("1-chloro-4-(trifluoromethyl)benzene", "Cl", "4-CF3-phenyl"),
    "BrC1=CC=C(C(F)(F)F)C=C1": ("1-bromo-4-(trifluoromethyl)benzene", "Br", "4-CF3-phenyl"),
    "IC1=CC=C(C(F)(F)F)C=C1": ("1-iodo-4-(trifluoromethyl)benzene", "I", "4-CF3-phenyl"),
    "ClC1=CC=C(OC)C=C1": ("4-chloroanisole", "Cl", "4-OMe-phenyl"),
    "BrC1=CC=C(OC)C=C1": ("4-bromoanisole", "Br", "4-OMe-phenyl"),
    "IC1=CC=C(OC)C=C1": ("4-iodoanisole", "I", "4-OMe-phenyl"),
    "ClC1=CC=C(CC)C=C1": ("1-chloro-4-ethylbenzene", "Cl", "4-Et-phenyl"),
    "BrC1=CC=C(CC)C=C1": ("1-bromo-4-ethylbenzene", "Br", "4-Et-phenyl"),
    "IC1=CC=C(CC)C=C1": ("1-ethyl-4-iodobenzene", "I", "4-Et-phenyl"),
    "ClC1=NC=CC=C1": ("2-chloropyridine", "Cl", "2-pyridyl"),
    "BrC1=NC=CC=C1": ("2-bromopyridine", "Br", "2-pyridyl"),
    "IC1=NC=CC=C1": ("2-iodopyridine", "I", "2-pyridyl"),
    "ClC1=CN=CC=C1": ("3-chloropyridine", "Cl", "3-pyridyl"),
    "BrC1=CN=CC=C1": ("3-bromopyridine", "Br", "3-pyridyl"),
    "IC1=CN=CC=C1": ("3-iodopyridine", "I", "3-pyridyl"),
}
ARENES = ["4-CF3-phenyl", "4-OMe-phenyl", "4-Et-phenyl", "2-pyridyl", "3-pyridyl"]
HALOGENS = ["Cl", "Br", "I"]
ARENE_RING = {"4-CF3-phenyl": "phenyl", "4-OMe-phenyl": "phenyl", "4-Et-phenyl": "phenyl",
              "2-pyridyl": "pyridyl", "3-pyridyl": "pyridyl"}
ADDITIVES = {
    "C1(C2=CC=CC=C2)=CC=NO1": "5-phenylisoxazole",
    "CC1=NOC(C(OCC)=O)=C1": "ethyl 3-methylisoxazole-5-carboxylate",
    "CC1=CC(C(OCC)=O)=NO1": "ethyl 5-methylisoxazole-3-carboxylate",
    "CC1=CC=NO1": "5-methylisoxazole",
    "C12=CON=C1C=CC=C2": "2,1-benzisoxazole",
    "CC1=CC(C)=NO1": "3,5-dimethylisoxazole",
    "O=C(OC)C1=CC=NO1": "methyl isoxazole-5-carboxylate",
    "CCOC(C1=NOC=C1)=O": "ethyl isoxazole-3-carboxylate",
    "CC1=C(C(OCC)=O)C=NO1": "ethyl 5-methylisoxazole-4-carboxylate",
    "CCOC(C1=CON=C1)=O": "ethyl isoxazole-4-carboxylate",
    "C12=C(C=CC=C2)ON=C1": "1,2-benzisoxazole",
    "COC1=NOC(C(OCC)=O)=C1": "ethyl 3-methoxyisoxazole-5-carboxylate",
    "CC1=NOC(C2=CC=CC=C2)=C1": "3-methyl-5-phenylisoxazole",
    "C1(N(CC2=CC=CC=C2)CC3=CC=CC=C3)=NOC=C1": "N,N-dibenzylisoxazol-3-amine",
    "O=C(OC)C1=NOC(C2=CC=CO2)=C1": "methyl 5-(furan-2-yl)isoxazole-3-carboxylate",
    "FC(C=CC=C1F)=C1C2=CC=NO2": "5-(2,6-difluorophenyl)isoxazole",
    "C1(N(CC2=CC=CC=C2)CC3=CC=CC=C3)=CC=NO1": "N,N-dibenzylisoxazol-5-amine",
    "CC1=CC(N2C=CC=C2)=NO1": "5-methyl-3-(1H-pyrrol-1-yl)isoxazole",
    "O=C(OC)C1=NOC(C2=CC=CS2)=C1": "methyl 5-(thiophen-2-yl)isoxazole-3-carboxylate",
    "C1(C2=CC=CC=C2)=CON=C1": "4-phenylisoxazole",
    "C1(C2=CC=CC=C2)=NOC=C1": "3-phenylisoxazole",
    "CC1=NOC=C1": "3-methylisoxazole",
}
AMINE = ("p-toluidine", "Cc1ccc(N)cc1")


# ---------------------------------------------------------------- loading
def load_table() -> pd.DataFrame:
    """Parsed, name-annotated table (cached as CSV under data/derived/e1_hte/)."""
    out = DERIVED / "bh_yields.csv"
    if out.exists():
        return pd.read_csv(out)
    df = pd.read_excel(RAW, sheet_name=SHEET)
    df = df.rename(columns={"Ligand": "ligand_smiles", "Additive": "additive_smiles", "Base": "base_smiles",
                            "Aryl halide": "halide_smiles", "Output": "yield"})
    df["ligand"] = df.ligand_smiles.map(LIGANDS)
    df["base"] = df.base_smiles.map(BASES)
    df["additive"] = df.additive_smiles.map(ADDITIVES)
    df["halide"] = df.halide_smiles.map(lambda s: ARYL_HALIDES[s][0])
    df["halogen"] = df.halide_smiles.map(lambda s: ARYL_HALIDES[s][1])
    df["arene"] = df.halide_smiles.map(lambda s: ARYL_HALIDES[s][2])
    assert df[["ligand", "base", "additive", "halide"]].notna().all().all(), "unmapped reagent"
    assert not df.duplicated(["ligand", "base", "additive", "halide"]).any()
    DERIVED.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


@dataclass
class Campaign:
    id: str                 # aryl halide name
    halide_smiles: str
    halogen: str
    arene: str
    ring: str
    cands: list             # list of (ligand, base, additive) names
    yields: np.ndarray      # raw yields (%)
    rel: np.ndarray         # yield / max yield
    meta: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.cands)


def campaigns() -> list[Campaign]:
    df = load_table()
    out = []
    for hs, (name, hal, arene) in ARYL_HALIDES.items():
        d = df[df.halide_smiles == hs].sort_values(["ligand", "base", "additive"]).reset_index(drop=True)
        y = d["yield"].to_numpy(float)
        out.append(Campaign(name, hs, hal, arene, ARENE_RING[arene],
                            list(zip(d.ligand, d.base, d.additive)), y, y / y.max()))
    return out


def context(c: Campaign) -> dict:
    return {"halogen": c.halogen, "ring": c.ring, "arene": c.arene}


# ---------------------------------------------------------------- additive descriptors (RDKit)
def _isoxazole_positions(mol):
    """Return dict position -> atom idx for the isoxazole ring (O1, N2, C3, C4, C5)."""
    ri = mol.GetRingInfo()
    for ring in ri.AtomRings():
        if len(ring) != 5:
            continue
        atoms = {i: mol.GetAtomWithIdx(i) for i in ring}
        o = [i for i, a in atoms.items() if a.GetSymbol() == "O"]
        n = [i for i, a in atoms.items() if a.GetSymbol() == "N"]
        if len(o) != 1 or len(n) != 1 or mol.GetBondBetweenAtoms(o[0], n[0]) is None:
            continue
        O, N = o[0], n[0]
        c3 = [nb.GetIdx() for nb in mol.GetAtomWithIdx(N).GetNeighbors() if nb.GetIdx() in ring and nb.GetIdx() != O][0]
        c5 = [nb.GetIdx() for nb in mol.GetAtomWithIdx(O).GetNeighbors() if nb.GetIdx() in ring and nb.GetIdx() != N][0]
        c4 = [i for i in ring if i not in (O, N, c3, c5)][0]
        return {"O1": O, "N2": N, "C3": c3, "C4": c4, "C5": c5}, set(ring)
    raise ValueError("no isoxazole ring")


def _classify_sub(mol, ring_atom: int, ring: set) -> str:
    a = mol.GetAtomWithIdx(ring_atom)
    ri = mol.GetRingInfo()
    if ri.NumAtomRings(ring_atom) > 1:
        return "fused"
    outs = [nb for nb in a.GetNeighbors() if nb.GetIdx() not in ring]
    if not outs:
        return "H"
    s = outs[0]
    sym = s.GetSymbol()
    if sym == "C":
        if s.GetIsAromatic():
            return "aryl"
        if s.GetTotalNumHs() == 3:
            return "Me"
        if any(b.GetBondTypeAsDouble() == 2 and b.GetOtherAtom(s).GetSymbol() == "O" for b in s.GetBonds()):
            return "ester"
        return "alkyl"
    if sym == "N":
        return "N-pyrrolyl" if s.GetIsAromatic() else "NBn2"
    if sym == "O":
        return "OMe"
    return "other"


SUB_EWG = {"ester": 1}
SUB_EDG = {"Me": 1, "OMe": 1, "NBn2": 1, "N-pyrrolyl": 1, "alkyl": 1}


@lru_cache(maxsize=None)
def additive_descriptors() -> dict[str, dict]:
    from rdkit import Chem
    from rdkit.Chem import AllChem, Crippen, Descriptors, rdMolDescriptors

    raw = {}
    for smi, name in ADDITIVES.items():
        mol = Chem.MolFromSmiles(smi)
        pos, ring = _isoxazole_positions(mol)
        subs = {p: _classify_sub(mol, pos[p], ring) for p in ("C3", "C4", "C5")}
        AllChem.ComputeGasteigerCharges(mol)
        q = {p: float(mol.GetAtomWithIdx(i).GetDoubleProp("_GasteigerCharge")) for p, i in pos.items()}
        aryl_kind = None
        for p in ("C3", "C4", "C5"):
            if subs[p] == "aryl":
                a = mol.GetAtomWithIdx(pos[p])
                s = [nb for nb in a.GetNeighbors() if nb.GetIdx() not in ring][0]
                ring_s = [r for r in mol.GetRingInfo().AtomRings() if s.GetIdx() in r][0]
                syms = {mol.GetAtomWithIdx(i).GetSymbol() for i in ring_s}
                aryl_kind = "furyl" if "O" in syms else "thienyl" if "S" in syms else "phenyl"
        raw[name] = dict(
            smiles=smi,
            subs=subs,
            charges=q,
            fused=int(any(v == "fused" for v in subs.values())),
            n_sub=sum(v not in ("H", "fused") for v in subs.values()),
            ewg=sum(SUB_EWG.get(v, 0) for v in subs.values()),
            edg=sum(SUB_EDG.get(v, 0) for v in subs.values()),
            has_ester=int("ester" in subs.values()),
            has_aryl=int("aryl" in subs.values() or any(v == "fused" for v in subs.values())),
            has_methyl=int("Me" in subs.values()),
            has_amino=int(any(v in ("NBn2", "N-pyrrolyl") for v in subs.values())),
            has_F=int("F" in smi),
            aryl_kind=aryl_kind,
            c3_h=int(subs["C3"] == "H"),
            c5_h=int(subs["C5"] == "H"),
            mw=Descriptors.MolWt(mol),
            logp=Crippen.MolLogP(mol),
            tpsa=rdMolDescriptors.CalcTPSA(mol),
        )
    return raw


@lru_cache(maxsize=None)
def ligand_descriptors() -> dict[str, dict]:
    from rdkit import Chem
    from rdkit.Chem import Descriptors

    out = {}
    for smi, name in LIGANDS.items():
        mol = Chem.MolFromSmiles(smi)
        p = [a for a in mol.GetAtoms() if a.GetSymbol() == "P"][0]
        # heavy atoms on the two P-alkyl groups (steric proxy)
        n_alk = 0
        for nb in p.GetNeighbors():
            if nb.GetIsAromatic():
                continue
            seen, stack = {p.GetIdx()}, [nb.GetIdx()]
            while stack:
                i = stack.pop()
                if i in seen:
                    continue
                seen.add(i)
                n_alk += 1
                stack += [x.GetIdx() for x in mol.GetAtomWithIdx(i).GetNeighbors() if x.GetIdx() not in seen]
        out[name] = dict(smiles=smi, mw=Descriptors.MolWt(mol), p_alkyl_heavy=n_alk, **LIGAND_PROPS[name])
    return out


@lru_cache(maxsize=None)
def base_descriptors() -> dict[str, dict]:
    from rdkit import Chem
    from rdkit.Chem import Descriptors

    return {name: dict(smiles=smi, mw=Descriptors.MolWt(Chem.MolFromSmiles(smi)), **BASE_PROPS[name])
            for smi, name in BASES.items()}


def _z(vals: dict[str, float]) -> dict[str, float]:
    v = np.array(list(vals.values()), float)
    sd = v.std() or 1.0
    return {k: float((x - v.mean()) / sd) for k, x in vals.items()}


# ---------------------------------------------------------------- candidate feature sets
@lru_cache(maxsize=None)
def _axis_feats() -> dict:
    lig, base, add = ligand_descriptors(), base_descriptors(), additive_descriptors()
    lz = {k: _z({n: d[k] for n, d in lig.items()}) for k in ("bulk", "erich", "mw", "p_alkyl_heavy")}
    bz = {k: _z({n: d[k] for n, d in base.items()}) for k in ("pkah", "mw")}
    az = {k: _z({n: d[k] for n, d in add.items()}) for k in ("mw", "logp", "tpsa", "n_sub", "ewg", "edg")}
    qz = {p: _z({n: d["charges"][p] for n, d in add.items()}) for p in ("O1", "N2", "C3", "C4", "C5")}
    L, B, A = {}, {}, {}
    for n, d in lig.items():
        L[n] = {f"lig_P_{d['p_alkyl']}": 1.0, "lig_brett_ome": float(d["brett_ome"]),
                **{f"lig_{k}_z": lz[k][n] for k in lz}}
    for n, d in base.items():
        B[n] = {f"base_cls_{d['cls']}": 1.0, "base_bicyclic": float(d["bicyclic"]),
                "base_hindered": float(d["hindered"]), **{f"base_{k}_z": bz[k][n] for k in bz}}
    for n, d in add.items():
        f = {f"add_{p}_{v}": 1.0 for p, v in d["subs"].items()}
        f.update({"add_fused": float(d["fused"]), "add_has_ester": float(d["has_ester"]),
                  "add_has_aryl": float(d["has_aryl"]), "add_has_methyl": float(d["has_methyl"]),
                  "add_has_amino": float(d["has_amino"]), "add_has_F": float(d["has_F"]),
                  "add_c3_h": float(d["c3_h"]), "add_c5_h": float(d["c5_h"])})
        if d["aryl_kind"]:
            f[f"add_aryl_{d['aryl_kind']}"] = 1.0
        f.update({f"add_{k}_z": az[k][n] for k in az})
        f.update({f"add_q{p}_z": qz[p][n] for p in qz})
        A[n] = f
    return {"L": L, "B": B, "A": A}


def feats_identity(cand) -> dict:
    l, b, a = cand
    return {f"L={l}": 1.0, f"B={b}": 1.0, f"A={a}": 1.0}


def feats_chem_noid(cand) -> dict:
    """Chemical descriptors only (no reagent identities) + chemistry-motivated cross-axis products."""
    l, b, a = cand
    ax = _axis_feats()
    f = {}
    f.update(ax["L"][l])
    f.update(ax["B"][b])
    f.update(ax["A"][a])
    pk = ax["B"][b]["base_pkah_z"]
    bulk = ax["L"][l]["lig_bulk_z"]
    # strong base x 3-unsubstituted isoxazole (C3-H deprotonation / ring opening),
    # base strength x ester (EWG), ligand bulk x base strength, ligand bulk x additive size
    f["x_pkah_c3h"] = pk * ax["A"][a]["add_c3_h"]
    f["x_pkah_ester"] = pk * ax["A"][a]["add_has_ester"]
    f["x_bulk_pkah"] = bulk * pk
    f["x_bulk_addmw"] = bulk * ax["A"][a]["add_mw_z"]
    f["x_brett_c3h"] = ax["L"][l]["lig_brett_ome"] * ax["A"][a]["add_c3_h"]
    f["x_pkah_qO1"] = pk * ax["A"][a]["add_qO1_z"]
    return f


def feats_chem(cand) -> dict:
    """Primary (pre-registered) chemical feature set: identities + descriptors + products + ligand x base pairs."""
    l, b, a = cand
    f = feats_identity(cand)
    f.update(feats_chem_noid(cand))
    f[f"LB={l}|{b}"] = 1.0
    return f


def _hash(s: str, n: int) -> int:
    return int(hashlib.md5(s.encode()).hexdigest()[:8], 16) % n


def feats_text(cand, n_buckets: int = 64, ngram=(3, 5)) -> dict:
    """Hashed character n-grams of the three reagent names (per-axis namespaces, l2-normalised)."""
    out = {}
    for axis, name in zip("LBA", cand):
        s = f" {name.lower()} "
        cnt = {}
        for k in range(ngram[0], ngram[1] + 1):
            for i in range(len(s) - k + 1):
                h = _hash(s[i:i + k], n_buckets)
                cnt[h] = cnt.get(h, 0) + 1
        nrm = math.sqrt(sum(v * v for v in cnt.values()))
        for h, v in cnt.items():
            out[f"t{axis}{h}"] = v / nrm
    return out


FEATURE_SETS = {"chem": feats_chem, "chem_noid": feats_chem_noid, "identity": feats_identity, "text": feats_text}


def registry_table() -> dict:
    """Reagent registry for the report / prompts."""
    return {"ligands": ligand_descriptors(), "bases": base_descriptors(), "additives": additive_descriptors(),
            "aryl_halides": {v[0]: {"smiles": k, "halogen": v[1], "arene": v[2]} for k, v in ARYL_HALIDES.items()}}


if __name__ == "__main__":
    df = load_table()
    cs = campaigns()
    print("source:", SOURCE_URL.read_text().strip())
    print("rows:", len(df), "campaigns:", len(cs), "sizes:", sorted({c.n for c in cs}))
    for n, d in additive_descriptors().items():
        print(f"  {n:50s} {d['subs']} fused={d['fused']} ewg={d['ewg']} edg={d['edg']}")
    for c in cs:
        print(f"  {c.id:40s} {c.halogen:2s} {c.arene:13s} n={c.n} max={c.yields.max():.1f} "
              f"n>=0.95max={(c.rel >= 0.95).sum()} mean_rel={c.rel.mean():.3f}")
    print(len(feats_chem(cs[0].cands[0])), "chem feats;", len(feats_text(cs[0].cands[0])), "text feats")
