"""Brainstorm A, step 1 (zero LLM cost): dissect the strongest existing method (stateless per-option scoring).

D1  all-varying: how often does the model's choice coincide with the design medoid? Accuracy on
    unique-medoid vs non-unique-medoid questions ("table archaeology" hypothesis).
D2  all_ref: why do same-table reference rows in the prompt hurt? Cached refs-in-prompt outputs vs the
    combined stateless outputs; shift of the choice towards the option nearest to the best reference row.
D3  single_ref: the best-reference-level heuristic vs the model; oracle union.
"""
from __future__ import annotations

import json
from collections import Counter

import numpy as np

from common import (OUT, Client, hamming, medoid, medoid_scores, option_cells, parse_prior, ref_cells, ref_yield,
                    ref_as_option, var_axes, rxnopt, stream, prior_relative, paired, fmt_ci)


def main():
    res = {}
    cl = Client()
    tags = ["deepseek-flash__s0", "deepseek-v4-pro__s0", "glm-4.5__s0", "glm-4.5-air__s0"]
    pri = {t: stream.load_prior(t) for t in tags}
    items = rxnopt.load(("single", "all"))
    allv = [it for it in items if it.subset == "all"]

    # ---- D1 ----
    d1 = {}
    for t in tags:
        same, acc_u, acc_nu, n_u, n_nu, acc_when_same, acc_when_diff, n_same = 0, 0, 0, 0, 0, 0, 0, 0
        for it in allv:
            p = prior_relative(pri[t].get(it.id), it.n)
            j0 = int(np.argmax(p))
            m, uniq = medoid(it)
            if uniq and it.n >= 3:
                n_u += 1
                acc_u += int(j0 in it.answer)
                if j0 == m:
                    same += 1
                    acc_when_same += int(j0 in it.answer)
                else:
                    acc_when_diff += int(j0 in it.answer)
            else:
                n_nu += 1
                acc_nu += int(j0 in it.answer)
        d1[t] = {"n_unique_medoid": n_u, "acc_unique": acc_u / n_u, "frac_choice_is_medoid": same / n_u,
                 "random_rate_of_hitting_medoid": float(np.mean([1 / it.n for it in allv if medoid(it)[1] and it.n >= 3])),
                 "acc_when_choice_is_medoid": acc_when_same / max(same, 1),
                 "acc_when_choice_is_not_medoid": acc_when_diff / max(n_u - same, 1),
                 "n_non_unique": n_nu, "acc_non_unique": acc_nu / n_nu}
    res["D1_table_archaeology"] = d1

    # ---- D2 / D3: cached outputs of the e3 arms on the reference subsets ----
    refs = rxnopt.load(("single_ref", "all_ref"))
    model = "deepseek-flash"
    recs = {"single_ref": [], "all_ref": []}
    miss = 0
    rng = np.random.default_rng(0)
    for it in refs:
        rr = [r for r in it.refs if ref_yield(r) is not None]
        if len(rr) < 2:
            continue
        axes = var_axes(it)
        comb = rxnopt.Item(**{**it.__dict__})
        comb.options = it.options + [ref_as_option(r, list(it.varying_keys)) for r in rr]
        comb.refs = []
        tc = cl.cached(model, rxnopt.prior_messages(comb), max_tokens=1500, temperature=0.0)
        tp = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
        if tc is None or tp is None:
            miss += 1
            continue
        yc = parse_prior(tc, comb.n)
        yp = parse_prior(tp, it.n)
        if yc is None or yp is None:
            miss += 1
            continue
        p_state = np.asarray(yc[: it.n])
        p_refs = np.asarray(yp)
        js = int(np.argmax(p_state + 1e-9 * np.arange(it.n)[::-1]))
        jp = int(np.argmax(p_refs + 1e-9 * np.arange(it.n)[::-1]))
        ocells = [option_cells(it, j, axes) for j in range(it.n)]
        rcells = [ref_cells(r, axes) for r in rr]
        ry = np.array([ref_yield(r) for r in rr])
        b = int(np.argmax(ry))
        dist_best = np.array([hamming(ocells[j], rcells[b], axes) for j in range(it.n)])
        nearest = set(np.flatnonzero(dist_best == dist_best.min()).tolist())
        jn = int(rng.choice(sorted(nearest)))
        # single-varying: "best reference level" heuristic = nearest option to best ref on the varying axes
        rec = {"id": it.id, "paper": it.doi, "n": it.n, "n_refs": len(rr),
               "acc_state": int(js in it.answer), "acc_refs": int(jp in it.answer), "acc_near": int(jn in it.answer),
               "u_state": it.rel[js], "u_refs": it.rel[jp], "u_near": it.rel[jn],
               "state_is_nearest": int(js in nearest), "refs_is_nearest": int(jp in nearest),
               "dist_state": int(dist_best[js]), "dist_refs": int(dist_best[jp]),
               "ans_is_nearest": int(any(a in nearest for a in it.answer)),
               "union_state_near": int(js in it.answer or jn in it.answer),
               "best_ref_y": float(ry[b]), "mean_ref_y": float(ry.mean()),
               "state_pred_of_chosen": float(p_state[js]), "refs_pred_of_chosen": float(p_refs[jp]),
               "state_mean_pred": float(p_state.mean()), "refs_mean_pred": float(p_refs.mean())}
        if it.subset == "all_ref":
            m, uniq = medoid(it)
            rec["state_is_medoid"] = int(js == m and uniq)
            rec["refs_is_medoid"] = int(jp == m and uniq)
            rec["medoid_unique"] = int(uniq)
            rec["acc_medoid"] = int(m in it.answer) if uniq else None
        recs[it.subset].append(rec)
    res["cache_misses"] = miss
    for s, rs in recs.items():
        if not rs:
            continue
        M = lambda k: float(np.mean([r[k] for r in rs if r.get(k) is not None]))
        d = {"n": len(rs), "acc_stateless(comb)": M("acc_state"), "acc_refs_prompt": M("acc_refs"),
             "acc_nearest_to_best_ref": M("acc_near"), "ans_is_nearest_rate": M("ans_is_nearest"),
             "oracle_union_stateless_or_nearest": M("union_state_near"),
             "choice_is_nearest: stateless": M("state_is_nearest"), "choice_is_nearest: refs_prompt": M("refs_is_nearest"),
             "mean_dist_to_best_ref: stateless": M("dist_state"), "mean_dist_to_best_ref: refs_prompt": M("dist_refs"),
             "mean_pred_yield: stateless": M("state_mean_pred"), "mean_pred_yield: refs_prompt": M("refs_mean_pred"),
             "mean_best_ref_yield": M("best_ref_y"),
             "d_refs_prompt_vs_stateless": fmt_ci(rs, "acc_refs", "acc_state"),
             "d_nearest_vs_stateless": fmt_ci(rs, "acc_near", "acc_state")}
        if s == "all_ref":
            d["choice_is_medoid: stateless"] = M("state_is_medoid")
            d["choice_is_medoid: refs_prompt"] = M("refs_is_medoid")
            d["medoid_unique_frac"] = M("medoid_unique")
            d["acc_medoid(unique only)"] = M("acc_medoid")
        res[f"D2D3_{s}"] = d
    json.dump(res, open(OUT / "s1_dissect.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
