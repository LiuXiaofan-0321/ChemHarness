"""Brainstorm B: LLM elicitation for cross-campaign transfer (cached through chemharness.llm).

Two elicitations per (model, variant, table):
  sim     pairwise, AXIS-WISE transferability: for target campaign A and completed campaign B, how well
          does the ranking of options on each condition axis transfer from B to A? (0..1 per axis)
          -> runs/results/brainstorm_B/sim/<model>__<variant>__<table>.json
  axis    per-campaign per-option axis scores (as in the E1 pilot) for the 'LLM prior only' baseline
          -> runs/results/brainstorm_B/axis/<model>__<variant>__<table>.json
Variants: named (names + SMILES) | masked (SMILES only; reagents as neutral labels).

Usage: .venv/bin/python -I scripts/brainstorm_B/elicit.py --models deepseek-flash --tables SUZUKI BH
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte_data as H  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402

OUT = H.ROOT / "runs" / "results" / "brainstorm_B"
SYSTEM = ("You are an expert synthetic organic chemist specialising in palladium-catalysed cross-coupling "
          "and high-throughput reaction optimisation. Reply with one JSON object only.")

REACTION = {
    "SUZUKI": "Pd-catalysed Suzuki-Miyaura coupling of a 6-substituted quinoline electrophile with an "
              "N-THP-protected methylindazolyl boron nucleophile (nanomole-scale HTE plate)",
    "BH": "Pd-catalysed Buchwald-Hartwig amination of an aryl halide with p-toluidine in DMSO, with one "
          "isoxazole additive present in every well",
}


def substrates(c: H.Campaign, variant: str) -> str:
    if c.table == "SUZUKI":
        e, es = c.context["electrophile"], c.context["electrophile_smiles"]
        n, ns = c.context["nucleophile"], c.context["nucleophile_smiles"]
        if variant == "named":
            return f"electrophile {e} ({es}); nucleophile {n} ({ns})"
        return f"electrophile {es}; nucleophile {ns}"
    e, es = c.context["aryl_halide"], c.context["aryl_halide_smiles"]
    if variant == "named":
        return f"aryl halide {e} ({es}); amine {c.context['amine']} ({c.context['amine_smiles']})"
    return f"aryl halide {es}; amine {c.context['amine_smiles']}"


def axis_lists(c: H.Campaign, variant: str) -> str:
    lines = []
    for a in c.axes:
        lv = c.levels(a)
        if variant == "named":
            items = [f"{v} ({c.smiles[v]})" for v in lv]
        else:
            items = [f"{a[0].upper()}{i+1} ({c.smiles[v]})" for i, v in enumerate(lv)]
        lines.append(f"- {a} ({len(lv)} options): " + "; ".join(items))
    return "\n".join(lines)


SIM_TEMPLATE = """Two high-throughput screening campaigns use the same reaction type and exactly the same grid of conditions; they differ only in the substrates.

Reaction type: {reaction}

Condition grid (identical in both campaigns):
{grid}

Campaign A (NEW, about to be optimised): {sub_a}
Campaign B (COMPLETED, all outcomes known): {sub_b}

Question: for each condition axis separately, how well would the ranking of the options observed in campaign B transfer to campaign A? Use 1.0 when the best options for that axis should be the same in both campaigns, 0.0 when campaign B tells us nothing about that axis for campaign A, intermediate values for partial transfer. Think about which substrate differences change the chemistry of each axis; do not simply give one number for all axes unless you believe that is right.

Return exactly this JSON object and nothing else:
{{{keys}, "reason": "<one or two sentences>"}}"""


def sim_messages(t: H.Campaign, s: H.Campaign, variant: str) -> list[dict]:
    keys = ", ".join(f'"{a}": <0-1>' for a in t.axes)
    user = SIM_TEMPLATE.format(reaction=REACTION[t.table], grid=axis_lists(t, variant), sub_a=substrates(t, variant),
                               sub_b=substrates(s, variant), keys=keys)
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


AXIS_TEMPLATE = """Reaction type: {reaction}

Substrates: {sub}

Condition grid:
{grid}

Task: for THESE substrates, score each option of each axis separately on a 0-100 scale: the expected product yield (%) when that option is used, averaged over the choices on the other axes. Use the scale to differentiate the options (higher = better for these substrates).

