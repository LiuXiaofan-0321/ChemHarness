"""Brainstorm A, step 0: no-LLM structure of RxnOptBench MC questions.

Measures, without any model call:
  * medoid ("standard conditions") heuristic: the option sharing most values with the others
  * answer rate as a function of Hamming distance to the medoid
  * control-experiment (absent component) options
  * reference-variant twins: exact overlap of options with reference rows, nearest-reference heuristics
Diagnostic only (row indices are used for analysis of table layout, never for prediction).
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from chemharness import rxnopt, features as F  # noqa: E402
from fable.common import option_keys, absent_flags, load_meta  # noqa: E402

OUT = ROOT / "runs" / "results" / "brainstorm_A"
OUT.mkdir(parents=True, exist_ok=True)


def var_axes(it):
    return [ax for ax in it.varying_keys if any(ax in o for o in it.options)]


def option_axis_values(it, j, axes):
    """axis -> frozenset of identity keys of option j on that axis ('<empty>' if none)."""
    out = {}
    for ax in axes:
        vals = it.options[j].get(ax, [])
        if not vals:
            out[ax] = frozenset({"<empty>"})
        else:
            out[ax] = frozenset(F.identity_key(ax, c, s) for c, s in vals)
    return out


def ref_axis_values(ref, axes):
    out = {}
    conds = ref.get("conditions", {})
    for ax in axes:
        vals = conds.get(ax, []) or []
        if not vals:
            out[ax] = frozenset({"<empty>"})
        else:
            out[ax] = frozenset(F.identity_key(ax, x.get("content", ""), x.get("SMILES", "") or "") for x in vals)
    return out


def medoid_scores(it):
    axes = var_axes(it)
    vals = [option_axis_values(it, j, axes) for j in range(it.n)]
    n = it.n
    score = np.zeros(n)
    for j in range(n):
        for k in range(n):
            if k == j:
                continue
            score[j] += sum(vals[j][ax] == vals[k][ax] for ax in axes)
    return score, vals, axes


def hamming(a, b, axes):
    return sum(a[ax] != b[ax] for ax in axes)


def acc_of(choice_fn, items):
    hits, utils = [], []
    for it in items:
        j = choice_fn(it)
        hits.append(int(j in it.answer))
        utils.append(it.rel[j])
    return float(np.mean(hits)), float(np.mean(utils)), len(items)


def main():
    res = {}
    items = rxnopt.load(("single", "all"))
    meta = load_meta()
    rng = np.random.default_rng(0)

    # ---- medoid heuristic -------------------------------------------------------
    for s in ("single", "all"):
        sub = [it for it in items if it.subset == s]
        # random
        res[f"{s}|random_acc"] = float(np.mean([len(it.answer) / it.n for it in sub]))
        res[f"{s}|random_util"] = float(np.mean([np.mean(it.rel) for it in sub]))

        def medoid_choice(it, rng=rng):
            sc, _, _ = medoid_scores(it)
            m = sc.max()
            tied = np.flatnonzero(sc >= m - 1e-9)
            return int(rng.choice(tied))

        def antimedoid_choice(it, rng=rng):
            sc, _, _ = medoid_scores(it)
            m = sc.min()
            tied = np.flatnonzero(sc <= m + 1e-9)
            return int(rng.choice(tied))

        a, u, n = acc_of(medoid_choice, sub)
        res[f"{s}|medoid_acc"] = a
        res[f"{s}|medoid_util"] = u
        a, u, n = acc_of(antimedoid_choice, sub)
        res[f"{s}|antimedoid_acc"] = a
        res[f"{s}|antimedoid_util"] = u
        # answer rate vs hamming distance to medoid (unique medoid only)
        byd = defaultdict(list)
        n_unique_medoid = 0
        for it in sub:
            sc, vals, axes = medoid_scores(it)
            tied = np.flatnonzero(sc >= sc.max() - 1e-9)
            if len(tied) != 1 or it.n < 3:
                continue
            n_unique_medoid += 1
            m = int(tied[0])
            for j in range(it.n):
                d = hamming(vals[j], vals[m], axes)
                byd[d].append((int(j in it.answer), it.rel[j], 1.0 / it.n))
        res[f"{s}|n_unique_medoid(n>=3)"] = n_unique_medoid
        res[f"{s}|ans_rate_by_hamming_to_medoid"] = {
            str(d): {"ans_rate": float(np.mean([x[0] for x in v])), "mean_rel": float(np.mean([x[1] for x in v])),
                     "random_rate": float(np.mean([x[2] for x in v])), "n": len(v)}
            for d, v in sorted(byd.items())}
        # how many axes vary, how many levels per axis
        nl = Counter()
        for it in sub:
            sc, vals, axes = medoid_scores(it)
            for ax in axes:
                nl[len({vals[j][ax] for j in range(it.n)})] += 1
        res[f"{s}|levels_per_varying_axis"] = dict(sorted(nl.items()))

        # ---- control experiments ----
        abs_ans, abs_n, nonabs_ans, nonabs_n = 0, 0, 0, 0
        for it in sub:
            axes = var_axes(it)
            for j in range(it.n):
                ab = absent_flags(it, j, axes)
                if ab:
                    abs_n += 1
                    abs_ans += int(j in it.answer)
                else:
                    nonabs_n += 1
                    nonabs_ans += int(j in it.answer)
        res[f"{s}|absent_option_ans_rate"] = abs_ans / max(abs_n, 1)
        res[f"{s}|absent_option_frac"] = abs_n / max(abs_n + nonabs_n, 1)
        res[f"{s}|nonabsent_option_ans_rate"] = nonabs_ans / max(nonabs_n, 1)

        # ---- table layout diagnostics (row index; NOT usable for prediction) ----
        last_row_is_ans, n_rows_known = 0, 0
        rel_row_of_ans = []
        for it in sub:
            rows = meta[it.id]["rows"]
            try:
                rows_i = [int(r) for r in rows]
            except (TypeError, ValueError):
                continue
            if len(rows_i) != it.n:
                continue
            n_rows_known += 1
            ans_rows = [rows_i[a] for a in it.answer]
            nt = meta[it.id]["n_table"] or max(rows_i)
            rel_row_of_ans.append(min(ans_rows) / max(nt, 1))
            if max(rows_i) in ans_rows:
                last_row_is_ans += 1
        res[f"{s}|diag_frac_answer_is_last_listed_row"] = last_row_is_ans / max(n_rows_known, 1)
        res[f"{s}|diag_mean_relative_row_of_answer"] = float(np.mean(rel_row_of_ans)) if rel_row_of_ans else None

    # ---- reference twins ------------------------------------------------------
    refs = rxnopt.load(("single_ref", "all_ref"))
    for s in ("single_ref", "all_ref"):
        sub = [it for it in refs if it.subset == s]
        res[f"{s}|n"] = len(sub)
        res[f"{s}|random_acc"] = float(np.mean([len(it.answer) / it.n for it in sub]))
        exact_opt, exact_opt_ans, n_opt = 0, 0, 0
        n_q_with_exact = 0
        near_best_hits, near_best_util = [], []
        far_best_hits = []
        best_ref_yield_vs_ans = []
        ref_in_option_space = 0
        n_refs = 0
        for it in sub:
            axes = var_axes(it)
            ovals = [option_axis_values(it, j, axes) for j in range(it.n)]
            rvals = [ref_axis_values(r, axes) for r in it.refs]
            ry = [(r.get("outcome") or {}).get("yield") for r in it.refs]
            q_exact = False
            for j in range(it.n):
                n_opt += 1
                if any(ovals[j] == rv for rv in rvals):
                    exact_opt += 1
                    exact_opt_ans += int(j in it.answer)
                    q_exact = True
            n_q_with_exact += q_exact
            for rv in rvals:
                n_refs += 1
                if any(ovals[j] == rv for j in range(it.n)):
                    ref_in_option_space += 1
            # nearest option to the best reference row
            if any(y is not None for y in ry):
                b = int(np.nanargmax([y if y is not None else -1 for y in ry]))
                d = [hamming(ovals[j], rvals[b], axes) for j in range(it.n)]
                tied = np.flatnonzero(np.array(d) == min(d))
                j = int(rng.choice(tied))
                near_best_hits.append(int(j in it.answer))
                near_best_util.append(it.rel[j])
                tied = np.flatnonzero(np.array(d) == max(d))
                j = int(rng.choice(tied))
                far_best_hits.append(int(j in it.answer))
                # answer absolute yield vs best ref yield
                ya = meta[it.id.replace("_ref", "")]["yields"] if it.id.replace("_ref", "") in meta else None
                if ya and len(ya) == it.n and ya[it.answer[0]] is not None:
                    best_ref_yield_vs_ans.append((ry[b], ya[it.answer[0]]))
        res[f"{s}|frac_options_exactly_equal_to_a_ref_row"] = exact_opt / max(n_opt, 1)
        res[f"{s}|ans_rate_among_exact_matches"] = exact_opt_ans / max(exact_opt, 1)
        res[f"{s}|frac_questions_with_exact_match"] = n_q_with_exact / len(sub)
        res[f"{s}|frac_refs_inside_option_space"] = ref_in_option_space / max(n_refs, 1)
        res[f"{s}|nearest_to_best_ref_acc"] = float(np.mean(near_best_hits))
        res[f"{s}|nearest_to_best_ref_util"] = float(np.mean(near_best_util))
        res[f"{s}|farthest_from_best_ref_acc"] = float(np.mean(far_best_hits))
        if best_ref_yield_vs_ans:
            arr = np.array(best_ref_yield_vs_ans, dtype=float)
            res[f"{s}|frac_answer_yield_above_best_ref"] = float(np.mean(arr[:, 1] > arr[:, 0]))
            res[f"{s}|median_best_ref_yield"] = float(np.median(arr[:, 0]))
            res[f"{s}|median_answer_yield"] = float(np.median(arr[:, 1]))

    json.dump(res, open(OUT / "s0_structure.json", "w"), indent=1)
    for k, v in res.items():
        if isinstance(v, dict):
            print(k)
            for kk, vv in v.items():
                print("   ", kk, vv)
        else:
            print(f"{k}: {v}")


if __name__ == "__main__":
    main()
