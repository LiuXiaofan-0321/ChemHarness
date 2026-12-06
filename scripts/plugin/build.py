"""Build the plug-in experiment's inputs (CPU only, no LLM calls): plug-in scores and every LLM prompt.

RxnOptBench v0.2.6 precedent subsets (850 single-varying + 310 all-varying questions):
  plug-in  = ARC-GP-static without LLM (`acc_arc:nollm` of scripts/arcgp/static.py), with the hyperparameters that
             script selected on the development papers (runs/results/arcgp/static.md); scores = P(best).
  A0       = the question without the measured rows; A1 = with the rows (the benchmark's prompt); A2 = A1 + card.
Held-out tables (tests L and L2, nine tables; settings Z and R):
  plug-in  = ARC-GP on all sources, frozen per-option scores from runs/test_L{,2}/models.json.
  A0       = the 'knowledge' prompt; A1 = the 'retrieval' prompt (3 most similar sources); A2 = A0 + card.
Every prompt in the original and the reversed option order.

Outputs (git-ignored): runs/plugin/plugin_scores.jsonl, runs/plugin/prompts.jsonl, runs/plugin/plugin_inputs.tar.gz
(prompts + the GPU kit's checksum file); aggregates and sha256 in runs/results/plugin/build_summary.json.
Usage: .venv/bin/python -I scripts/plugin/build.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tarfile
from collections import Counter

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np  # noqa: E402

from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts", ROOT / "scripts" / "plugin", ROOT / "scripts" / "arcgp"):
    sys.path.insert(0, str(_p))

from chemharness import arcgp_static as S  # noqa: E402
from chemharness import rxnopt, stream  # noqa: E402
from chemharness.design import DesignCompiler  # noqa: E402

import common as C  # noqa: E402

SUBSETS = ("single_ref", "all_ref")
DEV_FRAC = 0.30                                      # = scripts/arcgp/static.py
# ARC-GP-static 'nollm|pbest' hyperparameters selected on the development papers (runs/results/arcgp/static.md)
CFG = {"single_ref": S.StaticConfig(scope="table", centre="table", s=20.0, sigma=1.0, gate=0.0, beta=100.0,
                                    decision="pbest", n_samples=4000),
       "all_ref": S.StaticConfig(scope="question", centre="table", s=5.0, sigma=10.0, gate=0.0, beta=100.0,
                                 decision="pbest", n_samples=4000)}
HELDOUT = (("L", ROOT / "runs" / "test_L"), ("L2", ROOT / "runs" / "test_L2"))
ALL5 = ("deepseek-flash", "glm-4.5-air", "glm-4.7", "gpt-6.2-sol", "gpt-6-luna")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def dev_papers(items) -> set:
    papers = stream.order_papers(sorted({it.doi for it in items}), stream.paper_dates(), "date")
    return set(papers[: int(round(DEV_FRAC * len(papers)))])


def familiarity() -> dict:
    """Question id -> number of the five API backbones that answer correctly without the rows."""
    k = Counter()
    for m in ALL5:
        for sub in SUBSETS:
            for ln in (ROOT / "runs" / "seam_static" / f"records__{m}__{sub}.jsonl").read_text().splitlines():
                r = json.loads(ln)
                k[r["id"]] += int(r["acc_prior"])
    return dict(k)


def prompts_for(src: str, qid: str, setting: str, n: int, users: dict) -> list:
    """users: arm -> user text with 'Option k' labels (without instruction). Two orders per arm."""
    out = []
    for arm, (text, card_fn) in users.items():
        for order in ("fwd", "rev"):
            perm = list(range(n)) if order == "fwd" else list(range(n))[::-1]
            body = C.relabel(text, perm)
            if card_fn is not None:
                body += "\n\n" + card_fn(perm)
            user = body + "\n\n" + C.instruction(n)
            out.append({"pid": f"{src}|{qid}|{setting}|{arm}|{order}", "src": src, "qid": qid, "setting": setting,
                        "arm": arm, "order": order, "n": n, "perm": perm, "messages": C.messages(user)})
    return out


def build_rxnopt(fam: dict):
    items = rxnopt.load(SUBSETS)
    dev = dev_papers(items)
    comp = DesignCompiler()
    plug, prompts = [], []
    acc = {s: [] for s in SUBSETS}
    for sub in SUBSETS:
        for k, it in enumerate([x for x in items if x.subset == sub]):     # seed k as in scripts/arcgp/static.py
            cfg = CFG[sub]
            dq = comp.compile(it) if cfg.scope == "question" else S.compile_question(it, cfg.scope, comp)
            sq = S.StaticQuestion.from_design(dq)
            sc = S.ARCGPStatic(cfg).scores(sq, seed=k)
            pb = np.asarray(sc["pbest"], float)
            ans = np.zeros(it.n, bool)
            ans[list(it.answer)] = True
            T = S.tied_sets(pb, 1e-12)[0]
            acc[sub].append(float((T & ans).sum() / T.sum()))
            plug.append({"src": "rxnopt", "qid": it.id, "setting": "-", "subset": sub, "paper": it.doi,
                         "split": "dev" if it.doi in dev else "test", "n": it.n, "score": pb.tolist(),
                         "mean": np.asarray(sc["mean"], float).tolist(), "tied": np.flatnonzero(T).tolist(),
                         "rel": [float(x) for x in it.rel], "answer": sorted(int(a) for a in it.answer),
                         "fam_k": fam.get(it.id)})
            a0 = rxnopt.render_question(it, with_refs=False)
            a1 = rxnopt.render_question(it, with_refs=True)
            prompts += prompts_for("rxnopt", it.id, "-", it.n, {
                "A0": (a0, None), "A1": (a1, None),
                "A2": (a1, lambda perm, pb=pb: C.card(pb, perm, "rxnopt"))})
    return plug, prompts, {s: float(np.mean(v)) for s, v in acc.items()}


def build_heldout():
    plug, prompts, n_err = [], [], 0
    for src, qdir in HELDOUT:
        Q = json.loads((qdir / "questions.json").read_text())["questions"]
        M = {r["qid"]: r for r in json.loads((qdir / "models.json").read_text())["rows"]}
        for q in Q:
            m = M[q["qid"]]
            for s in ("Z", "R"):
                if q["options"][s] is None:
                    continue
                rel = [float(x) for x in q["rel"][s]]
                n = len(rel)
                arc = m["res"].get("arc_all", {}).get(s)
                if arc is None:                         # failed fit: as scripts/test_L/analyze.py (pick option 1)
                    n_err += 1
                    score, pick = [0.0] * n, 0
                else:
                    score, pick = [float(x) for x in arc["score"]], int(arc["pick"])
                nn = int(m["res"]["nn_copy"][s]["pick"])
                plug.append({"src": src, "qid": q["qid"], "setting": s, "table": q["table"], "n": n, "score": score,
                             "pick": pick, "rel": rel, "nn": nn,
                             "stratum": "suffices" if rel[nn] >= 0.95 else "misleads"})
                msg = q["messages"]
                k_user = C.strip_instruction(msg[f"knowledge_{s}"][1]["content"])
                r_user = C.strip_instruction(msg[f"retrieval_{s}"][1]["content"])
                prompts += prompts_for(src, q["qid"], s, n, {
                    "A0": (k_user, None), "A1": (r_user, None),
                    "A2": (k_user, lambda perm, sc=score: C.card(sc, perm, "heldout"))})
    return plug, prompts, n_err


def write_jsonl(p: Path, rows: list):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    C.RAW.mkdir(parents=True, exist_ok=True)
    (C.RAW / ".gitignore").write_text("*\n!.gitignore\n")
    C.RES.mkdir(parents=True, exist_ok=True)
    fam = familiarity()
    p1, q1, acc = build_rxnopt(fam)
    p2, q2, n_err = build_heldout()
    write_jsonl(C.PLUGIN, p1 + p2)
    write_jsonl(C.PROMPTS, q1 + q2)
    pids = [r["pid"] for r in q1 + q2]
    assert len(pids) == len(set(pids))
    chars = np.array([sum(len(m["content"]) for m in r["messages"]) for r in q1 + q2])
    with tarfile.open(C.RAW / "plugin_inputs.tar.gz", "w:gz") as tf:
        tf.add(C.PROMPTS, arcname="plugin_inputs/prompts.jsonl")
    summ = {
        "prompts": len(pids), "prompts_by_src": dict(Counter(r["src"] for r in q1 + q2)),
        "questions_by_src_setting": dict(Counter(f"{r['src']}|{r['setting']}" for r in p1 + p2)),
        "heldout_failed_fits": n_err,
        "rxnopt_plugin_expected_acc": acc,
        "rxnopt_split_counts": dict(Counter(r["split"] for r in p1)),
        "rxnopt_familiarity": dict(Counter("familiar" if (r["fam_k"] or 0) >= 4 else
                                           ("unfamiliar" if r["fam_k"] == 0 else "mixed") for r in p1)),
        "heldout_strata_Z": dict(Counter(f"{r['table']}|{r['stratum']}" for r in p2 if r["setting"] == "Z")),
        "prompt_chars": {"mean": float(chars.mean()), "p95": float(np.percentile(chars, 95)), "max": int(chars.max())},
        "sha256": {"prompts.jsonl": sha(C.PROMPTS), "plugin_scores.jsonl": sha(C.PLUGIN),
                   "plugin_inputs.tar.gz": sha(C.RAW / "plugin_inputs.tar.gz")},
    }
    (C.RES / "build_summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
