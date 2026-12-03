"""Source-side test of the structural (LLM role-vote) prior on the v2 lattice: held-out-task LPD (main terms, summed)
with k random completed tasks, prior = size prior tilted toward supports containing the voted attribute
(inclusion tilt, trust rho), vs no tilt, vs votes moved to a wrong attribute. 40 random (sources, held-out) draws."""
import sys, json
import numpy as np
from scipy.special import logsumexp
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L, loso as LS, csl, run_loco as R
from chemharness import arcgp as A
RHOS = (0.25, 0.5, 0.75)

def tilt(H, votes, rho, attrs_all, wrong=False):
    lp = csl.lpriors(H)
    if not votes or rho == 0:
        return lp
    v = dict(votes)
    if wrong:   # move each attribute vote to the next attribute in the table's list (a wrong but plausible proposal)
        v = {("none" if a == "none" else attrs_all[(attrs_all.index(a) + 1) % len(attrs_all)]): n for a, n in v.items()}
    tot = sum(v.values()); q = []
    for h in H:
        sup = [x[2:] for x in h.support if x.startswith("a:")]
        s = sum(n for a, n in v.items() if a != "none" and a in sup) + (v.get("none", 0) if h.name == "pool" else 0)
        q.append(s / tot)
    q = np.array(q); ps = np.exp(lp); m = ps @ q
    if m <= 0: return lp
    p = ps * ((1 - rho) + rho * q / m)
    with np.errstate(divide="ignore"): return np.log(p / p.sum())

def run(tb):
    d = L.ext_data(tb); basis = d["basis"]; cs = d["cs"]
    votes = R.llm_votes(tb)["pooled"]; attrs_all = list(d["D"].names); attrs_all = [a[2:] for a in attrs_all if a.startswith("a:")]
    Call = [i for i in range(len(cs)) if not d["const"][i]]
    rng = np.random.default_rng(7); out = {}
    for k in (2, 3, 4, 6, 10):
        if k >= len(Call): continue
        for rep in range(40):
            pick = rng.choice(Call, k + 1, replace=False); j, src = int(pick[0]), [int(x) for x in pick[1:]]
            Ys, _, _ = A.prepare_sources(d["Y"][src], basis); yj, _, _ = A.prepare_sources(d["Y"][[j]], basis)
            Dt = d["DX"].restrict(src, j)
            tot = {}
            for term in basis.terms:
                if term.kind != "main": continue
                PYs = basis.project(Ys, term); pyj = basis.project(yj, term)[0]; W = PYs @ PYs.T
                H = L.make_hyps(term, Dt, "subsets+sim")
                res = [LS.hyp_lpd(h, Dt, W, k, term.d, PYs, pyj) for h in H]
                lev = np.array([r[0] for r in res]); lpd = np.array([r[1] for r in res])
                for nm, (rho, wrong) in {"none": (0, False), **{f"rho{r}": (r, False) for r in RHOS},
                                         **{f"wrong{r}": (r, True) for r in RHOS}}.items():
                    lp = tilt(H, votes.get(term.name), rho, attrs_all, wrong)
                    post = lp + lev - logsumexp(lp + lev)
                    tot[nm] = tot.get(nm, 0.0) + float(logsumexp(post + lpd))
            for nm, v in tot.items():
                out.setdefault(str(k), {}).setdefault(nm, []).append(v)
    return out

if __name__ == "__main__":
    import multiprocessing as mp
    tabs = list(L.SHORT)
    with mp.get_context("fork").Pool(5) as p:
        res = dict(zip(tabs, p.map(run, tabs)))
    json.dump(res, open("llmprior.json", "w"))
    rng = np.random.default_rng(0)
    for tb, r in res.items():
        for k, rr in r.items():
            base = np.array(rr["none"]); line = f"{L.SHORT[tb]} k={k:>2s}"
            for nm in [f"rho{x}" for x in RHOS] + [f"wrong{x}" for x in RHOS]:
                dd = np.array(rr[nm]) - base; m = dd[rng.integers(0, len(dd), (4000, len(dd)))].mean(1)
                line += f" | {nm} {dd.mean():+.2f} [{np.percentile(m,2.5):+.2f},{np.percentile(m,97.5):+.2f}]"
            print(line)
