"""Part A2 (fixed): how much does knowing other rows of the same table tell you about the ranking?

Protocols (no leave-one-out bias: every evaluated option is predicted from the same training rows):
  half-table : all-varying question; rows split at random into train/test halves (>= 2 each);
               additive identity ridge fitted on the train half predicts the test half; evaluate the
               within-test-half ranking (R2 of centred outcome, top-1 among test rows, random baseline).
  other-rows : single-varying question; train on the table rows NOT in the question (all of them),
               predict the question's options; random tie-breaking; 'always option 1' baseline;
               combination with each model's stateless prior (paired CIs).
  k-rows     : other-rows with only the k most 'informative' (random) rows, k = 2, 4, 8, all.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import xfit as X  # noqa: E402

OUT = C.OUT / "a2_table_oracle.json"


def feats_id(r):
    return {f"id|{k}": 1.0 for k in r["keys_var"]}


def feats_all(r):
    return {f"id|{k}": 1.0 for k in r["keys_all"]}


def fit_predict(train: pd.DataFrame, test: pd.DataFrame, fn, alpha=1.0):
    vocab = {}
    Xo = X.to_matrix([fn(r) for r in train.to_dict("records")], vocab, grow=True).toarray()
    Xq = X.to_matrix([fn(r) for r in test.to_dict("records")], vocab, grow=False)
    if Xq.shape[1] < Xo.shape[1]:
        Xq = sparse.hstack([Xq, sparse.csr_matrix((Xq.shape[0], Xo.shape[1] - Xq.shape[1]))])
    Xq = Xq.toarray()
    yo = train["y"].to_numpy()
    mu = yo.mean()
    w = np.linalg.solve(Xo.T @ Xo + alpha * np.eye(Xo.shape[1]), Xo.T @ (yo - mu))
    return mu + Xq @ w


def main():
    df = C.build_frame()
    tags = C.tags_of(df)
    res = {}
    alls = df[df["subset"] == "all"]

    # ---------- half-table protocol
    rng = np.random.default_rng(0)
    out_rows = []
    for rep in range(5):
        for qid, g in alls.groupby("id"):
            if len(g) < 4:
                continue
            perm = rng.permutation(len(g))
            tr, te = g.iloc[perm[: len(g) // 2]], g.iloc[perm[len(g) // 2:]]
            pred = fit_predict(tr, te, feats_all)
            y = te["y"].to_numpy()
            yc = y - y.mean()
            pc = pred - pred.mean()
            tied = np.abs(pred - pred.max()).sum() < 1e-9 * len(pred) or np.ptp(pred) < 1e-9
            pick = int(rng.choice(np.flatnonzero(np.abs(pred - pred.max()) < 1e-9)))
            best = np.flatnonzero(y >= y.max() - 1e-9)
            for t in tags:
                pass
            rec = {"rep": rep, "id": qid, "paper": g["paper"].iloc[0], "n_test": len(te), "sse": float(np.sum((yc - pc) ** 2)),
                   "sst": float(np.sum(yc ** 2)), "acc": int(pick in set(best.tolist())), "rand": len(best) / len(te),
                   "tied": int(tied), "corr": float(np.corrcoef(yc, pc)[0, 1]) if pc.std() > 0 and yc.std() > 0 else np.nan}
            for t in tags:
                p = te[f"p_{t}"].to_numpy()
                pk = int(np.argmax(p + 1e-9 * np.arange(len(p))[::-1]))
                rec[f"acc_{t}"] = int(pk in set(best.tolist()))
                comb = p + (pred - pred.mean())
                pk2 = int(np.argmax(comb + 1e-9 * np.arange(len(p))[::-1]))
                rec[f"acc_{t}+half"] = int(pk2 in set(best.tolist()))
            out_rows.append(rec)
    H = pd.DataFrame(out_rows)
    half = {"n_questions": int(H["id"].nunique()), "reps": 5, "mean_n_test": float(H["n_test"].mean()),
            "r2_within_test_half": float(1 - H["sse"].sum() / H["sst"].sum()),
            "median_corr": float(H["corr"].median()), "acc_half_table": float(H["acc"].mean()),
            "acc_random": float(H["rand"].mean()), "frac_tied_predictions": float(H["tied"].mean())}
    for t in tags:
        half[f"acc_{t}"] = float(H[f"acc_{t}"].mean())
        m, (lo, hi) = C.paired_boot((H[f"acc_{t}+half"] - H[f"acc_{t}"]).to_numpy(), H["paper"].to_numpy())
        half[f"dacc_{t}+half"] = [m, lo, hi]
    res["half_table"] = half
    print("half-table oracle:", json.dumps(half, indent=0, default=float))

    # ---------- other-rows protocol for single questions, with k
    singles = df[df["subset"] == "single"]
    by_table = {g["table"].iloc[0]: g for _, g in alls.groupby("id")}
    results_k = {}
    for k in (2, 4, 8, None):
        rng = np.random.default_rng(1)
        preds = np.full(len(singles), np.nan)
        idx_s = {ix: i for i, ix in enumerate(singles.index)}
        for qid, g in singles.groupby("id"):
            A = by_table.get(g["table"].iloc[0])
            if A is None:
                continue
            other = A[~A["row"].isin(set(g["row"].tolist()))]
            if len(other) < 2:
                continue
            if k is not None and len(other) > k:
                other = other.iloc[rng.permutation(len(other))[:k]]
            pr = fit_predict(other, g, feats_all)
            for kk, ix in enumerate(g.index):
                preds[idx_s[ix]] = pr[kk]
        m = ~np.isnan(preds)
        sub = singles[m]
        pr = preds[m]
        prc = X.center_by(pr, sub["id"].to_numpy())
        yc = sub["yc"].to_numpy()
        r = {"n_questions": int(sub["id"].nunique()), "r2": X.rho(yc, prc), "corr": float(np.corrcoef(yc, prc)[0, 1]),
             "tie_fraction": X.tie_fraction(sub, pr),
             "acc_other_rows_randomtie": float(np.mean([X.question_metrics(sub, X.decide(sub, pr, "random", s))["acc"].mean() for s in range(5)])),
             "acc_other_rows_firsttie": float(X.question_metrics(sub, X.decide(sub, pr, "first"))["acc"].mean()),
             "acc_always_first": float(X.question_metrics(sub, (sub["j"] == 0).astype(int).to_numpy())["acc"].mean()),
             "acc_random": float((sub.groupby("id")["n_ans"].first() / sub.groupby("id")["n"].first()).mean())}
        for t in tags:
            base = X.question_metrics(sub, sub[f"ch_{t}"].to_numpy())
            r[f"acc_{t}"] = float(base["acc"].mean())
            for kappa in (0.5, 1.0, 2.0):
                comb = X.question_metrics(sub, X.decide(sub, sub[f"p_{t}"].to_numpy() + kappa * prc))
                mm, lo, hi = X.paired(comb, base)
                r[f"dacc_{t}@{kappa}"] = [mm, lo, hi]
                mu, lou, hiu = X.paired(comb, base, "util")
                r[f"dutil_{t}@{kappa}"] = [mu, lou, hiu]
        results_k[str(k)] = r
        print(f"\nother rows (k={k}):", json.dumps(r, indent=0, default=float))
    res["other_rows"] = results_k
    OUT.write_text(json.dumps(res, indent=1, default=float))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
