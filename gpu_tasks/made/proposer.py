"""Candidate proposers for MADE: the LLM (one call per round, ~20 scored candidates) and a stub.

The LLM sees the chemical system, the known (meta)stable phases (H0 after
oracle re-evaluation), the outcomes of this episode's oracle queries, an
optional block of retrieved notes from earlier systems (retrieval baseline
only), and a menu of prototypes. It returns JSON candidates
{prototype, decoration, p_stable}. p_stable is the prior that the policy
corrects; nothing else the LLM says is used for selection.
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from pymatgen.core import Element

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from gpu_tasks.made import prototypes as P  # noqa: E402

SYSTEM_PROMPT = (
    "You are an expert solid-state chemist running a closed-loop search for new inorganic crystals. "
    "An oracle (a machine-learned interatomic potential with full structure relaxation) computes the energy of "
    "any structure you propose; a structure counts as a discovery if it is within 0.1 eV/atom of the current "
    "convex hull, is not already known, and was not proposed before. Oracle calls are expensive, so your "
    "probability estimates matter: be calibrated. Answer with one JSON object only."
)

USER_TEMPLATE = """Chemical system: {system} (allowed elements: {elements}). At most {max_atoms} atoms per primitive cell.
Oracle budget left in this campaign: {budget_left} queries.

Known (meta)stable phases at the start of the campaign (on or within 0.1 eV/atom of the hull):
{known}

Oracle results so far in this campaign (most recent last):
{history}
{notes}
Prototype menu. Decorate a prototype by assigning one allowed element to EVERY label listed for it.
Labels (A, B, C, X, S1, ...) are placeholders only: X does not have to be an anion. The same element
may fill several labels; prefer using at least two different elements:
{menu}

Propose exactly {n} distinct candidates that are NOT among the results above and NOT simple copies of
the known phases. For each, give p_stable = your probability (0 to 1) that the relaxed structure will be a
new discovery (within 0.1 eV/atom of the hull and structurally novel).

Return JSON only, in this format:
{{"candidates": [{{"prototype": "L1_2_Cu3Au", "decoration": {{"A": "Al", "B": "Li"}}, "p_stable": 0.35}}]}}"""


@dataclass
class Candidate:
    proto_id: str
    decoration: dict
    p_stable: float
    structure: object = None
    family: str = ""
    spacegroup: str = ""
    source: str = ""
    features: dict = field(default_factory=dict)
    key: str = ""
    origin: str = "llm"  # llm | stub | fallback

    def label(self) -> str:
        deco = ",".join(f"{k}={v}" for k, v in sorted(self.decoration.items()))
        return f"{self.proto_id}[{deco}]"


def decoration_key(proto_id: str, decoration: dict) -> str:
    return proto_id + "|" + ",".join(f"{k}={v}" for k, v in sorted(decoration.items()))


def _clamp_p(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if v > 1.0:
        v = v / 100.0  # tolerate percentages
    return min(max(v, 0.0), 1.0)


def parse_candidates(obj: dict | None, elements: list[str], h0_ids: set[str]) -> tuple[list[Candidate], int]:
    """Parse the model's JSON into Candidates; returns (valid, n_rejected_at_parse)."""
    if not obj or not isinstance(obj.get("candidates"), list):
        return [], 0
    out, bad, seen = [], 0, set()
    for c in obj["candidates"]:
        if not isinstance(c, dict):
            bad += 1
            continue
        pid = str(c.get("prototype", "")).strip()
        deco = c.get("decoration")
        p = _clamp_p(c.get("p_stable"))
        if (pid not in P.BY_ID and pid not in h0_ids) or not isinstance(deco, dict) or p is None:
            bad += 1
            continue
        deco = {str(k).strip(): str(v).strip() for k, v in deco.items()}
        if any(v not in elements for v in deco.values()):
            bad += 1
            continue
        k = decoration_key(pid, deco)
        if k in seen:
            bad += 1
            continue
        seen.add(k)
        out.append(Candidate(pid, deco, p))
    return out, bad


