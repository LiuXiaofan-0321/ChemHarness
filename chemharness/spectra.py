"""Layer 5 — Exact spectral-constraint verifier (copied from scripts/brainstorm_C/specverify.py) for structure elucidation (no learned forward model).

Given a candidate SMILES and the observed data (molecular formula, 13C peak list, 1H peak
list with integrations), compute graph-exact facts with RDKit and compare:

  F  formula        candidate formula == target formula                              (hard)
  C  13C peaks      #peaks must lie in [n_env_lower - slack, n_env_upper]:
                    n_env_lower = topological equivalence classes of carbons
                                  (graph automorphism; homotopic + enantiotopic merged)
                    n_env_upper = classes after splitting geminal pairs that become
                                  diastereotopic when the molecule is chiral
                    (a spectrum can show fewer peaks than environments through overlap or
                     missing quaternary carbons, never more than n_env_upper)
  H  1H integr.     total H (exchangeable OH/NH/SH may be unobserved; +-1 integration
                    noise on real data) and exact feasibility of packing the candidate's
                    H-environment sizes into the observed integration groups (multiplets
                    may merge environments; CH2 and =CH2 may split into 1H+1H; gem-dimethyl
                    in chiral molecules may split into 3H+3H).

All checks are deterministic graph computations and are SOUND BOUNDS by design: they are
meant never to reject the true structure (measured on gold below), at the price of being
permissive. The report is written in plain English so a proposer LLM can act on it.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from rdkit import Chem, RDLogger
from rdkit.Chem import rdMolDescriptors

RDLogger.DisableLog("rdApp.*")

_NUM = r"-?\d+(?:\.\d+)?"


# ----------------------------------------------------------------------------- parsing
def parse_formula(f: str) -> Counter:
    """'C13H16O3S' -> Counter({'C':13,'H':16,'O':3,'S':1}). Ignores charges/isotopes."""
    f = f.replace(" ", "")
    out: Counter = Counter()
    for el, n in re.findall(r"([A-Z][a-z]?)(\d*)", f):
        out[el] += int(n) if n else 1
    return out


def formula_str(c: Counter) -> str:
    order = ["C", "H"] + sorted(k for k in c if k not in ("C", "H"))
    return "".join(f"{k}{c[k] if c[k] != 1 else ''}" for k in order if c.get(k))


def dbe_of(c: Counter) -> float:
    hal = sum(c.get(x, 0) for x in ("F", "Cl", "Br", "I"))
    return c.get("C", 0) - (c.get("H", 0) + hal) / 2 + (c.get("N", 0) + c.get("P", 0)) / 2 + 1


def _body(text: str) -> str:
    t = text
    if "δ" in t:
        t = t.split("δ", 1)[1]
    elif "):" in t[:120]:
        t = t.split("):", 1)[1]
    elif ":" in t[:80]:
        t = t.split(":", 1)[1]
    return t.replace("–", "-").replace("—", "-").replace("−", "-")


def _top_level_groups(t: str, lo_ok: float, hi_ok: float) -> list[tuple[float, float, str]]:
    """Walk 'shift(-range) (balanced parens)?' entries at the top level. Returns (lo, hi, inner)."""
    out = []
    i, n = 0, len(t)
    pat = re.compile(rf"\s*,?\s*(?:and\s+)?({_NUM})\s*(?:-\s*({_NUM}))?\s*(\()?")
    while i < n:
        m = pat.match(t, i)
        if not m or m.end() == i:
            i += 1
            continue
        lo = float(m.group(1))
        hi = float(m.group(2)) if m.group(2) else lo
        inner = ""
        j = m.end()
        if m.group(3):
            depth = 1
            while j < n and depth:
                if t[j] == "(":
                    depth += 1
                elif t[j] == ")":
                    depth -= 1
                j += 1
            inner = t[m.end():j - 1]
        if min(lo, hi) >= lo_ok and max(lo, hi) <= hi_ok:
            out.append((min(lo, hi), max(lo, hi), inner))
        i = j
    return out


def parse_c13(text: str) -> list[tuple[float, int | None]]:
    """[(shift, nC or None)] from 'δ 132.9, 131.8 (d, J = 20 Hz), ...' or '32.8 (1C, s), 128.4 (2C, s)'.
    Only top-level numbers count as peaks; numbers inside parentheses (J, counts) never do."""
    if not text:
        return []
    t = _body(text)
    t = re.sub(r"\b\d+(?:\.\d+)?\s*MHz\b", " ", t)
    peaks = []
    for lo, hi, inner in _top_level_groups(t, -20.0, 260.0):
        top = re.sub(r"\([^()]*\)", "", inner)
        m = re.search(r"(\d+)\s*C\b", top)
        n = int(m.group(1)) if m else None
        peaks.append(((lo + hi) / 2, n))
    return peaks


_MULT = r"(?:br\.?\s*)?(?:s|d|t|q|p|quint|quintet|sext|sextet|sept|septet|m|dd|dt|td|tt|ddd|dq|qd|ddt|dtd|dddd|dtt|ttd|tq|qt|hept|hex|br|bs|brs|app\.?\s*\w+|AB\w*)"


def parse_h1(text: str) -> list[dict]:
    """Top-level groups [{'shift': (lo,hi), 'mult': 'm', 'nH': 5}] from a 1H peak list."""
    if not text:
        return []
    t = _body(text)
    t = re.sub(r"\b\d+(?:\.\d+)?\s*MHz\b", " ", t)
    groups = []
    for lo, hi, inner in _top_level_groups(t, -5.0, 20.0):
        top = re.sub(r"\([^()]*\)", "", inner)
        nh = re.search(r"(\d+)\s*H\b", top)
        nH = int(nh.group(1)) if nh else None
        mult = None
        for tok in re.split(r"[,;]", top):
            tok = tok.strip()
            if re.fullmatch(_MULT, tok, flags=re.I):
                mult = tok.lower()
                break
        groups.append({"shift": (lo, hi), "mult": mult, "nH": nH})
    return groups


# ----------------------------------------------------------------------------- graph facts
@dataclass
class HClass:
    size: int          # number of H in the class
    n_atoms: int       # number of heavy atoms carrying them (k equivalent CH_n groups)
    kind: str          # 'C', 'O', 'N', 'S', 'other'
    geminal_pair: bool  # class = two equivalent groups on the SAME heavy atom (gem-dimethyl, =CH2 ...)

    @property
    def n_per_atom(self) -> int:
        return self.size // max(self.n_atoms, 1)


@dataclass
class GraphFacts:
    formula: Counter
    c_env_lower: int
    c_env_upper: int
    c_env_sizes: list[int]
    h_classes: list[HClass]
    chiral: bool
    dbe: float
    n_heavy: int
    smiles_canon: str
    c_split_sizes: list[int] = field(default_factory=list)   # sizes of classes that may split into singletons

    @property
    def n_h(self) -> int:
        return sum(h.size for h in self.h_classes)

    @property
    def n_exchangeable(self) -> int:
        return sum(h.size for h in self.h_classes if h.kind != "C")


def graph_facts(smiles: str) -> GraphFacts | None:
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    try:
        Chem.SanitizeMol(mol)
    except Exception:
        return None
    formula = parse_formula(rdMolDescriptors.CalcMolFormula(mol))
    molH = Chem.AddHs(mol)
    ranks = list(Chem.CanonicalRankAtoms(molH, breakTies=False, includeChirality=True))
    # chirality: any (assigned or unassigned) tetrahedral stereocentre, or stereogenic S/P
    chiral = bool(Chem.FindMolChiralCenters(molH, includeUnassigned=True, useLegacyImplementation=False))
    # carbon classes
    c_members: dict[int, list[int]] = {}
    for a in molH.GetAtoms():
        if a.GetAtomicNum() == 6:
            c_members.setdefault(ranks[a.GetIdx()], []).append(a.GetIdx())
    c_sizes_raw = [len(v) for v in c_members.values()]
    c_sizes = sorted(c_sizes_raw, reverse=True)
    lower = len(c_members)
    upper = lower
    c_splittable: list[bool] = []   # per class (same order as c_members): may split into singletons
    for r, idxs in c_members.items():
        split = False
        if len(idxs) >= 2:
            if chiral:
                split = True   # diastereotopic in a chiral molecule (geminal or mirror-related)
            else:
                nbrs = [set(n.GetIdx() for n in molH.GetAtomWithIdx(i).GetNeighbors() if n.GetAtomicNum() > 1) for i in idxs]
                common = set.intersection(*nbrs) if nbrs else set()
                for cidx in common:
                    ca = molH.GetAtomWithIdx(cidx)
                    if any(b.GetBondType() == Chem.BondType.DOUBLE for b in ca.GetBonds()) and not ca.GetIsAromatic():
                        split = True   # geminal substituents on C=X: cis/trans-inequivalent
        if split:
            upper += len(idxs) - 1
        c_splittable.append(split)
    # hydrogen classes
    h_members: dict[int, list[int]] = {}
    for a in molH.GetAtoms():
        if a.GetAtomicNum() == 1:
            h_members.setdefault(ranks[a.GetIdx()], []).append(a.GetIdx())
    h_classes = []
    for r, idxs in h_members.items():
        heavy = [molH.GetAtomWithIdx(i).GetNeighbors()[0] for i in idxs]
        heavy_idx = sorted(set(h.GetIdx() for h in heavy))
        kind = {6: "C", 8: "O", 7: "N", 16: "S"}.get(heavy[0].GetAtomicNum(), "other")
        gem = False
        if len(heavy_idx) == 2:
            n1 = set(n.GetIdx() for n in molH.GetAtomWithIdx(heavy_idx[0]).GetNeighbors() if n.GetAtomicNum() > 1)
            n2 = set(n.GetIdx() for n in molH.GetAtomWithIdx(heavy_idx[1]).GetNeighbors() if n.GetAtomicNum() > 1)
            gem = bool(n1 & n2)
        h_classes.append(HClass(len(idxs), len(heavy_idx), kind, gem))
    h_classes.sort(key=lambda h: -h.size)
    gfacts = GraphFacts(formula, lower, upper, c_sizes, h_classes, chiral, dbe_of(formula),
                        mol.GetNumHeavyAtoms(), Chem.MolToSmiles(mol, isomericSmiles=True))
    gfacts.c_split_sizes = [sz for sz, sp in zip(c_sizes_raw, c_splittable) if sp]
    return gfacts


# ----------------------------------------------------------------------------- packing check
def _pack(items: list[int], bins: list[int], slack_missing: int) -> bool:
    """Exact: assign every item to one bin (bins may hold several items) so each bin's total equals
    its capacity; up to slack_missing H (in item units) may be left unassigned. Backtracking."""
    items = sorted(items, reverse=True)
    rem = list(bins)
    if sum(items) - sum(bins) > slack_missing or sum(items) < sum(bins):
        return False
    budget = [slack_missing]

    def rec(k: int) -> bool:
        if k == len(items):
            return all(r == 0 for r in rem)
        s = items[k]
        tried = set()
        for b in range(len(rem)):
            if rem[b] >= s and rem[b] not in tried:
                tried.add(rem[b])
                rem[b] -= s
                if rec(k + 1):
                    rem[b] += s
                    return True
                rem[b] += s
        if budget[0] >= s:
            budget[0] -= s
            ok = rec(k + 1)
            budget[0] += s
            return ok
        return False

    return rec(0)


def h_item_options(h_classes: list[HClass], chiral: bool, simulated: bool) -> list[list[int]]:
    """Each class yields alternative splittings (list of item lists)."""
    opts = []
    for h in h_classes:
        alts = [[h.size]]
        n = h.n_per_atom
        k = h.n_atoms
        if h.kind == "C":
            if n == 2 and k >= 1:
                alts.append([k, k])                     # diastereotopic CH2 / =CH2 protons
                if k >= 2:
                    alts.append([2] * k)                # several equivalent CH2 that split individually
            if n == 3 and k == 2 and (chiral or not simulated or h.geminal_pair):
                alts.append([3, 3])                     # diastereotopic gem-dimethyl / isopropyl methyls / cis-trans on C=C
            if n == 1 and k >= 2 and chiral:
                alts.append([1] * k)
        else:
            if h.size >= 2:
                alts.append([1] * h.size)               # NH2 protons etc. often separate
        opts.append(alts)
    return opts


def pack_feasible(h_classes: list[HClass], bins: list[int], chiral: bool, simulated: bool,
                  slack_missing: int, offby1: bool) -> bool:
    opts = h_item_options(h_classes, chiral, simulated)
    # enumerate splitting combinations (small; cap at 4096)
    combos = [[]]
    for alts in opts:
        new = []
        for c in combos:
            for a in alts:
                new.append(c + a)
        combos = new
        if len(combos) > 4096:
            combos = combos[:4096]
    bin_variants = [list(bins)]
    if offby1:
        for i in range(len(bins)):
            for d in (-1, 1):
                if bins[i] + d >= 1:
                    v = list(bins)
                    v[i] += d
                    bin_variants.append(v)
    for items in combos:
        for bv in bin_variants:
            if _pack(items, bv, slack_missing):
                return True
    return False




# ----------------------------------------------------------------------------- 13C shift windows (textbook, generous)
def c13_window(atom) -> tuple[float, float]:
    """Generous textbook 13C chemical-shift window (ppm) for a carbon atom, from its bonding environment only.
    Windows are deliberately wide so that the true structure is never rejected; they still exclude gross
    mismatches (e.g. a 170 ppm peak with no carbonyl/C=N/heteroaromatic carbon, or a 205 ppm peak for an ester)."""
    nbrs = list(atom.GetNeighbors())
    sym = [n.GetSymbol() for n in nbrs]
    bonds = list(atom.GetBonds())
    n_double = sum(1 for b in bonds if b.GetBondType() == Chem.BondType.DOUBLE)
    n_triple = sum(1 for b in bonds if b.GetBondType() == Chem.BondType.TRIPLE)
    het_nbrs = [n for n in nbrs if n.GetAtomicNum() not in (1, 6)]
    if atom.GetIsAromatic():
        # heteroaromatic carbons between two N (pyrimidine C2, triazine) reach ~170; C-F/C-O aromatic up to ~165
        return (95.0, 172.0)
    if n_triple:
        if any(n.GetSymbol() == "N" and atom.GetBonds()[0] for n in nbrs) and any(b.GetBondType() == Chem.BondType.TRIPLE and b.GetOtherAtom(atom).GetSymbol() == "N" for b in bonds):
            return (105.0, 130.0)            # nitrile / isonitrile
        return (55.0, 110.0)                 # alkyne carbons (incl. ynones, alkynyl sulfonates)
    if n_double == 2:
        if any(x in sym for x in ("N", "O", "S")):
            return (110.0, 160.0)            # isocyanate, isothiocyanate, carbodiimide, CO2-like
        return (190.0, 220.0)                # allene central carbon, ketene
    if n_double == 1:
        dbl = next(b for b in bonds if b.GetBondType() == Chem.BondType.DOUBLE)
        other = dbl.GetOtherAtom(atom)
        if other.GetSymbol() == "O":
            # carbonyl: classify by the other neighbours
            others = [n for n in nbrs if n.GetIdx() != other.GetIdx()]
            osym = [n.GetSymbol() for n in others]
            if "S" in osym:
                return (160.0, 210.0)        # thioester / thiocarbonate / dithio-
            if any(x in osym for x in ("O", "N", "Cl", "Br", "F", "I")):
                return (145.0, 190.0)        # acid, ester, amide, carbamate, urea, carbonate, acyl halide, anhydride
            return (175.0, 230.0)            # ketone / aldehyde / quinone / enone
        if other.GetSymbol() == "S":
            return (150.0, 230.0)            # thioketone / thioamide / thiourea
        if other.GetSymbol() == "N":
            return (125.0, 185.0)            # imine, oxime, hydrazone, amidine, guanidine, isocyanate region
        # C=C
        if het_nbrs:
            return (85.0, 175.0)             # enol ether / enamine / vinyl halide / ketene acetal / enol ester
        return (95.0, 172.0)                 # alkene carbon (enone beta-carbons reach ~170)
    # sp3
    if "F" in sym:
        nF = sym.count("F")
        return (70.0, 135.0) if nF >= 2 else (60.0, 110.0)
    if "O" in sym:
        nO = sym.count("O")
        return (85.0, 125.0) if nO >= 2 else (40.0, 100.0)   # acetal/orthoester vs ether/alcohol/ester carbon
    if "N" in sym:
        return (20.0, 85.0)
    if "Cl" in sym:
        return (20.0, 100.0)
    if "Br" in sym:
        return (5.0, 80.0)
    if "I" in sym:
        return (-20.0, 55.0)
    if any(x in sym for x in ("S", "P", "Si", "B", "Se")):
        return (-15.0, 75.0)
    return (-15.0, 80.0)                     # plain sp3 carbon (cyclopropane ~-5; quaternary between carbonyls ~75)


def _max_matching(adj: list[list[int]], n_right: int) -> int:
    """Size of a maximum bipartite matching (left i -> adj[i] subset of right). Simple augmenting paths."""
    match_r = [-1] * n_right

    def try_left(i, seen):
        for j in adj[i]:
            if not seen[j]:
                seen[j] = True
                if match_r[j] == -1 or try_left(match_r[j], seen):
                    match_r[j] = i
                    return True
        return False

    return sum(1 for i in range(len(adj)) if try_left(i, [False] * n_right))


def shift_feasible(smiles: str, peaks: list[float], tolerance: int = 0) -> tuple[bool, str]:
    """Every observed 13C peak must be assignable to a distinct carbon environment whose textbook window
    contains it (environments that may split through chirality/sp2-geminal effects provide extra slots).
    Returns (feasible, explanation)."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return False, "invalid"
    molH = Chem.AddHs(mol)
    ranks = list(Chem.CanonicalRankAtoms(molH, breakTies=False, includeChirality=True))
    gf = graph_facts(smiles)
    classes: dict[int, list] = {}
    for a in molH.GetAtoms():
        if a.GetAtomicNum() == 6:
            classes.setdefault(ranks[a.GetIdx()], []).append(a)
    split_sizes = Counter(gf.c_split_sizes) if gf else Counter()
    slots: list[tuple[float, float, str]] = []
    for r, atoms in classes.items():
        lo, hi = c13_window(atoms[0])
        n_slots = 1
        if len(atoms) >= 2 and split_sizes.get(len(atoms), 0) > 0:
            split_sizes[len(atoms)] -= 1
            n_slots = len(atoms)
        for _ in range(n_slots):
            slots.append((lo, hi, atoms[0].GetSymbol()))
    adj = [[j for j, (lo, hi, _) in enumerate(slots) if lo <= p <= hi] for p in peaks]
    unassignable = [p for p, a in zip(peaks, adj) if not a]
    if unassignable:
        return False, (f"peaks at {', '.join(f'{p:.1f}' for p in unassignable)} ppm cannot be assigned to any carbon type present in the "
                       f"candidate (candidate carbon windows: {sorted(set((int(lo), int(hi)) for lo, hi, _ in slots))})")
    m = _max_matching(adj, len(slots))
    if m < len(peaks) - tolerance:
        return False, f"only {m} of {len(peaks)} peaks can be assigned to distinct carbons with compatible shift windows"
    return True, "every 13C peak is assignable to a distinct carbon with a compatible textbook shift window"


