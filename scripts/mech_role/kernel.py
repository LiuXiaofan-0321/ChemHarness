"""Transfer-kernel analysis (task 1): does agreement of a factor's main-effect profile between two campaigns follow the
factor's mechanistic role (sharing the substrate feature tied to the step the factor acts on), or overall substrate /
text similarity?

For every table, factor f and campaign pair (c, c'):
  agreement   Pearson r (primary; Spearman as sensitivity) of f's level effects (mean relative yield at a level minus
              the campaign mean, other factors marginalised)
  a  role     1 if c, c' share the attribute tied to f's role (chemist roles, tables.CHEM_ROLES; LLM roles separately)
  b  struct   Morgan (r=2, 2048 bit) Tanimoto of the varying substrate(s), mean over components; DFT-descriptor RBF
              similarity (EDBO descriptors) as an alternative where available (SUZUKI, BH)
  c  text     cosine of TF-IDF character n-grams (2-5, char_wb) of "reaction class | substrate names | SMILES"
  d  nothing  the mean agreement
Model per factor: agreement ~ 1 + a + z(b) + z(c) (OLS on pairs). Reported: coefficients, partial correlations,
dR2(a | b, c) and dR2(b, c | a); 95% CIs from a campaign-level bootstrap (resample campaigns with replacement, rebuild
all pairs of distinct campaigns; 2000 resamples). Permutation p for a: role attribute labels permuted across campaigns
(same group sizes; 1000 permutations). Leave-one-campaign-out predictive R2 (vs. the mean-only model d) for models
a, b, c, b+c, a+b+c. Specificity: same model with the role attribute replaced by each off-role attribute.
Interactions: for every factor pair, share of the two-factor cell variance due to the interaction; for each pair, the
same analysis on combination profiles (cell mean - campaign mean) and pure interaction profiles; plus whole-condition
profiles (all factors jointly).
Usage: .venv/bin/python -I scripts/mech_role/kernel.py --tables SUZUKI BH AMIDE
Writes runs/results/mech_role/kernel/<TABLE>.json.
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tables as T  # noqa: E402

OUTDIR = T.OUT / "kernel"
NBOOT, NPERM = 2000, 1000


# ------------------------------------------------------------------------------------------------ profiles
def lv(c, f):
    return [next(iter(x[f])) for x in c.cands]


def main_profile(c, f, levels):
    r = c.rel
    lab = np.array(lv(c, f))
    mu = r.mean()
    return np.array([r[lab == l].mean() - mu if (lab == l).any() else np.nan for l in levels])


def pair_profiles(c, f, g, lf, lg):
    """(combination profile, interaction profile) over the lf x lg cells, other factors marginalised."""
    r = c.rel
    a, b = np.array(lv(c, f)), np.array(lv(c, g))
    mu = r.mean()
    cell = np.full((len(lf), len(lg)), np.nan)
    for i, x in enumerate(lf):
        for j, y in enumerate(lg):
            m = (a == x) & (b == y)
            if m.any():
                cell[i, j] = r[m].mean()
    comb = cell - mu
    row = np.nanmean(cell, 1, keepdims=True)
    col = np.nanmean(cell, 0, keepdims=True)
    inter = cell - row - col + np.nanmean(cell)
    return comb.ravel(), inter.ravel(), cell


def interaction_share(cell):
    """SS_interaction / (SS_f + SS_g + SS_interaction) of a complete two-way table of cell means."""
    if np.isnan(cell).any():
        cell = np.where(np.isnan(cell), np.nanmean(cell), cell)
    gm = cell.mean()
    row = cell.mean(1, keepdims=True) - gm
    col = cell.mean(0, keepdims=True) - gm
    inter = cell - gm - row - col
    ssf = (row ** 2).sum() * cell.shape[1]
    ssg = (col ** 2).sum() * cell.shape[0]
    ssi = (inter ** 2).sum()
    tot = ssf + ssg + ssi
    return float(ssi / tot) if tot > 0 else float("nan")


def whole_profile(c, keys):
    d = {x: v for x, v in zip(c.cands, c.rel)}
    v = np.array([d.get(k, np.nan) for k in keys])
    return v - np.nanmean(v)


def agreement_matrix(P: np.ndarray, kind: str = "pearson") -> np.ndarray:
    """P: campaigns x levels (NaN = missing). Pairwise correlation over common non-missing entries."""
    n = len(P)
    M = np.full((n, n), np.nan)
    for i in range(n):
        for j in range(i + 1, n):
            m = ~np.isnan(P[i]) & ~np.isnan(P[j])
            x, y = P[i, m], P[j, m]
            if m.sum() < 3 or x.std() == 0 or y.std() == 0:
                continue
            if kind == "spearman":
                x, y = rankdata(x), rankdata(y)
            M[i, j] = M[j, i] = float(np.corrcoef(x, y)[0, 1])
    return M


# ------------------------------------------------------------------------------------------------ similarities
def tanimoto_matrices(cs):
    from rdkit import Chem, DataStructs
    from rdkit.Chem import rdFingerprintGenerator
    gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    comps = list(cs[0].substrates)
    fps = {comp: [gen.GetFingerprint(Chem.MolFromSmiles(c.substrates[comp][1])) for c in cs] for comp in comps}
    n = len(cs)
    per = {}
    for comp in comps:
        M = np.ones((n, n))
        for i in range(n):
            for j in range(i + 1, n):
                M[i, j] = M[j, i] = DataStructs.TanimotoSimilarity(fps[comp][i], fps[comp][j])
        per[comp] = M
    return np.mean([per[c] for c in comps], 0), per


def dft_matrix(cs):
    """RBF similarity on standardised EDBO DFT descriptors (median heuristic), mean over substrate components."""
    if cs[0].table not in ("SUZUKI", "BH"):
        return None
    import pandas as pd
    from rdkit import Chem
    base = T.ROOT / "data" / "raw" / "edbo_desc"
    files = {"SUZUKI": {"electrophile": base / "suzuki" / "electrophile_dft.csv",
                        "nucleophile": base / "suzuki" / "nucleophile_dft.csv"},
             "BH": {"aryl_halide": base / "aryl_amination" / "aryl_halide_dft.csv"}}[cs[0].table]
    flat = lambda s: Chem.MolToSmiles(Chem.MolFromSmiles(s), isomericSmiles=False)  # noqa: E731
    mats = []
    for comp, fp in files.items():
        df = pd.read_csv(fp)
        smi_col = [c for c in df.columns if c.endswith("_SMILES")][0]
        num = df.select_dtypes("number")
        num = num.loc[:, num.std() > 0]
        Z = ((num - num.mean()) / num.std()).to_numpy()
        canon = {flat(s): i for i, s in enumerate(df[smi_col])}
        idx = [canon[flat(c.substrates[comp][1])] for c in cs]
        D = np.array([[np.linalg.norm(Z[i] - Z[j]) for j in idx] for i in idx])
        allp = [np.linalg.norm(Z[i] - Z[j]) for i in range(len(Z)) for j in range(i + 1, len(Z))]
        h = np.median(allp)
        mats.append(np.exp(-(D / h) ** 2))
    return np.mean(mats, 0)


def text_matrix(cs):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    X = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True).fit_transform([c.text() for c in cs])
    return cosine_similarity(X)


def attr_match(cs, attr):
    v = np.array([c.attrs[attr] for c in cs])
    return (v[:, None] == v[None, :]).astype(float)


# ------------------------------------------------------------------------------------------------ regression
def _ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    tss = ((y - y.mean()) ** 2).sum()
    return beta, (1 - (res ** 2).sum() / tss) if tss > 0 else np.nan, res


def zs(x):
    s = x.std()
    return (x - x.mean()) / s if s > 0 else x * 0


def fit_stats(y, a, b, c):
    """y ~ 1 + a + z(b) + z(c). a may be None (role feature constant). Returns dict of statistics."""
    out = {"n_pairs": int(len(y)), "mean": float(y.mean())}
    bz, cz = zs(b), zs(c)
    one = np.ones_like(y)
    preds = {"b": bz, "c": cz}
    if a is not None and a.std() > 0:
        preds = {"a": a, **preds}
    names = list(preds)
    X = np.column_stack([one] + [preds[k] for k in names])
    beta, r2, _ = _ols(X, y)
    out["r2"] = float(r2)
    for k, v in zip(names, beta[1:]):
        out[f"coef_{k}"] = float(v)
    for k in names:                        # partial correlation of k given the others
        others = [preds[o] for o in names if o != k]
        Xo = np.column_stack([one] + others)
        _, _, ry = _ols(Xo, y)
        _, _, rk = _ols(Xo, preds[k])
        out[f"pr_{k}"] = float(np.corrcoef(ry, rk)[0, 1]) if ry.std() > 0 and rk.std() > 0 else np.nan
    if "a" in preds:
        _, r2_bc, _ = _ols(np.column_stack([one, bz, cz]), y)
        _, r2_a, _ = _ols(np.column_stack([one, a]), y)
        out["dR2_a_given_bc"] = float(r2 - r2_bc)
        out["dR2_bc_given_a"] = float(r2 - r2_a)
        out["gap_a"] = float(y[a == 1].mean() - y[a == 0].mean())       # marginal: same - different
    return out


def pair_index(n):
    return np.triu_indices(n, 1)


def vec(M, idx):
    P, Q = pair_index(len(idx))
    ii, jj = idx[P], idx[Q]
    keep = ii != jj
    return M[ii[keep], jj[keep]]


def analyse(Y, A, B, C, rng, attrs_off: dict | None = None, labels=None):
    """Y agreement matrix, A role-match matrix (or None), B, C similarity matrices. Bootstrap over campaigns."""
    n = len(Y)
    idx0 = np.arange(n)
    ok = ~np.isnan(vec(Y, idx0))

    def stats(idx):
        y = vec(Y, idx)
        m = ~np.isnan(y)
        a = vec(A, idx)[m] if A is not None else None
        return fit_stats(y[m], a, vec(B, idx)[m], vec(C, idx)[m])

    point = stats(idx0)
    boots = []
    for _ in range(NBOOT):
        idx = rng.integers(0, n, n)
        if len(np.unique(idx)) < 3:
            continue
        try:
            boots.append(stats(idx))
        except Exception:  # noqa: BLE001
            continue
    ci = {}
    for k in point:
        if k == "n_pairs":
            continue
        vals = np.array([s[k] for s in boots if k in s and np.isfinite(s.get(k, np.nan))])
        if len(vals) > 50:
            ci[k] = [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)), int(len(vals))]
    out = {"point": point, "ci": ci, "n_boot_valid": len(boots)}
    # permutation test of the role coefficient: permute attribute labels across campaigns (same group sizes)
    if A is not None and labels is not None and "coef_a" in point:
        lab = np.array(labels)
        null = []
        y, b, c = vec(Y, idx0)[ok], vec(B, idx0)[ok], vec(C, idx0)[ok]
        for _ in range(NPERM):
            pl = rng.permutation(lab)
            Ap = (pl[:, None] == pl[None, :]).astype(float)
            null.append(fit_stats(y, vec(Ap, idx0)[ok], b, c).get("coef_a", np.nan))
        null = np.array(null)
        out["perm_p_coef_a"] = float((1 + np.sum(null >= point["coef_a"])) / (1 + len(null)))
    return out


def loco_cv(Y, mats: dict, models: dict) -> dict:
    """Leave-one-campaign-out predictive R2 vs the mean-only model: train on pairs not involving k, predict pairs
    involving k. models: name -> list of matrix keys (z-scored within training pairs)."""
    n = len(Y)
    P, Q = pair_index(n)
    y = Y[P, Q]
    ok = ~np.isnan(y)
    feats = {k: M[P, Q] for k, M in mats.items()}
    sse = {m: 0.0 for m in models}
    sse["mean"] = 0.0
    for k in range(n):
        te = ok & ((P == k) | (Q == k))
        tr = ok & (P != k) & (Q != k)
        if te.sum() == 0 or tr.sum() < 5:
            continue
        sse["mean"] += float(((y[te] - y[tr].mean()) ** 2).sum())
        for m, keys in models.items():
            Xtr = [np.ones(tr.sum())]
            Xte = [np.ones(te.sum())]
            for key in keys:
                f = feats[key]
                mu, sd = f[tr].mean(), f[tr].std()
                sd = sd if sd > 0 else 1.0
                Xtr.append((f[tr] - mu) / sd)
                Xte.append((f[te] - mu) / sd)
            beta, *_ = np.linalg.lstsq(np.column_stack(Xtr), y[tr], rcond=None)
            sse[m] += float(((y[te] - np.column_stack(Xte) @ beta) ** 2).sum())
    return {m: float(1 - sse[m] / sse["mean"]) if sse["mean"] > 0 else np.nan for m in models}


def attr_gaps(Y, cs, rng) -> dict:
    """Per attribute: mean agreement of pairs that share it minus pairs that do not (campaign-bootstrap CI)."""
    n = len(cs)
    out = {}
    for a in T.ATTRS[cs[0].table]:
        A = attr_match(cs, a)

        def gap(idx):
            y, m = vec(Y, idx), vec(A, idx)
            k = ~np.isnan(y)
            y, m = y[k], m[k]
            return float(y[m == 1].mean() - y[m == 0].mean()) if (m == 1).any() and (m == 0).any() else np.nan
        pt = gap(np.arange(n))
        bs = np.array([gap(rng.integers(0, n, n)) for _ in range(NBOOT)])
        bs = bs[np.isfinite(bs)]
        out[a] = {"gap": pt, "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))] if len(bs) > 50 else None}
    return out


def generic_fit(Y, mats: dict, rng, binary=()) -> dict:
    """y ~ 1 + sum_k X_k (non-binary predictors z-scored); coefficients with campaign-bootstrap CIs."""
    n = len(Y)

    def coefs(idx):
        y = vec(Y, idx)
        m = ~np.isnan(y)
        cols = []
        for k, M in mats.items():
            x = vec(M, idx)[m]
            if x.std() == 0:
                return None
            cols.append(x if k in binary else zs(x))
        beta, r2, _ = _ols(np.column_stack([np.ones(m.sum())] + cols), y[m])
        return dict(zip(mats, beta[1:]), r2=r2)
    pt = coefs(np.arange(n))
    bs = [b for b in (coefs(rng.integers(0, n, n)) for _ in range(NBOOT)) if b is not None]
    out = {}
    for k in (pt or {}):
        v = np.array([b[k] for b in bs])
        out[k] = {"coef": float(pt[k]), "ci": [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]}
    return out


def top1_matrix(P: np.ndarray) -> np.ndarray:
    """Symmetrised top-1 transfer: position of c's best entry within c''s range (0 = worst, 1 = best), averaged over
    both directions. Measures whether the best level / combination of one campaign is good in the other."""
    n = len(P)
    M = np.full((n, n), np.nan)
    U = np.full((n, n), np.nan)
    for i in range(n):
        bi = np.nanargmax(P[i])
        for j in range(n):
            if i == j or np.isnan(P[j, bi]):
                continue
            lo, hi = np.nanmin(P[j]), np.nanmax(P[j])
            U[i, j] = (P[j, bi] - lo) / (hi - lo) if hi > lo else np.nan
    for i in range(n):
        for j in range(i + 1, n):
            M[i, j] = M[j, i] = np.nanmean([U[i, j], U[j, i]])
    return M


def llm_routes() -> dict:
    """model -> table -> factor -> attribute|None (majority of 3 samples), from runs/results/mech_role/llm_roles."""
    out = {}
    for p in sorted((T.OUT / "llm_roles").glob("*__*.json")):
        d = json.loads(p.read_text())
        maj = d.get("majority") or {}
        if not maj:
            continue
        out.setdefault(d["model"], {})[d["table"]] = {f: (v["attribute"] if v["attribute"] != "none" else None)
                                                       for f, v in maj.items()}
    return out


# ------------------------------------------------------------------------------------------------ main
def run_table(table: str, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    cs = T.load(table)
    n = len(cs)
    facs = cs[0].factors
    lvls = {f: T.levels(cs, f) for f in facs}
    B, Bper = tanimoto_matrices(cs)
    Bdft = dft_matrix(cs)
    C = text_matrix(cs)
    sim_corr = {"tanimoto~text": float(np.corrcoef(vec(B, np.arange(n)), vec(C, np.arange(n)))[0, 1])}
    if Bdft is not None:
        sim_corr["tanimoto~dft"] = float(np.corrcoef(vec(B, np.arange(n)), vec(Bdft, np.arange(n)))[0, 1])
    res = {"table": table, "n_campaigns": n, "factors": facs, "levels": {f: len(v) for f, v in lvls.items()},
           "chem_roles": {f: list(v) for f, v in T.CHEM_ROLES[table].items()}, "sim_correlations": sim_corr,
           "factor": {}, "pairs": {}, "whole": {}}
    llm = llm_routes()
    for f in facs:
        Pm = np.array([main_profile(c, f, lvls[f]) for c in cs])
        Y = agreement_matrix(Pm, "pearson")
        Ys = agreement_matrix(Pm, "spearman")
        role = T.CHEM_ROLES[table][f][1]
        A = attr_match(cs, role) if role else None
        labels = [c.attrs[role] for c in cs] if role else None
        r = {"role_attr": role, "step": T.CHEM_ROLES[table][f][0]}
        if A is not None:
            r["corr_a_b"] = float(np.corrcoef(vec(A, np.arange(n)), vec(B, np.arange(n)))[0, 1])
            r["corr_a_c"] = float(np.corrcoef(vec(A, np.arange(n)), vec(C, np.arange(n)))[0, 1])
        r["pearson"] = analyse(Y, A, B, C, rng, labels=labels)
        r["spearman"] = analyse(Ys, A, B, C, rng)
        r["top1"] = analyse(top1_matrix(Pm), A, B, C, rng)
        if len(Bper) > 1:                       # which substrate component carries the agreement?
            r["components"] = {"tanimoto": generic_fit(Y, {f"T_{k}": v for k, v in Bper.items()}, rng),
                               "identity": generic_fit(Y, {f"same_{k}": (np.array([c.substrates[k][1] for c in cs])[:, None]
                                                                         == np.array([c.substrates[k][1] for c in cs])[None, :]).astype(float)
                                                           for k in Bper}, rng, binary=tuple(f"same_{k}" for k in Bper))}
        if Bdft is not None:
            r["pearson_dft"] = analyse(Y, A, Bdft, C, rng)
        mats = {"b": B, "c": C}
        models = {"b": ["b"], "c": ["c"], "b+c": ["b", "c"]}
        if A is not None:
            mats["a"] = A
            models.update({"a": ["a"], "a+b+c": ["a", "b", "c"]})
        if Bdft is not None:
            mats["dft"] = Bdft
            models["dft"] = ["dft"]
        for a2 in T.ATTRS[table]:
            mats[f"attr:{a2}"] = attr_match(cs, a2)
        models["all_attrs"] = [f"attr:{a2}" for a2 in T.ATTRS[table]]
        r["loco_r2"] = loco_cv(Y, mats, models)
        r["attr_gaps"] = attr_gaps(Y, cs, rng)
        # specificity: the same model with each off-role attribute in place of the role attribute
        r["offrole"] = {}
        for a2 in T.ATTRS[table]:
            if a2 == role:
                continue
            o = analyse(Y, attr_match(cs, a2), B, C, rng)
            r["offrole"][a2] = {"coef_a": o["point"].get("coef_a"), "ci": o["ci"].get("coef_a"),
                                "dR2_a_given_bc": o["point"].get("dR2_a_given_bc")}
        # LLM roles
        r["llm"] = {}
        for m, tbs in llm.items():
            la = tbs.get(table, {}).get(f, "missing")
            if la == "missing":
                continue
            if la is None:
                r["llm"][m] = {"attr": None}
                continue
            o = analyse(Y, attr_match(cs, la), B, C, rng)
            r["llm"][m] = {"attr": la, "coef_a": o["point"].get("coef_a"), "ci": o["ci"].get("coef_a"),
                           "dR2_a_given_bc": o["point"].get("dR2_a_given_bc")}
        r["pairs_scatter"] = {"i": pair_index(n)[0].tolist(), "j": pair_index(n)[1].tolist(),
                              "y": vec(Y, np.arange(n)).tolist(), "a": vec(A, np.arange(n)).tolist() if A is not None else None,
                              "b": vec(B, np.arange(n)).tolist(), "c": vec(C, np.arange(n)).tolist()}
        res["factor"][f] = r
        print(f"{table} {f}: mean r {r['pearson']['point']['mean']:+.2f}; "
              + " ".join(f"{k}={v:+.3f}" for k, v in r["pearson"]["point"].items() if k.startswith(("coef", "dR2"))), flush=True)
    # factor pairs and whole conditions
    for f, g in itertools.combinations(facs, 2):
        shares, comb, inter = [], [], []
        for c in cs:
            cp, ip, cell = pair_profiles(c, f, g, lvls[f], lvls[g])
            shares.append(interaction_share(cell))
            comb.append(cp)
            inter.append(ip)
        roles = sorted({x for x in (T.CHEM_ROLES[table][f][1], T.CHEM_ROLES[table][g][1]) if x})
        A = None
        if roles:
            A = np.prod([attr_match(cs, x) for x in roles], 0)
        rp = {"interaction_share_median": float(np.median(shares)), "interaction_share": [float(s) for s in shares],
              "role_attrs": roles}
        for nm, P in (("combination", np.array(comb)), ("interaction", np.array(inter))):
            Y = agreement_matrix(P, "pearson")
            rp[nm] = analyse(Y, A, B, C, rng)
            mats = {"b": B, "c": C, **({"a": A} if A is not None else {})}
            models = {"b": ["b"], "c": ["c"], "b+c": ["b", "c"], **({"a": ["a"], "a+b+c": ["a", "b", "c"]} if A is not None else {})}
            rp[nm]["loco_r2"] = loco_cv(Y, mats, models)
        rp["combination_top1"] = analyse(top1_matrix(np.array(comb)), A, B, C, rng)
        res["pairs"][f"{f}x{g}"] = rp
        print(f"{table} {f}x{g}: interaction share {rp['interaction_share_median']:.2f}; combination mean r "
              f"{rp['combination']['point']['mean']:+.2f}", flush=True)
    if len(facs) > 1:
        keys = list(cs[0].cands)
        P = np.array([whole_profile(c, keys) for c in cs])
        Y = agreement_matrix(P, "pearson")
        roles = sorted({v[1] for v in T.CHEM_ROLES[table].values() if v[1]})
        A = np.prod([attr_match(cs, x) for x in roles], 0) if roles else None
        res["whole"] = analyse(Y, A, B, C, rng)
        res["whole"]["role_attrs"] = roles
        res["whole"]["top1"] = analyse(top1_matrix(P), A, B, C, rng)
        mats = {"b": B, "c": C, **({"a": A} if A is not None else {})}
        models = {"b": ["b"], "c": ["c"], "b+c": ["b", "c"], **({"a": ["a"], "a+b+c": ["a", "b", "c"]} if A is not None else {})}
        res["whole"]["loco_r2"] = loco_cv(Y, mats, models)
    OUTDIR.mkdir(parents=True, exist_ok=True)
    (OUTDIR / f"{table}.json").write_text(json.dumps(res, indent=1))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=["SUZUKI", "BH", "AMIDE"])
    a = ap.parse_args()
    for tb in a.tables:
        run_table(tb)
    print("STAGE kernel-done", flush=True)


if __name__ == "__main__":
    main()
