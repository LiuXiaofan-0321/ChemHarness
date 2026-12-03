"""ARC-GP-static (chemharness/arcgp_static.py): the ANOVA-term kernel, exact conditioning, P(best), and the corners
that reproduce DSD's components. Synthetic designs only (no benchmark data, no LLM)."""
import itertools
import sys
from pathlib import Path

import numpy as np
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chemharness import arcgp as A  # noqa: E402
from chemharness import arcgp_static as S  # noqa: E402
from chemharness import rxnopt  # noqa: E402
from chemharness.decode import DesignStructuredDecoder, DSDConfig  # noqa: E402
from chemharness.design import design_centre  # noqa: E402
from chemharness.ledger import prior_relative  # noqa: E402
from chemharness.types import Condition, Design, Observation  # noqa: E402


def cond(factors, levels):
    return Condition(tuple((f, frozenset({str(l)})) for f, l in zip(factors, levels)))


def single_design(cand_levels, obs):
    """One-factor design: candidate levels, observed (level, value) rows."""
    F = ("f",)
    return Design(F, [cond(F, [l]) for l in cand_levels], [Observation(cond(F, [l]), float(v)) for l, v in obs],
                  kind="single")


def ofat_design(rng, m, levels=3, extra=0):
    """Centre (level 0 everywhere) plus one-factor deviations, shuffled; optional extra random candidates."""
    F = tuple(f"f{i}" for i in range(m))
    pts = [[0] * m]
    for f in range(m):
        for l in range(1, rng.integers(2, levels + 1)):
            p = [0] * m
            p[f] = l
            pts.append(p)
    for _ in range(extra):
        pts.append(list(rng.integers(0, levels, m)))
    rng.shuffle(pts)
    obs = [Observation(cond(F, list(rng.integers(0, levels, m))), float(rng.uniform(0, 100))) for _ in range(3)]
    return Design(F, [cond(F, p) for p in pts], obs, kind="all")


# ------------------------------------------------------------------------------------------------ kernel and GP
def test_term_kernel_is_scaled_anova_projector():
    for shape in ((3,), (3, 2), (2, 3, 2), (2, 2, 3, 2)):
        B = A.AnovaBasis(shape)
        codes = B.codes
        L = np.asarray(shape, float)
        for t in B.terms:
            if t.kind == "remainder" and len(t.parts) > 1:
                continue
            K = S.term_kernel(codes, codes, L, t.parts[0])
            assert np.allclose(K, B.N / t.d * B.projector(t))
            assert np.allclose(np.diag(K), 1.0)


def test_from_design_drops_constant_factors_and_builds_features():
    F = ("a", "b", "c")
    d = Design(F, [cond(F, p) for p in ([0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 2, 0])],
               [Observation(cond(F, [1, 0, 0]), 30.0), Observation(cond(F, [2, 2, 0]), 50.0)], kind="all")
    q = S.StaticQuestion.from_design(d, llm=[10, 20, 30, 40])
    assert q.factors == ("a", "b") and list(q.L) == [3, 3]
    # centre (0,0,0) shares one level with each of the three others: the unique maximiser of c
    assert int(np.argmax(q.feats["centre"][:4])) == 0
    assert np.isclose(q.feats["centre"][:4].mean(), 0) and np.isclose(q.feats["centre"][:4].std(), 1)
    # an observed row identical to candidate 1 takes its LLM value; the other observed row gets the average (0)
    z = (np.array([10, 20, 30, 40]) - 25) / np.std([10, 20, 30, 40])
    assert np.allclose(q.feats["llm"], list(z) + [z[1], 0.0])
    assert np.isclose(q.feats["centre"][4], q.feats["centre"][1])


