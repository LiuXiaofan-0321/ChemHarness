"""E2 part A: how strong is each prior, and how much of its error is shared across models?

Outputs runs/results/e2_priors.json and runs/results/e2_priors.md
* accuracy / utility of the stateless prior per model (single, all, pooled), random baseline
* option-level residual e = y - p (within-question centred) and its decomposition into a part
  shared across models (mean pairwise covariance) and a model-specific part
* decision level: fraction of each model's errors on questions that most models get wrong
* release-date analysis: accuracy on papers published after vs before the model's release
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chemharness import rxnopt, stream  # noqa: E402
from chemharness.ledger import prior_relative  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs" / "results"

# model tag -> (label, vendor, API release date). DeepSeek dates from model version strings
# (V4-Pro-0813, V4.1-Flash-1017; year 2026 assumed); GLM from docs.bigmodel.cn release log.
MODELS = {
    "glm-4.5-air__s0": ("GLM-4.5-Air", "zhipu", "2025-07-28"),
    "glm-4.5__s0": ("GLM-4.5", "zhipu", "2025-07-28"),
    "glm-4.6__s0": ("GLM-4.6", "zhipu", "2025-09-30"),
    "glm-4.7__s0": ("GLM-4.7", "zhipu", "2025-12-22"),
    "glm-5__s0": ("GLM-5", "zhipu", "2026-02-12"),
    "glm-5-turbo__s0": ("GLM-5-Turbo", "zhipu", "2026-03-15"),
    "glm-5.1__s0": ("GLM-5.1", "zhipu", "2026-04-07"),
    "glm-5.2__s0": ("GLM-5.2", "zhipu", "2026-06-16"),
    "glm-5.3-flash_low__s0": ("GLM-5.3-Flash (think low)", "zhipu", "2026-08-26"),
    "glm-5.3_low__s0": ("GLM-5.3 (think low)", "zhipu", "2026-08-19"),
    "deepseek-flash__s0": ("DeepSeek-V4.1-Flash", "deepseek", "2026-10-17"),
    "deepseek-v4-pro__s0": ("DeepSeek-V4-Pro", "deepseek", "2026-08-13"),
}


def main():
    items = rxnopt.load(("single", "all"))
    dates = stream.paper_dates()
    tags = [t for t in MODELS if (stream.PRIORS / f"{t}.jsonl").exists()]
    priors = {t: stream.load_prior(t) for t in tags}
    res = {"models": {}, "n_items": len(items)}

    # --- accuracy per model
    rand_acc = np.mean([len(it.answer) / it.n for it in items])
    res["random_acc"] = float(rand_acc)
    choice = {}
    for t in tags:
        accs, utils, by = [], [], defaultdict(list)
        for it in items:
            p = prior_relative(priors[t].get(it.id), it.n)
            j = int(np.argmax(p))
            choice[(t, it.id)] = j
            a = int(j in it.answer)
            accs.append(a)
            utils.append(it.rel[j])
            by[it.subset].append(a)
        unparsed = sum(priors[t].get(it.id) is None for it in items)
        res["models"][t] = {"label": MODELS[t][0], "vendor": MODELS[t][1], "release": MODELS[t][2],
                            "acc": float(np.mean(accs)), "util": float(np.mean(utils)),
                            "acc_single": float(np.mean(by["single"])), "acc_all": float(np.mean(by["all"])),
                            "unparsed": int(unparsed)}

    # --- option-level residuals, within-question centred
    E = []  # rows: options, cols: models
    for it in items:
        y = np.asarray(it.rel)
        cols = []
        for t in tags:
            p = prior_relative(priors[t].get(it.id), it.n)
            e = (y - y.mean()) - (p - p.mean())
            cols.append(e)
        E.append(np.vstack(cols).T)
    E = np.vstack(E)
    C = np.cov(E.T)
    k = len(tags)
    for i, t in enumerate(tags):
        others = [C[i, j] for j in range(k) if j != i]
        res["models"][t]["resid_var"] = float(C[i, i])
        res["models"][t]["shared_frac"] = float(np.mean(others) / C[i, i])
    off = C[~np.eye(k, dtype=bool)]
    res["mean_pairwise_resid_corr"] = float(np.mean(np.corrcoef(E.T)[~np.eye(k, dtype=bool)]))
    res["shared_var"] = float(np.mean(off))
    # the label's own within-question variance (how much there is to predict)
    yv = np.concatenate([np.asarray(it.rel) - np.mean(it.rel) for it in items])
    res["label_var"] = float(np.var(yv))

    # --- explained variance (avoids the artefact that a flat prior has residual = label)
    Yc = np.concatenate([np.asarray(it.rel) - np.mean(it.rel) for it in items])
    P = []
    groups = []
    for it in items:
        cols = []
        for t in tags:
            p = prior_relative(priors[t].get(it.id), it.n)
            cols.append(p - p.mean())
        P.append(np.vstack(cols).T)
        groups += [it.doi] * it.n
    P = np.vstack(P)
    for i, t in enumerate(tags):
        c = np.corrcoef(P[:, i], Yc)[0, 1] if P[:, i].std() > 0 else 0.0
        res["models"][t]["r2_within"] = float(c ** 2)
    from sklearn.linear_model import RidgeCV
    from sklearn.model_selection import GroupKFold
    pred = np.zeros_like(Yc)
    for tr, te in GroupKFold(5).split(P, Yc, groups):
        m = RidgeCV(alphas=np.logspace(-3, 3, 13)).fit(P[tr], Yc[tr])
        pred[te] = m.predict(P[te])
    res["ensemble_r2_cv"] = float(1 - np.sum((Yc - pred) ** 2) / np.sum(Yc ** 2))
    # same wrong option chosen by two models, versus chance
    agree, chance, npairs = [], [], 0
    for it in items:
        wrong = [choice[(t, it.id)] for t in tags if choice[(t, it.id)] not in it.answer]
        nw = it.n - len(it.answer)
        if nw <= 1 or len(wrong) < 2:
            continue
        for a in range(len(wrong)):
            for b in range(a + 1, len(wrong)):
                agree.append(wrong[a] == wrong[b])
                chance.append(1.0 / nw)
    res["same_wrong_option_rate"] = float(np.mean(agree)) if agree else None
    res["same_wrong_option_chance"] = float(np.mean(chance)) if chance else None

    # --- decision level: consensus errors
    wrong_by_item = {it.id: sum(choice[(t, it.id)] not in it.answer for t in tags) for it in items}
    for t in tags:
        errs = [it for it in items if choice[(t, it.id)] not in it.answer]
        cons = [it for it in errs if wrong_by_item[it.id] >= 0.8 * k]
        res["models"][t]["frac_errors_consensus"] = float(len(cons) / max(len(errs), 1))
    res["frac_items_all_wrong"] = float(np.mean([wrong_by_item[it.id] == k for it in items]))
    res["frac_items_80pct_wrong"] = float(np.mean([wrong_by_item[it.id] >= 0.8 * k for it in items]))

    # --- release-date analysis (papers published after the model's release cannot be in its training data)
    for t in tags:
        rel = MODELS[t][2]
        post = [it for it in items if dates.get(it.doi, "2025") > rel]
        pre6 = [it for it in items if dates.get(it.doi, "2025") <= _shift(rel, -6)]
        res["models"][t]["n_post_release"] = len(post)
        res["models"][t]["acc_post_release"] = float(np.mean([choice[(t, i.id)] in i.answer for i in post])) if post else None
        res["models"][t]["n_pre6"] = len(pre6)
        res["models"][t]["acc_pre6"] = float(np.mean([choice[(t, i.id)] in i.answer for i in pre6])) if pre6 else None

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "e2_priors.json").write_text(json.dumps(res, indent=1))
    lines = ["# E2-A: stateless priors on RxnOptBench (MC single + all, biocatalysis removed)", "",
             f"Questions: {len(items)}. Random-choice accuracy: {rand_acc:.3f}. "
             f"Mean pairwise residual correlation across models: {res['mean_pairwise_resid_corr']:.3f}. "
             f"Questions that every model gets wrong: {res['frac_items_all_wrong']:.3f}; that >=80% of models get wrong: {res['frac_items_80pct_wrong']:.3f}. "
             f"Within-question outcome variance explained by the best single model: {max(res['models'][t]['r2_within'] for t in tags):.3f}; "
             f"by a cross-validated combination of all models: {res['ensemble_r2_cv']:.3f}. "
             f"When two models are both wrong they pick the same wrong option {res['same_wrong_option_rate']:.3f} of the time (chance {res['same_wrong_option_chance']:.3f}).",
             "", "| Model | Release | Acc | Acc single | Acc all | Util | R2 within question | Shared share of residual var | Errors that are consensus errors | Acc on papers after release (n) | Acc on papers >=6 mo before release (n) |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for t in sorted(tags, key=lambda t: res["models"][t]["release"]):
        m = res["models"][t]
        post = f"{m['acc_post_release']:.3f} ({m['n_post_release']})" if m["acc_post_release"] is not None else f"– ({m['n_post_release']})"
        pre = f"{m['acc_pre6']:.3f} ({m['n_pre6']})" if m["acc_pre6"] is not None else f"– ({m['n_pre6']})"
        lines.append(f"| {m['label']} | {m['release']} | {m['acc']:.3f} | {m['acc_single']:.3f} | {m['acc_all']:.3f} | "
                     f"{m['util']:.3f} | {m['r2_within']:.3f} | {m['shared_frac']:.2f} | {m['frac_errors_consensus']:.2f} | {post} | {pre} |")
    (OUT / "e2_priors.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def _shift(date: str, months: int) -> str:
    y, m, d = (date.split("-") + ["01", "01"])[:3]
    y, m = int(y), int(m) + months
    while m <= 0:
        m += 12
        y -= 1
    while m > 12:
        m -= 12
        y += 1
    return f"{y:04d}-{m:02d}-{d}"


if __name__ == "__main__":
    main()
