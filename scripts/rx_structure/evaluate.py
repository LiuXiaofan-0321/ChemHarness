"""Evaluate the structural roles from cached LLM outputs (no network calls).

S (single_ref):  level transfer where the exact rule applies; similarity-kernel transfer of the measured
                 precedent outcomes elsewhere. LLM similarity vs model-free similarity vs no structure.
D (all_ref/all): design centre with the LLM's base-row reading as tie-breaker / override vs the prior.
Writes per-question records (with ids) to runs/rx_structure/ and summaries to runs/results/rx_structure/.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rxs import (COMP, OUT, RAW, Client, centre_scores, compile_with_raw, d_messages, kernel_transfer,  # noqa: E402
                 load_refctl_prior, matches, parse_design, parse_prior, parse_similarity, prior_relative,
                 rule_similarity_matrix, rxnopt, s_messages, unpermute)
from chemharness.design import DesignCompiler, design_centre  # noqa: E402
from chemharness.decode import argmax_tb  # noqa: E402
from chemharness.stream import load_prior, paired_ci  # noqa: E402


def ci_str(recs, a, b):
    m, (lo, hi), n = paired_ci(recs, a, b)
    return f"{100*m:+.1f} [{100*lo:+.1f}, {100*hi:+.1f}]"


def rank_corr(a, b):
    from scipy.stats import spearmanr
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return float("nan")
    return float(spearmanr(a, b).correlation)


# --------------------------------------------------------------------------------------------- S
def eval_S(model: str, orders=(0, 1), margin: float = 5.0, gamma: float = 1.0):
    cl = Client()
    pr = load_refctl_prior(model)
    items = rxnopt.load(("single_ref",))
    recs = []
    for it in items:
        d = compile_with_raw(it)
        if len(d.factors) != 1 or not d.observed:
            continue
        p = prior_relative(pr.get(it.id), it.n)
        txt = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
        yp = parse_prior(txt, it.n) if txt else None
        jp = argmax_tb(p)
        jr = argmax_tb(np.asarray(yp), p) if yp is not None else jp
        # exact rule
        best = d.observed[int(np.argmax([o.value for o in d.observed]))]
        S = matches(d, best)
        defined = 0 < len(S) < it.n
        lv = {}
        for j, c in enumerate(d.candidates):
            same = [o.value for o in d.observed if c.distance(o.condition) == 0]
            if same:
                lv[j] = max(same)
        lvs = sorted(lv.values(), reverse=True)
        mg = (lvs[0] - lvs[1]) if len(lvs) >= 2 else float("inf")
        rule_ok = defined and mg >= margin
        j_rule = S[int(np.argmax(p[S]))] if rule_ok else None
        stratum = "no_match" if len(S) == 0 else ("all_match" if len(S) == it.n else ("defined" if rule_ok else "margin"))
        # similarity matrices
        msgs0, pc0, pt0, tl = s_messages(it, d, 0)
        y_t = np.array([max(t["values"]) for t in tl])
        Ms = {}
        for od in orders:
            msgs, pc, pt, _ = s_messages(it, d, od)
            txt = cl.cached(model, msgs, max_tokens=600, temperature=0.0)
            M = parse_similarity(txt, it.n, len(tl)) if txt else None
            if M is not None:
                Ms[od] = unpermute(M, pc, pt)
        M_rule = rule_similarity_matrix(it, d, tl)
        rec = {"id": it.id, "paper": it.doi, "subset": it.subset, "n": it.n, "n_tested": len(tl), "stratum": stratum,
               "parsed_orders": sorted(Ms), "rule_ok": rule_ok,
               "acc_prior": int(jp in it.answer), "u_prior": it.rel[jp],
               "acc_refs": int(jr in it.answer), "u_refs": it.rel[jr]}
        # arms
        j_rule_only = j_rule if j_rule is not None else jp           # no LLM where the rule fails
        j_dsd = j_rule if j_rule is not None else jr                 # LLM-with-refs fallback (published DSD)
        pred_rule = kernel_transfer(M_rule, y_t, gamma)
        j_srule = argmax_tb(pred_rule, p)
        j_dsd_srule = j_rule if j_rule is not None else j_srule
        rec.update({"acc_rule_only": int(j_rule_only in it.answer), "u_rule_only": it.rel[j_rule_only],
                    "acc_dsd": int(j_dsd in it.answer), "u_dsd": it.rel[j_dsd],
                    "acc_dsd_srule": int(j_dsd_srule in it.answer), "u_dsd_srule": it.rel[j_dsd_srule],
                    "acc_srule_all": int(j_srule in it.answer), "u_srule_all": it.rel[j_srule]})
        if not Ms and j_rule is not None:
            # exact rule applies: every structural arm equals the rule decision (the LLM is not called)
            for k in ("dsd_s", "dsd_s0", "dsd_scons", "dsd_nb"):
                rec[f"acc_{k}"] = int(j_rule in it.answer); rec[f"u_{k}"] = it.rel[j_rule]
        if Ms:
            M_avg = np.mean([Ms[o] for o in Ms], 0)
            pred = kernel_transfer(M_avg, y_t, gamma)
            j_s = argmax_tb(pred, p)
            j_dsd_s = j_rule if j_rule is not None else j_s
            # nearest-to-best variant
            t_best = int(np.argmax(y_t))
            j_nb = argmax_tb(M_avg[:, t_best], p)
            j_dsd_nb = j_rule if j_rule is not None else j_nb
            # single-order variants and invariance
            preds = {o: kernel_transfer(Ms[o], y_t, gamma) for o in Ms}
            if len(Ms) >= 2:
                o1, o2 = sorted(Ms)[:2]
                rec["inv_argmax"] = int(argmax_tb(preds[o1], p) == argmax_tb(preds[o2], p))
                rec["inv_rho"] = rank_corr(preds[o1], preds[o2])
                rec["inv_matrix_rho"] = rank_corr(Ms[o1].ravel(), Ms[o2].ravel())
                j_s0 = argmax_tb(preds[o1], p)
                rec["acc_dsd_s0"] = int((j_rule if j_rule is not None else j_s0) in it.answer)
                rec["u_dsd_s0"] = it.rel[j_rule if j_rule is not None else j_s0]
                # consistency-gated: fall back to rule-only when the two orders disagree
                j_cons = (j_rule if j_rule is not None else (j_s if rec["inv_argmax"] else jp))
                rec["acc_dsd_scons"] = int(j_cons in it.answer); rec["u_dsd_scons"] = it.rel[j_cons]
            rec.update({"acc_dsd_s": int(j_dsd_s in it.answer), "u_dsd_s": it.rel[j_dsd_s],
                        "acc_s_all": int(j_s in it.answer), "u_s_all": it.rel[j_s],
                        "acc_dsd_nb": int(j_dsd_nb in it.answer), "u_dsd_nb": it.rel[j_dsd_nb],
                        "sim_rule_llm_rho": rank_corr(M_avg.ravel(), M_rule.ravel()),
                        "agree_s_vs_srule": int(j_s == j_srule)})
        recs.append(rec)
    return recs


# --------------------------------------------------------------------------------------------- D
def eval_D(model: str, subset: str, orders=(0, 1), tau: float = 0.2, prior_model: str | None = None):
    """prior_model: whose stateless prior breaks ties / defines the DSD comparator (default: `model`).
    On the plain `all` subset only glm-4.5-air has a prior for every question."""
    cl = Client()
    items = rxnopt.load((subset,))
    pm = prior_model or model
    if subset == "all_ref":
        pr = load_refctl_prior(pm)
    else:
        tag = {"glm-4.5-air": "glm-4.5-air__s0", "glm-4.7": "glm-4.7__sub32__s0", "glm-5.3:low": "glm-5.3_low__sub32__s0"}[pm]
        pr = load_prior(tag)
    recs = []
    for it in items:
        d = COMP.compile(it, with_precedents=True)
        has_prior = pr.get(it.id) is not None
        p = prior_relative(pr.get(it.id), it.n)
        jp = argmax_tb(p)
        yp = None
        if subset == "all_ref":
            txt = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
            yp = parse_prior(txt, it.n) if txt else None
        jr = argmax_tb(np.asarray(yp), p) if yp is not None else jp
        sc = centre_scores(d)
        tied = np.flatnonzero(sc >= sc.max() - 1e-9)
        m, unique = design_centre(d, tiebreak=p)
        # published DSD: centre unless the prior prefers another option by > tau
        j_dsd = jp if (p[jp] - p[m] > tau) else m
        parsed = {}
        for od in orders:
            msgs, pc = d_messages(it, od)
            txt = cl.cached(model, msgs, max_tokens=600, temperature=0.0)
            pd_ = parse_design(txt, it.n, pc) if txt else None
            if pd_ is not None:
                parsed[od] = pd_
        rec = {"id": it.id, "paper": it.doi, "subset": it.subset, "n": it.n, "has_prior": has_prior,
               "centre_unique": bool(unique), "n_tied": int(len(tied)), "parsed_orders": sorted(parsed),
               "acc_prior": int(jp in it.answer), "u_prior": it.rel[jp],
               "acc_refs": int(jr in it.answer), "u_refs": it.rel[jr],
               "acc_centre": int(m in it.answer), "u_centre": it.rel[m],
               "acc_dsd": int(j_dsd in it.answer), "u_dsd": it.rel[j_dsd],
               "acc_oracle_tied": int(any(a in tied for a in it.answer)), "u_oracle_tied": float(max(it.rel[j] for j in tied))}
        if parsed:
            bases = [parsed[o]["base"] for o in sorted(parsed)]
            base = bases[0] if all(b == bases[0] for b in bases) else None       # consistent across orders
            base_any = next((b for b in bases if b is not None), None)
            ctrls = set.intersection(*[set(parsed[o]["controls"]) for o in parsed])
            rec["llm_base_given"] = int(base_any is not None)
            rec["llm_base_consistent"] = int(len(bases) >= 2 and bases[0] == bases[1] and bases[0] is not None)
            rec["llm_base_is_centre"] = int(base_any is not None and base_any in tied)
            rec["llm_screened"] = int(any(parsed[o]["screened"] for o in parsed))
            rec["n_ctrl"] = len(ctrls)
            # D-base: take the LLM's base row whenever it gives one
            j_base = base_any if base_any is not None else m
            # D-tie: LLM base used only to break centre ties
            j_tie = base_any if (not unique and base_any is not None and base_any in tied) else m
            # D-cons: consistent-across-orders base only, else centre
            j_cons = base if base is not None else m
            j_tiecons = base if (not unique and base is not None and base in tied) else m
            # D-noctrl: centre over non-control candidates (prior tiebreak)
            keep = [j for j in range(it.n) if j not in ctrls] or list(range(it.n))
            sc_k = sc[keep]; tk = np.array(keep)[np.flatnonzero(sc_k >= sc_k.max() - 1e-9)]
            j_noctrl = int(tk[np.argmax(p[tk])])
            # first-order-only variant (no aggregation)
            b0 = parsed[sorted(parsed)[0]]["base"]
            j_base0 = b0 if b0 is not None else m
            for k, j in (("base", j_base), ("tie", j_tie), ("cons", j_cons), ("tiecons", j_tiecons), ("noctrl", j_noctrl), ("base0", j_base0)):
                rec[f"acc_{k}"] = int(j in it.answer); rec[f"u_{k}"] = it.rel[j]
            if len(bases) >= 2:
                rec["inv_base"] = int(bases[0] == bases[1])
        recs.append(rec)
    return recs


def summarize(recs, arms, strata_key, label):
    lines = [f"### {label}  (n={len(recs)})", ""]
    strata = sorted(set(r[strata_key] for r in recs), key=str)
    hdr = "| arm | " + " | ".join(f"{s} (n={sum(r[strata_key]==s for r in recs)})" for s in strata) + " | full acc | full util |"
    lines += [hdr, "|" + "---|" * (len(strata) + 3)]
    for a in arms:
        rs = [r for r in recs if f"acc_{a}" in r]
        if not rs:
            continue
        cells = []
        for s in strata:
            ss = [r for r in rs if r[strata_key] == s]
            cells.append(f"{np.mean([r[f'acc_{a}'] for r in ss]):.3f}" if ss else "-")
        lines.append(f"| {a} | " + " | ".join(cells) + f" | {np.mean([r[f'acc_{a}'] for r in rs]):.3f} | {np.mean([r[f'u_{a}'] for r in rs]):.3f} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--subset", default="all_ref")
    ap.add_argument("--orders", type=int, nargs="+", default=[0, 1])
    ap.add_argument("--prior_model", default=None)
    args = ap.parse_args()
    tag = args.model.replace(":", "_")
    if args.prior_model:
        tag += f"__prior-{args.prior_model.replace(':', '_')}"
    if args.role == "S":
        recs = eval_S(args.model, tuple(args.orders))
        name = f"S__single_ref__{tag}"
        arms = ["prior", "refs", "rule_only", "dsd", "dsd_srule", "dsd_s", "dsd_s0", "dsd_scons", "dsd_nb", "srule_all", "s_all"]
        skey = "stratum"
    elif args.role == "I":
        recs = eval_I(args.model, args.subset)
        name = f"I__{args.subset}__{tag}"
        with open(RAW / f"{name}.jsonl", "w") as f:
            for r in recs:
                f.write(json.dumps(r) + "\n")
        rs = [r for r in recs if r["parsed"]]
        txt = f"### {name}: LLM identity merges on top of the parser (n={len(recs)}, parsed {len(rs)})\n\n"
        txt += f"questions with >=1 proposed merge group: {sum(r['n_groups_proposed'] > 0 for r in rs)}; with a changed candidate cell (gated): {sum(r['changed_cells'] > 0 for r in rs)}; "
        txt += f"rule decision changed: {sum(r['rule_changed'] for r in rs)}; DSD decision changed: {sum(r['decision_changed'] for r in rs)}\n\n"
        txt += "| arm | acc | util |\n|---|---|---|\n"
        for a in ("prior", "rule_raw", "rule", "rule_llm", "rule_llm_nogate", "dsd_raw", "dsd", "dsd_llm", "dsd_llm_nogate"):
            txt += f"| {a} | {np.mean([r[f'acc_{a}'] for r in rs]):.3f} | {np.mean([r[f'u_{a}'] for r in rs]):.3f} |\n"
        txt += "\nPaired paper-clustered 95% CI (accuracy points / utility points):\n"
        for a, b in (("rule_llm", "rule"), ("dsd_llm", "dsd"), ("rule_llm_nogate", "rule"), ("dsd_llm_nogate", "dsd"), ("rule", "rule_raw"), ("dsd", "dsd_raw")):
            txt += f"  {a} - {b}: acc {ci_str(rs, f'acc_{a}', f'acc_{b}')}  util {ci_str(rs, f'u_{a}', f'u_{b}')}\n"
        ch = [r for r in rs if r["decision_changed"]]
        if ch:
            txt += f"\nOn the {len(ch)} questions where the DSD decision changed: dsd {np.mean([r['acc_dsd'] for r in ch]):.3f} -> dsd_llm {np.mean([r['acc_dsd_llm'] for r in ch]):.3f}; rule {np.mean([r['acc_rule'] for r in ch]):.3f} -> rule_llm {np.mean([r['acc_rule_llm'] for r in ch]):.3f}\n"
        if recs and recs[0]["subset"].startswith("single"):
            from collections import Counter
            txt += f"rule status parser: {Counter(r['rule0'] for r in rs)}; with LLM merges: {Counter(r['rule1'] for r in rs)}\n"
        print(txt); (OUT / f"{name}.md").write_text(txt)
        return
    else:
        recs = eval_D(args.model, args.subset, tuple(args.orders), prior_model=args.prior_model)
        name = f"D__{args.subset}__{tag}"
        arms = ["prior", "refs", "centre", "dsd", "base", "base0", "cons", "tie", "tiecons", "noctrl", "oracle_tied"]
        skey = "centre_unique"
    with open(RAW / f"{name}.jsonl", "w") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    rs = [r for r in recs if r["parsed_orders"]]
    txt = summarize(rs, arms, skey, f"{name}: questions with a parsed structural answer") + "\n\n"
    txt += f"parsed: {len(rs)}/{len(recs)} questions; orders parsed per q: {np.mean([len(r['parsed_orders']) for r in recs]):.2f}\n"
    if args.role == "S":
        base_pairs = [("dsd_s", "dsd"), ("dsd_s", "rule_only"), ("dsd_s", "dsd_srule"), ("dsd_s", "refs"), ("dsd_srule", "rule_only"),
                      ("dsd_scons", "dsd"), ("dsd_nb", "dsd"), ("s_all", "dsd"), ("dsd_s0", "dsd")]
        for stratum in (None, "no_match"):
            sub = rs if stratum is None else [r for r in rs if r["stratum"] == stratum]
            txt += f"\nPaired paper-clustered 95% CI, accuracy points ({'full' if stratum is None else stratum}, n={len(sub)}):\n"
            for a, b in base_pairs:
                if sub and all(f"acc_{a}" in r and f"acc_{b}" in r for r in sub):
                    txt += f"  {a} - {b}: acc {ci_str(sub, f'acc_{a}', f'acc_{b}')}   util {ci_str(sub, f'u_{a}', f'u_{b}')}\n"
        inv = [r for r in rs if "inv_argmax" in r]
        if inv:
            txt += (f"\nOrder invariance (n={len(inv)}): argmax agreement {np.mean([r['inv_argmax'] for r in inv]):.3f}; "
                    f"median rho of predictions {np.nanmedian([r['inv_rho'] for r in inv]):.3f}; "
                    f"median rho of similarity matrices {np.nanmedian([r['inv_matrix_rho'] for r in inv]):.3f}\n")
        txt += f"LLM vs rule similarity: median rho {np.nanmedian([r.get('sim_rule_llm_rho', np.nan) for r in rs]):.3f}; argmax agreement {np.mean([r['agree_s_vs_srule'] for r in rs]):.3f}\n"
    else:
        for a, b in (("base", "centre"), ("base", "dsd"), ("base", "prior"), ("cons", "centre"), ("tie", "centre"), ("tiecons", "centre"), ("noctrl", "centre"), ("base0", "centre"), ("base", "refs")):
            for stratum in (None, False):
                sub = rs if stratum is None else [r for r in rs if r["centre_unique"] == stratum]
                if sub and all(f"acc_{a}" in r for r in sub):
                    txt += f"  {a} - {b} ({'full' if stratum is None else 'non-unique'}, n={len(sub)}): acc {ci_str(sub, f'acc_{a}', f'acc_{b}')}  util {ci_str(sub, f'u_{a}', f'u_{b}')}\n"
        uni = [r for r in rs if r["centre_unique"] and r.get("llm_base_given")]
        txt += f"\nLLM base row given: {np.mean([r.get('llm_base_given', 0) for r in rs]):.3f}; on unique-centre questions it equals the centre: {np.mean([r['llm_base_is_centre'] for r in uni]):.3f} (n={len(uni)})\n"
        inv = [r for r in rs if "inv_base" in r]
        if inv:
            txt += f"Order invariance of base row (n={len(inv)}): {np.mean([r['inv_base'] for r in inv]):.3f}; consistent non-null base: {np.mean([r['llm_base_consistent'] for r in inv]):.3f}\n"
    print(txt)
    (OUT / f"{name}.md").write_text(txt)



# --------------------------------------------------------------------------------------------- I
def eval_I(model: str, subset: str, margin: float = 5.0, tau: float = 0.2):
    """LLM identity merges on top of the parser: does the design centre / level transfer change, and for the better?"""
    from rxs import MergedCompiler, i_messages, merged_level_fn, parse_identity
    from chemharness.design import raw_level
    cl = Client()
    items = rxnopt.load((subset,))
    if subset in ("all_ref", "single_ref"):
        pr = load_refctl_prior(model)
    else:
        tag = {"glm-4.5-air": "glm-4.5-air__s0", "glm-4.7": "glm-4.7__sub32__s0"}[model]
        pr = load_prior(tag)
    recs = []
    rawcomp = DesignCompiler(resolve=False)

    def decide(design, p, yp, kind):
        jp = argmax_tb(p)
        jr = argmax_tb(np.asarray(yp), p) if yp is not None else jp
        if kind == "all":
            m, unique = design_centre(design, tiebreak=p)
            j = jp if (p[jp] - p[m] > tau) else m
            return m, j, "centre"
        if not design.observed:
            return jr, jr, "fallback"
        best = design.observed[int(np.argmax([o.value for o in design.observed]))]
        S = matches(design, best)
        lv = {}
        for j, c in enumerate(design.candidates):
            same = [o.value for o in design.observed if c.distance(o.condition) == 0]
            if same:
                lv[j] = max(same)
        lvs = sorted(lv.values(), reverse=True)
        mg = (lvs[0] - lvs[1]) if len(lvs) >= 2 else float("inf")
        if 0 < len(S) < design.n and mg >= margin:
            j = S[int(np.argmax(p[S]))]
            return j, j, "level_transfer"
        return jp, jr, "fallback"

    for it in items:
        d = COMP.compile(it)
        kind = "all" if d.kind == "all" else "single"
        p = prior_relative(pr.get(it.id), it.n)
        yp = None
        if subset.endswith("_ref"):
            txt = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
            yp = parse_prior(txt, it.n) if txt else None
        msgs, ents = i_messages(it, d)
        groups = None
        if ents:
            txt = cl.cached(model, msgs, max_tokens=600, temperature=0.0)
            groups = parse_identity(txt, ents) if txt else None
        rec = {"id": it.id, "paper": it.doi, "subset": it.subset, "n": it.n, "has_prior": pr.get(it.id) is not None,
               "n_entries": sum(len(v) for v in ents.values()), "parsed": groups is not None}
        jr0, jd0, rule0 = decide(d, p, yp, kind)
        rec.update({"rule0": rule0, "acc_rule": int(jr0 in it.answer), "u_rule": it.rel[jr0], "acc_dsd": int(jd0 in it.answer), "u_dsd": it.rel[jd0]})
        jrr, jdr, _ = decide(rawcomp.compile(it), p, yp, kind)
        rec.update({"acc_rule_raw": int(jrr in it.answer), "u_rule_raw": it.rel[jrr], "acc_dsd_raw": int(jdr in it.answer), "u_dsd_raw": it.rel[jdr]})
        jp = argmax_tb(p); rec.update({"acc_prior": int(jp in it.answer), "u_prior": it.rel[jp]})
        if groups is not None:
            n_prop = sum(len(g) for g in groups.values())
            for gate, suf in ((True, ""), (False, "_nogate")):
                fn = merged_level_fn(ents, groups, gate=gate)
                dm = MergedCompiler(fn).compile(it)
                # merges that actually changed a parser level
                changed_levels = sum(1 for f in d.factors for j in range(it.n) if dm.candidates[j][f] != d.candidates[j][f])
                jr1, jd1, rule1 = decide(dm, p, yp, kind)
                rec.update({f"acc_rule_llm{suf}": int(jr1 in it.answer), f"u_rule_llm{suf}": it.rel[jr1],
                            f"acc_dsd_llm{suf}": int(jd1 in it.answer), f"u_dsd_llm{suf}": it.rel[jd1],
                            f"rule1{suf}": rule1, f"changed_cells{suf}": changed_levels,
                            f"decision_changed{suf}": int(jd1 != jd0), f"rule_changed{suf}": int(jr1 != jr0)})
            rec["n_groups_proposed"] = n_prop
        recs.append(rec)
    return recs


if __name__ == "__main__":
    main()
