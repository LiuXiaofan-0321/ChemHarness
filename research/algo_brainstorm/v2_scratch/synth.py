"""Synthetic planted-structure pilot (T1-like design): 12 tasks = 4 x 3 crossed attributes A, B (+ nuisance N),
grid 11 x 7 x 4. Planted per-term task covariances: f1 additive in A and B, f2/f3 routed by B, interactions mostly
private; logistic link to bounded 'yields' with task-specific offsets. Compares the spec hypothesis class with the
v2 class and three acquisitions on the same worlds (paired). No real-table targets are used."""
import sys, json, itertools, time
import numpy as np
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
import seq_eval as SE
from chemharness import arcgp as A

SHAPE = (11, 7, 4)
SHARE = {"f1": .39, "f2": .04, "f3": .23, "f1 x f2": .05, "f1 x f3": .16, "f2 x f3": .04, "f1 x f2 x f3": .09}
PLANT = {"f1": {"0": .1, "a:A": .5, "a:B": .3, "I": .1}, "f2": {"0": .1, "a:B": .7, "I": .2},
         "f3": {"0": .2, "a:B": .6, "I": .2}}
INTER = {"0": .3, "I": .7}

class Camp:
    def __init__(self, name, attrs, y):
        self.name, self.attrs, self.y = name, attrs, y
    @property
    def rel(self):
        m = self.y.max(); return self.y / m if m > 0 else np.zeros_like(self.y)

def world(seed, plant=PLANT):
    rng = np.random.default_rng(seed)
    basis = A.AnovaBasis(SHAPE, ["f1", "f2", "f3"])
    a = np.repeat(np.arange(4), 3); b = np.tile(np.arange(3), 4); n = rng.integers(0, 2, 12)
    G = {"0": np.ones((12, 12)), "a:A": A.attribute_kernel(a), "a:B": A.attribute_kernel(b), "a:N": A.attribute_kernel(n),
         "I": np.eye(12)}
    Ta, Tb = .5 + .5 * G["a:A"], .5 + .5 * G["a:B"]
    G["s"] = .5 * (Ta + Tb)
    F = np.zeros((12, basis.N))
    for t in basis.terms:
        pi = plant.get(t.name, INTER)
        K = sum(p * G[k] for k, p in pi.items()) * SHARE[t.name] * basis.N / t.d
        Bc = np.linalg.cholesky(K + 1e-9 * np.eye(12)) @ rng.standard_normal((12, t.d))
        F += Bc @ basis.phi(t).T
    F /= F.std(1, keepdims=True)
    mu = rng.normal(-0.3, 0.8, 12)
    Y = 100 / (1 + np.exp(-(mu[:, None] + 1.6 * F))) + rng.normal(0, 1.0, F.shape)
    Y = np.clip(Y, 0, None)
    names = ["0", "a:A", "a:B", "a:N", "s", "I"]
    cs = [Camp(f"w{seed}_c{i}", {"A": str(a[i]), "B": str(b[i]), "N": str(n[i])}, Y[i]) for i in range(12)]
    codes = np.array(list(itertools.product(*[range(L_) for L_ in SHAPE])))
    return {"cs": cs, "basis": basis, "Y": Y, "idx": [np.arange(basis.N)] * 12, "const": np.array([y.std() < 1e-9 for y in Y]),
            "DX": A.Dictionary(names, np.stack([G[k] for k in names]), {}), "codes": codes, "shape": SHAPE,
            "factors": ["f1", "f2", "f3"]}

CONFIGS = {
    "spec class, NOP": dict(),
    "v2 class, NOP": dict(hset="subsets+sim", prior="size"),
    "v2 class, greedy": dict(hset="subsets+sim", prior="size", acq="greedy"),
    "v2 class, EI": dict(hset="subsets+sim", prior="size", acq="ei"),
    "oracle structure, NOP": dict(hset={"f1": ["a:A", "a:B"], "f2": ["a:B"], "f3": ["a:B"]}),
    "hard single-attribute routing (A,B,B) + ridge": dict(updater="ridge", mean_override="heuristic", obs="rel",
                                                       heur_route={"f1": "A", "f2": "B", "f3": "B"}),
}

def job(args):
    seed, ti, nm = args
    tb = f"SYN{seed}"
    if tb not in L._EXT:
        L._EXT[tb] = world(seed)
    SE.BUDGET[tb] = 20; SE.SEEDS[tb] = 1
    r = L.run_target(tb, ti, dict(CONFIGS[nm]))
    return (nm, seed, ti, r["steps"], r["prior_walk"], r["first_rel"])

if __name__ == "__main__":
    import multiprocessing as mp
    W = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    jobs = [(s, ti, nm) for nm in CONFIGS for s in range(1000, 1000 + W) for ti in range(12)]
    t0 = time.time()
    with mp.get_context("fork").Pool(6) as p:
        res = p.map(job, jobs, chunksize=4)
    json.dump(res, open("synth.json", "w"))
    import collections
    by = collections.defaultdict(dict)
    for nm, s, ti, st, wk, fr in res:
        by[nm][(s, ti)] = (st, wk, fr)
    keys = sorted(by["v2 class, NOP"])
    rng = np.random.default_rng(0)
    def ci(x):
        idx = rng.integers(0, W, (4000, W)); ws = np.array(x).reshape(W, 12).mean(1); m = ws[idx].mean(1)
        return np.percentile(m, [2.5, 97.5])
    ref = np.array([by["v2 class, NOP"][k][0] for k in keys])
    for nm in CONFIGS:
        st = np.array([by[nm][k][0] for k in keys]); wk = np.array([by[nm][k][1] for k in keys])
        lo, hi = ci(st - ref)
        print(f"{nm:46s} steps {st.mean():5.2f} walk {wk.mean():5.2f} first {np.mean([by[nm][k][2] for k in keys]):.2f} | minus v2/NOP {np.mean(st-ref):+.2f} [{lo:+.2f},{hi:+.2f}] (world bootstrap)")
    print(f"{time.time()-t0:.0f}s, {W} worlds x 12 targets")
