"""E2-B / E3-core: cross-fitted Δ-Ledger on every model's prior (no API calls).

Every question is answered by a ledger trained only on *other* papers:
  near : 10-fold GroupKFold by paper (the question's transformation class may appear in training)
  far  : leave-one-class-out by the paper's dominant transformation class (class never seen)
For each model prior and each feature set we report
  * rho: out-of-sample share of within-question residual variance (e = y - p) explained by the ledger
  * decision gains: accuracy / utility of argmax(p + kappa*ê) vs argmax(p), paired, paper-clustered CI
Feature sets: chem (chemharness.features), text (hashed n-grams), random (identity-preserving random
vectors), identity (reagent identities only), none (only scoped bias + prior slope = recalibration).
Also a no-LLM floor (constant prior, chem features).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chemharness import rxnopt, stream  # noqa: E402
from chemharness.ledger import Ledger, prior_relative  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs" / "results"


def get_feature_sets():
    from chemharness import features as F  # built by features.py
    fb = F.FeatureBuilder() if hasattr(F, "FeatureBuilder") else F
    sets = {
        "chem": lambda it, j: fb.chem_features(it, j),
        "text": lambda it, j: fb.text_features(it, j),
        "random": lambda it, j: fb.random_features(it, j),
        "identity": lambda it, j: fb.identity_only_features(it, j),
        "none": lambda it, j: {},
    }
    ctx = fb.context_features
    return sets, ctx


def cache_features(items, fn):
    return {(it.id, j): fn(it, j) for it in items for j in range(it.n)}


def crossfit(items, prior, feats, ctx_fn, folds, kappas=(0.5, 1.0), use_prior=True, lambdas=None, alpha=None):
    """folds: list of (train_papers, test_papers). Returns per-item records."""
    by_paper = defaultdict(list)
    for it in items:
        by_paper[it.doi].append(it)
    recs = []
    num = den = 0.0
    for tr, te in folds:
        led = Ledger(feature_fn=lambda it, j: feats[(it.id, j)], context_fn=ctx_fn, lambdas=lambdas,
                     use_prior_slope=use_prior, min_obs=1)
        for p in tr:
            for it in by_paper[p]:
                pp = prior_relative(prior.get(it.id), it.n) if use_prior else np.full(it.n, 0.5)
                led.add(it, list(range(it.n)), it.rel, pp, group=p)
        led.fit(alpha)
        for p in te:
            for it in by_paper[p]:
                pp = prior_relative(prior.get(it.id), it.n) if use_prior else np.full(it.n, 0.5)
                r = led.predict_residual(it, it.n, pp)
                y = np.asarray(it.rel)
                e = y - pp
                ec, rc = e - e.mean(), r - r.mean()
                num += float(np.sum((ec - rc) ** 2))
                den += float(np.sum(ec ** 2))
                rec = {"id": it.id, "paper": p, "subset": it.subset}
                j0 = int(np.argmax(pp))
                rec["acc@0"] = int(j0 in it.answer)
                rec["util@0"] = it.rel[j0]
                for k in kappas:
                    jk = int(np.argmax(pp + k * r))
                    rec[f"acc@{k}"] = int(jk in it.answer)
                    rec[f"util@{k}"] = it.rel[jk]
                recs.append(rec)
    rho = 1.0 - num / den if den > 0 else float("nan")
    return recs, rho


def make_folds(items, mode, n_folds=10):
    pc = stream.paper_class(items)
    papers = sorted(pc)
    if mode == "near":
        rng = np.random.default_rng(0)
        perm = rng.permutation(papers)
        chunks = np.array_split(perm, n_folds)
        return [([p for p in papers if p not in set(c)], list(c)) for c in chunks]
    classes = sorted(set(pc.values()))
    return [([p for p in papers if pc[p] != c], [p for p in papers if pc[p] == c]) for c in classes]


def summarize(recs, kappas):
    out = {"n": len(recs), "acc@0": float(np.mean([r["acc@0"] for r in recs])),
           "util@0": float(np.mean([r["util@0"] for r in recs]))}
    for k in kappas:
        m, ci, n = stream.paired_ci(recs, f"acc@{k}", "acc@0")
        mu, ciu, _ = stream.paired_ci(recs, f"util@{k}", "util@0")
        out[f"dacc@{k}"] = m
        out[f"dacc_ci@{k}"] = ci
        out[f"dutil@{k}"] = mu
        out[f"dutil_ci@{k}"] = ciu
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=None)
    ap.add_argument("--featsets", nargs="+", default=["chem", "text", "random", "identity", "none"])
    ap.add_argument("--modes", nargs="+", default=["near", "far"])
    ap.add_argument("--out", default="e2_crossfit")
    args = ap.parse_args()

    items = rxnopt.load(("single", "all"))
    sets, ctx_fn = get_feature_sets()
    models = args.models or sorted(p.stem for p in stream.PRIORS.glob("*__s0.jsonl") if "__refs" not in p.stem)
    kappas = (0.5, 1.0)
    fcache = {name: cache_features(items, sets[name]) for name in args.featsets}
    results = {}
    for mode in args.modes:
        folds = make_folds(items, mode)
        for m in models:
            prior = stream.load_prior(m)
            for fs in args.featsets:
                recs, rho = crossfit(items, prior, fcache[fs], ctx_fn, folds, kappas)
                s = summarize(recs, kappas)
                s["rho"] = rho
                results[f"{mode}|{m}|{fs}"] = s
                print(f"{mode:4s} {m:28s} {fs:8s} rho={rho:+.3f} acc0={s['acc@0']:.3f} "
                      f"dacc@1={s['dacc@1.0']:+.3f} [{s['dacc_ci@1.0'][0]:+.3f},{s['dacc_ci@1.0'][1]:+.3f}] "
                      f"dutil@1={s['dutil@1.0']:+.3f}", flush=True)
        # no-LLM floor: constant prior + chem features
        if "chem" in args.featsets:
            recs, rho = crossfit(items, {}, fcache["chem"], ctx_fn, folds, kappas, use_prior=False)
            s = summarize(recs, kappas)
            s["rho"] = rho
            results[f"{mode}|no_llm|chem"] = s
            print(f"{mode:4s} {'NO-LLM floor':28s} chem     acc={s['acc@1.0'] if 'acc@1.0' in s else ''}"
                  f" acc0={s['acc@0']:.3f} dacc@1={s['dacc@1.0']:+.3f}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{args.out}.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
