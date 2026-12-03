"""Tests for the v3 structure-space ablations (presets 'shared_support', 'shared_no_private', 'shared_tied';
ARCConfig.main_share / main_private / struct_loss) used by scripts/arcgp/ablation_shared.py."""
import itertools
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.special import logsumexp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chemharness import arcgp as A  # noqa: E402


def world(seed=0, C=13, shape=(6, 4, 3), noise=0.1):
    """Factor 0 routed by attribute a, factor 1 by attribute b, factor 2 pooled; interactions campaign-specific.
    The last campaign is the target."""
    rng = np.random.default_rng(seed)
    B = A.AnovaBasis(shape, [f"f{i}" for i in range(len(shape))])
    a = np.arange(C) % 3
    b = (np.arange(C) // 3) % 2
    pa = rng.normal(size=(3, shape[0])) * 1.5
    pb = rng.normal(size=(2, shape[1])) * 1.2 if len(shape) > 1 else None
    p2 = rng.normal(size=shape[-1]) if len(shape) > 2 else None
    codes = B.codes
    Y = np.zeros((C, B.N))
    for c in range(C):
        f = pa[a[c]][codes[:, 0]] + 0.3 * rng.normal(size=B.N)
        if pb is not None:
            f = f + pb[b[c]][codes[:, 1]]
        if p2 is not None:
            f = f + p2[codes[:, 2]]
        Y[c] = 50 + 10 * (f + noise * rng.normal(size=B.N))
    attrs = {"a": a.tolist(), "b": b.tolist()}
    X = rng.normal(size=(C, 3))
    sim = np.exp(-((X[:, None] - X[None]) ** 2).sum(-1) / 6)
    return B, Y, attrs, sim


def fit(name, shape=(6, 4, 3), held=None, seed=0, **kw):
    B, Y, attrs, sim = world(seed, shape=shape)
    C = len(Y)
    D = A.build_dictionary(attrs, sim).restrict(list(range(C - 1)), C - 1)
    arc = A.ARCGP(B, A.preset(name, **kw)).fit(Y[:-1], D, walk_cap=11, held=held)
    return B, Y, D, arc


def reference_v3_loss(arc, walk_cap):
    """The v3 walk-loss table exactly as written before the ablation options existed (loop over the first m - 1 main
    terms, vectorised over the last one)."""
    fits, held = arc.fits, arc.held
    E = len(fits)
    main = [e for e in range(E) if fits[e].term.kind == "main"]
    inter = [e for e in range(E) if fits[e].term.kind != "main"]
    n = len(held)
    near = np.stack([r["near"] for r in held])
    obs = np.stack([r["obs"] for r in held])
    MU = {}
    for e in main:
        MU[e] = np.stack([(r["terms"][e]["w"] @ r["terms"][e]["PY"])[A._align(fits[e].hyps, r["terms"][e]["names"])]
                          for r in held], 1)
    MT = [np.stack([A._bma(r["terms"][e], nonprivate=True)[0] for r in held]) for e in inter]
    taus = np.array(list(itertools.product([0, 1], repeat=len(inter))), int).reshape(2 ** len(inter), len(inter))
    Mtau = np.einsum("ti,ink->tnk", taus, np.stack(MT)) if inter else np.zeros((1, n, near.shape[1]))
    Hs = [len(fits[e].hyps) for e in main]
    loss = np.empty(Hs + [len(taus)])
    cap = float(walk_cap)
    for idx in itertools.product(*[range(h) for h in Hs[:-1]]):
        base = sum((MU[main[i]][k] for i, k in enumerate(idx)), np.zeros(near.shape))
        Am = base[None, None] + MU[main[-1]][:, None] + Mtau[None]
        loss[idx] = ((A.walk_steps(Am, near, obs, cap) - 1.0) / (cap - 1.0)).sum(-1)
    grids = np.array(list(itertools.product(*[range(h) for h in Hs], range(len(taus)))), int)
    lpm = [np.asarray(fits[e].log_prior, float) for e in main]
    lprior = sum(lpm[i][grids[:, i]] for i in range(len(main))) + len(inter) * np.log(0.5)
    return loss.reshape(-1), lprior


@pytest.fixture(scope="module")
def v3_three():
    return fit("v3")


def test_v3_path_is_bit_identical_to_the_original_loop(v3_three):
    B, Y, D, arc = v3_three
    loss, lprior = reference_v3_loss(arc, 11)
    dd = arc.decision
    assert np.array_equal(dd["loss"], loss) and np.array_equal(dd["log_prior"], lprior)
    assert np.array_equal(dd["log_w"], A.gibbs_weights(lprior, loss, A.eta_rule(len(loss), len(Y) - 1)))


def test_main_structures_counts_and_priors(v3_three):
    B, Y, D, arc = v3_three
    main = [f for f in arc.fits if f.term.kind == "main"]
    hyps, lps = [f.hyps for f in main], [f.log_prior for f in main]
    H, m = len(hyps[0]), len(main)
    cases = {("none", True): H ** m, ("none", False): (H - 1) ** m, ("support", True): (H - 1) * (2 ** m - 1) + 1,
             ("support", False): H, ("tied", False): H}
    for (share, pv), R in cases.items():
        rows, lp = A.main_structures(A.preset("v3", main_share=share, main_private=pv), hyps, lps)
        assert rows.shape == (R, m) and len(np.unique(rows, axis=0)) == R
        assert np.isclose(np.exp(logsumexp(lp)), 1.0)                     # a proper prior
        assert np.array_equal(rows, rows[np.lexsort(rows.T[::-1])])       # product (lexicographic) order
        ip = next(i for i, h in enumerate(hyps[0]) if h.private)
        if share != "none":
            for r in rows:                                                # one common support among non-private terms
                assert len({k for k in r if k != ip}) <= 1
                if not pv:
                    assert len(set(r)) == 1
        if not pv and share == "none":
            assert (rows != ip).all()
    # the per-term private option keeps the lattice's marginal prior of 'private' for every main term
    rows, lp = A.main_structures(A.preset("shared_support"), hyps, lps)
    ip = next(i for i, h in enumerate(hyps[0]) if h.private)
    for i in range(m):
        assert np.isclose(np.exp(lp)[rows[:, i] == ip].sum(), np.exp(lps[i][ip]))


def test_shared_space_is_a_subset_of_v3_with_equal_losses(v3_three):
    B, Y, D, arc = v3_three
    full = {}
    dd = arc.decision
    main = [e for e, f in enumerate(arc.fits) if f.term.kind == "main"]
    Hs = [len(arc.fits[e].hyps) for e in main]
    nt = dd["K"] // int(np.prod(Hs))
    grid = np.array(list(itertools.product(*[range(h) for h in Hs], range(nt))), int)
    for g, lo in zip(grid, dd["loss"]):
        full[tuple(g)] = lo
    for name in ("shared_support", "shared_no_private"):
        sh = A.ARCGP(B, A.preset(name)).fit(Y[:-1], D, walk_cap=11, held=arc.held)
        rows, _ = A.main_structures(sh.cfg, [arc.fits[e].hyps for e in main], [arc.fits[e].log_prior for e in main])
        g2 = np.concatenate([np.repeat(rows, nt, 0), np.tile(np.arange(nt), len(rows))[:, None]], 1)
        assert sh.decision["K"] == len(g2)
        assert np.array_equal(sh.decision["loss"], np.array([full[tuple(g)] for g in g2]))
        assert np.isclose(sh.decision["eta"], A.eta_rule(len(g2), len(Y) - 1))
        tm = sh.target_model(np.arange(B.N))
        for s in range(tm.n_structures):
            nm = tm.structure_names(s)
            sup = {nm[f"f{i}"] for i in range(3)} - {"private"}
            assert len(sup) <= 1
            if name == "shared_no_private" and s != tm.bottom:
                assert len({nm[f"f{i}"] for i in range(3)}) == 1
        assert np.isclose(sh.decision["common_np_mass"], 1.0)
        if name == "shared_no_private":
            assert np.isclose(sh.decision["common_mass"], 1.0)
    assert 0.0 <= dd["common_np_mass"] <= 1.0 and dd["prior_common_mass"] < dd["prior_common_np_mass"] < 1.0
    H = Hs[0]
    p0 = np.exp(arc.fits[main[0]].log_prior)
    assert np.isclose(dd["prior_common_mass"], np.sum(p0 ** 3)) and H == len(p0)


def test_tied_fit_one_term_is_term_fit_and_ties_weights():
    B, Y, D, arc = fit("v2", gate="none")
    f = arc.fits[0]
    W = arc.PY[0] @ arc.PY[0].T
    tf = A.tied_fit([f.term], f.hyps, [W], arc.dictionary, arc.C)
    assert np.allclose(tf["log_ev"], f.log_ev, rtol=0, atol=1e-10)
    assert np.allclose(tf["w"], f.w_bar, atol=1e-10) and np.allclose(tf["v"][:, 0], f.v_bar, atol=1e-10)
    # several terms: the private support has one node, so its tied evidence is the sum of the per-term evidences
    main = [g for g in arc.fits if g.term.kind == "main"]
    tf3 = A.tied_fit([g.term for g in main], main[0].hyps, [arc.PY[e] @ arc.PY[e].T for e in range(3)],
                     arc.dictionary, arc.C)
    ip = next(i for i, h in enumerate(main[0].hyps) if h.private)
    assert np.isclose(tf3["log_ev"][ip], sum(g.log_ev[ip] for g in main))
    assert tf3["w"].shape == (len(main[0].hyps), arc.C) and tf3["v"].shape == (len(main[0].hyps), 3)
    # the tied evidence of a support never exceeds the product of the per-term evidences by more than the node count
    for i in range(len(main[0].hyps)):
        assert tf3["log_ev"][i] <= sum(g.log_ev[i] for g in main) + 2 * np.log(len(main[0].hyps[i].nodes)) + 1e-9


def test_shared_tied_plan_has_identical_main_weights(v3_three):
    B, Y, D, arc = v3_three
    st = A.ARCGP(B, A.preset("shared_tied")).fit(Y[:-1], D, walk_cap=11, held=arc.held)
    pl = st.plan
    assert np.array_equal(pl.w[0], pl.w[1]) and np.array_equal(pl.w[0], pl.w[2])
    assert not np.array_equal(arc.plan.w[0], arc.plan.w[1])
    assert st.decision["K"] == len(arc.fits[0].hyps) * 2 ** 4
    with pytest.raises(ValueError):
        A.ARCGP(B, A.preset("v3", main_share="tied")).fit(Y[:-1], D, walk_cap=11, held=arc.held)


def test_single_factor_tables_reduce_to_v3_exactly():
    """m = 1: every common-support ablation is v3 (same structures, priors, losses, weights and Stage-2 plan)."""
    B, Y, D, v3 = fit("v3", shape=(12,))
    tm0 = v3.target_model(np.arange(B.N))
    for name in ("shared_support", "shared_no_private", "shared_tied"):
        arc = A.ARCGP(B, A.preset(name)).fit(Y[:-1], D, walk_cap=11, held=v3.held)
        for k in ("loss", "log_prior", "log_w"):
            assert np.array_equal(arc.decision[k], v3.decision[k]), (name, k)
        assert np.array_equal(arc.plan.grid, v3.plan.grid) and np.array_equal(arc.plan.w[0], v3.plan.w[0])
        assert np.array_equal(arc.target_model(np.arange(B.N)).prior_mean(), tm0.prior_mean())


def test_evidence_loss_gives_the_stage1_posterior(v3_three):
    """struct_loss='evidence' with eta = 1 is Bayes on the structure space: main-term marginals = Stage-1 evidence
    posteriors; interaction P(transfer) = sigmoid(log BMA evidence of the non-private supports - log evidence private)."""
    B, Y, D, arc = v3_three
    ev = A.ARCGP(B, A.preset("v3", struct_loss="evidence")).fit(Y[:-1], D, walk_cap=11, held=arc.held)
    dd = ev.decision
    assert dd["eta"] == 1.0 and np.array_equal(dd["loss"], arc.decision["loss"])     # walk loss still reported
    for f in ev.fits:
        mg = dd["marginals"][f.term.name]
        if f.term.kind == "main":
            assert np.allclose([mg[h.name] for h in f.hyps], f.post, atol=1e-10)
        else:
            pv = np.array([h.private for h in f.hyps])
            lpn = np.where(pv, -np.inf, f.log_prior)
            lt = logsumexp(lpn + f.log_ev) - logsumexp(lpn)
            assert np.isclose(mg["transfer"], 1.0 / (1.0 + np.exp(f.log_ev[pv][0] - lt)), atol=1e-10)
    # the routed factors' evidence posteriors put their mass on supports containing their attribute
    assert "a" in dd["map"]["f0"].split(":")[-1].split("+") and "b" in dd["map"]["f1"].split(":")[-1].split("+")
    sh = A.ARCGP(B, A.preset("shared_tied", struct_loss="evidence")).fit(Y[:-1], D, walk_cap=11, held=arc.held)
    assert np.isclose(np.exp(sh.decision["log_w"]).sum(), 1.0) and sh.decision["eta"] == 1.0


def test_no_private_v3_and_main_only():
    B, Y, D, arc = fit("v3", shape=(6, 4))
    npv = A.ARCGP(B, A.preset("v3", main_private=False)).fit(Y[:-1], D, walk_cap=11, held=arc.held)
    H = len(arc.fits[0].hyps)
    assert npv.decision["K"] == (H - 1) ** 2 * 2
    assert all(v < 1e-12 for v in [npv.decision["marginals"][t]["private"] for t in ("f0", "f1")])
    mo = A.ARCGP(B, A.preset("v3", terms="main")).fit(Y[:-1], D, walk_cap=11, held=arc.held)
    assert mo.decision["K"] == H ** 2 and mo.decision["marginals"]["f0 x f1"]["private"] == 1.0
