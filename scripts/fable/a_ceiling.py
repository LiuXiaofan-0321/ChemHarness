"""Part A: how predictable is the within-question outcome, and how much of it can transfer across papers?

(a) models alone and combined; (b) oracle within-table information (other rows of the same table);
(c) cross-paper features with no LLM; (d) cross-paper predictability of the residual (near/far);
(e) split-half reliability of identity-level residual means across disjoint paper halves, with a
permutation null; (f) near-ties among the options (label-noise proxy).
Writes runs/results/fable/a_ceiling.json and prints a summary.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.linear_model import Ridge, RidgeCV
from sklearn.model_selection import GroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import xfit as X  # noqa: E402

OUT = C.OUT / "a_ceiling.json"
res: dict = {}


def feats_id(r):
    return {f"id|{k}": 1.0 for k in r["keys_var"]}


def feats_full(r):
    f = feats_id(r)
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


def main():
    df = C.build_frame()
    tags = C.tags_of(df)
    q = C.question_table(df)
    print(f"rows {len(df)} questions {len(q)} papers {q.paper.nunique()} models {tags}")

    # ---------- A0 stateless accuracy, consensus, oracle-of-models
    a0 = {"random": float((q["n_ans"] / q["n"]).mean())}
    for t in tags:
        a0[t] = float(q[f"acc_{t}"].mean())
    P = np.vstack([df[f"pc_{t}"].to_numpy() for t in tags]).T
    cons = P.mean(1)
    ch = X.decide(df, cons)
    a0["consensus_mean_p"] = float(X.question_metrics(df, ch)["acc"].mean())
    # rank consensus
    rk = np.vstack([df.groupby("id")[f"p_{t}"].rank().to_numpy() for t in tags]).T.mean(1)
    a0["consensus_mean_rank"] = float(X.question_metrics(df, X.decide(df, rk))["acc"].mean())
    a0["any_model_right"] = float((q["n_wrong"] < len(tags)).mean())
    a0["all_models_wrong"] = float(q["all_wrong"].mean())
    for sub in ("single", "all"):
        m = q["subset"] == sub
        a0[f"all_wrong_{sub}"] = float(q.loc[m, "all_wrong"].mean())
        a0[f"random_{sub}"] = float((q.loc[m, "n_ans"] / q.loc[m, "n"]).mean())
        for t in tags:
            a0[f"{t}_{sub}"] = float(q.loc[m, f"acc_{t}"].mean())
    res["A0_accuracy"] = a0
    print("\nA0 accuracy:", json.dumps({k: round(v, 3) for k, v in a0.items()}, indent=0))

    # ---------- A1 within-question variance explained by models
    yc = df["yc"].to_numpy()
    a1 = {}
    for i, t in enumerate(tags):
        a1[f"r2_{t}"] = float(np.corrcoef(P[:, i], yc)[0, 1] ** 2)
    pred = np.zeros_like(yc)
    for tr, te in GroupKFold(10).split(P, yc, df["paper"]):
        m = RidgeCV(alphas=np.logspace(-3, 3, 13), fit_intercept=False).fit(P[tr], yc[tr])
        pred[te] = m.predict(P[te])
    a1["r2_ensemble_cv"] = X.rho(yc, pred)
    a1["acc_ensemble_cv"] = float(X.question_metrics(df, X.decide(df, pred))["acc"].mean())
    # residual correlation across models (shared part)
    E = np.vstack([df[f"e_{t}"].to_numpy() for t in tags]).T
    Cm = np.corrcoef(E.T)
    a1["mean_pairwise_resid_corr"] = float(Cm[~np.eye(len(tags), dtype=bool)].mean())
    a1["label_var_within_q"] = float(np.var(yc))
    res["A1_models"] = a1
    print("\nA1 models:", json.dumps({k: round(v, 3) for k, v in a1.items()}, indent=0))

    # ---------- A2 within-table oracle: predict a row from the other rows of the same table (additive identity model)
    alls = df[df["subset"] == "all"].copy()
    rows_pred = np.full(len(alls), np.nan)
    rows_pred_full = np.full(len(alls), np.nan)
    idx_of = {k: i for i, k in enumerate(alls.index)}
    for qid, g in alls.groupby("id"):
        if len(g) < 3:
            continue
        vocab = {}
        dicts = [feats_id(r) for r in g.to_dict("records")]
        Xm = X.to_matrix(dicts, vocab, grow=True).toarray()
        y = g["y"].to_numpy()
        for k in range(len(g)):
            tr = np.ones(len(g), dtype=bool)
            tr[k] = False
            mu = y[tr].mean()
            w = np.linalg.solve(Xm[tr].T @ Xm[tr] + 1.0 * np.eye(Xm.shape[1]), Xm[tr].T @ (y[tr] - mu))
            rows_pred[idx_of[g.index[k]]] = mu + Xm[k] @ w
    m = ~np.isnan(rows_pred)
    sub = alls[m]
    yc_t = X.center_by(sub["y"].to_numpy(), sub["id"].to_numpy())
    pc_t = X.center_by(rows_pred[m], sub["id"].to_numpy())
    a2 = {"n_tables": int(sub["id"].nunique()),
          "r2_loo_row_additive_identity": X.rho(yc_t, pc_t),
          "acc_loo_row_additive_identity": float(X.question_metrics(sub, X.decide(sub, rows_pred[m]))["acc"].mean()),
          "acc_random_same_tables": float((sub.groupby("id")["n_ans"].first() / sub.groupby("id")["n"].first()).mean())}
    for t in tags:
        a2[f"acc_{t}_same_tables"] = float(X.question_metrics(sub, sub[f"ch_{t}"].to_numpy())["acc"].mean())
        # combine: model prior + LOO table prediction
        comb = sub[f"p_{t}"].to_numpy() + rows_pred[m]
        a2[f"acc_{t}+table_loo"] = float(X.question_metrics(sub, X.decide(sub, comb))["acc"].mean())
    res["A2_within_table_oracle"] = a2
    print("\nA2 within-table oracle (all-varying questions, leave-one-row-out additive identity model):",
          json.dumps({k: round(v, 3) for k, v in a2.items()}, indent=0))

    # A2b: single questions predicted from the *other* rows of the same table (rows not in the question)
    meta = C.load_meta()
    items = {it.id: it for it in C.load_items()}
    singles = df[df["subset"] == "single"]
    by_table = defaultdict(list)
    for qid, g in alls.groupby("id"):
        by_table[g["table"].iloc[0]].append(g)
    pred_s = np.full(len(singles), np.nan)
    n_other = np.zeros(len(singles))
    idx_s = {k: i for i, k in enumerate(singles.index)}
    for qid, g in singles.groupby("id"):
        tab = g["table"].iloc[0]
        if tab not in by_table:
            continue
        A = by_table[tab][0]
        in_q = set(g["row"].tolist())
        other = A[~A["row"].isin(in_q)]
        if len(other) < 2:
            continue
        vocab = {}
        d_o = [feats_id(r) for r in other.to_dict("records")]
        d_q = [feats_id(r) for r in g.to_dict("records")]
        Xo = X.to_matrix(d_o, vocab, grow=True).toarray()
        Xq = X.to_matrix(d_q, vocab, grow=False)
        if Xq.shape[1] < Xo.shape[1]:
            Xq = sparse.hstack([Xq, sparse.csr_matrix((Xq.shape[0], Xo.shape[1] - Xq.shape[1]))])
        Xq = Xq.toarray()
        yo = other["y"].to_numpy()
        mu = yo.mean()
        w = np.linalg.solve(Xo.T @ Xo + 1.0 * np.eye(Xo.shape[1]), Xo.T @ (yo - mu))
        for k, ix in enumerate(g.index):
            pred_s[idx_s[ix]] = mu + Xq[k] @ w
            n_other[idx_s[ix]] = len(other)
    m = ~np.isnan(pred_s)
    sub = singles[m]
    yc_t = X.center_by(sub["y"].to_numpy(), sub["id"].to_numpy())
    pc_t = X.center_by(pred_s[m], sub["id"].to_numpy())
    a2b = {"n_questions": int(sub["id"].nunique()), "mean_other_rows": float(np.mean(n_other[m])),
           "r2_other_rows_additive": X.rho(yc_t, pc_t),
           "corr_other_rows_additive": float(np.corrcoef(yc_t, pc_t)[0, 1]),
           "acc_other_rows_additive": float(X.question_metrics(sub, X.decide(sub, pred_s[m]))["acc"].mean()),
           "acc_random": float((sub.groupby("id")["n_ans"].first() / sub.groupby("id")["n"].first()).mean())}
    for t in tags:
        a2b[f"acc_{t}"] = float(X.question_metrics(sub, sub[f"ch_{t}"].to_numpy())["acc"].mean())
        comb = sub[f"p_{t}"].to_numpy() + pc_t
        a2b[f"acc_{t}+other_rows"] = float(X.question_metrics(sub, X.decide(sub, comb))["acc"].mean())
        # residual of the model predicted by other rows?
        ec = sub[f"e_{t}"].to_numpy()
        a2b[f"corr_resid_{t}_vs_other_rows"] = float(np.corrcoef(ec, pc_t)[0, 1])
    res["A2b_single_from_other_rows"] = a2b
    print("\nA2b single-varying questions predicted from other rows of the same table:",
          json.dumps({k: round(v, 3) for k, v in a2b.items()}, indent=0))

    # ---------- A3 cross-paper predictability (no LLM) of y, and of residuals, near and far
    near = X.paper_folds(df)
    far = X.class_folds(df)
    a3 = {}
    for name, folds in (("near", near), ("far", far)):
        for fname, fn in (("identity", feats_id), ("identity+absent+num+pop", feats_full)):
            pred, al = X.crossfit(df, df["y"].to_numpy(), fn, folds)
            a3[f"{name}|y|{fname}|rho"] = X.rho(yc, pred)
            a3[f"{name}|y|{fname}|acc"] = float(X.question_metrics(df, X.decide(df, pred))["acc"].mean())
        # residuals: consensus and per model
        ebar = E.mean(1)
        pred, al = X.crossfit(df, ebar, feats_full, folds)
        a3[f"{name}|ebar|full|rho"] = X.rho(ebar, pred)
        for i, t in enumerate(tags):
            pred, al = X.crossfit(df, E[:, i], feats_full, folds)
            a3[f"{name}|e_{t}|full|rho"] = X.rho(E[:, i], pred)
            # does the shared-residual model help this model's decisions?
            predb, _ = X.crossfit(df, ebar, feats_full, folds)
            base = X.question_metrics(df, df[f"ch_{t}"].to_numpy())
            corr = X.question_metrics(df, X.decide(df, df[f"p_{t}"].to_numpy() + predb))
            mm, lo, hi = X.paired(corr, base)
            a3[f"{name}|dacc_{t}|ebar_full@1"] = [mm, lo, hi]
    res["A3_cross_paper"] = a3
    print("\nA3 cross-paper predictability:")
    for k, v in a3.items():
        print(f"  {k}: {np.round(v, 4)}")

    # ---------- A4 split-half reliability of identity-level residual means across disjoint paper halves
    ebar = E.mean(1)
    long = []
    for (keys, e, paper, qid) in zip(df["keys_var"], ebar, df["paper"], df["id"]):
        for k in keys:
            if not k.endswith("<empty>"):
                long.append((k, e, paper))
    L = pd.DataFrame(long, columns=["key", "e", "paper"])
    papers = np.array(sorted(df["paper"].unique()))

    def split_half(Lx, seed):
        rng = np.random.default_rng(seed)
        perm = rng.permutation(papers)
        A = set(perm[: len(perm) // 2])
        ma = Lx["paper"].isin(A)
        ga = Lx[ma].groupby("key")["e"].agg(["mean", "count"])
        gb = Lx[~ma].groupby("key")["e"].agg(["mean", "count"])
        j = ga.join(gb, lsuffix="_a", rsuffix="_b", how="inner")
        j = j[(j["count_a"] >= 3) & (j["count_b"] >= 3)]
        if len(j) < 10:
            return np.nan, len(j)
        w = np.sqrt(np.minimum(j["count_a"], j["count_b"]))
        ma_, mb_ = np.average(j["mean_a"], weights=w), np.average(j["mean_b"], weights=w)
        cov = np.average((j["mean_a"] - ma_) * (j["mean_b"] - mb_), weights=w)
        va = np.average((j["mean_a"] - ma_) ** 2, weights=w)
        vb = np.average((j["mean_b"] - mb_) ** 2, weights=w)
        return float(cov / np.sqrt(va * vb)), int(len(j))

    rs = [split_half(L, s) for s in range(40)]
    a4 = {"split_half_corr_mean": float(np.nanmean([r for r, _ in rs])),
          "split_half_corr_sd": float(np.nanstd([r for r, _ in rs])), "n_keys_typical": int(np.median([n for _, n in rs]))}
    # permutation null: shuffle residuals among options within each question
    nulls = []
    rng = np.random.default_rng(1)
    for s in range(20):
        eperm = pd.Series(ebar).groupby(df["id"].to_numpy()).transform(lambda v: rng.permutation(v.to_numpy())).to_numpy()
        Ln = L.copy()
        # rebuild with permuted e
        long2 = []
        for (keys, e, paper) in zip(df["keys_var"], eperm, df["paper"]):
            for k in keys:
                if not k.endswith("<empty>"):
                    long2.append((k, e, paper))
        Ln = pd.DataFrame(long2, columns=["key", "e", "paper"])
        nulls.append(split_half(Ln, s)[0])
    a4["null_mean"] = float(np.nanmean(nulls))
    a4["null_sd"] = float(np.nanstd(nulls))
    res["A4_split_half"] = a4
    print("\nA4 split-half reliability of identity-level consensus-residual means:", json.dumps(a4, indent=0))

    # ---------- A5 near ties / margins
    best2 = df.groupby("id")["y"].apply(lambda v: np.sort(v.to_numpy())[-2] if len(v) > 1 else np.nan)
    a5 = {"frac_second_best_ge_0.9": float((best2 >= 0.9).mean()), "frac_second_best_ge_0.95": float((best2 >= 0.95).mean()),
          "frac_second_best_ge_0.8": float((best2 >= 0.8).mean()), "median_second_best": float(best2.median())}
    # accuracy of models on clear-margin questions vs near-tie questions
    qq = q.join(best2.rename("best2"))
    for t in tags:
        a5[f"acc_{t}_clear(<0.8)"] = float(qq.loc[qq["best2"] < 0.8, f"acc_{t}"].mean())
        a5[f"acc_{t}_tie(>=0.9)"] = float(qq.loc[qq["best2"] >= 0.9, f"acc_{t}"].mean())
    a5["random_clear"] = float((qq.loc[qq["best2"] < 0.8, "n_ans"] / qq.loc[qq["best2"] < 0.8, "n"]).mean())
    a5["random_tie"] = float((qq.loc[qq["best2"] >= 0.9, "n_ans"] / qq.loc[qq["best2"] >= 0.9, "n"]).mean())
    a5["n_clear"] = int((qq["best2"] < 0.8).sum())
    a5["n_tie"] = int((qq["best2"] >= 0.9).sum())
    res["A5_margins"] = a5
    print("\nA5 margins:", json.dumps({k: round(v, 3) for k, v in a5.items()}, indent=0))

    OUT.write_text(json.dumps(res, indent=1, default=float))
    print("\nwrote", OUT)


if __name__ == "__main__":
    main()
