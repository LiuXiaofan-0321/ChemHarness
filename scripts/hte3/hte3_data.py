"""HTE tables as campaigns for the packaged harness (chemharness.structure.Campaign / chemharness.types.Condition).

AMIDE   Wang et al., Nature 2024 (doyle-lab-ucla/bandit-optimization, datasets/amidation.csv; see
        data/raw/hte3_bandit_opt/SOURCE.txt): 10 anilines coupled with one fixed carboxylic acid, each on the same
        grid of 8 activators x 4 bases x 3 solvents = 96 conditions; UPLC-MS assay yields (%).
        Substrate attributes (pre-registered in runs/results/hte3/prereg_chemist_rule.md):
          steric  none / mono / di   ortho substituents flanking the C-NH2 bond
          elec    poor / neutral     strong pi-acceptor on the amine-bearing ring (CN, NO2, CF3, CO2Me) or azine ring
          ring    benzenoid / heteroaryl
SUZUKI  Perera 2018 (12 campaigns x 308) and BH  Ahneman 2018 (15 campaigns x ~264), converted from the brainstorm-B
        loaders (scripts/brainstorm_B/hte_data.py); attributes leaving_group / boron_species and halogen / arene / ring.

Downloaded files are data only: parsed with pandas (run this under `.venv/bin/python -I`), never executed.
Each campaign carries its candidates (list[Condition]), yields aligned with them, and a harness Campaign whose
observations are the measured outcomes (used only when the campaign serves as a completed source).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemharness.structure import Campaign  # noqa: E402
from chemharness.types import Condition, Observation  # noqa: E402

AMIDE_CSV = ROOT / "data" / "raw" / "hte3_bandit_opt" / "datasets_amidation.csv"

# pre-registered attributes (runs/results/hte3/prereg_chemist_rule.md); keyed by the authors' nucleophile_id
AMIDE_ATTRS = {
    "n1": {"steric": "none", "elec": "poor", "ring": "benzenoid"},
    "n2": {"steric": "none", "elec": "neutral", "ring": "benzenoid"},
    "n3": {"steric": "mono", "elec": "neutral", "ring": "heteroaryl"},
    "n4": {"steric": "di", "elec": "neutral", "ring": "benzenoid"},
    "n5": {"steric": "mono", "elec": "poor", "ring": "benzenoid"},
    "n6": {"steric": "mono", "elec": "poor", "ring": "benzenoid"},
    "n7": {"steric": "di", "elec": "neutral", "ring": "benzenoid"},
    "n8": {"steric": "di", "elec": "neutral", "ring": "benzenoid"},
    "n9": {"steric": "none", "elec": "poor", "ring": "heteroaryl"},
    "n10": {"steric": "mono", "elec": "poor", "ring": "benzenoid"},
}
AMIDE_EXPECTED_SMILES = {   # sanity check that ids map to the structures the attributes were assigned from
    "n1": "N#Cc1ccc(N)cc1C(F)(F)F", "n2": "CNS(=O)(=O)Cc1ccc(N)cc1", "n3": "Nc1cc(-c2ccccc2)nn1-c1ccccc1",
    "n4": "Cc1cc(C)c(N)c(Br)c1", "n5": "N#Cc1ccc(Cl)c(N)c1", "n6": "Cc1cc([N+](=O)[O-])ccc1N",
    "n7": "Cc1ccc2ncccc2c1N", "n8": "CC(C)c1cccc(C(C)C)c1N", "n9": "N=c1ccc(Cl)n[nH]1", "n10": "COC(=O)c1ccc(Cl)cc1N",
}

TABLE_ATTRS = {"AMIDE": ["steric", "elec", "ring"], "SUZUKI": ["leaving_group", "boron_species"],
               "BH": ["halogen", "arene", "ring"]}
TABLE_FACTORS = {"AMIDE": ["activator", "base", "solvent"], "SUZUKI": ["ligand", "base", "solvent"],
                 "BH": ["ligand", "base", "additive"]}
# chemist rules: AMIDE pre-registered; SUZUKI / BH as used in brainstorm B (cast_eval.rule_weights)
CHEMIST_RULE = {"AMIDE": {"activator": "steric", "base": "elec"},
                "SUZUKI": {"ligand": "leaving_group", "base": "boron_species", "solvent": "boron_species"},
                "BH": {"ligand": "halogen", "base": "halogen"}}
# unseen-attribute-value holdouts per table: name -> attribute whose value the sources must NOT share
HOLDOUTS = {"AMIDE": {"steric": "steric", "elec": "elec", "ring": "ring"},
            "SUZUKI": {"lg": "leaving_group", "nu": "boron_species"},
            "BH": {"hal": "halogen", "arene": "arene"}}


@dataclass
class HCampaign:
    name: str
    attrs: dict
    factors: list
    cands: list            # list[Condition]
    y: np.ndarray          # measured outcome aligned with cands (yield, %)
    label: str = ""        # human-readable substrate name

    @property
    def rel(self) -> np.ndarray:
        return self.y / self.y.max()

    def source(self) -> Campaign:
        """Completed campaign as the harness sees it: attributes + measured observations."""
        return Campaign(self.name, dict(self.attrs),
                        [Observation(c, float(v), campaign=self.name) for c, v in zip(self.cands, self.y)])

    def target(self) -> Campaign:
        """New campaign as the harness sees it: attributes only, no observations."""
        return Campaign(self.name, dict(self.attrs), [])


def _cond(factors, values) -> Condition:
    return Condition(tuple((f, frozenset({v})) for f, v in zip(factors, values)))


def amide_campaigns() -> list[HCampaign]:
    df = pd.read_csv(AMIDE_CSV)
    need = ["nucleophile_id", "nucleophile_name", "nucleophile_smiles", "activator_name", "base_name", "solvent_name", "yield"]
    assert all(c in df.columns for c in need), df.columns
    df = df[need].copy()
    df["yield"] = pd.to_numeric(df["yield"], errors="raise").clip(lower=0.0)   # 7 tiny negative assay values -> 0
    factors = TABLE_FACTORS["AMIDE"]
    out = []
    for nid, d in df.groupby("nucleophile_id", sort=False):
        assert d.nucleophile_smiles.iloc[0] == AMIDE_EXPECTED_SMILES[nid], nid
        d = d.sort_values(["activator_name", "base_name", "solvent_name"]).reset_index(drop=True)
        assert len(d) == 96 and not d.duplicated(["activator_name", "base_name", "solvent_name"]).any()
        cands = [_cond(factors, (a, b, s)) for a, b, s in zip(d.activator_name, d.base_name, d.solvent_name)]
        out.append(HCampaign(nid, dict(AMIDE_ATTRS[nid]), factors, cands, d["yield"].to_numpy(float),
                             d.nucleophile_name.iloc[0]))
    out.sort(key=lambda c: int(c.name[1:]))
    return out


def _from_brainstorm_b(table: str) -> list[HCampaign]:
    sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_B"))
    import hte_data as H  # noqa: E402
    cs = H.suzuki_campaigns() if table == "SUZUKI" else H.bh_campaigns()
    attrs = TABLE_ATTRS[table]
    out = []
    for c in cs:
        assert c.axes == TABLE_FACTORS[table]
        cands = [_cond(c.axes, x) for x in c.cands]
        out.append(HCampaign(c.id, {a: c.context[a] for a in attrs}, list(c.axes), cands, np.asarray(c.yields, float), c.id))
    return out


def load_table(table: str) -> list[HCampaign]:
    if table == "AMIDE":
        return amide_campaigns()
    return _from_brainstorm_b(table)


if __name__ == "__main__":
    for tb in ("AMIDE", "SUZUKI", "BH"):
        cs = load_table(tb)
        print(f"{tb}: {len(cs)} campaigns, factors {cs[0].factors}")
        for c in cs:
            lv = {f: len({x[f] for x in c.cands}) for f in c.factors}
            print(f"  {c.name:22s} n={len(c.cands):3d} max={c.y.max():6.2f} n95={(c.rel >= 0.95).sum():3d} levels={lv} {c.attrs}")
