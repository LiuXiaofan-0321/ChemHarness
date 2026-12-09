"""Suzuki-Miyaura screen T1 (Perera et al. 2018; data/raw/hte_suzuki/experiment_index.csv): the running example of
Figures 1, 3 and 5c. 4 leaving groups x 3 boron reagents = 12 campaigns, each on an 11 ligand x 7 base x 4 solvent grid.

Everything returned here is computed from the measured yields or from the ARC-GP code in chemharness/arcgp.py; nothing
is typed in by hand except the display names of the reagents.
"""
from __future__ import annotations

import functools
import json
import os
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / "data" / "raw" / "hte_suzuki" / "experiment_index.csv"

LGS = ["Cl", "Br", "I", "OTf"]
BORONS = ["B(OH)2", "Bpin", "BF3K"]
BORON_TEX = {"B(OH)2": r"B(OH)$_2$", "Bpin": "Bpin", "BF3K": r"BF$_3$K"}
BORON_RD = {"B(OH)2": "B(OH)<sub>2</sub>", "Bpin": "Bpin", "BF3K": "BF<sub>3</sub>K"}
TARGET = ("Cl", "B(OH)2")

LIGAND = {
    "CC(P(C(C)(C)C)C(C)(C)C)(C)C": r"P($t$-Bu)$_3$",
    "P(C1=CC=CC=C1)(C2=CC=CC=C2)C3=CC=CC=C3": r"PPh$_3$",
    "CC(C)(C)P(C(C)(C)C)C1=CC=C(N(C)C)C=C1": "AmPhos",
    "P(C1CCCCC1)(C2CCCCC2)C3CCCCC3": r"PCy$_3$",
    "CC1=CC=CC=C1P(C2=CC=CC=C2C)C3=CC=CC=C3C": r"P($o$-Tol)$_3$",
    "CCCCP(C12C[C@@H]3C[C@@H](C[C@H](C2)C3)C1)C45C[C@H]6C[C@@H](C5)C[C@@H](C4)C6": "CataCXium A",
    "COC1=CC=CC(OC)=C1C2=C(P(C3CCCCC3)C4CCCCC4)C=CC=C2": "SPhos",
    "CC(C)(P(C(C)(C)C)[c-]1cccc1)C.CC(C)(P(C(C)(C)C)[c-]2cccc2)C.[Fe+2]": "dtbpf",
    "CC(C1=C(C2=CC=CC=C2P(C3CCCCC3)C4CCCCC4)C(C(C)C)=CC(C(C)C)=C1)C": "XPhos",
    "[c-]1(P(C2=CC=CC=C2)C3=CC=CC=C3)cccc1.[c-]4(P(C5=CC=CC=C5)C6=CC=CC=C6)cccc4.[Fe+2]": "dppf",
    "CC1(C)C2=C(OC3=C1C=CC=C3P(C4=CC=CC=C4)C5=CC=CC=C5)C(P(C6=CC=CC=C6)C7=CC=CC=C7)=CC=C2": "Xantphos",
}
BASE = {"[Na+].[OH-]": "NaOH", "OC([O-])=O.[Na+]": r"NaHCO$_3$", "[Cs+].[F-]": "CsF",
        "O=P([O-])([O-])[O-].[K+].[K+].[K+]": r"K$_3$PO$_4$", "[K+].[OH-]": "KOH", "CC([O-])C.[Li+]": r"LiO$t$-Bu",
        "CCN(CC)CC": r"Et$_3$N"}
SOLVENT = {"N#CC": "MeCN", "C1COCC1": "THF", "O=CN(C)C": "DMF", "CO": "MeOH"}
FACTORS = ("Ligand_SMILES", "Base_SMILES", "Solvent_SMILES")
FNAME = {"Ligand_SMILES": "ligand", "Base_SMILES": "base", "Solvent_SMILES": "solvent"}


def _lg(s):
    if "S(" in s or "OS" in s:
        return "OTf"
    for x in ("Cl", "Br", "I"):
        if x in s:
            return x
    raise ValueError(s)


def _bs(s):
    if "[B-]" in s:
        return "BF3K"
    if "B4OC" in s or "OC(C)(C)" in s:
        return "Bpin"
    return "B(OH)2"


@functools.lru_cache(maxsize=1)
def load() -> pd.DataFrame:
    df = pd.read_csv(CSV)
    df["lg"] = df["Electrophile_SMILES"].map(_lg)
    df["boron"] = df["Nucleophile_SMILES"].map(_bs)
    df["ligand"] = df["Ligand_SMILES"].map(LIGAND)
    df["base"] = df["Base_SMILES"].map(BASE)
    df["solvent"] = df["Solvent_SMILES"].map(SOLVENT)
    assert not df[["ligand", "base", "solvent"]].isna().any().any()
    return df


def campaign(key) -> pd.DataFrame:
    df = load()
    return df[(df.lg == key[0]) & (df.boron == key[1])]


def smiles(key):
    g = campaign(key)
    return g["Electrophile_SMILES"].iloc[0], g["Nucleophile_SMILES"].iloc[0]


def keys():
    return [(a, b) for a in LGS for b in BORONS]


def main_effect(key, factor: str) -> pd.Series:
    """Main effect of a factor on relative yield (yield / campaign maximum), centred; index = level SMILES."""
    g = campaign(key)
    rel = g["yield"] / g["yield"].max()
    m = rel.groupby(g[factor]).mean()
    return m - m.mean()


def effect_corr(a, b, factor: str) -> float:
    x, y = main_effect(a, factor), main_effect(b, factor)
    return float(np.corrcoef(x.values, y.reindex(x.index).values)[0, 1])


