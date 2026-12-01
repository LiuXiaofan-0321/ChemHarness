"""Markdown tables from runs/results/hte3/{main,few}__<TABLE>.json -> runs/results/hte3/summary.md.
Also writes runs/results/hte3/summary_centred.md (sensitivity run, --corrector centred) and headline.md (loco steps of
the core arms for all tables and both correctors).
Usage: .venv/bin/python -I scripts/hte3/summarise.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte3_data as D  # noqa: E402
from eval_harness import OUT, fmt, star  # noqa: E402

ORDER = ["random", "cold", "uniform", "flat", "data", "rule"]


def arm_order(arms):
    rest = sorted(a for a in arms if a.startswith(("llm:", "gated:")))
    rest = sorted(rest, key=lambda a: (a.split(":", 1)[1], a.startswith("gated:")))
    tail = [a for a in ("oracle_route", "oracle_nnls") if a in arms]
    return [a for a in ORDER if a in arms] + rest + tail


def main_tables(table: str, lines: list, suf: str = ""):
    fp = OUT / f"main__{table}{suf}.json"
    if not fp.exists():
        return
    d = json.loads(fp.read_text())
    lines.append(f"\n## {table}: main evaluation (budget {d['budget']}, {d['seeds']} seeds, packaged harness)\n")
    lines.append(f"chemist rule: `{d['rule']}`; LLM routings: " + "; ".join(f"`{k}` -> `{v}`" for k, v in d["routes"].items()))
    hos = list(d["agg"])
    for ho in hos:
        A = d["agg"][ho]
        rows = [r for r in d["rows"] if r["holdout"] == ho]
        ns = sorted({r["n_sources"] for r in rows})
        lines.append(f"\n### holdout = {ho} (n = {A['uniform']['steps']['n']} targets; sources per target {ns[0]}-{ns[-1]})\n")
        lines.append("| arm | steps to 95% [95% CI] | Δ vs uniform | Δ vs data | Δ vs flat | reached | best@5 | prior Spearman | prior top-1 |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for a in arm_order(A):
            x = A[a]
            cells = [fmt(x["steps"])]
            for ref in ("uniform", "data", "flat"):
                k = f"d_steps_vs_{ref}"
                cells.append(fmt(x[k], signed=True) + star(x[k]) if k in x else "–")
            cells += [f"{x['reached']['mean']:.2f}", f"{x['best5']['mean']:.3f}",
                      f"{x['prior_spearman']['mean']:.2f}" if "prior_spearman" in x else "–",
                      f"{x['prior_top1']['mean']:.3f}" if "prior_top1" in x else "–"]
            lines.append(f"| {a} | " + " | ".join(cells) + " |")
        # gate verdicts
        gv = defaultdict(lambda: defaultdict(Counter))
        orc = defaultdict(Counter)
        for r in rows:
            for arm, au in r["audit"].items():
                if arm.startswith("gated:"):
                    for f, v in au.items():
                        gv[arm][f][v[0]] += 1
                elif arm == "oracle_route":
                    for f, v in au.items():
                        orc[f][str(v)] += 1
        if gv:
            lines.append("\nGate verdicts (per factor, count over targets): " + "; ".join(
                f"`{arm}`: " + ", ".join(f"{f} {dict(c)}" for f, c in fs.items()) for arm, fs in gv.items()))
        if orc:
            lines.append("\nOracle routing chosen per factor (count over targets): " + ", ".join(f"{f} {dict(c)}" for f, c in orc.items()))


def gate_detail(table: str, lines: list, suf: str = ""):
    fp = OUT / f"main__{table}{suf}.json"
    if not fp.exists():
        return
    d = json.loads(fp.read_text())
    rows = [r for r in d["rows"] if r["holdout"] == "loco"]
    arms = sorted({a for r in rows for a in r["audit"] if a.startswith("gated:")})
    lines.append(f"\n### {table} loco: per-target gate verdicts (LOSO r proposal / r flat)\n")
    for arm in arms:
        lines.append(f"`{arm}`\n")
        lines.append("| target | " + " | ".join(D.TABLE_FACTORS[table]) + " |")
        lines.append("|---|" + "---|" * len(D.TABLE_FACTORS[table]))
        for r in rows:
            au = r["audit"][arm]
            lines.append(f"| {r['target']} | " + " | ".join(
                f"{au[f][0]} ({au[f][1]:.2f}/{au[f][2]:.2f})" if au[f][1] is not None else au[f][0] for f in D.TABLE_FACTORS[table]) + " |")
        lines.append("")


def few_tables(table: str, lines: list, suf: str = ""):
    fp = OUT / f"few__{table}{suf}.json"
    if not fp.exists():
        return
    d = json.loads(fp.read_text())
    ks = [str(k) for k in d["k"]]
    A = d["agg"]
    arms = arm_order(A[ks[0]])
    lines.append(f"\n## {table}: few-source regime (k sources, {d['draws']} sha256-seeded draws per target, "
                 f"{d['seeds_per_draw']} seeds per draw; n = {A[ks[0]]['uniform']['steps']['n']} targets)\n")
    lines.append("Steps to 95% [95% CI]\n")
    lines.append("| arm | " + " | ".join(f"k={k}" for k in ks) + " |")
    lines.append("|---|" + "---|" * len(ks))
    for a in arms:
        lines.append(f"| {a} | " + " | ".join(fmt(A[k][a]["steps"]) for k in ks) + " |")
    for ref in ("data", "flat", "uniform"):
        lines.append(f"\nPaired Δ steps vs {ref} (* = CI excludes 0)\n")
        lines.append("| arm | " + " | ".join(f"k={k}" for k in ks) + " |")
        lines.append("|---|" + "---|" * len(ks))
        for a in arms:
            key = f"d_steps_vs_{ref}"
            if key not in A[ks[0]][a]:
                continue
            lines.append(f"| {a} | " + " | ".join(fmt(A[k][a][key], signed=True) + star(A[k][a][key]) for k in ks) + " |")
    # gate verdict counts
    cnt = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    for r in d["rows"]:
        for arm, fs in r["verdicts"].items():
            for f, c in fs.items():
                cnt[arm][r["k"]][f].update({kk: int(vv) for kk, vv in c.items()})
    if cnt:
        lines.append("\nGate verdicts in the few-source regime (share accepted over targets x draws; k=2 always uses the proposal)\n")
        lines.append("| arm | factor | " + " | ".join(f"k={k}" for k in ks) + " |")
        lines.append("|---|---|" + "---|" * len(ks))
        for arm in sorted(cnt):
            for f in D.TABLE_FACTORS[table]:
                cells = []
                for k in d["k"]:
                    c = cnt[arm][k][f]
                    tot = sum(c.values())
                    cells.append(f"{c.get('accept', 0) / tot:.2f}" if tot and k > 2 else "prior")
                lines.append(f"| {arm} | {f} | " + " | ".join(cells) + " |")


CORE = ["random", "cold", "uniform", "flat", "data", "rule", "oracle_route", "oracle_nnls"]


def headline():
    L = ["# hte3 headline: loco steps to 95% [95% CI] (Δ vs uniform; * = CI excludes 0)", "",
         "packaged = chemharness as shipped; centred = same harness with the online corrector centred at run time "
         "(sensitivity analysis, scripts/hte3/eval_harness.py --corrector centred)."]
    for suf, lab in (("", "packaged"), ("_centred", "centred")):
        for tb in ("AMIDE", "SUZUKI", "BH"):
            fp = OUT / f"main__{tb}{suf}.json"
            if not fp.exists():
                continue
            d = json.loads(fp.read_text())
            A = d["agg"]["loco"]
            L.append(f"\n## {tb} ({lab})\n")
            L.append("| arm | steps | Δ vs uniform | Δ vs flat | Δ vs data |")
            L.append("|---|---|---|---|---|")
            for a in [x for x in CORE if x in A][:6] + [x for x in arm_order(A) if x.startswith(("llm:", "gated:"))] + ["oracle_route", "oracle_nnls"]:
                x = A[a]
                cells = [fmt(x["steps"])]
                for ref in ("uniform", "flat", "data"):
                    k = f"d_steps_vs_{ref}"
                    cells.append(fmt(x[k], signed=True) + star(x[k]) if k in x else "–")
                L.append(f"| {a} | " + " | ".join(cells) + " |")
    (OUT / "headline.md").write_text("\n".join(L) + "\n")


def main():
    for suf, title in (("", "packaged harness"), ("_centred", "harness with centred online corrector (sensitivity)")):
        lines = [f"# hte3: sequential evaluation, {title}", "",
                 f"Generated by scripts/hte3/summarise.py from runs/results/hte3/{{main,few}}__<TABLE>{suf}.json.",
                 "Steps = first experiment reaching >= 95% of the campaign's best yield (21 = not within 20). Δ < 0 = faster.",
                 "CIs: bootstrap over held-out campaigns (campaign-clustered, 4000 resamples)."]
        for tb in ("AMIDE", "SUZUKI", "BH"):
            main_tables(tb, lines, suf)
            gate_detail(tb, lines, suf)
            few_tables(tb, lines, suf)
        fp = OUT / f"summary{suf}.md"
        fp.write_text("\n".join(lines) + "\n")
        print(f"wrote {fp}")
    headline()
    print(f"wrote {OUT / 'headline.md'}")


if __name__ == "__main__":
    main()
