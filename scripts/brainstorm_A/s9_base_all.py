"""Brainstorm A, step 9 (zero LLM cost): base multiple-choice subsets (no reference rows), all cached backbones.

all-varying: prior vs design medoid vs medoid-gated prior (medoid unless the prior prefers another option by
a margin) vs order-averaged prior where cached (deepseek-flash shuffled seed 1).
single-varying: prior vs order-averaged prior (no design structure exists: all options differ on one axis).
"""
from __future__ import annotations

import json

import numpy as np

from common import OUT, argmax_tb, fmt_ci, medoid, rxnopt, stream, prior_relative

TAGS = ["deepseek-flash__s0", "deepseek-v4-pro__s0", "glm-4.5__s0", "glm-4.5-air__s0"]


def main():
    items = rxnopt.load(("single", "all"))
    pri = {t: stream.load_prior(t) for t in TAGS}
    shuf = stream.load_prior("deepseek-flash__shuf__s1")
    out = {}
    lines = ["| backbone | subset | n | random | prior | medoid | medoid-gate(0.1) | medoid-gate(0.2) | gate0.2 − prior | order-avg(2) − prior (flash only) |", "|---|---|---|---|---|---|---|---|---|---|"]
    for t in TAGS:
        for s in ("all", "single"):
            rs = []
            for it in items:
                if it.subset != s:
                    continue
                p = prior_relative(pri[t].get(it.id), it.n)
                jp = argmax_tb(p)
                m, uniq = medoid(it, p)
                rec = {"paper": it.doi, "random": len(it.answer) / it.n, "acc_prior": int(jp in it.answer), "u_prior": it.rel[jp],
                       "acc_medoid": int(m in it.answer), "u_medoid": it.rel[m], "unique": int(uniq)}
                for g in (0.1, 0.2):
                    jj = jp if p[jp] - p[m] > g else m
                    rec[f"acc_gate{g}"] = int(jj in it.answer); rec[f"u_gate{g}"] = it.rel[jj]
                if t == "deepseek-flash__s0" and shuf.get(it.id):
                    pa = (p + prior_relative(shuf[it.id], it.n)) / 2
                    ja = argmax_tb(pa, p)
                    rec["acc_avg2"] = int(ja in it.answer); rec["u_avg2"] = it.rel[ja]
                rs.append(rec)
            M = lambda k, r=rs: float(np.mean([x[k] for x in r if k in x]))
            have_avg = [r for r in rs if "acc_avg2" in r]
            d_avg = fmt_ci(have_avg, "acc_avg2", "acc_prior") if have_avg else "-"
            row = {"n": len(rs), "random": M("random"), "acc_prior": M("acc_prior"), "acc_medoid": M("acc_medoid"),
                   "acc_gate0.1": M("acc_gate0.1"), "acc_gate0.2": M("acc_gate0.2"),
                   "d_gate0.2_prior": fmt_ci(rs, "acc_gate0.2", "acc_prior"), "d_medoid_prior": fmt_ci(rs, "acc_medoid", "acc_prior"),
                   "d_u_gate0.2_prior": fmt_ci(rs, "u_gate0.2", "u_prior"), "d_avg2_prior": d_avg, "n_avg2": len(have_avg),
                   "acc_avg2": M("acc_avg2", have_avg) if have_avg else None}
            if s == "all":
                for u in (1, 0):
                    sub = [r for r in rs if r["unique"] == u]
                    row[f"unique={u}"] = {"n": len(sub), "prior": float(np.mean([r["acc_prior"] for r in sub])),
                                          "medoid": float(np.mean([r["acc_medoid"] for r in sub])), "gate0.2": float(np.mean([r["acc_gate0.2"] for r in sub]))}
            out[f"{t}|{s}"] = row
            if s == "all":
                lines.append(f"| {t} | {s} | {len(rs)} | {row['random']:.3f} | {row['acc_prior']:.3f} | {row['acc_medoid']:.3f} | {row['acc_gate0.1']:.3f} | {row['acc_gate0.2']:.3f} | {row['d_gate0.2_prior']} | {d_avg} |")
            else:
                lines.append(f"| {t} | {s} | {len(rs)} | {row['random']:.3f} | {row['acc_prior']:.3f} | - | - | - | - | {d_avg} |")
    json.dump(out, open(OUT / "s9_base_all.json", "w"), indent=1)
    (OUT / "s9_base_all.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    for k, v in out.items():
        if k.endswith("|all"):
            print(k, {kk: vv for kk, vv in v.items() if kk.startswith("unique")})


if __name__ == "__main__":
    main()
