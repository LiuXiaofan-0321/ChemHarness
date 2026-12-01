"""Structural roles for the LLM on RxnOptBench: prompts, parsing, model-free counterparts.

Two structural questions, neither of which asks for a yield:
  S  similarity structure (single-varying questions). The table varies one factor. The LLM sees the
     tested levels (precedent rows, outcomes hidden) and the candidate levels and says how alike each
     candidate is to each tested level. The harness then transfers the *measured* outcomes along this
     similarity (kernel transfer). Model-free counterpart: fingerprint / numeric / token similarity.
  D  design parse (all-varying questions). The LLM reads the candidate rows (outcomes hidden) and says
     which row is the base ("standard") condition set the others deviate from, which rows are controls,
     and whether the table is a plain screen of one factor. Model-free counterpart: the design centre.

Option order is permuted per call so that order invariance can be measured and exploited.
Nothing here shows ids, DOIs or outcomes of the candidates to the model.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_A"))

from chemharness import features as F, rxnopt  # noqa: E402
from chemharness.design import DesignCompiler, centre_scores, matches  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402
from chemharness.ledger import prior_relative  # noqa: E402
import importlib.util as _ilu  # noqa: E402


def _load(name, path):
    spec = _ilu.spec_from_file_location(name, path)
    mod = _ilu.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_bA = _load("common", ROOT / "scripts" / "brainstorm_A" / "common.py")   # brainstorm A helpers
Client, context_lines, parse_prior = _bA.Client, _bA.context_lines, _bA.parse_prior
load_refctl_prior = _load("s4_refs_structured", ROOT / "scripts" / "brainstorm_A" / "s4_refs_structured.py").load_refctl_prior

OUT = ROOT / "runs" / "results" / "rx_structure"
RAW = ROOT / "runs" / "rx_structure"
OUT.mkdir(parents=True, exist_ok=True)
RAW.mkdir(parents=True, exist_ok=True)
SYSTEM = "You are an expert synthetic organic chemist who reads condition-screening tables carefully."
COMP = DesignCompiler()


def perm_for(it, order: int) -> np.ndarray:
    """order 0 = as published; order k>0 = seeded permutation of the candidate rows."""
    if order == 0:
        return np.arange(it.n)
    seed = int(hashlib.sha256(f"{it.id}|{order}".encode()).hexdigest()[:8], 16)
    return np.random.default_rng(seed).permutation(it.n)


def _fmt(vals, smiles=True):
    return rxnopt._fmt_vals(vals, smiles=smiles)


# ----------------------------------------------------------------------------- S: similarity structure
def tested_levels(it, design):
    """Distinct precedent levels of the varying factor: [(Condition, raw cell values, [outcomes])]."""
    f = design.factors[0]
    seen = {}
    for o in design.observed:
        key = o.condition[f]
        if key not in seen:
            conds = o.meta.get("raw_cells") or {}
            seen[key] = {"level": key, "raw": conds.get(f), "values": []}
        seen[key]["values"].append(o.value)
    return list(seen.values())


def compile_with_raw(it):
    """Design plus raw cell text of each precedent (for rendering)."""
    d = COMP.compile(it, with_precedents=True)
    k = 0
    for ref in it.refs:
        from chemharness.design import precedent_value
        if precedent_value(ref) is None:
            continue
        conds = ref.get("conditions", {})
        d.observed[k].meta["raw_cells"] = {f: rxnopt._vals(conds.get(f)) for f in d.factors}
        k += 1
    return d


S_INSTR = (
    "This screening table varies only one factor: '{factor}'. The tested levels T1..T{m} have already been run "
    "(their outcomes are not shown). The candidate levels C1..C{n} have not. For every candidate and every tested "
    "level, judge how similarly the two would be expected to behave in THIS reaction: same mechanistic role and "
    "class, similar reactivity, basicity/acidity, solubility, polarity, sterics, counter-ion, loading. Use 1.0 when "
    "the two are chemically the same level, 0.0 when unrelated, intermediate values otherwise. Do not estimate "
    "yields and do not say which level is best.\nRespond with JSON only, no explanation: "
    '{{"similarity": [[s(C1,T1), ..., s(C1,T{m})], ..., [s(C{n},T1), ..., s(C{n},T{m})]]}} '
    "— exactly {n} rows of {m} numbers in 0-1."
)


def s_messages(it, design, order: int):
    """Messages and the permutations (candidates, tested levels) used in them."""
    f = design.factors[0]
    tl = tested_levels(it, design)
    pc = perm_for(it, order)
    seed = int(hashlib.sha256(f"{it.id}|T|{order}".encode()).hexdigest()[:8], 16)
    pt = np.arange(len(tl)) if order == 0 else np.random.default_rng(seed).permutation(len(tl))
    lines = context_lines(it)
    lines.append(f"Factor varied in this table: {f}")
    lines.append("Tested levels (already run; outcomes withheld):")
    for k, ti in enumerate(pt, 1):
        lines.append(f"  T{k}: {_fmt(tl[ti]['raw'] or [])}")
    lines.append("Candidate levels (not yet run):")
    for k, j in enumerate(pc, 1):
        lines.append(f"  C{k}: {_fmt(it.options[j].get(f, []))}")
    user = "\n".join(lines) + "\n\n" + S_INSTR.format(factor=f, m=len(tl), n=it.n)
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], pc, pt, tl


def parse_similarity(text: str, n: int, m: int):
    d = extract_json(text)
    if not d or not isinstance(d.get("similarity"), list) or len(d["similarity"]) != n:
        return None
    try:
        M = np.array([[float(x) for x in row] for row in d["similarity"]], float)
    except (TypeError, ValueError):
        return None
    if M.shape != (n, m):
        return None
    return np.clip(M, 0.0, 1.0)


def unpermute(M: np.ndarray, pc: np.ndarray, pt: np.ndarray) -> np.ndarray:
    """M[k, l] refers to candidate pc[k] and tested level pt[l]; return in original indexing."""
    out = np.zeros_like(M)
    for k, j in enumerate(pc):
        for l, t in enumerate(pt):
            out[j, t] = M[k, l]
    return out


# ----------------------------------------------------------------------------- model-free similarity
def _fps(vals):
    from rdkit import Chem
    from rdkit.Chem import AllChem
    fps = []
    for _, smi in vals:
        if not smi:
            continue
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            continue
        fps.append(AllChem.GetMorganFingerprintAsBitVect(mol, 2, 2048))
    return fps


def _numeric(axis, vals):
    at = F.axis_type(axis)
    try:
        if at == "temperature":
            return F.parse_temperature(" ".join(c for c, _ in vals))
        if at == "time":
            return F.parse_time_h(" ".join(c for c, _ in vals))
        if at == "light":
            return F.parse_light(" ".join(c for c, _ in vals)).get("wavelength_nm")
        if at == "pressure":
            return F.parse_pressure(" ".join(c for c, _ in vals))
    except Exception:  # noqa: BLE001
        return None
    return None


def _tokens(vals):
    toks = set()
    for c, _ in vals:
        toks |= set(re.findall(r"[a-z0-9]+", F.normalize_content(c)))
    return toks


def rule_similarity(axis: str, a_vals, b_vals, a_level, b_level, scale: float | None) -> float:
    """Model-free similarity between two cells of the same factor, in [0, 1]."""
    if a_level == b_level:
        return 1.0
    na, nb = _numeric(axis, a_vals), _numeric(axis, b_vals)
    if na is not None and nb is not None and scale:
        return float(np.exp(-abs(na - nb) / scale))
    fa, fb = _fps(a_vals), _fps(b_vals)
    if fa and fb:
        from rdkit import DataStructs
        sims = [DataStructs.TanimotoSimilarity(x, y) for x in fa for y in fb]
        return float(np.mean(sorted(sims, reverse=True)[: max(len(fa), len(fb))]))
    ta, tb = _tokens(a_vals), _tokens(b_vals)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def rule_similarity_matrix(it, design, tl) -> np.ndarray:
    f = design.factors[0]
    nums = [_numeric(f, it.options[j].get(f, [])) for j in range(it.n)] + [_numeric(f, t["raw"] or []) for t in tl]
    nums = [x for x in nums if x is not None]
    scale = (max(nums) - min(nums)) if len(nums) >= 2 and max(nums) > min(nums) else None
    M = np.zeros((it.n, len(tl)))
    for j in range(it.n):
        for t, tv in enumerate(tl):
            M[j, t] = rule_similarity(f, it.options[j].get(f, []), tv["raw"] or [], design.candidates[j][f], tv["level"], scale)
    return M


def kernel_transfer(M: np.ndarray, y: np.ndarray, gamma: float = 1.0, eps: float = 1e-3) -> np.ndarray:
    """Predicted outcome per candidate: similarity-weighted mean of the measured levels."""
    W = np.power(np.clip(M, 0, 1), gamma) + eps
    return (W @ y) / W.sum(1)


# ----------------------------------------------------------------------------- D: design parse
D_INSTR = (
    "The rows above are the candidate condition sets of ONE screening table from a methodology paper (outcomes "
    "withheld). Such tables are usually written as one-factor-at-a-time deviations from a base ('standard') "
    "condition set, plus control rows that omit or switch off a component. Read the table's structure:\n"
    "1. base_row: the row from which the other rows are single deviations (the authors' standard set). Use null "
    "if the table has no such row (e.g. it is a plain screen of one factor over a shared background).\n"
    "2. control_rows: rows that omit a component of the base (none / without / no light / dark / no catalyst).\n"
    "3. screened_factor: if the table is a plain screen of one factor over a shared background, that factor's "
    "name; else null.\n"
    "Do not judge which row gives the best yield; this is about how the table is organised.\n"
    'Respond with JSON only, no explanation: {"base_row": k or null, "control_rows": [..], "screened_factor": name or null}.'
)


def d_messages(it, order: int):
    pc = perm_for(it, order)
    lines = context_lines(it)
    lines.append(f"The candidate condition sets differ in: {', '.join(it.varying_keys)}.")
    for k, j in enumerate(pc, 1):
        desc = "; ".join(f"{a} = {_fmt(v)}" for a, v in it.options[j].items())
        lines.append(f"Row {k}: {desc}")
    user = "\n".join(lines) + "\n\n" + D_INSTR
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], pc


def parse_design(text: str, n: int, pc: np.ndarray):
    d = extract_json(text)
    if not d:
        return None

    def row(x):
        try:
            k = int(x)
        except (TypeError, ValueError):
            return None
        return int(pc[k - 1]) if 1 <= k <= n else None

    base = row(d.get("base_row"))
    ctrl = [r for r in (row(x) for x in (d.get("control_rows") or []) if not isinstance(x, (list, dict))) if r is not None]
    sf = d.get("screened_factor")
    return {"base": base, "controls": sorted(set(ctrl)), "screened": sf if isinstance(sf, str) else None}


# ----------------------------------------------------------------------------- runner
def run_role(role: str, model: str, items, orders=(0, 1), workers: int = 3, max_tokens: int = 600, label=""):
    """Call the LLM (cached) for every item and order; returns {(id, order): Result}."""
    cl = Client()
    jobs, keys = [], []
    for it in items:
        for od in orders:
            if role == "S":
                d = compile_with_raw(it)
                if len(d.factors) != 1 or not d.observed:
                    continue
                msgs, *_ = s_messages(it, d, od)
            elif role == "I":
                if od != 0:
                    continue
                msgs, ents = i_messages(it, COMP.compile(it))
                if not ents:
                    continue
            else:
                msgs, _ = d_messages(it, od)
            jobs.append(dict(messages=msgs, tag=f"rx_{role}", max_tokens=max_tokens, temperature=0.0, seed=0))
            keys.append((it.id, od))
    res = cl.run(model, jobs, workers=workers, label=label or f"{role} {model}")
    return dict(zip(keys, res))


def spend_cny(llm: LLM | None = None) -> dict:
    """Total estimated spend per zhipu model in CNY (from the cache's cost column)."""
    llm = llm or LLM()
    rows = llm._db.execute("SELECT model, SUM(cost), COUNT(*) FROM calls WHERE provider='zhipu' AND tag LIKE 'rx_%' GROUP BY model").fetchall()
    return {m: {"usd": c or 0.0, "cny": (c or 0.0) * 7.2, "calls": n} for m, c, n in rows}


# ----------------------------------------------------------------------------- I: identity resolution
I_INSTR = (
    "Above, for each varied factor of ONE screening table, are the distinct entries that appear in its cells "
    "(candidates and already-run rows together; outcomes withheld). Group entries that denote the SAME level of "
    "the factor: the same substance(s) or setting written differently (abbreviation, synonym, full name, formula, "
    "notation such as 'equiv.' vs 'equiv', 'N2' vs 'nitrogen', 'rt' vs '25 °C'), or the same substance(s) at a "
    "different stated amount, loading or concentration. Entries that differ in which substances are present, or in "
    "the value of a numeric setting (temperature, time, wavelength, current), are DIFFERENT levels. Do not judge "
    "which level is better.\nRespond with JSON only, no explanation, listing only groups of two or more entries: "
    '{"groups": {"<factor>": [[entry numbers of one group], ...], ...}}. Use {"groups": {}} if nothing should be merged.'
)


def i_entries(it, design):
    """Per varying factor, the distinct raw cells (as text) with their parser levels."""
    ents = {}
    for f in design.factors:
        seen = {}
        cells = [it.options[j].get(f, []) for j in range(it.n)]
        for ref in it.refs:
            conds = ref.get("conditions", {})
            cells.append(rxnopt._vals(conds.get(f)))
        for vals in cells:
            txt = _fmt(vals)
            if txt not in seen:
                seen[txt] = {"text": txt, "vals": vals, "level": COMP.level_fn(vals, f)}
        if len(seen) >= 2:
            ents[f] = list(seen.values())
    return ents


def i_messages(it, design):
    ents = i_entries(it, design)
    lines = context_lines(it)
    lines.append("Entries per varied factor:")
    for f, lst in ents.items():
        lines.append(f"Factor '{f}':")
        for k, e in enumerate(lst, 1):
            lines.append(f"  {k}. {e['text']}")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines) + "\n\n" + I_INSTR}], ents


