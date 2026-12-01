"""Synthetic checks of the memory, structure and acquisition layers (no data, no LLM)."""
import sys
from itertools import product
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chemharness.acquire import SequentialPlanner
from chemharness.harness import ChemHarness
from chemharness.memory import AdmissionError, ExperimentLedger, FactorRoutedTransfer, main_effects
from chemharness.structure import AttributeRouting, Campaign, DataLearnedStructure, UniformStructure
from chemharness.types import Condition, Observation

FACTORS = ["ligand", "base"]
L = [frozenset({f"L{i}"}) for i in range(6)]
B = [frozenset({f"B{i}"}) for i in range(5)]
GRID = [Condition((("ligand", l), ("base", b))) for l, b in product(L, B)]


def make_world(seed=0):
    """Ligand effects depend on attribute 'lg', base effects on attribute 'nu' (a routed world)."""
    rng = np.random.default_rng(seed)
    lig = {a: rng.normal(0, 1, len(L)) for a in ("Cl", "Br", "I")}
    bas = {a: rng.normal(0, 1, len(B)) for a in ("acid", "pin", "bf3")}
    camps = []
    for lg, nu in product(lig, bas):
        y = np.array([lig[lg][L.index(c["ligand"])] + bas[nu][B.index(c["base"])] for c in GRID])
        y = y + 0.1 * rng.standard_normal(len(y))
        y = np.exp(y)                                  # positive "yields"
        obs = [Observation(c, float(v), campaign=f"{lg}|{nu}") for c, v in zip(GRID, y)]
        camps.append(Campaign(f"{lg}|{nu}", {"lg": lg, "nu": nu}, obs))
    return camps


def spearman(a, b):
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return np.corrcoef(ra, rb)[0, 1]


def test_ledger_admits_measurements_only():
    led = ExperimentLedger()
    led.admit(Observation(GRID[0], 42.0, campaign="c"), kind="measured")
    with pytest.raises(AdmissionError):
        led.admit(Observation(GRID[1], 50.0, campaign="c"), kind="llm_solution")
    with pytest.raises(AdmissionError):
        led.admit(Observation(GRID[1], float("nan"), campaign="c"))
    assert len(led) == 1


def test_routing_beats_uniform_and_data_learns_it():
    camps = make_world()
    target, sources = camps[4], [c for c in camps if c.name != camps[4].name]
    truth = np.array([o.value for o in target.observations])
    transfer = FactorRoutedTransfer({s.name: main_effects(s.observations, FACTORS) for s in sources})
    rule = AttributeRouting({"ligand": "lg", "base": "nu"})
    r_uniform = spearman(transfer.prior(GRID, UniformStructure().weights(target, sources, FACTORS)), truth)
    r_rule = spearman(transfer.prior(GRID, rule.weights(target, sources, FACTORS)), truth)
    learned = DataLearnedStructure(["lg", "nu"]).weights(target, sources, FACTORS)
    r_learned = spearman(transfer.prior(GRID, learned), truth)
    assert r_rule > r_uniform + 0.1
    assert r_learned > r_uniform + 0.1


def test_planner_with_good_prior_is_faster():
    camps = make_world(1)
    target, sources = camps[0], camps[1:]
    truth = np.array([o.value for o in target.observations])
    best = truth.max()
    steps = {}
    for name, oracle in {"uniform": UniformStructure(), "rule": AttributeRouting({"ligand": "lg", "base": "nu"})}.items():
        h = ChemHarness(structure=oracle)
        tr = h.optimise(Campaign(target.name, target.attributes), GRID, lambda j: float(truth[j]), sources, FACTORS,
                        budget=20)
        steps[name] = tr.steps_to(0.95 * best, censor=21)
        assert len(h.ledger) == len(tr.picks)          # every experiment was written to memory
    assert steps["rule"] <= steps["uniform"]


def test_structure_gate_rejects_wrong_routing_and_keeps_right_one():
    from chemharness.structure import FlatAttributeStructure, GatedStructure
    camps = make_world(2)
    target, sources = camps[0], camps[1:]
    wrong = AttributeRouting({"ligand": "nu", "base": "lg"})        # a confident but wrong "LLM" routing
    right = AttributeRouting({"ligand": "lg", "base": "nu"})
    flat = FlatAttributeStructure(["lg", "nu"])
    g_wrong = GatedStructure(wrong, fallback=flat)
    g_wrong.weights(target, sources, FACTORS)
    assert all(v[0] == "reject" for v in g_wrong.verdicts[target.name].values())
    g_right = GatedStructure(right, fallback=flat)
    g_right.weights(target, sources, FACTORS)
    assert all(v[0] == "accept" for v in g_right.verdicts[target.name].values())


def test_corrector_is_shift_invariant():
    from chemharness.memory import OnlineCorrector
    rng = np.random.default_rng(0)
    prior = rng.normal(size=len(GRID))
    meas = {i: float(v) for i, v in zip(range(0, 12, 2), rng.normal(size=6))}
    c = OnlineCorrector(GRID)
    a = c.correct(prior, meas)
    b = c.correct(prior, {k: v - 0.7 for k, v in meas.items()})
    assert np.allclose(np.argsort(a), np.argsort(b)) and np.allclose(a - a.mean(), b - b.mean(), atol=1e-9)
