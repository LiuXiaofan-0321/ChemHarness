"""Adapter: the choose() contract of policy_api.py on top of chemharness.ledger (Ledger + Exp3).

Used by load_policy("ledger") when chemharness.ledger does not define its own
make_policy()/choose(). Written against chemharness/ledger.py as of 2026-12-01
(Ledger(feature_fn, context_fn, scopes, use_prior_slope, min_obs, center), Ledger.obs
of Obs(feats, ctx, p, e, group, qid), Ledger.fit(), Ledger.predict_residual(item, n, p),
Exp3(arms, gamma, seed).pick()/update(reward)). If that API changes, this file is the
only place to update.

Mapping:
  option features phi_j  = indicator of every hierarchical key (except "all") and of every
                           categorical feature; the ridge penalty then shrinks fine keys toward
                           coarse ones, i.e. hierarchical pooling along the key path.
  scopes                 = ("global",): the hierarchy lives in the keys, not in item context.
  residual e             = outcome - prior from the memory records (bandit feedback, center=False).
  read-out               c_j = prior_j + kappa * e_hat_j, choose argmax.
  kappa                  = no-harm gate over {0, 0.5, 1}: EXP3 with reward = mean success of the
                           unit's queries (space "prob", MADE). In space "logit" (OC20-Dense) a
                           bounded per-unit reward is not observable without the hidden optimum, so
                           kappa is fixed (default 1.0) unless gate_logit="exp3".
The residual model is refit at the start of every unit while memory grows, and frozen
after freeze().
"""
from __future__ import annotations

import numpy as np

SKIP_CAT = {"reduced_formula", "adsorbate", "site_elements"}  # too specific to transfer


def phi(feat: dict) -> dict:
    d = {f"key:{k}": 1.0 for k in feat.get("keys", [])[1:]}
    for k, v in feat.get("cat", {}).items():
        if k not in SKIP_CAT:
            d[f"cat:{k}={v}"] = 1.0
    return d


class LedgerChooser:
    uses_memory = True

    def __init__(self, seed: int = 0, arms=(0.0, 0.5, 1.0), gamma: float = 0.1, min_obs: int = 30,
                 kappa_logit: float = 1.0, gate_logit: str = "fixed", **ledger_kwargs):
        from chemharness.ledger import Exp3, Ledger  # noqa: PLC0415

        self._Ledger, self._kw = Ledger, dict(ledger_kwargs, min_obs=min_obs)
        self.gate = Exp3(arms, gamma, seed)
        self.kappa_logit, self.gate_logit = kappa_logit, gate_logit
        self.L = None
        self.space = None
        self.frozen = False
        self._fitted_n = -1
        self._unit = None
        self._unit_succ: list[float] = []
        self.kappa = 0.0
        self.history_kappa: list[tuple[str, float]] = []

    def _make(self, space: str):
        self.space = space
        self.L = self._Ledger(feature_fn=lambda item, j: item["phi"][j], context_fn=lambda item: {},
                              scopes=("global",), center=False, use_prior_slope=(space == "prob"), **self._kw)

    def _refit(self, memory: list[dict]):
        from chemharness.ledger import Obs  # noqa: PLC0415

        self.L.obs = [Obs(phi(r["features"]), {}, float(r["prior"]), float(r["residual"]), str(r.get("unit")),
                          str(r.get("unit"))) for r in memory if r.get("residual") is not None]
        self.L.fit()
        self._fitted_n = len(memory)

    def _use_gate(self) -> bool:
        return self.space == "prob" or self.gate_logit == "exp3"

    def _end_unit(self):
        if self._unit is not None and self._use_gate() and self._unit_succ:
            self.gate.update(float(np.mean(self._unit_succ)))
        self._unit_succ = []

    def __call__(self, feats, priors, history) -> int:
        meta = history.get("meta", {})
        if self.L is None:
            self._make(meta.get("space", "prob"))
        unit = f"{meta.get('seed')}|{meta.get('unit')}"
        if unit != self._unit:
            self._end_unit()
            self._unit = unit
            mem = history.get("memory", [])
            self._mem_ref = mem  # the driver extends this same list after each write-phase unit
            if not self.frozen and len(mem) != self._fitted_n:
                self._refit(mem)
            self.kappa = self.gate.pick() if self._use_gate() else self.kappa_logit
            self.history_kappa.append((unit, self.kappa))
        p = np.asarray(priors, dtype=float)
        item = {"phi": [phi(f) for f in feats]}
        e_hat = self.L.predict_residual(item, len(feats), p)
        return int(np.argmax(p + self.kappa * np.asarray(e_hat)))

    def observe(self, record: dict) -> None:
        if record.get("success") is not None:
            self._unit_succ.append(float(bool(record["success"])))

    def freeze(self) -> None:
        mem = getattr(self, "_mem_ref", None)
        if self.L is not None and mem is not None and len(mem) != self._fitted_n:
            self._refit(mem)  # include the last write-phase unit before freezing
        self.frozen = True

    def state_dict(self) -> dict:
        eff = self.L.top_effects(20) if self.L is not None else []
        return {"adapter": "gpu_tasks.common.ledger_adapter.LedgerChooser", "space": self.space,
                "n_obs": len(self.L.obs) if self.L is not None else 0,
                "alpha": getattr(self.L, "alpha_", None) if self.L is not None else None,
                "gate_probs": self.gate.probs().tolist(), "kappa_trace_tail": self.history_kappa[-20:],
                "top_effects": eff}
