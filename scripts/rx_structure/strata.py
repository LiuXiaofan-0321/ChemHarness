"""Zero-cost: tie types on all-varying questions; existing arms' accuracy on single_ref strata."""
from __future__ import annotations
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_A"))
from chemharness import rxnopt
from chemharness.design import DesignCompiler, centre_scores, matches
from chemharness.ledger import prior_relative
from chemharness.stream import load_prior
from s4_refs_structured import load_refctl_prior
from common import Client, parse_prior, argmax_tb
comp = DesignCompiler()

for sub in ("all", "all_ref"):
    items = rxnopt.load((sub,))
    types = Counter(); gold_in = Counter()
    for it in items:
        d = comp.compile(it, with_precedents=False)
        sc = centre_scores(d); tied = np.flatnonzero(sc >= sc.max() - 1e-9)
        if len(tied) == 1: continue
        ident = len({d.candidates[j] for j in tied}) < len(tied)
        full = len(tied) == it.n
        t = ("dup" if ident else "") + ("|full" if full else "|partial")
        types[t] += 1; gold_in[t] += any(a in tied for a in it.answer)
    print(sub, "non-unique tie types:", {k: (v, round(gold_in[k]/v, 2)) for k, v in types.items()})

# single_ref strata for existing arms
cl = Client()
items = rxnopt.load(("single_ref",))
for model in ("glm-4.7", "glm-4.5-air"):
    pr = load_refctl_prior(model)
    acc = defaultdict(lambda: Counter())
    for it in items:
        d = comp.compile(it)
        p = prior_relative(pr.get(it.id), it.n)
        best = d.observed[int(np.argmax([o.value for o in d.observed]))] if d.observed else None
        S = matches(d, best) if best else []
        key = "no_match" if len(S) == 0 else ("all_match" if len(S) == it.n else "defined")
        txt = cl.cached(model, rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
        yp = parse_prior(txt, it.n) if txt else None
        jr = argmax_tb(np.asarray(yp), p) if yp is not None else argmax_tb(p)
        jp = argmax_tb(p)
        acc[key]["n"] += 1; acc[key]["prior"] += jp in it.answer; acc[key]["refs_prompt"] += jr in it.answer
        acc[key]["u_prior"] += it.rel[jp]; acc[key]["u_refs"] += it.rel[jr]
        acc[key]["random"] += len(it.answer) / it.n
        # numeric axis?
        f = d.factors[0] if len(d.factors) == 1 else None
        acc[key]["one_factor"] += f is not None
        if f is not None:
            keys = set().union(*[c[f] for c in d.candidates])
            acc[key]["numeric"] += all(k.split("=")[0] in ("T", "t", "nm", "P") for k in keys)
    print(model, {k: {m: round(v / acc[k]["n"], 3) if m != "n" else v for m, v in acc[k].items()} for k in acc})
