"""Cross-fitted sparse ridge on per-option rows (scripts/fable).

* features: a function row -> dict[str, float]; scopes expand every key into
  'global::k', 'primary=<cls>::k' (hierarchical pooling, as in chemharness.ledger)
* within-question centring of X and of the target (full feedback)
* ridge strength by grouped (paper) inner CV
* folds: list of (train_mask, test_mask) over the frame
Returns out-of-fold predictions aligned with the frame.
"""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.linear_model import Ridge

ALPHAS = (0.3, 1.0, 3.0, 10.0, 30.0, 100.0, 300.0)
LAMBDAS = {"global": 1.0, "family": 4.0, "primary": 8.0}


def expand(feats: dict, row, scopes=("global", "primary")) -> dict:
    out = {}
    for s in scopes:
        lab = "*" if s == "global" else str(row[s] if s in row else "NA")
        pre = f"{s}={lab}::"
        for k, v in feats.items():
            out[pre + k] = v
        out[pre + "__bias__"] = 1.0
    return out


def to_matrix(dicts, vocab, grow):
    indptr, indices, data = [0], [], []
    for d in dicts:
        for k, v in d.items():
            i = vocab.get(k)
            if i is None:
                if not grow:
                    continue
                i = vocab[k] = len(vocab)
            indices.append(i)
            data.append(float(v))
        indptr.append(len(indices))
    return sparse.csr_matrix((data, indices, indptr), shape=(len(dicts), max(len(vocab), 1)))


def center_matrix(X, y, qid):
    uq, inv = np.unique(qid, return_inverse=True)
    G = sparse.csr_matrix((np.ones(len(qid)), (np.arange(len(qid)), inv)), shape=(len(qid), len(uq)))
    cnt = np.asarray(G.sum(axis=0)).ravel()
    Ginv = G @ sparse.diags(1.0 / cnt)
    Xc = (X - Ginv @ (G.T @ X)).tocsr()
    yc = y - Ginv @ (G.T @ y) if y is not None else None
    return Xc, yc


def center_by(v: np.ndarray, qid: np.ndarray) -> np.ndarray:
    s = pd.Series(v)
    return (s - s.groupby(qid).transform("mean")).to_numpy()


def fit_ridge(X, y, groups, alphas=ALPHAS, n_inner=4, seed=0, fixed_alpha=None):
    if fixed_alpha is not None:
        return Ridge(alpha=fixed_alpha, fit_intercept=False).fit(X, y), fixed_alpha
    ug = np.unique(groups)
    rng = np.random.default_rng(seed)
    fold_of = dict(zip(ug, rng.integers(0, n_inner, len(ug))))
    fid = np.array([fold_of[g] for g in groups])
    best, alpha = -np.inf, alphas[-1]
    for a in alphas:
        sse = 0.0
        for f in range(n_inner):
            tr, te = fid != f, fid == f
            if te.sum() == 0 or tr.sum() == 0:
                continue
            m = Ridge(alpha=a, fit_intercept=False).fit(X[tr], y[tr])
            sse += float(np.sum((y[te] - X[te] @ m.coef_) ** 2))
        if -sse > best:
            best, alpha = -sse, a
    return Ridge(alpha=alpha, fit_intercept=False).fit(X, y), alpha


def crossfit(df: pd.DataFrame, target: np.ndarray, feat_fn, folds, scopes=("global", "primary"),
             lambdas=LAMBDAS, alphas=ALPHAS, center=True, fixed_alpha=None, weights=None) -> tuple[np.ndarray, list]:
    """Out-of-fold predictions of `target` (centred within question when center=True)."""
    rows = df.to_dict("records")
    dicts = [expand(feat_fn(r), r, scopes) for r in rows]
    qid = df["id"].to_numpy()
    groups = df["paper"].to_numpy()
    pred = np.zeros(len(df))
    chosen = []
    for tr, te in folds:
        vocab = {}
        Xtr = to_matrix([dicts[i] for i in np.flatnonzero(tr)], vocab, grow=True)
        scale = np.ones(len(vocab))
        for k, i in vocab.items():
            s = k.split("=", 1)[0]
            scale[i] = 1.0 / math.sqrt(lambdas.get(s, 1.0))
        D = sparse.diags(scale)
        Xtr = (Xtr @ D).tocsr()
        ytr = target[tr].astype(float)
        if center:
            Xtr, ytr = center_matrix(Xtr, ytr, qid[tr])
        if weights is not None:
            w = np.sqrt(weights[tr])
            Xtr = sparse.diags(w) @ Xtr
            ytr = ytr * w
        m, a = fit_ridge(Xtr, ytr, groups[tr], alphas, fixed_alpha=fixed_alpha)
        chosen.append(a)
        Xte = to_matrix([dicts[i] for i in np.flatnonzero(te)], vocab, grow=False)
        if Xte.shape[1] < len(scale):
            Xte = sparse.hstack([Xte, sparse.csr_matrix((Xte.shape[0], len(scale) - Xte.shape[1]))]).tocsr()
        p = (Xte @ D) @ m.coef_
        if center:
            p = center_by(p, qid[te])
        pred[te] = p
    return pred, chosen