# ----------------------------------------------------------------------------- verification
@dataclass
class Report:
    ok: bool
    formula_ok: bool
    c_ok: bool
    h_ok: bool
    text: str
    s_ok: bool = True
    facts: GraphFacts | None = None
    details: dict = field(default_factory=dict)


def verify(smiles: str, target_formula: str, c13_text: str | None, h1_text: str | None,
           simulated: bool = False, c_slack: int = 3, use_shift: bool = False) -> Report:
    gf = graph_facts(smiles)
    if gf is None:
        return Report(False, False, False, False, f"Candidate `{smiles}`: INVALID SMILES (RDKit cannot parse/sanitize).")
    tf = parse_formula(target_formula)
    lines = [f"Candidate `{gf.smiles_canon}`:"]
    # ---- F
    formula_ok = gf.formula == tf
    if formula_ok:
        lines.append(f"  [F] formula {formula_str(gf.formula)} matches target; DBE = {gf.dbe:g}. OK.")
    else:
        diff = [f"{el}{gf.formula.get(el, 0) - tf.get(el, 0):+d}" for el in sorted(set(tf) | set(gf.formula))
                if gf.formula.get(el, 0) != tf.get(el, 0)]
        lines.append(f"  [F] FORMULA MISMATCH: candidate {formula_str(gf.formula)} vs target {formula_str(tf)} "
                     f"(candidate has {', '.join(diff)}). Target DBE = {dbe_of(tf):g}; candidate DBE = {gf.dbe:g}.")
    # ---- C
    c_ok = True
    c13 = parse_c13(c13_text) if c13_text else []
    n_peaks = len(c13)
    details = {"n_c_env_lower": gf.c_env_lower, "n_c_env_upper": gf.c_env_upper, "n_c_peaks": n_peaks,
               "c_env_sizes": gf.c_env_sizes, "chiral": gf.chiral}
    if n_peaks:
        sizes_desc = sorted(gf.c_env_sizes, reverse=True)
        if simulated and all(n is not None for _, n in c13):
            # simulated spectra list equivalence counts; near-coincident inequivalent carbons may be merged
            # into one multi-C line, so the observed counts must be a COARSENING of the candidate classes.
            obs_sizes = sorted((n or 1) for _, n in c13)
            feasible = sum(obs_sizes) == sum(gf.c_env_sizes) and _pack(list(gf.c_env_sizes), obs_sizes, 0)
            if not feasible and gf.c_split_sizes:
                items = list(gf.c_env_sizes)
                for sz in gf.c_split_sizes:
                    items.remove(sz); items += [1] * sz
                feasible = sum(obs_sizes) == sum(items) and _pack(items, obs_sizes, 0)
            if feasible:
                lines.append(f"  [C] 13C: candidate has {gf.c_env_lower} distinct carbon environments with equivalence "
                             f"counts {sizes_desc}; the spectrum shows {n_peaks} lines with counts {sorted(obs_sizes, reverse=True)}. OK.")
            else:
                c_ok = False
                hint = ("The true structure is MORE symmetric (fewer distinct carbons / more equivalent carbons)." if gf.c_env_lower > n_peaks
                        else "The true structure is LESS symmetric (more distinct carbons)." if gf.c_env_lower < n_peaks
                        else "Same number of lines but a different equivalence pattern (which carbons are duplicated).")
                lines.append(f"  [C] 13C MISMATCH: candidate has {gf.c_env_lower} distinct carbon environments with "
                             f"equivalence counts {sizes_desc} (sum {sum(gf.c_env_sizes)} C); the spectrum shows {n_peaks} lines "
                             f"with counts {sorted(obs_sizes, reverse=True)}, which cannot be obtained from the candidate's classes. {hint}")
        else:
            # real spectra: dedupe exact duplicate listings; coupling to F/P can add extra listed lines
            shifts = sorted(set(round(v, 2) for v, _ in c13))
            n_peaks = len(shifts)
            details["n_c_peaks"] = n_peaks
            extra = 2 + (2 if (tf.get("F", 0) or tf.get("P", 0)) else 0)
            if n_peaks > gf.c_env_upper + extra:
                c_ok = False
                lines.append(f"  [C] 13C MISMATCH: candidate has at most {gf.c_env_upper} distinct carbon environments "
                             f"(topological classes {gf.c_env_lower}, sizes {sizes_desc}"
                             f"{'; chiral, geminal/diastereotopic splits allowed' if gf.chiral else ''}) but the spectrum shows "
                             f"{n_peaks} distinct 13C peaks (tolerance {extra} extra lines). A structure cannot show more peaks than "
                             f"inequivalent carbons: the true structure is LESS symmetric (needs about {n_peaks} inequivalent carbons).")
            elif gf.c_env_lower > n_peaks + c_slack:
                c_ok = False
                lines.append(f"  [C] 13C MISMATCH: candidate has {gf.c_env_lower} distinct carbon environments but only {n_peaks} "
                             f"13C peaks are reported; {gf.c_env_lower - n_peaks} carbons would have to be missing/overlapping "
                             f"(allowed slack {c_slack}). The true structure is MORE symmetric (more equivalent carbons).")
            else:
                lines.append(f"  [C] 13C: candidate has {gf.c_env_lower}" + (f"-{gf.c_env_upper}" if gf.c_env_upper != gf.c_env_lower else "")
                             + f" distinct carbon environments (equivalence counts {sizes_desc}); spectrum shows {n_peaks} peaks. OK.")
    # ---- H
    h_ok = True
    groups = parse_h1(h1_text) if h1_text else []
    ints = [g["nH"] for g in groups if g["nH"] is not None]
    details.update({"h_sizes": [h.size for h in gf.h_classes], "h_groups": ints})
    if ints and len(ints) == len(groups):
        obs_total = sum(ints)
        cand_total = gf.n_h
        exch = gf.n_exchangeable
        slack = exch + (0 if simulated else 1)
        feasible = pack_feasible(gf.h_classes, ints, gf.chiral, simulated, slack_missing=slack, offby1=not simulated)
        sizes_desc = [h.size for h in gf.h_classes]
        if feasible:
            extra = "" if cand_total == obs_total else f" ({cand_total} H in candidate vs {obs_total} integrated; exchangeable/unobserved allowed)"
            lines.append(f"  [H] 1H: candidate H-environment sizes {sizes_desc} can be matched to the observed integrations "
                         f"{sorted(ints, reverse=True)}{extra}. OK.")
        else:
            h_ok = False
            why = []
            if cand_total - obs_total > slack:
                why.append(f"candidate has {cand_total} H but only {obs_total} H are integrated (max {slack} may be unobserved)")
            elif obs_total > cand_total + (0 if simulated else 1):
                why.append(f"candidate has only {cand_total} H but {obs_total} H are integrated")
            why.append(f"candidate H-environment sizes {sizes_desc} cannot be partitioned into the observed integration groups "
                       f"{sorted(ints, reverse=True)}")
            big = [x for x in ints if x >= 6]
            hint = (f" The spectrum has large groups {sorted(big, reverse=True)} (e.g. 9H = tert-butyl, 6H = two equivalent "
                    f"methyls / isopropyl); make sure the candidate has matching equivalent groups." if big else "")
            lines.append("  [H] 1H MISMATCH: " + "; ".join(why) + "." + hint)
    s_ok = True
    if use_shift and c13:
        shifts = sorted(set(round(v, 2) for v, _ in c13))
        tol = 0 if simulated else (2 + (2 if (tf.get("F", 0) or tf.get("P", 0)) else 0))
        s_ok, why = shift_feasible(smiles, shifts, tolerance=tol)
        details["s_ok"] = s_ok
        lines.append(("  [S] 13C shift windows: " + why + ". OK.") if s_ok else ("  [S] 13C SHIFT MISMATCH: " + why + "."))
    ok = formula_ok and c_ok and h_ok and s_ok
    lines.append("  => " + ("CONSISTENT with all exact constraints." if ok else "INCONSISTENT: fix the flagged items."))
    rep = Report(ok, formula_ok, c_ok, h_ok, "\n".join(lines), gf, details)
    rep.s_ok = s_ok
    return rep


