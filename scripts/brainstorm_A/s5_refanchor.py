"""Brainstorm A, step 5: reference-anchored contrasts on the official all_varying_reference subset.

Each candidate option is connected to its nearest reference row(s) in the design graph (fewest differing
varying axes). The model sees the reference row with its observed outcome and the differences, and predicts
the option's yield (one short call per edge). Potentials = mean prediction over an option's edges.
Arms: prior (control twin), refs_prompt (cached), medoid, refanchor, refanchor+medoid gate.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict

import numpy as np

from common import (OUT, RAWOUT, Client, argmax_tb, fmt_ci, hamming, medoid, option_cells, parse_prior, parse_yield,
                    pick_subset, ref_cells, ref_pair_messages, ref_yield, var_axes, rxnopt, prior_relative)
from s4_refs_structured import load_refctl_prior


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--frac", type=float, default=0.5)
    ap.add_argument("--max_refs_per_option", type=int, default=2)
    ap.add_argument("--subset", default="all_ref", choices=["all_ref", "single_ref"])
    args = ap.parse_args()
    cl = Client()
    model = args.model
    pr = load_refctl_prior(model)
    items = [it for it in rxnopt.load((args.subset,)) if it.subset == args.subset]
    items = pick_subset(items, args.frac, salt="bsA5") if args.frac < 1 else items
    print(f"{len(items)} questions from {len({it.doi for it in items})} papers")
    jobs, meta = [], []
    info = {}
    for it in items:
        rr = [r for r in it.refs if ref_yield(r) is not None]
        axes = var_axes(it)
        p = prior_relative(pr.get(it.id), it.n)
        ocells = [option_cells(it, j, axes) for j in range(it.n)]
        rcells = [ref_cells(r, axes) for r in rr]
        edges = []
        for j in range(it.n):
            d = np.array([hamming(ocells[j], rc, axes) for rc in rcells])
            order = np.argsort(d, kind="stable")
            chosen = [int(k) for k in order if d[k] == d[order[0]]][: args.max_refs_per_option]
            for k in chosen:
                edges.append((j, k, int(d[k])))
                jobs.append(dict(messages=ref_pair_messages(it, rr[k], it.options[j], axes), tag="bsA_refanchor",
                                 max_tokens=120, temperature=0.0, seed=0))
                meta.append((it.id, j, k, int(d[k])))
        info[it.id] = {"p": p, "rr": rr, "edges": edges}
    res = cl.run(model, jobs, label="refanchor")
    pred = defaultdict(lambda: defaultdict(list))
    toks = defaultdict(int)
    for (qid, j, k, d), r in zip(meta, res):
        y = parse_yield(r.text)
        toks[qid] += (r.usage or {}).get("prompt_tokens", 0) + (r.usage or {}).get("completion_tokens", 0)
        if y is not None:
            pred[qid][j].append((y, d, k))
    recs = []
    for it in items:
        p = info[it.id]["p"]
        jp = argmax_tb(p)
        rec = {"id": it.id, "paper": it.doi, "n": it.n, "n_refs": len(info[it.id]["rr"]), "tokens": toks[it.id],
               "acc_prior": int(jp in it.answer), "u_prior": it.rel[jp], "random": len(it.answer) / it.n}
        tp = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
        yp = parse_prior(tp, it.n) if tp else None
        if yp is not None:
            jr = argmax_tb(np.asarray(yp), p)
            rec["acc_refs_prompt"] = int(jr in it.answer)
            rec["u_refs_prompt"] = it.rel[jr]
        m, uniq = medoid(it, p)
        rec["medoid_unique"] = int(uniq)
        rec["acc_medoid"] = int(m in it.answer)
        rec["u_medoid"] = it.rel[m]
        phi = np.full(it.n, np.nan)
        dmin = np.full(it.n, np.nan)
        for j, lst in pred[it.id].items():
            phi[j] = float(np.mean([v[0] for v in lst]))
            dmin[j] = min(v[1] for v in lst)
        if np.isnan(phi).all():
            rec["acc_refanchor"] = rec["acc_prior"]; rec["u_refanchor"] = rec["u_prior"]
        else:
            phi_f = np.where(np.isnan(phi), np.nanmean(phi), phi)
            ja = argmax_tb(phi_f, p)
            rec["acc_refanchor"] = int(ja in it.answer)
            rec["u_refanchor"] = it.rel[ja]
            rec["mean_edge_dist"] = float(np.nanmean(dmin))
            # mixtures with the stateless prior (both in yield points)
            for lam in (0.5, 1.0):
                comb = phi_f + lam * (p * 100.0 - p.mean() * 100.0)
                jj = argmax_tb(comb, p)
                rec[f"acc_refanchor+prior{lam}"] = int(jj in it.answer)
                rec[f"u_refanchor+prior{lam}"] = it.rel[jj]
            # medoid gate: keep the medoid unless another option is predicted better by a margin
            for g in (5.0, 10.0):
                jj = ja if (phi_f[ja] - phi_f[m] > g) else m
                rec[f"acc_refanchor_medoidgate{g:.0f}"] = int(jj in it.answer)
                rec[f"u_refanchor_medoidgate{g:.0f}"] = it.rel[jj]
            # the model's prediction for the true best option vs for its chosen option (diagnostic)
            rec["pred_best"] = float(np.nanmax([phi[a] for a in it.answer if not np.isnan(phi[a])] or [np.nan]))
            rec["pred_chosen"] = float(phi_f[ja])
        recs.append(rec)
    arms = sorted({k[4:] for r in recs for k in r if k.startswith("acc_")})
    summ = {"model": model, "subset": args.subset, "n": len(recs), "n_papers": len({r["paper"] for r in recs}),
            "random": float(np.mean([r["random"] for r in recs])),
            "mean_tokens_per_question": float(np.mean([r["tokens"] for r in recs])),
            "mean_edge_dist": float(np.nanmean([r.get("mean_edge_dist", np.nan) for r in recs]))}
    for a in arms:
        have = [r for r in recs if f"acc_{a}" in r]
        summ[f"acc_{a}"] = round(float(np.mean([r[f"acc_{a}"] for r in have])), 4)
        summ[f"u_{a}"] = round(float(np.mean([r[f"u_{a}"] for r in have])), 4)
        if a != "prior":
            summ[f"d_acc_{a}_vs_prior"] = fmt_ci(have, f"acc_{a}", "acc_prior")
            summ[f"d_u_{a}_vs_prior"] = fmt_ci(have, f"u_{a}", "u_prior")
            hv = [r for r in have if "acc_refs_prompt" in r]
            summ[f"d_acc_{a}_vs_refs_prompt"] = fmt_ci(hv, f"acc_{a}", "acc_refs_prompt")
    for u in (0, 1):
        sub = [r for r in recs if r["medoid_unique"] == u]
        if sub:
            summ[f"by_medoid_unique={u}"] = {"n": len(sub), **{f"acc_{a}": round(float(np.mean([r[f"acc_{a}"] for r in sub if f"acc_{a}" in r])), 3) for a in arms}}
    name = f"s5_{args.subset}__{model.replace(':', '_')}__f{args.frac}"
    with open(RAWOUT / f"{name}.jsonl", "w") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    json.dump(summ, open(OUT / f"{name}.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))
    print("spend:", [r for r in cl.spend() if r[0] == "deepseek"])


if __name__ == "__main__":
    main()