def test_posterior_is_the_flat_intercept_limit_of_a_dense_gp():
    rng = np.random.default_rng(0)
    d = ofat_design(rng, 3, extra=2)
    q = S.StaticQuestion.from_design(d, llm=rng.uniform(0, 100, d.n))
    s, sig, g, al, be = 12.0, 4.0, 0.5, 7.0, 3.0
    H, Sig = S.posterior(q, s, sig, g)
    base, G = S.mean_parts(q, H, ["llm", "centre"])
    mu = base + np.array([al, be]) @ G
    nu2 = 1e9
    n = q.n
    m = al * q.feats["llm"] + be * q.feats["centre"]
    K = s ** 2 * (q.K_main + g * q.K_pair) + nu2
    Ko = K[n:, n:] + sig ** 2 * np.eye(q.r)
    mu_d = m[:n] + K[:n, n:] @ np.linalg.solve(Ko, q.y - m[n:])
    Sig_d = K[:n, :n] - K[:n, n:] @ np.linalg.solve(Ko, K[n:, :n])
    assert np.allclose(mu, mu_d, atol=1e-3)
    C = np.eye(n) - 1.0 / n                                    # the intercept's own variance is common: compare contrasts
    assert np.allclose(C @ Sig @ C, C @ Sig_d @ C, atol=1e-2)
    assert np.allclose(Sig, Sig.T) and np.linalg.eigvalsh(Sig).min() > -1e-8


def test_p_best_two_candidates_closed_form_and_exchangeability():
    mu = np.array([[1.0, 0.0]])
    Sig = np.array([[2.0, 0.5], [0.5, 1.0]])
    eps = np.random.default_rng(1).standard_normal((200000, 2))
    P = S.p_best(mu, Sig, eps)[0]
    assert np.isclose(P.sum(), 1.0)
    assert abs(P[0] - norm.cdf(1.0 / np.sqrt(2.0 + 1.0 - 1.0))) < 5e-3
    # exchangeable candidates (equal mean and variance) get exactly equal probability
    mu = np.array([[0.0, 0.0, -1.0]])
    Sig = np.array([[1.0, 0.2, 0.0], [0.2, 1.0, 0.0], [0.0, 0.0, 1.0]])
    P = S.p_best(mu, Sig, np.random.default_rng(2).standard_normal((1000, 3)))[0]
    assert P[0] == P[1] and P[2] < P[0]
    # identical candidates (singular covariance) tie in every draw
    Sig = np.array([[1.0, 1.0], [1.0, 1.0]])
    P = S.p_best(np.zeros((1, 2)), Sig, np.random.default_rng(3).standard_normal((500, 2)))[0]
    assert np.allclose(P, 0.5)


def test_p_best_prefers_uncertain_candidates_where_posterior_mean_does_not():
    # measured candidate level a = 50; eight unmeasured candidates; one more measured level c = 40 (not a candidate)
    d = single_design(["a"] + [f"b{i}" for i in range(8)], [("a", 50.0), ("c", 40.0)])
    q = S.StaticQuestion.from_design(d)
    H, Sig = S.posterior(q, 30.0, 1.0, 0.0)
    mu = H @ q.y
    assert np.isclose(mu[0], 50.0, atol=0.5) and np.allclose(mu[1:], 45.0, atol=0.5)  # GLS intercept = mean of levels
    P = S.p_best(mu[None], Sig, np.random.default_rng(0).standard_normal((4000, 9)))[0]
    assert int(np.argmax(mu)) == 0 and P[0] < P[1:].max()
    assert np.allclose(P[1:], P[1])                                     # exchangeable unmeasured candidates


# ------------------------------------------------------------------------------------------------ corners
def test_level_corner_posterior_mean_values():
    # vague limit: measured level -> its mean; unmeasured -> mean of the measured level means
    d = single_design(["A", "B", "C", "D"], [("A", 60.0), ("B", 80.0), ("E", 40.0), ("E", 20.0)])
    q = S.StaticQuestion.from_design(d, llm=[1, 2, 3, 4])
    sc = S.ARCGPStatic(S.corner_config("level")).scores(q)
    lev = np.mean([60.0, 80.0, 30.0])
    assert np.allclose(sc["mean"], [60.0, 80.0, lev, lev], atol=1e-3)


