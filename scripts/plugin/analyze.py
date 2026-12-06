"""Analysis of the plug-in experiment (research/prereg/plugin_prereg.md). CPU only.

Inputs: runs/plugin/prompts.jsonl, runs/plugin/plugin_scores.jsonl, runs/plugin/gpu_out/scores__<tag>.jsonl
(from gpu_tasks/plugin/run.sh). Outputs (aggregates only): runs/results/plugin/results.{json,md}.

Arms per backbone and question
  A0, A1, A2   argmax of the LLM's option distribution (mean letter log-probability over the two option orders,
               renormalised over the options)
  P            the plug-in alone (RxnOptBench: expected accuracy over exact ties of P(best), as `acc_arc:nollm`;
               held-out: ARC-GP's pick, as in tests L / L2)
  A3           fusion of A0 with P (primary); A3r = A1 with P, A3c = A2 with P (secondary)
Fusion: score(o) = log p_LLM(o) + w * z(o), z = plug-in score standardised within the question,
        w = exp(t0 + t1 * gap + t2 * cert), gap = z(1) - z(2), cert = 1 - H(p_LLM) / log n; plus two corners,
        'LLM only' (w = 0) and 'plug-in only' (z first, LLM log-probability as tie-break).
The gate is chosen by ARC-GP's decision loss, the normalised walk loss (position of the first near-optimal option when
the options are ranked by the fused score, expected over ties, minus 1, divided by n - 1), minimised over a fixed grid
(t0 in -6..4 step 0.5, t1 and t2 in {-2,-1,0,1,2} x {-4,-2,0,2,4}, and the two corners): the eta -> infinity limit of
ARC-GP's generalised-Bayes weights, as in its own structure gates. Ties: smaller |t|, then grid order.
Cross-fitted: RxnOptBench 5 folds by paper (seed 20261207); held-out tables leave-one-table-out.
Statistics: RxnOptBench paired paper-clustered bootstrap; held-out equal weight per table, target bootstrap stratified
by table; 4,000 resamples (seed 20261207); two-sided p = min(1, 2 min(P*(m <= 0), P*(m >= 0))); Holm over the two
backbones within each primary hypothesis.
Usage: .venv/bin/python -I scripts/plugin/analyze.py [--gpu-dir runs/plugin/gpu_out] [--tags qwen3-8b llama-3.1-8b]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.special import logsumexp

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

NB = 4000
HIT = 0.95
TAGS = ("qwen3-8b", "llama-3.1-8b")
NAMES = {"qwen3-8b": "Qwen3-8B", "llama-3.1-8b": "Llama-3.1-8B-Instruct"}
TABLES = ("H1", "H2", "H3", "K", "C", "S", "R", "B", "A")


# ================================================================================================ loading
def load_inputs():
    meta = {}
    for ln in C.PROMPTS.read_text().splitlines():
        r = json.loads(ln)
        meta[r["pid"]] = {k: r[k] for k in ("src", "qid", "setting", "arm", "order", "n", "perm")}
    plug = [json.loads(ln) for ln in C.PLUGIN.read_text().splitlines()]
    return meta, plug


def llm_dists(meta: dict, path: Path) -> tuple[dict, dict]:
    """(src, qid, setting) -> arm -> log p over options (original order); plus diagnostics."""
    got = {}
    for ln in path.read_text().splitlines():
        r = json.loads(ln)
        got[r["pid"]] = r
    missing = [p for p in meta if p not in got]
    if missing:
        sys.exit(f"{path.name}: {len(missing)} prompts missing (e.g. {missing[0]})")
    acc = defaultdict(dict)
    mass = defaultdict(list)
    agree = defaultdict(list)
    for pid, m in meta.items():
        r = got[pid]
        lp = np.full(m["n"], np.nan)
        lp[np.asarray(m["perm"])] = r["lp"]
        acc[(m["src"], m["qid"], m["setting"])].setdefault(m["arm"], {})[m["order"]] = lp
        mass[(m["src"] != "rxnopt", m["arm"])].append(r["mass"])
    out = {}
    for key, arms in acc.items():
        out[key] = {}
        for arm, o in arms.items():
            v = (o["fwd"] + o["rev"]) / 2
            out[key][arm] = v - logsumexp(v)
            agree[(key[0] != "rxnopt", arm)].append(float(np.argmax(o["fwd"]) == np.argmax(o["rev"])))
    diag = {"letter_mass": {f"{'heldout' if h else 'rxnopt'}|{a}": float(np.mean(v)) for (h, a), v in mass.items()},
            "order_agreement": {f"{'heldout' if h else 'rxnopt'}|{a}": float(np.mean(v)) for (h, a), v in agree.items()}}
    return out, diag


# ================================================================================================ fusion
def features(logp: np.ndarray, z: np.ndarray) -> tuple[float, float]:
    zs = np.sort(z)[::-1]
    gap = float(zs[0] - zs[1]) if len(zs) > 1 else 0.0
    p = np.exp(logp)
    cert = float(1 - (-(p * logp).sum()) / np.log(len(p))) if len(p) > 1 else 1.0
    return gap, cert


GRID = ([("llm", None), ("plug", None)] +
        [("mix", np.array([t0, t1, t2])) for t0 in np.arange(-6.0, 4.01, 0.5) for t1 in (-2.0, -1.0, 0.0, 1.0, 2.0)
         for t2 in (-4.0, -2.0, 0.0, 2.0, 4.0)])


def fuse_scores(g, logp, z, gap, cert) -> np.ndarray:
    kind, th = g
    if kind == "llm":
        return logp
    if kind == "plug":
        return z * 1e6 + logp                         # plug-in ranking, LLM breaks exact ties
    return logp + np.exp(th[0] + th[1] * gap + th[2] * cert) * z


def pack(Q, arm) -> dict:
    """Concatenate the questions' options for a vectorised walk loss."""
    ns = np.array([len(q["z"]) for q in Q])
    return {"ns": ns, "starts": np.concatenate([[0], np.cumsum(ns)[:-1]]),
            "LP": np.concatenate([q["lp"][arm] for q in Q]), "Z": np.concatenate([q["z"] for q in Q]),
            "NEAR": np.concatenate([q["ans"] for q in Q]),
            "gap": np.array([q["feat"][arm][0] for q in Q]), "cert": np.array([q["feat"][arm][1] for q in Q])}


