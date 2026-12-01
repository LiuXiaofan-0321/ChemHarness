"""Synthetic checks of chemharness.interaction and chemharness.trust (no data, no LLM)."""
import sys
from itertools import product
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chemharness.interaction import (AllPairs, DataSelectedPairs, DeclaredPairs, GatedPairs, InteractionHarness,  # noqa: E402
                                     NoPairs, PairRoutedTransfer, pair_interactions)
from chemharness.structure import Campaign, UniformStructure  # noqa: E402
from chemharness.trust import ClaimTrust, TrustWeightedPairs, TrustWeightedStructure  # noqa: E402
from chemharness.types import Condition, Observation  # noqa: E402

FACTORS = ["a", "b", "c"]
LV = {f: [frozenset({f"{f}{i}"}) for i in range(4)] for f in FACTORS}
GRID = [Condition(tuple(zip(FACTORS, x))) for x in product(*(LV[f] for f in FACTORS))]


def world(n=6, seed=0):
    """Shared a x b interaction across campaigns, campaign-specific main effects, no a x c / b x c interaction."""
    rng = np.random.default_rng(seed)
    ab = rng.normal(0, 1, (4, 4))
    camps = []
    for k in range(n):
        me = {f: rng.normal(0, 0.3, 4) for f in FACTORS}
        y = []
        for c in GRID:
            i = {f: LV[f].index(c[f]) for f in FACTORS}
            y.append(sum(me[f][i[f]] for f in FACTORS) + ab[i["a"], i["b"]] + 0.05 * rng.standard_normal())
        y = np.exp(np.array(y))
        camps.append(Campaign(f"s{k}", {"g": "x" if k % 2 else "y"},
                              [Observation(c, float(v), campaign=f"s{k}") for c, v in zip(GRID, y)]))
    return camps


def test_pair_transfer_and_data_selection():
    cs = world()
    target, sources = cs[0], cs[1:]
    sel = DataSelectedPairs(AllPairs(), min_sources=2)
    pw = sel.pair_weights(target, sources, FACTORS)
    assert ("a", "b") in pw and ("a", "c") not in pw and ("b", "c") not in pw
    true = pair_interactions(target.observations, FACTORS, [("a", "b")])[("a", "b")]
    pred = PairRoutedTransfer.from_campaigns(sources, FACTORS).prior(GRID, pw)
    y = np.array([true[(c["a"], c["b"])] for c in GRID])
    assert np.corrcoef(pred, y)[0, 1] > 0.8
    assert DataSelectedPairs(AllPairs(), min_sources=2).pair_weights(target, sources[:1], FACTORS) == {}


def test_gated_pairs_rejects_wrong_declaration():
    cs = world(seed=1)
    gp = GatedPairs(DeclaredPairs({("b", "c"): None}), fallback=DataSelectedPairs(AllPairs()))
    pw = gp.pair_weights(cs[0], cs[1:], FACTORS)
    assert ("a", "b") in pw and ("b", "c") not in pw


def test_interaction_harness_default_form_and_trust_moves():
    cs = world(seed=2)
    h = InteractionHarness(structure=UniformStructure(), pair_oracle=DeclaredPairs({("a", "b"): None}), default_form="pairs")
    assert h.select_form(cs[1:3], FACTORS)[0] == "pairs"
    p = h.transfer_prior(cs[0], GRID, cs[1:3], FACTORS, "pairs")
    assert p.shape == (len(GRID),)
    tr = ClaimTrust()
    for _ in range(5):
        tr.update(("pair", ("a", "b")), 0.6, 0.0)
        tr.update(("factor", "a"), 0.1, 0.7)
    assert tr.trust(("pair", ("a", "b"))) > 0.9 and tr.trust(("factor", "a")) < 0.1
    tw = TrustWeightedPairs(DeclaredPairs({("a", "b"): None}), NoPairs(), tr)
    pw = tw.pair_weights(cs[0], cs[1:], FACTORS)
    assert ("a", "b") in pw and 0.9 < tw.last_shrink[("a", "b")] <= 1.0
    W = TrustWeightedStructure(UniformStructure(), UniformStructure(), tr).weights(cs[0], cs[1:], FACTORS)
    assert abs(sum(W["a"].values()) - 1.0) < 1e-9
