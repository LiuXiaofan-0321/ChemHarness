"""LOSO zero-shot cell-wise scores on completed campaigns: full log score vs censored-likelihood score (CSL,
Diks, Panchenko & van Dijk 2011) on the upper region {y_std > r}. Models: main-only vs full (interaction terms
transferred), spec class vs v2 class (subsets+sim, size prior). Marginal Gaussian predictive per cell."""
import sys, json
import numpy as np
from scipy.special import logsumexp, log_ndtr
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
from chemharness import arcgp as A
RS = (-np.inf, 0.5, 1.0, 1.5, 2.0)
ST2 = 0.05

def lpriors(H):
    sz = np.array([L.size_of(h) for h in H]); lp = np.zeros(len(H))
    for s in np.unique(sz): lp[sz == s] = -np.log((sz == s).sum())
    return lp - np.log(len(np.unique(sz)))

def run(tb):
    d = L.ext_data(tb); basis = d["basis"]; cs = d["cs"]
    Call = [i for i in range(len(cs)) if not d["const"][i]]
    out = {}
    for j in Call:
        src = [i for i in Call if i != j]
        Ys, _, _ = A.prepare_sources(d["Y"][src], basis); yj, _, _ = A.prepare_sources(d["Y"][[j]], basis)
        yj = yj[0]; obs = ~np.isnan(d["Y"][j])
        Dt = d["DX"].restrict(src, j); C = len(src)
        comp = {}
        for hs in ("spec", "subsets+sim"):
            for term in basis.terms:
                PYs = basis.project(Ys, term); W = PYs @ PYs.T
                H = L.make_hyps(term, Dt, hs)
                lp = np.full(len(H), -np.log(len(H))) if hs == "spec" else lpriors(H)
                f = A.term_fit(term, H, W, Dt, C, lp)
                p = np.exp(f.log_post); wb = p @ f.w_bar
                v = p @ f.v_bar + p @ (((f.w_bar - wb) @ PYs) ** 2).sum(1) / term.d
                vp = np.trace(W) / max(C * term.d - 2, 1)
                comp[(hs, term.name)] = (wb @ PYs, v * term.d / basis.N, term.kind, vp * term.d / basis.N)
        for hs in ("spec", "subsets+sim"):
            for form in ("main", "full"):
                m = np.zeros(basis.N); s2 = np.full(basis.N, ST2)
                for term in basis.terms:
                    mu, var, kind, varp = comp[(hs, term.name)]
                    if form == "main" and kind != "main":
                        s2 += varp
                    else:
                        m += mu; s2 += var
                sd = np.sqrt(s2)
                z = (yj - m) / sd
                lpdf = -0.5 * (np.log(2 * np.pi) + np.log(s2) + z ** 2)
                for r in RS:
                    if np.isinf(r):
                        sc = lpdf[obs].sum()
                    else:
                        above = (yj > r) & obs
                        below = (~(yj > r)) & obs
                        sc = lpdf[above].sum() + log_ndtr((r - m[below]) / sd[below]).sum()
                    out.setdefault(f"{hs}|{form}|{r}", []).append(float(sc))
    return out

if __name__ == "__main__":
    import multiprocessing as mp
    tabs = ["SUZUKI", "BH", "AMIDE", "DEOXYF"]
    with mp.get_context("fork").Pool(4) as p:
        res = dict(zip(tabs, p.map(run, tabs)))
    json.dump(res, open("csl.json", "w"))
    rng = np.random.default_rng(0)
    def ci(x):
        x = np.asarray(x); m = x[rng.integers(0, len(x), (4000, len(x)))].mean(1); return np.percentile(m, [2.5, 97.5])
    for tb, r in res.items():
        for hs in ("spec", "subsets+sim"):
            line = f"{L.SHORT[tb]} {hs:12s} full-main:"
            for rr in RS:
                dd = np.array(r[f"{hs}|full|{rr}"]) - np.array(r[f"{hs}|main|{rr}"]); lo, hi = ci(dd)
                line += f" | r={rr}: {dd.mean():+.2f} [{lo:+.2f},{hi:+.2f}]"
            print(line)
        line = f"{L.SHORT[tb]} v2-spec (main):"
        for rr in RS:
            dd = np.array(r[f"subsets+sim|main|{rr}"]) - np.array(r[f"spec|main|{rr}"]); lo, hi = ci(dd)
            line += f" | r={rr}: {dd.mean():+.2f} [{lo:+.2f},{hi:+.2f}]"
        print(line, flush=True)
