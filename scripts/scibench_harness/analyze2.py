"""Analysis for the H3 harness (structure-level self-consistency with execution, adaptive escalation).

--split dev  : design-time summary of runs/raw/scibench_harness/<model>/h3_dev[_tag].jsonl (43 dev items, all views):
               accuracy of every view and of the candidate decision policies, agreement precision, operator use.
--split test : frozen comparison on the 229- and 223-item test versions: direct CoT, SC@2/3, ChemAgent-style memory,
               dual-stream memory, the earlier H2 harness (with honest call accounting) and H3; paired item-level
               bootstrap CIs of H3 against direct, SC@3 and ChemAgent; calls / tokens per item; error classes; subsets.
Writes runs/results/scibench_harness/h3_tables.md and h3_results.json (test) or prints (dev).

Usage: python scripts/scibench_harness/analyze2.py --split dev --model gpt-6-luna [--tag x]
       python scripts/scibench_harness/analyze2.py --split test --models gpt-6-luna gpt-6-sol
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sbh import RAW, RES, isclose, load_dev, load_e6_arm, load_version, read_jsonl, score  # noqa: E402
from analyze import arm_e6, arm_sc, arm_stream, error_classes, harness_arms  # noqa: E402
from run_harness2 import agree, decide, majority  # noqa: E402

VERSIONS = ("v229", "v223")
N_BOOT = 10000


# ------------------------------------------------------------------ dev summary
def dev_summary(model: str, tag: str) -> None:
    items = {it.key: it for it in load_dev()}
    fname = f"h3_dev{('_' + tag) if tag else ''}.jsonl"
    recs = [r for r in read_jsonl(RAW / model / fname) if r["key"] in items]
    if not recs:
        print("no dev records"); return
    for r in recs:
        r.setdefault("pow10", items[r["key"]].pow10)
    n = len(recs)
    print(f"# dev split, {model}, {fname}: {n} records, seeds {sorted({r['seed'] for r in recs})}")

    def acc(f):
        return 100 * sum(1 for r in recs if score(f(r), items[r['key']])) / n

    views = {"struct0 (A)": lambda r: r["struct0"].get("value"), "cot0 (B)": lambda r: r["cot0"].get("value"),
             "struct1 (C, T=0.7)": lambda r: (r.get("struct1") or {}).get("value"),
             "cot1 (D, T=0.7)": lambda r: (r.get("cot1") or {}).get("value"),
             "struct0 no sign rule": lambda r: r["struct0"].get("value_nosign"),
             "struct0 model values": lambda r: r["struct0"].get("value_model"),
             "struct0 attempt0 only": lambda r: ((r["struct0"].get("attempt0") or {}).get("trusted") or {}).get("value"),
             "A else B (fallback)": lambda r: r["struct0"].get("value") if r["struct0"].get("value") is not None else r["cot0"].get("value")}
    for k, f in views.items():
        print(f"  {k:28s} {acc(f):5.1f}")
    print("  oracle A|B                  %.1f" % (100 * sum(1 for r in recs if score(r['struct0'].get('value'), items[r['key']]) or score(r['cot0'].get('value'), items[r['key']])) / n))
    print("  oracle A|B|C|D              %.1f" % (100 * sum(1 for r in recs if any(score((r.get(v) or {}).get('value'), items[r['key']]) for v in ('struct0', 'cot0', 'struct1', 'cot1'))) / n))
    for fb in ("struct_clean_else_cot", "cot", "struct"):
        ds = [decide(r, fb) for r in recs]
        a = 100 * sum(1 for r, d in zip(recs, ds) if score(d["pred"], items[r["key"]])) / n
        calls = np.mean([sum(1 for c in r["calls"] if c["stage"].split("_repair")[0] in d["stages"]) for r, d in zip(recs, ds)])
        routes = {}
        for d in ds:
            routes[d["route"].split(":")[0]] = routes.get(d["route"].split(":")[0], 0) + 1
        print(f"  policy fallback={fb:22s} acc {a:5.1f}  adaptive calls/item {calls:.2f}  routes {routes}")
    # agreement precision
    ag = [(r, agree(r["struct0"].get("value"), r["cot0"].get("value"), r["pow10"])) for r in recs if r["struct0"].get("value") is not None and r["cot0"].get("value") is not None]
    n_ag = sum(1 for _, a in ag if a)
    prec = 100 * sum(1 for r, a in ag if a and score(r["struct0"]["value"], items[r["key"]])) / max(1, n_ag)
    print(f"  A,B both have a value: {len(ag)}/{n}; agree: {n_ag}; agreement precision {prec:.1f}%")
    dis = [r for r in recs if not agree(r["struct0"].get("value"), r["cot0"].get("value"), r["pow10"])]
    print(f"  disagreements: {len(dis)}; A right {sum(1 for r in dis if score(r['struct0'].get('value'), items[r['key']]))}, B right {sum(1 for r in dis if score(r['cot0'].get('value'), items[r['key']]))}, "
          f"C right {sum(1 for r in dis if score((r.get('struct1') or {}).get('value'), items[r['key']]))}, D right {sum(1 for r in dis if score((r.get('cot1') or {}).get('value'), items[r['key']]))}")
    ops = {}
    for r in recs:
        for op in (r["struct0"].get("attempt0") or {}).get("operators", []):
            ops[op] = ops.get(op, 0) + 1
    rep = sum(1 for r in recs if r["struct0"].get("repaired"))
    a0ok = sum(1 for r in recs if ((r["struct0"].get("attempt0") or {}).get("trusted") or {}).get("value") is not None)
    print(f"  struct0: attempt0 has value {a0ok}/{n}; repaired {rep}; operators used {ops}")
    for r in dis:
        it = items[r["key"]]
        print(f"    {it.subset}/{it.idx} gold={it.gold:.4g} A={r['struct0'].get('value')} B={r['cot0'].get('value')} C={(r.get('struct1') or {}).get('value')} D={(r.get('cot1') or {}).get('value')} "
              f"fails={r['struct0'].get('failures')} route={decide(r)['route']}")
    wrong = [r for r in recs if not score(decide(r)["pred"], items[r["key"]])]
    print("  wrong under frozen policy:")
    for r in wrong:
        it = items[r["key"]]
        print(f"    {it.subset}/{it.idx} gold={it.gold:.4g} pred={decide(r)['pred']} route={decide(r)['route']} A={r['struct0'].get('value')} B={r['cot0'].get('value')} ops={(r['struct0'].get('attempt0') or {}).get('operators')}")


# ------------------------------------------------------------------ test arms
def arm_h3(model: str, fname: str = "h3_test.jsonl") -> tuple[dict[int, dict], dict[str, dict[int, dict]]]:
    """H3 and its zero-extra-call sub-arms. calls = every LLM call actually made for the item (cached or not)."""
    recs = read_jsonl(RAW / model / fname)
    main: dict[int, dict] = {}
    subs: dict[str, dict[int, dict]] = {}

    def put(name, s, k, pred, calls, tin, tout, extra=None):
        subs.setdefault(name, {}).setdefault(s, {})[k] = {"pred": pred, "calls": calls, "in": tin, "out": tout, "extra": extra or {}}

    for r in recs:
        if any(c.get("error") for c in r["calls"]):
            continue
        k, s = r["key"], r["seed"]
        d = decide(r)
        usage = {}
        for c in r["calls"]:
            usage.setdefault(c["stage"].split("_repair")[0], {"calls": 0, "in": 0, "out": 0})
            u = usage[c["stage"].split("_repair")[0]]
            u["calls"] += 1; u["in"] += c["usage"]["in"]; u["out"] += c["usage"]["out"]

        def tot(stages):
            return (sum(usage[x]["calls"] for x in stages if x in usage), sum(usage[x]["in"] for x in stages if x in usage),
                    sum(usage[x]["out"] for x in stages if x in usage))
        c, i, o = tot(d["stages"])
        main.setdefault(s, {})[k] = {"pred": d["pred"], "calls": c, "in": i, "out": o,
                                     "extra": {"route": d["route"], "clean": r["struct0"].get("clean"), "ops": (r["struct0"].get("attempt0") or {}).get("operators", []),
                                               "tab": (r["struct0"].get("attempt0") or {}).get("n_tabulated", 0)}}
        v1, c1 = r["struct0"].get("value"), r["cot0"].get("value")
        ca, ia, oa = tot(["struct0"])
        cb, ib, ob = tot(["struct0", "cot0"])
        put("H3-A: structure only (v3, repair)", s, k, v1, ca, ia, oa)
        put("H3-A + fallback to CoT", s, k, v1 if v1 is not None else c1, cb, ib, ob)
        put("H3-AB: agree -> structure, else CoT", s, k, v1 if agree(v1, c1, r.get("pow10", 0)) else c1, cb, ib, ob)
        put("H3-AB: agree -> structure, else clean structure else CoT", s, k,
            v1 if agree(v1, c1, r.get("pow10", 0)) or r["struct0"].get("clean") else c1, cb, ib, ob)
        put("abl: H3-A no sign rule", s, k, r["struct0"].get("value_nosign"), ca, ia, oa)
        put("abl: H3-A values from the model", s, k, r["struct0"].get("value_model"), ca, ia, oa)
        put("abl: H3-A attempt0 only", s, k, ((r["struct0"].get("attempt0") or {}).get("trusted") or {}).get("value"), 1, usage.get("struct0", {}).get("in", 0), usage.get("struct0", {}).get("out", 0))
    return main, subs


def h2_honest(model: str) -> dict[str, dict[int, dict]]:
    """Earlier harness (harness_base.jsonl) with the direct-CoT call counted for the cross-check arms."""
    arms = harness_arms(model, "harness_base.jsonl")
    direct = arm_e6(model, "direct")
    out = {}
    for name in ("H2 + fallback to CoT", "H1 + fallback to CoT"):
        if name not in arms:
            continue
        new = {}
        for s, d in arms[name].items():
            new[s] = {}
            for k, r in d.items():
                dr = direct.get(s, {}).get(k) or direct.get(0, {}).get(k) or {"calls": 1, "in": 0, "out": 0}
                new[s][k] = {"pred": r["pred"], "calls": r["calls"] + dr["calls"], "in": r["in"] + dr["in"], "out": r["out"] + dr["out"], "extra": {}}
        out[f"{name} (v2 harness; direct call counted)"] = new
    return out


def acc_matrix(arm: dict[int, dict], items) -> np.ndarray:
    runs = sorted(arm)
    M = np.full((len(runs), len(items)), np.nan)
    for ri, s in enumerate(runs):
        for j, it in enumerate(items):
            r = arm[s].get(it.key)
            if r is not None:
                M[ri, j] = float(score(r["pred"], it))
    return M


def item_acc(arm, items):
    M = acc_matrix(arm, items)
    ia = np.nanmean(M, axis=0) if M.size else np.full(len(items), np.nan)
    return M, ia


def paired_boot(a: np.ndarray, b: np.ndarray, seed=0):
    mask = ~(np.isnan(a) | np.isnan(b))
    d = (a - b)[mask]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(N_BOOT, len(d)))
    m = d[idx].mean(axis=1) * 100
    return float(d.mean() * 100), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)), int(mask.sum())


def summarize(arm: dict[int, dict], items_by_v, refs: dict[str, dict[int, dict]]) -> dict:
    out = {"runs": len(arm)}
    for v, items in items_by_v.items():
        M, ia = item_acc(arm, items)
        per_run = np.nanmean(M, axis=1) * 100
        rec = {"acc_mean": float(np.mean(per_run)), "acc_sd": float(np.std(per_run, ddof=1)) if len(per_run) > 1 else 0.0,
               "acc_runs": [float(x) for x in per_run], "n": len(items), "coverage": float(np.mean(~np.isnan(ia)))}
        for rname, ref in refs.items():
            _, ra = item_acc(ref, items)
            dm, lo, hi, n = paired_boot(ia, ra)
            rec[f"vs {rname}"] = {"delta": dm, "ci95": [lo, hi], "n_paired": n}
        out[v] = rec
    calls = tin = tout = n = 0
    for s in arm:
        for k, r in arm[s].items():
            calls += r["calls"]; tin += r["in"]; tout += r["out"]; n += 1
    out["calls_per_item"] = calls / max(1, n)
    out["tok_in"] = tin / max(1, n)
    out["tok_out"] = tout / max(1, n)
    return out


def subset_table(arms: dict[str, dict[int, dict]], items) -> list[str]:
    subs = ("atkins", "chemmc", "quan", "matter")
    md = ["| arm | " + " | ".join(f"{s} (n={sum(1 for it in items if it.subset == s)})" for s in subs) + " |", "| --- |" + " --- |" * len(subs)]
    for name, arm in arms.items():
        row = []
        for s in subs:
            its = [it for it in items if it.subset == s]
            _, ia = item_acc(arm, its)
            row.append(f"{np.nanmean(ia)*100:.1f}")
        md.append(f"| {name} | " + " | ".join(row) + " |")
    return md


def fmt_cell(rec: dict, v: str, refs: list[str]) -> str:
    if v not in rec:
        return "–"
    r = rec[v]
    s = f"{r['acc_mean']:.1f}" + (f" ± {r['acc_sd']:.1f}" if rec["runs"] > 1 else "")
    parts = []
    for rn in refs:
        d = r.get(f"vs {rn}")
        if d:
            parts.append(f"{d['delta']:+.1f} [{d['ci95'][0]:+.1f}, {d['ci95'][1]:+.1f}]")
    if parts:
        s += " (" + "; ".join(parts) + ")"
    if r["coverage"] < 0.999:
        s += f" [cov {r['coverage']*100:.0f}%]"
    return s


def test_tables(models: list[str]) -> None:
    items_by_v = {v: load_version(v) for v in VERSIONS}
    results, md = {}, []
    md.append("# SciBench chemistry: H3 (structure-level self-consistency with execution) vs. baselines and ChemAgent-style memory\n")
    md.append("Accuracy in % (mean ± sd over runs). In parentheses: paired item-level bootstrap differences (10,000 resamples, item accuracies "
              "averaged over runs) against direct CoT; SC@3; ChemAgent-style memory, each with its 95% CI. Calls / tokens per item count every LLM call an "
              "arm consumes (for the cross-check and H3 arms this includes the chain-of-thought call). Dev/test protocol: all H3 design choices were frozen "
              "on the 43 `*_sol.json` dev items (disjoint from both test versions).\n")
    for model in models:
        arms: dict[str, dict[int, dict]] = {}
        arms["direct CoT (T=0)"] = arm_e6(model, "direct")
        pot = arm_e6(model, "pot")
        if pot:
            arms["PoT (T=0, sandbox)"] = pot
        sc2 = arm_sc(model, 2, [[100, 101], [103, 104], [106, 107]])
        if sc2:
            arms["self-consistency @2 (T=0.7)"] = sc2
        sc3 = arm_sc(model, 3, [[100, 101, 102], [103, 104, 105], [106, 107, 108]])
        if sc3:
            arms["self-consistency @3 (T=0.7)"] = sc3
        sc5 = arm_sc(model, 5, [[100, 101, 102, 103, 104]])
        if sc5:
            arms["self-consistency @5 (T=0.7)"] = sc5
        dual = arm_stream(model, "dual.jsonl")
        if dual:
            arms["dual-stream memory (ICLR'27 re-impl.)"] = dual
        ca = arm_stream(model, "chemagent.jsonl")
        if ca:
            arms["ChemAgent-style memory (ICLR'25 re-impl.)"] = ca
        cad = arm_stream(model, "chemagent_devlib.jsonl")
        if cad:
            arms["ChemAgent-style memory, library seeded from the 43 dev items"] = cad
        h3t, _ = arm_h3(model, "h3_test_tmpl.jsonl")
        if h3t:
            arms["H3 + verified dev-template memory (36/242 prompts retrieve a template)"] = h3t
        arms.update(h2_honest(model))
        h3, subs = arm_h3(model)
        if h3:
            arms["**H3**: structure+CoT, escalate on disagreement (frozen policy)"] = h3
            arms.update(subs)
        refs = {"direct": arms["direct CoT (T=0)"]}
        if sc3:
            refs["SC@3"] = sc3
        if ca:
            refs["ChemAgent"] = ca
        if cad:
            refs["ChemAgent+devlib"] = cad
        if dual:
            refs["dual-stream"] = dual
        summ = {name: summarize(a, items_by_v, refs) for name, a in arms.items() if a}
        res_m = {"arms": summ, "error_classes_v229": {name: error_classes(a, items_by_v["v229"]) for name, a in arms.items() if a}}
        if h3:
            routes = {}
            n = 0
            for s in h3:
                for k, r in h3[s].items():
                    if any(it.key == k for it in items_by_v["v229"]):
                        routes[r["extra"]["route"].split(":")[0]] = routes.get(r["extra"]["route"].split(":")[0], 0) + 1; n += 1
            res_m["h3_routes_v229"] = {k: v / max(1, n) for k, v in routes.items()}
            # route-level accuracy
            ra = {}
            for s in h3:
                for it in items_by_v["v229"]:
                    r = h3[s].get(it.key)
                    if r:
                        rt = r["extra"]["route"].split(":")[0]
                        ra.setdefault(rt, [0, 0]); ra[rt][0] += score(r["pred"], it); ra[rt][1] += 1
            res_m["h3_route_accuracy_v229"] = {k: [v[0] / v[1], v[1]] for k, v in ra.items()}
            ops = {}
            for s in h3:
                for k, r in h3[s].items():
                    for op in r["extra"]["ops"]:
                        ops[op] = ops.get(op, 0) + 1
            res_m["h3_operator_use"] = ops
        # run-to-run variance: per-run accuracies (229) and all run-pair differences H3_i - ref_j with an exact sign test
        if h3:
            from math import comb
            def per_run(arm):
                M = acc_matrix(arm, items_by_v["v229"])
                return [float(np.nanmean(M[i]) * 100) for i in range(M.shape[0])]
            runvar = {"H3": per_run(h3)}
            for rname, ref in refs.items():
                hr, rr = per_run(h3), per_run(ref)
                diffs = [a - b for a in hr for b in rr]
                pos = sum(1 for d in diffs if d > 0); neg = sum(1 for d in diffs if d < 0); n = pos + neg
                k = min(pos, neg)
                p = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1.0
                runvar[rname] = {"runs": rr, "pair_diffs": diffs, "pos": pos, "neg": neg, "sign_test_p_two_sided": p,
                                 "min_diff": min(diffs), "max_diff": max(diffs)}
            res_m["h3_run_variance_v229"] = runvar
        # discordant items between H3 and each reference (229 version; item accuracies averaged over runs)
        if h3:
            disc = {}
            for rname, ref in refs.items():
                _, a = item_acc(h3, items_by_v["v229"])
                _, b = item_acc(ref, items_by_v["v229"])
                m = ~(np.isnan(a) | np.isnan(b))
                disc[rname] = {"h3_better": int(np.sum((a > b) & m)), "ref_better": int(np.sum((a < b) & m)),
                               "h3_better_sum": float(np.sum(np.clip(a - b, 0, None)[m])), "ref_better_sum": float(np.sum(np.clip(b - a, 0, None)[m]))}
            res_m["h3_discordant_v229"] = disc
        results[model] = res_m
        md.append(f"\n## {model}\n")
        md.append(f"| arm | runs | 229-item acc (Δ vs {'; '.join(refs)}) | 223-item acc (Δ vs direct) | calls/item | tok in/out per item |")
        md.append("| --- | --- | --- | --- | --- | --- |")
        for name, s in summ.items():
            md.append(f"| {name} | {s['runs']} | {fmt_cell(s, 'v229', list(refs))} | {fmt_cell(s, 'v223', ['direct'])} | {s['calls_per_item']:.2f} | {s['tok_in']:.0f} / {s['tok_out']:.0f} |")
        md.append("\n### Error classes (229 items, wrong answers per run)\n")
        md.append("| arm | sign flip | power of ten | 5–15% off | genuine | no answer | total wrong |")
        md.append("| --- | --- | --- | --- | --- | --- | --- |")
        for name, ec in res_m["error_classes_v229"].items():
            md.append(f"| {name} | {ec['sign']:.1f} | {ec['pow10']:.1f} | {ec['5-15%']:.1f} | {ec['genuine']:.1f} | {ec['none']:.1f} | {sum(ec.values()):.1f} |")
        md.append("\n### Subsets (229 items, mean over runs)\n")
        md.extend(subset_table({k: v for k, v in arms.items() if v and not k.startswith("abl")}, items_by_v["v229"]))
        if h3:
            md.append("\n### H3 routes (229 items, all runs)\n")
            md.append("- route frequency: " + ", ".join(f"{k} {v*100:.1f}%" for k, v in res_m["h3_routes_v229"].items()))
            md.append("- route accuracy (n): " + ", ".join(f"{k} {v[0]*100:.1f}% ({v[1]})" for k, v in res_m["h3_route_accuracy_v229"].items()))
            md.append("- numeric operators used in structure A: " + (", ".join(f"{k} {v}" for k, v in res_m["h3_operator_use"].items()) or "none"))
            md.append("\n### Run-to-run variance (229 items): per-run accuracies and all run-pair differences H3_i − ref_j\n")
            md.append(f"- H3 per run: {', '.join(f'{x:.1f}' for x in res_m['h3_run_variance_v229']['H3'])}")
            for rname, rv in res_m["h3_run_variance_v229"].items():
                if rname == "H3":
                    continue
                md.append(f"- {rname} per run: {', '.join(f'{x:.1f}' for x in rv['runs'])}; H3_i − ref_j over {len(rv['pair_diffs'])} run pairs: "
                          f"min {rv['min_diff']:+.1f}, max {rv['max_diff']:+.1f}, positive {rv['pos']}/{rv['pos']+rv['neg']} (exact two-sided sign test p = {rv['sign_test_p_two_sided']:.3f}; run pairs are not independent)")
            md.append("- discordant items (229, run-averaged): " + "; ".join(
                f"vs {k}: H3 better on {v['h3_better']} items (+{v['h3_better_sum']:.1f}), {k} better on {v['ref_better']} (+{v['ref_better_sum']:.1f})"
                for k, v in res_m["h3_discordant_v229"].items()))
    RES.mkdir(parents=True, exist_ok=True)
    (RES / "h3_results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False, default=float))
    (RES / "h3_tables.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


def subset_summary(model: str, fname: str) -> str:
    """Frontier check on a fixed subset: H3 against its own direct-CoT view (same seed) and structure-only view."""
    recs = [r for r in read_jsonl(RAW / model / fname) if not any(c.get("error") for c in r["calls"])]
    out = []
    for v in VERSIONS:
        items = {it.key: it for it in load_version(v)}
        rs = [r for r in recs if r["key"] in items]
        if not rs:
            continue
        h = np.array([float(score(decide(r)["pred"], items[r["key"]])) for r in rs])
        c = np.array([float(score(r["cot0"].get("value"), items[r["key"]])) for r in rs])
        a = np.array([float(score(r["struct0"].get("value"), items[r["key"]])) for r in rs])
        calls = np.mean([sum(1 for x in r["calls"] if x["stage"].split("_repair")[0] in decide(r)["stages"]) for r in rs])
        d, lo, hi, n = paired_boot(h, c)
        out.append(f"- {model}, {v} subset n={n}: H3 {h.mean()*100:.1f} (calls/item {calls:.2f}) vs direct CoT {c.mean()*100:.1f}: {d:+.1f} [{lo:+.1f}, {hi:+.1f}]; structure-only view {a.mean()*100:.1f}")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", choices=["dev", "test", "subset"])
    ap.add_argument("--file", default="h3_test_every4.jsonl")
    ap.add_argument("--model", default="gpt-6-luna")
    ap.add_argument("--models", nargs="+", default=None)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    if args.split == "dev":
        dev_summary(args.model, args.tag)
    elif args.split == "subset":
        txt = subset_summary(args.model, args.file)
        print(txt)
        with open(RES / "h3_frontier_subset.md", "a") as f:
            f.write(txt + "\n")
    else:
        test_tables(args.models or [args.model])


if __name__ == "__main__":
    main()