@functools.lru_cache(maxsize=None)
def _fp(smi: str):
    from rdkit import Chem, RDLogger
    from rdkit.Chem import rdFingerprintGenerator
    RDLogger.DisableLog("rdApp.*")
    return rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048).GetFingerprint(Chem.MolFromSmiles(smi))


def tanimoto(a, b) -> float:
    """Mean Morgan-2 Tanimoto of the two coupling partners (the fingerprint similarity of Figure 1)."""
    from rdkit import DataStructs
    (ea, na), (eb, nb) = smiles(a), smiles(b)
    return (DataStructs.TanimotoSimilarity(_fp(ea), _fp(eb)) + DataStructs.TanimotoSimilarity(_fp(na), _fp(nb))) / 2


def level_order(factor: str) -> list:
    """Levels of a factor ordered by their mean yield over all twelve campaigns (ascending)."""
    df = load()
    return list(df.groupby(factor)["yield"].mean().sort_values().index)


def tile(key) -> np.ndarray:
    """Campaign yields as a (7 bases x 11 ligands) matrix, averaged over the 4 solvents, in level_order."""
    g = campaign(key)
    t = g.groupby(["Base_SMILES", "Ligand_SMILES"])["yield"].mean().unstack()
    return t.reindex(index=level_order("Base_SMILES"), columns=level_order("Ligand_SMILES")).values


def yields(key) -> pd.Series:
    return campaign(key).set_index(list(FACTORS))["yield"]


def walk(score: pd.Series, target=TARGET, hit: float = 0.95) -> int:
    """Position of the first condition within `hit` of the target's best when conditions are visited in decreasing
    order of `score` (the walk of the paper's decision loss)."""
    gt = yields(target)
    near = gt >= hit * gt.max()
    order = score.reindex(gt.index).sort_values(ascending=False, kind="stable").index
    return int(np.where(near.reindex(order).values)[0][0] + 1)


def nearest_case_story(target=TARGET) -> dict:
    """What copying the most similar past case gives on the target (all from measured yields)."""
    gt = yields(target)
    others = sorted([k for k in keys() if k != target], key=lambda k: -tanimoto(target, k))
    near = others[0]
    best = yields(near).idxmax()
    out = {"ranked": [(k, tanimoto(target, k)) for k in others], "nearest": near, "nearest_best": best,
           "nearest_best_names": (LIGAND[best[0]], BASE[best[1]], SOLVENT[best[2]]),
           "yield_on_target": float(gt[best]), "target_best": float(gt.max()),
           "target_best_names": tuple(d[x] for d, x in zip((LIGAND, BASE, SOLVENT), gt.idxmax())),
           "walk_nearest": walk(yields(near), target),
           "walk_top3": walk(sum(yields(k) / yields(k).max() for k in others[:3]) / 3, target),
           "n_conditions": int(len(gt))}
    return out


# ------------------------------------------------------------------------------------------------ ARC-GP on T1
@functools.lru_cache(maxsize=None)
def arc_fit(target=TARGET) -> dict:
    """Run the paper's ARC-GP (v3 preset) with `target` held out and every other campaign as a source.
    Returns the mixture-averaged kriging weight of the target on every source for each main term (how the target
    borrows from each completed campaign), and the walk of the zero-shot ranking."""
    for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(v, "1")
    for p in (ROOT, ROOT / "scripts" / "mech_role", ROOT / "scripts" / "arcgp"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import run_loco as R
    import seq_eval as SE

    from chemharness import arcgp as A
    warnings.simplefilter("ignore", RuntimeWarning)
    d = R.table_data("SUZUKI")
    cs, basis = d["cs"], d["basis"]
    name = f"{target[0]}|{target[1]}"
    ti = d["names"].index(name)
    budget = SE.BUDGET["SUZUKI"]
    src = [i for i in range(len(cs)) if i != ti and not d["const"][i]]
    Dt = d["D"].restrict(src, ti)
    Y = d["Y"][src]
    held = A.nested_loso(Y, basis, Dt, A.preset("v2"))
    arc = A.ARCGP(basis, A.preset("v3")).fit(Y, Dt, walk_cap=budget + 1, held=held)
    tm = arc.target_model(d["idx"][ti])
    p = np.exp(tm.logp0_S)
    out = {"sources": [tuple(d["names"][i].split("|")) for i in src], "weights": {}, "n_structures": tm.n_structures}
    for e, f in enumerate(arc.fits):
        if f.term.kind == "main":
            W = np.asarray(arc.plan.w[e])
            out["weights"][f.term.name] = (p @ W[tm.S[:, e]]).tolist()
    pm = tm.prior_mean()
    rel = cs[ti].rel
    order = np.argsort(-pm, kind="stable")
    out["walk"] = int(np.where(rel[order] >= 0.95)[0][0] + 1)
    out["top_rel"] = [float(rel[i]) for i in order[:8]]
    return out


def routing_weights() -> dict:
    """MAP direction of each main term's shared covariance on T1 (all twelve campaigns), as stored by
    scripts/arcgp/heterogeneity.py: weights over universal ('0'), leaving group, boron reagent and similarity ('s')."""
    d = json.loads((ROOT / "runs/results/arcgp/heterogeneity.json").read_text())
    t = d["raw"]["tables"]["T1"]["table"]
    keymap = {"0": "universal", "a:leaving_group": "leaving group", "a:boron_species": "boron reagent", "s": "similarity"}
    out = {}
    for term, f in zip(("ligand", "base", "solvent"), t["interp"]["free"]):
        out[term] = {keymap[k]: float(v) for k, v in f["map_direction"].items()}
    return out
