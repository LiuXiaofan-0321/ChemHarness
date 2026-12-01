"""Elicit a *structure sheet* for each HTE table from a language model (no yields, no condition rankings).

Asked per table (SUZUKI, BH, AMIDE), knowing only the reaction, the condition grid and the substrate attributes:
  factor_importance   how strongly yield is expected to vary across a factor's options for a typical new substrate (0-1)
  factor_routing      which substrate attribute must match for a factor's option ranking to transfer ("none" = all)
  pairs               per factor pair: interacts (0-1, best option of one factor depends on the other), shared
                      (0-1, the interaction pattern is similar across substrates), route (attribute or "none")
  landscape           additive | pairwise | combination  (interaction order of the yield landscape)

Decision rules, fixed before any answer was seen (used by eval_*.py; samples are aggregated first):
  * numeric fields: mean over samples; categorical fields: majority vote (ties -> first in listed order)
  * a pair is DECLARED when mean(interacts) >= 0.5 and mean(shared) >= 0.5; its route = majority route
  * form: landscape additive -> "main"; pairwise -> "main + declared pairs" (main if none declared);
          combination -> "hybrid" (main effects + whole-condition interaction residuals)
  * factor ranking for cold-start design: factors sorted by mean importance
Models: glm-4.7 and glm-4.5-air (thinking disabled), 5 samples each (seed 0 at temperature 0, seeds 1-4 at 0.7),
JSON mode; tags ht_struct_<TABLE>; max 2 concurrent calls. Raw replies, usage and cost are written to
runs/results/ht_structure/elicit/<model>__<TABLE>.json.
Usage: .venv/bin/python -I scripts/ht_structure/elicit_structure.py --models glm-4.7 glm-4.5-air
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402

OUT = C.OUT / "elicit"
ALLOWED = ("glm-4.7", "glm-4.5-air", "glm-4.7:think")
N_SAMPLES = 5
LANDSCAPES = ("additive", "pairwise", "combination")

SYSTEM = ("You are an expert synthetic organic chemist specialising in reaction-condition optimisation and "
          "high-throughput experimentation. Reply with one JSON object only.")

REACTION = {
    "SUZUKI": "Pd-catalysed Suzuki-Miyaura cross-coupling of a 6-substituted quinoline electrophile with an indazole "
              "boron reagent (one Pd source, fixed loading, temperature and time).",
    "BH": "Pd-catalysed Buchwald-Hartwig C-N coupling of an aryl or heteroaryl halide with p-toluidine, run with a "
          "Pd precatalyst of the listed biaryl phosphine ligand, an organic base, and one isoxazole additive per well "
          "(additive 1 equiv., DMSO, fixed temperature and time).",
    "AMIDE": "Amide coupling of one fixed carboxylic acid with an aniline (activator 1.3 equiv., organic base 3 equiv., "
             "0.1 M, 25 C, 24 h).",
}
ATTR_TEXT = {
    "SUZUKI": {"leaving_group": "leaving group on the quinoline electrophile (Cl / Br / I / OTf)",
               "boron_species": "form of the indazole boron reagent (B(OH)2 boronic acid / Bpin pinacol ester / BF3K trifluoroborate)"},
    "BH": {"halogen": "halide of the aryl halide (Cl / Br / I)",
           "arene": "the aryl group (4-CF3-phenyl / 4-OMe-phenyl / 4-Et-phenyl / 2-pyridyl / 3-pyridyl)",
           "ring": "phenyl or pyridyl ring"},
    "AMIDE": {"steric": "number of ortho substituents flanking the C-NH2 bond of the aniline (none / mono / di)",
              "elec": "whether the amine-bearing ring is electron-poor (strong pi-acceptor such as CN, NO2, CF3, CO2Me, "
                      "or an azine ring) or electronically neutral (poor / neutral)",
              "ring": "whether the NH2 sits on a benzenoid ring or on a heteroaromatic ring (benzenoid / heteroaryl)"},
}
CAMPAIGN_NOUN = {"SUZUKI": "electrophile / boron reagent pair", "BH": "aryl halide", "AMIDE": "aniline"}

TEMPLATE = """{n} high-throughput screening campaigns were run for the same reaction over the same full grid of conditions; the campaigns differ only in the substrate ({noun}).

