"""Part B: where does the shared (model-independent) error concentrate, and is it systematic?

B1 accuracy / all-wrong breakdown by subset, option count, transformation class, energy, catalyst,
   varying axes, absent-control presence, publication date vs GLM-4.5 release.
B2 literature-popularity bias: within-question correlations of prior, outcome and residual with
   log leave-one-paper-out popularity; decision-level 'most popular option' rates.
B3 absent-component (control) options: how models rate them vs the truth.
B4 numeric axes (temperature, time): do models over-prefer hotter / longer?
B5 position: first-option preference, residual vs position.
B6 shared-vs-specific residual by varying-axis type.
Writes runs/results/fable/b_where.json and prints tables.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import xfit as X  # noqa: E402

OUT = C.OUT / "b_where.json"
pd.set_option("display.width", 200, "display.max_columns", 30, "display.max_rows", 200)


def ccorr(a, b, groups, n_boot=1000, seed=0):
    """Pearson correlation with a paper-clustered bootstrap CI."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    m = ~(np.isnan(a) | np.isnan(b))
    a, b, groups = a[m], b[m], np.asarray(groups)[m]
    r = float(np.corrcoef(a, b)[0, 1])
    ug, inv = np.unique(groups, return_inverse=True)
    rng = np.random.default_rng(seed)
    bs = []
    idx_by_g = [np.flatnonzero(inv == i) for i in range(len(ug))]
    for _ in range(n_boot):
        pick = rng.integers(0, len(ug), len(ug))
        ii = np.concatenate([idx_by_g[i] for i in pick])
        bs.append(np.corrcoef(a[ii], b[ii])[0, 1])
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return r, float(lo), float(hi)


