"""Headroom analysis (no LLM): how much does *axis-wise, chemistry-ruled* transfer across campaigns
beat uniform transfer, and how far is it from an oracle, on Suzuki (Perera) and BH (Ahneman)?

For a held-out campaign t with sources S (all other campaigns of the same table):
  additive profile of source s:  m_s^a(v) = mean rel yield of s at axis a = level v (centred)
  prior for t:                   p(x) = sum_a sum_s w^a_s m_s^a(x_a)          (axis-wise weights)
  full-condition prior:          q(x) = sum_s w_s rel_s(x)                    (identity transfer)
Weight schemes: uniform, chemistry rules (e.g. ligand weights from same-leaving-group sources,
base/solvent weights from same-boron-species sources), oracle (NNLS on t's own data: upper bound).
Metrics per campaign: Spearman(prior, rel), top-1 relative utility, budgeted greedy search with an
online ridge correction (one-hot features, alpha=10) -> steps to >=95% of max, best@k.
Usage: .venv/bin/python -I scripts/brainstorm_B/headroom.py
"""
from __future__ import annotations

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

OUT = H.ROOT / "runs" / "results" / "brainstorm_B"
BUDGET, HIT, ALPHA, N_SEEDS = 20, 0.95, 10.0, 10


def axis_profile(c: H.Campaign) -> dict:
    """axis -> {level: centred mean rel}."""
    mu = c.rel.mean()
    prof = {}
    for i, a in enumerate(c.axes):
        d = defaultdict(list)
        for x, r in zip(c.cands, c.rel):
            d[x[i]].append(r)
        prof[a] = {v: float(np.mean(r) - mu) for v, r in d.items()}
    return prof


def additive_prior(t: H.Campaign, sources: list, w_axis: dict) -> np.ndarray:
    """w_axis: axis -> np.array of weights over sources (sum 1)."""
    profs = [axis_profile(s) for s in sources]
    p = np.zeros(t.n)
    for i, a in enumerate(t.axes):
        w = w_axis[a]
        for j, x in enumerate(t.cands):
            p[j] += sum(w[k] * profs[k][a].get(x[i], 0.0) for k in range(len(sources)))
    return p


def full_prior(t: H.Campaign, sources: list, w: np.ndarray) -> np.ndarray:
    idx = {x: j for j, x in enumerate(t.cands)}
    p = np.zeros(t.n)
    for k, s in enumerate(sources):
        for x, r in zip(s.cands, s.rel):
            j = idx.get(x)
            if j is not None:
                p[j] += w[k] * r
    return p


def uniform(n):
    return np.ones(n) / n


def mask_weights(flags: list[bool]) -> np.ndarray:
    f = np.array(flags, float)
    return f / f.sum() if f.sum() > 0 else uniform(len(f))


def oracle_axis_weights(t, sources):
    """NNLS fit of t's own axis profile on the sources' profiles (cheating upper bound)."""
    pt = axis_profile(t)
    profs = [axis_profile(s) for s in sources]
    W = {}
    for a in t.axes:
        lv = sorted(pt[a])
        A = np.array([[profs[k][a].get(v, 0.0) for k in range(len(sources))] for v in lv])
        b = np.array([pt[a][v] for v in lv])
        w, _ = nnls(A, b)
        W[a] = w / w.sum() if w.sum() > 0 else uniform(len(sources))
    return W


def oracle_full_weights(t, sources):
    idx = {x: j for j, x in enumerate(t.cands)}
    A = np.zeros((t.n, len(sources)))
    for k, s in enumerate(sources):
        for x, r in zip(s.cands, s.rel):
            j = idx.get(x)
            if j is not None:
                A[j, k] = r
    w, _ = nnls(A, t.rel)
    return w / w.sum() if w.sum() > 0 else uniform(len(sources))


def campaign_ridge_pred(Phi, p, y, picked, alpha):
    X = np.hstack([Phi, p[:, None], np.ones((len(p), 1))])
    Xo, eo = X[picked], (y - p)[picked]
    Xc, ec = Xo - Xo.mean(0), eo - eo.mean()
    K = Xc @ Xc.T
    a = np.linalg.solve(K + alpha * np.eye(len(picked)), ec)
    return X @ (Xc.T @ a)


def search(y, p, Phi, seed, adaptive=True, budget=BUDGET, alpha=ALPHA):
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
    tr = y[picked]
    best = np.maximum.accumulate(tr)
    hit = np.where(tr >= HIT)[0]
    return {"steps": int(hit[0] + 1) if len(hit) else budget + 1, "reached": float(len(hit) > 0),
            "best1": float(best[0]), "best5": float(best[4]), "best10": float(best[9]), "best20": float(best[-1])}


def top1(p, y, seed=0):
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(20):
        sec = rng.permutation(len(y))
        order = np.lexsort((sec, -np.round(p, 12)))
        vals.append(y[order[0]])
    return float(np.mean(vals))


