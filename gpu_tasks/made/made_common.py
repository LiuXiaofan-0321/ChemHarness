"""MADE plumbing shared by run_made.py and run_made_baseline.py.

* FrozenPhaseDiagramDataset: MADE's PhaseDiagramDataset, but read from the
  JSON files written once by prepare_made_data.py (instead of querying the
  live Materials Project API at every episode). This freezes the ground truth
  and H0 for the whole experiment.
* make_oracle: the paper's oracle (orb-v3-conservative-inf-omat, FIRE, fmax
  0.02, <=500 steps, relaxing cell) or MACE / a stub, with a persistent
  on-disk cache keyed by the exact input structure. The oracle is
  deterministic, so caching changes nothing except cost; it makes paired runs
  (same structure proposed under two policies) and episode restarts free.
* make_env: ConvexHullEnvironment with the settings of configs/environment/
  convex_hull.yaml plus the overrides used by scripts/run_baseline_experiments.py
  (budget 50, stability tolerance 0.1 eV/atom, max 20 atoms).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import logging
import math
import sqlite3
import sys
import threading
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))  # repo root, for gpu_tasks.* and chemharness.*

from pymatgen.analysis.phase_diagram import PDEntry, PhaseDiagram  # noqa: E402
from pymatgen.core import Composition, Structure  # noqa: E402

from made.data.chemical_system import PhaseDiagramDataset  # noqa: E402
from made.envs import ConvexHullEnvironment  # noqa: E402
from made.oracles.base import Oracle  # noqa: E402

from gpu_tasks.made.prototypes import structure_key  # noqa: E402

log = logging.getLogger("made_common")

ELEMENT_REFS = "data/2023-02-07-mp-elemental-reference-entries.json"  # relative to the MADE repo root


def system_id(elements: list[str]) -> str:
    return "-".join(sorted(elements))


def load_systems(path: Path, far_per_class: int = 5) -> dict[str, list[tuple[str, list[str]]]]:
    """Returns {"write": [(class, elements)...], "near": [...], "far": [...]} in a fixed order."""
    d = json.loads(Path(path).read_text())
    write = [(c, s) for c in ("ternary", "quaternary") for s in d["write"][c]]
    near = [("quinary", s) for s in d["near"]["quinary"]]
    idx = d["far_default_indices"] if far_per_class == 5 else list(range(far_per_class))
    far = [(c, d["far_full"][c][i]) for c in ("chalcogenide", "halide", "oxide") for i in idx]
    return {"write": write, "near": near, "far": far}


# --------------------------------------------------------------------------- dataset
class FrozenPhaseDiagramDataset(PhaseDiagramDataset):
    """PhaseDiagramDataset whose MP entries come from a frozen JSON file."""

    def __init__(self, elements: list[str], frozen_path: Path, thermo_types: list[str] | None = None):
        self.frozen_path = Path(frozen_path)
        super().__init__(elements=elements, thermo_types=thermo_types)

    def _load_dataset(self) -> PhaseDiagram:
        with gzip.open(self.frozen_path, "rt") as f:
            data = json.load(f)
        if sorted(data["elements"]) != sorted(self.elements):
            raise ValueError(f"{self.frozen_path} is for {data['elements']}, not {self.elements}")
        entries = [PDEntry(composition=Composition(e["composition"]), energy=float(e["energy"]),
                           attribute={"structure": e["structure"]}) for e in data["entries"]]
        log.info("Loaded %d frozen MP entries for %s", len(entries), "-".join(self.elements))
        return PhaseDiagram(entries)


def frozen_path(data_dir: Path, elements: list[str]) -> Path:
    return Path(data_dir) / f"{system_id(elements)}.json.gz"


# --------------------------------------------------------------------------- oracle
class _Cache:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), check_same_thread=False, timeout=120)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS oracle (key TEXT PRIMARY KEY, result TEXT, seconds REAL, ts REAL)")
        self.lock = threading.Lock()

    def get(self, key):
        with self.lock:
            row = self.db.execute("SELECT result, seconds FROM oracle WHERE key=?", (key,)).fetchone()
        return (json.loads(row[0]), row[1]) if row else (None, None)

    def put(self, key, result, seconds):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO oracle VALUES (?,?,?,?)",
                            (key, json.dumps(result), seconds, time.time()))
            self.db.commit()


class OracleStats:
    def __init__(self):
        self.calls = self.hits = 0
        self.seconds = 0.0

    def snapshot(self) -> dict:
        return {"calls": self.calls, "hits": self.hits, "seconds": round(self.seconds, 3),
                "relax_steps": sum(RELAX_STEPS), "relaxations": len(RELAX_STEPS)}


def attach_cache(oracle: Oracle, cache_path: Path, tag: str) -> OracleStats:
    """Wrap oracle.evaluate with a persistent cache. Returns live statistics."""
    cache, stats, inner = _Cache(cache_path), OracleStats(), oracle.evaluate

    def evaluate(structure: Structure) -> dict[str, Any]:
        key = hashlib.sha1(f"{tag}|{structure_key(structure)}".encode()).hexdigest()
        res, _ = cache.get(key)
        stats.calls += 1
        if res is not None:
            stats.hits += 1
            return res
        t0 = time.time()
        res = inner(structure)
        dt = time.time() - t0
        stats.seconds += dt
        res = {k: (float(v) if isinstance(v, (int, float)) else v) for k, v in res.items()}
        cache.put(key, res, dt)
        return res

    oracle.evaluate = evaluate  # type: ignore[method-assign]
    return stats


class StubOracle(Oracle):
    """Deterministic, instant stand-in for plumbing tests. Not a physical model.

    energy/atom = composition-weighted elemental reference + a pseudo-random
    formation energy in [-0.30, +0.25] eV/atom derived from the structure hash.
    """

    def __init__(self, element_reference_energies_path: str | None = None, **_):
        super().__init__(num_workers=1)
        self._ref: dict[str, float] = {}
        if element_reference_energies_path and Path(element_reference_energies_path).exists():
            raw = json.loads(Path(element_reference_energies_path).read_text())
            self._ref = {k: v["energy"] / v["composition"][k] for k, v in raw.items()}

    def _mu(self, el: str) -> float:
        return self._ref.get(el, -3.0)

    def evaluate(self, structure: Structure) -> dict[str, Any]:
        comp = structure.composition
        base = sum(comp.get_atomic_fraction(e) * self._mu(str(e)) for e in comp.elements)
        if len(comp.elements) == 1:
            ef = 0.0
        else:
            h = int(hashlib.sha1(structure_key(structure).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
            ef = -0.30 + 0.55 * h
        e = base + ef
        return {"energy": e * len(structure), "energy_per_atom": e, "natoms": len(structure),
                "formula": comp.formula}

    def get_element_reference_energy(self, symbol: str) -> float:
        return float(self._mu(symbol))

    def compute_elemental_energies_from_structures(self, pairs) -> dict[str, float]:
        out = {}
        for entry, _ in pairs:
            el = str(entry.composition.elements[0])
            out[el] = self._mu(el)
        self._ref.update(out)
        return out


RELAX_STEPS: list[int] = []  # optimizer steps of every relaxation actually run (for cost estimates)


def quiet_optimizers() -> None:
    """MADE's relax_structure builds FIRE/BFGS/LBFGS without logfile=None, which prints every step to stdout.
    Replace them (in MADE's module namespace only) by subclasses that log nothing and record the step count.
    The optimisation itself is unchanged."""
    import made.oracles.ase_potential as ap
    from ase.optimize import BFGS, FIRE, LBFGS

    def quiet(cls):
        class Q(cls):
            def __init__(self, *args, **kw):
                kw.setdefault("logfile", None)
                super().__init__(*args, **kw)

            def run(self, *args, **kw):
                out = super().run(*args, **kw)
                RELAX_STEPS.append(int(self.nsteps))
                return out

        Q.__name__ = cls.__name__
        return Q

    if not getattr(ap, "_chemharness_quiet", False):
        ap.FIRE, ap.BFGS, ap.LBFGS = quiet(FIRE), quiet(BFGS), quiet(LBFGS)
        ap._chemharness_quiet = True


def make_oracle(kind: str, made_root: Path, device: str = "auto", fmax: float = 0.02, steps: int = 500,
                cache_path: Path | None = None) -> tuple[Oracle, OracleStats | None, str]:
    quiet_optimizers()
    refs = str(Path(made_root) / ELEMENT_REFS)
    relax_kwargs = {"optimizer": "fire", "fmax": fmax, "steps": steps, "relax_unit_cell": True}
    if kind == "orb":
        from made.oracles import ORBOracle

        oracle = ORBOracle(model_name="orb-v3-conservative-inf-omat", device=device,
                           element_reference_energies_path=refs, relax=True, relax_kwargs=relax_kwargs)
        tag = f"orb-v3-conservative-inf-omat|fire|{fmax}|{steps}"
    elif kind == "mace":
        from made.oracles import MACEOracle

        oracle = MACEOracle(model_name="mp", model="medium", device=device,
                            element_reference_energies_path=refs, relax=True, relax_kwargs=relax_kwargs)
        tag = f"mace-mp-medium|fire|{fmax}|{steps}"
    elif kind == "stub":
        oracle = StubOracle(element_reference_energies_path=refs)
        tag = "stub-v1"
    else:
        raise ValueError(f"unknown oracle {kind}")
    stats = attach_cache(oracle, cache_path, tag) if cache_path else None
    return oracle, stats, tag


# --------------------------------------------------------------------------- env
def make_env(dataset, oracle, budget: int = 50, tol: float = 0.1, max_atoms: int = 20) -> ConvexHullEnvironment:
    return ConvexHullEnvironment(
        dataset=dataset, oracle=oracle, budget=budget,
        start_with_all_stable=True, compute_elemental_from_oracle=True,
        stability_tolerance=tol, include_near_stable_from_ground_truth=True,
        filter_by_smact=True, max_stoichiometry=max_atoms,
        structure_matcher_ltol=0.2, structure_matcher_stol=0.3, structure_matcher_angle_tol=5,
        structure_matcher_primitive_cell=True,
    )


CURVE_KEYS = ("queries_used", "num_newly_discovered_stable", "num_newly_discovered_structures",
              "novelty_stable_unique_novel_count", "novelty_stable_unique_novel_fraction",
              "num_correct_stable_structures", "recall_structure")


def compact_history(env: ConvexHullEnvironment) -> list[dict]:
    return [{k: m.get(k) for k in CURVE_KEYS} for m in env.get_metrics_history()]


def final_metrics(env: ConvexHullEnvironment) -> dict:
    m = env.get_latest_metrics()
    return {k: v for k, v in m.items() if isinstance(v, (int, float)) and not (isinstance(v, float) and math.isnan(v))}


def known_phases(env: ConvexHullEnvironment, tol: float) -> list[str]:
    from pymatgen.symmetry.analyzer import SpacegroupAnalyzer

    from made.utils.convex_hull_utils import extract_structure_from_entry

    out = []
    for e in env.get_stable_entries(epsilon=tol):
        s = extract_structure_from_entry(e)
        sg = "?"
        if s is not None:
            try:
                sg = SpacegroupAnalyzer(s, symprec=0.1).get_space_group_symbol()
            except Exception:  # noqa: BLE001
                pass
        out.append(f"{e.composition.reduced_formula} ({sg})")
    return sorted(set(out))