Reaction: {reaction}

Condition grid (identical in all campaigns; every combination was run):
{grid}

Substrate attributes that differ between campaigns:
{attrs}

Campaigns (substrate; attributes):
{camps}

We will optimise a NEW substrate of this kind with few experiments, transferring knowledge from completed campaigns. Give the STRUCTURE of the problem only: do not predict yields and do not rank options.

1. factor_importance: for each factor, how strongly do you expect the yield of a typical new substrate to vary across that factor's options (0 = hardly, 1 = dominant)?
2. factor_routing: for each factor, which ONE substrate attribute must match between two substrates for that factor's option ranking to transfer from one to the other? "none" if it transfers across all substrates.
3. pairs: for each pair of factors,
   interacts: 0-1, how strongly the best option of one factor depends on the option chosen for the other (a chemical interaction, e.g. compatibility, solubility, a shared mechanistic step);
   shared: 0-1, how similar you expect that interaction pattern to be across the different substrates;
   route: the ONE substrate attribute that must match for the interaction pattern to transfer, or "none".
4. landscape: which description fits the yield landscape over this grid best?
   "additive": each factor's best option is largely independent of the other factors;
   "pairwise": largely additive plus the specific two-factor interactions you rated high;
   "combination": yields are dominated by specific complete combinations of all factors (each full condition behaves as a unit).

