"""Brainstorm A, step 4 (zero LLM cost): structured use of same-table reference rows on the official
*_reference subsets, using the plain stateless prior on the *_reference_control twins (s2) as the base.

Arms
  prior          stateless prior on the control twin (no reference rows)
  refs_prompt    cached benchmark setting: reference rows in the prompt
  level          single-varying: pick the option whose level equals the level of the best reference row
                 (ties/no match -> prior); all-varying: medoid
  prior+level    prior yields in points + bonus for options at the best reference level / medoid
  resid_add      per-question additive ridge on reference rows (identity cells), as in E3-B, for comparison
"""
from __future__ import annotations

import json
from collections import defaultdict

import numpy as np

from common import (OUT, RAWOUT, Client, argmax_tb, fmt_ci, hamming, medoid, option_cells, parse_prior, ref_cells,
                    ref_yield, var_axes, rxnopt, prior_relative)


def load_refctl_prior(model="deepseek-flash"):
    """Prior yields on the control twins, re-indexed to the option order of the *_reference items.

    The control twin lists the same candidate set in a different order, so options are matched by content.
    """
    raw = {}
    for line in open(RAWOUT / f"prior_refctl__{model}.jsonl"):
        r = json.loads(line)
        raw[r["id"]] = r["yields"]
    ctl = {it.id: it for it in rxnopt.load(("single_refctl", "all_refctl"))}
    ref = rxnopt.load(("single_ref", "all_ref"))
    out, unmatched = {}, 0
    for it in ref:
        cid = it.id.replace("_ref", "_ref_control")
        c = ctl.get(cid)
        ys = raw.get(cid)
        if c is None or ys is None or len(ys) != c.n:
            out[it.id] = None
            continue
        key = lambda o: json.dumps(o, sort_keys=True, ensure_ascii=False)
        pos = defaultdict(list)
        for k, o in enumerate(c.options):
            pos[key(o)].append(k)
        mapped = []
        ok = True
        for o in it.options:
            lst = pos.get(key(o))
            if not lst:
                ok = False
                break
            mapped.append(ys[lst.pop(0)])
        if ok:
            out[it.id] = mapped
        else:
            unmatched += 1
            out[it.id] = None
    print(f"refctl prior remapped; unmatched questions: {unmatched}")
    return out


def main():
    cl = Client()
    model = "deepseek-flash"
    pr = load_refctl_prior(model)
    refs = rxnopt.load(("single_ref", "all_ref"))
    rng = np.random.default_rng(0)
    recs = defaultdict(list)
    for it in refs:
        rr = [r for r in it.refs if ref_yield(r) is not None]
        axes = var_axes(it)
        p = prior_relative(pr.get(it.id), it.n)  # relative scale 0-1
        ppts = p * 100.0
        jp = argmax_tb(p)
        rec = {"id": it.id, "paper": it.doi, "n": it.n, "n_refs": len(rr), "acc_prior": int(jp in it.answer), "u_prior": it.rel[jp]}
        tp = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
        yp = parse_prior(tp, it.n) if tp else None
        if yp is not None:
            jr = argmax_tb(np.asarray(yp), p)
            rec["acc_refs_prompt"] = int(jr in it.answer)
            rec["u_refs_prompt"] = it.rel[jr]
        ocells = [option_cells(it, j, axes) for j in range(it.n)]
        if rr:
            rcells = [ref_cells(r, axes) for r in rr]
            ry = np.array([ref_yield(r) for r in rr])
            order = np.argsort(-ry)
            b = int(order[0])
            dist_b = np.array([hamming(ocells[j], rcells[b], axes) for j in range(it.n)])
            # soft evidence: for each option, the yield of the best reference row at distance 0 on the varying
            # axes (single-varying: same level), else nothing
            level_bonus = np.zeros(it.n)
            for j in range(it.n):
                same = [ry[k] for k in range(len(rr)) if hamming(ocells[j], rcells[k], axes) == 0]
                if same:
                    level_bonus[j] = max(same)
            has_level = level_bonus.max() > 0
            # the structural heuristic alone
            if it.subset == "single_ref":
                cand = np.flatnonzero(dist_b == dist_b.min())
                jl = int(cand[np.argmax(p[cand])]) if len(cand) < it.n else jp
            else:
                jl, _ = medoid(it, p)
            rec["acc_level"] = int(jl in it.answer)
            rec["u_level"] = it.rel[jl]
            rec["level_defined"] = int(has_level)
            for lam in (0.25, 0.5, 1.0):
                comb = ppts + lam * level_bonus
                jj = argmax_tb(comb, p)
                rec[f"acc_prior+level{lam}"] = int(jj in it.answer)
                rec[f"u_prior+level{lam}"] = it.rel[jj]
            # ranking-based: use the full ordering of reference yields over levels (single-varying)
            if it.subset == "single_ref":
                lvl_score = np.full(it.n, np.nan)
                for j in range(it.n):
                    same = [ry[k] for k in range(len(rr)) if hamming(ocells[j], rcells[k], axes) == 0]
                    if same:
                        lvl_score[j] = max(same)
                known = ~np.isnan(lvl_score)
                if known.sum() >= 1:
                    # options with known level outcomes ranked by that outcome; unknown options keep the prior
                    # centred on the mean of the known ones (i.e. "no information")
                    fill = np.nanmean(lvl_score)
                    s = np.where(known, lvl_score, fill)
                    for lam in (0.5, 1.0):
                        comb = s + lam * (ppts - ppts.mean())
                        jj = argmax_tb(comb, p)
                        rec[f"acc_levelrank+prior{lam}"] = int(jj in it.answer)
                        rec[f"u_levelrank+prior{lam}"] = it.rel[jj]
            # medoid+prior mixture for all_ref
            if it.subset == "all_ref":
                m, uniq = medoid(it, p)
                rec["medoid_unique"] = int(uniq)
                for gate in (0.1, 0.2):
                    jj = jp if p[jp] - p[m] > gate else m
                    rec[f"acc_medoid_gate{gate}"] = int(jj in it.answer)
                    rec[f"u_medoid_gate{gate}"] = it.rel[jj]
        recs[it.subset].append(rec)
    summ = {}
    for s, rs in recs.items():
        arms = sorted({k[4:] for r in rs for k in r if k.startswith("acc_")})
        d = {"n": len(rs), "random": float(np.mean([len(it.answer) / it.n for it in refs if it.subset == s]))}
        for a in arms:
            have = [r for r in rs if f"acc_{a}" in r]
            d[f"acc_{a}"] = round(float(np.mean([r[f"acc_{a}"] for r in have])), 4)
            d[f"u_{a}"] = round(float(np.mean([r[f"u_{a}"] for r in have])), 4)
            d[f"n_{a}"] = len(have)
            if a != "prior":
                d[f"d_acc_{a}_vs_prior"] = fmt_ci(have, f"acc_{a}", "acc_prior")
                d[f"d_u_{a}_vs_prior"] = fmt_ci(have, f"u_{a}", "u_prior")
                if "acc_refs_prompt" in have[0]:
                    d[f"d_acc_{a}_vs_refs_prompt"] = fmt_ci([r for r in have if "acc_refs_prompt" in r], f"acc_{a}", "acc_refs_prompt")
        summ[s] = d
    json.dump(summ, open(OUT / "s4_refs_structured.json", "w"), indent=1)
    with open(RAWOUT / "s4_refs_structured.jsonl", "w") as f:
        for s, rs in recs.items():
            for r in rs:
                f.write(json.dumps({"subset": s, **r}) + "\n")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
