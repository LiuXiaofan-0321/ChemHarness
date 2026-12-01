"""Brainstorm A shared code: design graph of a screening-table question, LLM contrast elicitation,
HodgeRank-style aggregation, and cache-only fetching.

Design graph
  * nodes   = candidate options (unknown outcome) + reference rows (known outcome, reference variants only)
  * a node is described by its identity keys on the varying axes (InChIKey block 1 or normalised name)
  * Hamming distance = number of varying axes on which two nodes differ
  * medoid = option that agrees with the other options on the most (axis, value) cells; in an
    OFAT ("deviation from standard conditions") table this is the standard condition set
Nothing here uses answers, ids or DOIs for prediction.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from chemharness import rxnopt, stream, features as F  # noqa: E402
from chemharness.llm import LLM, extract_json, model_spec  # noqa: E402
from chemharness.ledger import prior_relative  # noqa: E402
from fable.common import absent_flags  # noqa: E402

OUT = ROOT / "runs" / "results" / "brainstorm_A"
RAWOUT = ROOT / "runs" / "brainstorm_A"
OUT.mkdir(parents=True, exist_ok=True)
RAWOUT.mkdir(parents=True, exist_ok=True)

SYSTEM = "You are an expert synthetic organic chemist."


# --------------------------------------------------------------------------------------
# Design graph
# --------------------------------------------------------------------------------------
def var_axes(it) -> list[str]:
    return [ax for ax in it.varying_keys if any(ax in o for o in it.options)]


def _numeric_key(axis_type: str, content: str) -> str | None:
    """Normalised key for numeric-type cells so that '467 nm light irradiation' == '467 nm, 44 W Kessil'."""
    try:
        if axis_type == "temperature":
            t = F.parse_temperature(content)
            return None if t is None else f"T={t:.0f}"
        if axis_type == "time":
            h = F.parse_time_h(content)
            return None if h is None else f"t={h:.2f}"
        if axis_type == "light":
            d = F.parse_light(content)
            return f"nm={d['wavelength_nm']:.0f}" if d.get("wavelength_nm") else None
        if axis_type == "pressure":
            p = F.parse_pressure(content)
            return None if p is None else f"P={p:.2f}"
    except Exception:  # noqa: BLE001
        return None
    return None


def cell_keys(vals: list[tuple[str, str]], axis: str) -> frozenset:
    if not vals:
        return frozenset({"<empty>"})
    at = F.axis_type(axis)
    out = set()
    for c, s in vals:
        if F.is_absent_text(c):
            out.add("<absent>")
            continue
        nk = _numeric_key(at, c) if at in ("temperature", "time", "light", "pressure") else None
        out.add(nk if nk else F.identity_key(axis, c, s))
    return frozenset(out)


def option_cells(it, j, axes) -> dict[str, frozenset]:
    return {ax: cell_keys(it.options[j].get(ax, []), ax) for ax in axes}


def ref_cells(ref: dict, axes) -> dict[str, frozenset]:
    conds = ref.get("conditions", {})
    return {ax: cell_keys(rxnopt._vals(conds.get(ax)), ax) for ax in axes}


def ref_as_option(ref: dict, axes) -> dict:
    conds = ref.get("conditions", {})
    return {ax: rxnopt._vals(conds.get(ax)) for ax in axes}


def ref_yield(ref: dict) -> float | None:
    """Usefulness of a reference row on the 0-100 scale used in the prompts (yield x selectivity factor)."""
    oc = ref.get("outcome", {}) or {}
    y = oc.get("yield")
    if y is None:
        return None
    y = float(y)
    ee = oc.get("ee")
    if ee is not None:
        try:
            y = y * (0.5 + abs(float(ee)) / 200.0)
        except (TypeError, ValueError):
            pass
    return y


def hamming(a: dict, b: dict, axes) -> int:
    return sum(a[ax] != b[ax] for ax in axes)


def medoid_scores(it):
    axes = var_axes(it)
    cells = [option_cells(it, j, axes) for j in range(it.n)]
    sc = np.zeros(it.n)
    for j in range(it.n):
        for k in range(it.n):
            if k != j:
                sc[j] += sum(cells[j][ax] == cells[k][ax] for ax in axes)
    return sc, cells, axes


def medoid(it, prior: np.ndarray | None = None) -> tuple[int, bool]:
    """(index of the medoid, unique?). Ties are broken by the prior if given, else by the lowest index."""
    sc, _, _ = medoid_scores(it)
    tied = np.flatnonzero(sc >= sc.max() - 1e-9)
    if len(tied) == 1:
        return int(tied[0]), True
    if prior is not None:
        return int(tied[np.argmax(prior[tied])]), False
    return int(tied[0]), False


# --------------------------------------------------------------------------------------
# Prompt rendering for contrasts
# --------------------------------------------------------------------------------------
def _fmt(vals, smiles=True):
    return rxnopt._fmt_vals(vals, smiles=smiles)


def context_lines(it) -> list[str]:
    lines = ["Reaction from a condition-screening table in a recent organic-chemistry paper."]
    lines.append("Reactants: " + "; ".join(_fmt([v]) for v in it.reactants))
    lines.append("Product: " + "; ".join(_fmt([v]) for v in it.products))
    fixed = {**it.constant, **it.fixed}
    if fixed:
        lines.append("Conditions held fixed:")
        lines += rxnopt._fmt_conds(fixed)
    return lines


def diff_axes(a: dict, b: dict, axes) -> list[str]:
    out = []
    for ax in axes:
        va = a.get(ax, [])
        vb = b.get(ax, [])
        if cell_keys(va, ax) != cell_keys(vb, ax):
            out.append(ax)
    return out


PAIR_INSTR = (
    "Which condition set gives the higher yield of the product (for a stereoselective reaction, the higher "
    "overall usefulness = yield weighted by selectivity)? Use your chemical knowledge of this reaction type. "
    'Respond with JSON only, no explanation: {"prob_B_higher": p, "yield_B_minus_A": d} where p is your '
    "probability (0-1) that B is better and d is the expected difference in yield points (-100 to 100)."
)


def pair_messages(it, opt_a: dict, opt_b: dict, axes) -> list[dict]:
    """A vs B contrast: shared values of the varying axes shown once, differences shown side by side."""
    lines = context_lines(it)
    shared, diffs = [], []
    for ax in axes:
        va, vb = opt_a.get(ax, []), opt_b.get(ax, [])
        if cell_keys(va, ax) == cell_keys(vb, ax):
            shared.append(f"- {ax}: {_fmt(va)}")
        else:
            diffs.append(f"- {ax}: A = {_fmt(va)} | B = {_fmt(vb)}")
    lines.append("Two condition sets from the same table are compared; they are identical except where shown.")
    if shared:
        lines.append("Shared by A and B:")
        lines += shared
    lines.append("Differences:")
    lines += diffs if diffs else ["- (none recorded)"]
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines) + "\n\n" + PAIR_INSTR}]


ANCHOR_INSTR = (
    "Treat condition set 0 as the reference point. For every other option, estimate the change in yield "
    "(yield points, -100 to 100) relative to set 0 that the listed change(s) would cause for this reaction, "
    "using your chemical knowledge; a negative number means the option is worse than set 0. "
    'Respond with JSON only, no explanation: {"deltas": [d1, d2, ...]} with exactly %d numbers in option order.'
)


def anchored_messages(it, anchor: int, axes) -> tuple[list[dict], list[int]]:
    """One call: anchor option shown fully, all others as deviations. Returns messages and option order."""
    lines = context_lines(it)
    lines.append("Condition set 0 (reference point):")
    lines += [f"- {ax}: {_fmt(it.options[anchor].get(ax, []))}" for ax in axes]
    others = [j for j in range(it.n) if j != anchor]
    lines.append("Other options, written as changes relative to set 0:")
    for k, j in enumerate(others, 1):
        d = diff_axes(it.options[anchor], it.options[j], axes)
        desc = "; ".join(f"{ax}: {_fmt(it.options[anchor].get(ax, []))} -> {_fmt(it.options[j].get(ax, []))}" for ax in d)
        lines.append(f"Option {k}: {desc if desc else 'identical to set 0'}")
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": "\n".join(lines) + "\n\n" + ANCHOR_INSTR % len(others)}]
    return msgs, others


REF_PAIR_INSTR = (
    "Entry R was actually run and gave the outcome shown. Condition set B differs from R only where shown. "
    "Predict the yield (0-100; for a stereoselective reaction the overall usefulness) of the product under B. "
    'Respond with JSON only, no explanation: {"yield_B": y}.'
)


def ref_pair_messages(it, ref: dict, opt_b: dict, axes) -> list[dict]:
    lines = context_lines(it)
    ra = ref_as_option(ref, axes)
    shared, diffs = [], []
    for ax in axes:
        va, vb = ra.get(ax, []), opt_b.get(ax, [])
        if cell_keys(va, ax) == cell_keys(vb, ax):
            shared.append(f"- {ax}: {_fmt(va)}")
        else:
            diffs.append(f"- {ax}: R = {_fmt(va)} | B = {_fmt(vb)}")
    y = ref_yield(ref)
    oc = ref.get("outcome", {}) or {}
    ocs = ", ".join(f"{k}={v}" for k, v in oc.items() if v is not None)
    lines.append(f"Entry R (run, observed outcome: {ocs}; usefulness on the 0-100 scale: {y:.0f}).")
    if shared:
        lines.append("Shared by R and B:")
        lines += shared
    lines.append("Differences:")
    lines += diffs if diffs else ["- (none recorded)"]
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines) + "\n\n" + REF_PAIR_INSTR}]


# --------------------------------------------------------------------------------------
# LLM access (cached; cache-only mode for zero-cost re-analysis)
# --------------------------------------------------------------------------------------
class Client:
    def __init__(self):
        self.llm = LLM()

    def cached(self, name: str, messages: list, *, max_tokens=None, temperature=None, seed=0, extra=None):
        """Return the cached text or None, never calling the network."""
        provider, model, think_extra = model_spec(name)
        params = dict(think_extra)
        if extra:
            params.update(extra)
        if max_tokens:
            params["max_tokens"] = max_tokens
        if temperature is not None:
            params["temperature"] = temperature
        key = LLM.key_for(provider, model, messages, {**params, "_seed": seed})
        row = self.llm._get(key)
        return row[0] if row is not None else None

    def run(self, name: str, jobs: list[dict], workers=None, label=""):
        import time
        t0 = time.time()
        res = self.llm.batch(name, jobs, workers=workers,
                             progress=lambda d, n: print(f"  [{label}] {d}/{n} ({time.time()-t0:.0f}s)", flush=True))
        cost = sum(r.cost_usd or 0.0 for r in res if not r.cached)
        toks_in = sum((r.usage or {}).get("prompt_tokens", 0) for r in res)
        toks_out = sum((r.usage or {}).get("completion_tokens", 0) for r in res)
        nerr = sum(1 for r in res if r.error)
        print(f"  [{label}] {len(res)} calls, new cost ${cost:.3f}, tokens in {toks_in} out {toks_out}, errors {nerr}", flush=True)
        return res

    def spend(self):
        return self.llm.spend()


def parse_prior(text: str, n: int):
    d = extract_json(text)
    if not d or not isinstance(d.get("yields"), list) or len(d["yields"]) != n:
        return None
    try:
        return [max(0.0, min(100.0, float(v))) for v in d["yields"]]
    except (TypeError, ValueError):
        return None


def parse_pair(text: str):
    d = extract_json(text)
    if not d:
        return None
    try:
        p = float(d.get("prob_B_higher"))
        dd = float(d.get("yield_B_minus_A", 0.0))
    except (TypeError, ValueError):
        return None
    return max(0.0, min(1.0, p)), max(-100.0, min(100.0, dd))


def parse_deltas(text: str, n: int):
    d = extract_json(text)
    if not d or not isinstance(d.get("deltas"), list) or len(d["deltas"]) != n:
        return None
    try:
        return [max(-100.0, min(100.0, float(v))) for v in d["deltas"]]
    except (TypeError, ValueError):
        return None


def parse_yield(text: str):
    d = extract_json(text)
    if not d:
        return None
    try:
        return max(0.0, min(100.0, float(d.get("yield_B"))))
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------------------
def hodge_potentials(n: int, edges: list[tuple[int, int, float, float]], anchors: dict[int, float] | None = None,
                     prior: np.ndarray | None = None, mu: float = 0.0) -> np.ndarray:
    """Least-squares potentials phi (length n) from edge differences.

    edges: (i, j, d, w) meaning phi_j - phi_i ~ d with weight w.
    anchors: node -> fixed potential (known outcomes) enforced with a large weight.
    prior/mu: optional ridge towards a prior estimate (weight mu).
    Unconnected components without anchors are pinned to their prior mean (or 0).
    """
    A, b, w = [], [], []
    for i, j, d, wt in edges:
        row = np.zeros(n)
        row[j] += 1.0
        row[i] -= 1.0
        A.append(row); b.append(d); w.append(wt)
    for k, v in (anchors or {}).items():
        row = np.zeros(n); row[k] = 1.0
        A.append(row); b.append(v); w.append(1e4)
    if prior is not None and mu > 0:
        for k in range(n):
            row = np.zeros(n); row[k] = 1.0
            A.append(row); b.append(float(prior[k])); w.append(mu)
    if not A:
        return np.zeros(n) if prior is None else np.asarray(prior, float)
    A = np.asarray(A); b = np.asarray(b); w = np.sqrt(np.asarray(w))
    # tiny ridge for identifiability of components with neither anchor nor prior
    Ar = np.vstack([A * w[:, None], 1e-3 * np.eye(n)])
    br = np.concatenate([b * w, np.zeros(n)])
    phi, *_ = np.linalg.lstsq(Ar, br, rcond=None)
    return phi


def bt_scores(n: int, comps: list[tuple[int, int, float]], iters: int = 200) -> np.ndarray:
    """Bradley-Terry log-strengths from soft pairwise outcomes (i, j, p_j_beats_i) via MM updates."""
    wins = np.zeros((n, n))
    for i, j, p in comps:
        wins[j, i] += p
        wins[i, j] += 1.0 - p
    s = np.ones(n)
    for _ in range(iters):
        new = np.zeros(n)
        for a in range(n):
            num = wins[a].sum()
            den = sum((wins[a, c] + wins[c, a]) / (s[a] + s[c]) for c in range(n) if c != a)
            new[a] = num / den if den > 0 else s[a]
        new = np.maximum(new, 1e-6)
        new /= np.exp(np.mean(np.log(new)))
        if np.max(np.abs(np.log(new) - np.log(s))) < 1e-6:
            s = new
            break
        s = new
    return np.log(s)


def argmax_tb(v: np.ndarray, tiebreak: np.ndarray | None = None) -> int:
    v = np.asarray(v, float)
    tied = np.flatnonzero(v >= v.max() - 1e-9)
    if len(tied) > 1 and tiebreak is not None:
        return int(tied[np.argmax(np.asarray(tiebreak)[tied])])
    return int(tied[0])


def paired(recs, a, b, by="paper"):
    m, (lo, hi), n = stream.paired_ci(recs, a, b, by=by)
    return m, lo, hi, n


def fmt_ci(recs, a, b, by="paper"):
    m, lo, hi, n = paired(recs, a, b, by)
    return f"{m:+.3f} [{lo:+.3f},{hi:+.3f}] (n={n})"


def subset_hash(s: str) -> float:
    return int(hashlib.sha256(s.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def pick_subset(items, frac: float, salt: str = "bsA"):
    """Paper-level deterministic subsample (keeps all questions of a sampled paper)."""
    return [it for it in items if subset_hash(f"{salt}|{it.doi}") < frac]
