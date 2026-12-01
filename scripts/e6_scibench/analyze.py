"""E6 analysis: accuracies, admission gates, information accounting, cost.

Usage: python scripts/e6_scibench/analyze.py [--models deepseek-flash glm-4.7]
Reads runs/raw/e6/<model>/<arm>.jsonl, writes runs/results/e6/results.json and tables.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sqlite3
import statistics as st
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import RAW, RES, ROOT, SUBSETS, Item, isclose, load_version, norm_text, score, score_how  # noqa: E402

SC_SEEDS = {s: list(range(100 + 5 * s, 105 + 5 * s)) for s in range(3)}
PRIOR_SEEDS = [200, 201, 202]
T0_SEEDS = [0, 1, 2]
NEAR_DUP_COS = 0.5
PREAMBLES = [r"Assume that all gases are perfect and that data refer to 298\.15 K unless otherwise stated\.",
             r"Assume all gases are perfect unless stated otherwise\.",
             r"Unless otherwise stated, thermodynamic data are for 298\.15 K\."]


def load_preds(model: str) -> dict[str, dict]:
    d = {}
    base = RAW / model.replace(":", "_")
    for arm in ("direct", "pot", "sc", "prior"):
        p = base / f"{arm}.jsonl"
        d[arm] = {}
        if p.exists():
            for line in p.open():
                r = json.loads(line)
                d[arm][(r["key"], r["seed"])] = r
    return d


def sc_vote(preds: list[float | None]) -> tuple[float | None, int]:
    """Majority over answers that agree within 5%: pick the answer with most 5%-agreeing answers."""
    vals = [p for p in preds if p is not None]
    if not vals:
        return None, 0
    best, sup = None, -1
    for v in vals:
        s = sum(1 for w in vals if isclose(v, w))
        if s > sup:
            best, sup = v, s
    return best, sup


def mstd(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None, None
    return float(np.mean(xs)), (float(np.std(xs, ddof=1)) if len(xs) > 1 else 0.0)


def fmt(m, s=None, pct=True, nd=1):
    if m is None:
        return "–"
    k = 100 if pct else 1
    if s is None:
        return f"{m*k:.{nd}f}"
    return f"{m*k:.{nd}f} ± {s*k:.{nd}f}"


def neighbors(items: list[Item]) -> list[set[int]]:
    from sklearn.feature_extraction.text import TfidfVectorizer

    def clean(t):
        t = norm_text(t)
        for p in PREAMBLES:
            t = re.sub(p, "", t)
        return t.strip()

    X = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit_transform([clean(i.text) for i in items])
    S = (X @ X.T).toarray()

    def stem(it):
        m = re.match(r"^([ep]\d+\.\d+)", it.problemid)
        return it.subset + ":" + m.group(1) if (it.subset == "atkins" and m) else None

    stems = [stem(i) for i in items]
    out = []
    for a in range(len(items)):
        nb = {b for b in range(len(items)) if b != a and (S[a, b] >= NEAR_DUP_COS or
                                                           (stems[a] is not None and stems[a] == stems[b]))}
        out.append(nb)
    return out


def per_item(model: str, items: list[Item], P: dict) -> dict:
    """Per-item correctness / answers for every arm and seed."""
    n = len(items)
    R = {"direct": {}, "pot": {}, "sc": {}, "sc_sup": {}, "sc_pred": {}, "prior": {}, "dpred": {}, "ppred": {},
         "how": {"full": 0, "scaled": 0}, "missing": 0, "pot_exec_fail": 0, "pot_n": 0, "nl_unparsed": 0, "nl_n": 0}
    for r in T0_SEEDS:
        dc, pc, dp, pp = [], [], [], []
        for it in items:
            rd = P["direct"].get((it.key, r))
            rp = P["pot"].get((it.key, r))
            if rd is None or rp is None:
                R["missing"] += 1
            a = rd["pred"] if rd else None
            b = rp["pred"] if rp else None
            dp.append(a)
            pp.append(b)
            dc.append(score(a, it))
            pc.append(score(b, it))
            h = score_how(a, it)
            if h != "wrong":
                R["how"][h] += 1
            R["nl_n"] += 1
            R["nl_unparsed"] += a is None
            R["pot_n"] += 1
            R["pot_exec_fail"] += (rp is None) or (not rp.get("exec_ok"))
        R["direct"][r], R["pot"][r], R["dpred"][r], R["ppred"][r] = dc, pc, dp, pp
    for s, seeds in SC_SEEDS.items():
        cor, sup, prd = [], [], []
        for it in items:
            preds = [P["sc"].get((it.key, x), {}).get("pred") for x in seeds]
            if any((it.key, x) not in P["sc"] for x in seeds):
                R["missing"] += 1
            v, k = sc_vote(preds)
            cor.append(score(v, it))
            sup.append(k)
            prd.append(v)
        R["sc"][s], R["sc_sup"][s], R["sc_pred"][s] = cor, sup, prd
    pk = []
    for it in items:
        k = 0
        for x in PRIOR_SEEDS:
            rr = P["prior"].get((it.key, x))
            if rr is None:
                R["missing"] += 1
            k += score(rr["pred"] if rr else None, it)
        pk.append(k)
    R["prior_k"] = pk
    # single T=0.7 samples as an accuracy row (3 prior-probe samples)
    for j, x in enumerate(PRIOR_SEEDS):
        R["prior"][j] = [score(P["prior"].get((it.key, x), {}).get("pred"), it) for it in items]
    return R


def subset_acc(flags, items):
    out = {}
    for s in SUBSETS:
        idx = [i for i, it in enumerate(items) if it.subset == s]
        out[s] = sum(flags[i] for i in idx) / len(idx)
    out["all"] = sum(flags) / len(flags)
    out["macro"] = float(np.mean([out[s] for s in SUBSETS]))
    return out


def analyze_model(model: str, version: str) -> dict:
    items = load_version(version)
    P = load_preds(model)
    R = per_item(model, items, P)
    n = len(items)
    res = {"model": model, "version": version, "n": n, "missing_records": R["missing"],
           "scored_via_scaled_unit_clause": R["how"]["scaled"],
           "nl_unparsed_rate": R["nl_unparsed"] / max(1, R["nl_n"]),
           "pot_exec_fail_rate": R["pot_exec_fail"] / max(1, R["pot_n"])}

    # ---------------- accuracy per method
    acc = {}
    for name, key, seeds in [("Direct CoT (T=0)", "direct", T0_SEEDS), ("Direct CoT, 1 sample (T=0.7)", "prior", [0, 1, 2]),
                             ("Self-consistency 5 (T=0.7)", "sc", [0, 1, 2]), ("Program-of-thought (T=0)", "pot", T0_SEEDS)]:
        per_seed = [subset_acc(R[key][s], items) for s in seeds]
        acc[name] = {"per_seed": per_seed,
                     **{f: dict(zip(("mean", "std"), mstd([p[f] for p in per_seed]))) for f in list(SUBSETS) + ["all", "macro"]}}
    # dual-stream final answer: use agreed answer when admitted, otherwise NL answer (for reference only)
    res["accuracy"] = acc

    # ---------------- gates
    PR = [k >= 2 for k in R["prior_k"]]
    PR3 = [k == 3 for k in R["prior_k"]]
    nbrs = neighbors(items)
    res["near_duplicates"] = {"threshold_cos": NEAR_DUP_COS, "items_with_neighbor": sum(1 for x in nbrs if x),
                              "mean_neighbors": float(np.mean([len(x) for x in nbrs]))}
    res["prior_recoverable_rate_all_items"] = sum(PR) / n
    res["prior_recoverable3_rate_all_items"] = sum(PR3) / n
    # accuracy-vs-prior sanity: P(PR | direct T0 correct)
    gates = {}

    def gate_stats(name, admitted_by_seed, correct_by_seed, stored_correct_by_seed):
        per = []
        for s in range(3):
            A = admitted_by_seed[s]
            C = correct_by_seed[s]
            SC_ = stored_correct_by_seed[s]
            idxA = [i for i in range(n) if A[i]]
            nA = len(idxA)
            prec = (sum(SC_[i] for i in idxA) / nA) if nA else None
            frac_pr = (sum(PR[i] for i in idxA) / nA) if nA else None
            frac_pr3 = (sum(PR3[i] for i in idxA) / nA) if nA else None
            nonpr = [i for i in idxA if not PR[i]]
            nonpr_correct = sum(SC_[i] for i in nonpr)
            pr_correct = sum(SC_[i] for i in idxA if PR[i])
            # gain proxy: stateless-wrong items (direct T=0, same seed) with an admitted near-duplicate
            wrong = [i for i in range(n) if not R["direct"][s][i]]
            ub_any = [i for i in wrong if any(A[j] for j in nbrs[i])]
            ub_cor = [i for i in wrong if any(A[j] and SC_[j] for j in nbrs[i])]
            ub_cor_novel = [i for i in wrong if any(A[j] and SC_[j] and not PR[j] for j in nbrs[i])]
            per.append({"n_admitted": nA, "admission_rate": nA / n, "precision": prec,
                        "frac_prior_recoverable": frac_pr, "frac_prior_recoverable_3of3": frac_pr3,
                        "n_admitted_not_prior_recoverable": len(nonpr),
                        "n_admitted_not_prior_recoverable_correct": nonpr_correct,
                        "n_admitted_prior_recoverable_correct": pr_correct,
                        "n_stateless_wrong": len(wrong),
                        "gain_ub_items_any_admitted_neighbor": len(ub_any),
                        "gain_ub_items_correct_admitted_neighbor": len(ub_cor),
                        "gain_ub_items_correct_novel_neighbor": len(ub_cor_novel),
                        "gain_ub_pp_correct_neighbor": len(ub_cor) / n,
                        "ub_item_uids": [items[i].uid for i in ub_cor]})
        summ = {}
        for f in per[0]:
            if f == "ub_item_uids":
                continue
            summ[f] = dict(zip(("mean", "std"), mstd([p[f] for p in per])))
        gates[name] = {"per_seed": per, **summ}

    agree = {s: [isclose(R["dpred"][s][i], R["ppred"][s][i]) for i in range(n)] for s in range(3)}
    gate_stats("Dual-stream agreement (NL vs program, 5%)", agree, R["direct"], R["direct"])
    # same gate, judged on the program answer (what the competitor stores)
    gate_stats("Dual-stream agreement, program answer stored", agree, R["pot"], R["pot"])
    sc4 = {s: [k >= 4 for k in R["sc_sup"][s]] for s in range(3)}
    gate_stats("NL self-consistency majority >= 4/5", sc4, R["sc"], R["sc"])
    sc3 = {s: [k >= 3 for k in R["sc_sup"][s]] for s in range(3)}
    gate_stats("NL self-consistency majority >= 3/5", sc3, R["sc"], R["sc"])
    gate_stats("Oracle: direct answer verified correct by gold", R["direct"], R["direct"], R["direct"])
    res["gates"] = gates
    res["stream_accuracy"] = {"NL (direct T=0)": acc["Direct CoT (T=0)"]["all"],
                              "Program (PoT T=0)": acc["Program-of-thought (T=0)"]["all"]}
    # coverage: how many items ever admitted that are not PR
    res["prior_k_hist"] = {str(k): R["prior_k"].count(k) for k in range(4)}
    # per-item flags without problem text (for later joins)
    res["_items"] = [{"uid": it.uid, "pid": it.problemid, "key": it.key, "prior_k": R["prior_k"][i],
                      "direct": [int(R["direct"][s][i]) for s in range(3)],
                      "pot": [int(R["pot"][s][i]) for s in range(3)],
                      "sc": [int(R["sc"][s][i]) for s in range(3)], "sc_sup": [R["sc_sup"][s][i] for s in range(3)],
                      "agree": [int(agree[s][i]) for s in range(3)], "n_neighbors": len(nbrs[i])}
                     for i, it in enumerate(items)]
    return res


def partial_direct(model: str, ref: str, version: str) -> dict | None:
    """Direct T=0 accuracy of `model` on the items whose 3 runs all completed, paired with `ref`."""
    items = load_version(version)
    P, Q = load_preds(model), load_preds(ref)
    ok = [it for it in items if all((it.key, r) in P["direct"] and not P["direct"][(it.key, r)]["error"] for r in T0_SEEDS)]
    if not ok:
        return None
    out = {"model": model, "ref": ref, "version": version, "n_items": len(ok),
           "subset_counts": {s: sum(1 for it in ok if it.subset == s) for s in SUBSETS}}
    for name, PP in ((model, P), (ref, Q)):
        accs = [sum(score(PP["direct"].get((it.key, r), {}).get("pred"), it) for it in ok) / len(ok) for r in T0_SEEDS]
        out[name] = dict(zip(("mean", "std"), mstd(accs)))
    return out


# ---------------------------------------------------------------- cost
def _peak(ts: float) -> bool:
    t = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    return t.weekday() < 5 and (1 <= t.hour < 4 or 6 <= t.hour < 10)


def costs(rmb_per_usd: float = 7.1) -> dict:
    db = sqlite3.connect(ROOT / "cache" / "llm_cache.sqlite")
    rows = db.execute("SELECT provider, model, tag, usage, ts FROM calls WHERE tag LIKE 'e6_%'").fetchall()
    out = {}
    for prov, model, tag, usage, ts in rows:
        u = json.loads(usage or "{}")
        i, o = u.get("prompt_tokens", 0) or 0, u.get("completion_tokens", 0) or 0
        hit = (u.get("prompt_cache_hit_tokens") or 0)
        d = out.setdefault(model, {"calls": 0, "in_tokens": 0, "out_tokens": 0, "usd": 0.0, "rmb": 0.0,
                                   "peak_calls": 0, "cache_hit_in_tokens": 0, "by_tag": {}})
        d["calls"] += 1
        d["in_tokens"] += i
        d["out_tokens"] += o
        d["cache_hit_in_tokens"] += hit
        d["by_tag"][tag] = d["by_tag"].get(tag, 0) + 1
        if prov == "deepseek":
            c = (i * 0.15 + o * 0.60) / 1e6  # cache-miss input price for all input: upper bound
            if _peak(ts):
                c *= 2
                d["peak_calls"] += 1
            d["usd"] += c
        else:
            if model.endswith("-flash"):  # free Zhipu models
                rin, rout = (0.0, 0.0)
            elif model == "glm-4.7":
                rin, rout = (2.0, 8.0) if o < 200 else (3.0, 14.0)
            elif model == "glm-4.5-air":
                rin, rout = (0.8, 2.0) if o < 200 else (0.8, 6.0)
            else:
                rin, rout = (3.0, 14.0)
            c = (i * rin + o * rout) / 1e6
            d["rmb"] += c
            d["usd"] += c / rmb_per_usd
    return out


# ---------------------------------------------------------------- tables
def tables(all_res: dict, cost: dict) -> str:
    L = []
    models = sorted({r["model"] for r in all_res.values()}, key=lambda m: (m != "deepseek-flash", m))
    for version in ("v229", "v223"):
        L.append(f"\n### Accuracy, SciBench-chem {version[1:]}-item version (%, mean ± std over 3 runs; micro = all items)\n")
        L.append("| Backbone | Method | atkins | chemmc | quan | matter | micro (all) | macro |")
        L.append("|---|---|---|---|---|---|---|---|")
        for m in models:
            r = all_res.get(f"{m}|{version}")
            if not r:
                continue
            ns = {s: sum(1 for it in r["_items"] if it["uid"].split("/")[1] == s) for s in SUBSETS}
            for meth, a in r["accuracy"].items():
                L.append(f"| {m} | {meth} | " + " | ".join(fmt(a[s]["mean"], a[s]["std"]) for s in SUBSETS)
                         + f" | **{fmt(a['all']['mean'], a['all']['std'])}** | {fmt(a['macro']['mean'], a['macro']['std'])} |")
        L.append(f"\nn items: " + ", ".join(f"{s} {ns[s]}" for s in SUBSETS) + f", total {sum(ns.values())}.")
    for version in ("v229",):
        L.append(f"\n### Admission gates ({version[1:]}-item version; mean ± std over 3 runs)\n")
        L.append("| Backbone | Gate | admitted (of n) | admission rate % | precision % (admitted & correct) | NL stream acc % | program stream acc % |")
        L.append("|---|---|---|---|---|---|---|")
        for m in models:
            r = all_res.get(f"{m}|{version}")
            if not r:
                continue
            nl = r["stream_accuracy"]["NL (direct T=0)"]
            pg = r["stream_accuracy"]["Program (PoT T=0)"]
            for g, d in r["gates"].items():
                L.append(f"| {m} | {g} | {d['n_admitted']['mean']:.1f} / {r['n']} | {fmt(d['admission_rate']['mean'], d['admission_rate']['std'])}"
                         f" | {fmt(d['precision']['mean'], d['precision']['std'])} | {fmt(nl['mean'], nl['std'])} | {fmt(pg['mean'], pg['std'])} |")
        L.append(f"\n### Information accounting ({version[1:]}-item version)\n")
        L.append("Prior-recoverable = the same model, with no memory, answers the item correctly in at least 2 of 3 "
                 "independent T=0.7 samples (probe samples are disjoint from all gate samples).\n")
        L.append("| Backbone | Gate | admitted | % admitted that are prior-recoverable | admitted & NOT prior-recoverable | ... of which correct | base rate: % of all items prior-recoverable |")
        L.append("|---|---|---|---|---|---|---|")
        for m in models:
            r = all_res.get(f"{m}|{version}")
            if not r:
                continue
            for g, d in r["gates"].items():
                L.append(f"| {m} | {g} | {d['n_admitted']['mean']:.1f} | **{fmt(d['frac_prior_recoverable']['mean'], d['frac_prior_recoverable']['std'])}**"
                         f" | {d['n_admitted_not_prior_recoverable']['mean']:.1f} | {d['n_admitted_not_prior_recoverable_correct']['mean']:.1f}"
                         f" | {fmt(r['prior_recoverable_rate_all_items'])} |")
        L.append(f"\n### Upper-bound gain proxy from storing admitted items ({version[1:]}-item version)\n")
        L.append("Stateless-wrong = the direct T=0 answer (same run) is wrong. An item counts toward the upper bound if at "
                 "least one near-duplicate item (same Atkins exercise number, or TF-IDF cosine >= 0.5 after removing "
                 "shared preambles) was admitted with a correct stored answer. Order is ignored (any neighbour counts), "
                 "so this is an upper bound for a streaming memory.\n")
        L.append("| Backbone | Gate | stateless-wrong items | with an admitted near-duplicate (any) | ... with a correct admitted near-duplicate | ... whose correct neighbour is NOT prior-recoverable | upper-bound gain (pp of n) |")
        L.append("|---|---|---|---|---|---|---|")
        for m in models:
            r = all_res.get(f"{m}|{version}")
            if not r:
                continue
            for g, d in r["gates"].items():
                if "program answer stored" in g or ">= 3/5" in g:
                    continue
                L.append(f"| {m} | {g} | {d['n_stateless_wrong']['mean']:.1f} | {d['gain_ub_items_any_admitted_neighbor']['mean']:.1f}"
                         f" | {d['gain_ub_items_correct_admitted_neighbor']['mean']:.1f} | {d['gain_ub_items_correct_novel_neighbor']['mean']:.1f}"
                         f" | {fmt(d['gain_ub_pp_correct_neighbor']['mean'], d['gain_ub_pp_correct_neighbor']['std'])} |")
        L.append(f"\nNear-duplicate graph: " + "; ".join(
            f"{m}: {all_res[f'{m}|{version}']['near_duplicates']['items_with_neighbor']} of {all_res[f'{m}|{version}']['n']} items have >= 1 neighbour"
            for m in models[:1] if f"{m}|{version}" in all_res) + ".")
    L.append("\n### Cost (calls tagged e6_*, including pilots)\n")
    L.append("| Model | calls | input tokens | output tokens | cost | calls at DeepSeek peak price |")
    L.append("|---|---|---|---|---|---|")
    for m, d in cost.items():
        c = f"US$ {d['usd']:.3f}" if m.startswith("deepseek") else f"RMB {d['rmb']:.1f} (≈ US$ {d['usd']:.2f})"
        L.append(f"| {m} | {d['calls']} | {d['in_tokens']:,} | {d['out_tokens']:,} | {c} | {d['peak_calls'] if m.startswith('deepseek') else '–'} |")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["deepseek-flash", "glm-4.7"])
    ap.add_argument("--partial", nargs="*", default=["glm-4.7"],
                    help="models with only a partial direct-T=0 run (paired with the first --models entry)")
    args = ap.parse_args()
    all_res = {}
    for m in args.models:
        if not (RAW / m.replace(":", "_") / "sc.jsonl").exists():
            print("skip (incomplete)", m)
            continue
        for v in ("v229", "v223"):
            all_res[f"{m}|{v}"] = analyze_model(m, v)
    cost = costs()
    partial = {}
    for m in args.partial:
        for v in ("v229", "v223"):
            p = partial_direct(m, args.models[0], v)
            if p:
                partial[f"{m}|{v}"] = p
    RES.mkdir(parents=True, exist_ok=True)
    slim = {k: {kk: vv for kk, vv in v.items() if kk != "_items"} for k, v in all_res.items()}
    (RES / "results.json").write_text(json.dumps({"results": slim, "partial_direct_only": partial, "cost": cost,
                                                  "generated": dt.datetime.now(dt.timezone.utc).isoformat()}, indent=1))
    items_out = {k: v["_items"] for k, v in all_res.items()}
    (RAW / "per_item_flags.json").write_text(json.dumps(items_out))
    t = tables(all_res, cost)
    if partial:
        t += "\n\n### Partial second backbone (direct CoT T=0 only, items where all 3 runs completed)\n\n"
        t += "| Model | version | n items | model acc % | " + args.models[0] + " acc % (same items) |\n|---|---|---|---|---|\n"
        for k, p in partial.items():
            t += (f"| {p['model']} | {p['version']} | {p['n_items']} | {fmt(p[p['model']]['mean'], p[p['model']]['std'])}"
                  f" | {fmt(p[p['ref']]['mean'], p[p['ref']]['std'])} |\n")
    (RES / "tables.md").write_text(t)
    print(t)


if __name__ == "__main__":
    main()
