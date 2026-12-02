"""Mechanistic-role study: five public HTE tables as campaign lists with substrate attributes, substrate structures
(for fingerprint / DFT similarity), text descriptions (for text similarity) and chemist role annotations.

Tables (one campaign = one substrate or substrate pair on a fixed condition grid)
  SUZUKI  Perera 2018 (EDBO copy): 12 = 4 quinoline electrophiles x 3 indazole boron species; ligand x base x solvent (308)
  BH      Ahneman 2018: 15 aryl halides with p-toluidine; ligand x base x additive (~264)
  AMIDE   Wang 2024 (Nature): 10 anilines + one acid; activator x base x solvent (96)
  DEOXYF  Nielsen 2018 (JACS) deoxyfluorination, from the Wang 2024 repository: 37 alcohols; sulfonyl fluoride x base (20)
  ARYL    Wang 2024 (Nature) imidazole C-H arylation: 64 = 8 aryl bromides x 8 imidazoles; ligand (24)

SUZUKI / BH / AMIDE reuse the existing loaders (scripts/hte3/hte3_data.py). DEOXYF and ARYL are new; their files sit in
their own directories (data/raw/deoxyf_nielsen2018/, data/raw/ch_arylation_wang2024/, see SOURCE.txt), are parsed with
pandas only (run under .venv/bin/python -I) and never executed. Substrate attributes of the new tables are computed from
the SMILES alone (no outcome information) and were frozen in runs/results/mech_role/prereg_*.md before any outcome
statistic was computed.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "hte3"))
sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_B"))
from chemharness.structure import Campaign  # noqa: E402
from chemharness.types import Condition, Observation  # noqa: E402

DEOXYF_CSV = ROOT / "data" / "raw" / "deoxyf_nielsen2018" / "datasets_deoxyf.csv"
ARYL_CSV = ROOT / "data" / "raw" / "ch_arylation_wang2024" / "datasets_aryl-scope-ligand.csv"
OUT = ROOT / "runs" / "results" / "mech_role"

TABLES = ("SUZUKI", "BH", "AMIDE", "DEOXYF", "ARYL")
NEW_TABLES = ("DEOXYF", "ARYL")

REACTION = {
    "SUZUKI": "Pd-catalysed Suzuki-Miyaura cross-coupling of a 6-substituted quinoline electrophile with an N-THP "
              "5-methylindazol-4-yl boron nucleophile",
    "BH": "Pd-catalysed Buchwald-Hartwig amination of aryl halides with p-toluidine, with an isoxazole additive",
    "AMIDE": "amide coupling of one fixed carboxylic acid with anilines (coupling activator + organic base), 25 C",
    "DEOXYF": "deoxyfluorination of alcohols with sulfonyl fluorides and an amidine, guanidine or phosphazene base",
    "ARYL": "Pd-catalysed direct C-H arylation of imidazoles with (hetero)aryl bromides (phosphine ligand screen)",
}

FACTORS = {"SUZUKI": ["ligand", "base", "solvent"], "BH": ["ligand", "base", "additive"],
           "AMIDE": ["activator", "base", "solvent"], "DEOXYF": ["fluoride", "base"], "ARYL": ["ligand"]}

# substrate attributes that vary between campaigns, with the text shown to the LLMs
ATTRS = {
    "SUZUKI": {"leaving_group": "leaving group on the quinoline electrophile (Cl / Br / I / OTf)",
               "boron_species": "boron species of the indazole nucleophile (B(OH)2 / Bpin / BF3K)"},
    "BH": {"halogen": "halogen of the aryl halide (Cl / Br / I)",
           "arene": "aryl group of the aryl halide (4-CF3-phenyl / 4-OMe-phenyl / 4-Et-phenyl / 2-pyridyl / 3-pyridyl)",
           "ring": "whether the aryl halide is a benzene or a pyridine (heteroatom in the ring) (phenyl / pyridyl)"},
    "AMIDE": {"steric": "number of ortho substituents flanking the C-NH2 bond of the aniline (none / mono / di)",
              "elec": "whether the amine-bearing ring is electron-poor (CN, NO2, CF3, CO2Me or an azine ring) or "
                      "electronically neutral (poor / neutral)",
              "ring": "whether the NH2 sits on a benzenoid or a heteroaromatic ring (benzenoid / heteroaryl)"},
    "DEOXYF": {"degree": "substitution of the carbinol carbon (primary / secondary / tertiary)",
               "activation": "whether the carbinol carbon is activated: benzylic, allylic, alpha-carbonyl or "
                             "alpha-heteroatom (activated / unactivated)",
               "cyclic": "whether the carbinol carbon is in a ring (ring / acyclic)"},
    "ARYL": {"imidazole": "which imidazole (C-H coupling partner) the campaign uses (8 imidazoles)",
             "imid_c2": "whether the imidazole carries H or a substituent at C2 (C2-H / C2-substituted)",
             "aryl_bromide": "which aryl bromide the campaign uses (8 aryl bromides)",
             "arbr_class": "class of the aryl bromide (ortho-substituted phenyl / pyridyl / five-membered heteroaryl / "
                           "benzo-fused bicyclic)"},
}

# ---------------------------------------------------------------------------------------------- chemist roles
# factor -> (elementary step, substrate attribute that step depends on, or None if that feature is constant here)
# SUZUKI / BH / AMIDE: written after these tables had been analysed in earlier work -> "post hoc".
# DEOXYF / ARYL: pre-registered in runs/results/mech_role/prereg_<name>.md before any outcome statistic.
CHEM_ROLES = {
    "SUZUKI": {"ligand": ("oxidative addition", "leaving_group"),
               "base": ("transmetalation", "boron_species"),
               "solvent": ("transmetalation", "boron_species")},
    "BH": {"ligand": ("oxidative addition / reductive elimination", "halogen"),
           "base": ("amine deprotonation at Pd", None),
           "additive": ("catalyst inhibition (competitive coordination / N-O oxidative addition)", "ring")},
    "AMIDE": {"activator": ("carboxylic acid activation", None),
              "base": ("amine nucleophilicity / proton transfer in aminolysis", "elec"),
              "solvent": ("medium (no specific step)", None)},
    "DEOXYF": {"fluoride": ("O-sulfonylation and leaving group of the C-F forming SN2 step", "degree"),
               "base": ("proton transfer in sulfonylation; basicity of the fluoride ion pair (SN2 vs E2)", "degree")},
    "ARYL": {"ligand": ("C-H cleavage (CMD) at the imidazole / competitive imidazole N-coordination", "imidazole")},
}
# the routing rule pre-registered for AMIDE in runs/results/hte3/prereg_chemist_rule.md (kept as a second chemist arm)
HTE3_RULES = {"AMIDE": {"activator": "steric", "base": "elec"},
              "SUZUKI": {"ligand": "leaving_group", "base": "boron_species", "solvent": "boron_species"},
              "BH": {"ligand": "halogen", "base": "halogen"}}


def chem_route(table: str) -> dict:
    return {f: a for f, (_, a) in CHEM_ROLES[table].items() if a is not None}


@dataclass
class TCampaign:
    table: str
    name: str
    attrs: dict
    factors: list
    cands: list                 # list[Condition]
    y: np.ndarray               # measured outcome (yield, %) aligned with cands
    substrates: dict            # component -> (name, smiles)
    meta: dict = field(default_factory=dict)

    @property
    def rel(self) -> np.ndarray:
        m = self.y.max()
        return self.y / m if m > 0 else np.zeros_like(self.y)

    def source(self) -> Campaign:
        return Campaign(self.name, dict(self.attrs),
                        [Observation(c, float(v), campaign=self.name) for c, v in zip(self.cands, self.y)])

    def target(self) -> Campaign:
        return Campaign(self.name, dict(self.attrs), [])

    def text(self) -> str:
        """Text description used for text similarity: reaction class + substrate names + SMILES."""
        parts = [REACTION[self.table]]
        for comp, (nm, smi) in self.substrates.items():
            nm = "" if nm == self.name else nm          # DEOXYF alcohols have only arbitrary ids (s1..s37), no names
            parts.append(f"{comp}: {nm} {smi}".replace("  ", " "))
        return " | ".join(parts)


def _cond(factors, values) -> Condition:
    return Condition(tuple((f, frozenset({v})) for f, v in zip(factors, values)))


# ---------------------------------------------------------------------------------------------- existing tables
def _existing(table: str) -> list[TCampaign]:
    import hte3_data as D
    import hte_data as H
    hc = D.load_table(table)
    out = []
    if table == "AMIDE":
        for c in hc:
            out.append(TCampaign(table, c.name, dict(c.attrs), list(c.factors), list(c.cands), np.asarray(c.y, float),
                                 {"aniline": (c.label, D.AMIDE_EXPECTED_SMILES[c.name])}))
        return out
    bb = {c.id: c for c in (H.suzuki_campaigns() if table == "SUZUKI" else H.bh_campaigns())}
    for c in hc:
        ctx = bb[c.name].context
        if table == "SUZUKI":
            subs = {"electrophile": (ctx["electrophile"], ctx["electrophile_smiles"]),
                    "nucleophile": (ctx["nucleophile"], ctx["nucleophile_smiles"])}
        else:
            subs = {"aryl_halide": (ctx["aryl_halide"], ctx["aryl_halide_smiles"])}
        out.append(TCampaign(table, c.name, dict(c.attrs), list(c.factors), list(c.cands), np.asarray(c.y, float), subs))
    return out


# ---------------------------------------------------------------------------------------------- DEOXYF (new)
def alcohol_attributes(smiles: str) -> dict:
    """Carbinol-carbon class from structure alone. With several OH groups the least substituted carbinol carbon
    (the most accessible one) is taken. degree = heavy-atom substituents of the carbinol carbon other than OH."""
    from rdkit import Chem
    m = Chem.MolFromSmiles(smiles)
    found = []
    for a in m.GetAtoms():
        if a.GetSymbol() != "O" or a.GetTotalNumHs() != 1 or a.GetDegree() != 1:
            continue
        c = a.GetNeighbors()[0]
        if c.GetSymbol() != "C" or c.GetHybridization() != Chem.HybridizationType.SP3:
            continue
        nb = [x for x in c.GetNeighbors() if x.GetIdx() != a.GetIdx()]
        deg = len(nb)
        act = False
        for x in nb:
            if x.GetIsAromatic() or x.GetSymbol() in ("N", "O"):
                act = True
            elif x.GetSymbol() == "C" and x.GetHybridization() in (Chem.HybridizationType.SP2, Chem.HybridizationType.SP):
                act = True                                  # allylic / propargylic / alpha-carbonyl
        found.append((deg, act, c.IsInRing()))
    assert found, smiles
    deg, act, ring = sorted(found)[0]
    return {"degree": {0: "primary", 1: "primary", 2: "secondary", 3: "tertiary"}[deg],
            "activation": "activated" if act else "unactivated", "cyclic": "ring" if ring else "acyclic"}


def deoxyf_campaigns() -> list[TCampaign]:
    df = pd.read_csv(DEOXYF_CSV)
    need = ["base_name", "fluoride_name", "substrate_name", "substrate_smiles", "yield"]
    assert all(c in df.columns for c in need), df.columns
    df["yield"] = pd.to_numeric(df["yield"], errors="raise").clip(lower=0.0)
    factors = FACTORS["DEOXYF"]
    out = []
    for sid, d in df.groupby("substrate_name", sort=False):
        d = d.sort_values(["fluoride_name", "base_name"]).reset_index(drop=True)
        assert len(d) == 20 and not d.duplicated(["fluoride_name", "base_name"]).any(), sid
        smi = d.substrate_smiles.iloc[0]
        cands = [_cond(factors, (f, b)) for f, b in zip(d.fluoride_name, d.base_name)]
        out.append(TCampaign("DEOXYF", sid, alcohol_attributes(smi), list(factors), cands, d["yield"].to_numpy(float),
                             {"alcohol": (sid, smi)}))
    out.sort(key=lambda c: int(c.name[1:]))
    return out


# ---------------------------------------------------------------------------------------------- ARYL (new)
IMID_C2 = {"nA": "C2-H", "nB": "C2-H", "nC": "C2-H", "nG": "C2-H",
           "nD": "C2-substituted", "nE": "C2-substituted", "nF": "C2-substituted", "nI": "C2-substituted"}
ARBR_CLASS = {"e4": "ortho-substituted phenyl", "e7": "ortho-substituted phenyl", "e5": "pyridyl", "e10": "pyridyl",
              "e1": "five-membered heteroaryl", "e2": "five-membered heteroaryl",
              "e3": "benzo-fused bicyclic", "e9": "benzo-fused bicyclic"}


def aryl_campaigns() -> list[TCampaign]:
    df = pd.read_csv(ARYL_CSV)
    need = ["ligand_name", "electrophile_id", "electrophile_name", "electrophile_smiles", "nucleophile_id",
            "nucleophile_name", "nucleophile_smiles", "yield"]
    assert all(c in df.columns for c in need), df.columns
    df["yield"] = pd.to_numeric(df["yield"], errors="raise").clip(lower=0.0)
    out = []
    for (e, n), d in df.groupby(["electrophile_id", "nucleophile_id"], sort=True):
        d = d.sort_values("ligand_name").reset_index(drop=True)
        assert len(d) == 24 and not d.duplicated(["ligand_name"]).any(), (e, n)
        cands = [_cond(["ligand"], (l,)) for l in d.ligand_name]
        attrs = {"imidazole": n, "imid_c2": IMID_C2[n], "aryl_bromide": e, "arbr_class": ARBR_CLASS[e]}
        subs = {"aryl_bromide": (d.electrophile_name.iloc[0], d.electrophile_smiles.iloc[0]),
                "imidazole": (d.nucleophile_name.iloc[0], d.nucleophile_smiles.iloc[0])}
        out.append(TCampaign("ARYL", f"{e}|{n}", attrs, ["ligand"], cands, d["yield"].to_numpy(float), subs))
    return out


_CACHE: dict = {}


def load(table: str) -> list[TCampaign]:
    if table not in _CACHE:
        if table in ("SUZUKI", "BH", "AMIDE"):
            _CACHE[table] = _existing(table)
        elif table == "DEOXYF":
            _CACHE[table] = deoxyf_campaigns()
        elif table == "ARYL":
            _CACHE[table] = aryl_campaigns()
        else:
            raise KeyError(table)
    return _CACHE[table]


def levels(cs: list[TCampaign], factor: str) -> list[str]:
    return sorted({next(iter(c[factor])) for c in cs[0].cands})


def unique_substrates(cs: list[TCampaign]) -> dict:
    """component -> ordered list of distinct (name, smiles)."""
    out = {}
    for c in cs:
        for comp, v in c.substrates.items():
            out.setdefault(comp, [])
            if v not in out[comp]:
                out[comp].append(v)
    return out


if __name__ == "__main__":
    # design summary only: no outcome statistics are printed (new tables are pre-registered)
    for tb in TABLES:
        cs = load(tb)
        print(f"{tb}: {len(cs)} campaigns x {len(cs[0].cands)} conditions; factors "
              f"{ {f: len(levels(cs, f)) for f in cs[0].factors} }")
        for a in ATTRS[tb]:
            vals = pd.Series([c.attrs[a] for c in cs]).value_counts().to_dict()
            print(f"   {a}: {vals}")
