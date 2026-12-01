"""The decision-policy contract shared by the MADE and OC20-Dense drivers.

A policy is any callable

    choose(candidates_features, prior_scores, history) -> int

that returns the index (into the two lists) of the candidate to send to the
oracle next. The drivers call it once per oracle query.

candidates_features : list[dict], one per candidate, each with
    "keys": list[str]  hierarchical pooling keys, coarse -> fine
                       (e.g. ["all", "fam=fcc", "fam=fcc|grp=alkali+p_metal", ...]).
                       The finest keys are the most specific; a ledger pools
                       residuals along this path.
    "cat":  dict[str, str]    categorical features
    "num":  dict[str, float]  numeric features
prior_scores : list[float], the frozen prior's prediction for each candidate,
    expressed in the task's outcome space (higher = better):
      MADE      space="prob":  p_stable from the LLM, in [0, 1];
                the prior choice distribution is p0 proportional to the score.
      OC20Dense space="logit": -E_ml_ads / tau (tau in history["meta"]);
                the prior choice distribution is p0 = softmax(score).
history : dict with
    "memory":  list[record]  outcomes from earlier units (the write stream).
                             In the test phase this list is frozen.
    "episode": list[record]  outcomes already observed in the current unit.
    "meta":    dict          task, space, tau, phase ("write"/"test"), unit id,
                             budget_left, seed, policy name.

record : dict with
    "features": dict as above
    "prior":    float        prior score of the queried candidate (same space)
    "outcome":  float|None   observed outcome in the same space
                             (MADE: 1.0 if stable & novel & unique else 0.0;
                              OC20Dense: -E_dft_ads / tau; None if the DFT
                              relaxation was invalid / anomalous)
    "residual": float|None   outcome - prior
    "success":  bool         task-level success of this query
    "unit":     str          system id
    plus task-specific extras (ignored by policies).

Optional hooks on the policy object (called if present):
    observe(record)   after every oracle result (write and test phase)
    freeze()          once, when the write stream ends
    state_dict()      JSON-serialisable state saved next to the results

The real Delta-Ledger lives in chemharness/ledger.py. `load_policy("ledger")`
imports it and accepts either a `make_policy(**kwargs)` factory or a plain
`choose` function from that module.
"""
from __future__ import annotations

import importlib
import inspect
import math
from typing import Any, Callable

PolicyFn = Callable[[list, list, dict], int]


class Policy:
    """Uniform wrapper around a user policy (callable or object with hooks)."""

    def __init__(self, name: str, impl: Any, uses_memory: bool):
        self.name = name
        self.impl = impl
        self.uses_memory = uses_memory

    def __call__(self, feats: list[dict], priors: list[float], history: dict) -> int:
        if not feats:
            raise ValueError("choose() called with no candidates")
        j = self.impl(feats, priors, history)
        try:
            j = int(j)
        except (TypeError, ValueError) as e:  # noqa: PERF203
            raise TypeError(f"policy {self.name} returned non-integer {j!r}") from e
        if not 0 <= j < len(feats):
            raise IndexError(f"policy {self.name} returned index {j} for {len(feats)} candidates")
        return j

    def observe(self, record: dict) -> None:
        fn = getattr(self.impl, "observe", None)
        if callable(fn):
            fn(record)

    def freeze(self) -> None:
        fn = getattr(self.impl, "freeze", None)
        if callable(fn):
            fn()

    def state_dict(self) -> dict:
        fn = getattr(self.impl, "state_dict", None)
        return fn() if callable(fn) else {}


def _resolve(spec: str):
    mod, _, attr = spec.partition(":")
    m = importlib.import_module(mod)
    return getattr(m, attr) if attr else m


def load_policy(spec: str, seed: int = 0, **kwargs) -> Policy:
    """Build a policy from a short name or "package.module:attr".

    Short names: greedy (stateless prior argmax), random, toy_ledger (stand-in),
    ledger (chemharness.ledger). A class or factory is instantiated with
    **kwargs (and seed= if it accepts it); a plain function is used as is.
    """
    from . import policies as P

    if spec == "greedy":
        return Policy("greedy", P.greedy_prior, uses_memory=False)
    if spec == "random":
        return Policy("random", P.RandomPolicy(seed=seed), uses_memory=False)
    if spec == "toy_ledger":
        return Policy("toy_ledger", P.ToyResidualLedger(seed=seed, **kwargs), uses_memory=True)
    if spec == "ledger":
        m = importlib.import_module("chemharness.ledger")
        if hasattr(m, "make_policy"):
            impl = _call_with_supported(m.make_policy, seed=seed, **kwargs)
        elif hasattr(m, "choose"):
            impl = m.choose
        elif hasattr(m, "Ledger") and hasattr(m, "Exp3"):
            from .ledger_adapter import LedgerChooser  # adapter onto the module's Ledger + Exp3 classes

            impl = _call_with_supported(LedgerChooser, seed=seed, **kwargs)
        else:
            raise ImportError("chemharness.ledger must define make_policy(**kwargs), choose(...), "
                              "or the Ledger and Exp3 classes")
        return Policy("ledger", impl, uses_memory=True)
    obj = _resolve(spec)
    if inspect.isclass(obj):
        impl = _call_with_supported(obj, seed=seed, **kwargs)
    elif callable(obj) and kwargs:
        impl = _call_with_supported(obj, seed=seed, **kwargs)
    else:
        impl = obj
    uses_memory = bool(getattr(impl, "uses_memory", True))
    return Policy(spec.split(":")[-1], impl, uses_memory=uses_memory)


def _call_with_supported(fn, **kwargs):
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return fn(**kwargs)
    if any(p.kind == p.VAR_KEYWORD for p in sig.parameters.values()):
        return fn(**kwargs)
    return fn(**{k: v for k, v in kwargs.items() if k in sig.parameters})


def make_record(features: dict, prior: float, outcome: float | None, success: bool, unit: str,
                **extra) -> dict:
    residual = None if outcome is None or prior is None else float(outcome) - float(prior)
    rec = {"features": features, "prior": None if prior is None else float(prior),
           "outcome": None if outcome is None else float(outcome), "residual": residual,
           "success": bool(success), "unit": unit}
    rec.update(extra)
    return rec


def softmax(xs: list[float]) -> list[float]:
    m = max(xs)
    es = [math.exp(x - m) for x in xs]
    s = sum(es)
    return [e / s for e in es]
