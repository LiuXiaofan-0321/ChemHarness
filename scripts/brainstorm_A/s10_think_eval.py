"""Brainstorm A, step 10 (zero LLM cost after s6): does reasoning mode fix the misuse of same-table precedents?
Compares, on the same single-varying reference subset: refs-in-prompt with thinking vs without, the design rule,
and the design-structured decoder with either model as fallback.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from common import (OUT, RAWOUT, Client, argmax_tb, fmt_ci, hamming, option_cells, parse_prior, pick_subset, ref_cells,
                    ref_yield, var_axes, rxnopt, prior_relative)
from s4_refs_structured import load_refctl_prior

frac = sys.argv[1] if len(sys.argv) > 1 else "0.12"
model_think = "deepseek-flash:think"
cl = Client()
pr = load_refctl_prior("deepseek-flash")
think = {}
for line in open(RAWOUT / f"refsprompt__deepseek-flash_think__f{frac}.jsonl"):
    r = json.loads(line)
    think[r["id"]] = r
items = [it for it in rxnopt.load(("single_ref",)) if it.id in think]
recs = []
for it in items:
    rr = [r for r in it.refs if ref_yield(r) is not None]
    axes = var_axes(it)
    p = prior_relative(pr.get(it.id), it.n)
    jp = argmax_tb(p)
    tp = cl.cached("deepseek-flash", rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
    yp = parse_prior(tp, it.n) if tp else None
    jr = argmax_tb(np.asarray(yp), p) if yp is not None else jp
    yt = think[it.id]["yields"]
    jt = argmax_tb(np.asarray(yt), p) if yt is not None else jp
    oc = [option_cells(it, j, axes) for j in range(it.n)]
    rc = [ref_cells(r, axes) for r in rr]
    ry = np.array([ref_yield(r) for r in rr])
    b = int(np.argmax(ry))
    match = [j for j in range(it.n) if hamming(oc[j], rc[b], axes) == 0]
    defined = 0 < len(match) < it.n
    jl = match[int(np.argmax(p[match]))] if defined else jp
    jd = match[int(np.argmax(p[match]))] if defined else jr
    jdt = match[int(np.argmax(p[match]))] if defined else jt
    recs.append({"paper": it.doi, "defined": int(defined), "think_parsed": int(yt is not None),
                 "think_tokens": (think[it.id]["usage"] or {}).get("completion_tokens", 0),
                 "acc_prior": int(jp in it.answer), "acc_refs": int(jr in it.answer), "acc_refs_think": int(jt in it.answer),
                 "acc_rule": int(jl in it.answer), "acc_DSD": int(jd in it.answer), "acc_DSD_think": int(jdt in it.answer),
                 "u_refs": it.rel[jr], "u_refs_think": it.rel[jt], "u_rule": it.rel[jl], "u_DSD_think": it.rel[jdt],
                 "think_follows_level": int(jt in match) if defined else None})
M = lambda k, rs=recs: float(np.mean([r[k] for r in rs if r.get(k) is not None]))
summ = {"n": len(recs), "n_papers": len({r["paper"] for r in recs}), "think_parsed_frac": M("think_parsed"),
        "mean_think_completion_tokens": M("think_tokens"),
        "acc_prior": M("acc_prior"), "acc_refs_prompt": M("acc_refs"), "acc_refs_prompt_think": M("acc_refs_think"),
        "acc_rule": M("acc_rule"), "acc_DSD": M("acc_DSD"), "acc_DSD_think": M("acc_DSD_think"),
        "d_think_vs_nothink": fmt_ci(recs, "acc_refs_think", "acc_refs"),
        "d_rule_vs_think": fmt_ci(recs, "acc_rule", "acc_refs_think"),
        "d_DSD_think_vs_think": fmt_ci(recs, "acc_DSD_think", "acc_refs_think"),
        "d_u_DSD_think_vs_think": fmt_ci(recs, "u_DSD_think", "u_refs_think"),
        "think_follows_level_when_defined": M("think_follows_level"),
        "defined=1": {k: float(np.mean([r[k] for r in recs if r["defined"]])) for k in ("acc_refs", "acc_refs_think", "acc_rule")},
        "defined=0": {k: float(np.mean([r[k] for r in recs if not r["defined"]])) for k in ("acc_refs", "acc_refs_think", "acc_rule")}}
json.dump(summ, open(OUT / f"s10_think_eval__f{frac}.json", "w"), indent=1)
print(json.dumps(summ, indent=1))
