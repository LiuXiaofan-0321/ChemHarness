"""RxnOptBench loader and prompt rendering.

Only the multiple-choice subsets are used. Each Item is one question: a reaction,
fixed conditions, and 2-35 candidate condition sets ("options") with their
relative utility (best option = 1.0). Item ids and DOIs are never shown to the
model.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "rxnoptbench"

SUBSETS = {
    "single": "multiple_choice_single_varying",
    "all": "multiple_choice_all_varying",
    "single_ref": "multiple_choice_single_varying_reference",
    "single_refctl": "multiple_choice_single_varying_reference_control",
    "all_ref": "multiple_choice_all_varying_reference",
    "all_refctl": "multiple_choice_all_varying_reference_control",
}

Value = tuple[str, str]  # (content, SMILES)


@dataclass
class Item:
    id: str
    subset: str
    doi: str
    table_id: str
    target_key: str | None
    varying_keys: list[str]
    reactants: list[Value]
    products: list[Value]
    constant: dict[str, list[Value]]
    fixed: dict[str, list[Value]]
    options: list[dict[str, list[Value]]]
    rel: list[float]
    answer: list[int]
    refs: list[dict] = field(default_factory=list)
    tax: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.options)


def _vals(lst) -> list[Value]:
    return [(x.get("content", ""), x.get("SMILES", "") or "") for x in (lst or [])]


def _cond(d) -> dict[str, list[Value]]:
    return {k: _vals(v) for k, v in (d or {}).items()}


def load_taxonomy() -> dict[str, dict]:
    p = RAW / "analysis/chemical_coverage/formal_v2/outputs/final_results_human_reviewed.jsonl"
    out = {}
    for line in open(p):
        r = json.loads(line)
        c = r.get("classification", {})
        out[r["table_id"]] = {
            "primary": c.get("primary_transformation", "UNCERTAIN"),
            "energy": c.get("energy_sources", []),
            "catalyst": c.get("catalyst_classes", []),
            "bonds": c.get("bond_changes", []),
            "radical": c.get("radical_mechanism", "UNCERTAIN"),
        }
    return out


def load(subsets=("single", "all"), drop_biocatalysis: bool = True) -> list[Item]:
    tax = load_taxonomy()
    items = []
    for s in subsets:
        for line in open(RAW / "data/jsonl" / f"{SUBSETS[s]}.jsonl"):
            r = json.loads(line)
            m = r["meta"]
            t = tax.get(m["parent_table_id"], {})
            if drop_biocatalysis and "BIOCATALYSIS" in t.get("catalyst", []):
                continue
            inp = r["input"]
            items.append(Item(
                id=r["id"], subset=s, doi=m["doi"], table_id=m["parent_table_id"],
                target_key=r.get("target_key"), varying_keys=r.get("varying_keys") or [],
                reactants=_vals(inp.get("reactants")), products=_vals(inp.get("products")),
                constant=_cond(inp.get("constant_conditions")), fixed=_cond(inp.get("fixed_conditions")),
                options=[_cond(o) for o in r["options"]],
                rel=[float(x) for x in m["option_relative_scores"]],
                answer=list(r["answer"]),
                refs=inp.get("reference_conditions") or [],
                tax=t,
            ))
    return items


def _fmt_vals(vs: list[Value], smiles: bool = True) -> str:
    parts = []
    for c, s in vs:
        if smiles and s and len(s) <= 120 and s != c:
            parts.append(f"{c} [{s}]")
        else:
            parts.append(c)
    return " + ".join(parts) if parts else "none"


def _fmt_conds(d: dict[str, list[Value]]) -> list[str]:
    return [f"- {k}: {_fmt_vals(v)}" for k, v in d.items()]


def render_question(it: Item, with_refs: bool = False) -> str:
    """Text shared by all prompts that show the question (no ids, no DOI, no outcomes)."""
    lines = ["Reaction from a condition-screening table in a recent organic-chemistry paper."]
    lines.append("Reactants: " + "; ".join(_fmt_vals([v]) for v in it.reactants))
    lines.append("Product: " + "; ".join(_fmt_vals([v]) for v in it.products))
    fixed = {**it.constant, **it.fixed}
    if fixed:
        lines.append("Conditions held fixed:")
        lines += _fmt_conds(fixed)
    if with_refs and it.refs:
        lines.append("Previously run entries from the same screening table (conditions and observed outcome):")
        for j, ref in enumerate(it.refs, 1):
            conds = ref.get("conditions", {})
            var = {k: v for k, v in conds.items() if k in set(it.varying_keys)} or conds
            desc = "; ".join(f"{k}={_fmt_vals(_vals(v), smiles=False)}" for k, v in var.items())
            oc = ref.get("outcome", {})
            ocs = ", ".join(f"{k}={v}" for k, v in oc.items() if v is not None)
            lines.append(f"  R{j}: {desc} -> {ocs}")
    lines.append(f"The candidate condition sets differ in: {', '.join(it.varying_keys)}.")
    for i, o in enumerate(it.options, 1):
        desc = "; ".join(f"{k} = {_fmt_vals(v)}" for k, v in o.items())
        lines.append(f"Option {i}: {desc}")
    return "\n".join(lines)


PRIOR_INSTR = (
    "For every option, estimate the yield (0-100) you expect for the product under that option, "
    "using your chemical knowledge. If the reaction is stereoselective, score overall usefulness "
    "(yield weighted by selectivity) on the same 0-100 scale. Then give the number of the option you "
    "expect to be best.\nRespond with JSON only, no explanation: "
    '{"yields": [y1, y2, ...], "best": k} with exactly %d numbers in option order.'
)


def prior_messages(it: Item, with_refs: bool = False) -> list[dict]:
    return [
        {"role": "system", "content": "You are an expert synthetic organic chemist."},
        {"role": "user", "content": render_question(it, with_refs) + "\n\n" + PRIOR_INSTR % it.n},
    ]
