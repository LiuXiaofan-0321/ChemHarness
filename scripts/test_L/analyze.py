"""Test L analysis (research/prereg/similarity_vs_structure_prereg.md section L; research/prereg/test_L_addendum.md).

Reads runs/test_L/{questions.json, models.json, llm__<backbone>.jsonl} (per-question, git-ignored) and writes the
aggregates runs/results/test_L/results.json and results.md (no question text, no per-question rows).

Scoring. A question's correct set = its options with relative response >= 0.95 on the target; chance = share of correct
options. Stratum (no LLM): 'suffices' if the NN-copy option is correct, else 'misleads'. Copy = the answer equals the
NN-copy option (chance copy rate = 1 / number of options).
Statistics. Equal weight per table; stratified target bootstrap (4,000 resamples, numpy default_rng(20261204); draws
made in a fixed order: setting Z by table, Z by table x stratum, then R likewise); percentile 95% CIs; two-sided
p = min(1, 2 min(P*(m <= 0), P*(m >= 0))). L-P2 (and every stratum-wise quantity) resamples within table x stratum
cells, so stratum sizes are fixed; tables lacking either stratum drop out of the pooled gap. Holm over the three primary
backbones within each test; DeepSeek-Flash is descriptive (no Holm).
Usage: .venv/bin/python -I scripts/test_L/analyze.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
QDIR = ROOT / "runs" / "test_L"
RES = ROOT / "runs" / "results" / "test_L"
OUT_JSON, OUT_MD = RES / "results.json", RES / "results.md"
TABLES = ("H1", "H2", "H3", "K", "C")
SETTINGS = ("Z", "R")
PRIMARY = ("glm-4.5-air", "glm-4.7", "gpt-6-luna")
DESCRIPTIVE = ("deepseek-flash",)
MODEL_ARMS = ("nn_copy", "knn_mean", "arc_all", "arc_3", "cgp")
LABEL = {"llm_knowledge": "LLM-knowledge", "llm_retrieval": "LLM-retrieval", "nn_copy": "NN-copy",
         "knn_mean": "kNN-mean", "arc_all": "ARC-GP (all sources)", "arc_3": "ARC-GP (3 sources)",
         "cgp": "Contextual GP (all sources)", "arc_llm_tb": "ARC-GP + LLM tie-break", "chance": "chance"}
SEED, NB, HIT = 20261204, 4000, 0.95
STRATA = ("suffices", "misleads")


# ================================================================================================ loading
def load():
    Q = json.loads((QDIR / "questions.json").read_text())["questions"]
    M = {r["qid"]: r for r in json.loads((QDIR / "models.json").read_text())["rows"]}
    L = {}
    for b in PRIMARY + DESCRIPTIVE:
        p = QDIR / f"llm__{b}.jsonl"
        if p.exists():
            L[b] = {(r["qid"], r["setting"], r["arm"]): r for r in map(json.loads, p.read_text().splitlines())}
    return Q, M, L


def records(Q, M, L) -> dict:
    """Per setting: list of per-question dicts with correctness / relative response / copy flags of every arm."""
    out = {s: [] for s in SETTINGS}
    model_err = {a: 0 for a in MODEL_ARMS}
    for q in Q:
        m = M[q["qid"]]
        for a in MODEL_ARMS:
            model_err[a] += int(a in m["errors"])
        for s in SETTINGS:
            if q["options"][s] is None:
                continue
            rel = np.asarray(q["rel"][s])
            n = len(rel)
            corr = rel >= HIT
            nn = m["res"]["nn_copy"][s]["pick"]
            rec = {"qid": q["qid"], "table": q["table"], "n": n, "chance": float(corr.mean()),
                   "stratum": "suffices" if corr[nn] else "misleads", "nn": nn, "arms": {}}

            def put(name, k):
                rec["arms"][name] = {"correct": float(corr[k]), "rel": float(rel[k]), "copy": float(k == nn),
                                     "pick": int(k)}

            for a in MODEL_ARMS:
                put(a, m["res"][a][s]["pick"] if a in m["res"] and s in m["res"][a] else 0)   # failed fit -> option 1
            rec["arc_tied"] = len(m["res"]["arc_all"][s]["tied"]) if "arc_all" in m["res"] else 1
            for b, R in L.items():
                for arm in ("knowledge", "retrieval"):
                    put(f"{b}|llm_{arm}", R[(q["qid"], s, arm)]["choice"])
                # ARC-GP + LLM tie-break (descriptive): ties of ARC-GP (all sources) broken by the LLM-retrieval yields
                tied = m["res"]["arc_all"][s]["tied"] if "arc_all" in m["res"] else [0]
                rr = R[(q["qid"], s, "retrieval")]
                k = tied[0]
                if len(tied) > 1:
                    if rr["yields"] is not None:
                        ys = np.asarray(rr["yields"])[tied]
                        k = tied[int(np.flatnonzero(ys >= ys.max() - 1e-9)[0])]
                    elif rr["choice"] in tied:
                        k = rr["choice"]
                put(f"{b}|arc_llm_tb", k)
            out[s].append(rec)
    return out, model_err


# ================================================================================================ bootstrap
class Boot:
    """Stratified bootstrap indices for one setting: by table, and by table x stratum."""

    def __init__(self, recs: list, rng):
        self.recs = recs
        self.tab = {t: np.array([i for i, r in enumerate(recs) if r["table"] == t]) for t in TABLES}
        self.tab = {t: v for t, v in self.tab.items() if len(v)}
        self.idx_t = {t: v[rng.integers(0, len(v), (NB, len(v)))] for t, v in self.tab.items()}
        self.cell = {}
        for t in TABLES:
            for st in STRATA:
                v = np.array([i for i, r in enumerate(recs) if r["table"] == t and r["stratum"] == st])
                self.cell[(t, st)] = v
        self.idx_c = {k: (v[rng.integers(0, len(v), (NB, len(v)))] if len(v) else None) for k, v in self.cell.items()}

    # ---------------------------------------------------------------- pooled means
    def mean(self, v: np.ndarray, tables=None) -> dict:
        """Equal-weight-per-table mean of per-question values v, with bootstrap CI / p (p of mean = 0)."""
        tables = [t for t in (tables or self.tab) if t in self.tab]
        est = float(np.mean([v[self.tab[t]].mean() for t in tables]))
        bs = np.mean([v[self.idx_t[t]].mean(1) for t in tables], 0)
        return _summ(est, bs, {t: float(v[self.tab[t]].mean()) for t in tables},
                     {t: len(self.tab[t]) for t in tables})

    def stratum_mean(self, v: np.ndarray, st: str) -> dict:
        tables = [t for t in TABLES if self.idx_c.get((t, st)) is not None]
        if not tables:
            return {"est": None, "n_tables": 0}
        est = float(np.mean([v[self.cell[(t, st)]].mean() for t in tables]))
        bs = np.mean([v[self.idx_c[(t, st)]].mean(1) for t in tables], 0)
        return _summ(est, bs, {t: float(v[self.cell[(t, st)]].mean()) for t in tables},
                     {t: len(self.cell[(t, st)]) for t in tables})

    def gap_diff(self, v: np.ndarray) -> dict:
        """mean_suffices(v) - mean_misleads(v), per table, equal weight over tables with both strata."""
        tables = [t for t in TABLES if self.idx_c.get((t, "suffices")) is not None
                  and self.idx_c.get((t, "misleads")) is not None]
        if not tables:
            return {"est": None, "n_tables": 0}
        per = {t: float(v[self.cell[(t, "suffices")]].mean() - v[self.cell[(t, "misleads")]].mean()) for t in tables}
        bs = np.mean([v[self.idx_c[(t, "suffices")]].mean(1) - v[self.idx_c[(t, "misleads")]].mean(1)
                      for t in tables], 0)
        return _summ(float(np.mean(list(per.values()))), bs, per,
                     {t: [len(self.cell[(t, "suffices")]), len(self.cell[(t, "misleads")])] for t in tables})


def _summ(est, bs, per, n) -> dict:
    p = 1.0 if np.all(bs == 0) and est == 0 else float(min(1.0, 2 * min((bs <= 0).mean(), (bs >= 0).mean())))
    return {"est": est, "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "p": p,
            "per_table": per, "n": n, "n_tables": len(per)}


def holm(ps: list) -> list:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    run, out = 0.0, [1.0] * len(ps)
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


# ================================================================================================ analysis
def analyse() -> dict:
    Q, M, L = load()
    recs, model_err = records(Q, M, L)
    rng = np.random.default_rng(SEED)
    boots = {s: Boot(recs[s], rng) for s in SETTINGS}
    backbones = [b for b in PRIMARY + DESCRIPTIVE if b in L]
    res = {"backbones": backbones, "primary_backbones": [b for b in PRIMARY if b in L],
           "model_fit_errors": model_err, "settings": {}}
    for s in SETTINGS:
        R_, B = recs[s], boots[s]
        V = lambda name, key="correct": np.array([r["arms"][name][key] for r in R_])   # noqa: E731
        S = {"n_questions": {t: int(len(B.tab.get(t, []))) for t in TABLES},
             "n_options_mean": {t: float(np.mean([r["n"] for r in R_ if r["table"] == t])) for t in TABLES},
             "strata": {t: {st: int(len(B.cell[(t, st)])) for st in STRATA} for t in TABLES},
             "chance": B.mean(np.array([r["chance"] for r in R_])),
             "chance_by_stratum": {st: B.stratum_mean(np.array([r["chance"] for r in R_]), st) for st in STRATA},
             "chance_copy": B.mean(np.array([1.0 / r["n"] for r in R_])),
             "arms": {}, "tests": {}}
        S["strata"]["total"] = {st: int(sum(S["strata"][t][st] for t in TABLES)) for st in STRATA}
        arm_names = list(MODEL_ARMS) + [f"{b}|{a}" for b in backbones for a in ("llm_knowledge", "llm_retrieval",
                                                                                 "arc_llm_tb")]
        for a in arm_names:
            S["arms"][a] = {"acc": B.mean(V(a)), "rel_chosen": B.mean(V(a, "rel")), "copy": B.mean(V(a, "copy")),
                            "acc_by_stratum": {st: B.stratum_mean(V(a), st) for st in STRATA},
                            "copy_by_stratum": {st: B.stratum_mean(V(a, "copy"), st) for st in STRATA},
                            "gap": B.gap_diff(V(a))}
        S["arc_all_ties"] = {"questions_with_tie": int(sum(r.get("arc_tied", 1) > 1 for r in R_)),
                             "max_tied": int(max([r.get("arc_tied", 1) for r in R_] or [1]))}
        # tests
        T = {}
        for b in backbones:
            lr = V(f"{b}|llm_retrieval")
            T[b] = {
                "L-P1": B.mean(V("arc_all") - lr),
                "L-P2": B.gap_diff(lr - V("arc_all")),
                "arc3_minus_retrieval": B.mean(V("arc_3") - lr),
                "cgp_minus_retrieval": B.mean(V("cgp") - lr),
                "retrieval_minus_knowledge": B.mean(lr - V(f"{b}|llm_knowledge")),
                "copy_retrieval_minus_arc": B.mean(V(f"{b}|llm_retrieval", "copy") - V("arc_all", "copy")),
                "copy_retrieval_minus_chance": B.mean(V(f"{b}|llm_retrieval", "copy") -
                                                      np.array([1.0 / r["n"] for r in R_])),
                "rel_arc_minus_retrieval": B.mean(V("arc_all", "rel") - V(f"{b}|llm_retrieval", "rel")),
                "tiebreak_minus_arc": B.mean(V(f"{b}|arc_llm_tb") - V("arc_all")),
                "llm_gap_retrieval": B.gap_diff(lr), "llm_gap_knowledge": B.gap_diff(V(f"{b}|llm_knowledge")),
            }
        T["_model"] = {"arc_gap": B.gap_diff(V("arc_all")), "arc3_gap": B.gap_diff(V("arc_3")),
                       "cgp_gap": B.gap_diff(V("cgp")), "knn_gap": B.gap_diff(V("knn_mean")),
                       "arc_minus_nn": B.mean(V("arc_all") - V("nn_copy")),
                       "arc_minus_knn": B.mean(V("arc_all") - V("knn_mean")),
                       "arc_minus_cgp": B.mean(V("arc_all") - V("cgp")),
                       "arc_minus_arc3": B.mean(V("arc_all") - V("arc_3"))}
        prim = [b for b in PRIMARY if b in T]
        for test in ("L-P1", "L-P2", "arc3_minus_retrieval"):
            ok = [b for b in prim if T[b][test].get("est") is not None]
            for b, q in zip(ok, holm([T[b][test]["p"] for b in ok])):
                T[b][test]["p_holm"] = q
                T[b][test]["holds"] = bool(T[b][test]["est"] > 0 and q < 0.05)
        S["tests"] = T
        res["settings"][s] = S
    # parse failures / tokens
    pf = {}
    for b, R in L.items():
        pf[b] = {}
        for s in SETTINGS:
            for a in ("knowledge", "retrieval"):
                rs = [r for (qid, s2, a2), r in R.items() if s2 == s and a2 == a]
                pf[b][f"{a}_{s}"] = {"n": len(rs), "yields_unparsed": int(sum(not r["parse_yields_ok"] for r in rs)),
                                     "best_unparsed": int(sum(not r["parse_best_ok"] for r in rs)),
                                     "both_unparsed": int(sum(not r["parse_yields_ok"] and not r["parse_best_ok"]
                                                              for r in rs))}
        pf[b]["prompt_tokens"] = int(sum(int((r["usage"] or {}).get("prompt_tokens") or 0) for r in R.values()))
        pf[b]["completion_tokens"] = int(sum(int((r["usage"] or {}).get("completion_tokens") or 0) for r in R.values()))
        pf[b]["model_reported"] = sorted({str(r["model_reported"]) for r in R.values()})
    res["llm_parse"] = pf
    return res


# ================================================================================================ report
def ci(e, pct=True, sign=False) -> str:
    if e is None or e.get("est") is None:
        return "-"
    f = (lambda x: f"{100 * x:+.1f}") if sign else (lambda x: f"{100 * x:.1f}")
    if not pct:
        f = (lambda x: f"{x:+.3f}") if sign else (lambda x: f"{x:.3f}")
    return f"{f(e['est'])} [{f(e['ci'][0])}, {f(e['ci'][1])}]"


def write_md(res: dict):
    bb = res["backbones"]
    L = ["# Test L: LLMs vs ARC-GP on the five held-out tables (run once)", "",
         "Generated by `scripts/test_L/analyze.py` from the per-question records (git-ignored) under "
         "`runs/results/test_L/manifest.txt`. Pre-registration: `research/prereg/similarity_vs_structure_prereg.md` "
         "§L; rules: `research/prereg/test_L_addendum.md`. Accuracy = share of questions whose answer has relative "
         "response >= 0.95 on the target, in %. Pooled = equal weight per table. 95% CIs and two-sided p from the "
         "stratified target bootstrap (4,000). Holm over GLM-4.5-Air, GLM-4.7, GPT-6-Luna within each test; "
         "DeepSeek-Flash is descriptive.", ""]
    for s in SETTINGS:
        S = res["settings"][s]
        name = "Z (no target rows)" if s == "Z" else "R (4 target rows)"
        L += [f"## Setting {name}", "",
              "| table | questions | options (mean) | chance % | similarity suffices | similarity misleads |",
              "|---|---|---|---|---|---|"]
        for t in TABLES:
            L.append(f"| {t} | {S['n_questions'][t]} | {S['n_options_mean'][t]:.1f} | "
                     f"{100 * S['chance']['per_table'][t]:.1f} | {S['strata'][t]['suffices']} | "
                     f"{S['strata'][t]['misleads']} |")
        L.append(f"| pooled | {sum(S['n_questions'].values())} | - | {ci(S['chance'])} | "
                 f"{S['strata']['total']['suffices']} | {S['strata']['total']['misleads']} |")
        L += ["", f"Chance copy rate (1/options): {ci(S['chance_copy'])}. Chance by stratum: suffices "
              f"{ci(S['chance_by_stratum']['suffices'])}, misleads {ci(S['chance_by_stratum']['misleads'])}. "
              f"ARC-GP (all sources) questions with tied posterior means: {S['arc_all_ties']['questions_with_tie']}.",
              "", "### Accuracy (%) per arm", "",
              "| arm | " + " | ".join(TABLES) + " | pooled [95% CI] | suffices | misleads | gap (suff - mis) | "
              "copy rate | rel. response of choice |", "|---|" + "---|" * (len(TABLES) + 6)]
        for a, e in S["arms"].items():
            b, _, arm = a.rpartition("|")
            lab = (f"{b} {LABEL[arm]}" if b else LABEL[arm])
            L.append(f"| {lab} | " + " | ".join(f"{100 * e['acc']['per_table'][t]:.1f}" for t in TABLES) +
                     f" | {ci(e['acc'])} | {ci(e['acc_by_stratum']['suffices'])} | "
                     f"{ci(e['acc_by_stratum']['misleads'])} | {ci(e['gap'], sign=True)} | {ci(e['copy'])} | "
                     f"{ci(e['rel_chosen'], pct=False)} |")
        L += ["", "### Tests", "", "| backbone | test | estimate (pp) [95% CI] | p | Holm p | holds | per table (pp) |",
              "|---|---|---|---|---|---|---|"]
        for b in bb:
            for test, lab in (("L-P1", "L-P1: ARC-GP(all) - LLM-retrieval"),
                              ("L-P2", "L-P2: gap(LLM-retrieval) - gap(ARC-GP)"),
                              ("arc3_minus_retrieval", "ARC-GP(3) - LLM-retrieval"),
                              ("cgp_minus_retrieval", "CGP - LLM-retrieval"),
                              ("retrieval_minus_knowledge", "LLM-retrieval - LLM-knowledge"),
                              ("copy_retrieval_minus_arc", "copy rate: LLM-retrieval - ARC-GP"),
                              ("copy_retrieval_minus_chance", "copy rate: LLM-retrieval - chance"),
                              ("tiebreak_minus_arc", "ARC-GP + LLM tie-break - ARC-GP")):
                e = S["tests"][b][test]
                if e.get("est") is None:
                    continue
                L.append(f"| {b} | {lab} | {ci(e, sign=True)} | {e['p']:.4f} | "
                         f"{e['p_holm']:.4f} | {e['holds']} | " if "p_holm" in e else
                         f"| {b} | {lab} | {ci(e, sign=True)} | {e['p']:.4f} | - | - | ")
                L[-1] += ", ".join(f"{t} {100 * v:+.1f}" for t, v in e["per_table"].items()) + " |"
            e = S["tests"][b]["rel_arc_minus_retrieval"]
            L.append(f"| {b} | rel. response: ARC-GP - LLM-retrieval | {ci(e, pct=False, sign=True)} | {e['p']:.4f} | - "
                     f"| - | " + ", ".join(f"{t} {v:+.3f}" for t, v in e["per_table"].items()) + " |")
        mt = S["tests"]["_model"]
        L += ["", "Model-only contrasts (pp): " + "; ".join(
            f"{k} {ci(v, sign=True)} (p {v['p']:.3f})" for k, v in mt.items() if v.get("est") is not None), ""]
    L += ["## LLM parsing and usage", "", "| backbone | call kind | n | yields unparsed | best unparsed | both |",
          "|---|---|---|---|---|---|"]
    for b, d in res["llm_parse"].items():
        for k, v in d.items():
            if isinstance(v, dict):
                L.append(f"| {b} | {k} | {v['n']} | {v['yields_unparsed']} | {v['best_unparsed']} | {v['both_unparsed']} |")
        L.append(f"| {b} | tokens | prompt {d['prompt_tokens']} / completion {d['completion_tokens']} | "
                 f"model reported: {', '.join(d['model_reported'])} | | |")
    L += ["", f"Model-fit errors (arm answers option 1 on failure): {res['model_fit_errors']}."]
    if res.get("deviations"):
        L += ["", "## Deviations / disclosures", ""] + [f"- {x}" for x in res["deviations"]]
    OUT_MD.write_text("\n".join(L) + "\n")


DEVIATIONS: list = []


def main():
    res = analyse()
    res["deviations"] = DEVIATIONS
    RES.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(res, indent=1))
    write_md(res)
    print(OUT_MD.read_text())


if __name__ == "__main__":
    sys.exit(main())