def canon(smiles: str, isomeric: bool = True) -> str | None:
    m = Chem.MolFromSmiles(smiles)
    return Chem.MolToSmiles(m, isomericSmiles=isomeric) if m is not None else None


def inchikey14(smiles: str) -> str | None:
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        return None
    try:
        return Chem.MolToInchiKey(m)[:14]
    except Exception:
        return None


# ----------------------------------------------------------------------------- data loaders
def load_molpuzzle(path) -> list[dict]:
    import json
    mp = json.load(open(path))
    mols: dict[str, dict] = {}
    for r in mp:
        k = (r.get("Molecule Index") or r["SMILES"]).strip()
        d = mols.setdefault(k, {"id": k, "smiles": r["SMILES"]})
        q = r["Question"]
        if r["cls"] == "C_NMR_tc":
            m = re.search(r"C[_-]NMR\s*(?:spectrum)?\s*:?\s*(.*?)(?:Only output|to determine|$)", q, flags=re.S)
            d["c13"] = m.group(1).strip() if m else q
        if r["cls"] == "H_NMR_th":
            m = re.search(r"H[_-]NMR\s*(?:spectrum)?\s*:?\s*(.*?)(?:Only output|to determine|$)", q, flags=re.S)
            d["h1"] = m.group(1).strip() if m else q
    out = []
    for d in mols.values():
        gf = graph_facts(d["smiles"])
        d["formula"] = formula_str(gf.formula)
        d["simulated"] = True
        out.append(d)
    return out


