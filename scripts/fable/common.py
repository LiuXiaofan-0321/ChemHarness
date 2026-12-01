"""Shared loaders for the Fable diagnosis scripts (scripts/fable/*).

Builds one long per-option table over RxnOptBench (single + all, no biocatalysis):
  one row per (question, option) with the outcome, every model's prior, chemistry identity
  keys, absent-component flags, numeric z-scores, leave-one-paper-out popularity and position.
Nothing here calls an LLM. Everything is derived from runs/priors/*.jsonl and the raw benchmark.
"""
from __future__ import annotations

import json
import math
import pickle
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemharness import rxnopt, stream, features as F  # noqa: E402
from chemharness.ledger import prior_relative  # noqa: E402

OUT = ROOT / "runs" / "results" / "fable"
OUT.mkdir(parents=True, exist_ok=True)
CACHE = OUT / "frame.pkl"

# model tag -> (label, vendor, release)
MODELS = {
    "glm-4.5-air__s0": ("GLM-4.5-Air", "zhipu", "2025-07-28"),
    "glm-4.5__s0": ("GLM-4.5", "zhipu", "2025-07-28"),
    "glm-4.6__s0": ("GLM-4.6", "zhipu", "2025-09-30"),
    "glm-4.7__s0": ("GLM-4.7", "zhipu", "2025-12-22"),
    "glm-5__s0": ("GLM-5", "zhipu", "2026-02-12"),
    "glm-5-turbo__s0": ("GLM-5-Turbo", "zhipu", "2026-03-15"),
    "glm-5.1__s0": ("GLM-5.1", "zhipu", "2026-04-07"),
    "glm-5.2__s0": ("GLM-5.2", "zhipu", "2026-06-16"),
    "glm-5.3-flash_low__s0": ("GLM-5.3-Flash", "zhipu", "2026-08-26"),
    "glm-5.3_low__s0": ("GLM-5.3", "zhipu", "2026-08-19"),
    "deepseek-v4-pro__s0": ("DeepSeek-V4-Pro", "deepseek", "2026-08-13"),
    "deepseek-flash__s0": ("DeepSeek-V4.1-Flash", "deepseek", "2026-10-17"),
}


def available_tags() -> list[str]:
    tags = []
    for p in sorted(stream.PRIORS.glob("*__s0.jsonl")):
        if p.stem not in MODELS:  # base models only (no __refs/__shuf/__avg2 variants)
            continue
        n = sum(1 for _ in open(p))
        if n >= 1500:  # complete runs only
            tags.append(p.stem)
    return tags


def load_items():
    return rxnopt.load(("single", "all"))


def load_meta() -> dict[str, dict]:
    """id -> raw meta (absolute yields, source rows) for the single/all MC subsets."""
    out = {}
    for s in ("single", "all"):
        for line in open(rxnopt.RAW / "data/jsonl" / f"{rxnopt.SUBSETS[s]}.jsonl"):
            r = json.loads(line)
            m = r["meta"]
            out[r["id"]] = {
                "yields": m.get("yields"), "eff": m.get("effective_scores"),
                "rows": [e.get("entry_idx") for e in m.get("option_source_entries", [])],
                "n_table": m.get("total_entries_in_source_table"),
            }
    return out


def load_priors(tags) -> dict[str, dict]:
    """tag -> id -> {'yields': list|None, 'best': int|None}"""
    out = {}
    for t in tags:
        d = {}
        for line in open(stream.PRIORS / f"{t}.jsonl"):
            r = json.loads(line)
            d[r["id"]] = {"yields": r["yields"], "best": r.get("best")}
        out[t] = d
    return out


def prior_rel(pr: dict | None, n: int) -> np.ndarray:
    return prior_relative(pr["yields"] if pr else None, n)


def argmax_tb(p: np.ndarray, best: int | None = None) -> int:
    """argmax with ties broken by the model's own 'best' field when it is among the tied options."""
    m = p.max()
    tied = np.flatnonzero(p >= m - 1e-12)
    if len(tied) > 1 and best is not None and best in set(tied.tolist()):
        return int(best)
    return int(tied[0])


def option_keys(it, j, axes=None) -> list[str]:
    """Axis-typed identity keys of option j: '<axis_type>|<identity>' (empty list on absent axes)."""
    axes = axes or list(it.options[j].keys())
    keys = []
    for ax in axes:
        vals = it.options[j].get(ax, [])
        at = F.axis_type(ax)
        if not vals:
            keys.append(f"{at}|<empty>")
            continue
        for c, s in vals:
            keys.append(f"{at}|{F.identity_key(ax, c, s)}")
    return keys


def absent_flags(it, j, axes=None) -> list[str]:
    axes = axes or list(it.options[j].keys())
    out = []
    for ax in axes:
        vals = it.options[j].get(ax, [])
        at = F.axis_type(ax)
        if not vals:
            if at in F.ABSENT_ON_EMPTY:
                out.append(at)
            continue
        if all(F.is_absent_text(c) for c, _ in vals):
            out.append(at)
    return out