def walk_loss(g, D) -> float:
    """Mean normalised walk loss (ARC-GP's decision loss) of gate g; ties in random order (expected position)."""
    kind, th = g
    if kind == "llm":
        S = D["LP"]
    elif kind == "plug":
        S = D["Z"] * 1e6 + D["LP"]
    else:
        S = D["LP"] + np.repeat(np.exp(th[0] + th[1] * D["gap"] + th[2] * D["cert"]), D["ns"]) * D["Z"]
    st, ns, near = D["starts"], D["ns"], D["NEAR"]
    a = np.repeat(np.maximum.reduceat(np.where(near, S, -np.inf), st), ns)       # best near-optimal score
    tol = 1e-9 * (1 + np.abs(a))
    above = np.add.reduceat((~near) & (S > a + tol), st)
    tie_far = np.add.reduceat((~near) & (np.abs(S - a) <= tol), st)
    tie_near = np.add.reduceat(near & (np.abs(S - a) <= tol), st)
    walk = 1 + above + tie_far / (tie_near + 1)
    return float(np.mean((walk - 1) / (ns - 1)))


def fit_gate(Q, arm):
    D = pack(Q, arm)
    best, key = None, None
    for i, g in enumerate(GRID):
        L = walk_loss(g, D)
        k = (round(L, 12), 0.0 if g[1] is None else float(np.abs(g[1]).sum()), i)
        if key is None or k < key:
            best, key = g, k
    return best


def crossfit(Q, arm, fold_of) -> tuple[dict, list]:
    """fold_of(q) -> fold label. Returns qkey -> fused choice, and the fitted gates."""
    folds = sorted({fold_of(q) for q in Q})
    choice, gates = {}, []
    for f in folds:
        th = fit_gate([q for q in Q if fold_of(q) != f], arm)
        gates.append([th[0]] + ([] if th[1] is None else th[1].tolist()))
        for q in Q:
            if fold_of(q) == f:
                s = fuse_scores(th, q["lp"][arm], q["z"], *q["feat"][arm])
                choice[q["key"]] = int(np.argmax(s))
    return choice, gates


# ================================================================================================ statistics
def pval(bs: np.ndarray) -> float:
    return float(min(1.0, 2 * min((bs <= 0).mean(), (bs >= 0).mean())))


def summ(est, bs) -> dict:
    return {"est": float(est), "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)),
            "p": pval(bs)}


def boot_papers(v: np.ndarray, papers: np.ndarray, rng) -> dict:
    up = np.unique(papers)
    idx = {p: np.flatnonzero(papers == p) for p in up}
    bs = np.empty(NB)
    for b in range(NB):
        pick = rng.choice(up, len(up))
        ii = np.concatenate([idx[p] for p in pick])
        bs[b] = v[ii].mean()
    return summ(v.mean(), bs)


def boot_tables(v: np.ndarray, tables: np.ndarray, rng) -> dict:
    ts = [t for t in TABLES if (tables == t).any()]
    idx = {t: np.flatnonzero(tables == t) for t in ts}
    est = np.mean([v[idx[t]].mean() for t in ts])
    bs = np.empty(NB)
    for b in range(NB):
        bs[b] = np.mean([v[rng.choice(idx[t], len(idx[t]))].mean() for t in ts])
    return summ(est, bs)