def load_molquest(path) -> list[dict]:
    import json
    mq = json.load(open(path))
    out = []
    for r in mq:
        rd = r["raw_data"]
        out.append({"id": r["uuid"], "smiles": r["smiles"], "formula": r["molecular_formula"],
                    "c13": rd.get("13C_NMR"), "h1": rd.get("1H_NMR"), "simulated": False,
                    "extra": {k: v for k, v in rd.items() if v and k not in ("1H_NMR", "13C_NMR")}})
    return out


if __name__ == "__main__":
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    for name, items in (("MolPuzzle", load_molpuzzle(root / "data/raw/molpuzzle/Stage3.json")),
                        ("MolQuest", load_molquest(root / "data/raw/molquest/molecules_260201.json"))):
        stats = Counter(); bad = []
        for d in items:
            rep = verify(d["smiles"], d["formula"], d.get("c13"), d.get("h1"), simulated=d["simulated"], use_shift=True)
            stats["n"] += 1; stats["ok_FCH"] += (rep.formula_ok and rep.c_ok and rep.h_ok); stats["ok_FCHS"] += rep.ok
            stats["F"] += rep.formula_ok; stats["C"] += rep.c_ok; stats["H"] += rep.h_ok; stats["S"] += rep.s_ok
            if not rep.s_ok and len(bad) < 8:
                bad.append((d["smiles"], [l for l in rep.text.split("\n") if "[S]" in l][0], d.get("c13"), d.get("h1")))
        print(f"{name} gold passes verifier:", dict(stats))
        for b in bad:
            print("---", b[0]); print(b[1]); print("   C13:", (b[2] or "")[:300]); print("   H1:", (b[3] or "")[:400])
