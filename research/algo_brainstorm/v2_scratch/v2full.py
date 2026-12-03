"""Development-set run of the frozen v2 recipe (diagnostic; no setting is changed after seeing it):
C1+C2 additive-support lattice with size prior; C3 per-interaction-term CSL gate (r = 1.645) computed by nested
leave-one-source-out on each target's sources only; C4 wide beta grid; C5 EI (synthetic winner)."""
import sys, json
import numpy as np
from scipy.special import log_ndtr
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L, csl
import seq_eval as SE, transfer_bo as TB
from chemharness import arcgp as A
R = 1.645

def gate_weights(d, src):
    basis = d["basis"]; Ys_all, _, _ = A.prepare_sources(d["Y"][src], basis)
    acc = {}
    for jj, j in enumerate(src):
        inner = [i for i in src if i != j]; Ys = np.delete(Ys_all, jj, 0); yj = Ys_all[jj]
        obs = ~np.isnan(d["Y"][j]); Dt = d["DX"].restrict(inner, j); C = len(inner)
        comp = {}
        for term in basis.terms:
            PYs = basis.project(Ys, term); W = PYs @ PYs.T
            H = L.make_hyps(term, Dt, "subsets+sim"); f = A.term_fit(term, H, W, Dt, C, csl.lpriors(H))
            p = np.exp(f.log_post); wb = p @ f.w_bar
            v = p @ f.v_bar + p @ (((f.w_bar - wb) @ PYs) ** 2).sum(1) / term.d
            comp[term.name] = (wb @ PYs, v * term.d / basis.N, term.kind, np.trace(W) / max(C * term.d - 2, 1) * term.d / basis.N)
        def score(tr):
            m = np.zeros(basis.N); s2 = np.full(basis.N, csl.ST2)
            for tn, (mu, var, kind, varp) in comp.items():
                if kind == "main" or tn in tr: m += mu; s2 += var
                else: s2 += varp
            sd = np.sqrt(s2); ab = (yj > R) & obs; be = (~(yj > R)) & obs
            lp = -0.5 * (np.log(2 * np.pi) + np.log(s2) + ((yj - m) / sd) ** 2)
            return lp[ab].sum() + log_ndtr((R - m[be]) / sd[be]).sum()
        b0 = score(set())
        for tn, c in comp.items():
            if c[2] != "main":
                acc[tn] = acc.get(tn, 0.0) + score({tn}) - b0
    return {tn: float(1 / (1 + np.exp(-s))) for tn, s in acc.items()}

def job(args):
    tb, ti = args
    d = L.ext_data(tb); cs, basis = d["cs"], d["basis"]; t = cs[ti]
    budget, seeds = SE.BUDGET[tb], SE.SEEDS[tb]
    src = [i for i in range(len(cs)) if i != ti and not d["const"][i]]
    wg = gate_weights(d, src) if basis.m >= 2 else {}
    Dt = d["DX"].restrict(src, ti)
    cfg = A.ARCConfig(terms="full", acquisition="ei", n_beta=21, beta_halfwidth=2.5, sigma_beta=1.0, cap=512, prune=1e-2)
    Ys, sigma, _ = A.prepare_sources(d["Y"][src], basis)
    fits, PYs = L.fit_terms(basis, Ys, Dt, len(src), "spec", "subsets+sim", "size", terms="full")
    for f in fits:
        if f.term.kind != "main":
            w = wg.get(f.term.name, 0.0); priv = np.array([h.private for h in f.hyps], float)
            p = w * np.exp(f.log_post) + (1 - w) * priv
            with np.errstate(divide="ignore"): f.log_post = np.log(p)
    tm = L.make_arc(basis, cfg, fits, PYs, sigma).target_model(d["idx"][ti])
    y, rel = t.y, t.rel; Na = len(y); st = []; cache = {}
    pm = tm.prior_mean(); o0 = np.argsort(-pm, kind="stable"); hit = np.where(rel[o0] >= .95)[0]
    walk = int(hit[0] + 1) if len(hit) and hit[0] < budget else budget + 1
    for s in range(seeds):
        order = np.random.default_rng(s).permutation(Na); meas = []
        for _ in range(min(budget, Na)):
            k = tuple(meas)
            if k not in cache: cache[k] = A.acquire(tm, meas, y[meas], "ei")
            meas.append(TB.pick(cache[k], meas, order))
        st.append(SE.steps(rel[meas], budget))
    return {"target": t.name, "steps": float(np.mean(st)), "walk": walk, "gate": wg}

if __name__ == "__main__":
    import multiprocessing as mp
    out = {}
    with mp.get_context("fork").Pool(4) as p:
        for tb in L.SHORT:
            rows = p.map(job, [(tb, i) for i in range(len(L.ext_data(tb)["cs"]))], chunksize=1)
            v = np.array([r["steps"] for r in rows]); out[tb] = rows
            g = {}
            for r in rows:
                for k, w in r["gate"].items(): g.setdefault(k, []).append(w)
            print(f"{L.SHORT[tb]} v2 frozen: steps {v.mean():.2f} walk {np.mean([r['walk'] for r in rows]):.2f} per {[round(x,1) for x in v]} gate " +
                  ", ".join(f"{k} {np.mean(w):.2f}" for k, w in g.items()), flush=True)
            json.dump(out, open("v2full.json", "w"))