def test_level_corner_equals_dsd_level_rule():
    """On random single-varying designs with distinct outcomes and one row per measured level, the vague-prior posterior
    mean with the LLM prior as tie-breaker picks exactly what DSD's level rule (rule only, no margin) picks, whenever
    the best row is at a candidate level or no candidate level was measured."""
    rng = np.random.default_rng(0)
    dsd = DesignStructuredDecoder(DSDConfig(margin=0.0, rule_only=True))
    checked = {"defined": 0, "none_measured": 0, "differ": 0}
    for _ in range(400):
        n = int(rng.integers(2, 7))
        cand = [f"L{k}" for k in rng.permutation(10)[:n]]
        if rng.random() < 0.1:
            cand[-1] = cand[0]                                      # duplicate candidates (|S| = 2)
        pool = cand + ["X1", "X2", "X3"]
        r = int(rng.integers(2, 6))
        lv = list(rng.choice(pool, size=min(r, len(set(pool))), replace=False))
        if rng.random() < 0.25:
            lv = [l for l in lv if l not in cand] or ["X1", "X2"]
        obs = [(l, v) for l, v in zip(lv, rng.permutation(100)[:len(lv)] + 0.5)]
        d = single_design(cand, obs)
        ys = list(rng.integers(0, 100, n).astype(float))
        p = prior_relative(ys, n)
        q = S.StaticQuestion.from_design(d, llm=ys)
        got = S.ARCGPStatic(S.corner_config("level")).decide(q).choice
        want = dsd.decide(d, p).choice
        best = max(obs, key=lambda t: t[1])[0]
        measured = set(lv) & set(cand)
        if best in cand:
            checked["defined"] += 1
            assert got == want
        elif not measured:
            checked["none_measured"] += 1
            assert got == want
        else:
            checked["differ"] += int(got != want)                   # the GP uses the measured candidate level
    assert checked["defined"] > 100 and checked["none_measured"] > 20 and checked["differ"] > 0


def test_level_corner_single_measured_level_uses_the_table_centre():
    """All precedent rows at one candidate level (replicates that disagree): the vague GP gives that level the same
    posterior mean as every unmeasured level, and the table-centre tie-break selects it, as DSD's level rule does.
    Duplicate candidates do not inflate the table centre."""
    dsd = DesignStructuredDecoder(DSDConfig(margin=0.0, rule_only=True))
    for cand, obs in ((["A", "B", "C"], [("B", 30.0), ("B", 55.0), ("B", 41.0)]),
                      (["A", "B", "C", "A"], [("C", 12.0), ("C", 20.0)]),
                      (["A", "B", "C", "A"], [("X", 12.0), ("Y", 20.0)])):          # nothing measured: the LLM decides
        d = single_design(cand, obs)
        ys = [10.0, 20.0, 5.0, 30.0][: len(cand)]
        q = S.StaticQuestion.from_design(d, llm=ys)
        sc = S.ARCGPStatic(S.corner_config("level")).scores(q)
        assert np.ptp(sc["mean"]) < 1e-6                                          # every candidate ties on the data
        assert np.isclose(q.feats["centre_table"][0], q.feats["centre_table"][len(cand) - 1]) or cand[0] != cand[-1]
        got = S.ARCGPStatic(S.corner_config("level")).decide(q).choice
        assert got == dsd.decide(d, prior_relative(ys, len(cand))).choice


def test_centre_corner_equals_design_centre():
    rng = np.random.default_rng(1)
    for _ in range(200):
        d = ofat_design(rng, int(rng.integers(2, 6)), extra=int(rng.integers(0, 3)))
        ys = list(rng.integers(0, 4, d.n).astype(float) * 25)        # coarse prior: frequent ties
        q = S.StaticQuestion.from_design(d, llm=ys)
        got = S.ARCGPStatic(S.corner_config("centre")).decide(q).choice
        want, _ = design_centre(d, tiebreak=prior_relative(ys, d.n))
        assert got == want


