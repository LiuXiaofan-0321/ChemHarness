"""Brainstorm A, step 11 (zero LLM cost): evaluate the design-structured decoder for any backbone directly from
the call cache, on whatever precedent questions have BOTH the refs-in-prompt output and the control-twin prior
cached (so partially finished runs can be scored). Same arms/definitions as s8_final.
Usage: python s11_partial_eval.py glm-4.7-flash [glm-4.5-flash ...]
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict

import numpy as np

from common import (OUT, RAWOUT, Client, argmax_tb, fmt_ci, hamming, medoid, option_cells, parse_prior, ref_cells,
                    ref_yield, var_axes, rxnopt, prior_relative)


def remap(ctl_item, ref_item, ys):
    key = lambda o: json.dumps(o, sort_keys=True, ensure_ascii=False)
    pos = defaultdict(list)
    for k, o in enumerate(ctl_item.options):
        pos[key(o)].append(k)
    out = []
    for o in ref_item.options:
        lst = pos.get(key(o))
        if not lst:
            return None
        out.append(ys[lst.pop(0)])
    return out


def main(models):
    cl = Client()
    ref = rxnopt.load(("single_ref", "all_ref"))
    ctl = {it.id: it for it in rxnopt.load(("single_refctl", "all_refctl"))}
    md = []
    allsumm = {}
    for model in models:
        recs = defaultdict(list)
        for it in ref:
            c = ctl.get(it.id.replace("_ref", "_ref_control"))
            if c is None:
                continue
            mt = 8000 if model.startswith(("gpt", "o1", "o3", "o4", "claude", "gemini")) else 1500
            tc = cl.cached(model, rxnopt.prior_messages(c), max_tokens=mt, temperature=0.0)
            tp = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=mt, temperature=0.0)
            if tc is None or tp is None:
                continue
            yc = parse_prior(tc, c.n)
            yp = parse_prior(tp, it.n)
            ys = remap(c, it, yc) if yc is not None else None
            p = prior_relative(ys, it.n)
            jp = argmax_tb(p)
            jr = argmax_tb(np.asarray(yp), p) if yp is not None else jp
            rr = [r for r in it.refs if ref_yield(r) is not None]
            axes = var_axes(it)
            oc = [option_cells(it, j, axes) for j in range(it.n)]
            rc = [ref_cells(r, axes) for r in rr]
            ry = np.array([ref_yield(r) for r in rr])
            rec = {"id": it.id, "paper": it.doi, "n": it.n, "prior_parsed": int(ys is not None), "refs_parsed": int(yp is not None),
                   "acc_prior": int(jp in it.answer), "u_prior": it.rel[jp], "acc_refs_prompt": int(jr in it.answer),
                   "u_refs_prompt": it.rel[jr], "random": len(it.answer) / it.n}
            if it.subset == "single_ref":
                b = int(np.argmax(ry))
                match = [j for j in range(it.n) if hamming(oc[j], rc[b], axes) == 0]
                defined = 0 < len(match) < it.n
                lvl = {}
                for j in range(it.n):
                    same = [ry[k] for k in range(len(rr)) if hamming(oc[j], rc[k], axes) == 0]
                    if same:
                        lvl[j] = max(same)
                vals = sorted(lvl.values(), reverse=True)
                margin = (vals[0] - vals[1]) if len(vals) >= 2 else 999
                jl = match[int(np.argmax(p[match]))] if defined else jp
                jd = match[int(np.argmax(p[match]))] if defined else jr
                jm = jd if (defined and margin >= 5) else jr
                rec.update({"defined": int(defined), "acc_rule": int(jl in it.answer), "u_rule": it.rel[jl],
                            "acc_DSD": int(jd in it.answer), "u_DSD": it.rel[jd], "acc_DSDm5": int(jm in it.answer), "u_DSDm5": it.rel[jm]})
            else:
                m, uniq = medoid(it, p)
                jd = jp if p[jp] - p[m] > 0.2 else m
                rec.update({"defined": int(uniq), "acc_rule": int(m in it.answer), "u_rule": it.rel[m],
                            "acc_DSD": int(jd in it.answer), "u_DSD": it.rel[jd], "acc_DSDm5": int(jd in it.answer), "u_DSDm5": it.rel[jd]})
            recs[it.subset].append(rec)
        lines = [f"### {model} (from cache)", "",
                 "| subset | n | papers | random | prior | refs-in-prompt | rule | DSD | DSD(m5) | DSD − prior | DSD(m5) − refs-in-prompt | rule − refs-in-prompt | util DSD(m5) − refs |",
                 "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        summ = {}
        for s, rs in recs.items():
            if not rs:
                continue
            M = lambda k: float(np.mean([r[k] for r in rs]))
            row = {"n": len(rs), "papers": len({r["paper"] for r in rs}), "random": M("random"), "acc_prior": M("acc_prior"),
                   "acc_refs_prompt": M("acc_refs_prompt"), "acc_rule": M("acc_rule"), "acc_DSD": M("acc_DSD"), "acc_DSDm5": M("acc_DSDm5"),
                   "prior_parsed": M("prior_parsed"), "refs_parsed": M("refs_parsed"),
                   "d_DSD_prior": fmt_ci(rs, "acc_DSD", "acc_prior"), "d_DSDm5_refs": fmt_ci(rs, "acc_DSDm5", "acc_refs_prompt"),
                   "d_rule_refs": fmt_ci(rs, "acc_rule", "acc_refs_prompt"), "d_u_DSDm5_refs": fmt_ci(rs, "u_DSDm5", "u_refs_prompt"),
                   "d_refs_prior": fmt_ci(rs, "acc_refs_prompt", "acc_prior")}
            for d in (1, 0):
                sub = [r for r in rs if r["defined"] == d]
                if sub:
                    row[f"defined={d}"] = {"n": len(sub), **{k: float(np.mean([r[k] for r in sub])) for k in ("acc_prior", "acc_refs_prompt", "acc_rule", "acc_DSD")}}
            summ[s] = row
            lines.append(f"| {s} | {row['n']} | {row['papers']} | {row['random']:.3f} | {row['acc_prior']:.3f} | {row['acc_refs_prompt']:.3f} | {row['acc_rule']:.3f} | {row['acc_DSD']:.3f} | {row['acc_DSDm5']:.3f} | {row['d_DSD_prior']} | {row['d_DSDm5_refs']} | {row['d_rule_refs']} | {row['d_u_DSDm5_refs']} |")
        lines.append("")
        md.append("\n".join(lines))
        allsumm[model] = summ
        with open(RAWOUT / f"s11_partial__{model.replace(':', '_')}.jsonl", "w") as f:
            for s, rs in recs.items():
                for r in rs:
                    f.write(json.dumps({"subset": s, **r}) + "\n")
    json.dump(allsumm, open(OUT / "s11_partial_eval.json", "w"), indent=1)
    (OUT / "s11_partial_eval.md").write_text("\n".join(md))
    print("\n".join(md))
    for m, s in allsumm.items():
        for k, v in s.items():
            print(m, k, {kk: vv for kk, vv in v.items() if kk.startswith("defined") or kk.endswith("parsed")})


if __name__ == "__main__":
    main(sys.argv[1:] or ["glm-4.7-flash"])
