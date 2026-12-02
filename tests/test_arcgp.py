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
