"""Brainstorm B: loaders for three public HTE tables as campaign streams.

  BH        Ahneman 2018 Buchwald-Hartwig (via scripts/e1_hte/data.py): 15 campaigns (aryl halide)
            x (4 ligands x 3 bases x 22 additives), 3955 rows.
  SUZUKI    Perera 2018 Suzuki-Miyaura (EDBO copy, data/raw/hte_suzuki/experiment_index.csv):
            12 campaigns (4 electrophiles x 3 nucleophiles) x (11 ligands x 7 bases x 4 solvents) = 3696 rows.
  ARYL      Shields 2021 direct arylation (EDBO copy, data/raw/hte_arylation/experiment_index.csv):
            1 campaign, 12 ligands x 4 bases x 4 solvents x 3 conc x 3 T = 1728 rows.

Data files are treated as data only (parsed with pandas; never executed). Reagent names are
hand-assigned from SMILES (see tables below). Relative utility = yield / campaign max.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "e1_hte"))
sys.path.insert(0, str(ROOT))

SUZ_CSV = ROOT / "data" / "raw" / "hte_suzuki" / "experiment_index.csv"
ARYL_CSV = ROOT / "data" / "raw" / "hte_arylation" / "experiment_index.csv"

# ------------------------------------------------------------------ Suzuki registry (Perera 2018)
SUZ_ELECTROPHILES = {
    "ClC1=CC=C(N=CC=C2)C2=C1": ("6-chloroquinoline", "Cl"),
    "BrC1=CC=C(N=CC=C2)C2=C1": ("6-bromoquinoline", "Br"),
    "O=S(OC1=CC=C(N=CC=C2)C2=C1)(C(F)(F)F)=O": ("quinolin-6-yl triflate", "OTf"),
    "IC1=CC=C(N=CC=C2)C2=C1": ("6-iodoquinoline", "I"),
}
SUZ_NUCLEOPHILES = {
    "CC1=CC=C(N(C2CCCCO2)N=C3)C3=C1B(O)O": ("N-THP-methylindazolyl boronic acid", "B(OH)2"),
    "CC1=CC=C(N(C2CCCCO2)N=C3)C3=C1B4OC(C)(C)C(C)(C)O4": ("N-THP-methylindazolyl boronic acid pinacol ester", "Bpin"),
    "CC1=CC=C(N(C2CCCCO2)N=C3)C3=C1[B-](F)(F)F": ("N-THP-methylindazolyl trifluoroborate (K salt)", "BF3K"),
}
SUZ_LIGANDS = {
    "CC(P(C(C)(C)C)C(C)(C)C)(C)C": "P(tBu)3",
    "P(C1=CC=CC=C1)(C2=CC=CC=C2)C3=CC=CC=C3": "PPh3",
    "CC(C)(C)P(C(C)(C)C)C1=CC=C(N(C)C)C=C1": "AmPhos",
    "P(C1CCCCC1)(C2CCCCC2)C3CCCCC3": "PCy3",
    "CC1=CC=CC=C1P(C2=CC=CC=C2C)C3=CC=CC=C3C": "P(o-Tol)3",
    "CCCCP(C12C[C@@H]3C[C@@H](C[C@H](C2)C3)C1)C45C[C@H]6C[C@@H](C5)C[C@@H](C4)C6": "CataCXium A",
    "COC1=CC=CC(OC)=C1C2=C(P(C3CCCCC3)C4CCCCC4)C=CC=C2": "SPhos",
    "CC(C)(P(C(C)(C)C)[c-]1cccc1)C.CC(C)(P(C(C)(C)C)[c-]2cccc2)C.[Fe+2]": "dtbpf",
    "CC(C1=C(C2=CC=CC=C2P(C3CCCCC3)C4CCCCC4)C(C(C)C)=CC(C(C)C)=C1)C": "XPhos",
    "[c-]1(P(C2=CC=CC=C2)C3=CC=CC=C3)cccc1.[c-]4(P(C5=CC=CC=C5)C6=CC=CC=C6)cccc4.[Fe+2]": "dppf",
    "CC1(C)C2=C(OC3=C1C=CC=C3P(C4=CC=CC=C4)C5=CC=CC=C5)C(P(C6=CC=CC=C6)C7=CC=CC=C7)=CC=C2": "Xantphos",
}
SUZ_BASES = {
    "[Na+].[OH-]": "NaOH", "OC([O-])=O.[Na+]": "NaHCO3", "[Cs+].[F-]": "CsF",
    "O=P([O-])([O-])[O-].[K+].[K+].[K+]": "K3PO4", "[K+].[OH-]": "KOH",
    "CC([O-])C.[Li+]": "LiOtBu", "CCN(CC)CC": "Et3N",
}
SUZ_SOLVENTS = {"N#CC": "MeCN", "C1COCC1": "THF", "O=CN(C)C": "DMF", "CO": "MeOH"}

# ------------------------------------------------------------------ direct arylation registry (Shields 2021)
ARYL_LIGANDS = {
    "CC(C)C1=CC(C(C)C)=C(C(C(C)C)=C1)C2=C(P(C3CCCCC3)C4CCCCC4)C(OC)=CC=C2OC": "BrettPhos",
    "CC(C)(C)P(C1=CC=CC=C1)C(C)(C)C": "PPh(tBu)2",
    "CN(C)C1=CC=CC(N(C)C)=C1C2=CC=CC=C2P(C(C)(C)C)C3=CC=CC=C3": "tBuPh-CPhos",
    "P(C1CCCCC1)(C2CCCCC2)C3CCCCC3": "PCy3",
    "P(C1=CC=CC=C1)(C2=CC=CC=C2)C3=CC=CC=C3": "PPh3",
    "CC(C1=C(C2=CC=CC=C2P(C3CCCCC3)C4CCCCC4)C(C(C)C)=CC(C(C)C)=C1)C": "XPhos",
    "P(C1=CC=CO1)(C2=CC=CO2)C3=CC=CO3": "P(2-furyl)3",
    "CP(C1=CC=CC=C1)C2=CC=CC=C2": "PPh2Me",
    "CC(OC1=C(P(C2CCCCC2)C3CCCCC3)C(OC(C)C)=CC=C1)C": "GorlosPhos",
    "FC(F)(F)C1=CC(P(C2=C(C3=C(C(C)C)C=C(C(C)C)C=C3C(C)C)C(OC)=CC=C2OC)C4=CC(C(F)(F)F)=CC(C(F)(F)F)=C4)=CC(C(F)(F)F)=C1": "JackiePhos",
    "C[C@]1(O2)O[C@](C[C@]2(C)P3C4=CC=CC=C4)(C)O[C@]3(C)C1": "CgMe-PPh",
    "CP(C)C1=CC=CC=C1": "PPhMe2",
}
ARYL_BASES = {"O=C([O-])C.[K+]": "KOAc", "O=C([O-])C(C)(C)C.[K+]": "KOPiv",
              "O=C([O-])C.[Cs+]": "CsOAc", "O=C([O-])C(C)(C)C.[Cs+]": "CsOPiv"}
ARYL_SOLVENTS = {"CC(N(C)C)=O": "DMAc", "CCCC#N": "BuCN", "CCCCOC(C)=O": "BuOAc", "CC1=CC=C(C)C=C1": "p-xylene"}


@dataclass
class Campaign:
    id: str
    table: str                     # "BH" | "SUZUKI" | "ARYL"
    axes: list                     # axis names, e.g. ["ligand", "base", "solvent"]
    cands: list                    # list of tuples (one value per axis), reagent names
    yields: np.ndarray
    rel: np.ndarray
    context: dict = field(default_factory=dict)   # substrate descriptors: names, SMILES, classes
    smiles: dict = field(default_factory=dict)    # reagent name -> SMILES (all axes)

    @property
    def n(self):
        return len(self.cands)

    def levels(self, axis: str) -> list:
        i = self.axes.index(axis)
        return sorted({c[i] for c in self.cands})


def bh_campaigns() -> list[Campaign]:
    import data as D  # scripts/e1_hte/data.py
    smiles = {v: k for k, v in D.LIGANDS.items()}
    smiles.update({v: k for k, v in D.BASES.items()})
    smiles.update({v: k for k, v in D.ADDITIVES.items()})
    out = []
    for c in D.campaigns():
        ctx = {"aryl_halide": c.id, "aryl_halide_smiles": c.halide_smiles, "halogen": c.halogen,
               "arene": c.arene, "ring": c.ring, "amine": D.AMINE[0], "amine_smiles": D.AMINE[1]}
        out.append(Campaign(c.id, "BH", ["ligand", "base", "additive"], list(c.cands), c.yields.copy(),
                            c.rel.copy(), ctx, smiles))
    return out


def suzuki_campaigns() -> list[Campaign]:
    df = pd.read_csv(SUZ_CSV)
    df["E"] = df.Electrophile_SMILES.map(lambda s: SUZ_ELECTROPHILES[s][0])
    df["LG"] = df.Electrophile_SMILES.map(lambda s: SUZ_ELECTROPHILES[s][1])
    df["Nu"] = df.Nucleophile_SMILES.map(lambda s: SUZ_NUCLEOPHILES[s][0])
    df["Bsp"] = df.Nucleophile_SMILES.map(lambda s: SUZ_NUCLEOPHILES[s][1])
    df["ligand"] = df.Ligand_SMILES.map(SUZ_LIGANDS)
    df["base"] = df.Base_SMILES.map(SUZ_BASES)
    df["solvent"] = df.Solvent_SMILES.map(SUZ_SOLVENTS)
    assert df[["E", "Nu", "ligand", "base", "solvent"]].notna().all().all()
    smiles = {v: k for k, v in SUZ_LIGANDS.items()}
    smiles.update({v: k for k, v in SUZ_BASES.items()})
    smiles.update({v: k for k, v in SUZ_SOLVENTS.items()})
    out = []
    for (es, ns), d in df.groupby(["Electrophile_SMILES", "Nucleophile_SMILES"], sort=False):
        d = d.sort_values(["ligand", "base", "solvent"]).reset_index(drop=True)
        y = d["yield"].to_numpy(float)
        e, lg = SUZ_ELECTROPHILES[es]
        nu, bsp = SUZ_NUCLEOPHILES[ns]
        cid = f"{lg}|{bsp}"
        ctx = {"electrophile": e, "electrophile_smiles": es, "leaving_group": lg,
               "nucleophile": nu, "nucleophile_smiles": ns, "boron_species": bsp}
        out.append(Campaign(cid, "SUZUKI", ["ligand", "base", "solvent"], list(zip(d.ligand, d.base, d.solvent)),
                            y, y / y.max(), ctx, smiles))
    return out


def aryl_campaign() -> Campaign:
    df = pd.read_csv(ARYL_CSV)
    df["ligand"] = df.Ligand_SMILES.map(ARYL_LIGANDS)
    df["base"] = df.Base_SMILES.map(ARYL_BASES)
    df["solvent"] = df.Solvent_SMILES.map(ARYL_SOLVENTS)
    assert df[["ligand", "base", "solvent"]].notna().all().all()
    df["conc"] = df.Concentration.map(lambda v: f"{v:g} M")
    df["temp"] = df.Temp_C.map(lambda v: f"{int(v)} C")
    d = df.sort_values(["ligand", "base", "solvent", "conc", "temp"]).reset_index(drop=True)
    y = d["yield"].to_numpy(float)
    smiles = {v: k for k, v in ARYL_LIGANDS.items()}
    smiles.update({v: k for k, v in ARYL_BASES.items()})
    smiles.update({v: k for k, v in ARYL_SOLVENTS.items()})
    ctx = {"reaction": "Pd-catalysed direct C-H arylation (Shields 2021 EDBO benchmark)"}
    return Campaign("aryl", "ARYL", ["ligand", "base", "solvent", "conc", "temp"],
                    list(zip(d.ligand, d.base, d.solvent, d.conc, d.temp)), y, y / y.max(), ctx, smiles)


def onehot(c: Campaign, axes: list | None = None, pairs: bool = False) -> tuple[np.ndarray, list[str]]:
    """Identity one-hot design over the given axes (default all), optional pairwise products."""
    axes = axes or c.axes
    cols, names = [], []
    idx = [c.axes.index(a) for a in axes]
    for a, i in zip(axes, idx):
        for v in c.levels(a):
            cols.append(np.array([1.0 if x[i] == v else 0.0 for x in c.cands]))
            names.append(f"{a}={v}")
    X = np.stack(cols, 1)
    if pairs:
        import itertools
        P, pn = [], []
        for (a1, i1), (a2, i2) in itertools.combinations(list(zip(axes, idx)), 2):
            for v1 in c.levels(a1):
                for v2 in c.levels(a2):
                    P.append(np.array([1.0 if (x[i1] == v1 and x[i2] == v2) else 0.0 for x in c.cands]))
                    pn.append(f"{a1}={v1}&{a2}={v2}")
        X = np.hstack([X, np.stack(P, 1)])
        names += pn
    return X, names


if __name__ == "__main__":
    for cs in (bh_campaigns(), suzuki_campaigns(), [aryl_campaign()]):
        for c in cs:
            print(f"{c.table:7s} {c.id:45s} n={c.n:4d} max={c.yields.max():6.1f} n95={(c.rel >= 0.95).sum():3d} "
                  f"axes={[len(c.levels(a)) for a in c.axes]}")
