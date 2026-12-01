"""Check that the fast priors of eval_interaction.py equal the packaged InteractionHarness / ChemHarness priors and
gate choices on a sample of (table, target, sources). Writes runs/results/ht_structure/equivalence.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
import eval_interaction as EI  # noqa: E402
from chemharness.interaction import InteractionHarness  # noqa: E402


def main():
    out = []
    for tb in C.TABLES:
        ctx = EI.Ctx(tb)
        T = ctx.T
        for t in T.names[:3]:
            for k in (2, 3, len(T.names) - 1):
                srcn = list(C.few_source_draws(T.names, t, k)[0]) if k < len(T.names) - 1 else [n for n in T.names if n != t]
                for m, sh in ctx.sheets.items():
                    h = InteractionHarness(structure=ctx.flat, pair_oracle=sh["routed"], default_form=sh["form"])
                    S = T.sources(srcn)
                    form_h, _ = h.select_form(S, T.factors)
                    p_h = h.transfer_prior(T.target_campaign(t), T.by[t].cands, S, T.factors, form_h)
                    form_f, p_f = ctx.gate(t, srcn, lambda tt, rest, o=sh["routed"]: ctx.pairs_prior(o, tt, rest), sh["form"])
                    out.append({"table": tb, "target": t, "k": k, "model": m, "form_harness": form_h, "form_fast": form_f,
                                "max_abs_diff": float(np.abs(p_h - p_f).max())})
    ok = all(r["form_harness"] == r["form_fast"] and r["max_abs_diff"] < 1e-9 for r in out)
    tr = check_trust()
    (C.OUT / "equivalence.json").write_text(json.dumps({"all_equal": ok, "checks": out, "trust": tr}, indent=1))
    print("all_equal", ok, "n", len(out), "max diff", max(r["max_abs_diff"] for r in out), "trust", tr)



def check_trust() -> dict:
    """TrustWeightedStructure / TrustWeightedPairs + InteractionHarness equal the inline blend in eval_trust.py."""
    import eval_trust as ET
    from chemharness.interaction import AllPairs, DataSelectedPairs, InteractionHarness
    from chemharness.structure import DataLearnedStructure
    from chemharness.trust import ClaimTrust, TrustWeightedPairs, TrustWeightedStructure
    out = []
    for tb in C.TABLES:
        T = C.Table(tb)
        experts = ET.llm_experts(tb)
        rt, dp = experts["glm-4.7"]
        dm = DataLearnedStructure(list(T.attrs))
        dpo = DataSelectedPairs(AllPairs(None), min_sources=2)
        tr = ClaimTrust()
        rng = np.random.default_rng(0)
        for c in [("factor", f) for f in T.factors] + [("pair", p) for p in T.pairs]:
            tr.update(c, float(rng.uniform(-1, 1)), float(rng.uniform(-1, 1)))
        t = T.names[0]
        srcn = [n for n in T.names[1:5]]
        S, tc = T.sources(srcn), T.target_campaign(t)
        h = InteractionHarness(structure=TrustWeightedStructure(rt, dm, tr), pair_oracle=TrustWeightedPairs(dp, dpo, tr))
        p_h = h.transfer_prior(tc, T.by[t].cands, S, T.factors, "pairs")
        wl, wd = rt.weights(tc, S, T.factors), dm.weights(tc, S, T.factors)
        pwl, pwd = dp.pair_weights(tc, S, T.factors), dpo.pair_weights(tc, S, T.factors)
        W, PW, SH = {}, {}, {}
        for f in T.factors:
            tau = tr.trust(("factor", f))
            a, b = ET._norm(wl.get(f), srcn), ET._norm(wd.get(f), srcn)
            W[f] = {n: tau * a[n] + (1 - tau) * b[n] for n in srcn}
        for p in T.pairs:
            tau = tr.trust(("pair", p))
            a, b = ET._norm(pwl.get(p), srcn), ET._norm(pwd.get(p), srcn)
            w = {n: tau * a[n] + (1 - tau) * b[n] for n in srcn}
            if sum(w.values()) > 0:
                PW[p], SH[p] = {n: v / sum(w.values()) for n, v in w.items()}, sum(w.values())
        p_f = T.main_prior(t, W) + T.pair_prior(t, PW, SH)
        out.append({"table": tb, "max_abs_diff": float(np.abs(p_h - p_f).max())})
    return {"all_equal": all(r["max_abs_diff"] < 1e-9 for r in out), "checks": out}


if __name__ == "__main__":
    main()
