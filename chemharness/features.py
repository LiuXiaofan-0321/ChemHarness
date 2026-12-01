"""Chemistry features of RxnOptBench options, for modelling the residuals of a frozen LLM.

The residual model regresses (observed outcome - LLM score) of option j of an item on
features of that option. This module turns an option (a dict axis -> list of
(content, SMILES) values) into a sparse feature dict. Feature groups (key prefixes):

  id|<axis_type>|<identity>                 identity of a component (InChIKey block 1, else
                                            the normalised name with amounts stripped)
  cls|<axis_type>|<field>=<label>           class labels from a closed taxonomy (TAXONOMY),
                                            assigned once by deepseek-flash and cached
  rd|<axis_type>|<descriptor>               RDKit descriptors computed from the SMILES
  num|<quantity>|{z,delta_vs_median,level}  parsed numbers (temperature, time, wavelength,
                                            current, pressure, equivalents, ...); z and delta
                                            are within the item, level is on a fixed scale
  absent|<axis_type>                        the option omits that component (control run)
  n_components|<axis_type>                  number of substances on a substance axis (reagent,
                                            catalyst, ligand, solvent, electrolyte) when > 1

`axis_type` is a normalised family shared across papers: solvent, reagent, catalyst,
ligand, temperature, time, atmosphere, light, pressure, other, and electro.<part> with
part in anode, cathode, electrolyte, setup. Class labels make features computable for
reagents never seen in training (they have a class even when their identity is new).

LLM labels live in cache/reagent_labels.json keyed by a hash of (axis, content, SMILES);
once present they are never re-requested, and everything else is deterministic
Python/RDKit. Baselines with the same interface: `text_features` (hashed word n-grams),
`random_features` (one fixed random vector per identity) and `identity_only_features`.

CLI: python -m chemharness.features --build
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import statistics
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterable

import numpy as np
from rdkit import Chem, RDLogger
from sklearn.utils import murmurhash3_32

from . import rxnopt
from .rxnopt import Item

RDLogger.DisableLog("rdApp.*")

ROOT = Path(__file__).resolve().parents[1]
LABELS_PATH = ROOT / "cache" / "reagent_labels.json"
REPORT_PATH = ROOT / "runs" / "results" / "features_report.md"
LABEL_MODEL = "deepseek-flash"
PROMPT_VERSION = "v3"
LABEL_TAG = f"features.label.{PROMPT_VERSION}"
BUILD_SUBSETS = ("single", "all", "single_ref", "all_ref")
GROUPS = ("id", "cls", "rd", "num", "absent", "n_components")

# --------------------------------------------------------------------------------------
# Taxonomy (closed vocabularies). "default" is the value of a field that does not apply.
# --------------------------------------------------------------------------------------

TAXONOMY: dict[str, dict] = {
    "roles": {"kind": "multi", "default": [], "vocab": [
        "solvent", "base", "acid", "oxidant", "reductant", "reactant", "metal_catalyst", "photocatalyst",
        "organocatalyst", "ligand", "additive", "electrolyte", "electrode", "salt",
        "hydrogen_atom_transfer_agent", "radical_initiator", "atmosphere_gas", "light", "energy",
        "quantity", "none_or_absent", "other"]},
    "solvent_class": {"kind": "one", "default": "none", "vocab": [
        "polar_aprotic", "polar_protic", "ethereal", "aromatic", "aliphatic", "chlorinated", "nitrile",
        "ester_or_ketone", "fluorinated_alcohol", "aqueous", "mixture", "neat", "other", "none"]},
    "base_class": {"kind": "one", "default": "none", "vocab": [
        "carbonate", "bicarbonate", "phosphate", "hydroxide", "alkoxide", "carboxylate", "fluoride",
        "tertiary_amine", "amidine_or_guanidine", "pyridine_type", "hydride_or_amide", "organometallic",
        "other", "none"]},
    "base_pKaH_bin": {"kind": "one", "default": "na", "vocab": ["<5", "5-10", "10-15", "15-25", ">25", "na"]},
    "acid_class": {"kind": "one", "default": "none", "vocab": [
        "strong_bronsted", "carboxylic_acid", "phosphoric_acid", "weak_bronsted", "lewis_acid_metal",
        "lewis_acid_main_group", "other", "none"]},
    "metals": {"kind": "metals", "default": []},
    "ligand_class": {"kind": "one", "default": "none", "vocab": [
        "triaryl_phosphine", "trialkyl_phosphine", "biaryl_monophosphine", "bidentate_phosphine", "NHC",
        "bipyridine_or_phenanthroline", "oxazoline_type", "diamine", "amino_acid",
        "phosphoramidite_or_phosphite", "cyclopentadienyl", "other", "none"]},
    "photocatalyst_class": {"kind": "one", "default": "none", "vocab": [
        "iridium", "ruthenium", "acridinium", "cyanoarene_carbazole", "xanthene_dye", "other_organic",
        "other_metal", "semiconductor", "other", "none"]},
    "oxidant_class": {"kind": "one", "default": "none", "vocab": [
        "peroxide", "persulfate", "hypervalent_iodine", "N_F_reagent", "quinone", "metal_oxidant", "oxygen",
        "other", "none"]},
    "anion": {"kind": "one", "default": "none", "vocab": [
        "fluoride", "chloride", "bromide", "iodide", "carboxylate", "triflate", "triflimide", "sulfonate",
        "tetrafluoroborate", "hexafluorophosphate", "hexafluoroantimonate", "perchlorate", "nitrate", "sulfate",
        "carbonate", "phosphate", "hydroxide", "alkoxide", "acetylacetonate", "oxide", "hydride", "amide",
        "cyanide", "other", "none"]},
    "electrode_material": {"kind": "one", "default": "none", "vocab": [
        "graphite", "carbon_felt", "RVC", "glassy_carbon", "BDD", "Pt", "Ni", "Zn", "Mg", "Fe",
        "stainless_steel", "Cu", "Pb", "Sn", "Al", "Ag", "Ti", "other", "none"]},
    "light_band": {"kind": "one", "default": "none", "vocab": ["uv", "violet", "blue", "green", "white", "red", "none"]},
    "gas": {"kind": "one", "default": "none", "vocab": [
        "N2", "Ar", "inert", "air", "O2", "H2", "CO", "CO2", "other", "none"]},
    "is_absent": {"kind": "bool", "default": False},
    "is_chiral": {"kind": "bool", "default": False},
    "n_components": {"kind": "int", "default": 1},
}

METALS = frozenset(
    "Li Be Na Mg Al K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn "
    "Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po "
    "Fr Ra Ac Th Pa U".split())

# Raw RxnOptBench axis -> normalised axis family.
AXIS_TYPE = {
    "solvents": "solvent", "reagents": "reagent", "catalysts": "catalyst", "ligand": "ligand",
    "reaction_temperature": "temperature", "cooling_heating_condition": "temperature",
    "reaction_time": "time", "atmosphere": "atmosphere", "vacuum_condition": "atmosphere",
    "light_condition": "light", "pressure": "pressure",
    "Anode(+)": "electro.anode", "Cathode(-)": "electro.cathode", "Electrolyte": "electro.electrolyte",
    "Constant_Current": "electro.setup", "Current_Density": "electro.setup",
    "Constant_Quantity": "electro.setup", "Constant_Cell_Voltage": "electro.setup",
    "Constant_Potential": "electro.setup", "Main_Mode": "electro.setup", "Reaction_Type": "electro.setup",
    "is_variable_current": "electro.setup", "Alternating_Constant_Forward_V": "electro.setup",
    "Alternating_Constant_Frequency": "electro.setup",
    "speed": "other", "PH": "other",
}
# An empty value list on these axes means "component left out"; elsewhere it means "not reported".
ABSENT_ON_EMPTY = {"reagent", "catalyst", "ligand", "solvent", "light", "electro.electrolyte"}
# Substance axes whose contents may carry amounts ("K2CO3 (2.0 equiv)", "10 mol%", "0.1 M").
AMOUNT_AXES = {"reagent", "catalyst", "ligand", "solvent", "electro.electrolyte"}


def axis_type(axis: str) -> str:
    """Normalised axis family of a raw RxnOptBench axis name."""
    return AXIS_TYPE.get(axis, "other")


# --------------------------------------------------------------------------------------
# Text normalisation and identity
# --------------------------------------------------------------------------------------

_DASHES = {ord(c): "-" for c in "‐‑‒–—―−﹣－"}


def _norm(s: str) -> str:
    """NFKC (subscripts -> digits, ℃ -> °C, º -> o) and unify dash/minus characters."""
    return unicodedata.normalize("NFKC", s or "").translate(_DASHES)


_AMOUNT = (r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?\s*(?:equiv\.?|eq\.?|mol\s*%|mol\s*/\s*L|mmol|μmol|mg|g|mL|μL|uL|M|"
           r"wt\s*%|%|v/v|ppm)(?![A-Za-z])")
_AMOUNT_PAREN = re.compile(r"[(\[][^()\[\]]*?" + _AMOUNT + r"[^()\[\]]*?[)\]]")
_AMOUNT_BARE = re.compile(_AMOUNT)


def normalize_content(content: str) -> str:
    """Lowercase name with amounts removed: 'Cu(OAc)2 (10 mol%)' -> 'cu(oac)2'."""
    s = _norm(content)
    s = _AMOUNT_PAREN.sub(" ", s)
    s = _AMOUNT_BARE.sub(" ", s)
    s = re.sub(r"\s+([,;])", r"\1", re.sub(r"\s+", " ", s.lower())).strip(" ,;:")
    return s or re.sub(r"\s+", " ", _norm(content).lower()).strip()


@lru_cache(maxsize=None)
def smiles_info(smiles: str) -> dict | None:
    """Parse a SMILES with RDKit. Returns None if empty or unparseable.

    Keys: sanitized (bool), canonical, inchikey (or None), and the descriptors used
    as `rd|` features: metals, contains_<El>, is_salt, heavy_bin, aromatic_heterocycle,
    N_heterocycle. Ring descriptors need a sanitized molecule and are skipped otherwise.
    """
    if not smiles:
        return None
    mol = Chem.MolFromSmiles(smiles)
    sanitized = mol is not None
    if mol is None:
        mol = Chem.MolFromSmiles(smiles, sanitize=False)
        if mol is None:
            return None
        try:
            mol.UpdatePropertyCache(strict=False)
        except Exception:  # noqa: BLE001
            pass
    try:
        canonical = Chem.MolToSmiles(mol)
    except Exception:  # noqa: BLE001
        canonical = smiles
    try:
        inchikey = Chem.MolToInchiKey(mol) or None
    except Exception:  # noqa: BLE001
        inchikey = None
    symbols = [a.GetSymbol() for a in mol.GetAtoms()]
    info = {
        "sanitized": sanitized, "canonical": canonical, "inchikey": inchikey,
        "metals": sorted({s for s in symbols if s in METALS}),
        "is_salt": "." in smiles and any(a.GetFormalCharge() != 0 for a in mol.GetAtoms()),
        "heavy_bin": _heavy_bin(sum(1 for s in symbols if s != "H")),
    }
    for el in ("P", "B", "Si", "S", "Se", "F", "Cl", "Br", "I"):
        info[f"contains_{el}"] = el in symbols
    if sanitized:
        arom_het = n_het = False
        for ring in mol.GetRingInfo().AtomRings():
            atoms = [mol.GetAtomWithIdx(i) for i in ring]
            syms = {a.GetSymbol() for a in atoms}
            if syms & METALS:
                continue  # chelate rings drawn through a metal are not heterocycles
            if "N" in syms:
                n_het = True
            if syms - {"C"} and all(a.GetIsAromatic() for a in atoms):
                arom_het = True
        info["aromatic_heterocycle"] = arom_het
        info["N_heterocycle"] = n_het
    return info


def _heavy_bin(n: int) -> str:
    for hi, lab in ((3, "1-3"), (6, "4-6"), (12, "7-12"), (24, "13-24"), (48, "25-48")):
        if n <= hi:
            return lab
    return ">48"


def identity_key(axis: str, content: str, smiles: str) -> str:
    """Identity of a value: 'ik:<InChIKey block 1>' if the SMILES parses, else 'nm:<normalised name>'.

    The axis is not part of the key; features prefix it with the axis family.
    """
    info = smiles_info(smiles)
    if info and info["inchikey"]:
        return "ik:" + info["inchikey"][:14]
    return "nm:" + normalize_content(content)


_ABSENT_RE = re.compile(
    r"^\s*(?:none|no|n/a|nil|w/o)(?:\W|$)|^\s*(?:-+|0|na|n\.a\.)\s*$"
    r"|[(\s]0(?:\.0+)?\s*(?:M|equiv|eq|mol\s*%)(?![A-Za-z])"
    r"|^\s*without\s+(?:any\s+)?(?:light|blue|led|irradiation|hv|photocatalyst|catalyst|ligand|base|acid|additive|"
    r"electrolyte|electricity|current|oxidant|reductant)"
    r"|^\s*(?:dark|darkness|light off|(?:reaction\s+)?(?:carried out\s+)?in (?:the )?dark)\b|omitted in control", re.I)


def is_absent_text(content: str) -> bool:
    """Rule for absence markers at the start of a value ('none', 'w/o', 'no light', 'dark', '-', 'N/A', '0').

    Mid-string phrases ('blue LED for 2 h, then no light') do not count.
    """
    return bool(_ABSENT_RE.search(_norm(content)))


# --------------------------------------------------------------------------------------
# Numeric parsing
# --------------------------------------------------------------------------------------

_NUM = r"\d+(?:\.\d+)?"
_TEMP_UNIT = r"\s*(?:°|o)?\s*C(?![A-Za-z])"
_RT_RE = re.compile(r"\b(?:r\.?\s?t\b\.?|room\s*temp\w*|ambient)", re.I)

# Boiling points (°C) for 'reflux'; keys are normalised names.
SOLVENT_BP = {
    "mecn": 82, "acn": 82, "ch3cn": 82, "acetonitrile": 82, "thf": 66, "tetrahydrofuran": 66,
    "2-methf": 80, "toluene": 111, "phme": 111, "tol": 111, "benzene": 80, "xylene": 140, "m-xylene": 139,
    "dce": 84, "1,2-dichloroethane": 84, "dcm": 40, "ch2cl2": 40, "chcl3": 61, "meoh": 65, "methanol": 65,
    "etoh": 78, "ethanol": 78, "i-proh": 82, "iproh": 82, "t-buoh": 82, "tbuoh": 82, "1,4-dioxane": 101,
    "dioxane": 101, "water": 100, "h2o": 100, "acetone": 56, "etoac": 77, "dme": 85, "cpme": 106,
    "heptane": 98, "hexane": 69, "et2o": 35, "hfip": 58, "tfe": 74, "phcl": 132, "chlorobenzene": 132,
    "dmf": 153, "dmso": 189,
}


def parse_temperature(text: str, solvents: tuple[str, ...] = ()) -> float | None:
    """Reaction temperature in °C. Several mentions (multi-step, 'r.t. to 60 °C') -> the maximum.

    See parse_temperature_range for details; this returns its upper end.
    """
    rng = parse_temperature_range(text, solvents)
    return rng[1] if rng else None


@lru_cache(maxsize=None)
def parse_temperature_range(text: str, solvents: tuple[str, ...] = ()) -> tuple[float, float] | None:
    """(min, max) over the temperatures mentioned in `text`, in °C, or None.

    'rt'/'room temperature'/'ambient' = 25 unless an explicit 15-30 °C value is given;
    '25-30 °C' -> 27.5; '-78' (bare number) -> -78; 'reflux' -> boiling point of the first
    known solvent in `solvents` (normalised names), else None.
    """
    s = _norm(text)
    vals: list[float] = []

    def _range(m):
        vals.append((float(m[1]) + float(m[2])) / 2)
        return " "

    s2 = re.sub(rf"(?<![\d.])(-?{_NUM})\s*-\s*({_NUM}){_TEMP_UNIT}", _range, s)
    vals += [float(m[1]) for m in re.finditer(rf"(?<![\d.])([-+]?{_NUM}){_TEMP_UNIT}", s2)]
    if _RT_RE.search(s2) and not any(15 <= v <= 30 for v in vals):
        vals.append(25.0)
    if re.search(r"reflux", s2, re.I):
        bp = next((SOLVENT_BP[x] for x in solvents if x in SOLVENT_BP), None)
        if bp is not None:
            vals.append(float(bp))
    if not vals:
        m = re.fullmatch(rf"\s*([-+]?{_NUM})\s*", s2)
        if m:
            vals.append(float(m[1]))
    return (min(vals), max(vals)) if vals else None


_TIME_UNITS = [("seconds", 1 / 3600), ("second", 1 / 3600), ("secs", 1 / 3600), ("sec", 1 / 3600), ("s", 1 / 3600),
               ("minutes", 1 / 60), ("minute", 1 / 60), ("mins", 1 / 60), ("min", 1 / 60),
               ("hours", 1.0), ("hour", 1.0), ("hrs", 1.0), ("hr", 1.0), ("h", 1.0),
               ("days", 24.0), ("day", 24.0), ("d", 24.0)]
_TU = "|".join(u for u, _ in _TIME_UNITS)
_TU_FACTOR = dict(_TIME_UNITS)
_TIME_RE = re.compile(rf"(?<![\w.])((?:{_NUM}\s*\+\s*)*{_NUM})\s*({_TU})(?![A-Za-z])", re.I)


def _time_mentions(s: str) -> list[tuple[float, str]]:
    out = []
    for m in _TIME_RE.finditer(s):
        unit = m[2].lower()
        total = sum(float(x) for x in m[1].split("+"))
        out.append((total * _TU_FACTOR[unit], unit))
    return out


@lru_cache(maxsize=None)
def parse_time_h(text: str) -> float | None:
    """Reaction time in hours. Multi-step times are summed ('20 min; 10 min; 2 h' -> 2.5).

    'overnight' = 16 h; '1h10' = 1.17 h; an explicit 'total' wins; numbers inside
    parentheses are ignored when the text outside them has a time ('6 h (360 min)' -> 6);
    'A or B' -> A; unparseable ('x h', 'indicated time') -> None.
    """
    s = _norm(text)
    s = re.split(r"\bor\b", s)[0]
    s = re.sub(rf"(?<![\w.])({_NUM})\s*h\s*({_NUM})(?!\s*(?:{_TU}|\d|\.))",
               lambda m: f"{float(m[1]) + float(m[2]) / 60:.4f} h", s)
    m = re.search(rf"({_NUM})\s*({_TU})\s*total|total\s*[:(]?\s*({_NUM})\s*({_TU})(?![A-Za-z])", s, re.I)
    if m:
        num, unit = (m[1], m[2]) if m[1] else (m[3], m[4])
        return float(num) * _TU_FACTOR[unit.lower()]
    outside = s
    while True:
        new = re.sub(r"\([^()]*\)", " ", outside)
        if new == outside:
            break
        outside = new
    ments = _time_mentions(outside) or _time_mentions(s)
    if re.search(r"overnight", s, re.I):
        ments.append((16.0, "overnight"))
    if not ments:
        return None
    kept = [ments[0]]
    for v, u in ments[1:]:
        if abs(v - kept[-1][0]) < 1e-9 and u != kept[-1][1]:
            continue  # same duration restated in another unit ('360 min, 6 h')
        kept.append((v, u))
    return sum(v for v, _ in kept)


_BAND_NM = [(r"uv-?c", 254.0), (r"uv-?b", 300.0), (r"uv-?a|\buv\b|ultraviolet", 365.0),
            (r"violet|purple", 395.0), (r"blue", 455.0), (r"green", 525.0), (r"yellow", 580.0), (r"red", 630.0)]


@lru_cache(maxsize=None)
def parse_light(text: str) -> dict[str, float]:
    """Wavelength (nm), electrical power (W) and intensity (%) of a light source, where stated.

    Explicit 'λmax/λcenter = x' wins, then the first 'x nm' (ranges -> midpoint, '± 15 nm'
    ignored), then colour words (blue -> 455, violet/purple -> 395, green -> 525, red -> 630,
    UV-A -> 365, UV-C -> 254). White light, CFL, sunlight and xenon lamps get no wavelength.
    """
    s = _norm(text)
    out: dict[str, float] = {}
    if is_absent_text(s):
        return out
    m = re.search(rf"λ\s*_?\s*(?:max|center|centre)\s*=?\s*({_NUM})", s, re.I)
    if m:
        out["wavelength_nm"] = float(m[1])
    else:
        cands = []
        for m in re.finditer(rf"(?<![\d.±])({_NUM})\s*(?:-|to)\s*({_NUM})\s*nm", s):
            cands.append((m.start(), (float(m[1]) + float(m[2])) / 2))
        for m in re.finditer(rf"(?<![\d.])(?<!±\s)(?<!±)({_NUM})\s*nm", s):
            if not any(st <= m.start() < st + 20 for st, _ in cands if st != m.start()):
                cands.append((m.start(), float(m[1])))
        cands = [c for c in cands if 150 <= c[1] <= 1200]
        if cands:
            out["wavelength_nm"] = min(cands)[1]
        else:
            low = s.lower()
            for pat, nm in _BAND_NM:
                if re.search(pat, low):
                    out["wavelength_nm"] = nm
                    break
    m = re.search(rf"(?:(\d+)\s*[*x×]\s*)?({_NUM})\s*W(?![A-Za-z/])(?:\s*[*x×]\s*(\d+))?", s)
    if m:
        mult = float(m[1] or 1) * float(m[3] or 1)
        if re.search(rf"\btwo\s+{re.escape(m[2])}\s*W", s, re.I):
            mult *= 2
        out["power_W"] = float(m[2]) * mult
    m = re.search(rf"({_NUM})\s*%(?!\s*yield)", s)
    if m:
        out["intensity_pct"] = float(m[1])
    return out


@lru_cache(maxsize=None)
def parse_electro(text: str) -> dict[str, float]:
    """Current (mA), current density (mA/cm2), charge (F/mol) and voltage/potential (V)."""
    s = _norm(text)
    out: dict[str, float] = {}
    if is_absent_text(s) and not re.fullmatch(r"\s*0\s*", s):
        return out
    m = re.search(rf"({_NUM})\s*(mA|A)\s*(?:/|·|\s)\s*cm", s)
    if m:
        out["current_density"] = float(m[1]) * (1000.0 if m[2] == "A" else 1.0)
    else:
        m = re.search(rf"({_NUM})\s*(mA|A)(?![A-Za-z])", s)
        if m:
            out["current_mA"] = float(m[1]) * (1000.0 if m[2] == "A" else 1.0)
    m = re.search(rf"({_NUM})\s*n?F(?![A-Za-z])", s)
    if m:
        out["charge_F"] = float(m[1])
    elif re.fullmatch(r"\s*0\s*", s):
        out["charge_F"] = 0.0
    m = re.search(rf"([-+]?{_NUM})\s*V(?![A-Za-z])", s)
    if m:
        out["volt"] = float(m[1])
    return out


_P_UNITS = {"bar": 1.0, "mbar": 0.001, "atm": 1.01325, "psi": 0.0689476, "mpa": 10.0, "kpa": 0.01}


@lru_cache(maxsize=None)
def parse_pressure(text: str, balloon_is_1bar: bool = False) -> float | None:
    """Pressure in bar ('1-2 bar' -> 1.5, '40 psi' -> 2.76, 'H2 (20 atm)' -> 20.3).

    With balloon_is_1bar (used for the atmosphere axis), 'balloon' without a number = 1 atm.
    """
    s = _norm(text)
    m = re.search(rf"({_NUM})(?:\s*-\s*({_NUM}))?\s*(mbar|bar|atm|psi|MPa|kPa)\b", s, re.I)
    if m:
        v = float(m[1]) if not m[2] else (float(m[1]) + float(m[2])) / 2
        return v * _P_UNITS[m[3].lower()]
    if balloon_is_1bar and re.search(r"balloon", s, re.I):
        return 1.01325
    return None


@lru_cache(maxsize=None)
def parse_amounts(text: str) -> dict[str, float]:
    """Amounts written inside a substance name: equivalents (mol% / 100) and concentration (M)."""
    s = _norm(text)
    out: dict[str, float] = {}
    eq = [float(m[1]) for m in re.finditer(rf"(?<![A-Za-z0-9.])({_NUM})\s*(?:equiv|eq)(?![A-Za-z])", s)]
    eq += [float(m[1]) / 100 for m in re.finditer(rf"(?<![A-Za-z0-9.])({_NUM})\s*mol\s*%", s)]
    if eq:
        out["equiv"] = sum(eq)
    conc = [float(m[1]) for m in re.finditer(rf"(?<![A-Za-z0-9.])({_NUM})\s*(?:M(?![A-Za-z])|mol\s*/\s*L)", s)]
    if conc:
        out["conc_M"] = sum(conc)
    return out


def _first_number(text: str) -> float | None:
    m = re.search(rf"(?<![\d.])([-+]?{_NUM})", _norm(text))
    return float(m[1]) if m else None


def value_quantities(axis: str, content: str, solvents: tuple[str, ...] = ()) -> dict[str, float]:
    """Numbers parsed from one value, keyed by quantity name (see QUANTITIES)."""
    at = axis_type(axis)
    out: dict[str, float] = {}
    if axis == "reaction_temperature":
        rng = parse_temperature_range(content, solvents)
        if rng is not None:
            out["temperature"] = rng[1]
            out["_temperature_min"] = rng[0]
    elif axis == "reaction_time":
        v = parse_time_h(content)
        if v is not None:
            out["time"] = v
    elif axis == "light_condition":
        out.update({f"light.{k}": v for k, v in parse_light(content).items()})
    elif axis in ("Constant_Current", "Current_Density", "Constant_Quantity"):
        e = parse_electro(content)
        for k in ("current_mA", "current_density", "charge_F"):
            if k in e:
                out[f"electro.{k}"] = e[k]
    elif axis in ("Constant_Cell_Voltage", "Alternating_Constant_Forward_V"):
        e = parse_electro(content)
        if "volt" in e:
            out["electro.voltage_V"] = e["volt"]
    elif axis == "Constant_Potential":
        e = parse_electro(content)
        if "volt" in e:
            out["electro.potential_V"] = e["volt"]
    elif axis == "pressure":
        v = parse_pressure(content)
        if v is not None:
            out["pressure"] = v
    elif axis == "atmosphere":
        v = parse_pressure(content, balloon_is_1bar=True)
        if v is not None:
            out["_atm_pressure"] = v
    elif axis == "speed":
        if re.search(r"no stirring", content, re.I):
            out["other.speed"] = 0.0
        else:
            v = _first_number(content)
            if v is not None:
                out["other.speed"] = v
    elif axis == "PH":
        v = _first_number(content)
        if v is not None:
            out["other.pH"] = v
    elif at in AMOUNT_AXES:
        out.update({f"{at}.{k}": v for k, v in parse_amounts(content).items()})
    return out


def _log2r(eps: float):
    return lambda x, med: math.log2((max(x, 0) + eps) / (max(med, 0) + eps))


def _lin(scale: float):
    return lambda x, med: (x - med) / scale


# quantity -> (level transform, delta-vs-median transform)
QUANTITIES: dict[str, tuple[Callable[[float], float], Callable[[float, float], float]]] = {
    "temperature": (lambda x: x / 100, _lin(20.0)),
    "temperature_min": (lambda x: x / 100, _lin(20.0)),
    "time": (lambda x: math.log10(max(x, 0) + 1 / 60), _log2r(1 / 60)),
    "light.wavelength_nm": (lambda x: (x - 450) / 100, _lin(50.0)),
    "light.power_W": (lambda x: math.log10(max(x, 0) + 1), _log2r(1.0)),
    "light.intensity_pct": (lambda x: x / 100, _lin(50.0)),
    "electro.current_mA": (lambda x: math.log10(max(x, 0) + 1), _log2r(0.5)),
    "electro.current_density": (lambda x: math.log10(max(x, 0) + 0.1), _log2r(0.1)),
    "electro.charge_F": (lambda x: x / 4, _log2r(0.1)),
    "electro.voltage_V": (lambda x: x / 10, _lin(1.0)),
    "electro.potential_V": (lambda x: x, _lin(0.5)),
    "pressure": (lambda x: math.log10(max(x, 0) + 1), _log2r(0.1)),
    "other.speed": (lambda x: math.log10(max(x, 0) + 1), _log2r(1.0)),
    "other.pH": (lambda x: (x - 7) / 3, _lin(2.0)),
}
for _at in sorted(AMOUNT_AXES):
    QUANTITIES[f"{_at}.equiv"] = (lambda x: math.log10(max(x, 0) + 0.01), _log2r(0.01))
    QUANTITIES[f"{_at}.conc_M"] = (lambda x: math.log10(max(x, 0) + 0.001), _log2r(0.001))


def _solvent_names(item: Item, j: int) -> tuple[str, ...]:
    vals = item.options[j].get("solvents") or item.fixed.get("solvents") or item.constant.get("solvents") or []
    return tuple(normalize_content(c) for c, _ in vals)


def option_quantities(item: Item, j: int) -> dict[str, float]:
    """All numbers of option j (equivalents/concentrations are summed over components)."""
    out: dict[str, float] = {}
    solv = _solvent_names(item, j)
    for axis, vals in item.options[j].items():
        for content, _ in vals:
            for q, v in value_quantities(axis, content, solv).items():
                if q.endswith((".equiv", ".conc_M")):
                    out[q] = out.get(q, 0.0) + v
                else:
                    out.setdefault(q, v)
    atm = out.pop("_atm_pressure", None)
    if atm is not None and "pressure" not in out:
        out["pressure"] = atm
    return out


# --------------------------------------------------------------------------------------
# Value collection and LLM labelling
# --------------------------------------------------------------------------------------

def value_key(axis: str, content: str, smiles: str) -> str:
    """Stable 16-hex key of a raw (axis, content, SMILES) value."""
    blob = json.dumps([axis, content, smiles or ""], ensure_ascii=False)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def _iter_item_values(it: Item, include_fixed: bool = True, include_refs: bool = True):
    for o in it.options:
        for axis, vs in o.items():
            for c, s in vs:
                yield "option", axis, c, s
    if include_fixed:
        for d in (it.constant, it.fixed):
            for axis, vs in d.items():
                for c, s in vs:
                    yield "fixed", axis, c, s
    if include_refs:
        for ref in it.refs:
            for axis, vs in (ref.get("conditions") or {}).items():
                for c, s in rxnopt._vals(vs):
                    yield "ref", axis, c, s


def collect_values(items: Iterable[Item]) -> dict[str, dict]:
    """Unique (axis, content, SMILES) values in options, fixed/constant conditions and references.

    Each record: axis, content, smiles, n (occurrences), where (Counter), ctx (Counter of the
    item taxonomy energy/catalyst tags, used only as a hint for the labeller).
    """
    out: dict[str, dict] = {}
    for it in items:
        tags = list(it.tax.get("energy", [])) + list(it.tax.get("catalyst", []))
        for where, axis, c, s in _iter_item_values(it):
            k = value_key(axis, c, s)
            r = out.get(k)
            if r is None:
                r = out[k] = {"axis": axis, "content": c, "smiles": s or "", "n": 0,
                              "where": Counter(), "ctx": Counter()}
            r["n"] += 1
            r["where"][where] += 1
            r["ctx"].update(tags)
    return out


_LABELS: dict[str, dict] | None = None


def load_labels(path: Path = LABELS_PATH) -> dict[str, dict]:
    """value key -> {axis, content, smiles, labels, source, invalid, version} (cached in memory)."""
    global _LABELS
    if _LABELS is None:
        _LABELS = json.loads(path.read_text())["values"] if path.exists() else {}
    return _LABELS


def save_labels(labels: dict[str, dict], path: Path = LABELS_PATH) -> None:
    global _LABELS
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {"_meta": {"prompt_version": PROMPT_VERSION, "model": LABEL_MODEL, "n": len(labels),
                     "taxonomy": {f: spec.get("vocab", spec["kind"]) for f, spec in TAXONOMY.items()},
                     "updated": time.strftime("%Y-%m-%d %H:%M:%S")},
           "values": dict(sorted(labels.items()))}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    tmp.replace(path)
    _LABELS = labels
    _value_feats.cache_clear()


def _canon(x) -> str:
    return re.sub(r"[\s\-]+", "_", str(x).strip().translate(_DASHES)).lower()


_VOCAB_INDEX = {f: {_canon(v): v for v in spec["vocab"]} for f, spec in TAXONOMY.items() if "vocab" in spec}
_METAL_INDEX = {m.lower(): m for m in METALS}
_ELEMENTS = {Chem.GetPeriodicTable().GetElementSymbol(z).lower() for z in range(1, 119)}
# Near-miss labels the model sometimes uses, mapped before validation (keys are _canon() forms).
_SYNONYMS = {
    "roles": {"reagent": "reactant", "substrate": "reactant", "coupling_partner": "reactant",
              "hat_agent": "hydrogen_atom_transfer_agent", "hat_catalyst": "hydrogen_atom_transfer_agent",
              "lewis_acid": "acid", "bronsted_acid": "acid", "catalyst": "other"},
    "ligand_class": {"porphyrin": "other", "salen": "other", "pyridine": "other"},
}


def validate_labels(raw: dict) -> tuple[dict, list[str]]:
    """Coerce a raw LLM label dict to the closed taxonomy. Invalid labels -> 'other'.

    Returns (labels with every field present, list of 'field:value' strings that were invalid).
    """
    out: dict = {}
    bad: list[str] = []
    for f, spec in TAXONOMY.items():
        kind, default = spec["kind"], spec["default"]
        x = raw.get(f, default)
        if kind == "bool":
            out[f] = x is True or str(x).strip().lower() in ("true", "yes", "1")
        elif kind == "int":
            try:
                out[f] = min(max(int(float(x)), 1), 10)
            except (TypeError, ValueError):
                out[f] = default
                bad.append(f"{f}:{x}")
        elif kind == "metals":
            xs = x if isinstance(x, list) else ([] if x in (None, "", "none") else [x])
            vals = []
            for v in xs:
                m = _METAL_INDEX.get(str(v).strip().lower())
                if m is None:
                    bad.append(f"{f}:{v}")
                    if str(v).strip().lower() in _ELEMENTS:
                        continue  # a real non-metal element (B, Si, Sb, ...): drop it
                    m = "other"
                if m not in vals:
                    vals.append(m)
            out[f] = sorted(vals)
        elif kind == "multi":
            xs = x if isinstance(x, list) else ([] if x in (None, "") else [x])
            vals = []
            for v in xs:
                cv = _canon(v)
                m = _VOCAB_INDEX[f].get(_SYNONYMS.get(f, {}).get(cv, cv))
                if m is None:
                    bad.append(f"{f}:{v}")
                    m = "other"
                if m not in vals:
                    vals.append(m)
            out[f] = vals
        else:
            if isinstance(x, list):
                x = x[0] if x else default
            cx = _canon(x) if x is not None else None
            m = _VOCAB_INDEX[f].get(_SYNONYMS.get(f, {}).get(cx, cx)) if x is not None else default
            if m is None:
                bad.append(f"{f}:{x}")
                m = "other" if "other" in spec["vocab"] else default
            out[f] = m
    if not out["roles"]:
        out["roles"] = ["none_or_absent"] if out["is_absent"] else ["other"]
    return out, bad


def rule_labels(axis: str, content: str) -> dict:
    """Fallback labels used only if the LLM fails on a value: role from the axis, absence by rule."""
    role = {"solvent": "solvent", "ligand": "ligand", "light": "light", "atmosphere": "atmosphere_gas",
            "temperature": "energy", "time": "quantity", "electro.anode": "electrode",
            "electro.cathode": "electrode", "electro.electrolyte": "electrolyte"}.get(axis_type(axis), "other")
    absent = is_absent_text(content)
    return validate_labels({"roles": ["none_or_absent" if absent else role], "is_absent": absent})[0]


_FIELD_GUIDE = """\
- roles (list, always give at least one): solvent, base, acid, oxidant, reductant, reactant, metal_catalyst, photocatalyst, organocatalyst, ligand, additive, electrolyte, electrode, salt, hydrogen_atom_transfer_agent, radical_initiator, atmosphere_gas, light, energy, quantity, none_or_absent, other.
  A mixture gets the roles of all its components ("Pd(OAc)2 + XPhos" -> ["metal_catalyst","ligand"]). Temperatures, heating/cooling devices, current, voltage, charge, stirring/milling -> ["energy"]; times, flow rates, pH, pressures without a named gas -> ["quantity"]; light sources -> ["light"]; gases and atmospheres -> ["atmosphere_gas"]; electrodes -> ["electrode"]; cell types and electrolysis modes -> ["other"]. "reactant" = a stoichiometric coupling partner or reagent whose atoms end up in the product (aryl/alkyl halides, boronic acids/esters, B2pin2 in a borylation, silanes, amines, carbamates or alkenes as substrates, MeI, azides, sulfonyl chlorides, CO2 as C1 source, Grignard or organolithium nucleophiles; salts that deliver a group into the product such as KSCN, Bu4NSCN, NaN3, KCN, CF3SO2Na -> ["reactant","salt"]). An alcohol, amine, acid or other organic liquid in the reagents column is a reactant or additive, not a solvent, unless it is clearly the reaction medium. "additive" is only for auxiliary substances with none of the other roles (molecular sieves, drying agents, LiCl or other salt additives, phase-transfer agents, surfactants, small amounts of water); never use additive as a fallback - use other when unsure. A value in the catalysts column is a catalyst unless clearly not: an organic molecule there is an organocatalyst (or a photocatalyst when used under light). "reductant": Hantzsch ester, organic super electron donors (TDAE, DMAP-OED), hydrosilanes used as hydride sources, Zn/Mn/Mg powder, NaBH4, formate, ascorbate, sacrificial amines in photoredox. "hydrogen_atom_transfer_agent": quinuclidine, thiols/thiophenols or disulfides used catalytically under light, N-hydroxyphthalimide, decatungstate. Electrophilic halogen sources (NBS, NIS, NCS, NBP, DBDMH, I2) -> ["oxidant"] with oxidant_class "other".
