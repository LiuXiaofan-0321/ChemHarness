"""Brainstorm B v6, experiment 2a: elicit attribute-VALUE similarity per condition axis (no yields asked).

For each table and each condition axis, one prompt asks which values of each substrate attribute behave
alike for that axis (e.g. for the ligand ranking in the Suzuki table: is the triflate electrophile more like
the bromide, the iodide or the chloride?), as a pairwise 0-1 similarity over values, plus a 0-1 importance
of the attribute for that axis. Three samples per prompt (T = 0 / 0.3 / 0.6), averaged downstream.
Variants: named (value and option names + SMILES) | masked (SMILES only, neutral labels).
Output: runs/results/brainstorm_B/valsim/<model>__<variant>__<table>.json
Usage: .venv/bin/python -I scripts/brainstorm_B/elicit_valsim.py --models glm-4.7 glm-4.5-air --workers 3
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte_data as H  # noqa: E402
from elicit import SYSTEM, REACTION, axis_lists  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402

OUT = H.ROOT / "runs" / "results" / "brainstorm_B"
VS_ATTRS = {"SUZUKI": ["leaving_group", "boron_species"], "BH": ["halogen", "arene"]}
ATTR_DESC = {"leaving_group": "the electrophile's leaving group at the quinoline 6-position",
             "boron_species": "the form of the boron group on the nucleophile",
             "halogen": "the halogen of the aryl halide",
             "arene": "the arene of the aryl halide"}
TEMPS = (0.0, 0.3, 0.6)
# masked value labels: prefixes chosen not to collide with option labels (L/B/S/A + index)
MASK_PREFIX = {"leaving_group": "E", "boron_species": "N", "halogen": "X", "arene": "R"}

TEMPLATE = """Several high-throughput screening campaigns were run for the same reaction type over the same grid of conditions; the campaigns differ only in the substrates.

Reaction type: {reaction}

Condition grid (identical in all campaigns):
{grid}

Substrate attributes that differ between campaigns, and their values:
{attrs}

Focus on ONE condition axis: {axis}.

Question: for each substrate attribute, which of its values behave alike for the {axis} axis? Two values behave alike when two campaigns that differ only in this attribute (one value versus the other) would show the same ranking of the {axis} options. For every pair of values give a similarity from 0 to 1 (1 = the same {axis} ranking is expected under both values; 0 = the {axis} ranking under one value says nothing about the ranking under the other). Also give each attribute an importance from 0 to 1 (how strongly the {axis} ranking depends on this attribute at all). Do not predict yields.