class LLMProposer:
    def __init__(self, model: str, cache_path: Path, temperature: float = 0.7, max_tokens: int = 4000,
                 retries: int = 2):
        from chemharness.llm import LLM, extract_json  # noqa: PLC0415

        self.llm = LLM(cache_path=Path(cache_path))
        self.extract_json = extract_json
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.retries = retries

    def propose(self, ctx: dict, n: int, seed_key: str) -> tuple[list[Candidate], dict]:
        user = build_user_prompt(ctx, n)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]
        meta = {"calls": [], "prompt_chars": len(user)}
        thinking = ":" in self.model and not self.model.endswith(":nothink")
        for attempt in range(self.retries + 1):
            seed = int(hashlib.sha1(f"{seed_key}|{attempt}".encode()).hexdigest()[:8], 16)
            t0 = time.time()
            res = self.llm.chat(self.model, messages, tag="made_propose", seed=seed, json_mode=True,
                                max_tokens=None if thinking else self.max_tokens,
                                temperature=None if thinking else self.temperature)
            call = {"attempt": attempt, "cached": res.cached, "usage": res.usage, "cost_usd": res.cost_usd,
                    "model_reported": res.model_reported, "error": res.error, "seconds": round(time.time() - t0, 2)}
            obj = self.extract_json(res.text) if not res.error else None
            cands, bad = parse_candidates(obj, ctx["elements"], {t.id for t in ctx["h0"]})
            call.update({"n_parsed": len(cands), "n_bad": bad})
            meta["calls"].append(call)
            if cands:
                for c in cands:
                    c.origin = "llm"
                return cands, meta
        return [], meta


class StubProposer:
    """Random decorations with a hash-based p_stable. For tests and dry runs without an API key."""

    def __init__(self, seed: int = 0):
        self.seed = seed

    def propose(self, ctx: dict, n: int, seed_key: str) -> tuple[list[Candidate], dict]:
        rng = random.Random(f"{self.seed}|{seed_key}")
        els = ctx["elements"]
        menu = [(p.id, p.labels) for p in P.BUILTIN] + [(t.id, t.labels) for t in ctx["h0"]]
        out, seen = [], set()
        for _ in range(n * 10):
            pid, labels = rng.choice(menu)
            deco = {lab: rng.choice(els) for lab in labels}
            if len(set(deco.values())) < min(2, len(els)) and len(labels) > 1:
                continue
            k = decoration_key(pid, deco)
            if k in seen:
                continue
            seen.add(k)
            out.append(Candidate(pid, deco, round(rng.random() * 0.6, 3), origin="stub"))
            if len(out) >= n:
                break
        return out, {"calls": [], "stub": True}


def build_user_prompt(ctx: dict, n: int) -> str:
    hist = ctx.get("history_lines") or ["(none yet)"]
    notes = ""
    if ctx.get("notes"):
        notes = ("\nNotes from earlier campaigns in other chemical systems (outcomes the oracle returned):\n"
                 + "\n".join(ctx["notes"]) + "\n")
    known = ctx.get("known") or ["(only the elements)"]
    return USER_TEMPLATE.format(
        system=ctx["system"], elements=", ".join(ctx["elements"]), max_atoms=ctx.get("max_atoms", 20),
        budget_left=ctx["budget_left"], known="\n".join(f"- {k}" for k in known[:60]),
        history="\n".join(hist[-ctx.get("max_history", 50):]), notes=notes,
        menu="\n".join(P.menu_lines(ctx["elements"], ctx["h0"])), n=n,
    )


def history_line(i: int, cand: Candidate, obs: dict) -> str:
    tag = []
    if obs.get("is_stable"):
        tag.append("STABLE")
    if obs.get("is_newly_discovered"):
        tag.append("NOVEL")
    return (f"#{i} {cand.label()} -> {obs.get('reduced_formula')} e_above_hull={obs.get('e_above_hull', float('nan')):.3f} "
            f"eV/atom {'[' + ', '.join(tag) + ']' if tag else ''}").rstrip()


def realise(c: Candidate, h0_by_id: dict, max_atoms: int = 20) -> str | None:
    """Build the structure for a candidate in place. Returns an error string or None."""
    if c.proto_id in P.BY_ID:
        b = P.build_builtin(P.BY_ID[c.proto_id], c.decoration, max_atoms)
    else:
        b = P.build_h0(h0_by_id[c.proto_id], c.decoration, max_atoms)
    if b.structure is None:
        return b.error
    c.structure, c.family, c.spacegroup, c.source = b.structure, b.family, b.spacegroup, b.source
    c.key = P.structure_key(b.structure)
    if b.meta.get("min_dist", 1.0) < 0.5:
        return f"min distance {b.meta['min_dist']:.2f} < 0.5 A"
    return None


def element_note(els) -> str:
    return "-".join(sorted(els, key=lambda e: Element(e).X))


def json_safe(obj):
    return json.loads(json.dumps(obj, default=str))