Return exactly this JSON object and nothing else:
{{{keys}}}"""


def axis_messages(c: H.Campaign, variant: str) -> list[dict]:
    parts = []
    for a in c.axes:
        lv = c.levels(a)
        labs = [v for v in lv] if variant == "named" else [f"{a[0].upper()}{i+1}" for i in range(len(lv))]
        parts.append(f'"{a}": {{' + ", ".join(f'"{l}": <0-100>' for l in labs) + "}")
    user = AXIS_TEMPLATE.format(reaction=REACTION[c.table], sub=substrates(c, variant), grid=axis_lists(c, variant),
                                keys=", ".join(parts))
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def parse_sim(text: str, axes: list) -> dict | None:
    d = extract_json(text)
    if not d:
        return None
    try:
        out = {a: max(0.0, min(1.0, float(d[a]))) for a in axes}
    except (KeyError, TypeError, ValueError):
        return None
    out["reason"] = str(d.get("reason", ""))[:400]
    return out


def parse_axis(text: str, c: H.Campaign, variant: str) -> dict | None:
    d = extract_json(text)
    if not d:
        return None
    out = {}
    try:
        for a in c.axes:
            lv = c.levels(a)
            labs = lv if variant == "named" else [f"{a[0].upper()}{i+1}" for i in range(len(lv))]
            out[a] = {v: max(0.0, min(100.0, float(d[a][l]))) for v, l in zip(lv, labs)}
    except (KeyError, TypeError, ValueError):
        return None
    return out


def run(model: str, variant: str, table: str, llm: LLM, workers: int, do_axis: bool = True):
    cs = H.suzuki_campaigns() if table == "SUZUKI" else H.bh_campaigns()
    byid = {c.id: c for c in cs}
    (OUT / "sim").mkdir(parents=True, exist_ok=True)
    (OUT / "axis").mkdir(parents=True, exist_ok=True)
    # ---- pairwise axis-wise similarity (directed: target t, source s)
    pairs = [(t.id, s.id) for t in cs for s in cs if t.id != s.id]
    jobs = [dict(messages=sim_messages(byid[t], byid[s], variant), tag=f"bB_sim_{table}_{variant}", max_tokens=400,
                 temperature=0.0, seed=0, json_mode=True) for t, s in pairs]
    res = llm.batch(model, jobs, workers=workers)
    sim, n_ok, cost = {}, 0, 0.0
    for (t, s), r, job in zip(pairs, res, jobs):
        sc = parse_sim(r.text, byid[t].axes)
        if sc is None and not r.error:
            r = llm.chat(model, job["messages"], tag=job["tag"] + "_retry", max_tokens=400, temperature=0.0, seed=1)
            sc = parse_sim(r.text, byid[t].axes)
        cost += (r.cost_usd or 0.0) if not r.cached else 0.0
        n_ok += sc is not None
        sim.setdefault(t, {})[s] = {"scores": sc, "error": r.error, "raw": r.text[:600]}
    (OUT / "sim" / f"{model}__{variant}__{table}.json").write_text(json.dumps(
        {"model": model, "variant": variant, "table": table, "axes": cs[0].axes, "n_pairs": len(pairs), "n_parsed": n_ok,
         "new_cost_usd": cost, "sim": sim}, indent=1, ensure_ascii=False))
    print(f"{model:16s} {variant:7s} {table:7s} sim: parsed {n_ok}/{len(pairs)}  new spend ${cost:.4f}", flush=True)
    if not do_axis:
        return
    # ---- per-option axis scores
    jobs = [dict(messages=axis_messages(c, variant), tag=f"bB_axis_{table}_{variant}", max_tokens=1500,
                 temperature=0.0, seed=0, json_mode=True) for c in cs]
    res = llm.batch(model, jobs, workers=workers)
    ax, n_ok, cost = {}, 0, 0.0
    for c, r, job in zip(cs, res, jobs):
        sc = parse_axis(r.text, c, variant)
        if sc is None and not r.error:
            r = llm.chat(model, job["messages"], tag=job["tag"] + "_retry", max_tokens=1500, temperature=0.0, seed=1)
            sc = parse_axis(r.text, c, variant)
        cost += (r.cost_usd or 0.0) if not r.cached else 0.0
        n_ok += sc is not None
        ax[c.id] = {"scores": sc, "error": r.error, "raw": r.text[:600]}
    (OUT / "axis" / f"{model}__{variant}__{table}.json").write_text(json.dumps(
        {"model": model, "variant": variant, "table": table, "n_parsed": n_ok, "new_cost_usd": cost, "axis": ax},
        indent=1, ensure_ascii=False))
    print(f"{model:16s} {variant:7s} {table:7s} axis: parsed {n_ok}/{len(cs)}  new spend ${cost:.4f}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["deepseek-flash"])
    ap.add_argument("--variants", nargs="+", default=["named", "masked"])
    ap.add_argument("--tables", nargs="+", default=["SUZUKI", "BH"])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--no-axis", action="store_true")
    ap.add_argument("--show-prompt", action="store_true")
    args = ap.parse_args()
    if args.show_prompt:
        cs = H.suzuki_campaigns()
        print(sim_messages(cs[0], cs[1], "named")[1]["content"])
        print("\n=====\n" + axis_messages(cs[0], "masked")[1]["content"])
        return
    llm = LLM()
    for m in args.models:
        w = args.workers if m.startswith("deepseek") else 2
        for tb in args.tables:
            for v in args.variants:
                run(m, v, tb, llm, w, do_axis=not args.no_axis)
    for row in llm.spend():
        if row[0] == "deepseek":
            print("spend", row)


if __name__ == "__main__" and not (len(sys.argv) > 1 and sys.argv[1] == "struct"):
    main()


# ---------------------------------------------------------------- structural elicitation (one call per table)
ATTRS = {"SUZUKI": {"leaving_group": "the electrophile's leaving group (Cl, Br, I, OTf)",
                    "boron_species": "the nucleophile's boron species (boronic acid, pinacol ester, trifluoroborate)"},
         "BH": {"halogen": "the aryl halide's halogen (Cl, Br, I)",
                "arene": "the aryl halide's arene (4-CF3-phenyl, 4-OMe-phenyl, 4-Et-phenyl, 2-pyridyl, 3-pyridyl)",
                "ring": "whether the arene is a phenyl or a pyridyl ring"}}

STRUCT_TEMPLATE = """Several high-throughput screening campaigns were run for the same reaction type over the same grid of conditions; the campaigns differ only in the substrates.

