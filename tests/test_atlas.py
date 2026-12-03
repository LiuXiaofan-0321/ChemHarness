"""Tests for the separability atlas (scripts/arcgp/atlas.py): ANOVA part shares, Stage-1 variance-share summaries,
factor composition, crossed sub-grids of the static tables, and the delete-half jackknife interval."""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "arcgp"))
sys.path.insert(0, str(ROOT / "scripts" / "mech_role"))

import atlas as AT  # noqa: E402

from chemharness import arcgp as A  # noqa: E402


def planted(seed=0, C=18, shape=(6, 4)):
    """Factor 0's main effect is routed by attribute a (3 groups), factor 1's is universal; small interactions."""
    rng = np.random.default_rng(seed)
    B = A.AnovaBasis(shape, ["f0", "f1"])
    a = np.arange(C) % 3
    pa = rng.normal(size=(3, shape[0])) * 1.5
    p1 = rng.normal(size=shape[1]) * 1.2
    codes = B.codes
    Y = np.stack([pa[a[c]][codes[:, 0]] + p1[codes[:, 1]] + 0.15 * rng.normal(size=B.N) for c in range(C)])
    D = A.build_dictionary({"a": a.tolist(), "b": (np.arange(C) // 9).tolist()})
    return B, 50 + 10 * Y, D


def test_part_shares_sum_to_one_and_additive_grid_is_fully_main():
    B, Y, D = planted()
    Ys = A.prepare_sources(Y, B)[0]
    parts, S, term_of = AT.part_shares(Ys, B)
    assert parts == [(0,), (1,), (0, 1)] and term_of == [0, 1, 2]
    assert np.allclose(S.sum(1), 1.0)
    codes = B.codes
    add = np.stack([np.sin(codes[:, 0] + c) + np.cos(2 * codes[:, 1] - c) for c in range(4)])
    _, S2, _ = AT.part_shares(A.prepare_sources(add, B)[0], B)
    assert np.allclose(S2[:, 2], 0.0, atol=1e-12)


def test_term_summary_recovers_planted_routing_and_shares_sum_to_one():
    B, Y, D = planted()
    fit = AT.fit_table(Y, D, B, AT.cfg_of("v2"))
    for r in fit["terms"].values():
        assert abs(sum(r["kernel"].values()) - 1) < 1e-9
        assert abs(sum(r["group"].values()) - 1) < 1e-9
        assert abs(sum(r["group_prior"].values()) - 1) < 1e-9
        assert abs(sum(r["classes"].values()) - 1) < 1e-9 and r["kl"] >= 0
    g0, g1 = fit["terms"]["f0"], fit["terms"]["f1"]
    assert g0["kernel"]["a:a"] > 0.5 and g0["kernel"]["a:a"] > g0["kernel_prior"]["a:a"]
    assert g1["group"]["universal"] > 0.5
    assert g0["evidence"]["single_attribute"]["name"] == "route:a"
    comp = AT.composites(B, fit["terms"], fit["parts"], fit["S_tasks"].mean(0), fit["term_of"])
    for r in comp["factor"].values():
        assert abs(sum(r[k] for k in AT.COMP) - 1) < 1e-9
        assert 0.9 < r["phi"] <= 1.0
    t = comp["table"]
    assert abs(t["main"] + t["interaction"] - 1) < 1e-9
    assert abs(sum(t[k] for k in AT.COMP) - 1) < 1e-9


def test_crossed_subgrid_and_static_stats():
    lv = lambda s: (s,)  # noqa: E731
    # factor 0 levels x factor 1 (context): a 3 x 2 complete block plus an OFAT row
    cells = {(lv("x"), lv("c1")): [10.0], (lv("y"), lv("c1")): [20.0], (lv("z"), lv("c1")): [30.0],
             (lv("x"), lv("c2")): [15.0], (lv("y"), lv("c2")): [25.0], (lv("z"), lv("c2")): [35.0],
             (lv("x"), lv("c3")): [5.0, 7.0]}
    S, K, y = AT.crossed_subgrid(cells, ["f", "g"], 0)
    assert S == [lv("x"), lv("y"), lv("z")] and K == [(lv("c1"),), (lv("c2"),)]
    st = AT.subgrid_stats(y)
    assert abs(st["phi"] - 1) < 1e-12 and st["top1"] == 1.0 and st["null_phi"] == 0.5
    rev = AT.subgrid_stats(np.array([[10.0, 0.0], [0.0, 10.0]]))      # pure crossover interaction
    assert abs(rev["phi"]) < 1e-12 and rev["top1"] == 0.0 and rev["top1_chance"] == 0.5
    assert AT.crossed_subgrid({(lv("x"), lv("c1")): [1.0], (lv("y"), lv("c2")): [2.0]}, ["f", "g"], 0) is None
    nz = AT.replicate_noise({"t": {"cells": cells}})
    assert nz["groups"] == 1 and nz["df"] == 1 and abs(nz["sigma_sd"] - math.sqrt(2.0)) < 1e-12


def test_delete_half_jackknife_matches_bootstrap_for_a_mean():
    rng = np.random.default_rng(3)
    n = 40
    x = rng.normal(size=n)
    boot = np.array([x[rng.integers(0, n, n)].mean() for _ in range(4000)])
    m = math.ceil(n / 2)
    half = np.array([x[rng.choice(n, m, replace=False)].mean() for _ in range(4000)])
    lo, hi = AT.jack_ci(0.5, 0.5 + half - x.mean(), n)
    blo, bhi = np.percentile(boot, [2.5, 97.5])
    assert 0.8 < (hi - lo) / (bhi - blo) < 1.25
