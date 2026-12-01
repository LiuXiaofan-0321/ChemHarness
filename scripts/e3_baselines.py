"""E3: prompt-based memory baselines on the frozen-test protocol.

For each split (rotating held-out transformation classes) the memory pool is the write-stream
papers with their revealed screening outcomes. Every held-out question (H_near + H_far) is
answered by:
  rag_bm25     4 most similar past questions (BM25 on question text) with outcomes in the prompt
  rag_chem     4 past questions chosen by chemistry: same transformation class first, then
               overlap of reagent identities (Jaccard), with outcomes
  longctx      as many past questions as fit ~24k tokens (fixed date order -> prompt-cache hits)
  sc5          5 stateless samples at temperature 0.7, yields averaged (no memory, extra compute)
  insights     ReasoningBank-style: after each write paper the model writes 1-3 lessons from its
               stateless answers vs the outcomes; the 5 most relevant lessons go in the prompt
Outputs runs/e3/<model>/<method>__split<k>.jsonl (one record per question).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chemharness import rxnopt, stream  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402
from chemharness.ledger import prior_relative  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs" / "e3"
SYS = {"role": "system", "content": "You are an expert synthetic organic chemist."}


def tok(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


def render_past(it: rxnopt.Item) -> str:
    lines = ["Reactants: " + "; ".join(c for c, _ in it.reactants),
             "Product: " + "; ".join(c for c, _ in it.products),
             f"Varied: {', '.join(it.varying_keys)}"]
    for j, o in enumerate(it.options):
        desc = "; ".join(f"{k} = {' + '.join(c for c, _ in v)}" for k, v in o.items())
        lines.append(f"  {desc} -> relative outcome {round(100 * it.rel[j])}")
    return "\n".join(lines)


def answer_messages(it, memory_block: str | None, header: str) -> list[dict]:
    q = rxnopt.render_question(it) + "\n\n" + rxnopt.PRIOR_INSTR % it.n
    if memory_block:
        content = f"{header}\n\n{memory_block}\n\n=== New question ===\n{q}"
    else:
        content = q
    return [SYS, {"role": "user", "content": content}]


def parse(text, n):
    d = extract_json(text)
    if not d or not isinstance(d.get("yields"), list) or len(d["yields"]) != n:
        return None
    try:
        return [float(v) for v in d["yields"]]
    except (TypeError, ValueError):
        return None


def ident_keys(it) -> set:
    ks = set()
    for o in it.options:
        for k, vs in o.items():
            for c, s in vs:
                ks.add(s or re.sub(r"[^a-z0-9]+", " ", c.lower()).strip())
    return ks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--methods", nargs="+", default=["rag_bm25", "rag_chem", "longctx", "sc5", "insights"])
    ap.add_argument("--splits", nargs="+", type=int, default=[0, 1, 2])
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--longctx_tokens", type=int, default=24000)
    ap.add_argument("--workers", type=int, default=0)
    args = ap.parse_args()

    items = rxnopt.load(("single", "all"))
    by_paper = defaultdict(list)
    for it in items:
        by_paper[it.doi].append(it)
    dates = stream.paper_dates()
    splits = stream.make_splits(items)
    llm = LLM()
    mtag = args.model.replace(":", "_")
    (OUT / mtag).mkdir(parents=True, exist_ok=True)
    prior_tag = f"{mtag}__s0"
    prior = stream.load_prior(prior_tag) if (stream.PRIORS / f"{prior_tag}.jsonl").exists() else {}

    for k in args.splits:
        sp = splits[k]
        mem = [it for p in stream.order_papers(sp.write, dates, "date") for it in by_paper[p]]
        test = [it for p in sp.near + sp.far for it in by_paper[p]]
        hset = {p: ("near" if p in set(sp.near) else "far") for p in sp.near + sp.far}
        mem_text = [render_past(m) for m in mem]
        bm25 = BM25Okapi([tok(rxnopt.render_question(m)) for m in mem])
        mem_keys = [ident_keys(m) for m in mem]

        for method in args.methods:
            jobs = []
            if method == "rag_bm25":
                for it in test:
                    sc = bm25.get_scores(tok(rxnopt.render_question(it)))
                    top = np.argsort(-sc)[: args.k]
                    block = "\n\n".join(f"[Past experiment {i+1}]\n{mem_text[t]}" for i, t in enumerate(top))
                    jobs.append(dict(messages=answer_messages(it, block, "Outcomes of earlier screening experiments (may or may not be relevant):"),
                                     tag="e3_rag_bm25", max_tokens=1500, temperature=0.0))
            elif method == "rag_chem":
                for it in test:
                    kk = ident_keys(it)
                    def score(i):
                        same = mem[i].tax.get("primary") == it.tax.get("primary")
                        jac = len(kk & mem_keys[i]) / max(len(kk | mem_keys[i]), 1)
                        return (same, jac)
                    top = sorted(range(len(mem)), key=score, reverse=True)[: args.k]
                    block = "\n\n".join(f"[Past experiment {i+1}]\n{mem_text[t]}" for i, t in enumerate(top))
                    jobs.append(dict(messages=answer_messages(it, block, "Outcomes of earlier screening experiments on chemically related reactions:"),
                                     tag="e3_rag_chem", max_tokens=1500, temperature=0.0))
            elif method == "longctx":
                budget = args.longctx_tokens * 3.5
                blocks, used = [], 0
                for t in mem_text:  # fixed date order -> identical prefix for every test question
                    if used + len(t) > budget:
                        break
                    blocks.append(t)
                    used += len(t)
                block = "\n\n".join(f"[Past experiment {i+1}]\n{t}" for i, t in enumerate(blocks))
                for it in test:
                    jobs.append(dict(messages=answer_messages(it, block, "Outcomes of all earlier screening experiments, oldest first:"),
                                     tag="e3_longctx", max_tokens=1500, temperature=0.0))
            elif method == "sc5":
                for it in test:
                    for s in range(5):
                        jobs.append(dict(messages=rxnopt.prior_messages(it), tag="e3_sc5", max_tokens=1500,
                                         temperature=0.7, seed=100 + s))
            elif method == "insights":
                # write phase: one lesson-writing call per write paper (stateless answers vs outcomes)
                ljobs, lpapers = [], []
                for p in stream.order_papers(sp.write, dates, "date"):
                    parts = []
                    for it in by_paper[p][:6]:
                        pr = prior.get(it.id)
                        pr_s = ", ".join(str(round(x)) for x in pr) if pr else "n/a"
                        parts.append(render_past(it) + f"\n  (your earlier yield estimates in option order: {pr_s})")
                    msg = ("Below are screening experiments with their observed relative outcomes and your earlier "
                           "estimates. Write 1-3 short, general, reusable lessons about reaction-condition selection "
                           "that would have improved your estimates (chemistry reasons, not specific numbers). "
                           'Respond with JSON only: {"lessons": ["...", "..."]}\n\n' + "\n\n".join(parts))
                    ljobs.append(dict(messages=[SYS, {"role": "user", "content": msg}], tag="e3_insight_write",
                                      max_tokens=600, temperature=0.0))
                    lpapers.append(p)
                lres = llm.batch(args.model, ljobs, workers=args.workers or None)
                lessons = []
                for r in lres:
                    d = extract_json(r.text) or {}
                    for l in (d.get("lessons") or [])[:3]:
                        if isinstance(l, str) and len(l) > 10:
                            lessons.append(l.strip())
                lb = BM25Okapi([tok(l) for l in lessons]) if lessons else None
                (OUT / mtag / f"insights_lessons__split{k}.json").write_text(json.dumps(lessons, indent=1, ensure_ascii=False))
                for it in test:
                    top = np.argsort(-lb.get_scores(tok(rxnopt.render_question(it))))[:5] if lb else []
                    block = "\n".join(f"- {lessons[t]}" for t in top)
                    jobs.append(dict(messages=answer_messages(it, block or None, "Lessons you learned from earlier screening experiments:"),
                                     tag="e3_insights", max_tokens=1500, temperature=0.0))
            res = llm.batch(args.model, jobs, workers=args.workers or None)
            out = []
            if method == "sc5":
                for qi, it in enumerate(test):
                    ys = [parse(res[qi * 5 + s].text, it.n) for s in range(5)]
                    ys = [y for y in ys if y]
                    avg = list(np.mean(ys, axis=0)) if ys else None
                    out.append((it, avg))
            else:
                out = [(it, parse(r.text, it.n)) for it, r in zip(test, res)]
            with open(OUT / mtag / f"{method}__split{k}.jsonl", "w") as f:
                for it, ys in out:
                    p = prior_relative(ys, it.n)
                    j = int(np.argmax(p))
                    f.write(json.dumps({"id": it.id, "paper": it.doi, "h": hset[it.doi], "subset": it.subset,
                                        "yields": ys, "acc": int(j in it.answer), "util": it.rel[j]}) + "\n")
            acc = np.mean([int(int(np.argmax(prior_relative(ys, it.n))) in it.answer) for it, ys in out])
            print(f"{args.model} split{k} {method}: n={len(out)} acc={acc:.3f} unparsed={sum(y is None for _, y in out)}", flush=True)
    print("spend:", llm.spend())


if __name__ == "__main__":
    main()