def main():
    df = C.build_frame()
    tags = C.tags_of(df)
    q = C.question_table(df)
    res = {}
    E = np.vstack([df[f"e_{t}"].to_numpy() for t in tags]).T
    df["ebar"] = E.mean(1)
    df["pbar_c"] = np.vstack([df[f"pc_{t}"].to_numpy() for t in tags]).T.mean(1)
    q["has_absent"] = df.groupby("id")["n_absent"].max() > 0
    q["nbin"] = pd.cut(q["n"], [1, 2, 4, 8, 100], labels=["2", "3-4", "5-8", "9+"])
    q["post_glm45"] = q["date"] > "2025-07-28"
    q["random"] = q["n_ans"] / q["n"]
    cols = ["random", "mean_acc", "all_wrong"] + [f"acc_{t}" for t in tags]

    # ---------- B1 breakdowns
    b1 = {}
    for key in ("subset", "nbin", "primary", "energy", "catalyst", "var_types", "has_absent", "post_glm45"):
        g = q.groupby(key, observed=True)[cols].mean()
        g["n"] = q.groupby(key, observed=True).size()
        g = g[g["n"] >= 20].sort_values("n", ascending=False)
        g["lift"] = g["mean_acc"] - g["random"]
        b1[key] = g.round(3).to_dict("index")
        print(f"\nB1 by {key}:\n", g.round(3).to_string())
    res["B1"] = b1

    # ---------- B2 popularity bias
    b2 = {}
    m = df["pop_mean"].notna()
    d = df[m]
    popc = X.center_by(d["pop_mean"].to_numpy(), d["id"].to_numpy())
    popc_max = X.center_by(d["pop_max"].to_numpy(), d["id"].to_numpy())
    g = d["paper"].to_numpy()
    b2["corr_pop_vs_outcome"] = ccorr(popc, d["yc"], g)
    b2["corr_pop_vs_consensus_prior"] = ccorr(popc, d["pbar_c"], g)
    b2["corr_pop_vs_consensus_resid"] = ccorr(popc, d["ebar"], g)
    for t in tags:
        b2[f"corr_pop_vs_prior_{t}"] = ccorr(popc, d[f"pc_{t}"], g)
        b2[f"corr_pop_vs_resid_{t}"] = ccorr(popc, d[f"e_{t}"], g)
    # decision level: is the most popular option chosen / correct?
    dd = d.copy()
    dd["is_most_pop"] = X.decide(dd, dd["pop_mean"].to_numpy(), "random")
    distinct = dd.groupby("id")["pop_mean"].nunique() > 1
    qq = dd[dd["id"].map(distinct)]
    b2["n_questions_distinct_pop"] = int(qq["id"].nunique())
    b2["answer_is_most_popular"] = float(X.question_metrics(qq, qq["is_most_pop"].to_numpy())["acc"].mean())
    b2["random_same_questions"] = float((qq.groupby("id")["n_ans"].first() / qq.groupby("id")["n"].first()).mean())
    for t in tags:
        b2[f"choice_is_most_popular_{t}"] = float((qq[f"ch_{t}"] * qq["is_most_pop"]).groupby(qq["id"]).sum().mean())
    # least popular
    dd["is_least_pop"] = X.decide(dd, -dd["pop_mean"].to_numpy(), "random")
    qq = dd[dd["id"].map(distinct)]
    b2["answer_is_least_popular"] = float(X.question_metrics(qq, qq["is_least_pop"].to_numpy())["acc"].mean())
    for t in tags:
        b2[f"choice_is_least_popular_{t}"] = float((qq[f"ch_{t}"] * qq["is_least_pop"]).groupby(qq["id"]).sum().mean())
    # popularity-quintile residual profile
    dq = d.assign(popq=pd.qcut(popc, 5, labels=False, duplicates="drop"))
    prof = dq.groupby("popq")[["yc", "pbar_c", "ebar"]].mean()
    b2["quintile_profile"] = prof.round(4).to_dict("index")
    res["B2"] = b2
    print("\nB2 popularity:")
    for k, v in b2.items():
        print(f"  {k}: {np.round(v, 3) if not isinstance(v, dict) else v}")

    # ---------- B3 absent-component options
    b3 = {}
    ab = df["n_absent"] > 0
    b3["n_options_absent"] = int(ab.sum())
    b3["n_questions_with_absent"] = int(df.loc[ab, "id"].nunique())
    b3["absent_option_is_answer_rate"] = float(df.loc[ab, "ans"].mean())
    b3["absent_option_mean_y"] = float(df.loc[ab, "y"].mean())
    b3["present_option_mean_y_same_q"] = float(df[df["id"].isin(df.loc[ab, "id"]) & ~ab]["y"].mean())
    b3["absent_mean_yc"] = float(df.loc[ab, "yc"].mean())
    b3["absent_mean_consensus_prior_c"] = float(df.loc[ab, "pbar_c"].mean())
    b3["absent_mean_consensus_resid"] = float(df.loc[ab, "ebar"].mean())
    for t in tags:
        b3[f"absent_chosen_rate_{t}"] = float(df.loc[ab, f"ch_{t}"].mean())
        b3[f"absent_mean_resid_{t}"] = float(df.loc[ab, f"e_{t}"].mean())
    # questions where the control is the answer
    qa = df[ab & (df["ans"] == 1)]["id"].unique()
    b3["n_questions_control_is_answer"] = int(len(qa))
    for t in tags:
        b3[f"acc_control_is_answer_{t}"] = float(q.loc[qa, f"acc_{t}"].mean())
    # by axis type
    prof = df[ab].groupby("absent")[["yc", "pbar_c", "ebar", "ans"]].agg(["mean", "count"])
    prof = prof[prof[("ans", "count")] >= 15]
    b3["by_axis"] = {k: {"n": int(prof.loc[k, ("ans", "count")]), "yc": float(prof.loc[k, ("yc", "mean")]),
                          "pbar_c": float(prof.loc[k, ("pbar_c", "mean")]), "ebar": float(prof.loc[k, ("ebar", "mean")]),
                          "ans": float(prof.loc[k, ("ans", "mean")])} for k in prof.index}
    res["B3"] = b3
    print("\nB3 absent/control options:")
    for k, v in b3.items():
        print(f"  {k}: {np.round(v, 3) if not isinstance(v, dict) else json.dumps(v)}")

    # ---------- B4 numeric axes
    b4 = {}
    for col in ("temp_z", "time_z"):
        m = df[col] != 0
        d = df[m]
        g = d["paper"].to_numpy()
        b4[f"{col}_n_options"] = int(m.sum())
        b4[f"{col}_vs_outcome"] = ccorr(d[col], d["yc"], g)
        b4[f"{col}_vs_consensus_prior"] = ccorr(d[col], d["pbar_c"], g)
        b4[f"{col}_vs_consensus_resid"] = ccorr(d[col], d["ebar"], g)
        for t in tags:
            b4[f"{col}_vs_resid_{t}"] = ccorr(d[col], d[f"e_{t}"], g)
    res["B4"] = b4
    print("\nB4 numeric axes:")
    for k, v in b4.items():
        print(f"  {k}: {np.round(v, 3)}")

    # ---------- B5 position
    b5 = {}
    g = df["paper"].to_numpy()
    b5["relpos_vs_outcome"] = ccorr(df["relpos"], df["yc"], g)
    b5["relpos_vs_consensus_prior"] = ccorr(df["relpos"], df["pbar_c"], g)
    b5["relpos_vs_consensus_resid"] = ccorr(df["relpos"], df["ebar"], g)
    for t in tags:
        b5[f"first_choice_rate_{t}"] = float(df.loc[df["j"] == 0, f"ch_{t}"].mean())
        b5[f"relpos_vs_resid_{t}"] = ccorr(df["relpos"], df[f"e_{t}"], g)
    b5["answer_first_rate"] = float(df.loc[df["j"] == 0, "ans"].mean())
    b5["acc_always_first"] = float(X.question_metrics(df, (df["j"] == 0).astype(int).to_numpy())["acc"].mean())
    b5["acc_random"] = float(q["random"].mean())
    first = q.index[df[df["j"] == 0].set_index("id").loc[q.index, "ans"].to_numpy() == 1]
    for t in tags:
        b5[f"acc_{t}_answer_first"] = float(q.loc[first, f"acc_{t}"].mean())
        b5[f"acc_{t}_answer_not_first"] = float(q.loc[~q.index.isin(first), f"acc_{t}"].mean())
    res["B5"] = b5
    print("\nB5 position:")
    for k, v in b5.items():
        print(f"  {k}: {np.round(v, 3)}")

    # ---------- B6 residual variance by varying-axis type: shared vs specific
    b6 = {}
    for key, g in df.groupby("var_types"):
        if g["id"].nunique() < 25:
            continue
        Eg = np.vstack([g[f"e_{t}"].to_numpy() for t in tags]).T
        Cg = np.cov(Eg.T)
        off = Cg[~np.eye(len(tags), dtype=bool)].mean()
        b6[key] = {"n_q": int(g["id"].nunique()), "label_var": float(np.var(g["yc"])), "resid_var_mean": float(np.mean(np.diag(Cg))),
                   "shared_var": float(off), "shared_frac": float(off / np.mean(np.diag(Cg))),
                   "r2_consensus": float(np.corrcoef(g["pbar_c"], g["yc"])[0, 1] ** 2)}
    res["B6"] = b6
    print("\nB6 by varying axes:\n", pd.DataFrame(b6).T.round(3).sort_values("n_q", ascending=False).to_string())

    # ---------- B7 worst consensus errors (for qualitative inspection)
    items = {it.id: it for it in C.load_items()}
    worst = []
    for qid, g in df.groupby("id"):
        if q.loc[qid, "all_wrong"] != 1:
            continue
        util = [float((g[f"ch_{t}"] * g["y"]).sum()) for t in tags]
        worst.append((qid, float(np.mean(util)), q.loc[qid, "primary"], q.loc[qid, "n"]))
    worst.sort(key=lambda x: x[1])
    res["B7_worst_consensus"] = worst[:40]
    print("\nB7 worst consensus errors (id, mean util of chosen, class, n):")
    for w in worst[:15]:
        print("  ", w)
    OUT.write_text(json.dumps(res, indent=1, default=float))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