def holm(ps: dict) -> dict:
    keys = sorted(ps, key=lambda k: ps[k])
    out, run = {}, 0.0
    for i, k in enumerate(keys):
        run = max(run, min(1.0, (len(keys) - i) * ps[k]))
        out[k] = run
    return out


# ================================================================================================ main
def build_questions(plug, dist) -> list:
    Q = []
    for r in plug:
        key = (r["src"], r["qid"], r["setting"])
        n = r["n"]
        rel = np.asarray(r["rel"], float)
        if r["src"] == "rxnopt":
            ans = np.zeros(n, bool)
            ans[r["answer"]] = True
            regret = 1 - rel / max(rel.max(), 1e-12)
            tied = np.zeros(n, bool)
            tied[r["tied"]] = True
            p_acc = float((tied & ans).sum() / tied.sum())
        else:
            ans = rel >= HIT
            regret = np.clip(1 - rel, 0, None)
            p_acc = float(ans[r["pick"]])
        z = C.zscore(r["score"])
        lp = dist[key]
        Q.append({"key": key, "src": r["src"], "rec": r, "ans": ans, "regret": regret, "z": z, "lp": lp,
                  "feat": {a: features(lp[a], z) for a in lp}, "P": p_acc})
    return Q


def analyse_backbone(tag: str, Q: list, rng) -> dict:
    rx = [q for q in Q if q["src"] == "rxnopt"]
    ho = [q for q in Q if q["src"] != "rxnopt"]
    papers = sorted({q["rec"]["paper"] for q in rx})
    perm = np.random.default_rng(C.SEED).permutation(len(papers))
    pfold = {p: int(perm[i]) % 5 for i, p in enumerate(papers)}
    acc = {q["key"]: {} for q in Q}
    gates = {}
    for q in Q:
        for a in C.ARMS:
            acc[q["key"]][a] = float(q["ans"][int(np.argmax(q["lp"][a]))])
        acc[q["key"]]["P"] = q["P"]
    for fused, base in (("A3", "A0"), ("A3r", "A1"), ("A3c", "A2")):
        c1, g1 = crossfit(rx, base, lambda q: pfold[q["rec"]["paper"]])
        c2, g2 = crossfit(ho, base, lambda q: q["rec"]["table"])
        gates[fused] = {"rxnopt_folds": g1, "heldout_folds": g2}
        for q in Q:
            k = q["key"]
            acc[k][fused] = float(q["ans"][(c1 if q["src"] == "rxnopt" else c2)[k]])
    arms = list(C.ARMS) + ["P", "A3", "A3r", "A3c"]

    def V(sel, a):
        return np.array([acc[q["key"]][a] for q in sel])

    out = {"gates": gates, "rxnopt": {}, "heldout": {}}
    # RxnOptBench populations
    pops = {"test": [q for q in rx if q["rec"]["split"] == "test"], "all": rx,
            "single_test": [q for q in rx if q["rec"]["split"] == "test" and q["rec"]["subset"] == "single_ref"],
            "allfactor_test": [q for q in rx if q["rec"]["split"] == "test" and q["rec"]["subset"] == "all_ref"],
            "familiar": [q for q in rx if (q["rec"]["fam_k"] or 0) >= 4],
            "unfamiliar": [q for q in rx if q["rec"]["fam_k"] == 0]}
    for name, sel in pops.items():
        pp = np.array([q["rec"]["paper"] for q in sel])
        o = {"n": len(sel), "acc": {a: float(V(sel, a).mean()) for a in arms}}
        for x, y in (("A3", "A1"), ("A3", "P"), ("A3", "A0"), ("A2", "A1"), ("A3r", "A1"), ("A3c", "A1")):
            o[f"{x}-{y}"] = boot_papers(V(sel, x) - V(sel, y), pp, rng)
        out["rxnopt"][name] = o
    # held-out populations
    for s in ("Z", "R"):
        for st in ("all", "misleads", "suffices"):
            sel = [q for q in ho if q["rec"]["setting"] == s and (st == "all" or q["rec"]["stratum"] == st)]
            tb = np.array([q["rec"]["table"] for q in sel])
            o = {"n": len(sel), "acc": {a: float(np.mean([V(sel, a)[tb == t].mean() for t in TABLES
                                                         if (tb == t).any()])) for a in arms},
                 "per_table": {t: {a: float(V(sel, a)[tb == t].mean()) for a in arms} for t in TABLES
                               if (tb == t).any()}}
            for x, y in (("A3", "A1"), ("A3", "P"), ("A3", "A0"), ("A2", "A1"), ("A3r", "A1"), ("A3c", "A1")):
                o[f"{x}-{y}"] = boot_tables(V(sel, x) - V(sel, y), tb, rng)
            out["heldout"][f"{s}|{st}"] = o
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gpu-dir", default=str(C.GPU_OUT))
    ap.add_argument("--tags", nargs="+", default=list(TAGS))
    ap.add_argument("--out", default=str(C.RES))
    args = ap.parse_args()
    meta, plug = load_inputs()
    rng = np.random.default_rng(C.SEED)
    res = {"backbones": {}, "diagnostics": {}}
    for tag in args.tags:
        dist, diag = llm_dists(meta, Path(args.gpu_dir) / f"scores__{tag}.jsonl")
        Q = build_questions(plug, dist)
        res["backbones"][tag] = analyse_backbone(tag, Q, rng)
        res["diagnostics"][tag] = diag
    prim = {"H1": ("rxnopt", "test", "A3-A1"), "H2": ("heldout", "Z|all", "A3-A1"), "H3": ("rxnopt", "test", "A3-P")}
    res["primary"] = {}
    for h, (dom, pop, c) in prim.items():
        e = {t: res["backbones"][t][dom][pop][c] for t in args.tags}
        hp = holm({t: e[t]["p"] for t in args.tags})
        res["primary"][h] = {"per_backbone": {t: {**e[t], "holm_p": hp[t]} for t in args.tags},
                             "holds": all(e[t]["est"] > 0 and hp[t] < 0.05 for t in args.tags)}
    od = Path(args.out)
    od.mkdir(parents=True, exist_ok=True)
    (od / "results.json").write_text(json.dumps(res, indent=1))
    write_md(res, args.tags, od / "results.md")
    print((od / "results.md").read_text())


