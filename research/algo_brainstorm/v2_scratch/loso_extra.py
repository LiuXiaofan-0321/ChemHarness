"""LOSO zero-shot LPD, main terms only: (a) v2 class with vs without the universal kernel in named supports;
(b) conjunction (Hadamard) kernels under strong heredity where identifiable; (c) calibration z^2 = ||r||^2/(d v)."""
import sys, json, itertools
import numpy as np
from scipy.special import logsumexp
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
import loso as LS
from chemharness import arcgp as A

def class_lpd(H, Dt, W, C, d, PYs, pyj, prior="size"):
    res = [LS.hyp_lpd(h, Dt, W, C, d, PYs, pyj) for h in H]
    sz = np.array([L.size_of(h) for h in H]); lp = np.zeros(len(H))
    for s in np.unique(sz): lp[sz == s] = -np.log((sz == s).sum())
    lev = np.array([r[0] for r in res]); post = lp + lev - logsumexp(lp + lev)
    return float(logsumexp(post + np.array([r[1] for r in res]))), res

def conj_dict(Dt, C):
    """add Hadamard products of attribute kernels whose source block is not I, 11', or a duplicate."""
    names, mats = list(Dt.names), list(Dt.G)
    attrs = [n for n in Dt.names if n.startswith("a:")]
    for a, b in itertools.combinations(attrs, 2):
        G = Dt[a] * Dt[b]
        blk = G[:C, :C]
        if np.allclose(blk, np.eye(C)) or np.allclose(blk, 1) or any(np.allclose(blk, M[:C, :C]) for M in mats):
            continue
        names.insert(-1, f"c:{a[2:]}&{b[2:]}"); mats.insert(-1, G)
    return A.Dictionary(names, np.stack(mats), {})

def run(tb):
    d = L.ext_data(tb); basis = d["basis"]; cs = d["cs"]
    Call = [i for i in range(len(cs)) if not d["const"][i]]
    out = {}
    for j in Call:
        src = [i for i in Call if i != j]
        Ys, _, _ = A.prepare_sources(d["Y"][src], basis); yj, _, _ = A.prepare_sources(d["Y"][[j]], basis)
        Dt = d["DX"].restrict(src, j); C = len(src)
        Dc = conj_dict(Dt, C)
        conj_names = [n for n in Dc.names if n.startswith("c:")]
        for term in basis.terms:
            if term.kind != "main": continue
            PYs = basis.project(Ys, term); pyj = basis.project(yj, term)[0]; W = PYs @ PYs.T
            rec = out.setdefault(term.name, {"conj": conj_names})
            L.NO_PI0["on"] = False
            H = L.make_hyps(term, Dt, "subsets+sim")
            l1, res = class_lpd(H, Dt, W, C, term.d, PYs, pyj)
            Hs = L.make_hyps(term, Dt, "spec")
            l0, _ = class_lpd(Hs, Dt, W, C, term.d, PYs, pyj, prior="size")
            L.NO_PI0["on"] = True
            Hn = L.make_hyps(term, Dt, "subsets+sim")
            l2, _ = class_lpd(Hn, Dt, W, C, term.d, PYs, pyj)
            L.NO_PI0["on"] = False
            # heredity: for every pair (a,b) with identifiable a&b, add support {0,a,b,a&b,I}
            Hc = list(H)
            for cn in conj_names:
                a, b = cn[2:].split("&")
                Hc.append(A.Hypothesis(f"route:{a}+{b}+{a}&{b}", ("0", "a:" + a, "a:" + b, cn, "I"), L.simplex(3)))
            l3, resc = class_lpd(Hc, Dc, W, C, term.d, PYs, pyj)
            # calibration of the v2-class collapsed predictive: z2 = ||r||^2 / (d v)
            f = A.term_fit(term, H, W, Dt, C, np.zeros(len(H)))
            wb = np.exp(f.log_post) @ f.w_bar
            vb = np.exp(f.log_post) @ f.v_bar + np.exp(f.log_post) @ (((f.w_bar - wb) @ PYs) ** 2).sum(1) / term.d
            z2 = float(((pyj - wb @ PYs) ** 2).sum() / (term.d * vb))
            for k, v in (("spec", l0), ("v2", l1), ("v2_nopi0", l2), ("v2_conj", l3), ("z2", z2)):
                rec.setdefault(k, []).append(v)
    return out

if __name__ == "__main__":
    import multiprocessing as mp
    tabs = ["SUZUKI", "BH", "AMIDE", "DEOXYF", "ARYL"]
    with mp.get_context("fork").Pool(4) as p:
        res = dict(zip(tabs, p.map(run, tabs)))
    json.dump(res, open("loso_extra.json", "w"))
    rng = np.random.default_rng(0)
    def ci(x):
        x = np.asarray(x); m = x[rng.integers(0, len(x), (4000, len(x)))].mean(1); return np.percentile(m, [2.5, 97.5])
    for tb, r in res.items():
        for tn, rec in r.items():
            s = np.array(rec["spec"])
            line = f"{L.SHORT[tb]} {tn:10s}"
            for k in ("v2", "v2_nopi0", "v2_conj"):
                dd = np.array(rec[k]) - (s if k == "v2" else np.array(rec["v2"]))
                lo, hi = ci(dd); line += f" | {k} - {'spec' if k=='v2' else 'v2'} {dd.mean():+.3f} [{lo:+.3f},{hi:+.3f}]"
            line += f" | z2 median {np.median(rec['z2']):.2f} mean {np.mean(rec['z2']):.2f} | conj {rec['conj']}"
            print(line, flush=True)