def parse_identity(text: str, ents: dict):
    d = extract_json(text)
    if not d or not isinstance(d.get("groups"), dict):
        return None
    out = {}
    for f, groups in d["groups"].items():
        if f not in ents or not isinstance(groups, list):
            continue
        n = len(ents[f])
        gs = []
        for g in groups:
            if not isinstance(g, list):
                continue
            idx = sorted({int(x) - 1 for x in g if isinstance(x, (int, float)) and 1 <= int(x) <= n})
            if len(idx) >= 2:
                gs.append(idx)
        out[f] = gs
    return out


def _ik(vals):
    """Set of InChIKey blocks of the parsable SMILES in a cell (for the identity gate)."""
    keys = set()
    for _, smi in vals:
        info = F.smiles_info(smi) if smi else None
        if info and info.get("inchikey"):
            keys.add(info["inchikey"][:14])
    return keys


def merged_level_fn(ents: dict, groups: dict, gate: bool = True):
    """Level function that applies the LLM's merges on top of the parser (merge only, never split).

    gate=True refuses a merge between two entries whose SMILES both parse to different InChIKeys."""
    remap = {}
    for f, gs in groups.items():
        lst = ents[f]
        for g in gs:
            if gate:
                iks = [_ik(lst[i]["vals"]) for i in g]
                known = [k for k in iks if k]
                if len(known) >= 2 and len({frozenset(k) for k in known}) > 1:
                    continue
            # canonical merged level = union of the member levels (so equality holds for every member)
            merged = frozenset().union(*[lst[i]["level"] for i in g])
            for i in g:
                remap[(f, lst[i]["level"])] = merged
    # resolve chains
    changed = True
    while changed:
        changed = False
        for k, v in list(remap.items()):
            if (k[0], v) in remap and remap[(k[0], v)] != v:
                remap[k] = remap[(k[0], v)]
                changed = True

    def fn(vals, axis):
        lv = COMP.level_fn(vals, axis)
        return remap.get((axis, lv), lv)

    return fn


class MergedCompiler(DesignCompiler):
    def __init__(self, level_fn):
        self.level_fn = level_fn
