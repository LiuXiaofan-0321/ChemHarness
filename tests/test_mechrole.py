"""Synthetic checks of chemharness.mechrole (no data, no LLM)."""
import sys
from itertools import product
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chemharness.mechrole import MechanisticRole, SimilarityStructure, profile_agreement, role_routing
from chemharness.structure import Campaign
from chemharness.types import Condition, Observation

L = [frozenset({f"L{i}"}) for i in range(6)]
B = [frozenset({f"B{i}"}) for i in range(4)]
GRID = [Condition((("ligand", l), ("base", b))) for l, b in product(L, B)]


def world(seed=0):
    """Two clusters of campaigns; ligand effects shared within a cluster, base effects shared by all."""
    rng = np.random.default_rng(seed)
    lig = {k: rng.normal(0, 1, len(L)) for k in ("x", "y")}
    bas = rng.normal(0, 1, len(B))
    camps = []
    for k, i in product(("x", "y"), range(4)):
        y = np.array([lig[k][L.index(c["ligand"])] + bas[B.index(c["base"])] for c in GRID])
        y = np.exp(y + 0.05 * rng.standard_normal(len(y)))
        name = f"{k}{i}"
        camps.append(Campaign(name, {"cluster": k}, [Observation(c, float(v), campaign=name) for c, v in zip(GRID, y)]))
    return camps


def test_role_routing_masks_by_attribute():
    camps = world()
    r = role_routing([MechanisticRole("ligand", "oxidative addition", "cluster"), MechanisticRole("base", "deprotonation", None)])
    w = r.weights(Campaign("t", {"cluster": "x"}), camps, ["ligand", "base"])
    assert all(w["ligand"][c.name] == (1.0 if c.attributes["cluster"] == "x" else 0.0) for c in camps)
    assert all(v == 1.0 for v in w["base"].values())


def test_similarity_structure_sharpens_informative_similarity():
    camps = world()
    sim = lambda a, b: 0.9 if a[0] == b[0] else 0.1  # noqa: E731
    s = SimilarityStructure(sim)
    w = s.weights(Campaign("x9", {"cluster": "x"}), camps, ["ligand", "base"])
    assert s.last_gamma and s.last_gamma > 0
    assert w["ligand"] == w["base"]                      # one weight per source, shared by all factors
    assert w["ligand"]["x0"] > w["ligand"]["y0"]


def test_profile_agreement_follows_shared_effects():
    camps = world()
    same = profile_agreement(camps[0].observations, camps[1].observations, "ligand")
    base = profile_agreement(camps[0].observations, camps[5].observations, "base")
    assert same > 0.9 and base > 0.9
