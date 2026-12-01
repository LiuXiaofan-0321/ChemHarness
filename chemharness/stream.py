"""Task-stream simulation on RxnOptBench for Δ-Ledger and ledger-style controls.

Protocol
* An episode = one paper (all its questions). Questions inside an episode are answered
  before any of the paper's outcomes are revealed.
* Write stream: training papers, ordered by publication date (or a seeded shuffle).
  After each episode the screening outcomes are revealed (feedback="full": every option of
  every question; feedback="bandit": only the option chosen) and the ledger is refit.
* Frozen test: after the write stream the ledger is frozen and evaluated on
  H_near (held-out papers from transformation classes seen during writing) and
  H_far (papers whose dominant transformation class never appears in the write stream).
* Everything is paired: the stateless prior answers the same questions.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import rxnopt
from .ledger import Exp3, Hedge, Ledger, prior_relative

ROOT = Path(__file__).resolve().parents[1]
PRIORS = ROOT / "runs" / "priors"
DATES = ROOT / "data" / "derived" / "paper_dates.json"


def load_prior(tag: str) -> dict[str, list[float] | None]:
    out = {}
    for line in open(PRIORS / f"{tag}.jsonl"):
        r = json.loads(line)
        ys = r["yields"]
        b = r.get("best")
        if ys and b is not None and 0 <= b < len(ys) and ys[b] == max(ys):
            ys = list(ys)
            ys[b] += 1e-6  # break ties at the top with the model's own stated choice
        out[r["id"]] = ys
    return out


def paper_dates() -> dict[str, str]:
    d = json.loads(DATES.read_text()) if DATES.exists() else {}
    out = {}
    for k, v in d.items():
        if not v:
            continue
        cands = [x for x in (v.get("online"), v.get("issued"), v.get("created"), v.get("print")) if x]
        full = [x for x in cands if len(x) >= 7]
        out[k] = min(full) if full else (cands[0] if cands else "2025")
    return out


def _h(s: str) -> float:
    return int(hashlib.sha256(s.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


@dataclass
class Split:
    write: list[str]
    near: list[str]
    far: list[str]
    far_classes: list[str]


def paper_class(items) -> dict[str, str]:
    by = defaultdict(Counter)
    for it in items:
        by[it.doi][it.tax.get("primary", "NA")] += 1
    return {d: c.most_common(1)[0][0] for d, c in by.items()}


def make_splits(items, n_rot: int = 3, far_frac: float = 0.25, near_frac: float = 0.15) -> list[Split]:
    """Rotating held-out transformation classes (paper level), plus near-held-out papers."""
    pc = paper_class(items)
    count = Counter()
    for it in items:
        count[pc[it.doi]] += 1
    classes = sorted(count, key=lambda c: -count[c])
    total = sum(count.values())
    # greedy balanced assignment of classes to rotations
    groups = [[] for _ in range(n_rot)]
    load = [0] * n_rot
    for c in classes:
        g = int(np.argmin(load))
        groups[g].append(c)
        load[g] += count[c]
    splits = []
    papers = sorted(pc)
    for g in range(n_rot):
        # take classes of group g until ~far_frac of items
        far_cls, acc = [], 0
        for c in sorted(groups[g], key=lambda c: -count[c]):
            if acc + count[c] <= far_frac * total * 1.2 or not far_cls:
                far_cls.append(c)
                acc += count[c]
        far = [p for p in papers if pc[p] in far_cls]
        rest = [p for p in papers if pc[p] not in far_cls]
        near = [p for p in rest if _h(f"near|{g}|{p}") < near_frac]
        write = [p for p in rest if p not in set(near)]
        splits.append(Split(write, near, far, far_cls))
    return splits


def order_papers(papers: list[str], dates: dict[str, str], order: str) -> list[str]:
    if order == "date":
        return sorted(papers, key=lambda p: (dates.get(p, "2025"), p))
    rng = np.random.default_rng(int(order.replace("shuffle", "") or 0) + 1)
    p = list(papers)
    rng.shuffle(p)
    return p


def _choose(p: np.ndarray, r: np.ndarray, kappa: float) -> int:
    c = p + kappa * r
    return int(np.argmax(c + 1e-9 * np.arange(len(c))[::-1]))  # ties -> lower index


def run_stream(items, prior: dict, feature_fn, context_fn, split: Split, *, order: str = "date",
               feedback: str = "full", arms=(0.0, 0.5, 1.0), lambdas=None, use_prior: bool = True,
               refit_every: int = 1, base_alpha: float | None = None, seed: int = 0) -> dict:
    """Returns per-item records for the write stream (online) and the frozen test sets."""
    dates = paper_dates()
    by_paper = defaultdict(list)
    for it in items:
        by_paper[it.doi].append(it)
    led = Ledger(feature_fn=feature_fn, context_fn=context_fn, lambdas=lambdas, use_prior_slope=use_prior,
                 center=(feedback == "full"))
    gate = Hedge(arms) if feedback == "full" else Exp3(arms, seed=seed)
    online = []
    for ep, paper in enumerate(order_papers(split.write, dates, order)):
        eps_items = by_paper[paper]
        arm_rewards = np.zeros(len(arms))
        kappa = gate.pick()
        for it in eps_items:
            p = prior_relative(prior.get(it.id), it.n) if use_prior else np.full(it.n, 0.5)
            r = led.predict_residual(it, it.n, p)
            ch = {a: _choose(p, r, a) for a in arms}
            j = ch[kappa]
            rec = {"id": it.id, "paper": paper, "ep": ep, "subset": it.subset, "kappa": kappa,
                   "prior_choice": ch[0.0], "choice": j, "acc_prior": int(ch[0.0] in it.answer),
                   "acc": int(j in it.answer), "util_prior": it.rel[ch[0.0]], "util": it.rel[j]}
            online.append(rec)
            for ai, a in enumerate(arms):
                arm_rewards[ai] += it.rel[ch[a]]
            js = list(range(it.n)) if feedback == "full" else [j]
            led.add(it, js, it.rel, p, group=paper)
        if feedback == "full":
            gate.update(list(arm_rewards / max(len(eps_items), 1)))
        else:
            gate.update(float(arm_rewards[list(arms).index(kappa)] / max(len(eps_items), 1)))
        if (ep + 1) % refit_every == 0:
            led.fit(base_alpha)
    led.fit(base_alpha)
    final_kappa = gate.pick()

    def evaluate(papers):
        out = []
        for paper in papers:
            for it in by_paper[paper]:
                p = prior_relative(prior.get(it.id), it.n) if use_prior else np.full(it.n, 0.5)
                r = led.predict_residual(it, it.n, p)
                rec = {"id": it.id, "paper": paper, "subset": it.subset}
                for a in arms:
                    j = _choose(p, r, a)
                    rec[f"acc@{a}"] = int(j in it.answer)
                    rec[f"util@{a}"] = it.rel[j]
                jg = _choose(p, r, final_kappa)
                rec["acc_gate"] = int(jg in it.answer)
                rec["util_gate"] = it.rel[jg]
                out.append(rec)
        return out

    return {"online": online, "near": evaluate(split.near), "far": evaluate(split.far),
            "final_kappa": final_kappa, "n_obs": len(led.obs), "top_effects": led.top_effects(40)}


def paired_ci(recs: list[dict], a: str, b: str, by: str = "paper", n_boot: int = 2000, seed: int = 0):
    """Mean of (a - b) with a paper-clustered bootstrap 95% CI."""
    if not recs:
        return float("nan"), (float("nan"), float("nan")), 0
    groups = defaultdict(list)
    for r in recs:
        groups[r[by]].append(r[a] - r[b])
    keys = list(groups)
    sums = np.array([sum(groups[k]) for k in keys])
    cnts = np.array([len(groups[k]) for k in keys])
    mean = sums.sum() / cnts.sum()
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(keys), len(keys))
        bs.append(sums[idx].sum() / cnts[idx].sum())
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return float(mean), (float(lo), float(hi)), int(cnts.sum())
