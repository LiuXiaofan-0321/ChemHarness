"""Position bias measured directly: the same model scores the same options in two presentation orders.

Uses runs/priors/deepseek-flash__s0.jsonl (original order) and deepseek-flash__shuf__s1.jsonl
(seeded random order, mapped back to original indices). Reports accuracy per order and of the
order-averaged prior, agreement between orders, the share of residual variance that flips with
order, and the position effect in shown-position coordinates. Also an LLM-popularity re-test of B2.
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
from b_where import ccorr  # noqa: E402

OUT = C.OUT / "d_position.json"


def main():
    df = C.build_frame()
    tags = C.tags_of(df)
    res = {}
    for model in ("deepseek-flash",):
        shuf = {}
        for line in open(C.stream.PRIORS / f"{model}__shuf__s1.jsonl"):
            rec = json.loads(line)
            shuf[rec["id"]] = rec
        rows = []
        for qid, g in df.groupby("id", sort=False):
            r = shuf.get(qid)
            n = len(g)
            p2 = C.prior_rel(r, n)
            perm = r["perm"] if r else list(range(n))
            shown_pos = np.empty(n)
            for i, k in enumerate(perm):
                shown_pos[k] = i / (n - 1) if n > 1 else 0.0
            for k, ix in enumerate(g.index):
                rows.append((ix, p2[k], shown_pos[k]))
        rows.sort()
        df["p_shuf"] = [r[1] for r in rows]
        df["relpos_shuf"] = [r[2] for r in rows]
        df["pc_shuf"] = X.center_by(df["p_shuf"].to_numpy(), df["id"].to_numpy())
        df["p_avg"] = (df[f"p_{model}__s0"] + df["p_shuf"]) / 2
        df["pc_avg"] = X.center_by(df["p_avg"].to_numpy(), df["id"].to_numpy())
        pc1 = df[f"pc_{model}__s0"].to_numpy()
        pc2 = df["pc_shuf"].to_numpy()
        yc = df["yc"].to_numpy()
        g = df["paper"].to_numpy()
        base = X.question_metrics(df, df[f"ch_{model}__s0"].to_numpy())
        q2 = X.question_metrics(df, X.decide(df, df["p_shuf"].to_numpy()))
        qa = X.question_metrics(df, X.decide(df, df["p_avg"].to_numpy()))
        r = {
            "acc_original_order": float(base["acc"].mean()), "acc_shuffled_order": float(q2["acc"].mean()),
            "acc_order_averaged": float(qa["acc"].mean()),
            "dacc_avg_vs_original": X.paired(qa, base, "acc"), "dutil_avg_vs_original": X.paired(qa, base, "util"),
            "dacc_shuf_vs_original": X.paired(q2, base, "acc"),
            "corr_between_orders_centred_p": float(np.corrcoef(pc1, pc2)[0, 1]),
            "frac_questions_same_argmax": float(pd.Series(X.decide(df, df[f"p_{model}__s0"].to_numpy()) * X.decide(df, df["p_shuf"].to_numpy())).groupby(df["id"].to_numpy()).sum().mean()),
            "r2_within_original": float(np.corrcoef(pc1, yc)[0, 1] ** 2), "r2_within_shuffled": float(np.corrcoef(pc2, yc)[0, 1] ** 2),
            "r2_within_averaged": float(np.corrcoef(df["pc_avg"], yc)[0, 1] ** 2),
            # order-flip variance: Var(p1 - p2)/2 is the per-order noise variance; compare with residual variance
            "var_centred_p": float(np.var(pc1)), "order_noise_var": float(np.var(pc1 - pc2) / 2),
            "resid_var": float(np.var(yc - pc1)),
            # position effects in shown coordinates
            "corr_shownpos_vs_p_original": ccorr(df["relpos"], pc1, g),
            "corr_shownpos_vs_p_shuffled": ccorr(df["relpos_shuf"], pc2, g),
            "corr_originalpos_vs_p_shuffled": ccorr(df["relpos"], pc2, g),
            "corr_shownpos_vs_resid_shuffled": ccorr(df["relpos_shuf"], yc - pc2, g),
            "first_shown_choice_rate_original": float(df.loc[df["j"] == 0, f"ch_{model}__s0"].mean()),
            "first_shown_choice_rate_shuffled": float(X.decide(df, df["p_shuf"].to_numpy())[df["relpos_shuf"] == 0].mean()),
        }
        # agreement-conditioned accuracy
        agree = pd.Series(X.decide(df, df[f"p_{model}__s0"].to_numpy()) * X.decide(df, df["p_shuf"].to_numpy())).groupby(df["id"].to_numpy()).sum()
        r["acc_when_orders_agree"] = float(base.loc[agree[agree == 1].index, "acc"].mean())
        r["acc_when_orders_disagree"] = float(base.loc[agree[agree == 0].index, "acc"].mean())
        r["n_agree"] = int((agree == 1).sum())
        # consensus of 4 models in original order vs avg of orders for a single model
        res[model] = r
        print(json.dumps(r, indent=1, default=float))

    # ---------- LLM popularity re-test
    pop = json.load(open(C.OUT / "popularity_llm.json"))
    vals_mean, vals_max = [], []
    for ks in df["keys_var"]:
        rs = [pop[k] for k in ks if k in pop and pop[k] > 0]
        vals_mean.append(np.mean(rs) if rs else np.nan)
        vals_max.append(np.max(rs) if rs else np.nan)
    df["lpop_mean"] = vals_mean
    df["lpop_max"] = vals_max
    m = df["lpop_mean"].notna()
    d = df[m]
    distinct = d.groupby("id")["lpop_mean"].nunique() > 1
    d = d[d["id"].map(distinct)]
    popc = X.center_by(d["lpop_mean"].to_numpy(), d["id"].to_numpy())
    g = d["paper"].to_numpy()
    E = np.vstack([d[f"e_{t}"].to_numpy() for t in tags]).T
    pbar = np.vstack([d[f"pc_{t}"].to_numpy() for t in tags]).T.mean(1)
    lp = {"n_questions_with_distinct_llm_popularity": int(d["id"].nunique()),
          "corr_llmpop_vs_outcome": ccorr(popc, d["yc"], g), "corr_llmpop_vs_consensus_prior": ccorr(popc, pbar, g),
          "corr_llmpop_vs_consensus_resid": ccorr(popc, E.mean(1), g),
          "corr_llmpop_vs_corpuspop": float(np.corrcoef(popc, X.center_by(d["pop_mean"].fillna(0).to_numpy(), d["id"].to_numpy()))[0, 1])}
    for t in tags:
        lp[f"corr_llmpop_vs_prior_{t}"] = ccorr(popc, d[f"pc_{t}"], g)
        lp[f"corr_llmpop_vs_resid_{t}"] = ccorr(popc, d[f"e_{t}"], g)
    dd = d.copy()
    dd["is_most_pop"] = X.decide(dd, dd["lpop_mean"].to_numpy(), "random")
    lp["answer_is_most_popular"] = float(X.question_metrics(dd, dd["is_most_pop"].to_numpy())["acc"].mean())
    lp["random_same_questions"] = float((dd.groupby("id")["n_ans"].first() / dd.groupby("id")["n"].first()).mean())
    for t in tags:
        lp[f"choice_is_most_popular_{t}"] = float((dd[f"ch_{t}"].to_numpy() * dd["is_most_pop"]).sum() / dd["id"].nunique())
    # rating-level profile
    dq = d.assign(rq=np.round(d["lpop_mean"]))
    lp["profile_by_rating"] = dq.groupby("rq")[["yc", "ans"]].mean().join(pd.Series(pbar, index=d.index, name="pbar_c").groupby(dq["rq"]).mean()).join(pd.Series(E.mean(1), index=d.index, name="ebar").groupby(dq["rq"]).mean()).join(dq.groupby("rq").size().rename("n")).round(4).to_dict("index")
    res["llm_popularity"] = lp
    print(json.dumps(lp, indent=1, default=float))
    OUT.write_text(json.dumps(res, indent=1, default=float))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
