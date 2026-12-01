"""Layer 1 — Design compiler.

Turns a free-text screening question (RxnOptBench item) into a typed factorial design:
  * identity resolution: each cell becomes a set of identity keys — InChIKey block 1 when the
    SMILES parses, otherwise a normalised name; temperature / time / light / pressure cells become
    parsed numbers ("467 nm light irradiation" == "467 nm, 44 W Kessil"); absence markers become
    "<absent>";
  * design graph: candidates and measured precedent rows are nodes; the distance between two
    nodes is the number of factors on which they differ;
  * design centre (medoid): the candidate that shares the most factor levels with the other
    candidates. In a one-factor-at-a-time table this is the authors' standard condition set.

Nothing here reads answers, ids or DOIs. Ported from scripts/brainstorm_A/common.py (identical
logic; tests/test_design_repro.py checks that the published numbers are reproduced).
"""
from __future__ import annotations

import numpy as np

from . import features as F
from . import rxnopt
from .types import Condition, Design, Level, Observation

NUMERIC_AXES = ("temperature", "time", "light", "pressure")


# ----------------------------------------------------------------------------- identity resolution
def _numeric_key(axis_type: str, content: str) -> str | None:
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
    except Exception:  # noqa: BLE001 - unparseable text falls back to the name key
        return None
    return None


def resolve_level(vals: list[tuple[str, str]], axis: str) -> Level:
    """Map the (content, SMILES) entries of one cell to a set of identity keys."""
    if not vals:
        return frozenset({"<empty>"})
    at = F.axis_type(axis)
    out = set()
    for content, smiles in vals:
        if F.is_absent_text(content):
            out.add("<absent>")
            continue
        nk = _numeric_key(at, content) if at in NUMERIC_AXES else None
        out.add(nk if nk else F.identity_key(axis, content, smiles))
    return frozenset(out)


def raw_level(vals: list[tuple[str, str]], axis: str) -> Level:
    """Ablation: no identity resolution, the raw strings are the level."""
    return frozenset({c.strip().lower() for c, _ in vals} or {"<empty>"})


# ----------------------------------------------------------------------------- outcomes of precedent rows
def precedent_value(ref: dict) -> float | None:
    """Outcome of a precedent row on the 0-100 scale used in the prompts (yield x selectivity factor)."""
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


# ----------------------------------------------------------------------------- compiler
class DesignCompiler:
    """Compile RxnOptBench items (and their precedent rows) into Design objects."""

    def __init__(self, resolve: bool = True):
        self.level_fn = resolve_level if resolve else raw_level

    @staticmethod
    def varying_factors(it: rxnopt.Item) -> tuple[str, ...]:
        return tuple(ax for ax in it.varying_keys if any(ax in o for o in it.options))

    def condition(self, cells: dict, factors) -> Condition:
        return Condition(tuple((f, self.level_fn(cells.get(f, []), f)) for f in factors))

    def compile(self, it: rxnopt.Item, with_precedents: bool = True) -> Design:
        factors = self.varying_factors(it)
        cands = [self.condition(it.options[j], factors) for j in range(it.n)]
        obs = []
        if with_precedents:
            for ref in it.refs:
                v = precedent_value(ref)
                if v is None:
                    continue
                conds = ref.get("conditions", {})
                cells = {f: rxnopt._vals(conds.get(f)) for f in factors}
                obs.append(Observation(self.condition(cells, factors), v, campaign=it.doi,
                                       meta={"source_entry": ref.get("source_entry")}))
        kind = "single" if it.subset.startswith("single") else "all"
        return Design(factors, cands, obs, campaign=it.doi, kind=kind)


# ----------------------------------------------------------------------------- design-graph statistics
def centre_scores(design: Design) -> np.ndarray:
    """Number of (factor, level) cells each candidate shares with every other candidate."""
    c = design.candidates
    sc = np.zeros(len(c))
    for j in range(len(c)):
        for k in range(len(c)):
            if k != j:
                sc[j] += sum(c[j][f] == c[k][f] for f in design.factors)
    return sc


def design_centre(design: Design, tiebreak: np.ndarray | None = None) -> tuple[int, bool]:
    """(index of the design centre, is it unique?). Ties are broken by `tiebreak` (e.g. the LLM prior)."""
    sc = centre_scores(design)
    tied = np.flatnonzero(sc >= sc.max() - 1e-9)
    if len(tied) == 1:
        return int(tied[0]), True
    if tiebreak is not None:
        return int(tied[np.argmax(np.asarray(tiebreak)[tied])]), False
    return int(tied[0]), False


def matches(design: Design, obs: Observation) -> list[int]:
    """Candidates at exactly the same levels as a measured row (distance 0 on the varying factors)."""
    return [j for j, c in enumerate(design.candidates) if c.distance(obs.condition) == 0]
