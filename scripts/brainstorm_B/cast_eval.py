"""Brainstorm B prototype: CAST = Chemistry-Aware axis-wise Source Transfer for budgeted campaigns.

For a held-out campaign t and completed source campaigns S, every transfer method builds a prior
    p(x) = sum_a sum_s w^a_{t,s} m_s^a(x_a)        (axis-wise weighted average of source axis profiles)
or  q(x) = sum_s w_{t,s} rel_s(x)                  (full-condition transfer, identity-ledger style)
and then runs the SAME budgeted greedy search with an online ridge correction on one-hot features
(alpha = 10, as in the E1 pilot). Methods differ only in where the weights come from:
  uniform            all sources equal (general-conditions / pooled transfer)
  rule               hand-coded chemistry rule (diagnostic reference, not a method)
  llm                LLM pairwise axis-wise transferability scores (elicit.py), calibrated exponent gamma
                     chosen by leave-one-source-out among the sources (experience, no test data)
  llm_noaxis         same LLM scores averaged over axes (ablation: removes axis structure)
  tanimoto           substrate fingerprint similarity, same weights for all axes (no-LLM chemistry)
  dft                EDBO DFT descriptor similarity of substrates, all axes (no-LLM chemistry)
  dft_rule           DFT similarity with the hand-coded axis assignment (separates similarity from structure)
  data (MTBO-like)   weights re-fitted online from the new campaign's observations (NNLS, shrunk to uniform)
  llm_x_data         online NNLS weights shrunk to the LLM weights (posterior-style combination)
  oracle             NNLS on the held-out campaign's own data (upper bound)
Other baselines: cold (online ridge only), random, llm_axis_prior (per-option LLM scores + online ridge,
the E1 pilot method), gp_bo (single-task GP-UCB on DFT descriptors, EDBO-style).
Metrics: steps to >=95% of the campaign max within 20 picks (21 = censored), reached, best@k, and the
prior's own top-1 / Spearman; bootstrap CIs over held-out campaigns; paired deltas vs uniform.
Usage: .venv/bin/python -I scripts/brainstorm_B/cast_eval.py --model deepseek-flash --variant named
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import nnls
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte_data as H  # noqa: E402
from headroom import (axis_profile, additive_prior, full_prior, uniform, mask_weights,  # noqa: E402
                      oracle_axis_weights, campaign_ridge_pred, top1, boot)

OUT = H.ROOT / "runs" / "results" / "brainstorm_B"
BUDGET, HIT, ALPHA = 20, 0.95, 10.0
GAMMAS = (0.5, 1.0, 2.0, 4.0, 8.0, 16.0)


# ------------------------------------------------------------------ similarity sources
def load_llm_sim(model: str, variant: str, table: str) -> dict | None:
    fp = OUT / "sim" / f"{model}__{variant}__{table}.json"
    if not fp.exists():
        return None
    d = json.loads(fp.read_text())
    return d["sim"]


def llm_scores(sim: dict, t: H.Campaign, sources: list) -> dict:
    """axis -> raw score vector over sources (missing -> 0.5)."""
    out = {}
    for a in t.axes:
        v = []
        for s in sources:
            sc = sim.get(t.id, {}).get(s.id, {}).get("scores")
            v.append(sc[a] if sc else 0.5)
        out[a] = np.array(v)
    return out


def fingerprint_sim(t: H.Campaign, sources: list) -> np.ndarray:
    from rdkit import Chem, DataStructs
    from rdkit.Chem import rdFingerprintGenerator
    gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)

    def fp(smi):
        return gen.GetFingerprint(Chem.MolFromSmiles(smi))

    def subs(c):
        if c.table == "SUZUKI":
            return [c.context["electrophile_smiles"], c.context["nucleophile_smiles"]]
        return [c.context["aryl_halide_smiles"]]
    ft = [fp(x) for x in subs(t)]
    out = []
    for s in sources:
        fs = [fp(x) for x in subs(s)]
        out.append(float(np.mean([DataStructs.TanimotoSimilarity(a, b) for a, b in zip(ft, fs)])))
    return np.array(out)


def _flat(smi: str) -> str:
    """Canonical SMILES without stereochemistry (EDBO descriptor files omit stereo marks for some ligands)."""
    from rdkit import Chem
    return Chem.MolToSmiles(Chem.MolFromSmiles(smi), isomericSmiles=False)


_DFT = {}


def dft_table(table: str, role: str):
    """Standardised EDBO DFT descriptors keyed by SMILES for substrates (role: electrophile|nucleophile|aryl_halide)."""
    import pandas as pd
    key = (table, role)
    if key in _DFT:
        return _DFT[key]
    base = H.ROOT / "data" / "raw" / "edbo_desc"
    fp = {("SUZUKI", "electrophile"): base / "suzuki" / "electrophile_dft.csv",
          ("SUZUKI", "nucleophile"): base / "suzuki" / "nucleophile_dft.csv",
          ("BH", "aryl_halide"): base / "aryl_amination" / "aryl_halide_dft.csv"}[key]
    df = pd.read_csv(fp)
    smi_col = [c for c in df.columns if c.endswith("_SMILES")][0]
    num = df.select_dtypes("number").copy()
    num = num.loc[:, num.std() > 0]
    Z = (num - num.mean()) / num.std()
    from rdkit import Chem
    canon = {_flat(s): i for i, s in enumerate(df[smi_col])}
    _DFT[key] = (Z.to_numpy(), canon)
    return _DFT[key]


def dft_sim(t: H.Campaign, sources: list) -> dict:
    """role -> similarity vector over sources (RBF on standardised DFT descriptors, median heuristic)."""
    from rdkit import Chem
    roles = ["electrophile", "nucleophile"] if t.table == "SUZUKI" else ["aryl_halide"]
    out = {}
    for r in roles:
        Z, canon = dft_table(t.table, r)
        it = canon[_flat(t.context[f"{r}_smiles"])]
        d = np.array([np.linalg.norm(Z[it] - Z[canon[_flat(s.context[f"{r}_smiles"])]]) for s in sources])
        allpairs = [np.linalg.norm(Z[i] - Z[j]) for i in range(len(Z)) for j in range(i + 1, len(Z))]
        h = np.median(allpairs) if allpairs else 1.0
        out[r] = np.exp(-(d / h) ** 2)
    return out


# ------------------------------------------------------------------ weights
def power_weights(score: np.ndarray, gamma: float, eps: float = 0.02) -> np.ndarray:
    w = (np.clip(score, 0, 1) + eps) ** gamma
    return w / w.sum()


def calibrate_gamma(score_fn, sources: list) -> float:
    """Leave-one-source-out: pick gamma maximising mean Spearman of the additive prior with the pseudo-target.
    score_fn(t, S) -> axis -> score vector over S. Uses source campaigns only."""
    best, best_g = -np.inf, 1.0
    for g in GAMMAS:
        vals = []
        for i, t in enumerate(sources):
            S = [s for j, s in enumerate(sources) if j != i]
            sc = score_fn(t, S)
            w = {a: power_weights(sc[a], g) for a in t.axes}
            p = additive_prior(t, S, w)
            vals.append(spearmanr(p, t.rel).statistic if p.std() > 0 else 0.0)
        m = float(np.mean(vals))
        if m > best:
            best, best_g = m, g
    return best_g


def rule_weights(t: H.Campaign, sources: list) -> dict:
    if t.table == "SUZUKI":
        lg = [s.context["leaving_group"] == t.context["leaving_group"] for s in sources]
        nu = [s.context["boron_species"] == t.context["boron_species"] for s in sources]
        return {"ligand": mask_weights(lg), "base": mask_weights(nu), "solvent": mask_weights(nu)}
    hal = [s.context["halogen"] == t.context["halogen"] for s in sources]
    return {"ligand": mask_weights(hal), "base": mask_weights(hal), "additive": uniform(len(sources))}


# ------------------------------------------------------------------ search variants
def search_static(y, p, Phi, seed, budget=BUDGET, alpha=ALPHA, adaptive=True):
    rng = np.random.default_rng(seed)
    jit = rng.random(len(y)) * 1e-9
    avail = np.ones(len(y), bool)
    picked = []
    for _ in range(budget):
        sc = p.copy()
        if adaptive and len(picked) >= 2:
            sc = p + campaign_ridge_pred(Phi, p, y, picked, alpha)
        sc = np.round(sc, 12) + jit
        sc[~avail] = -np.inf
        j = int(np.argmax(sc))
        picked.append(j)
        avail[j] = False
    return summarise(y[picked], budget)


def summarise(tr, budget):
    best = np.maximum.accumulate(tr)
    hit = np.where(tr >= HIT)[0]
    return {"steps": int(hit[0] + 1) if len(hit) else budget + 1, "reached": float(len(hit) > 0),
            "best1": float(best[0]), "best3": float(best[2]), "best5": float(best[4]), "best10": float(best[9]),
            "best20": float(best[-1]), "auc": float(best.mean())}


def search_data_weights(t, sources, Phi, seed, w0: dict, k_shrink: float = 4.0, budget=BUDGET, alpha=ALPHA):
    """MTBO-like: axis-wise source weights re-fitted online by NNLS of observed rel on the sources'
    additive predictions (shared across axes for identifiability), shrunk towards w0 with pseudo-count k."""
    y = t.rel
    rng = np.random.default_rng(seed)
    jit = rng.random(len(y)) * 1e-9
    profs = [axis_profile(s) for s in sources]
    # per-source additive prediction for every candidate of t (sum over axes of that source's profile)
    A = np.zeros((t.n, len(sources)))
    for k in range(len(sources)):
        for j, x in enumerate(t.cands):
            A[j, k] = sum(profs[k][a].get(x[i], 0.0) for i, a in enumerate(t.axes))
    w_mean0 = np.mean([w0[a] for a in t.axes], axis=0)
    avail = np.ones(t.n, bool)
    picked = []
    for step in range(budget):
        if len(picked) >= 3:
            yo = y[picked] - y[picked].mean()
            Ao = A[picked] - A[picked].mean(0)
            w_fit, _ = nnls(Ao, yo)
            w_fit = w_fit / w_fit.sum() if w_fit.sum() > 0 else w_mean0
            lam = len(picked) / (len(picked) + k_shrink)
            w = lam * w_fit + (1 - lam) * w_mean0
            # keep the axis-wise structure of w0 where it exists: rescale each axis' prior weights by the fitted ratio
            w_axis = {}
            for a in t.axes:
                wa = w0[a] * (w / np.maximum(w_mean0, 1e-9))
                w_axis[a] = wa / wa.sum() if wa.sum() > 0 else w
        else:
            w_axis = w0
        p = additive_prior(t, sources, w_axis)
        sc = p.copy()
        if len(picked) >= 2:
            sc = p + campaign_ridge_pred(Phi, p, y, picked, alpha)
        sc = np.round(sc, 12) + jit
        sc[~avail] = -np.inf
        j = int(np.argmax(sc))
        picked.append(j)
        avail[j] = False
    return summarise(y[picked], budget)


def search_gp(t, X, seed, n_init=3, beta=2.0, budget=BUDGET):
    """Single-task GP-UCB (EDBO-style surrogate) on standardised features X; n_init random points."""
    from sklearn.gaussian_process import GaussianProcessRegressor
    from sklearn.gaussian_process.kernels import Matern, WhiteKernel, ConstantKernel
    y = t.rel
    rng = np.random.default_rng(seed)
    avail = np.ones(t.n, bool)
    picked = list(rng.choice(t.n, n_init, replace=False))
    avail[picked] = False
    for _ in range(budget - n_init):
        yo = y[picked]
        mu, sd = yo.mean(), yo.std() + 1e-6
        kern = ConstantKernel(1.0, (1e-2, 1e2)) * Matern(length_scale=np.sqrt(X.shape[1]), length_scale_bounds=(1e-1, 1e3), nu=2.5) \
            + WhiteKernel(1e-2, (1e-4, 1.0))
        gp = GaussianProcessRegressor(kernel=kern, normalize_y=False, n_restarts_optimizer=0, random_state=seed)
        gp.fit(X[picked], (yo - mu) / sd)
        m, s = gp.predict(X, return_std=True)
        ucb = m + beta * s + rng.random(t.n) * 1e-9
        ucb[~avail] = -np.inf
        j = int(np.argmax(ucb))
        picked.append(j)
        avail[j] = False
    return summarise(y[picked], budget)


def dft_features(t: H.Campaign) -> np.ndarray:
    """Standardised DFT descriptors of the condition reagents (EDBO-style), concatenated over axes; PCA to <=30 dims."""
    import pandas as pd
    from rdkit import Chem
    base = H.ROOT / "data" / "raw" / "edbo_desc"
    files = {"SUZUKI": {"ligand": "suzuki/ligand-boltzmann_dft.csv", "base": "suzuki/base_dft.csv", "solvent": "suzuki/solvent_dft.csv"},
             "BH": {"ligand": "aryl_amination/ligand-Pd(0)_dft.csv", "base": "aryl_amination/base_dft.csv",
                    "additive": "aryl_amination/additive_dft.csv"}}[t.table]
    blocks = []
    for i, a in enumerate(t.axes):
        df = pd.read_csv(base / files[a])
        smi_col = [c for c in df.columns if c.endswith("_SMILES")][0]
        num = df.select_dtypes("number")
        num = num.loc[:, num.std() > 0]
        Z = ((num - num.mean()) / num.std()).to_numpy()
        canon = {_flat(s): k for k, s in enumerate(df[smi_col])}
        rows = np.array([canon[_flat(t.smiles[x[i]])] for x in t.cands])
        # per-axis PCA to 8 dims to keep the GP tractable and balanced across axes
        Za = Z - Z.mean(0)
        U, S, Vt = np.linalg.svd(Za, full_matrices=False)
        k = min(8, len(S))
        blocks.append((Za @ Vt[:k].T)[rows] / (S[:k].max() + 1e-9))
    return np.hstack(blocks)


def load_axis_prior(model, variant, table, t: H.Campaign) -> np.ndarray | None:
    fp = OUT / "axis" / f"{model}__{variant}__{table}.json"
    if not fp.exists():
        return None
    d = json.loads(fp.read_text())["axis"].get(t.id, {}).get("scores")
    if not d:
        return None
    s = np.array([np.mean([d[a][x[i]] for i, a in enumerate(t.axes)]) for x in t.cands])
    s = s / s.max() if s.max() > 0 else np.full(t.n, 0.5)
    return s - s.mean()


# ------------------------------------------------------------------ main evaluation
def sources_for(t, cs, holdout):
    if holdout == "loco":
        return [s for s in cs if s.id != t.id]
    key = {"lg": "leaving_group", "nu": "boron_species", "hal": "halogen", "arene": "arene"}[holdout]
    return [s for s in cs if s.context[key] != t.context[key]]


def axis_mean(w: dict, axes) -> np.ndarray:
    return np.mean([w[a] for a in axes], axis=0)


def hybrid_prior(t, sources, W: dict) -> np.ndarray:
    """Axis-wise additive transfer + source-weighted transfer of each source's interaction residual
    (rel_s - mean_s - sum_a m_s^a), the latter weighted by the axis-mean of W (keeps identity-level
    interactions that recur across campaigns, as in BH)."""
    p = additive_prior(t, sources, W)
    wbar = axis_mean(W, t.axes)
    idx = {x: j for j, x in enumerate(t.cands)}
    for k, s in enumerate(sources):
        prof = axis_profile(s)
        mu = s.rel.mean()
        for x, r in zip(s.cands, s.rel):
            j = idx.get(x)
            if j is not None:
                p[j] += wbar[k] * (r - mu - sum(prof[a].get(x[i], 0.0) for i, a in enumerate(s.axes)))
    return p


def load_struct(model, variant, table):
    fp = OUT / "struct" / f"{model}__{variant}__{table}.json"
    if not fp.exists():
        return None
    d = json.loads(fp.read_text())
    ok = [v["weights"] for v in d["samples"].values() if v["weights"]]
    if not ok:
        return None
    return {a: {k: float(np.mean([w[a][k] for w in ok])) for k in d["attrs"]} for a in d["axes"]}, d["attrs"]


def struct_scores(struct, t, sources) -> dict:
    """axis -> score over sources = attribute-weighted agreement of substrate attributes (LLM-elicited weights)."""
    W, attrs = struct
    out = {}
    for a in t.axes:
        w = np.array([W[a][k] for k in attrs])
        if w.sum() <= 0:
            out[a] = np.ones(len(sources))
            continue
        sc = []
        for s in sources:
            agree = np.array([1.0 if t.context[k] == s.context[k] else 0.0 for k in attrs])
            sc.append(float((w * agree).sum() / w.sum()))
        out[a] = np.array(sc)
    return out


ATTRS = {"SUZUKI": ["leaving_group", "boron_species"], "BH": ["halogen", "arene", "ring"]}


def data_struct_scores(t, sources) -> dict:
    """Data-only learned task similarity (no LLM, no hand rule): regress the empirical axis-wise
    transferability between completed campaigns (Spearman of their axis profiles) on substrate-attribute
    agreement indicators, then predict the target-source similarity from the attributes alone."""
    attrs = ATTRS[t.table]
    k = len(sources)
    profs = [axis_profile(s) for s in sources]
    out = {}
    for a in t.axes:
        if k < 3:
            out[a] = np.ones(k)
            continue
        X, y = [], []
        for i in range(k):
            for j in range(i + 1, k):
                lv = sorted(set(profs[i][a]) & set(profs[j][a]))
                if len(lv) < 3:
                    continue
                r = spearmanr([profs[i][a][v] for v in lv], [profs[j][a][v] for v in lv]).statistic
                X.append([1.0] + [1.0 if sources[i].context[q] == sources[j].context[q] else 0.0 for q in attrs])
                y.append(0.0 if np.isnan(r) else r)
        X, y = np.array(X), np.array(y)
        beta = np.linalg.solve(X.T @ X + 0.1 * np.eye(X.shape[1]), X.T @ y)
        f = np.array([[1.0] + [1.0 if t.context[q] == s.context[q] else 0.0 for q in attrs] for s in sources])
        out[a] = np.clip(f @ beta, 0.0, 1.0)
    return out


def empirical_pairs(sources, axis):
    """Empirical axis-wise transferability between completed campaigns: Spearman of their axis profiles."""
    profs = [axis_profile(s) for s in sources]
    out = {}
    for i in range(len(sources)):
        for j in range(len(sources)):
            if i == j:
                continue
            lv = sorted(set(profs[i][axis]) & set(profs[j][axis]))
            r = spearmanr([profs[i][axis][v] for v in lv], [profs[j][axis][v] for v in lv]).statistic if len(lv) >= 3 else 0.0
            out[(i, j)] = 0.0 if np.isnan(r) else float(r)
    return out


def llm_cal_scores(sim, t, sources, use_attrs: bool = False) -> dict:
    """Experience-calibrated LLM structure: per axis, regress the empirical source-source transferability on the
    LLM's pairwise score (optionally plus substrate-attribute agreement), then predict the target-source
    transferability from the LLM score of the (target, source) pair. Uses completed campaigns only."""
    attrs = ATTRS[t.table] if use_attrs else []
    k = len(sources)
    out = {}
    for a in t.axes:
        if k < 3:
            out[a] = llm_scores(sim, t, sources)[a]
            continue
        emp = empirical_pairs(sources, a)
        X, y = [], []
        for (i, j), e in emp.items():
            sc = sim.get(sources[i].id, {}).get(sources[j].id, {}).get("scores")
            X.append([1.0, sc[a] if sc else 0.5] + [1.0 if sources[i].context[q] == sources[j].context[q] else 0.0 for q in attrs])
            y.append(e)
        X, y = np.array(X), np.array(y)
        beta = np.linalg.solve(X.T @ X + 0.1 * np.eye(X.shape[1]), X.T @ y)
        f = []
        for s in sources:
            sc = sim.get(t.id, {}).get(s.id, {}).get("scores")
            f.append([1.0, sc[a] if sc else 0.5] + [1.0 if t.context[q] == s.context[q] else 0.0 for q in attrs])
        out[a] = np.clip(np.array(f) @ beta, 0.0, 1.0)
    return out


def auto_form(t, sources, score_fn, gamma: float, seeds: int = 1) -> str:
    """Choose additive vs hybrid prior by leave-one-source-out simulated search among the sources."""
    steps = {"add": [], "hyb": []}
    for i, tt in enumerate(sources):
        SS = [s for j, s in enumerate(sources) if j != i]
        if len(SS) < 2:
            continue
        sc = score_fn(tt, SS)
        W = {a: power_weights(sc[a], gamma) for a in tt.axes}
        Phi, _ = H.onehot(tt)
        for form, pr in (("add", additive_prior(tt, SS, W)), ("hyb", hybrid_prior(tt, SS, W))):
            steps[form].append(np.mean([search_static(tt.rel, pr, Phi, sd)["steps"] for sd in range(seeds)]))
    if not steps["add"]:
        return "add"
    return "hyb" if np.mean(steps["hyb"]) < np.mean(steps["add"]) - 1e-9 else "add"


def evaluate_table(table, cs, model, variant, holdouts, seeds, with_gp):
    sim = load_llm_sim(model, variant, table)
    struct = load_struct(model, variant, table)
    byid = {c.id: c for c in cs}
    static = {}   # split-independent per-campaign results
    for t in cs:
        Phi, _ = H.onehot(t)
        st = defaultdict(list)
        for seed in range(seeds):
            rng = np.random.default_rng(1000 + seed)
            st["random"].append(summarise(t.rel[rng.permutation(t.n)[:BUDGET]], BUDGET))
            st["cold"].append(search_static(t.rel, np.zeros(t.n), Phi, seed))
            ap = load_axis_prior(model, variant, table, t)
            if ap is not None:
                st["llm_axis_prior"].append(search_static(t.rel, ap, Phi, seed))
        if with_gp:
            X = dft_features(t)
            for seed in range(seeds):
                st["gp_bo_dft"].append(search_gp(t, X, seed))
        static[t.id] = {m: {k: float(np.mean([r[k] for r in v])) for k in v[0]} for m, v in st.items()}
    results = {}
    for ho in holdouts:
        per = defaultdict(dict)      # method -> campaign -> metrics
        diag = defaultdict(dict)     # method -> campaign -> prior diagnostics
        gammas = defaultdict(list)
        for t in cs:
            S = sources_for(t, cs, ho)
            if len(S) == 0:
                continue
            Phi, _ = H.onehot(t)
            n = len(S)
            W = {"uniform": {a: uniform(n) for a in t.axes}, "rule": rule_weights(t, S), "oracle": oracle_axis_weights(t, S)}
            # LLM weights (calibrated on sources only)
            if sim is not None:
                g = calibrate_gamma(lambda tt, SS: llm_scores(sim, tt, SS), S)
                gammas["llm"].append(g)
                sc = llm_scores(sim, t, S)
                W["llm"] = {a: power_weights(sc[a], g) for a in t.axes}
                m = np.mean([sc[a] for a in t.axes], axis=0)
                W["llm_noaxis"] = {a: power_weights(m, g) for a in t.axes}
            # data-only learned attribute similarity
            g = calibrate_gamma(data_struct_scores, S)
            gammas["data_struct"].append(g)
            W["data_struct"] = {a: power_weights(v, g) for a, v in data_struct_scores(t, S).items()}
            forms = {}
            forms["uniform"] = auto_form(t, S, lambda tt, SS: {a: np.ones(len(SS)) for a in tt.axes}, 1.0)
            forms["data_struct"] = auto_form(t, S, data_struct_scores, g)
            if sim is not None:
                forms["llm"] = auto_form(t, S, lambda tt, SS: llm_scores(sim, tt, SS), gammas["llm"][-1])
            if sim is not None:
                for nm, ua in (("llm_cal", False), ("llm_cal_attr", True)):
                    fn = lambda tt, SS, ua=ua: llm_cal_scores(sim, tt, SS, ua)
                    g = calibrate_gamma(fn, S)
                    gammas[nm].append(g)
                    W[nm] = {a: power_weights(v, g) for a, v in fn(t, S).items()}
            if struct is not None:
                g = calibrate_gamma(lambda tt, SS: struct_scores(struct, tt, SS), S)
                gammas["llm_struct"].append(g)
                W["llm_struct"] = {a: power_weights(v, g) for a, v in struct_scores(struct, t, S).items()}
            # fingerprint and DFT similarities
            g = calibrate_gamma(lambda tt, SS: {a: fingerprint_sim(tt, SS) for a in tt.axes}, S)
            gammas["tanimoto"].append(g)
            fs = fingerprint_sim(t, S)
            W["tanimoto"] = {a: power_weights(fs, g) for a in t.axes}

            def dft_all(tt, SS):
                d = dft_sim(tt, SS)
                m = np.mean(list(d.values()), axis=0)
                return {a: m for a in tt.axes}

            def dft_ruled(tt, SS):
                d = dft_sim(tt, SS)
                if tt.table == "SUZUKI":
                    return {"ligand": d["electrophile"], "base": d["nucleophile"], "solvent": d["nucleophile"]}
                return {a: d["aryl_halide"] for a in tt.axes}
            g = calibrate_gamma(dft_all, S)
            gammas["dft"].append(g)
            W["dft"] = {a: power_weights(v, g) for a, v in dft_all(t, S).items()}
            g = calibrate_gamma(dft_ruled, S)
            gammas["dft_rule"].append(g)
            W["dft_rule"] = {a: power_weights(v, g) for a, v in dft_ruled(t, S).items()}
            # priors and searches
            priors = {k: additive_prior(t, S, w) for k, w in W.items()}
            priors["uniform_full"] = full_prior(t, S, uniform(n))
            priors["uniform_hybrid"] = hybrid_prior(t, S, W["uniform"])
            for name, form in forms.items():
                priors[f"{name}_auto"] = priors[name] if form == "add" else hybrid_prior(t, S, W[name])
                gammas[f"form_{name}"].append(1.0 if form == "hyb" else 0.0)
            priors["rule_hybrid"] = hybrid_prior(t, S, W["rule"])
            priors["dft_rule_hybrid"] = hybrid_prior(t, S, W["dft_rule"])
            if "llm" in W:
                priors["llm_full"] = full_prior(t, S, axis_mean(W["llm"], t.axes))
                priors["llm_hybrid"] = hybrid_prior(t, S, W["llm"])
                priors["llm_noaxis_hybrid"] = hybrid_prior(t, S, W["llm_noaxis"])
            for k, p in priors.items():
                diag[k][t.id] = {"spearman": float(spearmanr(p, t.rel).statistic) if p.std() > 0 else 0.0,
                                 "top1": top1(p, t.rel)}
                rs = [search_static(t.rel, p, Phi, seed) for seed in range(seeds)]
                per[k][t.id] = {m: float(np.mean([r[m] for r in rs])) for m in rs[0]}
            rs = [search_data_weights(t, S, Phi, seed, W["uniform"]) for seed in range(seeds)]
            per["data_mtbo"][t.id] = {m: float(np.mean([r[m] for r in rs])) for m in rs[0]}
            if "llm" in W:
                rs = [search_data_weights(t, S, Phi, seed, W["llm"]) for seed in range(seeds)]
                per["llm_x_data"][t.id] = {m: float(np.mean([r[m] for r in rs])) for m in rs[0]}
            for m, v in static[t.id].items():
                per[m][t.id] = v
        # aggregate
        agg = {}
        for meth, byc in per.items():
            keys = sorted(byc)
            agg[meth] = {m: boot([byc[c][m] for c in keys]) for m in byc[keys[0]]}
            if meth in diag:
                agg[meth]["prior_spearman"] = boot([diag[meth][c]["spearman"] for c in keys])
                agg[meth]["prior_top1"] = boot([diag[meth][c]["top1"] for c in keys])
            for ref in ("uniform", "cold"):
                if ref in per and meth != ref:
                    common = [c for c in keys if c in per[ref]]
                    agg[meth][f"d_steps_vs_{ref}"] = boot([byc[c]["steps"] - per[ref][c]["steps"] for c in common])
                    agg[meth][f"d_best5_vs_{ref}"] = boot([byc[c]["best5"] - per[ref][c]["best5"] for c in common])
        results[ho] = {"agg": agg, "per_campaign": {m: dict(v) for m, v in per.items()},
                       "gammas": {k: [float(x) for x in v] for k, v in gammas.items()}, "n_campaigns": len(per["uniform"])}
        print_table(table, ho, agg, model, variant)
    return results


ORDER = ["random", "cold", "gp_bo_dft", "llm_axis_prior", "uniform_full", "uniform", "uniform_hybrid", "uniform_auto", "data_mtbo", "data_struct", "data_struct_auto", "tanimoto",
         "dft", "dft_rule", "dft_rule_hybrid", "llm_noaxis", "llm_noaxis_hybrid", "llm_full", "llm_struct", "llm", "llm_cal", "llm_cal_attr", "llm_hybrid", "llm_auto", "llm_x_data",
         "rule", "rule_hybrid", "oracle"]


def print_table(table, ho, agg, model, variant):
    print(f"\n### {table} | holdout={ho} | LLM={model} ({variant}) | n={agg['uniform']['steps']['n']} held-out campaigns, mean [95% CI over campaigns]")
    print("| method | steps to >=95% | d steps vs uniform | reached | best@3 | best@5 | best@10 | best@20 | prior top-1 | prior Spearman |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for m in ORDER:
        if m not in agg:
            continue
        a = agg[m]
        d = a.get("d_steps_vs_uniform")
        ds = f"{d['mean']:+.2f} [{d['lo']:+.1f}, {d['hi']:+.1f}]" if d else "–"
        pt = f"{a['prior_top1']['mean']:.3f}" if "prior_top1" in a else "–"
        ps = f"{a['prior_spearman']['mean']:.2f}" if "prior_spearman" in a else "–"
        print(f"| {m} | {a['steps']['mean']:.2f} [{a['steps']['lo']:.1f}, {a['steps']['hi']:.1f}] | {ds} | {a['reached']['mean']:.2f} | "
              f"{a['best3']['mean']:.3f} | {a['best5']['mean']:.3f} | {a['best10']['mean']:.3f} | {a['best20']['mean']:.3f} | {pt} | {ps} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--variant", default="named")
    ap.add_argument("--tables", nargs="+", default=["SUZUKI", "BH"])
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--gp", action="store_true")
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    out = {}
    for tb in args.tables:
        cs = H.suzuki_campaigns() if tb == "SUZUKI" else H.bh_campaigns()
        hos = ["loco", "lg", "nu"] if tb == "SUZUKI" else ["loco", "hal", "arene"]
        out[tb] = evaluate_table(tb, cs, args.model, args.variant, hos, args.seeds, args.gp)
    fp = OUT / f"cast_eval__{args.model}__{args.variant}{args.tag}.json"
    fp.write_text(json.dumps(out, indent=1))
    print(f"\nwrote {fp}")


if __name__ == "__main__":
    main()