def boot(vals, n=4000, seed=0):
    v = np.asarray(vals, float)
    rng = np.random.default_rng(seed)
    bs = v[rng.integers(0, len(v), (n, len(v)))].mean(1)
    return {"mean": float(v.mean()), "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)), "n": len(v)}


def schemes_suzuki(t, sources):
    lg = [s.context["leaving_group"] == t.context["leaving_group"] for s in sources]
    nu = [s.context["boron_species"] == t.context["boron_species"] for s in sources]
    n = len(sources)
    S = {
        "uniform": {a: uniform(n) for a in t.axes},
        "rule:L<-sameLG, B/S<-sameNu": {"ligand": mask_weights(lg), "base": mask_weights(nu), "solvent": mask_weights(nu)},
        "rule:all<-sameLG": {a: mask_weights(lg) for a in t.axes},
        "rule:all<-sameNu": {a: mask_weights(nu) for a in t.axes},
        "rule:L<-sameLG, B/S<-uniform": {"ligand": mask_weights(lg), "base": uniform(n), "solvent": uniform(n)},
        "oracle_axis": oracle_axis_weights(t, sources),
    }
    F = {"uniform": uniform(n), "sameLG": mask_weights(lg), "sameNu": mask_weights(nu),
         "sameLG&Nu-or-either": mask_weights([a or b for a, b in zip(lg, nu)]),
         "oracle_full": oracle_full_weights(t, sources)}
    return S, F


def schemes_bh(t, sources):
    hal = [s.context["halogen"] == t.context["halogen"] for s in sources]
    ar = [s.context["arene"] == t.context["arene"] for s in sources]
    n = len(sources)
    S = {
        "uniform": {a: uniform(n) for a in t.axes},
        "rule:L/B<-sameHal, A<-uniform": {"ligand": mask_weights(hal), "base": mask_weights(hal), "additive": uniform(n)},
        "rule:all<-sameHal": {a: mask_weights(hal) for a in t.axes},
        "rule:all<-sameArene": {a: mask_weights(ar) for a in t.axes},
        "rule:L/B<-sameArene, A<-uniform": {"ligand": mask_weights(ar), "base": mask_weights(ar), "additive": uniform(n)},
        "oracle_axis": oracle_axis_weights(t, sources),
    }
    F = {"uniform": uniform(n), "sameHal": mask_weights(hal), "sameArene": mask_weights(ar),
         "oracle_full": oracle_full_weights(t, sources)}
    return S, F


def run_table(name, cs, scheme_fn, holdout="loco"):
    res = defaultdict(lambda: defaultdict(list))
    per = {}
    for t in cs:
        if holdout == "loco":
            sources = [s for s in cs if s.id != t.id]
        elif holdout == "lg":   # Suzuki: hold out the whole leaving group
            sources = [s for s in cs if s.context["leaving_group"] != t.context["leaving_group"]]
        elif holdout == "nu":
            sources = [s for s in cs if s.context["boron_species"] != t.context["boron_species"]]
        elif holdout == "hal":  # BH: hold out the whole halogen
            sources = [s for s in cs if s.context["halogen"] != t.context["halogen"]]
        elif holdout == "arene":
            sources = [s for s in cs if s.context["arene"] != t.context["arene"]]
        S, F = scheme_fn(t, sources)
        Phi, _ = H.onehot(t)
        priors = {f"add|{k}": additive_prior(t, sources, w) for k, w in S.items()}
        priors.update({f"full|{k}": full_prior(t, sources, w) for k, w in F.items()})
        priors["none|cold"] = np.zeros(t.n)
        for k, p in priors.items():
            res[k]["spearman"].append(float(spearmanr(p, t.rel).statistic) if p.std() > 0 else 0.0)
            res[k]["top1"].append(top1(p, t.rel))
            sr = [search(t.rel, p, Phi, seed) for seed in range(N_SEEDS)]
            for m in sr[0]:
                res[k][m].append(float(np.mean([r[m] for r in sr])))
            per[f"{t.id}|{k}"] = {"spearman": res[k]["spearman"][-1], "top1": res[k]["top1"][-1],
                                  "steps": res[k]["steps"][-1], "best5": res[k]["best5"][-1]}
    rows = []
    print(f"\n### {name} ({holdout}; {len(cs)} held-out campaigns; mean over campaigns, 95% CI over campaigns)")
    print("| prior | Spearman | top-1 rel. util. | steps to >=95% (20 picks) | reached | best@5 | best@10 | best@20 |")
    print("|---|---|---|---|---|---|---|---|")
    for k, d in res.items():
        b = {m: boot(v) for m, v in d.items()}
        rows.append({"prior": k, **{m: b[m] for m in b}})
        print(f"| {k} | {b['spearman']['mean']:.3f} | {b['top1']['mean']:.3f} [{b['top1']['lo']:.2f}, {b['top1']['hi']:.2f}] | "
              f"{b['steps']['mean']:.2f} [{b['steps']['lo']:.1f}, {b['steps']['hi']:.1f}] | {b['reached']['mean']:.2f} | "
              f"{b['best5']['mean']:.3f} | {b['best10']['mean']:.3f} | {b['best20']['mean']:.3f} |")
    return rows, per


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    out = {}
    suz = H.suzuki_campaigns()
    bh = H.bh_campaigns()
    for ho in ("loco", "lg", "nu"):
        out[f"SUZUKI|{ho}"] = run_table("SUZUKI", suz, schemes_suzuki, ho)
    for ho in ("loco", "hal", "arene"):
        out[f"BH|{ho}"] = run_table("BH", bh, schemes_bh, ho)
    (OUT / "headroom.json").write_text(json.dumps(out, indent=1))
    print(f"\nwrote {OUT/'headroom.json'}")


if __name__ == "__main__":
    main()
