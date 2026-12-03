"""Tests for chemharness/seamgp.py (SEAM-GP): gradients, the parameter corners of spec §2.6, the stored-result corner
equivalences (ARC-GP v3, v3_evidence and shared_support against runs/results/arcgp/{dev_v3,ablation_shared_dev}.json;
the contextual GP against runs/results/arcgp/contextual.json), the Gibbs limits, the fixed-theta LOSO arithmetic and
the zero-source StructurePlan."""
import json
import math
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import approx_fprime
from scipy.special import logsumexp

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts" / "seamgp", ROOT / "scripts" / "mech_role", ROOT / "scripts" / "arcgp"):
    sys.path.insert(0, str(p))

from chemharness import arcgp as A  # noqa: E402
from chemharness import seamgp as SG  # noqa: E402

RES = ROOT / "runs" / "results" / "arcgp"
warnings.simplefilter("ignore", RuntimeWarning)


def world(seed=0, C=12, shape=(5, 4, 2)):
    rng = np.random.default_rng(seed)
    B = A.AnovaBasis(shape)
    Y = 50 + 10 * rng.normal(size=(C + 1, B.N))
    attrs = {"a": list(np.arange(C + 1) % 3), "b": list((np.arange(C + 1) // 3) % 2)}
    X = rng.normal(size=(C + 1, 3))
    sim = np.exp(-((X[:, None] - X[None]) ** 2).sum(-1) / 6)
    pcs = rng.normal(size=(C + 1, 4))
    dist = SG.build_distances(attrs, sim, pcs).restrict(list(range(C)), C)
    D = A.build_dictionary(attrs, sim).restrict(list(range(C)), C)
    return B, Y, dist, D


# ------------------------------------------------------------------------------------------------ gradients
@pytest.mark.parametrize("r", [0, 1, 2])
def test_penalised_evidence_gradient(r):
    B, Y, dist, _ = world()
    C = 12
    Ys, _, _ = A.prepare_sources(Y[:C], B)
    t = B.terms[0]
    PY = B.project(Ys, t)
    tm = SG.TermModel(dist.D, t.d, PY @ PY.T, r, None, 0.1, n_src=C)
    pr = SG.TermPrior((1.3, 2.2, 0.9), np.full(dist.G, -1.0), 1.5)
    th = np.random.default_rng(r).normal(size=tm.p) * 0.5
    num = approx_fprime(th, lambda x: SG._J(tm, pr, x)[0], 1e-6)
    assert np.allclose(num, SG._J(tm, pr, th)[1], atol=1e-4, rtol=1e-4)


def test_share_prior_is_normalised():
    """The ALR-coordinate share prior integrates to 1 (Monte Carlo over a wide box, r = 0 by quadrature)."""
    xs = np.linspace(-30, 30, 20001)
    val = np.exp([SG.log_prior_a(np.array([x]), 0, (1.5, 2.0, 0.8))[0] for x in xs])
    assert abs(np.trapezoid(val, xs) - 1) < 1e-3


# ------------------------------------------------------------------------------------------------ parameter corners
def _alr(pi, pmin=0.1):
    s = np.array(pi, float)
    s[-1] -= pmin
    s = s / (1 - pmin)
    return np.log(np.maximum(s[:-1], 1e-300) / s[-1])


def test_pool_corner_reproduces_term_fit_nodes():
    B, Y, dist, D = world()
    C = 12
    Ys, _, _ = A.prepare_sources(Y[:C], B)
    t = B.terms[0]
    PY = B.project(Ys, t)
    W = PY @ PY.T
    H = [h for h in A.hypotheses_for(t, D) if h.name == "pool"][0]
    tm = SG.TermModel(dist.D, t.d, W, 0, None, 0.1, n_src=C)
    for node in H.nodes:
        if node[-1] <= 0.1 + 1e-9 or node[0] <= 0:              # floor / boundary nodes are limits of the ALR map
            continue
        T = node[0] * np.ones((C, C)) + node[1] * np.eye(C)
        L = np.linalg.cholesky(T)
        ell = -(t.d / 2) * 2 * np.log(np.diag(L)).sum() - (C * t.d / 2) * np.log(np.trace(np.linalg.solve(T, W)))
        assert np.isclose(tm.lik(_alr(node)), ell)


def test_route_and_additive_supports_are_limits():
    """w_a -> inf (other groups off) gives the attribute-match kernel exactly; r = 2 with one attribute per component is
    the lattice's additive support {a, b}."""
    B, Y, dist, D = world()
    C = 12
    ia, ib = dist.names.index("a:a"), dist.names.index("a:b")
    U = np.full((2, dist.G), -800.0)
    U[0, ia] = U[1, ib] = math.log(1e6)
    tm = SG.TermModel(dist.D, 3, np.eye(C), 2, None, 0.1, n_src=C)
    K = tm.comps(U, dist.D)
    assert np.array_equal(K[0], D["a:a"]) and np.array_equal(K[1], D["a:b"])
    node = np.array([0.2, 0.3, 0.2, 0.3])                    # (pi_0, pi_a, pi_b, pi_I)
    th = np.r_[_alr(node), U.ravel()]
    T = tm.T(th, full=True)
    ref = node[0] + node[1] * D["a:a"] + node[2] * D["a:b"] + node[3] * np.eye(C + 1)
    assert np.allclose(T, ref)


def test_frozen_similarity_reproduces_sim_support():
    B, Y, dist, D = world()
    C = 12
    Ys, _, _ = A.prepare_sources(Y[:C], B)
    t = B.terms[1]
    PY = B.project(Ys, t)
    W = PY @ PY.T
    Hs = [h for h in A.hypotheses_for(t, D) if h.name == "sim"][0]
    tm = SG.TermModel(np.zeros((0, C + 1, C + 1)), t.d, W, 0, D.G[[D.names.index("s")]], 0.1, n_src=C)
    f = A.term_fit(t, [Hs], W, D, C, np.zeros(1))
    inner = [nd for nd in Hs.nodes if nd[-1] > 0.1 + 1e-9 and nd[0] > 0]
    for nd in inner:                                            # interior nodes: identical node evidence
        T = nd[0] + nd[1] * D["s"][:C, :C] + nd[2] * np.eye(C)
        L = np.linalg.cholesky(T)
        ell = -(t.d / 2) * 2 * np.log(np.diag(L)).sum() - (C * t.d / 2) * np.log(np.trace(np.linalg.solve(T, W)))
        assert np.isclose(tm.lik(_alr(nd)), ell)
    assert np.isfinite(f.log_ev[0])


# ------------------------------------------------------------------------------------------------ fixed-theta LOSO
def test_loso_downdates_equal_brute_force():
    rng = np.random.default_rng(3)
    C, N = 9, 7
    M = rng.normal(size=(C, C))
    T = M @ M.T + C * np.eye(C)
    PY = rng.normal(size=(C, N))
    Ai = np.linalg.inv(T)[None]
    for j in range(C):
        keep = [i for i in range(C) if i != j]
        w = np.linalg.solve(T[np.ix_(keep, keep)], T[keep, j])
        assert np.allclose(SG._loo_means(Ai, PY)[0, j], w @ PY[keep])
        Ad = SG._downdate(Ai, j)
        assert np.allclose(Ad[0], np.linalg.inv(T[np.ix_(keep, keep)]))
        i = keep[2]
        k2 = [x for x in keep if x != i]
        w2 = np.linalg.solve(T[np.ix_(k2, k2)], T[k2, i])
        assert np.allclose(SG._loo_means(Ad, PY[keep])[0, keep.index(i)], w2 @ PY[k2])


# ------------------------------------------------------------------------------------------------ Gibbs limits
def test_gibbs_limits():
    rng = np.random.default_rng(0)
    lp, lz, loss = np.log(rng.dirichlet(np.ones(20))), rng.normal(size=20) * 3, rng.uniform(0, 5, 20)
    assert np.array_equal(SG.gibbs(lp, lz, loss, 0.0, 1.7), A.gibbs_weights(lp, loss, 1.7))      # lambda = 0: v3
    ev = lp + lz
    assert np.allclose(SG.gibbs(lp, lz, loss, 1.0, 0.0), ev - logsumexp(ev))                   # (1, 0): evidence
    mid = lp + 0.5 * lz - 2.0 * loss
    assert np.allclose(SG.gibbs(lp, lz, loss, 0.5, 2.0), mid - logsumexp(mid))


def test_lambda_default_kept_below_tolerance():
    cfg = SG.SeamConfig()
    assert cfg.default_lambda() == 0.0 and SG.preset("seam_evidence").default_lambda() == 1.0
    assert SG.preset("v3").default_lambda() == 0.0 and SG.preset("v3_evidence").default_lambda() == 1.0


def test_shapley_corners_are_presets():
    assert SG.shapley_config((1, 0, 0, 0)) == SG.SeamConfig(members="lattice", hierarchy=False, lam="fixed")
    v3 = SG.preset("v3")
    c = SG.shapley_config((1, 0, 0, 0))
    assert (c.weights, c.members, c.hierarchy, c.default_lambda()) == (v3.weights, v3.members, v3.hierarchy, 0.0)
    e = SG.shapley_config((0, 0, 0, 0))
    v3e = SG.preset("v3_evidence")
    assert (e.weights, e.members, e.hierarchy, e.default_lambda()) == (v3e.weights, v3e.members, v3e.hierarchy, 1.0)


# ------------------------------------------------------------------------------------------------ stored-result corners
def _target(tb, ti):
    import run_loco as R
    import seq_eval as SE
    d = R.table_data(tb)
    src = [i for i in range(len(d["cs"])) if i != ti and not d["const"][i]]
    return d, src, d["D"].restrict(src, ti), SE.BUDGET[tb], SE.SEEDS[tb], SE.steps


def _lattice_corner(tb, ti, name):
    import pipeline as PL
    d, src, Dt, budget, seeds, steps = _target(tb, ti)
    basis = d["basis"]
    Y = d["Y"][src]
    cfg = SG.preset(name)
    arc_cfg = A.preset("shared_support" if cfg.main_share == "support" else "v3")
    held = SG.nested_loso_np(Y, basis, Dt, A.preset("v2"))
    fit = SG.lattice_fit(basis, Y, Dt, None, arc_cfg)
    ms = SG.lattice_members(fit, held, budget + 1)
    loss = SG.member_losses(ms.held, ms.main, ms.rows, ms.Mtau(), ms.near, ms.obs, budget + 1, ms.S)
    arc = A.ARCGP(basis, arc_cfg).fit(Y, Dt, walk_cap=budget + 1, held=held)
    assert np.array_equal(arc.decision["loss"], loss)
    lw, _ = SG.weights_for(ms, loss, cfg, cfg.default_lambda())
    plan = SG.plan_from(ms, lw, cfg.cap)
    src_obj = SG.StageTwoSource(basis, A.preset("v3"), fit.PY, fit.sigma)
    tm = A.TargetModel(src_obj, d["idx"][ti], plan=plan)
    t = d["cs"][ti]
    st, _, _ = PL.run_campaigns(tm, A.preset("v3"), t.y, t.rel, budget, seeds, steps)
    return t.name, st


@pytest.mark.parametrize("tb,ti", [("SUZUKI", 0), ("SUZUKI", 5), ("DEOXYF", 3)])
def test_v3_corner_reproduces_stored_dev_rows(tb, ti):
    name, st = _lattice_corner(tb, ti, "v3")
    rows = {r["target"]: r for r in json.loads((RES / "dev_v3.json").read_text())["raw"][tb]["arc"]}
    assert st == rows[name]["res"]["v3"]["per_seed"]


@pytest.mark.parametrize("tb,ti,arm", [("SUZUKI", 1, "v3_evidence"), ("DEOXYF", 2, "v3_evidence"),
                                       ("SUZUKI", 2, "shared_support"), ("BH", 0, "shared_support")])
def test_evidence_and_shared_support_corners_reproduce_stored_rows(tb, ti, arm):
    name, st = _lattice_corner(tb, ti, arm)
    rows = {r["target"]: r for r in json.loads((RES / "ablation_shared_dev.json").read_text())["rows"][tb]}
    assert st == rows[name]["res"][arm]["per_seed"]


def test_contextual_gp_corner_is_exact():
    """Synthetic: the SEAM-GP corner (tied context kernel, per-term nugget) equals ContextualGP.zero_shot."""
    import contextual_gp as CG
    B, Y, dist, D = world(1, C=10, shape=(4, 3, 2))
    C = 10
    Ys, _, _ = A.prepare_sources(Y[:C], B)
    gp = CG.ContextualGP(D.G, D.names, CG.hamming_stack(B.codes), C)
    gp.Y, gp.theta, gp.ell, gp.s2 = Ys, np.array([0.3, 0.2, 0.15, 0.25, 0.1]), np.array([0.7, 2.0, 1.3]), 0.08
    m, _ = gp.zero_shot()
    assert np.allclose(m, SG.contextual_corner(B, D.G, gp.theta, gp.ell, gp.s2, Ys), atol=1e-10)


@pytest.mark.parametrize("tb", ["SUZUKI", "DEOXYF"])
def test_contextual_corner_reproduces_stored_walks(tb):
    """From the stored (rounded) hyperparameters, the SEAM-GP corner's zero-shot walk equals the stored contextual-GP
    walk on every development target (138 / 138 over T1-T5, checked here on T1 and T4)."""
    import run_loco as R
    import seq_eval as SE
    rows = {r["target"]: r for r in json.loads((RES / "contextual.json").read_text())["dev"]["rows"][tb]}
    d = R.table_data(tb)
    for ti, c in enumerate(d["cs"]):
        r = rows[c.name]
        src = [i for i in range(len(d["cs"])) if i != ti and not d["const"][i]]
        Dt = d["D"].restrict(src, ti)
        Ys, _, _ = A.prepare_sources(d["Y"][src], d["basis"])
        th = np.array([r["hyper"]["theta"][k] for k in Dt.names])
        m = SG.contextual_corner(d["basis"], Dt.G, th, r["hyper"]["ell"], r["hyper"]["sigma2"], Ys)
        ma = m[d["idx"][ti]]
        o0 = np.argsort(-ma, kind="stable")
        hit = np.where(c.rel[o0] >= 0.95)[0]
        b = SE.BUDGET[tb]
        assert (int(hit[0] + 1) if len(hit) and hit[0] < b else b + 1) == r["walk"]


def test_rgpe_corner_is_hard_single_source_selection():
    B, Y, dist, D = world(2, C=8, shape=(6,))
    out = SG.rgpe_members(B, Y[:8])
    assert out["chosen"] == int(np.argmin(out["loss"]))
    assert np.isfinite(out["log_w"]).sum() >= 1 and np.isclose(logsumexp(out["log_w"]), 0.0)


# ------------------------------------------------------------------------------------------------ stage A / members
def test_stage_a_and_members_are_consistent():
    B, Y, dist, _ = world(4, C=10, shape=(4, 3))
    C = 10
    Ys, _, _ = A.prepare_sources(Y[:C], B)
    cfg = SG.SeamConfig(draws=4, n_random=2, maxiter=60)
    res = SG.stage_a(B, Ys, dist, SG.MetaPrior(), C, cfg, seed=0)
    for o in res["opts"]:
        assert o.modes[0].kind == "private" and np.isclose(np.exp(o.log_post()).sum(), 1.0)
        for md in o.modes[1:]:
            assert md.w.shape == (cfg.draws, C) and np.all(md.v >= 0)
    ms = SG.continuous_members(B, res["opts"], Y[:C], cfg)
    loss = SG.member_losses(ms.held, ms.main, ms.rows, ms.Mtau(), ms.near, ms.obs, 9, ms.S)
    assert loss.shape == (ms.K,) and np.isclose(logsumexp(ms.lprior()), 0.0)
    lw, _ = SG.weights_for(ms, loss, cfg, 0.0)
    plan = SG.plan_from(ms, lw, 64)
    src = SG.StageTwoSource(B, A.preset("v3"), res["PY"], np.ones(C))
    tm = A.TargetModel(src, np.arange(B.N), plan=plan)
    assert np.isfinite(tm.prior_mean()).all()


def test_zero_source_plan_is_a_target_model():
    """C = 0: StructurePlan with w = 0 and v_e = rho_e N / d_e; one share point equals the explicit GP."""
    B = A.AnovaBasis((3, 4))
    grid = np.array([[0.5, 0.3, 0.2]])
    plan = SG.zero_source_plan(B, grid)
    src = SG.StageTwoSource(B, A.preset("v3"), [np.zeros((0, B.N)) for _ in B.terms], np.array([10.0]))
    tm = A.TargetModel(src, np.arange(B.N), plan=plan)
    K = sum(v[0] * B.projector(t) for v, t in zip(plan.v, B.terms))
    assert np.allclose(np.einsum("e,exz->xz", tm.V[0], tm.P), K)
    assert np.allclose(np.diag(K).mean(), 1.0)


def test_heredity_mean_and_share_grid():
    hyp = dict(SG.HEREDITY_DEFAULT)
    terms = [(0,), (1,), (0, 1)]
    mu = SG.heredity_mean(terms, np.array([0.8, 0.2]), hyp)
    assert np.isclose(mu.sum(), 1.0) and mu[0] > mu[1]
    g = SG.share_grid(terms, 2, hyp, n=16, seed=0)
    assert g.shape == (16, 3) and np.allclose(g.sum(1), 1.0)
