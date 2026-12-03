"""Tests for the study scripts around the frozen ARC-GP: contextual-GP baseline (scripts/arcgp/contextual_gp.py) and the
synthetic planted-structure generator / ablation plans (scripts/arcgp/synthetic.py)."""
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import approx_fprime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "arcgp"))
sys.path.insert(0, str(ROOT / "scripts" / "mech_role"))

import contextual_gp as KO  # noqa: E402
import synthetic as SY  # noqa: E402

from chemharness import arcgp as A  # noqa: E402


def _ko_problem(seed=0, C=5):
    rng = np.random.default_rng(seed)
    B = A.AnovaBasis((4, 3), ["f0", "f1"])
    attrs = {"a": [0, 1, 0, 1, 2, 0], "b": [0, 0, 1, 1, 0, 1]}
    X = rng.normal(size=(C + 1, 3))
    S = np.exp(-((X[:, None] - X[None]) ** 2).sum(-1) / 6)
    D = A.build_dictionary(attrs, S).restrict(list(range(C)), C)
    return B, D, rng.normal(size=(C, B.N)), C


def test_contextual_gp_likelihood_and_gradient_match_dense():
    B, D, Y, C = _ko_problem()
    gp = KO.ContextualGP(D.G, D.names, KO.hamming_stack(B.codes), C)
    p = np.random.default_rng(1).normal(size=len(D.names) + 3) * 0.5
    f, g = gp.nll(p, Y)
    gn = approx_fprime(p, lambda q: gp.nll(q, Y)[0], 1e-6)
    assert np.allclose(g, gn, atol=1e-4 * max(1.0, np.abs(g).max()))
    th, ell, s2 = gp._unpack(p)
    Kz = np.einsum("b,bij->ij", th, D.G[:, :C, :C])
    Kx = np.exp(-np.tensordot(1 / ell, gp.H, 1))
    K = np.kron(Kz, Kx) + s2 * np.eye(C * B.N)
    y = Y.ravel()
    dense = 0.5 * (y @ np.linalg.solve(K, y) + np.linalg.slogdet(K)[1] + len(y) * np.log(2 * np.pi))
    assert np.isclose(f, dense)


def test_contextual_gp_zero_shot_is_the_dense_conditional():
    B, D, Y, C = _ko_problem(seed=2)
    gp = KO.ContextualGP(D.G, D.names, KO.hamming_stack(B.codes), C).fit(Y)
    m, S = gp.zero_shot()
    Kz = np.einsum("b,bij->ij", gp.theta, D.G)
    Kx = np.exp(-np.tensordot(1 / gp.ell, gp.H, 1))
    Ka = np.kron(Kz, Kx)
    n = C * B.N
    KSS = Ka[:n, :n] + gp.s2 * np.eye(n)
    md = Ka[n:, :n] @ np.linalg.solve(KSS, Y.ravel())
    Sd = Ka[n:, n:] - Ka[n:, :n] @ np.linalg.solve(KSS, Ka[:n, n:])
    assert np.allclose(m, md, atol=1e-9) and np.allclose(S, Sd, atol=1e-9)


def test_contextual_gp_target_scores_and_campaign():
    B, D, Y, C = _ko_problem(seed=3)
    gp = KO.ContextualGP(D.G, D.names, KO.hamming_stack(B.codes), C).fit(Y)
    m, S = gp.zero_shot()
    y = 50 + 10 * np.random.default_rng(4).normal(size=B.N)
    picks = KO.run_campaign(m, S, gp.s2, y, budget=6, seed=0, cache={})
    assert len(set(picks)) == 6
    assert picks[0] == int(np.argmax(m))                                  # first pick = zero-shot argmax
    sc = KO.target_scores(m, S, gp.s2, picks[:3], y[picks[:3]])
    assert np.isfinite(sc).all() and sc.shape == (B.N,)


def test_tied_fit_equals_term_fit_on_a_single_term_design():
    """With one ANOVA term the shared (tied) evidence is exactly the per-term Stage-1 evidence."""
    rng = np.random.default_rng(0)
    B = A.AnovaBasis((9,), ["f0"])
    C = 8
    attrs = {"a": [i % 3 for i in range(C + 1)], "b": [(i // 3) % 2 for i in range(C + 1)]}
    D = A.build_dictionary(attrs).restrict(list(range(C)), C)
    Y = 10 + rng.normal(size=(C, B.N))
    arc = A.ARCGP(B, A.preset("v2", gate="none")).fit(Y, D)
    tf = SY.tied_fit(arc)
    f = arc.fits[0]
    assert [h.name for h in tf["hyps"]] == [h.name for h in f.hyps]
    assert np.allclose(tf["log_post"], f.log_post, atol=1e-8)
    assert np.allclose(tf["w"], f.w_bar, atol=1e-8)
    assert np.allclose(tf["v"][:, 0], f.v_bar, atol=1e-8)


def test_generator_and_ablation_plans():
    w = SY.make_world("single", 8, 4, 0.1, 0)
    Bs = w["basis"]
    assert w["Y"].shape == (9, 16) and (w["Y"] >= 0).all()
    assert w["plant"] == {"f0": "route:a", "f1": "route:b", "f0 x f1": "private"}
    src, t = list(range(8)), 8
    Dt = w["D"].restrict(src, t)
    arc = A.ARCGP(Bs, A.preset("v2", gate="none")).fit(w["Y"][src], Dt)
    truth = {k: SY.truth_name(v) for k, v in w["plant"].items()}
    arc.plan = SY.oracle_plan(arc, truth)
    tm = arc.target_model(np.arange(Bs.N))
    p = np.exp(tm.logp0_S)
    assert tm.n_structures == 2 and np.isclose(p.sum(), 1) and np.isclose(p[tm.bottom], arc.cfg.eps0)
    top = tm.structure_names(1 - tm.bottom)
    assert top["f0 x f1"] == "private" and top["f0"] in ("route:a", "pool") and top["f1"] in ("route:b", "pool")
    tf = SY.tied_fit(arc)
    arc.plan = SY.tied_plan(arc, tf)
    tm2 = arc.target_model(np.arange(Bs.N))
    names = [tm2.structure_names(s) for s in range(tm2.n_structures)]
    assert all(len(set(nm.values())) == 1 for nm in names)            # one support for every term
    assert np.isfinite(tm2.prior_mean()).all()
    km = SY.kl_margins(arc, w, src)
    assert all(v["delta_min"] >= -1e-9 or not v["present"] for v in km.values())


def test_gate_world_spikes():
    for reg in ("I2", "I3"):
        w = SY.make_world("gate", 6, 8, 0.1, 1, reg)
        assert w["spike"] is not None and len(w["spike"]) == 7
        if reg == "I3":
            assert len(set(w["spike"])) == 1
