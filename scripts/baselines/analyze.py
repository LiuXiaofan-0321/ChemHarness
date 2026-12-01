"""Score every baseline arm on the precedent stream (zero LLM calls; reads runs/baselines/*.jsonl).

Usage: python analyze.py --models glm-4.5-air [glm-4.7]
Writes runs/results/baselines/summary.json and summary.md (aggregates only, no ids),
and runs/baselines/scored__<model>.jsonl (per-question, contains ids; not committed).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict

import numpy as np

from common import BSA, OUT, RAW, ROOT, bl_spend_usd, load_stream, read_jsonl, stream

from chemharness.decode import DesignStructuredDecoder, DSDConfig  # noqa: E402
from chemharness.design import DesignCompiler  # noqa: E402
from chemharness.ledger import prior_relative  # noqa: E402


def _import_load_refctl_prior():
    """brainstorm_A/s4_refs_structured.load_refctl_prior (its own `common` module clashes with ours)."""
    import importlib.util
    ours = sys.modules.pop("common")
    bsa_dir = str(ROOT / "scripts" / "brainstorm_A")
    sys.path.insert(0, bsa_dir)
    sys.path.insert(1, str(ROOT / "scripts"))
    try:
        spec = importlib.util.spec_from_file_location("bsA_s4", ROOT / "scripts" / "brainstorm_A" / "s4_refs_structured.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.modules["bsA_common"] = sys.modules.pop("common", None)
        sys.modules["common"] = ours
        sys.path.remove(bsa_dir)
    return mod.load_refctl_prior


load_refctl_prior = _import_load_refctl_prior()


def local_refctl_prior(path):
    """Same remapping as brainstorm_A/s4 load_refctl_prior, for control-twin priors written by run_stateless --parts ctl.

    The control twin lists the same candidates in a different order; options are matched by content."""
    from collections import defaultdict
    from common import rxnopt
    raw = {}
    for line in open(path):
        r = json.loads(line)
        raw[r["id"]] = r["yields"]
    ctl = {it.id: it for it in rxnopt.load(("single_refctl", "all_refctl"))}
    out = {}
    for it in rxnopt.load(("single_ref", "all_ref")):
        cid = it.id.replace("_ref", "_ref_control")
        c, ys = ctl.get(cid), raw.get(cid)
        if c is None or ys is None or len(ys) != c.n:
            continue
        key = lambda o: json.dumps(o, sort_keys=True, ensure_ascii=False)
        pos = defaultdict(list)
        for k, o in enumerate(c.options):
            pos[key(o)].append(k)
        mapped = []
        for o in it.options:
            lst = pos.get(key(o))
            if not lst:
                mapped = None
                break
            mapped.append(ys[lst.pop(0)])
        out[it.id] = mapped
    return out

MEM_ARMS = ["chemagent_mem", "unfiltered_mem", "dualstream_mem", "dualstream_asym", "oracle_mem"]
FILE_OF = {"chemagent_mem": "chemagent", "unfiltered_mem": "unfiltered", "dualstream_mem": "dualstream", "dualstream_asym": "dualstream_asym",
           "oracle_mem": "oracle"}
MAIN_ARMS = ["refs_prompt", "refs_2order", "sc2", "sc3", "chemagent_mem", "unfiltered_mem", "dualstream_mem", "dualstream_asym",
             "oracle_mem", "dsd"]
EXTRA_ARMS = ["prior_norefs", "streamB_cot", "sc3_vote"]
CONTRASTS = [("chemagent_mem", "unfiltered_mem"), ("dualstream_mem", "unfiltered_mem"), ("oracle_mem", "unfiltered_mem"),
             ("oracle_mem", "chemagent_mem"), ("oracle_mem", "dualstream_mem"), ("dualstream_asym", "dualstream_mem"),
             ("chemagent_mem", "streamB_cot"), ("unfiltered_mem", "streamB_cot"), ("oracle_mem", "streamB_cot"),
             ("chemagent_mem", "sc2"), ("dualstream_mem", "sc3"), ("chemagent_mem", "refs_2order")]


def argmax_ties(v, tiebreak=None):
    v = np.asarray(v, float)
    tied = np.flatnonzero(v >= v.max() - 1e-9)
    if len(tied) > 1 and tiebreak is not None:
        tb = np.asarray(tiebreak, float)[tied]
        tied = tied[tb >= tb.max() - 1e-9]
    return int(tied[0])


def mean_yields(samples, n):
    ys = [s["yields"] for s in samples if s.get("yields") is not None]
    return np.mean(np.asarray(ys, float), 0) if ys else None


def tok(t):
    return (t[0], t[1]) if t else (0, 0)


def build(model: str, prefix: int = 0):
    """Per-question rows for `model`; with `prefix`, only the first `prefix` stream questions.

    A prefix run (run_memory.py --limit N) is by construction identical to the first N records of a full run,
    so for a prefix the full-run file is used when no prefix file exists.
    """
    S = load_stream()
    if prefix:
        S = S[:prefix]
    stl = {r["id"]: r for r in read_jsonl(RAW / f"stateless__{model}.jsonl")}
    mem = {}
    for arm, f in FILE_OF.items():
        cands = ([RAW / f"mem_{f}__{model}__prefix{prefix}.jsonl"] if prefix else []) + [RAW / f"mem_{f}__{model}.jsonl"]
        for p in cands:
            if p.exists():
                recs = {r["id"]: r for r in read_jsonl(p) if r is not None}
                if all(it.id in recs for it in S):
                    mem[arm] = recs
                    break
    prior_path = BSA / f"prior_refctl__{model}.jsonl"
    if prior_path.exists():
        prior = load_refctl_prior(model)
    else:  # control-twin prior produced by run_stateless.py --parts ctl
        prior_path = RAW / f"prior_refctl__{model}.jsonl"
        prior = local_refctl_prior(prior_path)
    prior_usage = {}
    for line in open(prior_path):
        r = json.loads(line)
        u = r.get("usage") or {}
        prior_usage[r["id"].replace("_ref_control", "_ref")] = (u.get("prompt_tokens", 0), u.get("completion_tokens", 0))
    comp = DesignCompiler()
    dsd = DesignStructuredDecoder(DSDConfig(margin=5.0))
    rows = []
    for t, it in enumerate(S):
        s = stl[it.id]
        R = {"id": it.id, "paper": it.doi, "subset": it.subset, "pos": t, "n": it.n}

        def put(arm, j, calls, ti, to):
            R[f"acc_{arm}"] = int(j in it.answer)
            R[f"util_{arm}"] = float(it.rel[j])
            R[f"choice_{arm}"] = int(j)
            R[f"calls_{arm}"] = calls
            R[f"tin_{arm}"] = ti
            R[f"tout_{arm}"] = to

        ref = s["refs"]
        jr = ref["choice"]
        rt = tok(ref["tok"])
        put("refs_prompt", jr, 1, *rt)
        if "rev" in s:
            ys = [y for y in (ref["yields"], s["rev"]["yields"]) if y is not None]
            # average the two orders' yields (mapped to the original order); ties -> the original-order choice
            j = argmax_ties(np.mean(np.asarray(ys, float), 0), np.eye(it.n)[jr]) if ys else jr
            vt = tok(s["rev"]["tok"])
            put("refs_2order", j, 2, rt[0] + vt[0], rt[1] + vt[1])
        if "sc" in s and len(s["sc"]) >= 3:
            sc = sorted(s["sc"], key=lambda x: x["seed"])
            for k in (2, 3):
                my = mean_yields(sc[:k], it.n)
                votes = np.bincount([x["choice"] for x in sc[:k]], minlength=it.n)
                j = argmax_ties(my, votes) if my is not None else int(np.argmax(votes))
                tt = [tok(x["tok"]) for x in sc[:k]]
                put(f"sc{k}", j, k, sum(a for a, _ in tt), sum(b for _, b in tt))
            votes = np.bincount([x["choice"] for x in sc], minlength=it.n)
            my = mean_yields(sc, it.n)
            j = argmax_ties(votes, my if my is not None else None)
            tt = [tok(x["tok"]) for x in sc]
            put("sc3_vote", j, 3, sum(a for a, _ in tt), sum(b for _, b in tt))
            R["known_e6"] = int(sum(x["choice"] in it.answer for x in sc) >= 2)
            R["sc_n_correct"] = int(sum(x["choice"] in it.answer for x in sc))
        if "cot" in s:
            c = s["cot"]
            j = c["best"] if c["best"] is not None else jr
            put("streamB_cot", j, 1, *tok(c["tok"]))
            R["cot_parsed"] = int(c["best"] is not None)
        # DSD (0 new calls: control-twin prior + refs-in-prompt, both cached)
        ys = prior.get(it.id)
        p = prior_relative(ys, it.n)
        d = dsd.decide(comp.compile(it), p, np.asarray(ref["yields"]) if ref["yields"] is not None else None)
        pu = prior_usage.get(it.id, (0, 0))
        put("dsd", d.choice, 2, rt[0] + pu[0], rt[1] + pu[1])
        R["dsd_rule"] = d.provenance.rule
        put("prior_norefs", int(np.argmax(p + 1e-9 * np.arange(it.n)[::-1])), 1, *pu)
        # memory arms
        for arm, recs in mem.items():
            m = recs.get(it.id)
            if m is None:
                continue
            calls = list(m["calls"])
            extra_calls = 0
            ti = sum(c["tok"][0] for c in calls)
            to = sum(c["tok"][1] for c in calls)
            if arm == "dualstream_mem":  # stream A (refs) + stream B (cot) are part of this arm's compute
                extra_calls = 2
                ct = tok(s["cot"]["tok"])
                ti += rt[0] + ct[0]
                to += rt[1] + ct[1]
            elif arm == "dualstream_asym":  # stream B
                extra_calls = 1
                ct = tok(s["cot"]["tok"])
                ti += ct[0]
                to += ct[1]
            put(arm, m["choice"], len(calls) + extra_calls, ti, to)
            R[f"adm_{arm}"] = int(m["admitted"])
            R[f"admc_{arm}"] = int(m["admitted_choice"] in it.answer) if m["admitted"] else None
            R[f"nret_{arm}"] = m["n_ret"]
            R[f"retsp_{arm}"] = m["ret_same_paper"]
            R[f"retst_{arm}"] = m["ret_same_table"]
            R[f"retok_{arm}"] = m["ret_correct"]
            R[f"parsed_{arm}"] = int(m["parsed"])
            if arm == "chemagent_mem":
                R["judge_conf"] = m.get("confidence")
                R["judge_verdict"] = m.get("verdict")
        rows.append(R)
    return rows


def ci(rows, a, b):
    m, (lo, hi), n = stream.paired_ci(rows, a, b, by="paper")
    return {"mean": m, "lo": lo, "hi": hi, "n": n}


def fci(c):
    return f"{c['mean']:+.3f} [{c['lo']:+.3f}, {c['hi']:+.3f}]"


def summarise(rows, model):
    arms = [a for a in MAIN_ARMS + EXTRA_ARMS if all(f"acc_{a}" in r for r in rows)]
    out = {"model": model, "n": len(rows), "arms": {}, "memory": {}, "curve": {}}
    for sub in ("single_ref", "all_ref", "both"):
        rs = rows if sub == "both" else [r for r in rows if r["subset"] == sub]
        for a in arms:
            d = out["arms"].setdefault(a, {})
            e = {"n": len(rs), "papers": len({r["paper"] for r in rs}),
                 "acc": float(np.mean([r[f"acc_{a}"] for r in rs])),
                 "util": float(np.mean([r[f"util_{a}"] for r in rs])),
                 "calls_per_q": float(np.mean([r[f"calls_{a}"] for r in rs])),
                 "tok_in_per_q": float(np.mean([r[f"tin_{a}"] for r in rs])),
                 "tok_out_per_q": float(np.mean([r[f"tout_{a}"] for r in rs]))}
            for ref in ("refs_prompt", "dsd"):
                if a != ref:
                    e[f"d_acc_vs_{ref}"] = ci(rs, f"acc_{a}", f"acc_{ref}")
                    e[f"d_util_vs_{ref}"] = ci(rs, f"util_{a}", f"util_{ref}")
            d[sub] = e
    # memory diagnostics
    for a in MEM_ARMS:
        if not all(f"acc_{a}" in r for r in rows):
            continue
        adm = [r for r in rows if r[f"adm_{a}"]]
        D = {"memory_size_final": len(adm), "admission_rate": len(adm) / len(rows),
             "admission_precision": float(np.mean([r[f"admc_{a}"] for r in adm])) if adm else None}
        for sub in ("single_ref", "all_ref"):
            sa = [r for r in adm if r["subset"] == sub]
            D[f"admitted_{sub}"] = len(sa)
            D[f"precision_{sub}"] = float(np.mean([r[f"admc_{a}"] for r in sa])) if sa else None
        # "already knew it": stateless refs-in-prompt (T=0) right on that question; E6 probe: >= 2/3 T=0.7 samples
        if adm:
            D["admitted_known_refsT0"] = float(np.mean([r["acc_refs_prompt"] for r in adm]))
            if all("known_e6" in r for r in adm):
                D["admitted_known_e6"] = float(np.mean([r["known_e6"] for r in adm]))
                good = [r for r in adm if r[f"admc_{a}"]]
                D["admitted_correct_known_e6"] = float(np.mean([r["known_e6"] for r in good])) if good else None
                D["admitted_correct_not_known_e6"] = int(sum(1 - r["known_e6"] for r in good))
                D["admitted_wrong"] = int(len(adm) - len(good))
            D["admitted_correct_not_refsT0"] = int(sum(r[f"admc_{a}"] and not r["acc_refs_prompt"] for r in adm))
        D["base_rate_known_e6_all_q"] = float(np.mean([r["known_e6"] for r in rows])) if all("known_e6" in r for r in rows) else None
        D["base_rate_refs_correct_all_q"] = float(np.mean([r["acc_refs_prompt"] for r in rows]))
        # retrieval
        D["mean_retrieved"] = float(np.mean([r[f"nret_{a}"] for r in rows]))
        nret = sum(r[f"nret_{a}"] for r in rows)
        D["retrieved_same_paper_share"] = sum(r[f"retsp_{a}"] for r in rows) / nret if nret else None
        D["retrieved_same_table_share"] = sum(r[f"retst_{a}"] for r in rows) / nret if nret else None
        D["retrieved_correct_share"] = sum(r[f"retok_{a}"] for r in rows) / nret if nret else None
        D["parse_fail"] = int(sum(1 - r[f"parsed_{a}"] for r in rows))
        # answer changes relative to refs_prompt (memory is the only difference in the prompt)
        ch = [r for r in rows if r[f"choice_{a}"] != r["choice_refs_prompt"]]
        D["changed_vs_refs"] = len(ch)
        D["changed_fixed"] = int(sum(r[f"acc_{a}"] and not r["acc_refs_prompt"] for r in ch))
        D["changed_broken"] = int(sum(r["acc_refs_prompt"] and not r[f"acc_{a}"] for r in ch))
        # accuracy by whether the retrieved memories were all correct
        with_ret = [r for r in rows if r[f"nret_{a}"] > 0]
        allok = [r for r in with_ret if r[f"retok_{a}"] == r[f"nret_{a}"]]
        somebad = [r for r in with_ret if r[f"retok_{a}"] < r[f"nret_{a}"]]
        for nm, rs in (("ret_all_correct", allok), ("ret_some_wrong", somebad)):
            if rs:
                D[nm] = {"n": len(rs), "acc": float(np.mean([r[f"acc_{a}"] for r in rs])),
                         "acc_refs_prompt": float(np.mean([r["acc_refs_prompt"] for r in rs]))}
        # retrieved items from the same screening table carry that table's other measured precedent rows
        # (inside the stored question text): split the gain by whether any retrieved item is same-table
        for nm, cond in (("ret_same_table", lambda r: r[f"retst_{a}"] > 0), ("ret_no_same_table", lambda r: r[f"retst_{a}"] == 0)):
            rs = [r for r in rows if cond(r)]
            if rs:
                e = {"n": len(rs), "acc": float(np.mean([r[f"acc_{a}"] for r in rs])),
                     "acc_refs_prompt": float(np.mean([r["acc_refs_prompt"] for r in rs])),
                     "d_vs_refs_prompt": ci(rs, f"acc_{a}", "acc_refs_prompt")}
                if all("acc_streamB_cot" in r for r in rs):
                    e["acc_streamB_cot"] = float(np.mean([r["acc_streamB_cot"] for r in rs]))
                    e["d_vs_streamB_cot"] = ci(rs, f"acc_{a}", "acc_streamB_cot")
                D[nm] = e
        # memory size over the stream
        D["memory_size_at_thirds"] = [int(sum(r[f"adm_{a}"] for r in rows if r["pos"] < q)) for q in
                                      (len(rows) // 3, 2 * len(rows) // 3, len(rows))]
        if a == "chemagent_mem":
            yes = [r for r in rows if r.get("judge_verdict") is True]
            D["judge_yes_rate"] = len(yes) / len(rows)
            D["judge_unparsed"] = int(sum(r.get("judge_verdict") is None for r in rows))
            # precision by confidence among yes
            cc = Counter(r.get("judge_conf") for r in yes)
            D["judge_conf_hist_yes"] = {str(k): v for k, v in sorted(cc.items(), key=lambda x: (x[0] is None, x[0]))}
            # judge as a classifier of its own answer's correctness
            no = [r for r in rows if r.get("judge_verdict") is False]
            D["judge_no_precision_wrong"] = float(np.mean([1 - r["acc_chemagent_mem"] for r in no])) if no else None
        out["memory"][a] = D
    # learning curve: thirds of the stream position
    n = len(rows)
    cuts = [0, n // 3, 2 * n // 3, n]
    for a in arms:
        cur = []
        for k in range(3):
            rs = [r for r in rows if cuts[k] <= r["pos"] < cuts[k + 1]]
            e = {"third": k + 1, "n": len(rs), "n_single": sum(r["subset"] == "single_ref" for r in rs),
                 "acc": float(np.mean([r[f"acc_{a}"] for r in rs])),
                 "acc_single": float(np.mean([r[f"acc_{a}"] for r in rs if r["subset"] == "single_ref"])),
                 "acc_all": float(np.mean([r[f"acc_{a}"] for r in rs if r["subset"] == "all_ref"]))}
            if a != "refs_prompt":
                e["d_acc_vs_refs_prompt"] = ci(rs, f"acc_{a}", "acc_refs_prompt")
            cur.append(e)
        out["curve"][a] = cur
    out["dsd_rules"] = dict(Counter(r["dsd_rule"] for r in rows))
    # paired contrasts that isolate the gate and the memory itself
    out["contrasts"] = {}
    for a, b in CONTRASTS:
        if a in arms and b in arms:
            out["contrasts"][f"{a} - {b}"] = {sub: ci(rows if sub == "both" else [r for r in rows if r["subset"] == sub],
                                                     f"acc_{a}", f"acc_{b}") for sub in ("single_ref", "all_ref", "both")}
    # does an arm behave like the design rule? agreement with the DSD choice, and accuracy by DSD provenance
    out["vs_dsd_rule"] = {}
    for a in arms:
        e = {"agree_dsd": float(np.mean([r[f"choice_{a}"] == r["choice_dsd"] for r in rows]))}
        for rule in sorted(set(r["dsd_rule"] for r in rows)):
            rs = [r for r in rows if r["dsd_rule"] == rule]
            e[rule] = {"n": len(rs), "acc": float(np.mean([r[f"acc_{a}"] for r in rs])),
                       "agree_dsd": float(np.mean([r[f"choice_{a}"] == r["choice_dsd"] for r in rs]))}
        out["vs_dsd_rule"][a] = e
    out["cot_parse_rate"] = float(np.mean([r.get("cot_parsed", 0) for r in rows])) if any("cot_parsed" in r for r in rows) else None
    return out


def md_for(s):
    m = s["model"]
    L = [f"## {m}", ""]
    A = s["arms"]
    arms = [a for a in MAIN_ARMS + EXTRA_ARMS if a in A]
    for sub in ("single_ref", "all_ref"):
        e0 = A["refs_prompt"][sub]
        L += [f"### {sub} (n={e0['n']}, papers={e0['papers']})", "",
              "| arm | acc | util | Δacc vs refs_prompt | Δacc vs dsd | Δutil vs refs_prompt | Δutil vs dsd | calls/q | tok in/q | tok out/q |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for a in arms:
            e = A[a][sub]
            c = lambda k: fci(e[k]) if k in e else "—"
            L.append(f"| {a} | {e['acc']:.3f} | {e['util']:.3f} | {c('d_acc_vs_refs_prompt')} | {c('d_acc_vs_dsd')} | "
                     f"{c('d_util_vs_refs_prompt')} | {c('d_util_vs_dsd')} | {e['calls_per_q']:.2f} | {e['tok_in_per_q']:.0f} | {e['tok_out_per_q']:.0f} |")
        L.append("")
    if s["memory"]:
        L += ["### Memory admission diagnostics", "",
              "| arm | memory size | admission rate | precision | precision single / all | admitted: refs T=0 already right | admitted: E6-known (≥2/3 T=0.7) | admitted correct & not E6-known | admitted wrong | retrieved same paper / table | retrieved correct | changed vs refs (fixed / broken) |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for a, D in s["memory"].items():
            f = lambda x: "—" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))
            L.append(f"| {a} | {D['memory_size_final']} | {D['admission_rate']:.3f} | {f(D['admission_precision'])} | "
                     f"{f(D['precision_single_ref'])} / {f(D['precision_all_ref'])} | {f(D.get('admitted_known_refsT0'))} | "
                     f"{f(D.get('admitted_known_e6'))} | {f(D.get('admitted_correct_not_known_e6'))} | {f(D.get('admitted_wrong'))} | "
                     f"{f(D['retrieved_same_paper_share'])} / {f(D['retrieved_same_table_share'])} | {f(D['retrieved_correct_share'])} | "
                     f"{D['changed_vs_refs']} ({D['changed_fixed']} / {D['changed_broken']}) |")
        L.append("")
    L += ["### Learning curve (accuracy by stream position, thirds; both subsets)", "",
          "| arm | third 1 | third 2 | third 3 | Δ vs refs_prompt: t1 | t2 | t3 |", "|---|---|---|---|---|---|---|"]
    for a in arms:
        cur = s["curve"][a]
        ds = [fci(e["d_acc_vs_refs_prompt"]) if "d_acc_vs_refs_prompt" in e else "—" for e in cur]
        L.append(f"| {a} | " + " | ".join(f"{e['acc']:.3f}" for e in cur) + " | " + " | ".join(ds) + " |")
    n1 = s["curve"]["refs_prompt"]
    L += ["", "Thirds: n = " + ", ".join(f"{e['n']} ({e['n_single']} single)" for e in n1)]
    if s["contrasts"]:
        L += ["", "### Paired accuracy contrasts (gate value, memory vs memory-free reasoning)", "",
              "| contrast | single_ref | all_ref | both |", "|---|---|---|---|"]
        for k, v in s["contrasts"].items():
            L.append(f"| {k} | {fci(v['single_ref'])} | {fci(v['all_ref'])} | {fci(v['both'])} |")
    L += ["", "### Agreement with the DSD choice, and accuracy by DSD provenance", "",
          "| arm | agree with DSD | " + " | ".join(f"acc on {k} (n={v})" for k, v in sorted(s["dsd_rules"].items())) + " |",
          "|---|---|" + "---|" * len(s["dsd_rules"])]
    for a in arms:
        e = s["vs_dsd_rule"][a]
        L.append(f"| {a} | {e['agree_dsd']:.3f} | " + " | ".join(f"{e[k]['acc']:.3f} (agree {e[k]['agree_dsd']:.2f})" for k in sorted(s["dsd_rules"])) + " |")
    L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["glm-4.5-air"],
                    help="model or model@N (first N questions of the date-ordered stream)")
    args = ap.parse_args()
    allS = {}
    md = ["# Competitor solution-memory baselines on the RxnOptBench precedent stream", "",
          "Generated by scripts/baselines/analyze.py from runs/baselines/*.jsonl. CIs: paired, paper-clustered "
          "bootstrap (chemharness.stream.paired_ci, 2000 resamples).", ""]
    for spec in args.models:
        m, _, pre = spec.partition("@")
        rows = build(m, int(pre) if pre else 0)
        with open(RAW / f"scored__{spec}.jsonl", "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        s = summarise(rows, spec)
        allS[spec] = s
        md.append(md_for(s))
    sp = bl_spend_usd()
    allS["spend_bl"] = sp
    md += ["## Spend on bl_* calls", "", "| model | calls | prompt tok | completion tok | ¥ |", "|---|---|---|---|---|"]
    for k, v in sp.items():
        cny = f"{v['cny']:.2f}" if v["cny"] is not None else "— (no price in chemharness.llm.PRICES)"
        md.append(f"| {k} | {v['calls']} | {v['prompt_tokens']} | {v['completion_tokens']} | {cny} |")
    json.dump(allS, open(OUT / "summary.json", "w"), indent=1)
    (OUT / "summary.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
