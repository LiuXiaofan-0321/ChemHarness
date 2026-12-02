"""Generation axis: how the stateless prior's accuracy and its systematic errors change across
model generations (GLM 4.5 -> 5.3) and vendors (DeepSeek), on a fixed deterministic question subset.

For every available prior run (full run restricted to the subset, or a `__sub32` run) we report, on the
questions every model answered:
  * accuracy and utility (relative yield of the chosen option), paper-clustered 95% CIs
  * within-question R^2 of the prior against the observed relative yields
  * position bias: share of choices that are option 1 (vs share of questions whose answer is option 1)
  * design-centre recovery on all-varying questions with a unique medoid (Brainstorm A), and accuracy
    when the choice is / is not the medoid
  * accuracy of the no-LLM medoid rule on the same questions (a model-free structural baseline)
  * shared error: for each model pair, P(same wrong option | both wrong) vs chance; questions wrong for
    every model
Writes runs/results/gen/gen_axis.{json,md} and fig_gen_axis.png. Nothing here calls an LLM.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_A"))
from chemharness import rxnopt, stream  # noqa: E402
from chemharness.ledger import prior_relative  # noqa: E402
import common as A  # noqa: E402  (brainstorm A design-graph helpers)

OUT = ROOT / "runs" / "results" / "gen"
OUT.mkdir(parents=True, exist_ok=True)
FRAC = 0.32

# base tag -> (label, vendor, release date, thinking)
MODELS = {
    "glm-4.5-air": ("GLM-4.5-Air", "GLM", "2025-07-28", "off"),
    "glm-4.5": ("GLM-4.5", "GLM", "2025-07-28", "off"),
    "glm-4.6": ("GLM-4.6", "GLM", "2025-09-30", "off"),
    "glm-4.7": ("GLM-4.7", "GLM", "2025-12-22", "off"),
    "glm-5": ("GLM-5", "GLM", "2026-02-12", "off"),
    "glm-5-turbo": ("GLM-5-Turbo", "GLM", "2026-03-15", "off"),
    "glm-5.1": ("GLM-5.1", "GLM", "2026-04-07", "off"),
    "glm-5.2": ("GLM-5.2", "GLM", "2026-06-16", "off"),
    "glm-5.3_low": ("GLM-5.3 (think low)", "GLM", "2026-08-19", "low"),
    "glm-5.3-flash_low": ("GLM-5.3-Flash (think low)", "GLM", "2026-08-26", "low"),
    "deepseek-v4-pro": ("DeepSeek-V4-Pro", "DeepSeek", "2026-08-13", "off"),
    "deepseek-flash": ("DeepSeek-V4.1-Flash", "DeepSeek", "2026-10-17", "off"),
    "deepseek-flash_high": ("DeepSeek-V4.1-Flash (think high)", "DeepSeek", "2026-10-17", "high"),
    "deepseek-flash__avg2": ("DeepSeek-V4.1-Flash, 2 orders", "DeepSeek", "2026-10-17", "off"),
    # OpenAI models via a relay; release dates not verified, so they are left out of the date axis.
    "gpt-5.6-luna": ("GPT-5.6-Luna", "OpenAI", None, "default"),
    "gpt-6-luna": ("GPT-6-Luna", "OpenAI", None, "default"),
    "gpt-6.1-sol": ("GPT-6.1-Sol", "OpenAI", None, "default"),
    "gpt-6.2-sol": ("GPT-6.2-Sol", "OpenAI", None, "default"),
}


# On this Zhipu account these names return byte-identical text to glm-4.5 for the same prompt
# (checked 2026-12-01 with fixed prompts; 93-97% identical yield vectors on RxnOptBench), so they are
# not distinct generations. They stay in the table, flagged, and are left out of the shared-error stats.
ALIASES_OF_GLM45 = {"glm-4.6", "glm-5", "glm-5-turbo", "glm-5.1", "glm-5.2"}


def in_subset(qid: str) -> bool:
    return int(hashlib.sha256(f"subset|{qid}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < FRAC


def find_run(base: str) -> Path | None:
    for name in (f"{base}__s0.jsonl", f"{base}__sub{int(100 * FRAC)}__s0.jsonl"):
        p = stream.PRIORS / name
        if p.exists():
            return p
    return None


def cluster_ci(vals: dict[str, list[float]], n_boot: int = 2000, seed: int = 0):
    keys = list(vals)
    sums = np.array([sum(vals[k]) for k in keys])
    cnts = np.array([len(vals[k]) for k in keys])
    mean = sums.sum() / cnts.sum()
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(keys), len(keys))
        bs.append(sums[idx].sum() / cnts[idx].sum())
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return float(mean), float(lo), float(hi)


def main(min_cov: float = 0.8):
    items = [it for it in rxnopt.load() if in_subset(it.id)]
    byid = {it.id: it for it in items}
    priors, cover = {}, {}
    for base in MODELS:
        p = find_run(base)
        if p is None:
            continue
        pr = stream.load_prior(p.stem)
        got = {q: v for q, v in pr.items() if q in byid and v and len(v) == byid[q].n}
        cover[base] = len(got) / len(items)
        if cover[base] >= min_cov:
            priors[base] = got
    common = sorted(set(byid).intersection(*[set(v) for v in priors.values()])) if priors else []
    print(f"subset {len(items)} q; models with coverage >= {min_cov}: {len(priors)}; common q: {len(common)}")
    print("coverage:", {k: round(v, 3) for k, v in cover.items()})

    # model-free structural facts per question
    med = {}
    for q in common:
        it = byid[q]
        if it.subset == "all":
            m, uniq = A.medoid(it)
            med[q] = (m, uniq)

    choices = {}
    res = {"n_subset": len(items), "n_common": len(common), "coverage": cover, "models": {}}
    for base, pr in priors.items():
        acc, util, pos1, sxy, sxx, r2den = defaultdict(list), defaultdict(list), [], 0.0, 0.0, 0.0
        medrec, acc_med, acc_nomed = [], [], []
        ch = {}
        for q in common:
            it = byid[q]
            p = prior_relative(pr[q], it.n)
            j = int(np.argmax(p))
            ch[q] = j
            acc[it.doi].append(float(j in it.answer))
            util[it.doi].append(float(it.rel[j]))
            pos1.append(j == 0)
            y = np.asarray(it.rel, float)
            yc, pc = y - y.mean(), p - p.mean()
            sxy += pc @ yc
            sxx += pc @ pc
            r2den += yc @ yc
            if q in med and med[q][1]:
                is_m = j == med[q][0]
                medrec.append(is_m)
                (acc_med if is_m else acc_nomed).append(float(j in it.answer))
        choices[base] = ch
        a = cluster_ci(acc)
        u = cluster_ci(util)
        res["models"][base] = {
            "label": MODELS[base][0], "vendor": MODELS[base][1], "release": MODELS[base][2],
            "thinking": MODELS[base][3],
            "acc": a, "util": u, "r2_within": (sxy ** 2 / sxx) / r2den if sxx > 0 else 0.0,
            "pos1_rate": float(np.mean(pos1)),
            "medoid_recovery": float(np.mean(medrec)) if medrec else None,
            "acc_when_medoid": float(np.mean(acc_med)) if acc_med else None,
            "acc_when_not_medoid": float(np.mean(acc_nomed)) if acc_nomed else None,
            "n_unique_medoid_q": len(medrec),
            "alias_of_glm45": base in ALIASES_OF_GLM45,
        }

    # baselines on the same questions
    rnd, first, medacc = defaultdict(list), defaultdict(list), defaultdict(list)
    for q in common:
        it = byid[q]
        rnd[it.doi].append(len(it.answer) / it.n)
        first[it.doi].append(float(0 in it.answer))
        if q in med:
            medacc[it.doi].append(float(med[q][0] in it.answer))
    res["baselines"] = {"random": cluster_ci(rnd), "always_first": cluster_ci(first),
                        "answer_is_first_rate": float(np.mean([0 in byid[q].answer for q in common]))}
    if medacc:
        # medoid rule on all-varying questions vs each model on the same all-varying questions
        res["baselines"]["medoid_rule_all_varying"] = cluster_ci(medacc)
        allq = [q for q in common if q in med]
        res["all_varying"] = {"n": len(allq)}
        for base in priors:
            d = defaultdict(list)
            for q in allq:
                d[byid[q].doi].append(float(choices[base][q] in byid[q].answer))
            res["models"][base]["acc_all_varying"] = cluster_ci(d)

    # shared errors, distinct models only (no aliases, no order-averaged duplicate)
    bases = [b for b in priors if b not in ALIASES_OF_GLM45 and not b.endswith("__avg2")]
    res["shared_models"] = bases
    wrong = {b: {q: choices[b][q] not in byid[q].answer for q in common} for b in bases}
    all_wrong = [q for q in common if all(wrong[b][q] for b in bases)]
    pair = {}
    for i, a_ in enumerate(bases):
        for b_ in bases[i + 1:]:
            both = [q for q in common if wrong[a_][q] and wrong[b_][q]]
            if not both:
                continue
            same = np.mean([choices[a_][q] == choices[b_][q] for q in both])
            chance = np.mean([1 / max(byid[q].n - len(byid[q].answer), 1) for q in both])
            pair[f"{a_}|{b_}"] = {"n_both_wrong": len(both), "same_wrong": float(same), "chance": float(chance)}
    indep = float(np.mean([np.prod([1 - res["models"][b]["acc"][0] for b in bases])]))
    res["shared"] = {"all_wrong_rate": len(all_wrong) / max(len(common), 1),
                     "all_wrong_if_independent": indep, "pairs": pair}
    glm = [b for b in bases if MODELS[b][1] == "GLM"]
    if glm:
        gw = [q for q in common if all(wrong[b][q] for b in glm)]
        res["shared"]["glm_all_wrong_rate"] = len(gw) / len(common)
    (OUT / "gen_axis.json").write_text(json.dumps(res, indent=1))
    write_md(res)
    plot(res)


def write_md(res):
    L = [f"# Generation axis on a fixed {int(FRAC * 100)}% question subset", "",
         f"Questions in subset: {res['n_subset']}; answered by every model: {res['n_common']}.", "",
         "| model | vendor | release | thinking | acc [95% CI] | utility | within-q R² (one global slope) | picks option 1 | design-centre recovery | acc if centre / not | acc on all-varying |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    ms = sorted(res["models"].values(), key=lambda m: (m["release"] or "9999", m["label"]))
    for m in ms:
        a, u = m["acc"], m["util"]
        av = m.get("acc_all_varying")
        L.append(f"| {m['label']}{' (= GLM-4.5 backend)' if m.get('alias_of_glm45') else ''} | {m['vendor']} | {m['release'] or '—'} | {m['thinking']} | {a[0]:.3f} [{a[1]:.3f}, {a[2]:.3f}] | "
                 f"{u[0]:.3f} | {m['r2_within']:.3f} | {m['pos1_rate']:.2f} | "
                 f"{(m['medoid_recovery'] or 0):.2f} | {(m['acc_when_medoid'] or 0):.2f} / {(m['acc_when_not_medoid'] or 0):.2f} | "
                 f"{av[0]:.3f} |" if av else "— |")
    b = res["baselines"]
    L += ["", f"Random {b['random'][0]:.3f}; always option 1 {b['always_first'][0]:.3f} (answer is option 1 in "
              f"{b['answer_is_first_rate']:.0%} of questions)."]
    if "medoid_rule_all_varying" in b:
        mr = b["medoid_rule_all_varying"]
        L.append(f"No-LLM design-centre rule on the {res['all_varying']['n']} all-varying questions: "
                 f"{mr[0]:.3f} [{mr[1]:.3f}, {mr[2]:.3f}].")
    s = res["shared"]
    L += ["", "Shared-error statistics use distinct models only: " + ", ".join(res["shared_models"]) + "."]
    L += [f"Wrong for every model: {s['all_wrong_rate']:.1%} (if errors were independent: {s['all_wrong_if_independent']:.1%})."]
    if "glm_all_wrong_rate" in s:
        L.append(f"Wrong for every GLM generation: {s['glm_all_wrong_rate']:.1%}.")
    sw = [v["same_wrong"] for v in s["pairs"].values()]
    ch = [v["chance"] for v in s["pairs"].values()]
    if sw:
        L.append(f"When two models are both wrong they pick the same wrong option {np.mean(sw):.2f} of the time "
                 f"(range {min(sw):.2f}–{max(sw):.2f}; chance {np.mean(ch):.2f}).")
    (OUT / "gen_axis.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def plot(res):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from datetime import date
    ms = [m for m in res["models"].values() if "2 orders" not in m["label"] and not m.get("alias_of_glm45")]
    if not ms:
        return
    col = {"GLM": "#3b6fb6", "DeepSeek": "#c0504d", "OpenAI": "#2e7d4f"}
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    lab0, lab2 = [], []
    for m in ms:
        mk = "s" if m["thinking"] not in ("off", "default") else "o"
        a = m["acc"]
        if m["medoid_recovery"] is not None:
            ax[2].plot([m["medoid_recovery"]], [m["acc_all_varying"][0]], mk, color=col[m["vendor"]])
            lab2.append((m["medoid_recovery"], m["acc_all_varying"][0], m["label"].split(" ")[0]))
        if not m["release"]:
            continue
        x = date.fromisoformat(m["release"])
        ax[0].errorbar([x], [a[0]], yerr=[[a[0] - a[1]], [a[2] - a[0]]], fmt=mk, color=col[m["vendor"]], capsize=2)
        lab0.append((x, a[0], m["label"].replace(" (think low)", "*").replace(" (think high)", "*")))
        ax[1].plot([x], [m["pos1_rate"]], mk, color=col[m["vendor"]])
    # (a) labels: points released within 60 days form a group; their labels are stacked evenly to the right
    from datetime import timedelta
    groups = []
    for x_, y_, t_ in sorted(lab0, key=lambda z: z[0]):
        if groups and (x_ - groups[-1][-1][0]).days <= 60:
            groups[-1].append((x_, y_, t_))
        else:
            groups.append([(x_, y_, t_)])
    for g in groups:
        g = sorted(g, key=lambda z: z[1])
        y0 = sum(z[1] for z in g) / len(g)
        for k, (x_, y_, t_) in enumerate(g):
            ty = y0 + (k - (len(g) - 1) / 2) * 0.013
            ax[0].annotate(t_, (x_, y_), xytext=(max(z[0] for z in g) + timedelta(days=12), ty), textcoords="data",
                           fontsize=6, va="center", arrowprops=dict(arrowstyle="-", lw=0.3, color="grey"))
    # (c) label only points outside the dense cluster; colours identify the vendor (legend in b)
    for x_, y_, t_ in lab2:
        if x_ < 0.5:
            ax[2].annotate(t_, (x_, y_), fontsize=6, xytext=(5, 4), textcoords="offset points")
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], marker="o", ls="", color=c, label=v) for v, c in col.items()]
    handles.append(Line2D([], [], marker="s", ls="", color="grey", label="thinking mode"))
    b = res["baselines"]
    ax[0].axhline(b["random"][0], ls=":", color="grey", lw=1, label="random")
    ax[0].set_title("(a)", loc="left", fontsize=9)
    ax[0].set_ylabel("accuracy")
    ax[0].legend(fontsize=7)
    ax[1].axhline(res["baselines"]["answer_is_first_rate"], ls=":", color="grey", lw=1, label="answer is option 1")
    ax[1].set_title("(b)", loc="left", fontsize=9)
    ax[1].set_ylabel("share of choices = option 1")
    ax[1].legend(handles=handles + [ax[1].get_lines()[-1]], fontsize=6, loc="upper right")
    if "medoid_rule_all_varying" in b:
        ax[2].axhline(b["medoid_rule_all_varying"][0], ls="--", color="k", lw=1, label="no-LLM design-centre rule")
        ax[2].legend(fontsize=7)
    ax[2].set_xlabel("design-centre recovery")
    ax[2].set_ylabel("accuracy, all-varying")
    ax[2].set_title("(c)", loc="left", fontsize=9)
    for a_ in ax[:2]:
        a_.tick_params(axis="x", labelrotation=30, labelsize=7)
    fig.tight_layout()
    fig.savefig(OUT / "fig_gen_axis.png", dpi=160)


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.8)
