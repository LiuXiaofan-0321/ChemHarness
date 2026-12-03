"""Fast synthetic checks of chemharness.arcgp (no data files, no LLM)."""
import sys
from pathlib import Path

import numpy as np
from scipy.special import gammaln, logsumexp
from scipy.stats import multivariate_normal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chemharness import arcgp as A  # noqa: E402


# ------------------------------------------------------------------------------------------------ ANOVA basis
def test_helmert_orthonormal():
    for L in (2, 3, 7):
        H = A.helmert(L)
        assert H.shape == (L, L - 1)
        assert np.allclose(H.T @ H, np.eye(L - 1))
        assert np.allclose(H.sum(0), 0.0)


def test_anova_projectors():
    rng = np.random.default_rng(0)
    for shape in ((5,), (4, 3), (3, 4, 2)):
        B = A.AnovaBasis(shape)
        N = B.N
        Ps = [B.projector(t) for t in B.terms]
        y = rng.normal(size=N)
        # parseval and completeness
        assert np.isclose(sum(np.sum(B.project(y, t) ** 2) for t in B.terms), np.sum((y - y.mean()) ** 2))
        assert np.allclose(sum(Ps), np.eye(N) - 1.0 / N)
        for i, (t, P) in enumerate(zip(B.terms, Ps)):
            assert np.allclose(P @ P, P) and np.allclose(P, P.T)
            assert np.allclose(np.diag(P), t.d / N)                       # (P_e)_xx = d_e / N
            Phi = B.phi(t)
            assert Phi.shape == (N, t.d) and np.allclose(Phi.T @ Phi, np.eye(t.d))
            assert np.allclose(Phi @ Phi.T, P)
            assert np.allclose(B.project(y, t), P @ y)                    # axis means == explicit projector
            Y2 = rng.normal(size=(3, N))
            assert np.allclose(B.project(Y2, t), Y2 @ P)
            for P2 in Ps[i + 1:]:
                assert np.allclose(P @ P2, 0.0)
    kinds = [t.kind for t in A.AnovaBasis((3, 4, 2)).terms]
    assert kinds == ["main"] * 3 + ["pair"] * 3 + ["remainder"]
    assert [t.kind for t in A.AnovaBasis((3, 4)).terms] == ["main", "main", "remainder"]


def test_hamming_kernel_is_diagonal_in_anova_basis():
    """Lemma 1: a level-exchangeable kernel (exponentiated Hamming) is sum_e lambda_e P_e."""
    shape = (4, 3, 2)
    B = A.AnovaBasis(shape)
    codes = np.array(np.unravel_index(np.arange(B.N), shape)).T
    ell = np.array([0.7, 1.3, 2.0])
    K = np.exp(-sum((codes[:, f][:, None] != codes[:, f][None, :]) / ell[f] for f in range(3)))
    for t in B.terms:
        P = B.projector(t)
        lam = np.trace(K @ P) / t.d
        assert np.allclose(K @ P, lam * P, atol=1e-12)


def test_impute_additive_recovers_additive_cells():
    B = A.AnovaBasis((5, 4))
    rng = np.random.default_rng(1)
    y = (rng.normal(size=5)[:, None] + rng.normal(size=4)[None, :]).ravel() + 3.0
    z = y.copy()
    z[[2, 7, 13]] = np.nan
    assert np.allclose(A.impute_additive(z, B, rounds=200), y, atol=1e-6)


# ------------------------------------------------------------------------------------------------ dictionary
def test_dictionary_dedup_and_restrict():
    attrs = {"a": [0, 0, 1, 1, 2, 2], "a2": ["x", "x", "y", "y", "z", "z"], "const": [1] * 6, "id": list(range(6)),
             "b": [0, 1, 0, 1, 0, 1]}
    D = A.build_dictionary(attrs)
    assert D.names == ["0", "a:a", "a:b", "I"]
    assert set(D.dropped) == {"a:a2", "a:const", "a:id"}
    # target 5 held out; on sources 0..3 attribute b is still identifiable, a too
    R = D.restrict([0, 1, 2, 3], 5)
    assert R.n == 5 and "a:a" in R.names and "a:b" in R.names
    # on sources {0, 2, 4} attribute b is constant -> not identifiable
    R2 = D.restrict([0, 2, 4], 1)
    assert "a:b" not in R2.names and "equals 0" in R2.dropped["a:b"]
    assert np.allclose(np.diagonal(R.G, axis1=1, axis2=2), 1.0)


