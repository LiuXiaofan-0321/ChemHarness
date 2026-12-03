"""Source-side criterion: leave-one-source-out (LOSO) zero-shot predictive log density per ANOVA term.

For every table and every completed campaign j (non-constant): fit Stage 1 on the other campaigns, predict
campaign j's standardised term coefficients b_{j,e} (d_e-dim) under the model's exact mixture over hypotheses and
simplex nodes (plug-in scale), and score log p(b_{j,e} | sources). No step metric, no acquisition.

Output: per (table, term, hypothesis or class) the mean LPD per held-out campaign (nats) and per-campaign values
(for paired campaign-bootstrap CIs), plus the Stage-1 evidence on all campaigns for comparison.
"""
from __future__ import annotations

import json
import sys

import numpy as np
from scipy.special import logsumexp

sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L  # noqa: E402
from chemharness import arcgp as A  # noqa: E402

LOG2PI = np.log(2 * np.pi)


def node_stats(h, Dt, W, C, d):
    """per node: log evidence (Jeffreys), kriging weights w (n, C), residual variance v (n,)."""
    if h.private:
        s2 = np.trace(W) / max(C * d - 2, 1)
        return np.array([-(C * d / 2) * np.log(max(np.trace(W), 1e-300))]), np.zeros((1, C)), np.array([s2])
    sel = [Dt.names.index(b) for b in h.support]
    G_SS = Dt.G[:, :C, :C][sel]
    G_St = Dt.G[:, :C, C][sel]
    T = np.einsum("nb,bij->nij", h.nodes, G_SS)
    k = h.nodes @ G_St
    L_ = np.linalg.cholesky(T)
    logdet = 2 * np.log(np.diagonal(L_, axis1=1, axis2=2)).sum(1)
    X = np.linalg.solve(T, np.concatenate([np.broadcast_to(W, (len(T), C, C)), k[:, :, None]], 2))
    Q = np.maximum(np.trace(X[:, :, :C], axis1=1, axis2=2), 1e-300)
    s2 = Q / max(C * d - 2, 1)
    ell = -(d / 2) * logdet - (C * d / 2) * np.log(Q)
    w = X[:, :, C]
    v = np.maximum(s2 * (1 - np.einsum("nc,nc->n", k, w)), 1e-9)
    return ell, w, v


def hyp_lpd(h, Dt, W, C, d, PYs, pyj):
    """log evidence of h on the sources and log predictive density of the held-out term under h (BMA over nodes)."""
    ell, w, v = node_stats(h, Dt, W, C, d)
    pred = w @ PYs                                                         # (n, N)
    r2 = ((pyj[None] - pred) ** 2).sum(1)
    lp = -(d / 2) * (LOG2PI + np.log(v)) - r2 / (2 * v)
    lev = logsumexp(ell) - np.log(len(ell))
    lpd = logsumexp(ell - logsumexp(ell) + lp)
    return lev, lpd


def run_table(tb, hsets=("spec", "add2", "subsets", "subsets+sim", "simcomp"), terms_kind=("main", "pair", "remainder"),
              no_pi0=False):
    d = L.ext_data(tb)
    cs, basis = d["cs"], d["basis"]
    C_all = [i for i in range(len(cs)) if not d["const"][i]]
    out = {}
    L.NO_PI0["on"] = no_pi0
    for j in C_all:
        src = [i for i in C_all if i != j]
        Ys, sigma, keep = A.prepare_sources(d["Y"][src], basis)
        yj, _, _ = A.prepare_sources(d["Y"][[j]], basis)
        Dt = d["DX"].restrict(src, j)
        C = len(src)
        for term in basis.terms:
            if term.kind not in terms_kind:
                continue
            PYs = basis.project(Ys, term)
            pyj = basis.project(yj, term)[0]
            W = PYs @ PYs.T
            # union of hypotheses across sets (by name), evaluated once
            hyps = {}
            members = {}
            for hs in hsets:
                H = L.make_hyps(term, Dt, hs)
                members[hs] = [h.name for h in H]
                for h in H:
                    hyps.setdefault(h.name, h)
            res = {nm: hyp_lpd(h, Dt, W, C, term.d, PYs, pyj) for nm, h in hyps.items()}
            rec = out.setdefault(term.name, {"kind": term.kind, "d": term.d, "hyp": {}, "class": {}})
            for nm, (lev, lpd) in res.items():
                rec["hyp"].setdefault(nm, []).append(lpd)
            for hs, names in members.items():
                for pr in ("uniform", "size"):
                    if pr == "size" and hs in ("spec",):
                        continue
                    H = [hyps[n] for n in names]
                    if pr == "uniform":
                        lp = np.full(len(H), -np.log(len(H)))
                    else:
                        sz = np.array([L.size_of(h) for h in H])
                        lp = np.zeros(len(H))
                        for s in np.unique(sz):
                            lp[sz == s] = -np.log((sz == s).sum())
                        lp -= np.log(len(np.unique(sz)))
                    lev = np.array([res[n][0] for n in names])
                    post = lp + lev - logsumexp(lp + lev)
                    lpd = logsumexp(post + np.array([res[n][1] for n in names]))
                    rec["class"].setdefault(f"{hs}/{pr}", []).append(float(lpd))
    L.NO_PI0["on"] = False
    return out


def boot_ci(x, rng, nb=4000):
    x = np.asarray(x)
    idx = rng.integers(0, len(x), (nb, len(x)))
    m = x[idx].mean(1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


if __name__ == "__main__":
    import multiprocessing as mp
    tabs = sys.argv[1:] or list(L.SHORT)
    with mp.get_context("fork").Pool(min(8, len(tabs))) as p:
        res = dict(zip(tabs, p.map(run_table, tabs)))
    json.dump(res, open("loso.json", "w"))
    rng = np.random.default_rng(0)
    for tb in tabs:
        print(f"=== {L.SHORT[tb]} {tb}")
        for tn, rec in res[tb].items():
            base = np.array(rec["hyp"]["private"])
            pool = np.array(rec["hyp"]["pool"])
            items = [(k, np.mean(v)) for k, v in rec["hyp"].items()]
            items.sort(key=lambda kv: -kv[1])
            cls = sorted(((k, np.mean(v)) for k, v in rec["class"].items()), key=lambda kv: -kv[1])
            print(f"  {tn:26s} d={rec['d']:3d} LPD vs pool (nats/campaign): top hyps "
                  + ", ".join(f"{k} {m - pool.mean():+.2f}" for k, m in items[:5])
                  + f" | private {base.mean() - pool.mean():+.2f} | classes "
                  + ", ".join(f"{k} {m - pool.mean():+.2f}" for k, m in cls))
