"""E6 analysis: accuracies, admission gates, information accounting, cost.

Usage: python scripts/e6_scibench/analyze.py [--models deepseek-flash] [--partial glm-4.7]
Reads runs/raw/e6/<model>/<arm>.jsonl, writes runs/results/e6/results.json and tables.md.

Records whose API call failed (error set) are treated as MISSING, never as wrong answers.
An arm is used only when >= 95% of its records are present; otherwise it is reported as pending.

Prior-recoverability:
  probe  (the definition in the plan): >= 2 of 3 independent T=0.7 direct samples correct
         (cache seeds 200-202, disjoint from every gate sample). Needs the 'prior' arm.
  greedy (proxy, used while the probe is missing): >= 2 of the 3 T=0 direct runs correct.
         Not independent of the NL stream of the dual-stream gate; see REPORT.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sqlite3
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
MIN_COVERAGE = 0.95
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
                if r.get("error"):
                    continue  # API failure -> missing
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


def ms(xs):
    return dict(zip(("mean", "std"), mstd(xs)))


def fmt(m, s=None, pct=True, nd=1):
    if m is None:
        return "pending"
    k = 100 if pct else 1
    if s is None:
        return f"{m*k:.{nd}f}"
    return f"{m*k:.{nd}f} ± {s*k:.{nd}f}"


def _clean(t):
    t = norm_text(t)
    for p in PREAMBLES:
        t = re.sub(p, "", t)
    return t.strip()


def similarity(items: list[Item]) -> np.ndarray:
    from sklearn.feature_extraction.text import TfidfVectorizer
    X = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit_transform([_clean(i.text) for i in items])
    return (X @ X.T).toarray()


def neighbors(items: list[Item]) -> list[set[int]]:
    """Near-duplicates: same Atkins exercise number (e1.1(a) / e1.1(b) / e1.1(a)(b) ...), or TF-IDF cosine
    >= NEAR_DUP_COS on the problem text after removing the shared Atkins preambles."""
    S = similarity(items)

    def stem(it):
        m = re.match(r"^([ep]\d+\.\d+)", it.problemid)
        return it.subset + ":" + m.group(1) if (it.subset == "atkins" and m) else None

    stems = [stem(i) for i in items]
    return [{b for b in range(len(items)) if b != a and (S[a, b] >= NEAR_DUP_COS or
                                                         (stems[a] is not None and stems[a] == stems[b]))}
            for a in range(len(items))]


def per_item(items: list[Item], P: dict) -> dict:
    """Per-item answers / correctness. None = missing record."""
    R = {"direct": {}, "pot": {}, "dpred": {}, "ppred": {}, "sc": {}, "sc_sup": {}, "sc_pred": {}, "prior": {},
         "how": {"full": 0, "scaled": 0}, "pot_exec_fail": 0, "pot_present": 0, "nl_unparsed": 0, "nl_present": 0}
    for r in T0_SEEDS:
        dc, pc, dp, pp = [], [], [], []
        for it in items:
            rd, rp = P["direct"].get((it.key, r)), P["pot"].get((it.key, r))
            a = rd["pred"] if rd else None
            b = rp["pred"] if rp else None
            dp.append(a)
            pp.append(b)
            dc.append(score(a, it) if rd else None)
            pc.append(score(b, it) if rp else None)
            if rd:
                R["nl_present"] += 1
                R["nl_unparsed"] += a is None
                h = score_how(a, it)
                if h != "wrong":
                    R["how"][h] += 1
            if rp:
                R["pot_present"] += 1
                R["pot_exec_fail"] += not rp.get("exec_ok")
        R["direct"][r], R["pot"][r], R["dpred"][r], R["ppred"][r] = dc, pc, dp, pp
    for s, seeds in SC_SEEDS.items():
        cor, sup, prd = [], [], []
        for it in items:
            recs = [P["sc"].get((it.key, x)) for x in seeds]
            if any(x is None for x in recs):
                cor.append(None), sup.append(None), prd.append(None)
                continue
            v, k = sc_vote([x["pred"] for x in recs])
            cor.append(score(v, it)), sup.append(k), prd.append(v)
        R["sc"][s], R["sc_sup"][s], R["sc_pred"][s] = cor, sup, prd
    pk = []
    for j, x in enumerate(PRIOR_SEEDS):
        R["prior"][j] = [score(P["prior"][(it.key, x)]["pred"], it) if (it.key, x) in P["prior"] else None
                         for it in items]
    for i in range(len(items)):
        v = [R["prior"][j][i] for j in range(3)]
        pk.append(None if any(x is None for x in v) else sum(v))
    R["prior_k"] = pk
    R["greedy_k"] = [None if any(R["direct"][r][i] is None for r in T0_SEEDS) else sum(R["direct"][r][i] for r in T0_SEEDS)
                     for i in range(len(items))]
    return R


def coverage(flags) -> float:
    return sum(1 for f in flags if f is not None) / len(flags)


def subset_acc(flags, items):
    if coverage(flags) < MIN_COVERAGE:
        return None
    out = {}
    for s in SUBSETS:
        v = [flags[i] for i, it in enumerate(items) if it.subset == s and flags[i] is not None]
        out[s] = sum(v) / len(v)
    v = [f for f in flags if f is not None]
    out["all"] = sum(v) / len(v)
    out["n_scored"] = len(v)
    out["macro"] = float(np.mean([out[s] for s in SUBSETS]))
    return out


def analyze_model(model: str, version: str) -> dict:
    items = load_version(version)
    n = len(items)
    P = load_preds(model)
    R = per_item(items, P)
    res = {"model": model, "version": version, "n": n,
           "coverage": {"direct": [coverage(R["direct"][r]) for r in T0_SEEDS],
                        "pot": [coverage(R["pot"][r]) for r in T0_SEEDS],
                        "sc": [coverage(R["sc"][s]) for s in range(3)],
                        "prior_probe": coverage(R["prior_k"])},
           "scored_via_scaled_unit_clause": R["how"]["scaled"], "scored_via_full_value": R["how"]["full"],
           "nl_unparsed_rate": R["nl_unparsed"] / max(1, R["nl_present"]),
           "pot_no_output_rate": R["pot_exec_fail"] / max(1, R["pot_present"])}
    have_sc = all(c >= MIN_COVERAGE for c in res["coverage"]["sc"])
    have_probe = res["coverage"]["prior_probe"] >= MIN_COVERAGE
    res["have_sc"], res["have_prior_probe"] = have_sc, have_probe

    # ---------------- accuracy per method
    acc = {}
    for name, key, seeds in [("Direct CoT (T=0)", "direct", T0_SEEDS), ("Program-of-thought (T=0)", "pot", T0_SEEDS),
                             ("Self-consistency 5 (T=0.7)", "sc", [0, 1, 2]),
                             ("Direct CoT, 1 sample (T=0.7)", "prior", [0, 1, 2])]:
        per_seed = [subset_acc(R[key][s], items) for s in seeds]
        ok = [p for p in per_seed if p is not None]
        acc[name] = {"per_seed": per_seed, "n_runs": len(ok),
                     **{f: ms([p[f] for p in ok]) for f in list(SUBSETS) + ["all", "macro", "n_scored"]}}
    res["accuracy"] = acc

    # ---------------- gates and information accounting
    nbrs = neighbors(items)
    res["near_duplicates"] = {"threshold_cos": NEAR_DUP_COS, "items_with_neighbor": sum(1 for x in nbrs if x),
                              "mean_neighbors": float(np.mean([len(x) for x in nbrs]))}
    PRg = [k is not None and k >= 2 for k in R["greedy_k"]]
    PRp = [k is not None and k >= 2 for k in R["prior_k"]] if have_probe else None
    res["base_rate_prior_recoverable"] = {"greedy_proxy": sum(PRg) / n, "probe": (sum(PRp) / n) if PRp else None}
    res["greedy_k_hist"] = {str(k): R["greedy_k"].count(k) for k in range(4)}
    res["prior_k_hist"] = {str(k): R["prior_k"].count(k) for k in range(4)} if have_probe else None
    gates = {}

    def gate_stats(name, admitted, stored_correct, note=""):
        per = []
        for s in range(3):
            A = [bool(a) for a in admitted[s]]
            SC_ = [bool(c) for c in stored_correct[s]]
            idxA = [i for i in range(n) if A[i]]
            nA = len(idxA)
            d = {"n_admitted": nA, "admission_rate": nA / n, "precision": (sum(SC_[i] for i in idxA) / nA) if nA else None}
            for tag, PR in (("greedy", PRg), ("probe", PRp)):
                if PR is None:
                    d[f"frac_prior_recoverable_{tag}"] = None
                    d[f"n_admitted_not_pr_{tag}"] = None
                    d[f"n_admitted_not_pr_correct_{tag}"] = None
                    continue
                d[f"frac_prior_recoverable_{tag}"] = (sum(PR[i] for i in idxA) / nA) if nA else None
                nonpr = [i for i in idxA if not PR[i]]
                d[f"n_admitted_not_pr_{tag}"] = len(nonpr)
                d[f"n_admitted_not_pr_correct_{tag}"] = sum(SC_[i] for i in nonpr)
            # admitted AND correct: fraction prior-recoverable
            idxAC = [i for i in idxA if SC_[i]]
            d["frac_pr_among_admitted_correct_greedy"] = (sum(PRg[i] for i in idxAC) / len(idxAC)) if idxAC else None
            d["frac_pr_among_admitted_correct_probe"] = ((sum(PRp[i] for i in idxAC) / len(idxAC)) if (idxAC and PRp) else None)
            # gain proxy: stateless-wrong (direct T=0, same run) items with an admitted, correct near-duplicate
            wrong = [i for i in range(n) if R["direct"][s][i] is False]
            ub_any = [i for i in wrong if any(A[j] for j in nbrs[i])]
            ub_cor = [i for i in wrong if any(A[j] and SC_[j] for j in nbrs[i])]
            d.update({"n_stateless_wrong": len(wrong), "gain_ub_items_any_admitted_neighbor": len(ub_any),
                      "gain_ub_items_correct_admitted_neighbor": len(ub_cor), "gain_ub_pp": len(ub_cor) / n,
                      "ub_item_uids": [items[i].uid for i in ub_cor]})
            per.append(d)
        summ = {f: ms([p[f] for p in per]) for f in per[0] if f != "ub_item_uids"}
        gates[name] = {"note": note, "per_seed": per, **summ}

    agree = {s: [R["dpred"][s][i] is not None and R["ppred"][s][i] is not None and isclose(R["dpred"][s][i], R["ppred"][s][i])
                 for i in range(n)] for s in range(3)}
    gate_stats("Dual-stream agreement (NL vs program within 5%)", agree, R["direct"],
               "precision judged on the NL answer")
    gate_stats("Dual-stream agreement, program answer stored", agree, R["pot"], "precision judged on the program answer")
    if have_sc:
        gate_stats("NL self-consistency majority >= 4/5", {s: [k is not None and k >= 4 for k in R["sc_sup"][s]] for s in range(3)}, R["sc"])
        gate_stats("NL self-consistency majority >= 3/5", {s: [k is not None and k >= 3 for k in R["sc_sup"][s]] for s in range(3)}, R["sc"])
    gate_stats("Oracle: NL answer verified by gold", {s: [bool(x) for x in R["direct"][s]] for s in range(3)}, R["direct"])
    any_ok = {s: [bool(R["direct"][s][i]) or bool(R["pot"][s][i]) for i in range(n)] for s in range(3)}
    gate_stats("Oracle: NL or program answer verified by gold", any_ok, any_ok, "stores whichever stream is correct")
    res["gates"] = gates
    res["stream_accuracy"] = {"NL (direct T=0)": acc["Direct CoT (T=0)"]["all"],
                              "Program (PoT T=0)": acc["Program-of-thought (T=0)"]["all"]}
    # disagreement structure of the two streams (run-averaged counts)
    cells = []
    for s in range(3):
        c = {"nl_right_prog_right": 0, "nl_right_prog_wrong": 0, "nl_wrong_prog_right": 0, "nl_wrong_prog_wrong": 0,
             "both_wrong_but_agree": 0, "prog_missing": 0}
        for i in range(n):
            if R["pot"][s][i] is None:
                c["prog_missing"] += 1
                continue
            a, b = bool(R["direct"][s][i]), bool(R["pot"][s][i])
            c[f"nl_{'right' if a else 'wrong'}_prog_{'right' if b else 'wrong'}"] += 1
            if not a and not b and agree[s][i]:
                c["both_wrong_but_agree"] += 1
        cells.append(c)
    res["stream_2x2"] = {k: ms([c[k] for c in cells]) for k in cells[0]}
    # what the agreed-but-wrong admissions look like (NL answer vs gold)
    cat = {"sign flip": 0, "power-of-ten off": 0, "within 5-15%": 0, "other": 0}
    for s in range(3):
        for i, it in enumerate(items):
            if not agree[s][i] or R["direct"][s][i]:
                continue
            a, g = R["dpred"][s][i], it.gold
            ratio = abs(a / g) if (a and g) else None
            if isclose(-a, g) or (it.pow10 and isclose(-a, it.answer_number)):
                cat["sign flip"] += 1
            elif ratio and round(np.log10(ratio)) != 0 and abs(np.log10(ratio) - round(np.log10(ratio))) < 0.03:
                cat["power-of-ten off"] += 1
            elif ratio and abs(a / g - 1) < 0.15:
                cat["within 5-15%"] += 1
            else:
                cat["other"] += 1
    res["agreed_wrong_breakdown_per_run"] = {k: v / 3 for k, v in cat.items()}
    res["_items"] = [{"uid": it.uid, "pid": it.problemid, "key": it.key, "prior_k": R["prior_k"][i], "greedy_k": R["greedy_k"][i],
                      "direct": [R["direct"][s][i] for s in range(3)], "pot": [R["pot"][s][i] for s in range(3)],
                      "sc": [R["sc"][s][i] for s in range(3)], "sc_sup": [R["sc_sup"][s][i] for s in range(3)],
                      "agree": [agree[s][i] for s in range(3)], "n_neighbors": len(nbrs[i])}
                     for i, it in enumerate(items)]
    return res


def partial_direct(model: str, ref: str, version: str) -> dict | None:
    """Direct T=0 accuracy of `model` on the items whose 3 runs all completed, paired with `ref` on the same items."""
    items = load_version(version)
    P, Q = load_preds(model), load_preds(ref)
    ok = [it for it in items if all((it.key, r) in P["direct"] for r in T0_SEEDS)]
    if not ok:
        return None
    out = {"model": model, "ref": ref, "version": version, "n_items": len(ok),
           "subset_counts": {s: sum(1 for it in ok if it.subset == s) for s in SUBSETS}}
    for name, PP in ((model, P), (ref, Q)):
        accs = [sum(score(PP["direct"].get((it.key, r), {}).get("pred"), it) for it in ok) / len(ok) for r in T0_SEEDS]
        out[name] = ms(accs)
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
        d = out.setdefault(model, {"calls": 0, "in_tokens": 0, "out_tokens": 0, "usd": 0.0, "rmb": 0.0,
                                   "peak_calls": 0, "cache_hit_in_tokens": 0, "by_tag": {}})
        d["calls"] += 1
        d["in_tokens"] += i
        d["out_tokens"] += o
        d["cache_hit_in_tokens"] += u.get("prompt_cache_hit_tokens") or 0
        d["by_tag"][tag] = d["by_tag"].get(tag, 0) + 1
        if prov == "deepseek":
            c = (i * 0.15 + o * 0.60) / 1e6  # cache-miss input price for all input: upper bound
            if _peak(ts):
                c *= 2
                d["peak_calls"] += 1
            d["usd"] += c
        else:
            if model.endswith("-flash"):  # free Zhipu models
                rin, rout = 0.0, 0.0
            elif model == "glm-4.7":
                rin, rout = (2.0, 8.0) if o < 200 else (3.0, 14.0)
            elif model == "glm-4.5-air":
                rin, rout = (0.8, 2.0) if o < 200 else (0.8, 6.0)
            else:
                rin, rout = 3.0, 14.0
            c = (i * rin + o * rout) / 1e6
            d["rmb"] += c
            d["usd"] += c / rmb_per_usd
    return out


# ---------------------------------------------------------------- tables
def tables(all_res: dict, partial: dict, cost: dict) -> str:
    L = []
    keys = list(all_res)
    for version in ("v229", "v223"):
        L.append(f"\n### Accuracy, SciBench-chem {version[1:]}-item version (%, mean ± std over 3 runs)\n")
        L.append("| Backbone | Method | runs | atkins | chemmc | quan | matter | **micro (all items)** | macro (4 subsets) |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for k in keys:
            r = all_res[k]
            if r["version"] != version:
                continue
            for meth, a in r["accuracy"].items():
                L.append(f"| {r['model']} | {meth} | {a['n_runs']} | " + " | ".join(fmt(a[s]["mean"], a[s]["std"]) for s in SUBSETS)
                         + f" | **{fmt(a['all']['mean'], a['all']['std'])}** | {fmt(a['macro']['mean'], a['macro']['std'])} |")
            its = load_version(version)
            L.append(f"\nn items: " + ", ".join(f"{s} {sum(1 for i in its if i.subset == s)}" for s in SUBSETS)
                     + f", total {len(its)}. PoT runs scored over the items whose API call succeeded "
                     f"(coverage {', '.join(f'{c*100:.1f}%' for c in r['coverage']['pot'])}).")
        for k, p in partial.items():
            if p["version"] != version:
                continue
            L.append(f"\nPartial second backbone, direct CoT T=0 only (paid GLM balance ran out after {p['n_items']} items): "
                     f"{p['model']} {fmt(p[p['model']]['mean'], p[p['model']]['std'])} vs {p['ref']} "
                     f"{fmt(p[p['ref']]['mean'], p[p['ref']]['std'])} on the same {p['n_items']} items "
                     f"({', '.join(f'{s} {c}' for s, c in p['subset_counts'].items())}).")
    version = "v229"
    for k in keys:
        r = all_res[k]
        if r["version"] != version:
            continue
        m = r["model"]
        L.append(f"\n### Admission gates, {m}, {version[1:]}-item version (mean ± std over 3 runs)\n")
        L.append("| Gate | admitted (of n) | admission rate % | precision % (admitted and correct) |")
        L.append("|---|---|---|---|")
        for g, d in r["gates"].items():
            L.append(f"| {g} | {d['n_admitted']['mean']:.1f} / {r['n']} | {fmt(d['admission_rate']['mean'], d['admission_rate']['std'])}"
                     f" | {fmt(d['precision']['mean'], d['precision']['std'])} |")
        nl, pg = r["stream_accuracy"]["NL (direct T=0)"], r["stream_accuracy"]["Program (PoT T=0)"]
        L.append(f"\nStream accuracies: NL {fmt(nl['mean'], nl['std'])}, program {fmt(pg['mean'], pg['std'])}. "
                 "Two-stream outcome per run (mean counts): " + ", ".join(f"{a} {b['mean']:.1f}" for a, b in r["stream_2x2"].items()) + ". "
                 "Agreed-but-wrong admissions per run, by how the NL answer misses the gold: "
                 + ", ".join(f"{a} {b:.1f}" for a, b in r["agreed_wrong_breakdown_per_run"].items()) + ".")
        L.append(f"\n### Information accounting, {m}, {version[1:]}-item version\n")
        L.append("| Gate | admitted | % of admitted that are prior-recoverable (T=0.7 probe) | same, greedy proxy | admitted, NOT prior-recoverable (greedy) | ... of which correct |")
        L.append("|---|---|---|---|---|---|")
        for g, d in r["gates"].items():
            if "program answer stored" in g:
                continue
            L.append(f"| {g} | {d['n_admitted']['mean']:.1f} | {fmt(d['frac_prior_recoverable_probe']['mean'], d['frac_prior_recoverable_probe']['std'])}"
                     f" | **{fmt(d['frac_prior_recoverable_greedy']['mean'], d['frac_prior_recoverable_greedy']['std'])}**"
                     f" | {d['n_admitted_not_pr_greedy']['mean']:.1f} | {d['n_admitted_not_pr_correct_greedy']['mean']:.1f} |")
        br = r["base_rate_prior_recoverable"]
        L.append(f"\nBase rate over all {r['n']} items: greedy proxy {fmt(br['greedy_proxy'])}%, T=0.7 probe {fmt(br['probe'])}"
                 f"{'%' if br['probe'] is not None else ''}. Greedy runs correct per item (0/1/2/3 of 3): "
                 + "/".join(str(r['greedy_k_hist'][str(i)]) for i in range(4)) + ".")
        L.append(f"\n### Upper-bound gain proxy, {m}, {version[1:]}-item version\n")
        L.append("| Gate | stateless-wrong items | with an admitted near-duplicate | ... with a correct admitted near-duplicate | upper-bound gain (pp of n) |")
        L.append("|---|---|---|---|---|")
        for g, d in r["gates"].items():
            if "program answer stored" in g or ">= 3/5" in g:
                continue
            L.append(f"| {g} | {d['n_stateless_wrong']['mean']:.1f} | {d['gain_ub_items_any_admitted_neighbor']['mean']:.1f}"
                     f" | {d['gain_ub_items_correct_admitted_neighbor']['mean']:.1f} | {fmt(d['gain_ub_pp']['mean'], d['gain_ub_pp']['std'])} |")
        nd = r["near_duplicates"]
        L.append(f"\nNear-duplicate graph: {nd['items_with_neighbor']} of {r['n']} items have at least one near-duplicate.")
    L.append("\n### Cost (all calls tagged e6_*, including pilots; DeepSeek at list price with cache-miss input, x2 for peak-hour calls)\n")
    L.append("| Model | successful calls | input tokens | output tokens | cost | calls at peak price |")
    L.append("|---|---|---|---|---|---|")
    for m, d in cost.items():
        c = f"US$ {d['usd']:.3f}" if m.startswith("deepseek") else f"RMB {d['rmb']:.2f} (≈ US$ {d['usd']:.2f})"
        L.append(f"| {m} | {d['calls']} | {d['in_tokens']:,} | {d['out_tokens']:,} | {c} | {d['peak_calls'] if m.startswith('deepseek') else '–'} |")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["deepseek-flash"])
    ap.add_argument("--partial", nargs="*", default=["glm-4.7"],
                    help="models with only a partial direct-T=0 run (paired with the first --models entry)")
    args = ap.parse_args()
    all_res = {}
    for m in args.models:
        for v in ("v229", "v223"):
            all_res[f"{m}|{v}"] = analyze_model(m, v)
    partial = {}
    for m in args.partial:
        for v in ("v229", "v223"):
            p = partial_direct(m, args.models[0], v)
            if p:
                partial[f"{m}|{v}"] = p
    cost = costs()
    RES.mkdir(parents=True, exist_ok=True)
    slim = {k: {kk: vv for kk, vv in v.items() if kk != "_items"} for k, v in all_res.items()}
    (RES / "results.json").write_text(json.dumps({"results": slim, "partial_direct_only": partial, "cost": cost,
                                                  "generated": dt.datetime.now(dt.timezone.utc).isoformat()}, indent=1))
    (RAW / "per_item_flags.json").write_text(json.dumps({k: v["_items"] for k, v in all_res.items()}))
    t = tables(all_res, partial, cost)
    (RES / "tables.md").write_text(t)
    print(t)


if __name__ == "__main__":
    main()