Return exactly this JSON object and nothing else:
{keys}"""


def value_table(cs: list, table: str, variant: str) -> dict:
    """attr -> list of (value, label, description) in a fixed order."""
    out = {}
    for q in VS_ATTRS[table]:
        vals = sorted({c.context[q] for c in cs})
        rows = []
        for i, v in enumerate(vals):
            members = [c for c in cs if c.context[q] == v]
            if table == "SUZUKI":
                role = "electrophile" if q == "leaving_group" else "nucleophile"
                smi = sorted({c.context[f"{role}_smiles"] for c in members})
                name = sorted({c.context[role] for c in members})
                desc = f"{role} {'; '.join(smi)}"
                if variant == "named":
                    desc = f"{role} {'; '.join(name)} ({'; '.join(smi)})"
            else:
                smi = sorted({c.context["aryl_halide_smiles"] for c in members})
                desc = "aryl halides " + "; ".join(smi)
                if variant == "named":
                    desc = "aryl halides " + "; ".join(f"{c.context['aryl_halide']} ({c.context['aryl_halide_smiles']})" for c in members)
            label = v if variant == "named" else f"{MASK_PREFIX[q]}{i + 1}"
            rows.append((v, label, desc))
        out[q] = rows
    return out


def messages(cs: list, table: str, variant: str, axis: str) -> tuple[list, dict]:
    vt = value_table(cs, table, variant)
    lines = []
    for q, rows in vt.items():
        lines.append(f"- {q} ({ATTR_DESC[q]}):")
        for v, lab, desc in rows:
            lines.append(f"    {lab}: {desc}")
    parts = []
    for q, rows in vt.items():
        pk = ", ".join(f'"{a[1]}|{b[1]}": <0-1>' for a, b in itertools.combinations(rows, 2))
        parts.append(f'"{q}": {{"importance": <0-1>, "similarity": {{{pk}}}}}')
    keys = "{" + ", ".join(parts) + ', "reason": "<two or three sentences>"}'
    user = TEMPLATE.format(reaction=REACTION[table], grid=axis_lists(cs[0], variant), attrs="\n".join(lines), axis=axis,
                           keys=keys)
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], vt


def parse(text: str, vt: dict) -> dict | None:
    d = extract_json(text)
    if not d:
        return None
    out = {}
    try:
        for q, rows in vt.items():
            imp = max(0.0, min(1.0, float(d[q]["importance"])))
            sims = d[q]["similarity"]
            S = {}
            for a, b in itertools.combinations(rows, 2):
                k1, k2 = f"{a[1]}|{b[1]}", f"{b[1]}|{a[1]}"
                val = sims.get(k1, sims.get(k2))
                S[f"{a[0]}|{b[0]}"] = max(0.0, min(1.0, float(val)))
            out[q] = {"importance": imp, "sim": S}
    except (KeyError, TypeError, ValueError):
        return None
    out["reason"] = str(d.get("reason", ""))[:600]
    return out


def run(model: str, variant: str, table: str, llm: LLM, workers: int) -> float:
    cs = H.suzuki_campaigns() if table == "SUZUKI" else H.bh_campaigns()
    (OUT / "valsim").mkdir(parents=True, exist_ok=True)
    jobs, keys = [], []
    for axis in cs[0].axes:
        msgs, vt = messages(cs, table, variant, axis)
        for si, temp in enumerate(TEMPS):
            jobs.append(dict(messages=msgs, tag=f"bB_valsim_{table}_{variant}", max_tokens=900, temperature=temp, seed=si,
                             json_mode=True))
            keys.append((axis, si, vt))
    res = llm.batch(model, jobs, workers=workers)
    out, cost, n_ok = {}, 0.0, 0
    for (axis, si, vt), r, job in zip(keys, res, jobs):
        p = parse(r.text, vt)
        if p is None and not r.error:
            r2 = llm.chat(model, job["messages"], tag=job["tag"] + "_retry", max_tokens=900, temperature=job["temperature"],
                          seed=100 + si, json_mode=True)
            cost += (r2.cost_usd or 0.0) if not r2.cached else 0.0
            p = parse(r2.text, vt)
            r = r2 if p is not None else r
        cost += (r.cost_usd or 0.0) if not r.cached else 0.0
        n_ok += p is not None
        out.setdefault(axis, {})[str(si)] = {"parsed": p, "error": r.error, "raw": r.text[:1500],
                                             "model_reported": r.model_reported}
    vt = value_table(cs, table, variant)
    (OUT / "valsim" / f"{model}__{variant}__{table}.json").write_text(json.dumps(
        {"model": model, "variant": variant, "table": table, "attrs": VS_ATTRS[table],
         "values": {q: [v for v, _, _ in rows] for q, rows in vt.items()}, "n_calls": len(jobs), "n_parsed": n_ok,
         "new_cost_usd": cost, "samples": out}, indent=1, ensure_ascii=False))
    print(f"{model:14s} {variant:7s} {table:7s} valsim: parsed {n_ok}/{len(jobs)}  new spend ${cost:.4f} (~CNY {cost * 7.2:.3f})",
          flush=True)
    return cost


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["glm-4.7", "glm-4.5-air"])
    ap.add_argument("--variants", nargs="+", default=["named", "masked"])
    ap.add_argument("--tables", nargs="+", default=["SUZUKI", "BH"])
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--show-prompt", action="store_true")
    args = ap.parse_args()
    if args.show_prompt:
        for tb in args.tables:
            cs = H.suzuki_campaigns() if tb == "SUZUKI" else H.bh_campaigns()
            for v in args.variants:
                print(f"===== {tb} {v} ligand\n" + messages(cs, tb, v, cs[0].axes[0])[0][1]["content"])
        return
    assert args.workers <= 3
    llm = LLM()
    total = 0.0
    for m in args.models:
        assert not m.startswith("deepseek"), "DeepSeek has no balance: do not call it"
        for tb in args.tables:
            for v in args.variants:
                total += run(m, v, tb, llm, args.workers)
    print(f"total new spend this run: ${total:.4f} (~CNY {total * 7.2:.3f})")
    for row in llm.spend():
        if row[0] == "zhipu" and row[1] in args.models:
            print("cumulative cache spend", row)


if __name__ == "__main__":
    main()
