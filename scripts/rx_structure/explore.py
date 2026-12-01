"""Exploration: where does the model-free design rule fail, and what structure is missing there?"""
from __future__ import annotations
import json, sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_A"))
from chemharness import rxnopt
from chemharness.design import DesignCompiler, centre_scores, design_centre, matches
from chemharness.ledger import prior_relative
from chemharness.stream import load_prior
from s4_refs_structured import load_refctl_prior

comp = DesignCompiler()
raw = DesignCompiler(resolve=False)

def summarize(items, prior, label):
    n_uni = 0; tied_sizes = []; gold_in_tied = 0; acc_centre = 0; acc_tb = 0; acc_prior = 0; n_nonuni = 0
    acc_nonuni_tb = 0; acc_nonuni_oracle = 0; acc_uni = 0
    mode_acc = 0; dup_ident = 0; raw_differs = 0
    for it in items:
        d = comp.compile(it, with_precedents=False)
        p = prior_relative(prior.get(it.id), it.n)
        sc = centre_scores(d)
        tied = np.flatnonzero(sc >= sc.max() - 1e-9)
        m, uni = design_centre(d, tiebreak=p)
        jp = int(np.argmax(p))
        acc_prior += jp in it.answer
        acc_tb += m in it.answer
        if uni:
            n_uni += 1; acc_uni += m in it.answer
        else:
            n_nonuni += 1; tied_sizes.append(len(tied))
            gold_in_tied += any(a in tied for a in it.answer)
            acc_nonuni_tb += m in it.answer
            acc_nonuni_oracle += any(a in tied for a in it.answer)
        # modal-vector rule
        modes = {}
        for f in d.factors:
            c = Counter(cand[f] for cand in d.candidates)
            modes[f] = c.most_common(1)[0][0]
        dist = [sum(cand[f] != modes[f] for f in d.factors) for cand in d.candidates]
        mj = int(np.flatnonzero(np.array(dist) == min(dist))[np.argmax(p[np.array(dist) == min(dist)])])
        mode_acc += mj in it.answer
        # identity collisions among candidates
        if len(set(d.candidates)) < it.n: dup_ident += 1
        dr = raw.compile(it, with_precedents=False)
        if design_centre(dr, tiebreak=p)[0] != design_centre(d, tiebreak=p)[0]: raw_differs += 1
    N = len(items)
    print(f"\n== {label}: n={N}")
    print(f" centre unique {n_uni} ({n_uni/N:.3f}); acc centre(unique) {acc_uni/max(n_uni,1):.3f}")
    print(f" non-unique {n_nonuni}; tied sizes {Counter(tied_sizes).most_common(8)}; gold in tied {gold_in_tied/max(n_nonuni,1):.3f} (oracle acc) ; prior-tiebreak acc {acc_nonuni_tb/max(n_nonuni,1):.3f}")
    print(f" overall: centre+prior tb {acc_tb/N:.3f}; prior alone {acc_prior/N:.3f}; mode-vector rule {mode_acc/N:.3f}")
    print(f" candidate identity collisions in {dup_ident} q; raw-string centre differs in {raw_differs} q")

items_all = rxnopt.load(("all",))
pr_air = load_prior("glm-4.5-air__s0")
summarize(items_all, pr_air, "all (549) glm-4.5-air prior")
items_allref = rxnopt.load(("all_ref",))
pr47 = load_refctl_prior("glm-4.7"); prair = load_refctl_prior("glm-4.5-air")
summarize(items_allref, pr47, "all_ref (310) glm-4.7 refctl prior")
summarize(items_allref, prair, "all_ref (310) glm-4.5-air refctl prior")

# single_ref: where does the rule go undefined?
items_sr = rxnopt.load(("single_ref",))
reasons = Counter(); acc_by = Counter(); n_by = Counter()
for it in items_sr:
    d = comp.compile(it)
    p = prior_relative(pr47.get(it.id), it.n)
    if not d.observed: reasons["no_obs"] += 1; continue
    best = d.observed[int(np.argmax([o.value for o in d.observed]))]
    S = matches(d, best)
    if len(S) == 0: key = "no_match"
    elif len(S) == it.n: key = "all_match"
    else: key = "defined"
    reasons[key] += 1
    jp = int(np.argmax(p)); n_by[key] += 1; acc_by[key] += jp in it.answer
print("\n== single_ref rule status:", dict(reasons))
print(" prior acc by status:", {k: round(acc_by[k]/n_by[k],3) for k in n_by})

# show examples
def show(it, prior):
    d = comp.compile(it, with_precedents=False)
    sc = centre_scores(d)
    print("\n---", it.subset, "n=", it.n, "answer", it.answer, "varying", it.varying_keys)
    for j in range(it.n):
        print(f" opt{j+1} sc={sc[j]:.0f} rel={it.rel[j]:.2f} :: " + " | ".join(f"{f}={'/'.join(sorted(d.candidates[j][f]))}" for f in d.factors))
        print("        raw: " + "; ".join(f"{k}={rxnopt._fmt_vals(v, smiles=False)}" for k, v in it.options[j].items()))
cnt = 0
for it in items_allref:
    d = comp.compile(it, with_precedents=False)
    m, uni = design_centre(d)
    if not uni and cnt < 4:
        show(it, pr47); cnt += 1
cnt = 0
for it in items_sr:
    d = comp.compile(it)
    if not d.observed: continue
    best = d.observed[int(np.argmax([o.value for o in d.observed]))]
    if len(matches(d, best)) == 0 and cnt < 3:
        show(it, pr47); print(" best ref:", " | ".join(f"{f}={'/'.join(sorted(best.condition[f]))}" for f in d.factors), best.value)
        for o in d.observed: print("   ref:", " | ".join(f"{f}={'/'.join(sorted(o.condition[f]))}" for f in d.factors), o.value)
        cnt += 1