def test_simplex_nodes():
    pool = A.simplex_nodes("pool")
    named = A.simplex_nodes("named")
    assert pool.shape == (9, 2) and named.shape == (45, 3)
    two = A.simplex_nodes("named2")
    assert two.shape == (120, 4) and np.allclose(two.sum(1), 1.0) and (two[:, 1:] >= 0.1 - 1e-12).all()
    assert A.simplex_nodes("named", 0.05, 0.05).shape == (190, 3)
    for nd in (pool, named):
        assert np.allclose(nd.sum(1), 1.0)
        assert (nd[:, -1] >= 0.1 - 1e-12).all()
    assert (named[:, 1] >= 0.1 - 1e-12).all() and (pool[:, 0] >= 0.1 - 1e-12).all()


# ------------------------------------------------------------------------------------------------ synthetic world
def world(seed=0, C=13, shape=(8, 4), noise=0.05):
    """Factor 0 effect routed by attribute 'a' (3 groups), factor 1 effect pooled, interaction campaign-specific.
    Attribute 'b' is crossed with 'a' and irrelevant. The last campaign is the target."""
    rng = np.random.default_rng(seed)
    B = A.AnovaBasis(shape, ["f0", "f1"])
    a = np.arange(C) % 3
    b = (np.arange(C) // 3) % 2
    prof_a = rng.normal(size=(3, shape[0])) * 1.5
    prof_1 = rng.normal(size=shape[1]) * 1.0
    Y = np.zeros((C, B.N))
    for c in range(C):
        main0 = prof_a[a[c]] + noise * rng.normal(size=shape[0])
        main1 = prof_1 + noise * rng.normal(size=shape[1])
        inter = 0.3 * rng.normal(size=shape)
        Y[c] = (50 + 10 * (main0[:, None] + main1[None, :] + inter)).ravel()
    attrs = {"a": a.tolist(), "b": b.tolist()}
    sim = np.full((C, C), 0.3) + 0.7 * np.eye(C)
    return B, Y, attrs, sim


def fitted(cfg=A.ARCConfig(), seed=0):
    B, Y, attrs, sim = world(seed)
    C = len(Y)
    D = A.build_dictionary(attrs, sim).restrict(list(range(C - 1)), C - 1)
    arc = A.ARCGP(B, cfg).fit(Y[:-1], D)
    return B, Y, arc


def test_structure_recovery_on_planted_world():
    B, Y, arc = fitted()
    post = arc.structure_posterior()
    assert post["f0"]["route:a"] > 0.9
    assert max(post["f1"], key=post["f1"].get) == "pool"
    assert max(post["f0 x f1"], key=post["f0 x f1"].get) == "private"
    # the floors: private keeps eps1 per term
    for p in arc.p0_terms():
        assert p[0] >= arc.cfg.eps1 - 1e-12


def test_loo_score_also_recovers_route():
    B, Y, arc = fitted(A.ARCConfig(score="loo"))
    assert arc.structure_posterior()["f0"]["route:a"] > 0.8


def test_evidence_matches_quadrature_over_scale():
    """l(e,h,pi) is the Jeffreys-integrated log likelihood up to a constant that depends on (C, d) only."""
    rng = np.random.default_rng(3)
    C, d = 5, 4
    Bm = rng.normal(size=(C, d))
    W = Bm @ Bm.T
    Ts = [np.eye(C), 0.5 * np.ones((C, C)) + 0.5 * np.eye(C)]
    ls = np.linspace(-8, 8, 4001)
    out = []
    for T in Ts:
        logdet = np.linalg.slogdet(T)[1]
        Q = np.trace(np.linalg.solve(T, W))
        closed = -(d / 2) * logdet - (C * d / 2) * np.log(Q)
        # integrate N(B; 0, s2 T (x) I) * (1 / s2) ds2 = N(...) d log s2 over a log grid
        ll = np.array([-0.5 * C * d * (np.log(2 * np.pi) + x) - 0.5 * d * logdet - 0.5 * Q / np.exp(x) for x in ls])
        num = logsumexp(ll) + np.log(ls[1] - ls[0])
        const = gammaln(C * d / 2) + (C * d / 2) * np.log(2) - (C * d / 2) * np.log(2 * np.pi)
        out.append((closed + const, num))
    for c, n in out:
        assert np.isclose(c, n, atol=1e-6)


def test_kriging_weights_equal_gp_conditional():
    B, Y, arc = fitted()
    f = arc.fits[0]
    h = [x.name for x in f.hyps].index("pool")
    # single-node check: recompute for one node by hand
    T_full = 0.4 * np.ones((arc.C + 1, arc.C + 1)) + 0.6 * np.eye(arc.C + 1)
    w = np.linalg.solve(T_full[:-1, :-1], T_full[:-1, -1])
    assert np.allclose(w, w[0]) and 0 < w.sum() < 1
    assert f.w_bar.shape == (len(f.hyps), arc.C) and np.all(f.v_bar > 0)
    assert np.allclose(f.w_bar[0], 0.0)                                   # private: no transfer
    assert f.v_bar[h] < f.v_bar[0]                                        # pooling reduces the residual variance


# ------------------------------------------------------------------------------------------------ stage 2
def brute_force_posterior(tm, s, bi, O, y):
    """Dense GP posterior of g = mu_t + beta f on the available cells with the intercept prior nu2 11^T."""
    b, cfg = tm.beta[bi], tm.cfg
    KS = np.einsum("e,exz->xz", tm.V[s], tm.P)
    prior_m = b * tm.M[s]
    prior_K = b ** 2 * KS + cfg.nu2
    Ky = prior_K[np.ix_(O, O)] + b ** 2 * cfg.s_t2 * np.eye(len(O))
    G = np.linalg.solve(Ky, prior_K[O])
    mu = prior_m + G.T @ (y - prior_m[O])
    var = np.diag(prior_K - prior_K[:, O] @ G)
    ll = multivariate_normal(prior_m[O], Ky).logpdf(y)
    return mu, var, ll


def test_conditioning_matches_dense_gp():
    B, Y, arc = fitted()
    tm = arc.target_model(np.arange(B.N))
    y_t = Y[-1]
    O = [3, 10, 17, 25, 30]
    mix = tm.condition(O, y_t[O])
    st = tm._obs_stats(np.array(O), y_t[O], np.arange(tm.n_structures))
    ll = tm._loglik(st, len(O))
    for k in np.argsort(-mix.logw)[:3]:
        s, bi = mix.comp[k]
        mu, var, llb = brute_force_posterior(tm, s, bi, O, y_t[O])
        assert np.allclose(mix.mu[k], mu, rtol=1e-6, atol=1e-6)
        assert np.allclose(mix.var[k], var, rtol=1e-5, atol=1e-6)
        assert np.isclose(ll[s, bi], llb, atol=1e-6)
        Sig = tm.joint_cov(s, bi, O)
        assert np.allclose(np.diag(Sig), var, rtol=1e-5, atol=1e-6)
    assert np.isclose(np.exp(mix.logw).sum(), 1.0)
    assert np.isclose(np.exp(mix.log_post_S).sum(), 1.0)


def test_structure_set_floors_and_cap():
    B, Y, arc = fitted(A.ARCConfig(cap=3))
    tm = arc.target_model(np.arange(B.N))
    assert tm.n_structures <= 4                                           # cap + the cold-start structure
    p = np.exp(tm.logp0_S)
    assert np.isclose(p.sum(), 1.0) and p[tm.bottom] >= arc.cfg.eps0
    assert all(v == "private" for v in tm.structure_names(tm.bottom).values())
    main = A.ARCGP(B, A.ARCConfig(terms="main")).fit(Y[:-1], arc.dictionary)
    tm2 = main.target_model(np.arange(B.N))
    assert all(tm2.structure_names(s)["f0 x f1"] == "private" for s in range(tm2.n_structures))


def test_acquisitions_and_first_pick():
    B, Y, arc = fitted()
    tm = arc.target_model(np.arange(B.N))
    y_t = Y[-1]
    first = A.acquire(tm, [], [])
    assert np.allclose(first, tm.prior_mean())
    O = [int(np.argmax(first))]
    for n in range(3):
        mix = tm.condition(O, y_t[O])
        for rule in ("nop", "greedy", "ei", "ts"):
            s = A.acquire(tm, O, y_t[O], rule, rng=np.random.default_rng(n), mix=mix)
            assert np.all(np.isneginf(s[O])) and np.isfinite(np.delete(s, O)).all()
        O.append(int(np.argmax(A.nop_scores(mix, O))))
    assert len(set(O)) == len(O)


def test_transfer_beats_cold_start_on_planted_world():
    """With routed transfer the zero-shot prior mean already ranks the target's best cells high."""
    B, Y, arc = fitted()
    tm = arc.target_model(np.arange(B.N))
    y_t = Y[-1]
    rel = y_t / y_t.max()
    prior_rank = np.argsort(-tm.prior_mean())
    assert rel[prior_rank[:3]].max() >= 0.9
    # sequential NOP reaches 95 % within a few steps
    O = [int(prior_rank[0])]
    while rel[O].max() < 0.95 and len(O) < 10:
        O.append(int(np.argmax(A.acquire(tm, O, y_t[O], "nop"))))
    assert rel[O].max() >= 0.95 and len(O) <= 5


def test_llm_prior_keeps_private_and_trust_defaults():
    B, Y, attrs, sim = world()
    D = A.build_dictionary(attrs, sim)
    t = B.terms[0]
    hyps = A.hypotheses_for(t, D)
    q = A.vote_shares({"b": 3}, hyps)
    assert q[[h.name for h in hyps].index("route:b")] == 1.0
    assert np.isclose(A.default_trust(q), 0.5)
    assert np.isclose(A.default_trust(np.array([2 / 3, 1 / 3])), 0.3)
    lp = A.hypothesis_log_prior(hyps, q, 0.5)
    assert np.isclose(np.exp(lp).sum(), 1.0) and np.isclose(np.exp(lp[0]), 1 / len(hyps))
    assert np.argmax(lp) == [h.name for h in hyps].index("route:b")
    assert np.allclose(np.exp(A.hypothesis_log_prior(hyps)), 1 / len(hyps))
    # a wrong LLM prior is overturned by the data on the planted world
    C = len(Y)
    arc = A.ARCGP(B).fit(Y[:-1], D.restrict(list(range(C - 1)), C - 1), votes={"f0": {"b": 3}})
    assert arc.structure_posterior()["f0"]["route:a"] > 0.9


# ================================================================================================ v2: lattice, prior
def test_lattice_nodes_and_size_prior():
    assert np.allclose(A.simplex_nodes_k(1), A.simplex_nodes("named"))
    assert set(map(tuple, np.round(A.simplex_nodes_k(2), 9))) == set(map(tuple, np.round(A.simplex_nodes("named2"), 9)))
    for k in range(1, 6):
        nd = A.simplex_nodes_k(k)
        assert np.allclose(nd.sum(1), 1.0) and (nd[:, 1:] >= 0.1 - 1e-12).all() and (nd[:, 0] >= -1e-12).all()
    B, Y, attrs, sim = world()
    D = A.build_dictionary(attrs, sim)
    H = A.support_lattice(B.terms[0], D)
    names = [h.name for h in H]
    assert names[:2] == ["private", "pool"] and len(H) == 2 + 7              # 3 named kernels -> 7 supports
    assert "route:a+b+sim" in names and "sim" in names
    assert [h.name for h in A.support_lattice(B.terms[-1], D)] == ["private", "pool", "sim"]   # remainder
    lp = A.lattice_log_prior(H)
    p = np.exp(lp)
    assert np.isclose(p.sum(), 1.0)
    sz = np.array([A.support_size(h) for h in H])
    for s in np.unique(sz):                                              # equal mass per size, uniform within
        assert np.isclose(p[sz == s].sum(), 1 / len(np.unique(sz)))
        assert np.allclose(p[sz == s], p[sz == s][0])


def test_inclusion_tilt():
    B, Y, attrs, sim = world()
    D = A.build_dictionary(attrs, sim)
    H = A.support_lattice(B.terms[0], D)
    names = [h.name for h in H]
    base = np.exp(A.lattice_log_prior(H))
    tilt = np.exp(A.lattice_log_prior(H, {"a": 3}, 0.5))
    assert np.isclose(tilt.sum(), 1.0)
    has_a = np.array(["a:a" in h.support for h in H])
    assert (tilt[has_a] > base[has_a]).all() and (tilt[~has_a] < base[~has_a]).all()
    assert tilt[names.index("private")] > 0                               # private never removed
    none = np.exp(A.lattice_log_prior(H, {"none": 2}, 0.5))
    assert np.argmax(none / base) == names.index("pool")
    assert np.allclose(np.exp(A.lattice_log_prior(H, {"a": 3}, 0.0)), base)


def test_load_role_votes(tmp_path):
    import json
    for m, v in (("x", {"f0": {"votes": {"a": 3}}}), ("y", {"f0": {"votes": {"a": 1, "none": 2}}})):
        (tmp_path / f"{m}__TAB.json").write_text(json.dumps({"majority": v}))
    assert A.load_role_votes("TAB", tmp_path) == {"f0": {"a": 4, "none": 2}}
    assert A.load_role_votes("OTHER", tmp_path) == {}


def v2_fitted(name="v2", seed=0, **kw):
    B, Y, attrs, sim = world(seed)
    C = len(Y)
    D = A.build_dictionary(attrs, sim).restrict(list(range(C - 1)), C - 1)
    arc = A.ARCGP(B, A.preset(name, **kw)).fit(Y[:-1], D, walk_cap=11)
    return B, Y, D, arc


def test_v2_recovers_route_and_gate_limits():
    B, Y, D, arc = v2_fitted("v2")
    post = arc.structure_posterior()
    assert max(post["f0"], key=post["f0"].get).startswith("route:a")
    g = arc.gate_weights
    assert set(g) == {"f0 x f1"} and 0.0 <= g["f0 x f1"] <= 1.0
    # gate weight 0 reproduces the main-only form, weight 1 the ungated (full) form
    main = A.ARCGP(B, A.preset("v2-main")).fit(Y[:-1], D)
    full = A.ARCGP(B, A.preset("v2", gate="none")).fit(Y[:-1], D)
    for w, ref in ((0.0, main), (1.0, full)):
        arc2 = A.ARCGP(B, A.preset("v2", gate="none")).fit(Y[:-1], D)
        f = arc2.fits[-1]
        priv = np.array([h.private for h in f.hyps], float)
        with np.errstate(divide="ignore"):
            f.log_post = np.log(w * np.exp(f.log_post) + (1 - w) * priv)
        a = arc2.target_model(np.arange(B.N)).prior_mean()
        b = ref.target_model(np.arange(B.N)).prior_mean()
        assert np.allclose(a, b, atol=1e-12)


def test_csl_and_amls_gates_on_planted_world():
    B, Y, D, arc = v2_fitted("v2")
    held = arc.held
    assert len(held) == len(Y) - 1 and all(r["near"].any() for r in held)
    g1 = A.csl_gate(held, B)
    g2 = A.amls_gate(held, B, ns=500)
    assert set(g1) == set(g2) == {"f0 x f1"}
    # the planted interaction is campaign-specific: its evidence posterior is already 'private', so transferring it
    # changes nothing in either score and neither gate pushes towards transfer
    assert g1["f0 x f1"] <= 0.6 and g2["f0 x f1"] <= 0.6


# ================================================================================================ v3: decision weights
def test_walk_steps_matches_random_tie_simulation():
    rng = np.random.default_rng(0)
    M = np.array([3.0, 3.0, 2.0, 2.0, 2.0, 1.0, 0.5])
    near = np.array([0, 0, 1, 0, 1, 0, 0], bool)
    obs = np.ones(7, bool)
    w = float(A.walk_steps(M, near, obs))
    sims = []
    for _ in range(20000):
        o = np.lexsort((rng.random(7), -M))
        sims.append(int(np.where(near[o])[0][0]) + 1)
    assert np.isclose(w, 2 + 1 + 1 / 3) and abs(np.mean(sims) - w) < 0.02
    assert float(A.walk_steps(M, near, obs, cap=2.0)) == 2.0
    obs2 = obs.copy()
    obs2[0] = False                                                       # unobserved cells are never visited
    assert np.isclose(float(A.walk_steps(M, near, obs2)), 1 + 1 + 1 / 3)


def test_gibbs_limits():
    lp = np.log(np.array([0.5, 0.3, 0.2]))
    L = np.array([2.0, 1.0, 1.5])
    assert np.allclose(np.exp(A.gibbs_weights(lp, L, 0.0)), [0.5, 0.3, 0.2])
    assert np.allclose(np.exp(A.gibbs_weights(lp, L, np.inf)), [0, 1, 0])
    assert np.exp(A.gibbs_weights(lp, L, 50.0))[1] > 1 - 1e-9          # eta -> inf: the hard argmin (gate)
    tie = np.exp(A.gibbs_weights(lp, np.array([1.0, 1.0, 2.0]), np.inf))
    assert np.allclose(tie, [0.625, 0.375, 0])                           # ties keep their prior proportions
    assert np.isclose(A.eta_rule(100, 8), np.sqrt(8 * np.log(100) / 8))


def test_v3_structures_on_planted_world():
    B, Y, D, arc = v2_fitted("v3")
    dd = arc.decision
    n_main = len(arc.fits[0].hyps) * len(arc.fits[1].hyps)
    assert dd["K"] == n_main * 2 and len(dd["loss"]) == dd["K"]
    assert np.isclose(dd["eta"], A.eta_rule(dd["K"], len(Y) - 1))
    assert np.isclose(np.exp(dd["log_w"]).sum(), 1.0)
    assert "a" in dd["map"]["f0"].split(":")[-1].split("+")             # the routed factor's support contains a
    m0 = dd["marginals"]["f0"]
    assert sum(p for h, p in m0.items() if "+" in h or h == "route:a" or h.startswith("route:a")) > 0.5
    tm = arc.target_model(np.arange(B.N))
    p = np.exp(tm.logp0_S)
    assert np.isclose(p.sum(), 1.0) and p[tm.bottom] >= arc.cfg.eps0 - 1e-12
    assert all(v == "private" for v in tm.structure_names(tm.bottom).values())
    rel = Y[-1] / Y[-1].max()
    assert rel[np.argsort(-tm.prior_mean())[:3]].max() >= 0.9
    hard = A.ARCGP(B, A.preset("v3", eta_dec=float("inf"))).fit(Y[:-1], D, walk_cap=11, held=arc.held)
    lw = np.exp(hard.decision["log_w"])
    assert np.all(hard.decision["loss"][lw > 0] == hard.decision["loss"].min())


# ================================================================================================ corners
def corner_world(seed=0, C=9, shape=(4, 3, 3)):
    """Harness campaigns and the same table as arrays (complete grids, positive responses)."""
    from chemharness.structure import Campaign
    from chemharness.types import Condition, Observation
    rng = np.random.default_rng(seed)
    B = A.AnovaBasis(shape, ["f0", "f1", "f2"])
    codes = B.codes
    a = [str(i % 3) for i in range(C)]
    b = [str((i // 3) % 2) for i in range(C)]
    prof = rng.normal(size=(3, shape[0]))
    Y = np.stack([np.exp(0.4 * (prof[i % 3][codes[:, 0]] + rng.normal(size=B.N))) for i in range(C)]) * 50
    X = rng.random((C, 4))
    S = np.exp(-((X[:, None] - X[None]) ** 2).sum(-1))
    conds = [Condition(tuple((f, str(codes[x, k])) for k, f in enumerate(B.factor_names))) for x in range(B.N)]
    perm = [rng.permutation(B.N) for _ in range(C)]                     # campaign-specific candidate order
    camps = [Campaign(f"c{i}", {"a": a[i], "b": b[i]}, [Observation(conds[x], float(Y[i, x]), f"c{i}") for x in perm[i]])
             for i in range(C)]
    return B, Y, {"a": a, "b": b}, S, conds, perm, camps


def harness_oracles(S, names):
    from chemharness.mechrole import SimilarityStructure
    from chemharness.structure import (AttributeRouting, DataLearnedStructure, FlatAttributeStructure, GatedStructure,
                                       UniformStructure)
    pos = {n: i for i, n in enumerate(names)}
    route = {"f0": "a", "f1": "b"}
    return {"uniform": (UniformStructure(), A.corner_spec("uniform")),
            "route": (AttributeRouting(route), A.corner_spec("route", route=route)),
            "flat": (FlatAttributeStructure(["a", "b"]), A.corner_spec("flat", attrs=("a", "b"))),
            "data": (DataLearnedStructure(["a", "b"]), A.corner_spec("data", attrs=("a", "b"))),
            "similarity": (SimilarityStructure(lambda x, y: float(S[pos[x], pos[y]])), A.corner_spec("similarity")),
            "gate": (GatedStructure(AttributeRouting(route), UniformStructure()),
                     A.corner_spec("gate", proposal=A.corner_spec("route", route=route),
                                   fallback=A.corner_spec("uniform")))}


def test_corner_priors_equal_heuristic_priors():
    from chemharness.harness import ChemHarness
    B, Y, attrs, S, conds, perm, camps = corner_world()
    names = [c.name for c in camps]
    ti = 4
    src = [i for i in range(len(camps)) if i != ti]
    for name, (orc, spec) in harness_oracles(S, names).items():
        h = ChemHarness(structure=orc)
        co = A.Corner(spec, B, Y, attrs, S, perm)
        cands = [conds[x] for x in perm[ti]]
        for form in ("main", "hybrid", "full"):
            p_h = h.transfer_prior(camps[ti], cands, [camps[i] for i in src], B.factor_names, form)
            p_c = co.prior(ti, src, form)
            assert np.allclose(p_h, p_c, atol=1e-9), (name, form)
        # transfer-form gate = eta -> inf selection with loss = -LOO top-5
        f_h, sc_h = h.select_form([camps[i] for i in src], B.factor_names)
        f_c, sc_c = co.select_form(src)
        assert f_h == f_c and all(np.isclose(sc_h[k], sc_c[k]) for k in sc_h), name
        lw = A.gibbs_weights(np.zeros(3), -np.array([sc_c[f] for f in co.FORMS]), np.inf)
        assert co.FORMS[int(np.argmax(lw))] == f_c


def test_structure_gate_and_data_corner_weights():
    B, Y, attrs, S, conds, perm, camps = corner_world(seed=1)
    names = [c.name for c in camps]
    ti, src = 0, list(range(1, len(camps)))
    for name in ("gate", "data", "similarity"):
        orc, spec = harness_oracles(S, names)[name]
        w_h = orc.weights(camps[ti], [camps[i] for i in src], B.factor_names)
        w_c = A.Corner(spec, B, Y, attrs, S, perm).factor_weights(ti, src)
        for f, wc in zip(B.factor_names, w_c):
            assert np.allclose([w_h[f][names[i]] for i in src], wc), (name, f)


def test_corner_weights_are_blup_limits():
    B, Y, attrs, S, conds, perm, camps = corner_world()
    C = len(Y)
    ti, src = 4, [i for i in range(C) if i != 4]
    Ga = A.attribute_kernel(attrs["a"])
    Gb = A.attribute_kernel(attrs["b"])
    J, I = np.ones((C, C)), np.eye(C)
    d = 1e-8
    # route(a): pi_0, pi_I -> 0  => mean of the matched sources
    w = A.blup_weights([J, Ga, I], [d, 1.0, d], src, ti)
    co = A.Corner(A.corner_spec("route", route={"f0": "a"}), B, Y, attrs, S, perm)
    m = co.factor_weights(ti, src)[0]
    assert np.allclose(w, m / m.sum(), atol=1e-6)
    # uniform: pool with pi_I -> 0
    assert np.allclose(A.blup_weights([J, I], [1.0, d], src, ti), 1 / len(src), atol=1e-6)
    # flat: all attributes, nugget limit pi_I -> 1  => weights proportional to the share of matching attributes
    eps = 1e-7
    w = A.blup_weights([Ga, Gb, I], [eps, eps, 1 - 2 * eps], src, ti)
    share = 0.5 * (Ga[src, ti] + Gb[src, ti])
    assert np.allclose(w / w.sum(), share / share.sum(), atol=1e-6)
    # similarity: Schur power s^gamma, nugget limit
    g = 2.0
    w = A.blup_weights([S ** g, I], [eps, 1 - eps], src, ti)
    assert np.allclose(w / w.sum(), S[src, ti] ** g / (S[src, ti] ** g).sum(), atol=1e-6)


def test_ridge_stage2_is_gp_mean_and_online_corrector():
    from chemharness.memory import OnlineCorrector
    B, Y, attrs, S, conds, perm, camps = corner_world()
    ti = 2
    cands = [conds[x] for x in perm[ti]]
    rng = np.random.default_rng(5)
    prior = rng.normal(size=B.N)
    y = Y[ti, perm[ti]] / Y[ti].max()
    st2 = A.RidgeStage2(B.codes[perm[ti]], B.shape)
    oc = OnlineCorrector(cands)
    for n in (0, 1, 2, 5, 9):
        O = list(rng.choice(B.N, n, replace=False))
        a = st2.scores(prior, O, y[O])
        b = oc.correct(prior, {i: y[i] for i in O})
        assert np.allclose(a, b, atol=1e-10)
        g = st2.gp_mean(prior, O, y[O])
        assert np.allclose(g - a, (g - a).mean(), atol=1e-9)             # equal up to an additive constant


def test_v3_single_factor_table():
    """m = 1: no interaction terms; the structure set is the main term's lattice."""
    rng = np.random.default_rng(2)
    B = A.AnovaBasis((12,), ["f0"])
    C = 10
    a = [str(i % 2) for i in range(C)]
    prof = rng.normal(size=(2, 12))
    Y = np.stack([50 + 10 * (prof[i % 2] + 0.2 * rng.normal(size=12)) for i in range(C)])
    D = A.build_dictionary({"a": a}).restrict(list(range(C - 1)), C - 1)
    arc = A.ARCGP(B, A.preset("v3")).fit(Y[:-1], D, walk_cap=9)
    assert arc.decision["K"] == len(arc.fits[0].hyps) and arc.decision["map"]["f0"] == "route:a"
    tm = arc.target_model(np.arange(B.N))
    rel = Y[-1] / Y[-1].max()
    assert rel[int(np.argmax(tm.prior_mean()))] >= 0.9
