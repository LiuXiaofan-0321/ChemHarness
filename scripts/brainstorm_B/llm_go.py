"""LLM-as-optimiser baseline (Iron Mind / LLM-GO style) for budgeted campaigns.

At each of 20 steps the frozen LLM sees the reaction, the substrates, the factorial condition grid and
the history of tested combinations with yields, and proposes the next untested combination (JSON).
Temperature 0.7 (Iron Mind setting), one retry on an invalid/duplicate proposal, then a random
untested fallback. Optional --memory: the prompt also lists the best conditions of the completed
source campaigns (same table, other substrates) = LLM-only cross-campaign transfer.
Usage: .venv/bin/python -I scripts/brainstorm_B/llm_go.py --model deepseek-flash --table SUZUKI --seeds 3 [--memory]
Writes runs/results/brainstorm_B/llm_go/<model>__<table>__<mem|nomem>.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hte_data as H  # noqa: E402
from elicit import REACTION, SYSTEM, axis_lists, substrates  # noqa: E402
from cast_eval import summarise, boot, BUDGET  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402

OUT = H.ROOT / "runs" / "results" / "brainstorm_B" / "llm_go"

TEMPLATE = """You are optimising the yield of a reaction with a limited experimental budget ({budget} experiments in total, one at a time).

Reaction type: {reaction}
Substrates: {sub}

Condition grid (choose exactly one option per axis):
{grid}
{memory}
Experiments done so far in THIS campaign ({n_done} of {budget}):
{history}

Propose the next experiment: the untested combination most likely to give the highest yield, using your chemical knowledge and the results so far (balance exploiting good leads with testing informative alternatives).

Return exactly this JSON object and nothing else:
{{{keys}, "reason": "<one sentence>"}}"""


def memory_block(t: H.Campaign, sources: list, k: int = 5) -> str:
    lines = ["\nCompleted campaigns on OTHER substrates (same reaction type, same grid); best conditions with relative yield:"]
    for s in sources:
        order = np.argsort(-s.rel)[:k]
        best = "; ".join(" / ".join(s.cands[j]) + f" -> {100*s.rel[j]:.0f}" for j in order)
        lines.append(f"- {substrates(s, 'named')}: {best}")
    return "\n".join(lines) + "\n"


def run_campaign(t: H.Campaign, llm: LLM, model: str, seed: int, memory: str, tag: str):
    rng = np.random.default_rng(seed)
    tested = {}
    picked = []
    keys = ", ".join(f'"{a}": "<option>"' for a in t.axes)
    idx = {x: j for j, x in enumerate(t.cands)}
    n_fallback = n_calls = 0
    cost = 0.0
    for step in range(BUDGET):
        hist = "\n".join(f"  {' / '.join(x)} -> yield {t.yields[idx[x]]:.1f}%" for x in picked) or "  (none yet)"
        user = TEMPLATE.format(budget=BUDGET, reaction=REACTION[t.table], sub=substrates(t, "named"),
                               grid=axis_lists(t, "named"), memory=memory, n_done=len(picked), history=hist, keys=keys)
        msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
        choice, last = None, None
        for attempt in range(3):
            r = llm.chat(model, msgs, tag=tag, max_tokens=300, temperature=0.7, seed=seed * 1000 + step * 10 + attempt,
                         json_mode=True)
            n_calls += 1
            cost += (r.cost_usd or 0.0) if not r.cached else 0.0
            d = extract_json(r.text) or {}
            fixed, problems = [], []
            for i, a in enumerate(t.axes):
                lv = t.levels(a)
                v = str(d.get(a, "")).strip()
                m = [x for x in lv if x.lower() == v.lower()] or [x for x in lv if v and (x.lower() in v.lower() or v.lower() in x.lower())]
                fixed.append(m[0] if m else None)
                if not m:
                    problems.append(f"'{v}' is not one of the {a} options")
            cand = tuple(fixed)
            if None not in fixed:
                last = cand
                if cand in idx and cand not in tested:
                    choice = cand
                    break
                problems.append(f"the combination {' / '.join(cand)} was already tested")
            msgs = msgs + [{"role": "assistant", "content": r.text[:400]},
                           {"role": "user", "content": "Invalid proposal: " + "; ".join(problems) +
                            ". Propose a DIFFERENT untested combination from the grid. Same JSON format."}]
        if choice is None:
            n_fallback += 1
            untested = [x for x in t.cands if x not in tested]
            if last is not None:
                # nearest untested: keep as many of the proposed axis values as possible
                untested.sort(key=lambda x: -sum(a == b for a, b in zip(x, last)))
                choice = untested[0]
            else:
                choice = untested[rng.integers(len(untested))]
        tested[choice] = True
        picked.append(choice)
    tr = np.array([t.rel[idx[x]] for x in picked])
    out = summarise(tr, BUDGET)
    out.update({"n_fallback": n_fallback, "n_calls": n_calls, "cost_usd": cost, "picked": [list(x) for x in picked]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--table", default="SUZUKI")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--memory", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    cs = H.suzuki_campaigns() if args.table == "SUZUKI" else H.bh_campaigns()
    llm = LLM()
    OUT.mkdir(parents=True, exist_ok=True)
    mode = "mem" if args.memory else "nomem"
    tag = f"bB_llmgo_{args.table}_{mode}"
    from concurrent.futures import ThreadPoolExecutor
    jobs = [(t, seed) for t in cs for seed in range(args.seeds)]

    def work(job):
        t, seed = job
        mem = memory_block(t, [s for s in cs if s.id != t.id]) if args.memory else ""
        return t.id, seed, run_campaign(t, llm, args.model, seed, mem, tag)
    res = {}
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for cid, seed, r in ex.map(work, jobs):
            res.setdefault(cid, {})[seed] = r
            print(f"{cid:12s} seed {seed}: steps {r['steps']:2d} best5 {r['best5']:.2f} best20 {r['best20']:.2f} "
                  f"fallback {r['n_fallback']} cost ${r['cost_usd']:.3f}", flush=True)
    per = {cid: {k: float(np.mean([r[k] for r in d.values()])) for k in ("steps", "reached", "best1", "best3", "best5", "best10", "best20", "auc")}
           for cid, d in res.items()}
    agg = {k: boot([per[c][k] for c in sorted(per)]) for k in per[next(iter(per))]}
    total_cost = sum(r["cost_usd"] for d in res.values() for r in d.values())
    print(f"\n{args.model} {args.table} {mode}: steps {agg['steps']['mean']:.2f} [{agg['steps']['lo']:.1f}, {agg['steps']['hi']:.1f}] "
          f"reached {agg['reached']['mean']:.2f} best@5 {agg['best5']['mean']:.3f} best@10 {agg['best10']['mean']:.3f} "
          f"best@20 {agg['best20']['mean']:.3f}  new spend ${total_cost:.3f}")
    (OUT / f"{args.model}__{args.table}__{mode}.json").write_text(json.dumps(
        {"model": args.model, "table": args.table, "memory": args.memory, "seeds": args.seeds, "agg": agg, "per_campaign": per,
         "runs": {cid: {str(s): r for s, r in d.items()} for cid, d in res.items()}, "new_cost_usd": total_cost}, indent=1))


if __name__ == "__main__":
    main()
