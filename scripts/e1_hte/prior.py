"""E1 prior elicitation: per campaign (aryl halide), ask a frozen LLM to score each ligand,
each base and each additive separately (0-100 expected yield contribution). The prior of a
(ligand, base, additive) combination is the mean of its three axis scores, turned into
relative scores per campaign by chemharness.ledger.prior_relative.

Two prompt variants:
  named   reagent names + SMILES
  masked  neutral labels + SMILES only (aryl halide and amine also given only as SMILES);
          measures how much of the prior relies on recognising named reagents (memorisation
          of the public Ahneman/Doyle table is a known risk).

Usage: python -I scripts/e1_hte/prior.py [--models deepseek-flash glm-4.7 glm-4.5-air]
Writes runs/results/e1/priors/<model>__<variant>.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))
from chemharness.llm import LLM, PRICES, extract_json, model_spec  # noqa: E402
import data as D  # noqa: E402

OUT = D.ROOT / "runs" / "results" / "e1" / "priors"
# Requested: deepseek-flash, glm-4.7, glm-4.5-air. On 2026-12-01 the Zhipu account returned
# HTTP 429 "余额不足或无可用资源包" (no balance) for glm-4.7 and glm-4.5-air, so the free same-family
# models glm-4.7-flash and glm-4.5-flash are used instead, and deepseek-v4-pro is added as a stronger model.
MODELS = ["deepseek-flash", "deepseek-v4-pro", "glm-4.7-flash", "glm-4.5-flash"]
# USD per 1M tokens (input, output). Zhipu GLM prices are not in chemharness.llm.PRICES; these are
# list prices of the z.ai international API (an upper-bound estimate; bigmodel.cn CNY prices are lower).
EXTRA_PRICES = {("zhipu", "glm-4.7"): (0.60, 2.20), ("zhipu", "glm-4.5-air"): (0.20, 1.10),
                ("zhipu", "glm-4.7-flash"): (0.0, 0.0), ("zhipu", "glm-4.5-flash"): (0.0, 0.0)}  # flash = free tier

SYSTEM = ("You are an expert synthetic organic chemist who specialises in palladium-catalysed C-N "
          "cross-coupling. Reply with one JSON object only.")


def reagent_lists():
    ligs = list(D.LIGANDS.items())
    bases = list(D.BASES.items())
    adds = list(D.ADDITIVES.items())
    return ligs, bases, adds


def build_messages(c: D.Campaign, variant: str) -> list[dict]:
    ligs, bases, adds = reagent_lists()

    def line(lab, smi, name):
        return f"{lab}: {name} ({smi})" if variant == "named" else f"{lab}: {smi}"

    if variant == "named":
        halide = f"{c.id} ({c.halide_smiles})"
        amine = f"{D.AMINE[0]} ({D.AMINE[1]})"
    else:
        halide = c.halide_smiles
        amine = D.AMINE[1]
    L = "\n".join(line(f"L{i+1}", s, n) for i, (s, n) in enumerate(ligs))
    B = "\n".join(line(f"B{i+1}", s, n) for i, (s, n) in enumerate(bases))
    A = "\n".join(line(f"A{i+1}", s, n) for i, (s, n) in enumerate(adds))
    keys_l = ", ".join(f'"L{i+1}": <0-100>' for i in range(len(ligs)))
    keys_b = ", ".join(f'"B{i+1}": <0-100>' for i in range(len(bases)))
    keys_a = ", ".join(f'"A{i+1}": <0-100>' for i in range(len(adds)))
    user = f"""Reaction: Buchwald-Hartwig amination of the aryl halide below with the amine {amine}, in DMSO, using a palladium precatalyst that carries one of the listed phosphine ligands and one of the listed bases. Every reaction also contains one of the listed isoxazole additives, which may or may not interfere with the catalysis.

Aryl halide: {halide}

Ligands:
{L}

Bases:
{B}

Additives:
{A}

Task: for THIS aryl halide, score each ligand, each base and each additive separately on a 0-100 scale: the expected product yield (%) when that reagent is used, averaged over the choices for the other two components. Use the scale to differentiate the reagents (higher = better for this aryl halide).

