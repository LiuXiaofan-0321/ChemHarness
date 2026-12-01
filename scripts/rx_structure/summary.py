"""Assemble the main tables for the structural roles from the per-question records in runs/rx_structure/."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rxs import OUT, RAW, spend_cny  # noqa: E402
from chemharness.stream import paired_ci  # noqa: E402

MODELS = [m for m in ("glm-4.7", "glm-4.5-air", "glm-5.3_low") if (RAW / f"D__all_ref__{m}.jsonl").exists() or (RAW / f"S__single_ref__{m}.jsonl").exists()]


def load(name):
    p = RAW / f"{name}.jsonl"
    return [json.loads(l) for l in open(p)] if p.exists() else []


def ci(recs, a, b):
    m, (lo, hi), n = paired_ci(recs, a, b)
    return f"{100*m:+.1f} [{100*lo:+.1f}, {100*hi:+.1f}]"


def acc(recs, a):
    return f"{np.mean([r[f'acc_{a}'] for r in recs]):.3f}"


def util(recs, a):
    return f"{np.mean([r[f'u_{a}'] for r in recs]):.3f}"


def table(recs, arms, names, ref_arms, strata=None):
    """Rows = arms; columns = acc (full), util (full), acc per stratum, CI vs each reference arm."""
    recs = [r for r in recs if all(f"acc_{a}" in r for a in arms)]
    if not recs:
        return "(no records)\n"
    cols = ["arm", f"acc (n={len(recs)})", "util"]
    if strata:
        key, vals = strata
        cols += [f"acc {v} (n={sum(r[key] == v for r in recs)})" for v in vals]
    cols += [f"Δacc vs {names.get(b, b)}" for b in ref_arms] + [f"Δutil vs {names.get(b, b)}" for b in ref_arms]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for a in arms:
        row = [names.get(a, a), acc(recs, a), util(recs, a)]
        if strata:
            key, vals = strata
            row += [acc([r for r in recs if r[key] == v], a) if any(r[key] == v for r in recs) else "-" for v in vals]
        row += [("—" if a == b else ci(recs, f"acc_{a}", f"acc_{b}")) for b in ref_arms]
        row += [("—" if a == b else ci(recs, f"u_{a}", f"u_{b}")) for b in ref_arms]
        out.append("| " + " | ".join(row) + " |")
    return "\n".join(out) + "\n"


def main():
    txt = "# Structural roles of the LLM on RxnOptBench — summary tables\n\n"
    txt += "Paired, paper-clustered bootstrap 95% CIs (chemharness.stream.paired_ci), in percentage points.\n\n"
    S_names = {"refs": "LLM value (precedents in prompt)", "rule_only": "harness, no LLM structure (prior fallback)", "dsd": "DSD (published: LLM-value fallback)",
               "dsd_srule": "DSD + rule similarity transfer (LLM removed)", "dsd_s": "DSD + LLM similarity transfer (2 orders avg)",
               "dsd_s0": "DSD + LLM similarity (1 order)", "dsd_scons": "DSD + LLM similarity, consistency-gated", "dsd_nb": "DSD + LLM nearest-to-best",
               "s_all": "LLM similarity transfer everywhere", "srule_all": "rule similarity transfer everywhere", "prior": "LLM value (no precedents)"}
    D_names = {"prior": "LLM value (no precedents)", "refs": "LLM value (precedents in prompt)", "centre": "design centre, prior tiebreak (no LLM structure)",
               "dsd": "DSD (published)", "base": "LLM base row (else centre)", "base0": "LLM base row, 1 order", "cons": "LLM base row, consistent across orders",
               "tie": "centre; LLM base row breaks ties", "tiecons": "centre; consistent LLM base row breaks ties", "noctrl": "centre over non-control rows (LLM controls)",
               "oracle_tied": "oracle among tied centre candidates"}
    I_names = {"prior": "LLM value", "rule_raw": "rule, raw strings", "rule": "rule, parser identities", "rule_llm": "rule, parser + LLM merges (gated)",
               "rule_llm_nogate": "rule, parser + LLM merges (no gate)", "dsd_raw": "DSD, raw strings", "dsd": "DSD, parser", "dsd_llm": "DSD, parser + LLM merges (gated)",
               "dsd_llm_nogate": "DSD, parser + LLM merges (no gate)"}
    for m in MODELS:
        txt += f"\n## Backbone {m}\n"
        S = load(f"S__single_ref__{m}")
        if S:
            txt += f"\n### Role S — similarity-structured transfer, single_ref (850). LLM called on the {sum(r['stratum'] != 'defined' for r in S)} fallback questions only.\n\n"
            arms = ["refs", "rule_only", "dsd", "dsd_srule", "dsd_s", "dsd_s0", "dsd_scons", "dsd_nb"]
            txt += f"Full subset (questions where the LLM structural call was parsed, plus the {sum(r['stratum'] == 'defined' for r in S)} rule-defined questions):\n\n"
            txt += table(S, arms, S_names, ["dsd", "dsd_srule", "rule_only"], ("stratum", ["defined", "no_match", "margin", "all_match"]))
            fb = [r for r in S if r["stratum"] != "defined"]
            txt += f"\nFallback strata only (n={len(fb)}):\n\n" + table(fb, arms, S_names, ["dsd", "dsd_srule", "rule_only"])
            inv = [r for r in S if "inv_argmax" in r]
            if inv:
                txt += (f"\nOrder invariance of the LLM similarity (n={len(inv)}): argmax agreement {np.mean([r['inv_argmax'] for r in inv]):.3f}, "
                        f"median Spearman of transferred predictions {np.nanmedian([r['inv_rho'] for r in inv]):.3f}, of similarity matrices {np.nanmedian([r['inv_matrix_rho'] for r in inv]):.3f}. "
                        f"LLM vs rule similarity: median Spearman {np.nanmedian([r.get('sim_rule_llm_rho', np.nan) for r in fb]):.3f}, same choice {np.mean([r['agree_s_vs_srule'] for r in fb if 'agree_s_vs_srule' in r]):.3f}.\n")
        for sub in ("all_ref", "all"):
            D = load(f"D__{sub}__{m}")
            D = [r for r in D if r["parsed_orders"]]
            if D:
                note = "" if sub == "all_ref" else f" (stateless prior available for {sum(r['has_prior'] for r in D)} questions; elsewhere ties break by lowest index for every arm)"
                txt += f"\n### Role D — design parse, {sub} ({len(D)}){note}\n\n"
                arms = ["prior", "centre", "dsd", "base", "base0", "cons", "tie", "tiecons", "noctrl", "oracle_tied"]
                if sub == "all_ref":
                    arms.insert(1, "refs")
                arms = [a for a in arms if all(f"acc_{a}" in r for r in D)]
                txt += table(D, arms, D_names, ["centre", "dsd"], ("centre_unique", [True, False]))
                uni = [r for r in D if r["centre_unique"] and r.get("llm_base_given")]
                inv = [r for r in D if "inv_base" in r]
                txt += (f"\nLLM gives a base row on {np.mean([r.get('llm_base_given', 0) for r in D]):.3f} of questions; on unique-centre questions it equals the design centre "
                        f"{np.mean([r['llm_base_is_centre'] for r in uni]):.3f} (n={len(uni)}); on non-unique questions it falls in the tied set "
                        f"{np.mean([r['llm_base_is_centre'] for r in D if not r['centre_unique'] and r.get('llm_base_given')]):.3f}. ")
                if inv:
                    txt += f"Order invariance of the base row: {np.mean([r['inv_base'] for r in inv]):.3f} (n={len(inv)}).\n"
        for sub in ("single_ref", "all_ref", "all"):
            I = load(f"I__{sub}__{m}")
            if I:
                I = [r for r in I if r["parsed"]]
                txt += f"\n### Role I — identity resolution, {sub} ({len(I)} parsed)\n\n"
                txt += (f"questions with a proposed merge: {sum(r['n_groups_proposed'] > 0 for r in I)}; with a changed candidate cell after the InChIKey gate: "
                        f"{sum(r['changed_cells'] > 0 for r in I)}; rule decision changed: {sum(r['rule_changed'] for r in I)}; DSD decision changed: {sum(r['decision_changed'] for r in I)}\n\n")
                arms = ["prior", "rule_raw", "rule", "rule_llm", "rule_llm_nogate", "dsd_raw", "dsd", "dsd_llm", "dsd_llm_nogate"]
                txt += table(I, arms, I_names, ["rule", "dsd"])
    txt += "\n## Spend on rx_* calls (from the cache's cost column)\n\n"
    for k, v in spend_cny().items():
        txt += f"- {k}: {v['calls']} calls, ${v['usd']:.3f} ≈ ¥{v['cny']:.2f}\n"
    (OUT / "SUMMARY.md").write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