def paper_folds(df: pd.DataFrame, n_folds=10, seed=0):
    papers = np.array(sorted(df["paper"].unique()))
    rng = np.random.default_rng(seed)
    perm = rng.permutation(papers)
    chunks = np.array_split(perm, n_folds)
    out = []
    for c in chunks:
        te = df["paper"].isin(set(c)).to_numpy()
        out.append((~te, te))
    return out


def class_folds(df: pd.DataFrame):
    """Leave-one-transformation-class-out by the paper's dominant class."""
    pc = df.groupby("paper")["primary"].agg(lambda s: s.value_counts().index[0])
    cls_of_row = df["paper"].map(pc).to_numpy()
    out = []
    for c in sorted(set(cls_of_row)):
        te = cls_of_row == c
        out.append((~te, te))
    return out


def rho(target_c: np.ndarray, pred_c: np.ndarray) -> float:
    return float(1.0 - np.sum((target_c - pred_c) ** 2) / np.sum(target_c ** 2))


def decide(df: pd.DataFrame, score: np.ndarray, ties: str = "first", seed: int = 0) -> np.ndarray:
    """Per-row indicator of being the argmax of `score` within its question.

    ties='first' breaks exact ties towards the lowest option index (the stateless convention);
    ties='random' breaks them with a seeded uniform jitter (use for oracles that often predict ties).
    """
    if ties == "random":
        jit = np.random.default_rng(seed).uniform(0, 1e-9, len(df))
    else:
        jit = 1e-9 * (df["n"].to_numpy() - df["j"].to_numpy())
    s = pd.DataFrame({"id": df["id"].to_numpy(), "s": score + jit})
    idx = s.groupby("id")["s"].idxmax()
    out = np.zeros(len(df), dtype=int)
    out[idx.to_numpy()] = 1
    return out


def tie_fraction(df: pd.DataFrame, score: np.ndarray) -> float:
    """Share of questions whose top score is tied (within 1e-9)."""
    s = pd.DataFrame({"id": df["id"].to_numpy(), "s": score})
    mx = s.groupby("id")["s"].transform("max")
    n_top = (np.abs(s["s"] - mx) < 1e-9).groupby(s["id"]).sum()
    return float((n_top > 1).mean())


def question_metrics(df: pd.DataFrame, chosen: np.ndarray) -> pd.DataFrame:
    """acc and util per question for a per-row choice indicator."""
    d = pd.DataFrame({"id": df["id"].to_numpy(), "paper": df["paper"].to_numpy(),
                      "acc": chosen * df["ans"].to_numpy(), "util": chosen * df["y"].to_numpy()})
    return d.groupby("id").agg(paper=("paper", "first"), acc=("acc", "sum"), util=("util", "sum"))


def paired(qa: pd.DataFrame, qb: pd.DataFrame, col="acc", n_boot=2000, seed=0):
    d = (qa[col] - qb.loc[qa.index, col]).to_numpy()
    g = qa["paper"].to_numpy()
    sums = pd.Series(d).groupby(g).sum().to_numpy()
    cnts = pd.Series(d).groupby(g).count().to_numpy()
    mean = sums.sum() / cnts.sum()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), (n_boot, len(sums)))
    bs = sums[idx].sum(1) / cnts[idx].sum(1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return float(mean), float(lo), float(hi)


def fmt(m, lo, hi, pp=True):
    k = 100 if pp else 1
    return f"{k*m:+.2f} [{k*lo:+.2f}, {k*hi:+.2f}]"
