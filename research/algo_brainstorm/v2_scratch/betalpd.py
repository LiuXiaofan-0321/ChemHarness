"""Conditional LOSO predictive log density (raw yields) of unobserved cells after n random observations, v2 class
main-only: default beta grid (9 pts, +-1.2, sd 0.5) vs wide grid (21 pts, +-2.5, sd 1). Also coverage of sigma_t."""
import sys, json
import numpy as np
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
from chemharness import arcgp as A
GRIDS = {"default": {}, "wide": dict(n_beta=21, beta_halfwidth=2.5, sigma_beta=1.0)}
def job(args):
    tb, ti = args
    d = L.ext_data(tb); t = d["cs"][ti]
    if t.y.std() < 1e-9: return None
    src = [i for i in range(len(d["cs"])) if i != ti and not d["const"][i]]
    Dt = d["DX"].restrict(src, ti); basis = d["basis"]
    Ys, sigma, _ = A.prepare_sources(d["Y"][src], basis)
    out = {}
    for g, over in GRIDS.items():
        cfg = A.ARCConfig(terms="main", **over)
        fits, PYs = L.fit_terms(basis, Ys, Dt, len(src), "spec", "subsets+sim", "size")
        tm = L.make_arc(basis, cfg, fits, PYs, sigma).target_model(d["idx"][ti])
        y = t.y; vals = []
        for n in (2, 4, 8):
            for r in range(3):
                O = np.random.default_rng([ti, n, r]).choice(len(y), n, replace=False)
                lp = A.predictive_logpdf(tm, tm.condition(O, y[O]), y)
                mask = np.ones(len(y), bool); mask[O] = False
                vals.append(float(lp[mask].mean()))
        out[g] = float(np.mean(vals))
        out[g + "_cover"] = bool(tm.beta.min() <= t.y.std() <= tm.beta.max())
    return out
if __name__ == "__main__":
    import multiprocessing as mp
    res = {}
    with mp.get_context("fork").Pool(8) as p:
        for tb in L.SHORT:
            n = len(L.ext_data(tb)["cs"])
            rows = [r for r in p.map(job, [(tb, i) for i in range(n)]) if r]
            dd = np.array([r["wide"] - r["default"] for r in rows])
            res[tb] = {"wide-default": float(dd.mean()), "cover_default": sum(r["default_cover"] for r in rows),
                       "cover_wide": sum(r["wide_cover"] for r in rows), "n": len(rows)}
            print(tb, res[tb], flush=True)
    json.dump(res, open("betalpd.json", "w"))
