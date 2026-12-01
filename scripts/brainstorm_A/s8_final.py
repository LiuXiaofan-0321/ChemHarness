"""Brainstorm A, step 8 (zero LLM cost): final evaluation of the design-structured decoder on the official
precedent subsets for every backbone with a control-twin prior and refs-in-prompt outputs available.

Arms
  prior        stateless prior on the control twin (1 call, no reference rows)
  refs_prompt  benchmark setting: reference rows in the prompt (1 call)
  rule         single_ref: best-reference-level transfer (ties/undefined -> prior); all_ref: design medoid
  DSD          design-structured decoder = rule where it is defined, otherwise the model (refs_prompt)
               for all_ref: medoid unless the prior prefers another option by a margin (0.2 on the 0-1 scale)
Also: selective prediction from rule/model agreement, and stratified accuracies.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict

import numpy as np

from common import (OUT, RAWOUT, Client, argmax_tb, fmt_ci, hamming, medoid, option_cells, parse_prior, ref_cells,
                    ref_yield, var_axes, rxnopt, prior_relative, paired)
from s4_refs_structured import load_refctl_prior


def load_refsprompt_file(model_tag, frac="1.0"):
    p = RAWOUT / f"refsprompt__{model_tag}__f{frac}.jsonl"
    if not p.exists():
        return None
    out = {}
    for line in open(p):
        r = json.loads(line)
        out[r["id"]] = r["yields"]
    return out


def evaluate(model: str, refs_source: str = "cache", frac_file: str = "1.0", ids=None):
    cl = Client()
    tag = model.replace(":", "_")
    pr = load_refctl_prior(tag)
    rp_file = load_refsprompt_file(tag, frac_file) if refs_source == "file" else None
    items = rxnopt.load(("single_ref", "all_ref"))
    if ids is not None:
        items = [it for it in items if it.id in ids]
    recs = defaultdict(list)
    for it in items:
        rr = [r for r in it.refs if ref_yield(r) is not None]
        axes = var_axes(it)
        ys = pr.get(it.id)
        if ys is None:
            continue
        p = prior_relative(ys, it.n)
        jp = argmax_tb(p)
        if rp_file is not None:
            yp = rp_file.get(it.id)
        else:
            tp = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
            yp = parse_prior(tp, it.n) if tp else None
        if yp is None:
            jr = jp
            refs_ok = 0
        else:
            jr = argmax_tb(np.asarray(yp), p)
            refs_ok = 1
        oc = [option_cells(it, j, axes) for j in range(it.n)]
        rc = [ref_cells(r, axes) for r in rr]
        ry = np.array([ref_yield(r) for r in rr])
        rec = {"id": it.id, "paper": it.doi, "n": it.n, "n_refs": len(rr), "refs_ok": refs_ok,
               "acc_prior": int(jp in it.answer), "u_prior": it.rel[jp],
               "acc_refs_prompt": int(jr in it.answer), "u_refs_prompt": it.rel[jr], "random": len(it.answer) / it.n}
        if it.subset == "single_ref":
            b = int(np.argmax(ry))
            match = [j for j in range(it.n) if hamming(oc[j], rc[b], axes) == 0]
            defined = 0 < len(match) < it.n
            jl = match[int(np.argmax(p[match]))] if defined else jp
            jd = match[int(np.argmax(p[match]))] if defined else jr
            rec["defined"] = int(defined)
            rec["acc_rule"] = int(jl in it.answer); rec["u_rule"] = it.rel[jl]
            rec["acc_DSD"] = int(jd in it.answer); rec["u_DSD"] = it.rel[jd]
            rec["agree"] = int(jd == jr)
            # number of distinct levels with known outcomes
            rec["n_known"] = len({j for j in range(it.n) if any(hamming(oc[j], rc[k], axes) == 0 for k in range(len(rr)))})
        else:
            m, uniq = medoid(it, p)
            rec["defined"] = int(uniq)
            rec["acc_rule"] = int(m in it.answer); rec["u_rule"] = it.rel[m]
            jd = jp if p[jp] - p[m] > 0.2 else m
            rec["acc_DSD"] = int(jd in it.answer); rec["u_DSD"] = it.rel[jd]
            rec["agree"] = int(jd == jr)
        recs[it.subset].append(rec)
    return recs


def summarise(recs, label):
    lines = [f"### {label}", "", "| subset | n | random | prior | refs-in-prompt | rule | DSD | DSD − prior | DSD − refs-in-prompt | rule − refs-in-prompt |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    summ = {}
    for s, rs in recs.items():
        M = lambda k: float(np.mean([r[k] for r in rs]))
        d1 = fmt_ci(rs, "acc_DSD", "acc_prior"); d2 = fmt_ci(rs, "acc_DSD", "acc_refs_prompt"); d3 = fmt_ci(rs, "acc_rule", "acc_refs_prompt")
        lines.append(f"| {s} | {len(rs)} | {M('random'):.3f} | {M('acc_prior'):.3f} | {M('acc_refs_prompt'):.3f} | {M('acc_rule'):.3f} | {M('acc_DSD'):.3f} | {d1} | {d2} | {d3} |")
        summ[s] = {"n": len(rs), "random": M("random"), "acc_prior": M("acc_prior"), "acc_refs_prompt": M("acc_refs_prompt"),
                   "acc_rule": M("acc_rule"), "acc_DSD": M("acc_DSD"), "u_prior": M("u_prior"), "u_refs_prompt": M("u_refs_prompt"),
                   "u_rule": M("u_rule"), "u_DSD": M("u_DSD"), "d_DSD_prior": d1, "d_DSD_refs": d2, "d_rule_refs": d3,
                   "d_u_DSD_refs": fmt_ci(rs, "u_DSD", "u_refs_prompt"), "d_u_DSD_prior": fmt_ci(rs, "u_DSD", "u_prior"),
                   "refs_parsed_frac": M("refs_ok")}
        # strata
        for d in (1, 0):
            sub = [r for r in rs if r["defined"] == d]
            if sub:
                summ[s][f"defined={d}"] = {"n": len(sub), "prior": float(np.mean([r["acc_prior"] for r in sub])),
                                           "refs_prompt": float(np.mean([r["acc_refs_prompt"] for r in sub])),
                                           "rule": float(np.mean([r["acc_rule"] for r in sub])), "DSD": float(np.mean([r["acc_DSD"] for r in sub]))}
        # selective prediction: agreement between DSD and the model-with-refs
        agree = [r for r in rs if r["agree"]]
        dis = [r for r in rs if not r["agree"]]
        summ[s]["selective"] = {"coverage_agree": len(agree) / len(rs),
                                "acc_DSD_when_agree": float(np.mean([r["acc_DSD"] for r in agree])) if agree else None,
                                "acc_DSD_when_disagree": float(np.mean([r["acc_DSD"] for r in dis])) if dis else None,
                                "acc_refs_prompt_when_disagree": float(np.mean([r["acc_refs_prompt"] for r in dis])) if dis else None}
    lines.append("")
    return "\n".join(lines), summ


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["deepseek-flash"])
    ap.add_argument("--refs_source", default="cache", choices=["cache", "file"])
    args = ap.parse_args()
    md, allsumm = [], {}
    for m in args.models:
        recs = evaluate(m, args.refs_source)
        with open(RAWOUT / f"s8_final__{m.replace(':', '_')}.jsonl", "w") as f:
            for s, rs in recs.items():
                for r in rs:
                    f.write(json.dumps({"subset": s, **r}) + "\n")
        text, summ = summarise(recs, m)
        md.append(text)
        allsumm[m] = summ
        print(text)
        print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk.startswith("defined") or kk == "selective"} for k, v in summ.items()}, indent=1))
    json.dump(allsumm, open(OUT / "s8_final.json", "w"), indent=1)
    (OUT / "s8_final.md").write_text("\n".join(md))


if __name__ == "__main__":
    main()
