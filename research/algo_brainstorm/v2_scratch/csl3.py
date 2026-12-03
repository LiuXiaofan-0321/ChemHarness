"""Per-interaction-term CSL gate (r = 1.645): transfer only term e's mean (others private) vs main-only; v2 class."""
import sys, json
import numpy as np
from scipy.special import log_ndtr
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L, csl
from chemharness import arcgp as A
R = 1.645
def run(tb):
    d = L.ext_data(tb); basis = d["basis"]; cs = d["cs"]
    Call = [i for i in range(len(cs)) if not d["const"][i]]
    out = {}
    for j in Call:
        src = [i for i in Call if i != j]
        Ys, _, _ = A.prepare_sources(d["Y"][src], basis); yj, _, _ = A.prepare_sources(d["Y"][[j]], basis)
        yj = yj[0]; obs = ~np.isnan(d["Y"][j]); Dt = d["DX"].restrict(src, j); C = len(src)
        comp = {}
        for term in basis.terms:
            PYs = basis.project(Ys, term); W = PYs @ PYs.T
            H = L.make_hyps(term, Dt, "subsets+sim"); f = A.term_fit(term, H, W, Dt, C, csl.lpriors(H))
            p = np.exp(f.log_post); wb = p @ f.w_bar
            v = p @ f.v_bar + p @ (((f.w_bar - wb) @ PYs) ** 2).sum(1) / term.d
            vp = np.trace(W) / max(C * term.d - 2, 1)
            comp[term.name] = (wb @ PYs, v * term.d / basis.N, term.kind, vp * term.d / basis.N)
        def score(transfer):
            m = np.zeros(basis.N); s2 = np.full(basis.N, csl.ST2)
            for tn, (mu, var, kind, varp) in comp.items():
                if kind == "main" or tn in transfer: m += mu; s2 += var
                else: s2 += varp
            sd = np.sqrt(s2); above = (yj > R) & obs; below = (~(yj > R)) & obs
            lp = -0.5 * (np.log(2 * np.pi) + np.log(s2) + ((yj - m) / sd) ** 2)
            return lp[above].sum() + log_ndtr((R - m[below]) / sd[below]).sum()
        base = score(set())
        for tn, c in comp.items():
            if c[2] != "main":
                out.setdefault(tn, []).append(float(score({tn}) - base))
    return out
if __name__ == "__main__":
    import multiprocessing as mp
    tabs = ["SUZUKI", "BH", "AMIDE", "DEOXYF"]
    with mp.get_context("fork").Pool(4) as p:
        res = dict(zip(tabs, p.map(run, tabs)))
    json.dump(res, open("csl3.json", "w"))
    for tb, r in res.items():
        print(L.SHORT[tb], " | ".join(f"{tn}: sum {np.sum(v):+.1f} -> w_transfer {1/(1+np.exp(-np.sum(v))):.2f}" for tn, v in r.items()))
