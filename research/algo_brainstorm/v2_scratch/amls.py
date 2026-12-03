"""LOSO argmax log score (AMLS): log P(argmax_x f_j(x) in A_j) under the zero-shot joint predictive, A_j = held-out
task's near-optimal set (rel >= 0.95). Proper log score for the categorical 'which cells are near-optimal' event.
Models: v2 class main-only, full, and per-term transfer of each interaction term alone; spec class main/full."""
import sys, json
import numpy as np
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L, csl
from chemharness import arcgp as A
NS = 4000; ST2 = 0.05
def run(tb):
    d = L.ext_data(tb); basis = d["basis"]; cs = d["cs"]
    Call = [i for i in range(len(cs)) if not d["const"][i]]
    rng = np.random.default_rng(11); out = {}
    for j in Call:
        src = [i for i in Call if i != j]
        Ys, _, _ = A.prepare_sources(d["Y"][src], basis); Dt = d["DX"].restrict(src, j); C = len(src)
        rel = d["Y"][j] / np.nanmax(d["Y"][j]); obs = ~np.isnan(rel); Aset = (rel >= 0.95) & obs
        eps = rng.standard_normal((NS, basis.N)); eps2 = rng.standard_normal((NS, basis.N))
        Pe = {t.name: basis.project(eps, t) for t in basis.terms}
        for hs in ("spec", "subsets+sim"):
            comp = {}
            for term in basis.terms:
                PYs = basis.project(Ys, term); W = PYs @ PYs.T
                H = L.make_hyps(term, Dt, hs)
                lp = np.full(len(H), -np.log(len(H))) if hs == "spec" else csl.lpriors(H)
                f = A.term_fit(term, H, W, Dt, C, lp); p = np.exp(f.log_post); wb = p @ f.w_bar
                v = p @ f.v_bar + p @ (((f.w_bar - wb) @ PYs) ** 2).sum(1) / term.d
                comp[term.name] = (wb @ PYs, v, term.kind, np.trace(W) / max(C * term.d - 2, 1))
            inter = [tn for tn, c in comp.items() if c[2] != "main"]
            sets = {"main": set(), "full": set(inter)}
            if hs == "subsets+sim":
                sets.update({f"only:{tn}": {tn} for tn in inter})
            for nm, tr in sets.items():
                m = np.zeros(basis.N); S = np.sqrt(ST2) * eps2
                for tn, (mu, v, kind, vp) in comp.items():
                    if kind == "main" or tn in tr: m = m + mu; S = S + np.sqrt(v) * Pe[tn]
                    else: S = S + np.sqrt(vp) * Pe[tn]
                F = m[None] + S; F[:, ~obs] = -np.inf
                am = F.argmax(1); pr = (Aset[am].sum() + 0.5) / (NS + 1)
                out.setdefault(f"{hs}|{nm}", []).append(float(np.log(pr)))
    return out
if __name__ == "__main__":
    import multiprocessing as mp
    tabs = ["SUZUKI", "BH", "AMIDE", "DEOXYF"]
    with mp.get_context("fork").Pool(4) as p:
        res = dict(zip(tabs, p.map(run, tabs)))
    json.dump(res, open("amls.json", "w"))
    rng = np.random.default_rng(0)
    def ci(x):
        x = np.asarray(x); m = x[rng.integers(0, len(x), (4000, len(x)))].mean(1); return np.percentile(m, [2.5, 97.5])
    for tb, r in res.items():
        b = np.array(r["subsets+sim|main"]); line = f"{L.SHORT[tb]} v2 main AMLS {b.mean():.2f} |"
        for k in r:
            if k == "subsets+sim|main": continue
            dd = np.array(r[k]) - b; lo, hi = ci(dd); line += f" {k} {dd.mean():+.2f} [{lo:+.2f},{hi:+.2f}] sum {dd.sum():+.1f};"
        print(line, flush=True)