def f(e, pct=True) -> str:
    k = 100 if pct else 1
    return f"{k * e['est']:+.1f} [{k * e['lo']:+.1f}, {k * e['hi']:+.1f}] (p {e['p']:.3f})"


def write_md(res, tags, path):
    L = ["# Plug-in experiment: results", "",
         "Pre-registration: `research/prereg/plugin_prereg.md`. Accuracy in %. Differences in points "
         "[95% bootstrap CI] (two-sided p). Generated by `scripts/plugin/analyze.py`.", "", "## Primary hypotheses", "",
         "| hypothesis | " + " | ".join(NAMES.get(t, t) for t in tags) + " | holds |", "|---|" + "---|" * (len(tags) + 1)]
    lab = {"H1": "H1 RxnOptBench (test papers): A3 - A1", "H2": "H2 nine held-out tables (Z): A3 - A1",
           "H3": "H3 RxnOptBench (test papers): A3 - P"}
    for h, v in res["primary"].items():
        L.append(f"| {lab[h]} | " + " | ".join(f"{f(v['per_backbone'][t])}, Holm {v['per_backbone'][t]['holm_p']:.3f}"
                                               for t in tags) + f" | {'yes' if v['holds'] else 'no'} |")
    arms = ["A0", "A1", "A2", "P", "A3", "A3r", "A3c"]
    for t in tags:
        B = res["backbones"][t]
        L += ["", f"## {NAMES.get(t, t)}", "", "| population | n | " + " | ".join(arms) + " |",
              "|---|---|" + "---|" * len(arms)]
        for name, o in B["rxnopt"].items():
            L.append(f"| RxnOptBench {name} | {o['n']} | " + " | ".join(f"{100 * o['acc'][a]:.1f}" for a in arms) + " |")
        for name, o in B["heldout"].items():
            L.append(f"| held-out {name} | {o['n']} | " + " | ".join(f"{100 * o['acc'][a]:.1f}" for a in arms) + " |")
        L += ["", "| population | A3 - A1 | A3 - P | A3 - A0 | A2 - A1 | A3r - A1 | A3c - A1 |", "|---|---|---|---|---|---|---|"]
        for dom in ("rxnopt", "heldout"):
            for name, o in B[dom].items():
                L.append(f"| {dom} {name} | " + " | ".join(f(o[c]) for c in ("A3-A1", "A3-P", "A3-A0", "A2-A1",
                                                                                "A3r-A1", "A3c-A1")) + " |")
        gl = B["gates"]["A3"]["rxnopt_folds"] + B["gates"]["A3"]["heldout_folds"]
        L += ["", "Gate (A3) chosen per fold (kind, t0, t1, t2): " + "; ".join(
            str(g[0]) if len(g) == 1 else f"{g[0]} ({g[1]:+.1f}, {g[2]:+.0f}, {g[3]:+.0f})" for g in gl) + ".",
              "Diagnostics: " + json.dumps(res["diagnostics"][t])]
    path.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