def test_llm_and_refs_corners_equal_llm_argmax():
    rng = np.random.default_rng(2)
    for _ in range(100):
        d = ofat_design(rng, 3, extra=1)
        ys = list(rng.integers(0, 5, d.n).astype(float) * 20)
        yr = list(rng.integers(0, 5, d.n).astype(float) * 20)
        p = prior_relative(ys, d.n)
        q = S.StaticQuestion.from_design(d, llm=ys, refs=yr)
        assert S.ARCGPStatic(S.corner_config("llm")).decide(q).choice == int(np.flatnonzero(p >= p.max() - 1e-9)[0])
        from chemharness.decode import argmax_tb
        assert S.ARCGPStatic(S.corner_config("refs")).decide(q).choice == argmax_tb(np.asarray(yr), p)


def test_dsd_all_varying_is_an_exact_corner():
    rng = np.random.default_rng(3)
    dsd = DesignStructuredDecoder(DSDConfig())
    for _ in range(300):
        d = ofat_design(rng, int(rng.integers(2, 5)), extra=int(rng.integers(0, 2)))
        ys = list(rng.uniform(0, 100, d.n))
        p = prior_relative(ys, d.n)
        m, _ = design_centre(d, tiebreak=p)
        q = S.StaticQuestion.from_design(d, llm=ys, extra={"prior_rel": p, "centre_ind": (np.arange(d.n) == m) * 1.0})
        got = S.ARCGPStatic(S.corner_config("dsd_all", tau=0.2)).decide(q).choice
        assert got == dsd.decide(d, p).choice


def test_pbest_decision_runs_and_is_deterministic():
    rng = np.random.default_rng(4)
    d = ofat_design(rng, 3, extra=2)
    q = S.StaticQuestion.from_design(d, llm=rng.uniform(0, 100, d.n))
    cfg = S.StaticConfig(s=10, sigma=5, gate=0.5, alpha=3, beta=3, n_samples=2000)
    a = S.ARCGPStatic(cfg).decide(q, seed=5)
    b = S.ARCGPStatic(cfg).decide(q, seed=5)
    assert a.choice == b.choice and np.isclose(sum(a.scores), 1.0)


# ------------------------------------------------------------------------------------------------ table scope
def test_table_scope_puts_candidates_at_the_fixed_levels():
    v = lambda *xs: [(x, "") for x in xs]
    it = rxnopt.Item(id="q", subset="single_ref", doi="p", table_id="t", target_key=None,
                     varying_keys=["solvent", "reaction_temperature"], reactants=[], products=[], constant={},
                     fixed={"reaction_temperature": v("25 °C")},
                     options=[{"solvent": v("MeCN")}, {"solvent": v("DMF")}], rel=[1.0, 0.5], answer=[0],
                     refs=[{"conditions": {"solvent": [{"content": "MeCN"}], "reaction_temperature": [{"content": "60 °C"}]},
                            "outcome": {"yield": 40}},
                           {"conditions": {"solvent": [{"content": "DMF"}], "reaction_temperature": [{"content": "25 °C"}]},
                            "outcome": {"yield": 70}}])
    dq = S.compile_question(it, "question")
    dt = S.compile_question(it, "table")
    assert dq.factors == ("solvent",) and dt.factors == ("solvent", "reaction_temperature")
    assert dt.candidates[0]["reaction_temperature"] == dt.candidates[1]["reaction_temperature"]
    assert dt.observed[1].condition == dt.candidates[1]                  # the DMF row is exactly candidate 1
    assert dt.observed[0].condition != dt.candidates[0]                  # the MeCN row is at another temperature
    qt = S.StaticQuestion.from_design(dt)
    assert qt.factors == ("solvent", "reaction_temperature") and qt.K_pair.any()
