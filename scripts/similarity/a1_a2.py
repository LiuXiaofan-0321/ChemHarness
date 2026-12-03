"""Pre-registered diagnostics A1 (neighbour copying) and A2 (familiarity) on RxnOptBench v0.2.6.

Protocol: research/prereg/similarity_vs_structure_prereg.md, section A. Reads only existing per-question records
(no LLM call). Writes aggregates only (no ids, no question text): runs/results/similarity/a1a2.{json,md}.

Usage: .venv/bin/python -I scripts/similarity/a1_a2.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "baselines"))
from common import load_stream, option_desc  # noqa: E402

BL = ROOT / "runs" / "baselines"
SS = ROOT / "runs" / "seam_static"
OUT = ROOT / "runs" / "results" / "similarity"
PRIMARY = ("glm-4.5-air", "glm-4.7", "gpt-6-luna")
ALL5 = ("deepseek-flash", "glm-4.5-air", "glm-4.7", "gpt-6.2-sol", "gpt-6-luna")
NB, SEED = 4000, 20261204


def read(p):
    return [json.loads(l) for l in open(p)]


def strip(desc: str) -> str:
    return re.sub(r"^Option \d+:\s*", "", desc).strip()


def cluster_boot(papers: np.ndarray, stat, nb=NB, seed=SEED):
    """Paper-clustered bootstrap of stat(index_array). Returns (point, lo, hi, p two-sided)."""
    rng = np.random.default_rng(seed)
    up = np.unique(papers)
    groups = {p: np.flatnonzero(papers == p) for p in up}
    point = stat(np.arange(len(papers)))
    bs = []
    for _ in range(nb):
        pick = rng.choice(up, size=len(up), replace=True)
        idx = np.concatenate([groups[p] for p in pick])
        v = stat(idx)
        if v is not None and np.isfinite(v):
            bs.append(v)
    bs = np.asarray(bs)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = min(1.0, 2 * min((bs <= 0).mean(), (bs >= 0).mean()))
    return float(point), float(lo), float(hi), float(p)


def holm(ps: dict) -> dict:
    keys = sorted(ps, key=lambda k: ps[k])
    m, out, run = len(keys), {}, 0.0
    for i, k in enumerate(keys):
        run = max(run, min(1.0, (m - i) * ps[k]))
        out[k] = run
    return out


def mean_or_nan(x):
    return float(np.mean(x)) if len(x) else float("nan")


# ================================================================================================ A1
def a1(S, arm: str, model: str):
    recs = {int(r["pos"]): r for r in read(BL / f"mem_{arm}__{model}.jsonl")}
    stl = {r["id"]: r for r in read(BL / f"stateless__{model}.jsonl")}
    sep = {}
    for sub in ("single_ref", "all_ref"):
        for r in read(SS / f"records__{model}__{sub}.jsonl"):
            sep[r["id"]] = r["acc_DSD"]
    rows = []
    for t, it in enumerate(S):
        r = recs.get(t)
        if r is None or not r["retrieved"]:
            continue
        top = recs[int(r["retrieved"][0])]
        nb = strip(top["memory"]["chosen"])
        opts = [strip(option_desc(it, j)) for j in range(it.n)]
        match = [j for j, o in enumerate(opts) if o == nb]
        A = set(it.answer)
        if not match:
            stratum = "n/a"
        elif any(j in A for j in match):
            stratum = "transfers"
        else:
            stratum = "misleads"
        s = stl.get(it.id, {}).get("refs")
        if s is None or it.id not in sep:
            continue
        rows.append({"paper": it.doi, "stratum": stratum, "subset": it.subset,
                     "mem": int(r["choice"] in A), "refs": int(s["choice"] in A), "sep": float(sep[it.id]),
                     "copy": int(r["choice"] in match), "copy_refs": int(s["choice"] in match),
                     "copy_chance": len(match) / it.n, "chance": len(A) / it.n})
    return rows


def summarise_a1(rows):
    out = {}
    for st in ("transfers", "misleads", "n/a"):
        R = [r for r in rows if r["stratum"] == st]
        out[st] = {"n": len(R), "papers": len({r["paper"] for r in R}),
                   **{k: mean_or_nan([r[k] for r in R]) for k in ("mem", "refs", "sep", "copy", "copy_refs",
                                                                     "copy_chance", "chance")}}
    papers = np.array([r["paper"] for r in rows])
    stv = np.array([r["stratum"] for r in rows])
    mem, refs, sep = (np.array([r[k] for r in rows], float) for k in ("mem", "refs", "sep"))

    def diff(a, b, st):
        def f(idx):
            m = stv[idx] == st
            return (a[idx][m] - b[idx][m]).mean() if m.any() else np.nan
        return f

    tests = {
        "misleads: mem - refs": cluster_boot(papers, diff(mem, refs, "misleads")),
        "transfers: mem - refs": cluster_boot(papers, diff(mem, refs, "transfers")),
        "misleads: sep - mem": cluster_boot(papers, diff(sep, mem, "misleads")),
        "n/a: mem - refs": cluster_boot(papers, diff(mem, refs, "n/a")),
    }
    return out, tests


# ================================================================================================ A2
def a2(model: str, subsets=("single_ref", "all_ref")):
    rows = []
    for sub in subsets:
        rec = {m: {r["id"]: r for r in read(SS / f"records__{m}__{sub}.jsonl")} for m in ALL5}
        others = [m for m in ALL5 if m != model]
        for qid, r in rec[model].items():
            if not all(qid in rec[m] for m in others):
                continue
            k = sum(rec[m][qid]["acc_prior"] for m in others)
            stratum = "familiar" if k >= 3 else ("unfamiliar" if k == 0 else "mixed")
            rows.append({"paper": r["paper"], "subset": sub, "stratum": stratum,
                         "refs": r["acc_refs_prompt"], "prior": r["acc_prior"], "sep": r["acc_arc:nollm"],
                         "sep_dsd": r["acc_DSD"], "chance": r["random"]})
    return rows


def summarise_a2(rows):
    out = {}
    for st in ("familiar", "mixed", "unfamiliar"):
        R = [r for r in rows if r["stratum"] == st]
        out[st] = {"n": len(R), **{k: mean_or_nan([r[k] for r in R]) for k in ("refs", "prior", "sep", "sep_dsd",
                                                                                 "chance")}}
    papers = np.array([r["paper"] for r in rows])
    stv = np.array([r["stratum"] for r in rows])
    refs, prior, sep = (np.array([r[k] for r in rows], float) for k in ("refs", "prior", "sep"))

    def gapdiff(idx):
        f, u = stv[idx] == "familiar", stv[idx] == "unfamiliar"
        if not f.any() or not u.any():
            return np.nan
        return (refs[idx][f].mean() - refs[idx][u].mean()) - (sep[idx][f].mean() - sep[idx][u].mean())

    def unfam_gain(idx):
        u = stv[idx] == "unfamiliar"
        return ((sep[idx][u] - prior[idx][u]).mean() - (refs[idx][u] - prior[idx][u]).mean()) if u.any() else np.nan

    def unfam_sep_minus_refs(idx):
        u = stv[idx] == "unfamiliar"
        return (sep[idx][u] - refs[idx][u]).mean() if u.any() else np.nan

    tests = {"gap(LLM+rows) - gap(separable)": cluster_boot(papers, gapdiff),
             "unfamiliar: [sep - prior] - [refs - prior]": cluster_boot(papers, unfam_gain),
             "unfamiliar: sep - refs": cluster_boot(papers, unfam_sep_minus_refs)}
    return out, tests


def fmt(t):
    return f"{100 * t[0]:+.1f} [{100 * t[1]:+.1f}, {100 * t[2]:+.1f}], p {t[3]:.3f}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    S = load_stream()
    res = {"A1": {}, "A2": {}}
    md = ["# A1 / A2: similarity diagnostics on RxnOptBench v0.2.6 (pre-registered)", "",
          "Protocol: `research/prereg/similarity_vs_structure_prereg.md` §A. Paper-clustered bootstrap "
          f"({NB}, seed {SEED}); differences in accuracy points. Aggregates only.", ""]
    # ---------------------------------------------------------------- A1
    md += ["## A1: neighbour copying (top-1 TF-IDF-retrieved solved question)", ""]
    for arm in ("oracle", "chemagent"):
        res["A1"][arm] = {}
        for m in PRIMARY:
            rows = a1(S, arm, m)
            strata, tests = summarise_a1(rows)
            res["A1"][arm][m] = {"strata": strata, "tests": tests}
        prim = {m: res["A1"][arm][m]["tests"]["misleads: mem - refs"][3] for m in PRIMARY}
        hp = holm(prim)
        for m in PRIMARY:
            res["A1"][arm][m]["holm_primary"] = hp[m]
        md += [f"### Arm: {arm} memory", "",
               "| Backbone | Stratum | n | memory acc | no-memory acc | separable acc | copy rate | copy chance |",
               "|---|---|---|---|---|---|---|---|"]
        for m in PRIMARY:
            for st, v in res["A1"][arm][m]["strata"].items():
                md.append(f"| {m} | {st} | {v['n']} | {v['mem']:.3f} | {v['refs']:.3f} | {v['sep']:.3f} | "
                          f"{v['copy']:.3f} | {v['copy_chance']:.3f} |")
        md += ["", "| Backbone | misleads: memory - no memory (Holm p) | transfers: memory - no memory | "
                   "misleads: separable - memory |", "|---|---|---|---|"]
        for m in PRIMARY:
            t = res["A1"][arm][m]["tests"]
            md.append(f"| {m} | {fmt(t['misleads: mem - refs'])} (Holm {res['A1'][arm][m]['holm_primary']:.3f}) | "
                      f"{fmt(t['transfers: mem - refs'])} | {fmt(t['misleads: sep - mem'])} |")
        md.append("")
    # ---------------------------------------------------------------- A2
    md += ["## A2: familiarity (strata from the other four backbones' no-data answers)", ""]
    for scope, subs in (("pooled", ("single_ref", "all_ref")), ("single_ref", ("single_ref",)),
                        ("all_ref", ("all_ref",))):
        res["A2"][scope] = {}
        for m in PRIMARY:
            strata, tests = summarise_a2(a2(m, subs))
            res["A2"][scope][m] = {"strata": strata, "tests": tests}
        prim = {m: res["A2"][scope][m]["tests"]["gap(LLM+rows) - gap(separable)"][3] for m in PRIMARY}
        hp = holm(prim)
        for m in PRIMARY:
            res["A2"][scope][m]["holm_primary"] = hp[m]
        md += [f"### Scope: {scope}", "",
               "| Backbone | Stratum | n | LLM + rows | LLM no data | separable (no LLM) | separable (Table 1) | chance |",
               "|---|---|---|---|---|---|---|---|"]
        for m in PRIMARY:
            for st, v in res["A2"][scope][m]["strata"].items():
                md.append(f"| {m} | {st} | {v['n']} | {v['refs']:.3f} | {v['prior']:.3f} | {v['sep']:.3f} | "
                          f"{v['sep_dsd']:.3f} | {v['chance']:.3f} |")
        md += ["", "| Backbone | gap(LLM + rows) - gap(separable) (Holm p) | unfamiliar: separable - LLM + rows | "
                   "unfamiliar: [sep - no data] - [rows - no data] |", "|---|---|---|---|"]
        for m in PRIMARY:
            t = res["A2"][scope][m]["tests"]
            md.append(f"| {m} | {fmt(t['gap(LLM+rows) - gap(separable)'])} (Holm {res['A2'][scope][m]['holm_primary']:.3f}) | "
                      f"{fmt(t['unfamiliar: sep - refs'])} | {fmt(t['unfamiliar: [sep - prior] - [refs - prior]'])} |")
        md.append("")
    json.dump(res, open(OUT / "a1a2.json", "w"), indent=1)
    (OUT / "a1a2.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