Reaction type: {reaction}

Condition grid (identical in all campaigns):
{grid}

Substrate attributes that differ between campaigns:
{attrs}

Question: when we want to predict the ranking of the options on one condition axis for a NEW campaign from the rankings observed in COMPLETED campaigns, which substrate attributes must match for the ranking to transfer? For each axis give a weight 0-1 to each attribute (1 = the ranking on this axis depends strongly on this attribute, so only campaigns that match on it are informative; 0 = this attribute does not matter for this axis). Different axes may depend on different attributes.

Return exactly this JSON object and nothing else:
{{{keys}, "reason": "<two or three sentences>"}}"""


def struct_messages(table: str, cs: list, variant: str) -> list[dict]:
    c = cs[0]
    attrs = "\n".join(f"- {k}: {v}" for k, v in ATTRS[table].items())
    keys = ", ".join(f'"{a}": {{' + ", ".join(f'"{k}": <0-1>' for k in ATTRS[table]) + "}" for a in c.axes)
    user = STRUCT_TEMPLATE.format(reaction=REACTION[table], grid=axis_lists(c, variant), attrs=attrs, keys=keys)
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def run_struct(model: str, variant: str, table: str, llm: LLM):
    cs = H.suzuki_campaigns() if table == "SUZUKI" else H.bh_campaigns()
    (OUT / "struct").mkdir(parents=True, exist_ok=True)
    msgs = struct_messages(table, cs, variant)
    out = {}
    for seed in range(3):   # three samples at T=0 / 0.3 / 0.6 to average out formatting noise
        r = llm.chat(model, msgs, tag=f"bB_struct_{table}_{variant}", max_tokens=600, temperature=[0.0, 0.3, 0.6][seed],
                     seed=seed, json_mode=True)
        d = extract_json(r.text) or {}
        try:
            w = {a: {k: max(0.0, min(1.0, float(d[a][k]))) for k in ATTRS[table]} for a in cs[0].axes}
        except (KeyError, TypeError, ValueError):
            w = None
        out[seed] = {"weights": w, "reason": str(d.get("reason", ""))[:600], "error": r.error}
    (OUT / "struct" / f"{model}__{variant}__{table}.json").write_text(json.dumps(
        {"model": model, "variant": variant, "table": table, "attrs": list(ATTRS[table]), "axes": cs[0].axes, "samples": out},
        indent=1, ensure_ascii=False))
    ok = [v["weights"] for v in out.values() if v["weights"]]
    print(f"{model:16s} {variant:7s} {table:7s} struct: parsed {len(ok)}/3  " +
          (json.dumps({a: {k: round(float(sum(w[a][k] for w in ok) / len(ok)), 2) for k in ATTRS[table]} for a in cs[0].axes}) if ok else ""),
          flush=True)


def main_struct():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["deepseek-flash"])
    ap.add_argument("--variants", nargs="+", default=["named", "masked"])
    ap.add_argument("--tables", nargs="+", default=["SUZUKI", "BH"])
    ap.add_argument("struct")
    args = ap.parse_args()
    llm = LLM()
    for m in args.models:
        for tb in args.tables:
            for v in args.variants:
                run_struct(m, v, tb, llm)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "struct":
    main_struct()