- solvent_class [none]: polar_aprotic (DMF, DMA, NMP, DMSO, HMPA, DMPU, sulfolane, MeNO2), polar_protic (MeOH, EtOH, iPrOH, tBuOH, AcOH as solvent, glycols), ethereal (THF, 2-MeTHF, Et2O, 1,4-dioxane, DME, CPME, MTBE), aromatic (benzene, toluene, xylenes, PhCl, PhCF3, anisole), aliphatic (hexane, heptane, cyclohexane), chlorinated (DCM, DCE, CHCl3, CCl4), nitrile (MeCN, PhCN, EtCN, tBuCN), ester_or_ketone (EtOAc, acetone, MEK, dimethyl carbonate), fluorinated_alcohol (HFIP, TFE), aqueous (water, D2O, buffers, aqueous solutions), mixture (two or more solvents), neat (solvent-free), other. Only for values used as a solvent (also a solvent used as reagent, e.g. "H2O (5 equiv)" -> aqueous).
- base_class [none]: carbonate, bicarbonate, phosphate (K3PO4, K2HPO4), hydroxide, alkoxide (NaOMe, KOtBu), carboxylate (KOAc, NaOPiv, CsOAc), fluoride (CsF, KF, TBAF), tertiary_amine (Et3N, DIPEA, quinuclidine, DABCO, NMM; primary/secondary amines such as Et2NH, piperidine, morpholine are other), amidine_or_guanidine (DBU, DBN, TMG, BTMG, MTBD), pyridine_type (pyridine, 2,6-lutidine, collidine, DMAP), hydride_or_amide (NaH, LiHMDS, NaHMDS, KHMDS, LDA, NaNH2), organometallic (nBuLi, Grignards, Et2Zn), other. Only when the value acts as a base.
- base_pKaH_bin [na]: approximate aqueous pKa of the conjugate acid: "<5" (KOAc 4.8, CsF 3.2, pyridine 5.2 counts as 5-10), "5-10" (pyridine, 2,6-lutidine 6.7, collidine 7.4, NaHCO3 6.4, K2HPO4 7.2, DMAP 9.6, NMM 7.4), "10-15" (K2CO3/Cs2CO3/Na2CO3 10.3, Et3N 10.7, DIPEA 11, quinuclidine 11, K3PO4 12.3, DBU 13.5, TMG 13.6), "15-25" (NaOH/KOH 15.7, NaOMe 15.5, NaOEt 16, KOtBu 17-19), ">25" (LiHMDS/NaHMDS/KHMDS 26, LDA 36, NaH 35, nBuLi 50). Give it whenever base_class is not none.
- acid_class [none]: strong_bronsted (TfOH, H2SO4, HCl, HBr, HBF4, TsOH, MsOH, CSA, TFA, HNTf2), carboxylic_acid (AcOH, PivOH, BzOH, HCOOH, mono-protected amino acids used as acids), phosphoric_acid (chiral phosphoric acids such as TRIP, diphenyl phosphate), weak_bronsted (phenols, HFIP/TFE used as additives, NH4Cl and other ammonium salts, boric acid), lewis_acid_metal (Sc(OTf)3, Yb(OTf)3, Zn(OTf)2, ZnCl2, AlCl3, FeCl3, InBr3, Ti(OiPr)4, Cu(OTf)2 when used as a Lewis acid), lewis_acid_main_group (BF3·OEt2, B(C6F5)3, TMSOTf, TMSCl), other. Do not give acid_class to ordinary cross-coupling precatalysts such as Pd(OAc)2 or NiCl2.
- metals [[]]: element symbols of every metal atom in the value, including alkali/alkaline-earth counter-cations (Cs2CO3 -> ["Cs"], nBu4NPF6 -> [], [Ir(ppy)2(dtbbpy)]PF6 -> ["Ir"], Pt electrode -> ["Pt"], stainless steel -> ["Fe"]). Never list B, Si, P, Sb or As as metals.
- ligand_class [none]: the defined (non-labile) ligand type for ligands and for metal complexes that carry one: triaryl_phosphine (PPh3, P(o-tol)3, Pd(PPh3)4, also diaryl-alkyl PPh2Me, PPh2Cy), trialkyl_phosphine (PCy3, P(tBu)3, PMe3, also dialkyl-aryl PCy2Ph, PtBu2Ph), biaryl_monophosphine (XPhos, SPhos, RuPhos, BrettPhos, JohnPhos, DavePhos), bidentate_phosphine (dppf, dppe, dppp, Xantphos, DPEphos, BINAP, SEGPHOS, Josiphos, MeO-BIPHEP, DIFLUORPHOS), NHC (IPr, IMes, SIPr, NHC-Cu complexes, Grubbs II, Hoveyda-Grubbs II, PEPPSI-IPr), bipyridine_or_phenanthroline (bpy, dtbbpy, phen, neocuproine, bathophenanthroline, terpyridine, also Ir/Ru photocatalysts with these ligands), oxazoline_type (BOX, PyBOX, PyOX, PHOX, BiOX), diamine (TMEDA, DMEDA, DACH), amino_acid (MPAA ligands such as Ac-Gly-OH, Boc-Val-OH), phosphoramidite_or_phosphite, cyclopentadienyl (Cp*, e.g. [Cp*RhCl2]2), other (salen, porphyrin, pyridone, acac, sulfoxide, phosphine oxide ligands), none. Simple salts and precursors with labile ligands (Pd(OAc)2, Pd2(dba)3, Ni(cod)2, NiCl2·glyme, CuI, Co(acac)2) -> none. Cyclometalating 2-phenylpyridine (ppy) alone, e.g. Ir(ppy)3, -> other; a complex that also carries bpy/dtbbpy/phen -> bipyridine_or_phenanthroline.
- photocatalyst_class [none]: only when the value is the light absorber in a photochemical reaction (use ctx): iridium, ruthenium, acridinium (Mes-Acr+, Fukuzumi), cyanoarene_carbazole (4CzIPN, 3DPAFIPN, 4DPAIPN, 5CzBN), xanthene_dye (eosin Y, rose bengal, fluorescein, rhodamine), other_organic (thioxanthone, benzophenone, anthraquinone, phenothiazine, phenoxazine, perylene diimide, Michler's ketone, DCA, methylene blue, riboflavin), other_metal (Cu, Ni, Fe, Ce, Co, U photocatalysts, LMCT salts), semiconductor (TiO2, CdS, g-C3N4, MOFs, COFs, perovskites), other.
- oxidant_class [none]: peroxide (TBHP, DTBP, H2O2, BPO, DCP, CHP, mCPBA), persulfate (K2S2O8, Na2S2O8, (NH4)2S2O8, Oxone), hypervalent_iodine (PIDA, PIFA, DMP, IBX, Koser's reagent), N_F_reagent (Selectfluor, NFSI), quinone (DDQ, chloranil, benzoquinone), metal_oxidant (Ag(I) salts and Ag2O, Cu(II) salts used stoichiometrically, Mn(OAc)3, CAN, Fe(III) salts, MnO2, KMnO4), oxygen (O2, air), other (NBS, NIS, I2, TEMPO+ salts, nitro arenes, DMSO as oxidant). Only when the value acts as an oxidant.
- anion [none]: the main anion or anionic ligand of an ionic salt or metal compound (covalent organic molecules such as 2-chloropyridine, aryl halides, NBS or TsCl have none; organotrifluoroborates RBF3K and other complex organic anions -> other): fluoride, chloride, bromide, iodide, carboxylate (acetate, pivalate, trifluoroacetate, benzoate), triflate, triflimide, sulfonate (tosylate, mesylate), tetrafluoroborate, hexafluorophosphate, hexafluoroantimonate, perchlorate, nitrate, sulfate (also hydrogen sulfate, persulfate), carbonate (also bicarbonate), phosphate, hydroxide, alkoxide, acetylacetonate, oxide, hydride, amide, cyanide, other.
- electrode_material [none]: for electrodes only: graphite (graphite rod/plate, "C", carbon rod), carbon_felt (graphite felt, carbon felt, carbon cloth, carbon fibre), RVC, glassy_carbon, BDD, Pt, Ni (incl. Ni foam), Zn, Mg, Fe, stainless_steel, Cu, Pb, Sn, Al, Ag, Ti, other.
- light_band [none]: for light sources: uv (<380 nm, UV lamps), violet (380-424 nm, purple LEDs), blue (425-495 nm, so 427 nm is blue), green (495-590 nm, incl. yellow), red (>=590 nm incl. NIR), white (white LEDs, CFL, sunlight, xenon lamp, broadband). Use the stated wavelength when it conflicts with the colour word.
- gas [none]: for atmospheres or gas reagents: N2, Ar, inert (inert gas/glovebox/degassed without naming the gas), air, O2, H2, CO, CO2, other (other gases, vacuum, sealed tube without a named gas).
- is_absent [false]: true when the value states that the component is omitted ("none", "w/o", "no catalyst", "-", "N/A", "dark", "no light", "no current", "0 equiv").
- is_chiral [false]: true for an enantioenriched chiral catalyst, ligand or additive ((R)/(S) labels or a chiral scaffold such as BINAP, TRIP, chiral BOX).
- n_components [1]: number of distinct substances in the value ("THF/H2O" -> 2, "Pd(OAc)2 + XPhos" -> 2; a salt or complex counts as 1)."""

_FEWSHOT_IN = [
    {"i": 0, "axis": "reagents", "name": "Cs2CO3 (2.0 equiv)", "smiles": "O=C([O-])[O-].[Cs+].[Cs+]", "ctx": "THERMAL_HEATING; TRANSITION_METAL_CATALYSIS"},
    {"i": 1, "axis": "solvents", "name": "DMSO", "smiles": "CS(C)=O"},
    {"i": 2, "axis": "ligand", "name": "XPhos"},
    {"i": 3, "axis": "catalysts", "name": "4CzIPN", "ctx": "PHOTOCHEMICAL; NO_CATALYST"},
    {"i": 4, "axis": "solvents", "name": "DCE/HFIP (4:1)"},
    {"i": 5, "axis": "catalysts", "name": "Pd(OAc)2 + XPhos"},
    {"i": 6, "axis": "catalysts", "name": "none"},
    {"i": 7, "axis": "light_condition", "name": "30 W blue LEDs (455 nm)"},
    {"i": 8, "axis": "atmosphere", "name": "N2 balloon"},
    {"i": 9, "axis": "Anode(+)", "name": "graphite felt (GF)"},
    {"i": 10, "axis": "Electrolyte", "name": "nBu4NPF6 (0.1 M)"},
    {"i": 11, "axis": "reagents", "name": "Selectfluor"},
    {"i": 12, "axis": "catalysts", "name": "[Ir(dF(CF3)ppy)2(dtbbpy)]PF6", "ctx": "PHOTOCHEMICAL; TRANSITION_METAL_CATALYSIS"},
    {"i": 13, "axis": "reagents", "name": "quinuclidine", "smiles": "C1CN2CCC1CC2", "ctx": "PHOTOCHEMICAL; ORGANOCATALYSIS"},
    {"i": 14, "axis": "reagents", "name": "AgOAc", "smiles": "CC(=O)[O-].[Ag+]", "ctx": "THERMAL_HEATING; TRANSITION_METAL_CATALYSIS"},
    {"i": 15, "axis": "reagents", "name": "KOtBu", "smiles": "CC(C)(C)[O-].[K+]"},
    {"i": 16, "axis": "catalysts", "name": "(R)-TRIP", "ctx": "AMBIENT_OR_NOT_EXPLICIT; BRONSTED_ACID_CATALYSIS"},
    {"i": 17, "axis": "catalysts", "name": "Sc(OTf)3", "ctx": "THERMAL_HEATING; LEWIS_ACID_CATALYSIS"},
    {"i": 18, "axis": "reagents", "name": "DIPEA", "smiles": "CCN(C(C)C)C(C)C", "ctx": "PHOTOCHEMICAL; TRANSITION_METAL_CATALYSIS"},
    {"i": 19, "axis": "reagents", "name": "Hantzsch ester"},
    {"i": 20, "axis": "reagents", "name": "4Å MS"},
    {"i": 21, "axis": "reaction_temperature", "name": "0 °C to rt"},
    {"i": 22, "axis": "reaction_time", "name": "12 h"},
    {"i": 23, "axis": "light_condition", "name": "dark (no light)"},
    {"i": 24, "axis": "Cathode(-)", "name": "Pt plate"},
    {"i": 25, "axis": "reagents", "name": "TFA", "smiles": "O=C(O)C(F)(F)F"},
    {"i": 26, "axis": "reagents", "name": "4-iodoanisole (1.5 equiv)", "smiles": "COc1ccc(I)cc1"},
    {"i": 27, "axis": "reagents", "name": "TDAE", "ctx": "THERMAL_HEATING; TRANSITION_METAL_CATALYSIS"},
    {"i": 28, "axis": "ligand", "name": "PCy2Ph"},
    {"i": 29, "axis": "catalysts", "name": "DABCO", "smiles": "C1CN2CCN1CC2", "ctx": "AMBIENT_OR_NOT_EXPLICIT; ORGANOCATALYSIS"},
    {"i": 30, "axis": "reagents", "name": "LiCl"},
    {"i": 31, "axis": "reagents", "name": "PhSH", "smiles": "Sc1ccccc1", "ctx": "PHOTOCHEMICAL; ORGANOCATALYSIS"},
]
_FEWSHOT_OUT = {"labels": [
    {"i": 0, "roles": ["base"], "base_class": "carbonate", "base_pKaH_bin": "10-15", "metals": ["Cs"], "anion": "carbonate"},
    {"i": 1, "roles": ["solvent"], "solvent_class": "polar_aprotic"},
    {"i": 2, "roles": ["ligand"], "ligand_class": "biaryl_monophosphine"},
    {"i": 3, "roles": ["photocatalyst"], "photocatalyst_class": "cyanoarene_carbazole"},
    {"i": 4, "roles": ["solvent"], "solvent_class": "mixture", "n_components": 2},
    {"i": 5, "roles": ["metal_catalyst", "ligand"], "metals": ["Pd"], "ligand_class": "biaryl_monophosphine", "anion": "carboxylate", "n_components": 2},
    {"i": 6, "roles": ["none_or_absent"], "is_absent": True},
    {"i": 7, "roles": ["light"], "light_band": "blue"},
    {"i": 8, "roles": ["atmosphere_gas"], "gas": "N2"},
    {"i": 9, "roles": ["electrode"], "electrode_material": "carbon_felt"},
    {"i": 10, "roles": ["electrolyte", "salt"], "anion": "hexafluorophosphate"},
    {"i": 11, "roles": ["oxidant"], "oxidant_class": "N_F_reagent", "anion": "tetrafluoroborate"},
    {"i": 12, "roles": ["photocatalyst"], "photocatalyst_class": "iridium", "metals": ["Ir"], "ligand_class": "bipyridine_or_phenanthroline", "anion": "hexafluorophosphate"},
    {"i": 13, "roles": ["hydrogen_atom_transfer_agent", "base"], "base_class": "tertiary_amine", "base_pKaH_bin": "10-15"},
    {"i": 14, "roles": ["oxidant"], "oxidant_class": "metal_oxidant", "metals": ["Ag"], "anion": "carboxylate"},
    {"i": 15, "roles": ["base"], "base_class": "alkoxide", "base_pKaH_bin": "15-25", "metals": ["K"], "anion": "alkoxide"},
    {"i": 16, "roles": ["organocatalyst", "acid"], "acid_class": "phosphoric_acid", "is_chiral": True},
    {"i": 17, "roles": ["metal_catalyst", "acid"], "acid_class": "lewis_acid_metal", "metals": ["Sc"], "anion": "triflate"},
    {"i": 18, "roles": ["base", "reductant"], "base_class": "tertiary_amine", "base_pKaH_bin": "10-15"},
    {"i": 19, "roles": ["reductant"]},
    {"i": 20, "roles": ["additive"]},
    {"i": 21, "roles": ["energy"]},
    {"i": 22, "roles": ["quantity"]},
    {"i": 23, "roles": ["none_or_absent"], "light_band": "none", "is_absent": True},
    {"i": 24, "roles": ["electrode"], "electrode_material": "Pt", "metals": ["Pt"]},
    {"i": 25, "roles": ["acid"], "acid_class": "strong_bronsted"},
    {"i": 26, "roles": ["reactant"]},
    {"i": 27, "roles": ["reductant"]},
    {"i": 28, "roles": ["ligand"], "ligand_class": "trialkyl_phosphine"},
    {"i": 29, "roles": ["organocatalyst", "base"], "base_class": "tertiary_amine", "base_pKaH_bin": "5-10"},
    {"i": 30, "roles": ["additive", "salt"], "metals": ["Li"], "anion": "chloride"},
    {"i": 31, "roles": ["hydrogen_atom_transfer_agent"]},
]}

_SYSTEM = ("You are an expert synthetic organic chemist who annotates reaction-condition entries "
           "extracted from papers. You answer with strict JSON only.")


def _label_messages(rows: list[dict]) -> list[dict]:
    user = (
        "Label each reaction-condition value with a fixed chemistry taxonomy.\n"
        "Each value has: i (index), axis (the table column it came from), name (as written in the paper; "
        "may include amounts), optional smiles (may be truncated or occasionally wrong; trust the name when "
        "they conflict) and optional ctx (reaction classes where it was used; a hint only).\n\n"
        "Fields. Use only the listed labels. Omit a field when it has its default value, shown in brackets. "
        "If an abbreviation is unknown (e.g. 'L1', 'PC-2', 'cat. A'), use smiles, axis and ctx; if still "
        "unclear give the role implied by the axis and leave the class fields out. Do not invent metals "
        "that are not in the name or SMILES.\n"
        f"{_FIELD_GUIDE}\n\n"
        "Example input:\n" + json.dumps(_FEWSHOT_IN, ensure_ascii=False) + "\n"
        "Example output:\n" + json.dumps(_FEWSHOT_OUT, ensure_ascii=False) + "\n\n"
        "Now label these values. Return a JSON object {\"labels\": [...]} with exactly one entry per input "
        "value, in input order, each with its \"i\".\n" + json.dumps(rows, ensure_ascii=False)
    )
    return [{"role": "system", "content": _SYSTEM}, {"role": "user", "content": user}]


def _ctx_hint(ctx: Counter) -> str:
    if not ctx:
        return ""
    energy = [t for t, _ in ctx.most_common() if t in
              ("THERMAL_HEATING", "PHOTOCHEMICAL", "ELECTROCHEMICAL", "MECHANOCHEMICAL", "AMBIENT_OR_NOT_EXPLICIT")][:2]
    cat = [t for t, _ in ctx.most_common() if t.endswith(("CATALYSIS", "CATALYST"))][:2]
    return "; ".join(x for x in ("/".join(energy), "/".join(cat)) if x)


def _row(i: int, rec: dict) -> dict:
    r = {"i": i, "axis": rec["axis"], "name": rec["content"]}
    if rec["smiles"]:
        s = rec["smiles"]
        r["smiles"] = s if len(s) <= 160 else s[:160] + "..."
    hint = _ctx_hint(rec["ctx"])
    if hint:
        r["ctx"] = hint
    return r


def _parse_reply(text: str, n: int) -> dict[int, dict]:
    from .llm import extract_json
    obj = extract_json(text)
    if obj is None:
        try:
            obj = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return {}
    lst = obj.get("labels") if isinstance(obj, dict) else obj
    out = {}
    for pos, e in enumerate(lst or []):
        if not isinstance(e, dict):
            continue
        i = e.get("i", pos)
        if isinstance(i, int) and 0 <= i < n:
            out[i] = e
    return out


def label_values(items: Iterable[Item] | None = None, *, model: str = LABEL_MODEL, batch_size: int = 25,
                 verbose: bool = True) -> dict[str, dict]:
    """Label every unseen value with deepseek-flash and persist to cache/reagent_labels.json.

    Values already labelled with the current PROMPT_VERSION are skipped, so re-running costs
    nothing. Missing or unparseable replies are retried in smaller batches (new seeds); values
    that still fail get rule-based fallback labels (source='rule').
    """
    if items is None:
        items = rxnopt.load(BUILD_SUBSETS)
    vals = collect_values(items)
    labels = dict(load_labels())
    todo = sorted((k for k in vals if labels.get(k, {}).get("version") != PROMPT_VERSION),
                  key=lambda k: (vals[k]["axis"], vals[k]["content"].lower(), vals[k]["smiles"]))
    if verbose:
        print(f"[labels] {len(vals)} values, {len(vals) - len(todo)} cached, {len(todo)} to label", flush=True)
    if not todo:
        return labels
    from .llm import LLM
    llm = LLM()
    for rnd, bs in enumerate((batch_size, 8, 2)):
        if not todo:
            break
        batches = [todo[i:i + bs] for i in range(0, len(todo), bs)]
        jobs = [{"messages": _label_messages([_row(i, vals[k]) for i, k in enumerate(b)]), "tag": LABEL_TAG,
                 "temperature": 0.0, "json_mode": True, "max_tokens": 8000, "seed": rnd} for b in batches]
        res = llm.batch(model, jobs, progress=(lambda d, n: print(f"[labels] round {rnd}: {d}/{n}", flush=True))
                        if verbose else None)
        missing = []
        for b, r in zip(batches, res):
            parsed = _parse_reply(r.text, len(b)) if not r.error else {}
            for i, k in enumerate(b):
                if i not in parsed:
                    missing.append(k)
                    continue
                lab, bad = validate_labels(parsed[i])
                rec = vals[k]
                labels[k] = {"axis": rec["axis"], "content": rec["content"], "smiles": rec["smiles"],
                             "labels": lab, "source": "llm", "invalid": bad, "version": PROMPT_VERSION}
        save_labels(labels)
        if verbose:
            print(f"[labels] round {rnd}: {len(todo) - len(missing)} labelled, {len(missing)} missing", flush=True)
        todo = missing
    for k in todo:
        rec = vals[k]
        labels[k] = {"axis": rec["axis"], "content": rec["content"], "smiles": rec["smiles"],
                     "labels": rule_labels(rec["axis"], rec["content"]), "source": "rule", "invalid": [],
                     "version": PROMPT_VERSION}
    save_labels(labels)
    return labels


# --------------------------------------------------------------------------------------
# Feature functions
# --------------------------------------------------------------------------------------

_SKIP_CLS = {"is_absent", "n_components"}


@lru_cache(maxsize=None)
def _value_feats(axis: str, content: str, smiles: str) -> dict:
    """Option-independent features of one value: identity, class keys, RDKit keys, absence."""
    at = axis_type(axis)
    entry = load_labels().get(value_key(axis, content, smiles))
    lab = entry["labels"] if entry else None
    absent = is_absent_text(content) or bool(lab and lab["is_absent"])
    cls: list[str] = []
    if lab:
        for f, spec in TAXONOMY.items():
            if f in _SKIP_CLS:
                continue
            v = lab[f]
            if spec["kind"] in ("multi", "metals"):
                cls += [f"cls|{at}|{f}={x}" for x in v]
            elif spec["kind"] == "bool":
                if v:
                    cls.append(f"cls|{at}|{f}")
            elif v != spec["default"]:
                cls.append(f"cls|{at}|{f}={v}")
    rd: list[str] = []
    info = smiles_info(smiles)
    if info:
        rd += [f"rd|{at}|metal={m}" for m in info["metals"]]
        rd += [f"rd|{at}|{k}" for k in info if k.startswith("contains_") and info[k]]
        if info["is_salt"]:
            rd.append(f"rd|{at}|is_salt")
        rd.append(f"rd|{at}|heavy_atoms={info['heavy_bin']}")
        for k in ("aromatic_heterocycle", "N_heterocycle"):
            if info.get(k):
                rd.append(f"rd|{at}|{k}")
    return {"at": at, "id": f"id|{at}|{identity_key(axis, content, smiles)}", "cls": tuple(cls), "rd": tuple(rd),
            "absent": absent, "n_comp": lab["n_components"] if lab else 1, "labelled": entry is not None}


def _axis_constant(item: Item, axis: str) -> bool:
    first = item.options[0].get(axis)
    return all(o.get(axis) == first for o in item.options)


_QSTATS: dict[tuple[str, str], list[dict[str, float]]] = {}


def _num_features(item: Item) -> list[dict[str, float]]:
    """Per-option `num|` features of an item (cached by (subset, id))."""
    key = (item.subset, item.id)
    if key in _QSTATS:
        return _QSTATS[key]
    qs = [option_quantities(item, j) for j in range(item.n)]
    multi_stage = any(d.get("_temperature_min", d.get("temperature")) != d.get("temperature") for d in qs)
    for d in qs:
        tmin = d.pop("_temperature_min", None)
        if multi_stage and tmin is not None:
            d["temperature_min"] = tmin
    out: list[dict[str, float]] = [dict() for _ in range(item.n)]
    for q in sorted({q for d in qs for q in d}):
        level_fn, delta_fn = QUANTITIES.get(q, (lambda x: x, _lin(1.0)))
        xs = [d[q] for d in qs if q in d]
        mu, sd, med = statistics.fmean(xs), statistics.pstdev(xs), statistics.median(xs)
        for j, d in enumerate(qs):
            if q not in d:
                continue
            x = d[q]
            out[j][f"num|{q}|level"] = float(level_fn(x))
            if sd > 1e-12:
                out[j][f"num|{q}|z"] = (x - mu) / sd
                out[j][f"num|{q}|delta_vs_median"] = float(delta_fn(x, med))
    for d in out:
        for k in [k for k, v in d.items() if v == 0.0]:
            del d[k]
    _QSTATS[key] = out
    return out


def chem_features(item: Item, j: int, groups: Iterable[str] = GROUPS,
                  drop_constant_axes: bool = False) -> dict[str, float]:
    """Sparse chemistry features of option j (only the axes present in the option).

    groups: any of 'id', 'cls', 'rd', 'num', 'absent', 'n_components'.
    drop_constant_axes: skip axes whose value list is identical in every option of the item
    (in the 'all' subsets options repeat axes that do not vary within this question).
    Class labels come from cache/reagent_labels.json; unlabelled values just lack `cls|` keys.
    """
    groups = set(groups)
    feats: dict[str, float] = {}
    ncomp: Counter = Counter()
    for axis, vals in item.options[j].items():
        if drop_constant_axes and _axis_constant(item, axis):
            continue
        at = axis_type(axis)
        if not vals:
            if at in ABSENT_ON_EMPTY:
                if "id" in groups:
                    feats[f"id|{at}|<empty>"] = 1.0
                if "absent" in groups:
                    feats[f"absent|{at}"] = 1.0
            continue
        vfs = [_value_feats(axis, c, s) for c, s in vals]
        present = [v for v in vfs if not v["absent"]]
        if "id" in groups:
            for v in vfs:
                feats[v["id"]] = 1.0
        if not present and "absent" in groups:
            feats[f"absent|{at}"] = 1.0
        for v in present:
            if "cls" in groups:
                feats.update(dict.fromkeys(v["cls"], 1.0))
            if "rd" in groups:
                feats.update(dict.fromkeys(v["rd"], 1.0))
            if at in AMOUNT_AXES:
                ncomp[at] += v["n_comp"]
    if "n_components" in groups:
        for at, n in ncomp.items():
            if n > 1:
                feats[f"n_components|{at}"] = float(n)
    if "num" in groups:
        num = _num_features(item)[j]
        if drop_constant_axes:
            solv = _solvent_names(item, j)
            keep = {q for axis, vals in item.options[j].items() if not _axis_constant(item, axis)
                    for c, _ in vals for q in value_quantities(axis, c, solv)}
            keep |= {"temperature_min"} if "_temperature_min" in keep else set()
            keep |= {"pressure"} if "_atm_pressure" in keep else set()
            num = {k: v for k, v in num.items() if k.split("|")[1] in keep}
        feats.update(num)
    return feats


def identity_only_features(item: Item, j: int, drop_constant_axes: bool = False) -> dict[str, float]:
    """Only the `id|` keys of chem_features (identity baseline, no chemistry semantics)."""
    return chem_features(item, j, groups=("id",), drop_constant_axes=drop_constant_axes)


def context_features(item: Item) -> dict[str, str]:
    """Scope labels for the hierarchy: primary transformation, energy, catalyst class, family."""
    tax = item.tax or {}
    energy = (tax.get("energy") or ["NA"])[0]
    catalyst = (tax.get("catalyst") or ["NA"])[0]
    return {"primary": tax.get("primary") or "NA", "energy": energy, "catalyst": catalyst,
            "family": f"{energy}|{catalyst}"}


def render_option_text(item: Item, j: int, drop_constant_axes: bool = False) -> str:
    """Lowercased 'axis: content + content ; ...' text of option j (no SMILES)."""
    parts = []
    for axis, vals in item.options[j].items():
        if drop_constant_axes and _axis_constant(item, axis):
            continue
        parts.append(f"{axis}: " + (" + ".join(c for c, _ in vals) if vals else "none"))
    return _norm(" ; ".join(parts)).lower()


_TOKEN_RE = re.compile(r"[^\W_]+")


def text_features(item: Item, j: int, dim: int = 1024, drop_constant_axes: bool = False) -> dict[str, float]:
    """Hashed word uni+bi-grams of the rendered option text, L2-normalised (`txt|<bucket>` keys).

    Uses murmurhash3_32 (seed 0) modulo `dim`, so it is stateless and deterministic.
    """
    toks = _TOKEN_RE.findall(render_option_text(item, j, drop_constant_axes))
    grams = toks + [f"{a} {b}" for a, b in zip(toks, toks[1:])]
    counts = Counter(murmurhash3_32(g, seed=0, positive=True) % dim for g in grams)
    norm = math.sqrt(sum(v * v for v in counts.values())) or 1.0
    return {f"txt|{k}": v / norm for k, v in sorted(counts.items())}


@lru_cache(maxsize=200_000)
def _rand_vec(key: str, dim: int, seed: int) -> np.ndarray:
    h = int(hashlib.sha1(f"{seed}|{key}".encode()).hexdigest()[:16], 16)
    return np.random.default_rng(h).standard_normal(dim) / math.sqrt(dim)


def random_features(item: Item, j: int, dim: int, seed: int = 0,
                    drop_constant_axes: bool = False) -> dict[str, float]:
    """Sum of fixed random Gaussian vectors, one per `id|` key of the option (`rnd|<i>` keys).

    The same reagent on the same axis family always maps to the same vector, so the control
    keeps identity sharing across papers but removes all chemistry semantics.
    """
    ids = identity_only_features(item, j, drop_constant_axes)
    if not ids:
        return {}
    v = np.sum([_rand_vec(k, dim, seed) for k in sorted(ids)], axis=0)
    return {f"rnd|{i}": float(x) for i, x in enumerate(v)}


def feature_vocabulary(items: Iterable[Item], fn: Callable[..., dict] = chem_features, **kw) -> list[str]:
    """Sorted union of the feature keys `fn(item, j, **kw)` produces over all options."""
    keys: set[str] = set()
    for it in items:
        for j in range(it.n):
            keys.update(fn(it, j, **kw))
    return sorted(keys)


def feature_group(key: str) -> str:
    """'id', 'cls', 'rd', 'num', 'absent', 'n_components', 'txt' or 'rnd'."""
    return key.split("|", 1)[0]


def identity_display_names(items: Iterable[Item]) -> dict[str, str]:
    """`id|...` feature key -> the most frequent raw name behind it (for reading fitted weights)."""
    names: dict[str, Counter] = defaultdict(Counter)
    for it in items:
        for _, axis, c, s in _iter_item_values(it, include_fixed=False, include_refs=False):
            names[f"id|{axis_type(axis)}|{identity_key(axis, c, s)}"][c] += 1
    return {k: cnt.most_common(1)[0][0] for k, cnt in names.items()}


# --------------------------------------------------------------------------------------
# Report / CLI
# --------------------------------------------------------------------------------------

# Manual check of random labels on the substance columns (reagents, catalysts, ligand,
# solvents, Electrolyte, electrodes), judged by hand against the taxonomy definitions.
SPOT_CHECK = """\
| prompt | sample (`--sample 30 --seed S --axes ...`) | clear errors | notes |
|---|---|---|---|
| v1 | seed 11 | 5/30 (17%) | Et3SiPh, EtNHBoc -> additive (reactants); MeSMe in catalysts -> additive; PPh2Me -> ligand_class other; DMAP-OED (electron donor) -> additive |
| v2 | seed 23 (fresh) | 3/30 (10%) | neopentyl alcohol (reagent) -> solvent; Et2NH -> tertiary_amine; BnBF3K -> anion fluoride; Bu4NSCN ambiguous |
| v2 | seed 11 (re-check) | 1/30 | Grubbs II lost NHC; the five v1 errors fixed or defensible |
| v3 (used) | seed 37 (fresh) | 1/30 (3%) | PhSMe (organocatalyst) given a spurious ligand_class=other; all v1/v2 errors above fixed |

v2 added the `reactant` role and stricter `additive`; v3 added amine-class, reagent-column, RBF3K and
Grubbs/PEPPSI guidance. Few-shot examples were not taken from the samples, but two sampled values
coincide with them (PhSH in seed 23, Xphos in seed 37); both were labelled correctly."""

NUMERIC_AXES = ["reaction_temperature", "reaction_time", "light_condition", "Constant_Current", "Current_Density",
                "Constant_Quantity", "Constant_Cell_Voltage", "Constant_Potential", "pressure", "atmosphere",
                "speed", "PH"]


def _fmt_labels(lab: dict) -> str:
    parts = []
    for f, spec in TAXONOMY.items():
        v = lab[f]
        if v == spec["default"]:
            continue
        parts.append(f"{f}={','.join(v) if isinstance(v, list) else v}")
    return "; ".join(parts)


def _labelling_cost() -> tuple[int, float, int, int]:
    import sqlite3
    from .llm import CACHE_DB
    if not CACHE_DB.exists():
        return 0, 0.0, 0, 0
    db = sqlite3.connect(CACHE_DB)
    row = db.execute("SELECT COUNT(*), COALESCE(SUM(cost),0), COALESCE(SUM(json_extract(usage,'$.prompt_tokens')),0),"
                     " COALESCE(SUM(json_extract(usage,'$.completion_tokens')),0) FROM calls WHERE tag LIKE"
                     " 'features.label.%'").fetchone()
    db.close()
    return row


def build_report(items: list[Item], seed: int = 0) -> str:
    """Coverage statistics of labels, SMILES parsing, numeric parsing and per-option features."""
    labels = load_labels()
    vals = collect_values(items)
    L: list[str] = ["# Option feature build report", "",
                    f"Generated {time.strftime('%Y-%m-%d %H:%M')} by `python -m chemharness.features --build`. "
                    f"Subsets: {', '.join(BUILD_SUBSETS)} ({len(items)} items, "
                    f"{sum(it.n for it in items)} options). Labeller: {LABEL_MODEL}, prompt {PROMPT_VERSION}.", ""]

    # values and labels
    src = Counter(labels[k]["source"] if k in labels else "missing" for k in vals)
    where = Counter()
    for r in vals.values():
        for w in r["where"]:
            where[w] += 1
    L += ["## Values", "",
          f"- unique (axis, content, SMILES) values: **{len(vals)}** (in options {where['option']}, "
          f"in fixed/constant conditions {where['fixed']}, in reference entries {where['ref']}; overlapping)",
          f"- label source: " + ", ".join(f"{k} {v}" for k, v in src.most_common()), ""]
    n_inv = Counter(b.split(":")[0] for k in vals if k in labels for b in labels[k]["invalid"])
    if n_inv:
        L += ["- out-of-vocabulary LLM labels (mapped to 'other'; non-metal element symbols in `metals`, "
              "e.g. Sb of SbF6, dropped), by field: " + ", ".join(f"{k} {v}" for k, v in n_inv.most_common()), ""]

    # SMILES
    with_s = [r for r in vals.values() if r["smiles"]]
    infos = [smiles_info(r["smiles"]) for r in with_s]
    n_ok = sum(1 for i in infos if i and i["sanitized"])
    n_part = sum(1 for i in infos if i and not i["sanitized"])
    n_ik = sum(1 for i in infos if i and i["inchikey"])
    ids = {identity_key(r["axis"], r["content"], r["smiles"]) for r in vals.values()}
    L += ["## SMILES and identity", "",
          f"- values with a SMILES: {len(with_s)} / {len(vals)} ({100 * len(with_s) / len(vals):.1f}%)",
          f"- parsed and sanitised by RDKit: {n_ok} ({100 * n_ok / max(len(with_s), 1):.1f}% of those with SMILES); "
          f"parsed without sanitisation: {n_part}; unparseable: {len(with_s) - n_ok - n_part}",
          f"- InChIKey available: {n_ik} ({100 * n_ik / len(vals):.1f}% of all values); other values use the "
          f"normalised name",
          f"- distinct identities (ignoring axis): {len(ids)} for {len(vals)} raw values", ""]

    # label distributions (substance and condition values, each value counted once)
    L += ["## Label distribution per field", "",
          "Counts over unique values (a value with several roles counts once per role). Default labels omitted.", ""]
    for f, spec in TAXONOMY.items():
        c: Counter = Counter()
        for k in vals:
            if k not in labels:
                continue
            v = labels[k]["labels"][f]
            if isinstance(v, list):
                c.update(v)
            elif v != spec["default"]:
                c[str(v)] += 1
        tot = sum(c.values())
        L.append(f"- **{f}** ({tot}): " + ", ".join(f"{k} {n}" for k, n in c.most_common(25)))
    L.append("")

    # numeric parsing
    L += ["## Numeric parsing", "",
          "Per raw axis: share of unique non-absent values (and of option occurrences) that yield a number.", "",
          "| axis | quantity | unique parsed | occurrences parsed |", "|---|---|---|---|"]
    occ: dict[str, Counter] = defaultdict(Counter)
    for it in items:
        for o in it.options:
            for axis, vs in o.items():
                if axis in NUMERIC_AXES or axis_type(axis) in AMOUNT_AXES:
                    for c, _ in vs:
                        if is_absent_text(c):
                            continue
                        occ[axis]["n"] += 1
                        occ[axis]["ok"] += bool(value_quantities(axis, c))
    for axis in NUMERIC_AXES + ["reagents", "catalysts", "ligand", "solvents", "Electrolyte"]:
        rs = [r for r in vals.values() if r["axis"] == axis and not is_absent_text(r["content"])]
        if not rs:
            continue
        ok = sum(1 for r in rs if value_quantities(axis, r["content"]))
        qn = sorted({q.replace("_atm_pressure", "pressure (gas)").lstrip("_")
                     for r in rs for q in value_quantities(axis, r["content"])})
        L.append(f"| {axis} | {', '.join(qn)} | {ok}/{len(rs)} ({100 * ok / len(rs):.0f}%) | "
                 f"{occ[axis]['ok']}/{occ[axis]['n']} ({100 * occ[axis]['ok'] / max(occ[axis]['n'], 1):.0f}%) |")
    unparsed = sorted({r["content"] for r in vals.values() if r["axis"] in ("reaction_temperature", "reaction_time",
                       "light_condition") and not is_absent_text(r["content"]) and not value_quantities(r["axis"], r["content"])})
    L += ["", "Atmosphere and the substance columns (reagents etc.) only yield a number when the value states a "
          "pressure or an amount, so a low share is expected there. Multi-stage temperatures use the maximum; "
          "`temperature_min` is added in items where the minimum differs between options.", "",
          "Unparsed temperature/time/light values: " + " | ".join(unparsed[:40]), ""]

    # per-option features
    t0 = time.time()
    _QSTATS.clear()
    per_group: dict[str, list[int]] = defaultdict(list)
    keys_by_group: dict[str, set] = defaultdict(set)
    n_opt = 0
    for it in items:
        for j in range(it.n):
            f = chem_features(it, j)
            n_opt += 1
            g = Counter(feature_group(k) for k in f)
            for grp in GROUPS:
                per_group[grp].append(g.get(grp, 0))
            for k in f:
                keys_by_group[feature_group(k)].add(k)
    t_feat = time.time() - t0
    tot_keys = sum(len(v) for v in keys_by_group.values())
    avg_total = sum(sum(per_group[g][i] for g in GROUPS) for i in range(n_opt)) / max(n_opt, 1)
    L += ["## Per-option chemistry features", "",
          f"- options: {n_opt}; chem_features for all of them: {t_feat:.1f} s (labels already cached)",
          f"- average features per option: **{avg_total:.1f}**",
          f"- distinct feature keys: **{tot_keys}** (use this as `dim` for a same-size text baseline)", "",
          "| group | avg per option | distinct keys |", "|---|---|---|"]
    for grp in GROUPS:
        L.append(f"| {grp} | {statistics.fmean(per_group[grp]):.2f} | {len(keys_by_group[grp])} |")
    nonid = tot_keys - len(keys_by_group["id"])
    L += ["", f"Without identity keys: {nonid} distinct keys.", ""]

    # random examples
    rng = random.Random(seed)
    ks = sorted(k for k in vals if k in labels)
    L += ["## Random examples (value -> labels)", ""]
    for k in rng.sample(ks, min(10, len(ks))):
        e = labels[k]
        sm = f" `{e['smiles'][:60]}`" if e["smiles"] else ""
        L.append(f"- [{e['axis']}] **{e['content']}**{sm} -> {_fmt_labels(e['labels'])}")
    L.append("")

    L += ["## Manual spot check of LLM labels", "", SPOT_CHECK, ""]
    n, cost, pt, ct = _labelling_cost()
    L += ["## Cost", "", f"- labelling calls in the LLM cache: {n}, prompt tokens {pt}, completion tokens {ct}, "
          f"estimated cost US${cost:.4f}", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", action="store_true", help="label all values (cached) and write the coverage report")
    ap.add_argument("--sample", type=int, default=0, help="print N random labelled values for a manual check")
    ap.add_argument("--axes", default="", help="comma-separated raw axes to restrict --sample to")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    items = rxnopt.load(BUILD_SUBSETS)
    if args.build:
        t0 = time.time()
        label_values(items)
        rep = build_report(items, seed=args.seed)
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(rep)
        print(rep)
        print(f"\n[features] report -> {REPORT_PATH} ({time.time() - t0:.1f} s)")
    if args.sample:
        labels = load_labels()
        axes = set(a for a in args.axes.split(",") if a)
        ks = sorted(k for k, e in labels.items() if not axes or e["axis"] in axes)
        for k in random.Random(args.seed).sample(ks, min(args.sample, len(ks))):
            e = labels[k]
            sm = f" [{e['smiles'][:70]}]" if e["smiles"] else ""
            print(f"[{e['axis']}] {e['content']}{sm}\n    -> {_fmt_labels(e['labels'])}")
    if not args.build and not args.sample:
        ap.print_help(sys.stderr)


if __name__ == "__main__":
    main()