def popularity_index(items) -> dict[str, set]:
    """identity key -> set of papers in which it occurs (options, fixed or constant conditions)."""
    idx = defaultdict(set)
    for it in items:
        for j in range(it.n):
            for k in option_keys(it, j):
                idx[k].add(it.doi)
        for ax, vals in {**it.constant, **it.fixed}.items():
            at = F.axis_type(ax)
            for c, s in vals:
                idx[f"{at}|{F.identity_key(ax, c, s)}"].add(it.doi)
    return idx


def build_frame(force: bool = False) -> pd.DataFrame:
    if CACHE.exists() and not force:
        return pickle.load(open(CACHE, "rb"))
    items = load_items()
    meta = load_meta()
    tags = available_tags()
    priors = load_priors(tags)
    dates = stream.paper_dates()
    pop = popularity_index(items)
    rows = []
    for it in items:
        m = meta[it.id]
        P = {t: prior_rel(priors[t].get(it.id), it.n) for t in tags}
        choice = {t: argmax_tb(P[t], (priors[t].get(it.id) or {}).get("best")) for t in tags}
        yabs = m["yields"] if m["yields"] and len(m["yields"]) == it.n else [None] * it.n
        y = np.asarray(it.rel)
        var_axes = [ax for ax in it.varying_keys if ax in it.options[0]]
        # numeric features (within-question z) from the features module
        num = F._num_features(it)
        for j in range(it.n):
            keys_var = option_keys(it, j, var_axes)
            keys_all = option_keys(it, j)
            pops = [len(pop[k] - {it.doi}) for k in keys_var if not k.endswith("<empty>")]
            ab = absent_flags(it, j, var_axes)
            rec = {
                "id": it.id, "paper": it.doi, "table": it.table_id, "subset": it.subset, "n": it.n, "j": j,
                "row": m["rows"][j] if j < len(m["rows"]) else None, "n_table": m["n_table"],
                "y": float(y[j]), "yc": float(y[j] - y.mean()), "yabs": yabs[j],
                "ans": int(j in it.answer), "n_ans": len(it.answer),
                "primary": it.tax.get("primary", "NA"), "energy": (it.tax.get("energy") or ["NA"])[0],
                "catalyst": (it.tax.get("catalyst") or ["NA"])[0], "date": dates.get(it.doi, "2025"),
                "relpos": j / (it.n - 1) if it.n > 1 else 0.0,
                "var_types": "+".join(sorted({F.axis_type(a) for a in var_axes})),
                "n_var": len(var_axes),
                "keys_var": keys_var, "keys_all": keys_all,
                "absent": "+".join(sorted(ab)), "n_absent": len(ab),
                "pop_mean": float(np.mean(np.log1p(pops))) if pops else np.nan,
                "pop_min": float(np.min(np.log1p(pops))) if pops else np.nan,
                "pop_max": float(np.max(np.log1p(pops))) if pops else np.nan,
                "temp_z": num[j].get("num|temperature|z", 0.0), "time_z": num[j].get("num|time|z", 0.0),
                "temp_level": num[j].get("num|temperature|level", np.nan),
            }
            for t in tags:
                rec[f"p_{t}"] = float(P[t][j])
                rec[f"pc_{t}"] = float(P[t][j] - P[t].mean())
                rec[f"e_{t}"] = float((y[j] - y.mean()) - (P[t][j] - P[t].mean()))
                rec[f"ch_{t}"] = int(choice[t] == j)
                ya = (priors[t].get(it.id) or {}).get("yields")
                rec[f"pa_{t}"] = float(ya[j]) if ya and len(ya) == it.n else np.nan
            rows.append(rec)
    df = pd.DataFrame(rows)
    df.attrs["tags"] = tags
    pickle.dump(df, open(CACHE, "wb"))
    return df


def tags_of(df) -> list[str]:
    return [c[2:] for c in df.columns if c.startswith("p_")]


def paired_boot(d: np.ndarray, groups: np.ndarray, n_boot: int = 2000, seed: int = 0):
    """Mean of d with a cluster bootstrap over groups (papers): returns mean, (lo, hi)."""
    g = pd.Series(d).groupby(groups)
    sums, cnts = g.sum().to_numpy(), g.count().to_numpy()
    mean = sums.sum() / cnts.sum()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), (n_boot, len(sums)))
    bs = sums[idx].sum(1) / cnts[idx].sum(1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return float(mean), (float(lo), float(hi))


def question_table(df: pd.DataFrame) -> pd.DataFrame:
    """One row per question with per-model accuracy and shared metadata."""
    tags = tags_of(df)
    agg = {"paper": "first", "table": "first", "subset": "first", "n": "first", "primary": "first",
           "energy": "first", "catalyst": "first", "date": "first", "var_types": "first", "n_var": "first",
           "n_ans": "first", "n_table": "first"}
    q = df.groupby("id").agg(agg)
    for t in tags:
        acc = df.assign(_a=df["ans"] * df[f"ch_{t}"]).groupby("id")["_a"].sum()
        q[f"acc_{t}"] = acc
    q["n_wrong"] = sum((1 - q[f"acc_{t}"]) for t in tags)
    q["all_wrong"] = (q["n_wrong"] == len(tags)).astype(int)
    q["mean_acc"] = q[[f"acc_{t}" for t in tags]].mean(1)
    return q


if __name__ == "__main__":
    df = build_frame(force=True)
    print(df.shape, tags_of(df))
    print(df.head(3).T)