Return exactly this JSON object and nothing else:
{schema}"""


def schema(table: str, factors: list, pairs: list) -> str:
    opts = "|".join(list(ATTR_TEXT[table]) + ["none"])
    fi = ", ".join(f'"{f}": <0-1>' for f in factors)
    fr = ", ".join(f'"{f}": "<{opts}>"' for f in factors)
    pr = ", ".join(f'"{a} x {b}": {{"interacts": <0-1>, "shared": <0-1>, "route": "<{opts}>"}}' for a, b in pairs)
    return (f'{{"factor_importance": {{{fi}}}, "factor_routing": {{{fr}}}, "pairs": {{{pr}}}, '
            f'"landscape": "<additive|pairwise|combination>", "reason": "<two or three sentences>"}}')


def messages(table: str) -> list[dict]:
    T = C.Table(table)
    c0 = T.cs[0]
    grid = "\n".join(f"- {f}: " + ", ".join(sorted({next(iter(x[f])) for x in c0.cands})) for f in T.factors)
    attrs = "\n".join(f"- {k}: {v}" for k, v in ATTR_TEXT[table].items())
    camps = "\n".join(f"- {x.label}; " + ", ".join(f"{k}={x.attrs[k]}" for k in ATTR_TEXT[table]) for x in T.cs)
    user = TEMPLATE.format(n=len(T.cs), noun=CAMPAIGN_NOUN[table], reaction=REACTION[table], grid=grid, attrs=attrs,
                           camps=camps, schema=schema(table, T.factors, T.pairs))
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def _num(x) -> float | None:
    try:
        v = float(x)
        return v if np.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def parse(d: dict | None, table: str, factors: list, pairs: list) -> dict | None:
    """Validated sheet or None. Pair keys are matched in either order."""
    if not d:
        return None
    attrs = list(ATTR_TEXT[table])
    try:
        fi = {f: _num(d["factor_importance"][f]) for f in factors}
        fr = {}
        for f in factors:
            v = str(d["factor_routing"][f]).strip()
            fr[f] = v if v in attrs else None
        pr = {}
        dp = {k.replace("×", "x").lower().replace(" ", ""): v for k, v in d["pairs"].items()}
        for a, b in pairs:
            v = dp.get(f"{a}x{b}".lower()) or dp.get(f"{b}x{a}".lower())
            if v is None:
                return None
            r = str(v.get("route", "none")).strip()
            pr[f"{a}|{b}"] = {"interacts": _num(v.get("interacts")), "shared": _num(v.get("shared")),
                              "route": r if r in attrs else None}
        land = str(d.get("landscape", "")).strip().lower()
        if land not in LANDSCAPES or any(x is None for x in fi.values()):
            return None
        if any(v["interacts"] is None or v["shared"] is None for v in pr.values()):
            return None
    except (KeyError, TypeError, AttributeError):
        return None
    return {"factor_importance": fi, "factor_routing": fr, "pairs": pr, "landscape": land}


def aggregate(sheets: list[dict], factors: list, pairs: list) -> dict:
    """Apply the pre-specified decision rules to the valid samples."""
    ok = [s for s in sheets if s]
    if not ok:
        return {}

    def maj(vals, order):
        c = Counter(vals)
        best = max(c.values())
        for o in order:
            if c.get(o, 0) == best:
                return o
        return vals[0]
    fi = {f: float(np.mean([s["factor_importance"][f] for s in ok])) for f in factors}
    fr = {f: maj([s["factor_routing"][f] for s in ok], [None] + sorted({s["factor_routing"][f] for s in ok if s["factor_routing"][f]}))
          for f in factors}
    pr = {}
    for a, b in pairs:
        k = f"{a}|{b}"
        it = float(np.mean([s["pairs"][k]["interacts"] for s in ok]))
        sh = float(np.mean([s["pairs"][k]["shared"] for s in ok]))
        routes = [s["pairs"][k]["route"] for s in ok]
        rt = maj(routes, [None] + sorted({r for r in routes if r}))
        pr[k] = {"interacts": it, "shared": sh, "route": rt, "declared": bool(it >= 0.5 and sh >= 0.5)}
    land = maj([s["landscape"] for s in ok], list(LANDSCAPES))
    declared = {k: v["route"] for k, v in pr.items() if v["declared"]}
    if land == "combination":
        form = "hybrid"
    elif land == "pairwise" and declared:
        form = "pairs"
    else:
        form = "main"
    return {"n_valid": len(ok), "factor_importance": fi, "factor_rank": sorted(factors, key=lambda f: -fi[f]),
            "factor_routing": fr, "pairs": pr, "declared_pairs": declared, "landscape": land, "form": form,
            "landscape_votes": dict(Counter(s["landscape"] for s in ok))}


def run(model: str, table: str, llm: LLM) -> dict:
    assert model in ALLOWED, model
    T = C.Table(table)
    msgs = messages(table)
    jobs = [{"messages": msgs, "tag": f"ht_struct_{table}", "max_tokens": 4000 if "think" in model else 1200,
             "temperature": 0.0 if s == 0 else 0.7, "seed": s, "json_mode": True} for s in range(N_SAMPLES)]
    res = llm.batch(model, jobs, workers=2)
    samples = []
    for s, r in enumerate(res):
        d = extract_json(r.text)
        samples.append({"seed": s, "raw": r.text, "parsed": parse(d, table, T.factors, T.pairs),
                        "reason": (d or {}).get("reason"), "error": r.error, "cached": r.cached,
                        "usage": r.usage, "cost_usd": r.cost_usd, "model_reported": r.model_reported})
    agg = aggregate([x["parsed"] for x in samples], T.factors, T.pairs)
    rec = {"model": model, "table": table, "aggregate": agg, "samples": samples, "prompt": msgs,
           "cost_usd": float(sum(x["cost_usd"] or 0.0 for x in samples if not x["cached"]))}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{model.replace(':', '_')}__{table}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    print(f"{model:14s} {table:6s} valid={agg.get('n_valid')} form={agg.get('form')} land={agg.get('landscape_votes')} "
          f"declared={agg.get('declared_pairs')} rank={agg.get('factor_rank')} route={agg.get('factor_routing')} "
          f"cost=${rec['cost_usd']:.4f}", flush=True)
    return rec


def load(model: str, table: str) -> dict | None:
    fp = OUT / f"{model.replace(':', '_')}__{table}.json"
    return json.loads(fp.read_text()) if fp.exists() else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["glm-4.7", "glm-4.5-air"])
    ap.add_argument("--tables", nargs="+", default=list(C.TABLES))
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    if args.show:
        print(messages(args.tables[0])[1]["content"])
        return
    llm = LLM()
    for m in args.models:
        for tb in args.tables:
            run(m, tb, llm)


if __name__ == "__main__":
    main()