Return exactly this JSON object and nothing else:
{{"ligands": {{{keys_l}}}, "bases": {{{keys_b}}}, "additives": {{{keys_a}}}}}"""
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def parse(text: str):
    d = extract_json(text)
    if not d:
        return None
    ligs, bases, adds = reagent_lists()
    out = {}
    try:
        for key, pre, lst in (("ligands", "L", ligs), ("bases", "B", bases), ("additives", "A", adds)):
            sub = d[key]
            out[key] = {name: max(0.0, min(100.0, float(sub[f"{pre}{i+1}"]))) for i, (_, name) in enumerate(lst)}
    except (KeyError, TypeError, ValueError):
        return None
    return out


def cost_of(model: str, usage: dict) -> float:
    prov, m, _ = model_spec(model)
    price = PRICES.get((prov, m)) or EXTRA_PRICES.get((prov, m))
    if not price or not usage:
        return float("nan")
    return (usage.get("prompt_tokens", 0) * price[0] + usage.get("completion_tokens", 0) * price[1]) / 1e6


def elicit(model: str, variant: str, llm: LLM, zw: int = 3, retries: int = 3) -> dict:
    cs = D.campaigns()
    jobs = [dict(messages=build_messages(c, variant), tag=f"e1_prior_{variant}", max_tokens=1500,
                 temperature=0.0, seed=0, json_mode=True, retries=retries) for c in cs]
    res = llm.batch(model, jobs, workers=8 if model.startswith("deepseek") else zw)
    recs = {}
    total = 0.0
    for c, r, job in zip(cs, res, jobs):
        sc = parse(r.text)
        retry = False
        if sc is None and not r.error:
            # one retry without JSON mode (some endpoints reject or mangle response_format)
            r2 = llm.chat(model, job["messages"], tag=f"e1_prior_{variant}_retry", max_tokens=1500,
                          temperature=0.0, seed=1)
            sc, retry = parse(r2.text), True
            total += cost_of(model, r2.usage) if r2.usage and not r2.cached else 0.0
        cst = cost_of(model, r.usage) if r.usage else 0.0
        total += cst if not r.cached else 0.0
        recs[c.id] = {"scores": sc, "model_reported": r.model_reported, "usage": r.usage, "cost_usd": cst,
                      "cached": r.cached, "error": r.error, "retry": retry, "raw": r.text[:4000]}
    return {"model": model, "variant": variant, "campaigns": recs,
            "n_parsed": sum(v["scores"] is not None for v in recs.values()),
            "cost_usd_this_run": total,
            "cost_usd_all_calls": sum((v["cost_usd"] or 0.0) for v in recs.values())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=MODELS)
    ap.add_argument("--variants", nargs="+", default=["named", "masked"])
    ap.add_argument("--show-prompt", action="store_true")
    ap.add_argument("--zhipu-workers", type=int, default=3)
    ap.add_argument("--retries", type=int, default=3)
    args = ap.parse_args()
    if args.show_prompt:
        c = D.campaigns()[4]
        for v in args.variants:
            print(f"===== {v}\n" + build_messages(c, v)[1]["content"])
        return
    OUT.mkdir(parents=True, exist_ok=True)
    llm = LLM()
    grand = 0.0
    for m in args.models:
        for v in args.variants:
            r = elicit(m, v, llm, args.zhipu_workers, args.retries)
            (OUT / f"{m}__{v}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False))
            grand += r["cost_usd_all_calls"]
            reps = {x["model_reported"] for x in r["campaigns"].values()}
            errs = [x["error"] for x in r["campaigns"].values() if x["error"]]
            print(f"{m:16s} {v:7s} parsed {r['n_parsed']}/15  cost(all calls) ${r['cost_usd_all_calls']:.4f}  "
                  f"new spend ${r['cost_usd_this_run']:.4f}  reported={reps}  errors={errs[:2]}", flush=True)
    print(f"TOTAL estimated cost of all E1 prior calls: ${grand:.4f}")


if __name__ == "__main__":
    main()
