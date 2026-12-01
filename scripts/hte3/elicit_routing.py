"""One GLM call per (table, model): "for each factor, which substrate attribute governs whether its effects transfer?"

The answer is turned into an AttributeRouting (factor -> attribute, or no routing = uniform transfer for that factor).
The model is asked for structure only, never for yields or rankings of conditions.
Models: glm-4.7 (primary) and glm-4.5-air (second); thinking disabled, temperature 0, JSON mode; tag hte3_route_<TABLE>.
Writes runs/results/hte3/llm_routing__<model>__<TABLE>.json (raw text, parsed routing, usage, cost).
For SUZUKI / BH the cached one-shot structure declarations of brainstorm B (runs/results/brainstorm_B/struct/*.json)
are converted instead (highest-weight attribute per factor; no new calls): see cached_routing().
Usage: .venv/bin/python -I scripts/hte3/elicit_routing.py --models glm-4.7 glm-4.5-air
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte3_data as D  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402

OUT = D.ROOT / "runs" / "results" / "hte3"
BB_STRUCT = D.ROOT / "runs" / "results" / "brainstorm_B" / "struct"
ALLOWED = ("glm-4.7", "glm-4.5-air")

SYSTEM = ("You are an expert synthetic organic chemist specialising in amide bond formation and high-throughput "
          "reaction optimisation. Reply with one JSON object only.")

ATTR_TEXT = {
    "steric": "number of ortho substituents flanking the C-NH2 bond of the aniline (none / mono / di)",
    "elec": "whether the amine-bearing ring is electron-poor (strong pi-acceptor such as CN, NO2, CF3, CO2Me, or an azine ring) "
            "or electronically neutral (poor / neutral)",
    "ring": "whether the NH2 sits on a benzenoid ring or on a heteroaromatic ring (benzenoid / heteroaryl)",
}

TEMPLATE = """Ten high-throughput screening campaigns were run for the same reaction over the same grid of conditions; the campaigns differ only in the aniline substrate.

Reaction: amide coupling of one fixed carboxylic acid with an aniline (activator 1.3 equiv., organic base 3 equiv., 0.1 M, 25 C, 24 h).

Condition grid (identical in all campaigns):
{grid}

Substrate attributes that differ between campaigns:
{attrs}

Campaigns (aniline; attributes):
{camps}

Question: we want to predict the ranking of the options on one condition factor for a NEW aniline from the rankings observed in COMPLETED campaigns. For each factor, which ONE substrate attribute must match between two anilines for that factor's ranking to transfer from one to the other? Answer "none" if the factor's ranking should transfer across all anilines regardless of attributes. Different factors may depend on different attributes.

Return exactly this JSON object and nothing else:
{{{keys}, "reason": "<two or three sentences>"}}"""


def messages(cs: list) -> list[dict]:
    c = cs[0]
    grid = "\n".join(f"- {f}: " + ", ".join(sorted({next(iter(x[f])) for x in c.cands})) for f in c.factors)
    attrs = "\n".join(f"- {k}: {v}" for k, v in ATTR_TEXT.items())
    camps = "\n".join(f"- {x.label}; " + ", ".join(f"{k}={x.attrs[k]}" for k in ATTR_TEXT) for x in cs)
    opts = "|".join(list(ATTR_TEXT) + ["none"])
    keys = ", ".join(f'"{f}": "<{opts}>"' for f in c.factors)
    user = TEMPLATE.format(grid=grid, attrs=attrs, camps=camps, keys=keys)
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def parse_route(d: dict | None, factors: list, attrs: list) -> dict | None:
    if not d:
        return None
    route = {}
    for f in factors:
        v = str(d.get(f, "")).strip().lower()
        if v in attrs:
            route[f] = v
        elif v != "none":
            return None
    return route


def run(model: str, table: str = "AMIDE", llm: LLM | None = None) -> dict:
    assert model in ALLOWED, model
    cs = D.load_table(table)
    llm = llm or LLM()
    msgs = messages(cs)
    r = llm.chat(model, msgs, tag=f"hte3_route_{table}", max_tokens=800, temperature=0.0, seed=0, json_mode=True)
    d = extract_json(r.text)
    route = parse_route(d, cs[0].factors, D.TABLE_ATTRS[table])
    rec = {"model": model, "table": table, "route": route, "reason": (d or {}).get("reason"), "raw": r.text,
           "error": r.error, "cached": r.cached, "usage": r.usage, "cost_usd": r.cost_usd,
           "model_reported": r.model_reported, "prompt": msgs}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"llm_routing__{model}__{table}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    print(f"{model:12s} {table}: route={route} cost=${r.cost_usd} cached={r.cached} err={r.error}")
    return rec


def load_routing(model: str, table: str = "AMIDE") -> dict | None:
    fp = OUT / f"llm_routing__{model}__{table}.json"
    return json.loads(fp.read_text())["route"] if fp.exists() else None


def cached_routing(model: str, variant: str, table: str) -> dict | None:
    """brainstorm-B one-shot structure (attribute weights per factor, mean of 3 samples) -> highest-weight attribute."""
    fp = BB_STRUCT / f"{model}__{variant}__{table}.json"
    if not fp.exists():
        return None
    d = json.loads(fp.read_text())
    ok = [v["weights"] for v in d["samples"].values() if v["weights"]]
    if not ok:
        return None
    W = {a: {k: float(np.mean([w[a][k] for w in ok])) for k in d["attrs"]} for a in d["axes"]}
    return {a: max(d["attrs"], key=lambda k: W[a][k]) for a in d["axes"]}   # ties -> first listed attribute


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=list(ALLOWED))
    args = ap.parse_args()
    llm = LLM()
    for m in args.models:
        run(m, "AMIDE", llm)


if __name__ == "__main__":
    main()
