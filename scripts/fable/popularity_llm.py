"""Cheap literature-popularity ratings (1-5) for every unique substance-like condition value.

One deepseek-flash call per 40 names; cached in cache/llm_cache.sqlite (tag fable.pop.v1) and
mirrored to runs/results/fable/popularity_llm.json. Cost ~ $0.03 for ~1.7k names.
The rating is a property of the reagent name only (no question, no outcome): it cannot leak answers.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402

OUT = C.OUT / "popularity_llm.json"
SUBST = {"reagent", "solvent", "catalyst", "ligand", "electro.electrolyte", "electro.anode", "electro.cathode", "atmosphere"}

PROMPT = (
    "You are an experienced synthetic organic chemist. For each condition component below (given as "
    "'axis: name'), rate how COMMON it is in the organic-chemistry methodology literature (reaction "
    "condition screening tables), on a 1-5 scale: 1 = rare/exotic or newly designed, 2 = uncommon, "
    "3 = occasionally used, 4 = common, 5 = ubiquitous standard choice (e.g. DMF, K2CO3, Pd(PPh3)4, blue LEDs). "
    "Judge the substance itself, ignore amounts/concentrations. If the entry means the component is omitted "
    "(none, without X, no catalyst) rate it 0.\nRespond with JSON only: {\"ratings\": [r1, r2, ...]} with exactly %d integers in order.\n\n%s"
)


def main():
    df = C.build_frame()
    names = {}
    for ks in df["keys_var"]:
        for k in ks:
            at, ident = k.split("|", 1)
            if at in SUBST and not k.endswith("<empty>"):
                names[k] = f"{at}: {ident[3:] if ident.startswith('nm:') else ident}"
    keys = sorted(names)
    print("unique substance-like keys:", len(keys))
    llm = LLM()
    jobs, chunks = [], []
    for i in range(0, len(keys), 40):
        ch = keys[i:i + 40]
        body = "\n".join(f"{j+1}. {names[k]}" for j, k in enumerate(ch))
        jobs.append(dict(messages=[{"role": "user", "content": PROMPT % (len(ch), body)}], tag="fable.pop.v1",
                         max_tokens=400, temperature=0.0))
        chunks.append(ch)
    res = llm.batch("deepseek-flash", jobs)
    ratings, bad, cost = {}, 0, 0.0
    for ch, r in zip(chunks, res):
        cost += r.cost_usd or 0.0
        d = extract_json(r.text)
        if not d or not isinstance(d.get("ratings"), list) or len(d["ratings"]) != len(ch):
            bad += 1
            continue
        for k, v in zip(ch, d["ratings"]):
            try:
                ratings[k] = float(v)
            except (TypeError, ValueError):
                pass
    print(f"rated {len(ratings)} / {len(keys)}; bad batches {bad}; est. cost ${cost:.3f}")
    OUT.write_text(json.dumps(ratings, indent=0))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
