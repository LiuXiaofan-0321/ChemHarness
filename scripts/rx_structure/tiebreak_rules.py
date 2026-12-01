"""Zero-cost study: model-free tie-breakers for the design centre on all-varying questions.
Sets the fair no-LLM baseline for the structural roles."""
from __future__ import annotations
import json, sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_A"))
from chemharness import rxnopt
from chemharness.design import DesignCompiler, centre_scores, raw_level
from chemharness.ledger import prior_relative
from chemharness.stream import load_prior
from s4_refs_structured import load_refctl_prior

comp = DesignCompiler()

def tb_scores(it, d, p):
    n = it.n
    out = {}
    out["prior"] = p
    out["lowidx"] = -np.arange(n, dtype=float)
    out["random"] = None
    # completeness: number of non-absent, non-empty cells
    out["complete"] = np.array([sum(not (c[f] & {"<absent>", "<empty>"}) for f in d.factors) for c in d.candidates], float)
    # component-level sharing
    comps = [set((f, k) for f in d.factors for k in c[f]) for c in d.candidates]
    out["components"] = np.array([sum(len(comps[j] & comps[k]) for k in range(n) if k != j) for j in range(n)], float)
    # raw-string medoid
    rawc = [{f: raw_level(it.options[j].get(f, []), f) for f in d.factors} for j in range(n)]
    out["rawmedoid"] = np.array([sum(sum(rawc[j][f] == rawc[k][f] for f in d.factors) for k in range(n) if k != j) for j in range(n)], float)
    # mode-vector agreement
    modes = {f: Counter(c[f] for c in d.candidates).most_common(1)[0][0] for f in d.factors}
    out["mode"] = np.array([sum(c[f] == modes[f] for f in d.factors) for c in d.candidates], float)
    # level-frequency sum (weighted medoid: rarer shared cells count less -> same as centre; use log freq)
    freq = {f: Counter(c[f] for c in d.candidates) for f in d.factors}
    out["logfreq"] = np.array([sum(np.log(freq[f][c[f]]) for f in d.factors) for c in d.candidates], float)
    # longest raw description (standard conditions written out most fully)
    out["desclen"] = np.array([sum(len(rxnopt._fmt_vals(v, smiles=False)) for v in it.options[j].values()) for j in range(n)], float)
    return out

def evaluate(items, prior, label):
    rng = np.random.default_rng(0)
    res = Counter(); n_non = 0; n_all = 0; res_all = Counter()
    for it in items:
        d = comp.compile(it, with_precedents=False)
        p = prior_relative(prior.get(it.id), it.n)
        sc = centre_scores(d)
        tied = np.flatnonzero(sc >= sc.max() - 1e-9)
        n_all += 1
        tbs = tb_scores(it, d, p)
        for name, s in tbs.items():
            if len(tied) == 1:
                j = int(tied[0])
            elif s is None:
                j = int(rng.choice(tied))
            else:
                s2 = s[tied]; t2 = tied[np.flatnonzero(s2 >= s2.max() - 1e-9)]
                j = int(t2[np.argmax(p[t2])])  # final tiebreak by prior
            res_all[name] += j in it.answer
            if len(tied) > 1:
                res[name] += j in it.answer
        # combos: complete then components then prior
        if len(tied) > 1:
            n_non += 1
            for combo in (("complete", "components"), ("complete", "rawmedoid"), ("components", "complete"), ("complete", "mode"), ("complete", "desclen")):
                t = tied
                for name in combo:
                    s2 = tbs[name][t]; t = t[np.flatnonzero(s2 >= s2.max() - 1e-9)]
                j = int(t[np.argmax(p[t])])
                res["+".join(combo)] += j in it.answer
                res_all["+".join(combo)] += j in it.answer
        else:
            for combo in (("complete", "components"), ("complete", "rawmedoid"), ("components", "complete"), ("complete", "mode"), ("complete", "desclen")):
                res_all["+".join(combo)] += int(tied[0]) in it.answer
    print(f"\n== {label}: non-unique n={n_non}, all n={n_all}")
    for k in sorted(res, key=lambda k: -res[k]):
        print(f"  {k:24s} non-unique acc {res[k]/n_non:.3f}   full acc {res_all[k]/n_all:.3f}")
    return {k: {"nonunique": res[k]/n_non, "full": res_all[k]/n_all} for k in res}

out = {}
out["all549_air"] = evaluate(rxnopt.load(("all",)), load_prior("glm-4.5-air__s0"), "all 549, glm-4.5-air prior")
out["allref_glm47"] = evaluate(rxnopt.load(("all_ref",)), load_refctl_prior("glm-4.7"), "all_ref 310, glm-4.7 prior")
out["allref_air"] = evaluate(rxnopt.load(("all_ref",)), load_refctl_prior("glm-4.5-air"), "all_ref 310, glm-4.5-air prior")
json.dump(out, open(ROOT / "runs/results/rx_structure/tiebreak_rules.json", "w"), indent=1)
