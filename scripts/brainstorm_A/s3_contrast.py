"""Brainstorm A, step 3: contrast elicitation on the design graph (base MC subsets, no reference rows).

Arms (all deepseek-flash unless --model):
  prior      cached stateless per-option yields (runs/priors/<model>__s0.jsonl)         1 call
  shufK      stateless with K shuffled option orders averaged (compute-matched control)  K calls
  anchored   one call: medoid (or prior-argmax) as reference point, others as deviations 1 call
  star       pairwise contrasts anchor-vs-option in both orders, HodgeRank potentials   2(n-1) calls
  allpairs   all pairwise contrasts in both orders (single-varying), HodgeRank + BT    n(n-1) calls
Records per question in runs/brainstorm_A/s3_<kind>__<model>.jsonl; summary in runs/results/brainstorm_A/.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import defaultdict

import numpy as np

from common import (OUT, RAWOUT, Client, anchored_messages, argmax_tb, bt_scores, fmt_ci, hodge_potentials, medoid,
                    pair_messages, parse_deltas, parse_pair, parse_prior, pick_subset, prior_relative, rxnopt, stream,
                    var_axes)


def shuffled_prior_jobs(items, seed):
    jobs, perms = [], {}
    for it in items:
        rng = np.random.default_rng(int(hashlib.sha256(f"{it.id}|{seed}".encode()).hexdigest()[:8], 16))
        perm = list(rng.permutation(it.n))
        perms[it.id] = perm
        it2 = copy.copy(it)
        it2.options = [it.options[k] for k in perm]
        jobs.append(dict(messages=rxnopt.prior_messages(it2), tag="prior", max_tokens=1500, temperature=0.0, seed=seed))
    return jobs, perms


def unshuffle(ys, perm):
    orig = [0.0] * len(perm)
    for i, k in enumerate(perm):
        orig[k] = ys[i]
    return orig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--kind", choices=["all", "single"], required=True)
    ap.add_argument("--frac", type=float, default=1.0, help="paper-level subsample fraction")
    ap.add_argument("--arms", nargs="+", default=["anchored"])
    ap.add_argument("--shuf_k", type=int, default=4)
    ap.add_argument("--max_pairs", type=int, default=15)
    ap.add_argument("--workers", type=int, default=0)
    args = ap.parse_args()
    items = [it for it in rxnopt.load(("single", "all")) if it.subset == args.kind]
    items = pick_subset(items, args.frac) if args.frac < 1 else items
    print(f"{len(items)} {args.kind} questions from {len({it.doi for it in items})} papers")
    cl = Client()
    model = args.model
    tag = model.replace(":", "_")
    pri = stream.load_prior(f"{tag}__s0")
    P = {it.id: prior_relative(pri.get(it.id), it.n) for it in items}
    recs = {it.id: {"id": it.id, "paper": it.doi, "n": it.n, "tokens": {}} for it in items}
    for it in items:
        p = P[it.id]
        j = argmax_tb(p)
        recs[it.id]["acc_prior"] = int(j in it.answer)
        recs[it.id]["u_prior"] = it.rel[j]
        m, uniq = medoid(it, p)
        recs[it.id]["medoid"] = m
        recs[it.id]["medoid_unique"] = int(uniq)
        recs[it.id]["acc_medoid"] = int(m in it.answer)
        recs[it.id]["u_medoid"] = it.rel[m]
        recs[it.id]["random"] = len(it.answer) / it.n

    # ---- shuffled-order self-consistency control ----
    if any(a.startswith("shuf") for a in args.arms):
        K = args.shuf_k
        acc_y = {it.id: [P[it.id] * 100.0] for it in items}  # original order counts as sample 0
        for seed in range(1, K):
            jobs, perms = shuffled_prior_jobs(items, seed)
            res = cl.run(model, jobs, workers=args.workers or None, label=f"shuf{seed}")
            for it, r in zip(items, res):
                ys = parse_prior(r.text, it.n)
                recs[it.id]["tokens"][f"shuf{seed}"] = (r.usage or {}).get("prompt_tokens", 0) + (r.usage or {}).get("completion_tokens", 0)
                if ys is not None:
                    acc_y[it.id].append(np.asarray(unshuffle(ys, perms[it.id])))
        for it in items:
            avg = np.mean(acc_y[it.id], axis=0)
            j = argmax_tb(avg, P[it.id])
            recs[it.id][f"acc_shuf{K}"] = int(j in it.answer)
            recs[it.id][f"u_shuf{K}"] = it.rel[j]
            recs[it.id]["n_shuf_samples"] = len(acc_y[it.id])

    # ---- anchored single call ----
    if "anchored" in args.arms:
        jobs, meta = [], []
        for it in items:
            axes = var_axes(it)
            msgs, others = anchored_messages(it, recs[it.id]["medoid"], axes)
            jobs.append(dict(messages=msgs, tag="bsA_anchored", max_tokens=1200, temperature=0.0, seed=0))
            meta.append(others)
        res = cl.run(model, jobs, workers=args.workers or None, label="anchored")
        for it, r, others in zip(items, res, meta):
            d = parse_deltas(r.text, len(others))
            recs[it.id]["tokens"]["anchored"] = (r.usage or {}).get("prompt_tokens", 0) + (r.usage or {}).get("completion_tokens", 0)
            phi = np.zeros(it.n)
            if d is not None:
                for k, j in enumerate(others):
                    phi[j] = d[k]
                recs[it.id]["anchored_parsed"] = 1
            else:
                recs[it.id]["anchored_parsed"] = 0
                phi = P[it.id] - P[it.id][recs[it.id]["medoid"]]  # fall back to the prior
            j = argmax_tb(phi, P[it.id])
            recs[it.id]["acc_anchored"] = int(j in it.answer)
            recs[it.id]["u_anchored"] = it.rel[j]
            recs[it.id]["anchored_keeps_anchor"] = int(j == recs[it.id]["medoid"])
            # combination with the prior (prior in yield points, deltas in yield points)
            for lam in (0.5, 1.0):
                comb = lam * (P[it.id] * 100.0 - P[it.id][recs[it.id]["medoid"]] * 100.0) + phi
                jj = argmax_tb(comb, P[it.id])
                recs[it.id][f"acc_anchored+prior{lam}"] = int(jj in it.answer)
                recs[it.id][f"u_anchored+prior{lam}"] = it.rel[jj]

    # ---- pairwise contrasts ----
    if "star" in args.arms or "allpairs" in args.arms:
        jobs, meta = [], []
        for it in items:
            axes = var_axes(it)
            m = recs[it.id]["medoid"]
            if "allpairs" in args.arms:
                pairs = [(i, j) for i in range(it.n) for j in range(i + 1, it.n)]
                if len(pairs) > args.max_pairs:  # keep pairs among the prior's top options first
                    order = list(np.argsort(-P[it.id]))
                    rank = {j: r for r, j in enumerate(order)}
                    pairs.sort(key=lambda ij: rank[ij[0]] + rank[ij[1]])
                    pairs = pairs[: args.max_pairs]
            else:
                pairs = [(m, j) for j in range(it.n) if j != m]
            for i, j in pairs:
                for a, b in ((i, j), (j, i)):
                    jobs.append(dict(messages=pair_messages(it, it.options[a], it.options[b], axes), tag="bsA_pair",
                                     max_tokens=200, temperature=0.0, seed=0))
                    meta.append((it.id, a, b))
        res = cl.run(model, jobs, workers=args.workers or None, label="pairs")
        by_q = defaultdict(list)
        for (qid, a, b), r in zip(meta, res):
            pr = parse_pair(r.text)
            recs[qid]["tokens"]["pairs"] = recs[qid]["tokens"].get("pairs", 0) + (r.usage or {}).get("prompt_tokens", 0) + (r.usage or {}).get("completion_tokens", 0)
            if pr is not None:
                by_q[qid].append((a, b, pr[0], pr[1]))
        arm = "allpairs" if "allpairs" in args.arms else "star"
        for it in items:
            comps = by_q.get(it.id, [])
            recs[it.id]["n_pair_judgements"] = len(comps)
            if not comps:
                recs[it.id][f"acc_{arm}"] = recs[it.id]["acc_prior"]
                recs[it.id][f"u_{arm}"] = recs[it.id]["u_prior"]
                continue
            # position-debiased edges: both orders of the same unordered pair averaged
            agg = defaultdict(list)
            for a, b, p, d in comps:
                key = (min(a, b), max(a, b))
                sign = 1.0 if (a, b) == key else -1.0  # orient as key[0] -> key[1]
                agg[key].append((sign * d, 0.5 + sign * (p - 0.5)))
            edges, bt_comps = [], []
            for (i, j), vals in agg.items():
                d = float(np.mean([v[0] for v in vals]))
                p = float(np.mean([v[1] for v in vals]))
                edges.append((i, j, d, 1.0))
                bt_comps.append((i, j, p))
            phi = hodge_potentials(it.n, edges)
            j = argmax_tb(phi, P[it.id])
            recs[it.id][f"acc_{arm}"] = int(j in it.answer)
            recs[it.id][f"u_{arm}"] = it.rel[j]
            if arm == "allpairs":
                s = bt_scores(it.n, bt_comps)
                jb = argmax_tb(s, P[it.id])
                recs[it.id]["acc_allpairs_bt"] = int(jb in it.answer)
                recs[it.id]["u_allpairs_bt"] = it.rel[jb]
            # probability-weighted variant on the star: expected sign
            for lam in (0.5, 1.0):
                comb = lam * (P[it.id] * 100.0 - P[it.id].mean() * 100.0) + (phi - phi.mean())
                jj = argmax_tb(comb, P[it.id])
                recs[it.id][f"acc_{arm}+prior{lam}"] = int(jj in it.answer)
                recs[it.id][f"u_{arm}+prior{lam}"] = it.rel[jj]
            # order-consistency diagnostic: fraction of pairs where both orders agree on the sign
            agree = [np.sign(v[0][0]) == np.sign(v[1][0]) for v in agg.values() if len(v) == 2 and v[0][0] != 0 and v[1][0] != 0]
            recs[it.id]["pair_order_agreement"] = float(np.mean(agree)) if agree else None

    # ---- summary ----
    rs = list(recs.values())
    arms = sorted({k[4:] for r in rs for k in r if k.startswith("acc_")})
    summ = {"model": model, "kind": args.kind, "n": len(rs), "n_papers": len({r["paper"] for r in rs}),
            "random": float(np.mean([r["random"] for r in rs]))}
    for a in arms:
        have = [r for r in rs if f"acc_{a}" in r]
        summ[f"acc_{a}"] = float(np.mean([r[f"acc_{a}"] for r in have]))
        summ[f"u_{a}"] = float(np.mean([r[f"u_{a}"] for r in have]))
        if a != "prior":
            summ[f"d_acc_{a}_vs_prior"] = fmt_ci(have, f"acc_{a}", "acc_prior")
            summ[f"d_u_{a}_vs_prior"] = fmt_ci(have, f"u_{a}", "u_prior")
    for a in arms:
        if a.startswith("shuf"):
            for b in arms:
                if b not in ("prior", a) and not b.startswith("shuf"):
                    have = [r for r in rs if f"acc_{a}" in r and f"acc_{b}" in r]
                    summ[f"d_acc_{b}_vs_{a}"] = fmt_ci(have, f"acc_{b}", f"acc_{a}")
    tok = defaultdict(list)
    for r in rs:
        for k, v in r["tokens"].items():
            tok[k].append(v)
    summ["mean_tokens_per_question"] = {k: float(np.mean(v)) for k, v in tok.items()}
    if "anchored" in args.arms:
        summ["anchored_parsed_frac"] = float(np.mean([r.get("anchored_parsed", 0) for r in rs]))
        summ["anchored_keeps_anchor_frac"] = float(np.mean([r.get("anchored_keeps_anchor", 0) for r in rs]))
    if "star" in args.arms or "allpairs" in args.arms:
        pa = [r["pair_order_agreement"] for r in rs if r.get("pair_order_agreement") is not None]
        summ["pair_order_sign_agreement"] = float(np.mean(pa)) if pa else None
    # by medoid uniqueness
    for u in (0, 1):
        sub = [r for r in rs if r["medoid_unique"] == u]
        if sub:
            summ[f"by_medoid_unique={u}"] = {"n": len(sub), **{f"acc_{a}": float(np.mean([r[f"acc_{a}"] for r in sub if f"acc_{a}" in r])) for a in arms}}
    name = f"s3_{args.kind}__{tag}__{'_'.join(args.arms)}__f{args.frac}"
    with open(RAWOUT / f"{name}.jsonl", "w") as f:
        for r in rs:
            f.write(json.dumps(r) + "\n")
    json.dump(summ, open(OUT / f"{name}.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))
    print("spend:", [r for r in cl.spend() if r[0] == "deepseek"])


if __name__ == "__main__":
    main()
