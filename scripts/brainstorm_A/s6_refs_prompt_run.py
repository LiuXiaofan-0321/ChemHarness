"""Brainstorm A, step 6: run (or re-use from cache) the benchmark's refs-in-prompt setting and the control-twin
prior for a given model, so that s4 can be evaluated on a second backbone/vendor.
Usage: python s6_refs_prompt_run.py --model glm-4.5-air [--frac 1.0] [--think]
"""
from __future__ import annotations
import argparse, json
from common import RAWOUT, Client, pick_subset, rxnopt, parse_prior, extract_json

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True)
ap.add_argument("--frac", type=float, default=1.0)
ap.add_argument("--subsets", nargs="+", default=["single_ref", "all_ref"])
ap.add_argument("--no_prior", action="store_true", help="skip the control-twin prior")
ap.add_argument("--workers", type=int, default=0)
args = ap.parse_args()
cl = Client()
think = ":" in args.model and not args.model.endswith(":nothink")
mt, temp = (16000, None) if think else (1500, 0.0)
if args.model.startswith(("gpt", "o1", "o3", "o4", "claude", "gemini")):
    mt, temp = 8000, 0.0          # frontier reasoning models count hidden reasoning in max_tokens
tag = args.model.replace(":", "_")
ref = [it for it in rxnopt.load(tuple(args.subsets))]
ref = pick_subset(ref, args.frac, salt="bsA6") if args.frac < 1 else ref
print(f"{len(ref)} reference questions")
jobs = [dict(messages=rxnopt.prior_messages(it, with_refs=True), tag="prior_refs", max_tokens=mt, temperature=temp, seed=0) for it in ref]
res = cl.run(args.model, jobs, workers=args.workers or None, label=f"refs-prompt {args.model}")
with open(RAWOUT / f"refsprompt__{tag}__f{args.frac}.jsonl", "w") as f:
    for it, r in zip(ref, res):
        f.write(json.dumps({"id": it.id, "subset": it.subset, "yields": parse_prior(r.text, it.n), "usage": r.usage,
                            "error": r.error, "reasoning_len": len(r.reasoning or "")}) + "\n")
if not args.no_prior:
    ctl_sub = {it.id.replace("_ref", "_ref_control") for it in ref}
    ctl = [it for it in rxnopt.load(tuple(s.replace("_ref", "_refctl") for s in args.subsets)) if it.id in ctl_sub]
    jobs = [dict(messages=rxnopt.prior_messages(it), tag="prior", max_tokens=mt, temperature=temp, seed=0) for it in ctl]
    res = cl.run(args.model, jobs, workers=args.workers or None, label=f"refctl-prior {args.model}")
    with open(RAWOUT / f"prior_refctl__{tag}.jsonl", "w") as f:
        for it, r in zip(ctl, res):
            d = extract_json(r.text) or {}
            try:
                best = int(d.get("best")) - 1
            except (TypeError, ValueError):
                best = None
            f.write(json.dumps({"id": it.id, "subset": it.subset, "yields": parse_prior(r.text, it.n), "best": best,
                                "usage": r.usage, "error": r.error}) + "\n")
print("spend:", cl.spend())
