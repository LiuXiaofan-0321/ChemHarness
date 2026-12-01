"""Part C: cross-fitted mechanism variants on cached priors (no API calls).

For each prior (4 models, their consensus, and any extra prior files passed via --extra) and each
transfer mode (near = 10-fold by paper, far = leave-one-transformation-class-out) we fit a residual
model on training papers only and read out argmax(p + kappa * e_hat). Variants:
  chem      identity (varying axes) + absent flags + temperature/time z + popularity   [E2 reproduction]
  pos       option position only (relative position, is-first)                        [non-chemistry control]
  chem+pos  both
  ebar      consensus residual (mean over models) as the training target, chem+pos features
  zscore    residual in within-question z-score space (robust to the scale of p), chem+pos
  bt        Bradley-Terry pairwise logistic residual (pairs of options), chem+pos
  stack     per-scope stacking of all model priors (predicts the outcome directly)
Gate: kappa in {0, 0.5, 1} chosen for test fold f from the out-of-fold utility on the other folds
(no test leakage). Paired gains vs the stateless prior, paper-clustered bootstrap CIs.
Writes runs/results/fable/c_variants.json and c_variants.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import xfit as X  # noqa: E402

KAPPAS = (0.5, 1.0)


def f_chem(r):
    f = {f"id|{k}": 1.0 for k in r["keys_var"]}
    for a in r["absent"].split("+") if r["absent"] else []:
        f[f"absent|{a}"] = 1.0
    if r["temp_z"]:
        f["num|temp_z"] = r["temp_z"]
    if r["time_z"]:
        f["num|time_z"] = r["time_z"]
    if not np.isnan(r["pop_mean"]):
        f["pop|mean"] = r["pop_mean"]
        f["pop|max"] = r["pop_max"]
    return f


def f_pos(r):
    return {"pos|rel": r["relpos"], "pos|first": 1.0 if r["j"] == 0 else 0.0, "pos|rel2": r["relpos"] ** 2}


def f_chem_pos(r):
    f = f_chem(r)
    f.update(f_pos(r))
    return f


def make_stack_fn(tags):
    def f(r):
        return {f"stack|{t}": r[f"pc_{t}"] for t in tags}
    return f


def bt_crossfit(df, p, feat_fn, folds, scopes=("global", "primary"), Cs=(0.03, 0.1, 0.3, 1.0)):
    """Pairwise logistic residual model. Returns per-row correction in p units (centred within question)."""
    rows = df.to_dict("records")
    dicts = [X.expand(feat_fn(r), r, scopes) for r in rows]
    qid = df["id"].to_numpy()
    y = df["y"].to_numpy()
    paper = df["paper"].to_numpy()
    # pairs within question
    order = np.argsort(qid, kind="stable")
    starts = np.flatnonzero(np.r_[True, qid[order][1:] != qid[order][:-1], True])
    pairs = []
    for a, b in zip(starts[:-1], starts[1:]):
        idx = order[a:b]
        for i in range(len(idx)):
            for j in range(i + 1, len(idx)):
                ii, jj = idx[i], idx[j]
                if abs(y[ii] - y[jj]) < 1e-9:
                    continue
                pairs.append((ii, jj, 1 if y[ii] > y[jj] else 0))
    pairs = np.array(pairs)
    out = np.zeros(len(df))
    for tr, te in folds:
        vocab = {}
        Xall_tr = X.to_matrix([dicts[i] for i in np.flatnonzero(tr)], vocab, grow=True)
        pos_of = {int(i): k for k, i in enumerate(np.flatnonzero(tr))}
        ptr = pairs[tr[pairs[:, 0]] & tr[pairs[:, 1]]]
        A = Xall_tr[[pos_of[int(i)] for i in ptr[:, 0]]] - Xall_tr[[pos_of[int(i)] for i in ptr[:, 1]]]
        dp = (p[ptr[:, 0]] - p[ptr[:, 1]])[:, None]
        Z = sparse.hstack([A, sparse.csr_matrix(dp)]).tocsr()
        lab = ptr[:, 2]
        # inner CV on C by paper groups
        gtr = paper[ptr[:, 0]]
        ug = np.unique(gtr)
        rng = np.random.default_rng(0)
        fold_of = dict(zip(ug, rng.integers(0, 4, len(ug))))
        fid = np.array([fold_of[g] for g in gtr])
        best, bestC = -np.inf, Cs[-1]
        for Cc in Cs:
            ll = 0.0
            for f in range(4):
                m = LogisticRegression(C=Cc, fit_intercept=False, max_iter=2000).fit(Z[fid != f], lab[fid != f])
                pr = np.clip(m.predict_proba(Z[fid == f])[:, 1], 1e-6, 1 - 1e-6)
                ll += float(np.sum(lab[fid == f] * np.log(pr) + (1 - lab[fid == f]) * np.log(1 - pr)))
            if ll > best:
                best, bestC = ll, Cc
        m = LogisticRegression(C=bestC, fit_intercept=False, max_iter=5000).fit(Z, lab)
        w = m.coef_.ravel()
        b = w[-1]
        Xte = X.to_matrix([dicts[i] for i in np.flatnonzero(te)], vocab, grow=False)
        if Xte.shape[1] < len(vocab):
            Xte = sparse.hstack([Xte, sparse.csr_matrix((Xte.shape[0], len(vocab) - Xte.shape[1]))]).tocsr()
        s = Xte @ w[:-1]
        s = s / max(b, 0.5)  # logit units -> p units (b = weight of the prior difference)
        out[te] = X.center_by(s, qid[te])
    return out


def gate_choice(df, p, ehat, folds, kappas=(0.0, 0.5, 1.0)):
    """Per-fold kappa chosen from out-of-fold utility on the other folds; returns per-row kappa."""
    util = {}
    for k in kappas:
        ch = X.decide(df, p + k * ehat)
        util[k] = (ch * df["y"].to_numpy())
    paper = df["paper"].to_numpy()
    kap = np.zeros(len(df))
    for f, (tr, te) in enumerate(folds):
        # other folds' test rows = training rows of this fold (OOF predictions exist for them)
        best, bk = -np.inf, 0.0
        for k in kappas:
            u = util[k][tr].sum()
            if u > best + 1e-12:
                best, bk = u, k
        kap[te] = bk
    return kap


def evaluate(df, p, ehat, folds, base_q):
    out = {}
    for k in KAPPAS:
        qm = X.question_metrics(df, X.decide(df, p + k * ehat))
        m, lo, hi = X.paired(qm, base_q, "acc")
        mu, lou, hiu = X.paired(qm, base_q, "util")
        out[f"dacc@{k}"] = [m, lo, hi]
        out[f"dutil@{k}"] = [mu, lou, hiu]
    kap = gate_choice(df, p, ehat, folds)
    qm = X.question_metrics(df, X.decide(df, p + kap * ehat))
    m, lo, hi = X.paired(qm, base_q, "acc")
    mu, lou, hiu = X.paired(qm, base_q, "util")
    out["dacc@gate"] = [m, lo, hi]
    out["dutil@gate"] = [mu, lou, hiu]
    out["gate_kappa_mean"] = float(kap.mean())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", nargs="+", default=["chem", "pos", "chem+pos", "ebar", "zscore", "bt", "stack"])
    ap.add_argument("--modes", nargs="+", default=["near", "far"])
    ap.add_argument("--extra", nargs="*", default=[], help="extra prior files (runs/priors/<tag>.jsonl) to evaluate")
    ap.add_argument("--out", default="c_variants")
    args = ap.parse_args()
    df = C.build_frame()
    tags = C.tags_of(df)
    priors = {t: df[f"p_{t}"].to_numpy() for t in tags}
    priors["consensus"] = np.vstack([df[f"p_{t}"].to_numpy() for t in tags]).T.mean(1)
    for tag in args.extra:
        pr = C.load_priors([tag])[tag]
        vals = np.zeros(len(df))
        for qid, g in df.groupby("id"):
            vals[g.index] = C.prior_rel(pr.get(qid), len(g))
        priors[tag] = vals
    E = np.vstack([df[f"e_{t}"].to_numpy() for t in tags]).T
    ebar = E.mean(1)
    yc = df["yc"].to_numpy()
    y = df["y"].to_numpy()
    qid = df["id"].to_numpy()
    results = {}
    lines = ["# Part C: cross-fitted mechanism variants (paired gains in pp vs the stateless prior, paper-clustered 95% CI)", ""]
    for mode in args.modes:
        folds = X.paper_folds(df) if mode == "near" else X.class_folds(df)
        lines += [f"## {mode}", "", "| prior | variant | rho(e) | dacc@0.5 | dacc@1 | dutil@1 | dacc@gate | dutil@gate | gate mean kappa |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for pname, p in priors.items():
            base_q = X.question_metrics(df, X.decide(df, p))
            base_acc = float(base_q["acc"].mean())
            e = X.center_by(y - p, qid)
            for v in args.variants:
                if v == "stack":
                    pred, _ = X.crossfit(df, yc, make_stack_fn(tags), folds)
                    ehat = pred - X.center_by(p, qid)  # so that p + ehat = stacked prediction (centred)
                    r = X.rho(e, ehat)
                elif v == "bt":
                    ehat = bt_crossfit(df, p, f_chem_pos, folds)
                    r = X.rho(e, ehat)
                elif v == "zscore":
                    sd_y = pd.Series(y).groupby(qid).transform("std").fillna(1.0).replace(0, 1.0).to_numpy()
                    sd_p = pd.Series(p).groupby(qid).transform("std").fillna(1.0).replace(0, 1.0).to_numpy()
                    tz = yc / sd_y - X.center_by(p, qid) / sd_p
                    pred, _ = X.crossfit(df, tz, f_chem_pos, folds)
                    ehat = pred * sd_p  # back to p units
                    r = X.rho(e, ehat)
                else:
                    fn = {"chem": f_chem, "pos": f_pos, "chem+pos": f_chem_pos, "ebar": f_chem_pos}[v]
                    target = ebar if v == "ebar" else (y - p)
                    pred, _ = X.crossfit(df, target, fn, folds)
                    ehat = pred
                    r = X.rho(e, ehat)
                ev = evaluate(df, p, ehat, folds, base_q)
                ev["rho"] = r
                ev["base_acc"] = base_acc
                results[f"{mode}|{pname}|{v}"] = ev
                row = (f"| {pname} (acc {base_acc:.3f}) | {v} | {r:+.3f} | {X.fmt(*ev['dacc@0.5'])} | {X.fmt(*ev['dacc@1.0'])} | "
                       f"{X.fmt(*ev['dutil@1.0'])} | {X.fmt(*ev['dacc@gate'])} | {X.fmt(*ev['dutil@gate'])} | {ev['gate_kappa_mean']:.2f} |")
                lines.append(row)
                print(row, flush=True)
        lines.append("")
    (C.OUT / f"{args.out}.json").write_text(json.dumps(results, indent=1, default=float))
    (C.OUT / f"{args.out}.md").write_text("\n".join(lines) + "\n")
    print("wrote", C.OUT / f"{args.out}.md")


if __name__ == "__main__":
    main()
