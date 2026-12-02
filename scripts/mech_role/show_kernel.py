"""Print a compact view of runs/results/mech_role/kernel/<TABLE>.json (debug helper)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def fmt(p, k):
    v = p["point"].get(k)
    ci = p["ci"].get(k)
    if v is None:
        return f"{k}=NA"
    return f"{k}={v:+.3f}" + (f"[{ci[0]:+.2f},{ci[1]:+.2f}]" if ci else "")


for tb in sys.argv[1:]:
    d = json.loads((ROOT / "runs/results/mech_role/kernel" / f"{tb}.json").read_text())
    print("==", tb, d["sim_correlations"])
    for f, r in d["factor"].items():
        p = r["pearson"]
        print(f"  {f} role={r['role_attr']} " + " ".join(fmt(p, k) for k in ["mean", "coef_a", "coef_b", "coef_c", "pr_a", "pr_b", "pr_c", "dR2_a_given_bc", "dR2_bc_given_a", "gap_a"]),
              "perm", p.get("perm_p_coef_a"))
        print("     loco", {k: round(v, 3) for k, v in r["loco_r2"].items()})
        print("     gaps", {k: (round(v["gap"], 3), [round(x, 2) for x in v["ci"]] if v["ci"] else None) for k, v in r["attr_gaps"].items()})
        print("     offrole", {k: (round(v["coef_a"], 3), [round(x, 2) for x in v["ci"][:2]] if v["ci"] else None) for k, v in r["offrole"].items() if v["coef_a"] is not None})
        print("     llm", {m: (v["attr"], round(v["coef_a"], 3) if v.get("coef_a") is not None else None) for m, v in r["llm"].items()})
        if "components" in r:
            print("     comp", r["components"])
    for pr, v in d["pairs"].items():
        print(f"  pair {pr}: share {v['interaction_share_median']:.2f} roles {v['role_attrs']} comb {fmt(v['combination'], 'mean')} {fmt(v['combination'], 'coef_a')} {fmt(v['combination'], 'coef_b')} {fmt(v['combination'], 'coef_c')}"
              f" | inter {fmt(v['interaction'], 'mean')} {fmt(v['interaction'], 'coef_a')} loco {v['combination']['loco_r2']}")
    if d.get("whole"):
        w = d["whole"]
        print(f"  whole: {fmt(w, 'mean')} {fmt(w, 'coef_a')} {fmt(w, 'coef_b')} {fmt(w, 'coef_c')} loco {w['loco_r2']}")
