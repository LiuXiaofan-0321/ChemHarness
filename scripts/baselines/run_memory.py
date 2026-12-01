"""Solution-memory arms on the RxnOptBench precedent stream (memory written after every question).

Every arm answers with the same prompt: the benchmark refs-in-prompt question preceded by the top-3
admitted past questions (online TF-IDF over the rendered question text), each shown with the option
chosen as best and, when the arm has one, a one-sentence rationale. With an empty memory the prompt
is byte-identical to refs-in-prompt, so the arms differ from refs_prompt only through memory.
Arms differ only in what they admit:

  chemagent        ChemAgent (ICLR 2025): after answering, the same LLM judges its own answer
                   ("is the chosen option likely the best? yes/no + confidence + rationale");
                   admit (question, chosen option, rationale) when the verdict is yes.            2 calls/q
  dualstream       ICLR 2027 "ChemHarness ... Asymmetric Dual-Stream Verification", as specified:
                   stream A = refs-in-prompt answer (direct, no memory), stream B = step-by-step text
                   reasoning (no memory); admit (question, agreed option, B's rationale) iff A == B.
                   Admission does not depend on the stream, so it is known up front.               3 calls/q
  dualstream_asym  closer to their asymmetry: the memory-augmented answer (the arm's own answer, the
                   analogue of their memory-reading stream) must agree with the memory-free stream B;
                   admit (question, answer, B's rationale) iff they agree.                         2 calls/q
  unfiltered       gate ablation (the competitor's "unfiltered" control): the chemagent pipeline and memory
                   content, but every answer is admitted whatever the judge says.                  2 calls/q
  oracle           upper bound: admit the arm's own answer only if it is gold-correct; rationale from
                   the same judge prompt as chemagent (its verdict is ignored).

Usage: python run_memory.py --arm chemagent --model glm-4.5-air [--workers 4]
Writes runs/baselines/mem_<arm>__<model>.jsonl (contains benchmark ids; not committed).
"""
from __future__ import annotations

import argparse
import json
import pickle

from common import (MAX_WORKERS, RAW, LLM, StreamScheduler, bl_spend_usd, chat_retry, choose, gen_params,
                    judge_messages, load_stream, memory_messages, online_tfidf_rankings, option_desc, parse_judge,
                    parse_yields, read_jsonl, refs_messages, rxnopt, usage_of, write_jsonl)

ap = argparse.ArgumentParser()
ap.add_argument("--arm", required=True, choices=["chemagent", "unfiltered", "dualstream", "dualstream_asym", "oracle"])
ap.add_argument("--model", default="glm-4.5-air")
ap.add_argument("--workers", type=int, default=MAX_WORKERS)
ap.add_argument("--cap_cny", type=float, default=None,
                help="optional: stop when bl_* spend (all priced models) reaches this many CNY (GLM runs used 39 / 57.5)")
ap.add_argument("--limit", type=int, default=0, help="test run on the first N stream questions (prefix of the full run)")
args = ap.parse_args()
assert args.workers <= MAX_WORKERS

# one run per (arm, model, scope) at a time: a second instance exits instead of duplicating API calls
import fcntl  # noqa: E402
import sys  # noqa: E402
_lock = open(RAW / f"mem_{args.arm}__{args.model}{'__prefix%d' % args.limit if args.limit else ''}.lock", "w")
try:
    fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    print(f"another run of {args.arm} / {args.model} holds the lock; exiting (its results are shared via the cache)")
    sys.exit(0)

llm = LLM()
S = load_stream()
texts = [rxnopt.render_question(it, with_refs=True) for it in S]
rp = RAW / "tfidf_ranks.pkl"
ranks = pickle.load(open(rp, "rb")) if rp.exists() else online_tfidf_rankings(texts)
if not rp.exists():
    pickle.dump(ranks, open(rp, "wb"))
assert len(ranks) == len(S)

sp = RAW / f"stateless__{args.model}.jsonl"
stl = {r["id"]: r for r in read_jsonl(sp)} if sp.exists() else {}
NQ = args.limit or len(S)
GP_ANS, GP_JUDGE = gen_params(args.model, "answer"), gen_params(args.model, "judge")


def refs_choice_of(t: int) -> int:
    """Memory-free refs-in-prompt choice (fallback when an answer does not parse); from the stateless file or the
    shared cache (the same call as run_stateless's refs part)."""
    r = stl.get(S[t].id, {}).get("refs")
    if r is not None:
        return r["choice"]
    res = chat_retry(llm, args.model, refs_messages(S[t]), tag="bl_refs", **GP_ANS)
    ys, best = parse_yields(res.text, S[t].n)
    return choose(ys, best, S[t].n)


need_cot = args.arm.startswith("dualstream")
if args.arm == "dualstream":
    assert all(stl.get(it.id, {}).get("refs") is not None for it in S[:NQ]), "run run_stateless.py --parts refs first"
    refs_choice = [stl[it.id]["refs"]["choice"] for it in S[:NQ]]
if need_cot:
    cot = [stl.get(it.id, {}).get("cot") for it in S]
    assert all(c is not None for c in cot[:NQ]), "run run_stateless.py --parts cot first"


def mem_entry(t: int, j: int, rationale: str) -> dict:
    return {"question": texts[t], "chosen": option_desc(S[t], j), "rationale": rationale, "pos": t}


known = None
if args.arm == "dualstream":
    known = {}
    for t, it in enumerate(S[:NQ]):
        a = cot[t]["best"] is not None and cot[t]["best"] == refs_choice[t]
        known[t] = (a, mem_entry(t, refs_choice[t], cot[t]["rationale"]) if a else None)


def work(t: int, sel: list[int], mems: list[dict]) -> dict:
    it = S[t]
    if args.cap_cny is not None and t % 20 == 0:
        tot = sum((v["cny"] or 0.0) for v in bl_spend_usd().values())
        if tot >= args.cap_cny:
            raise RuntimeError(f"budget guard: bl_* spend {tot:.2f} CNY >= cap {args.cap_cny}")
    msgs = memory_messages(it, [{k: m[k] for k in ("question", "chosen", "rationale")} for m in mems])
    r = chat_retry(llm, args.model, msgs, tag=f"bl_mem_{args.arm}", **GP_ANS)
    ys, best = parse_yields(r.text, it.n)
    j = choose(ys, best, it.n, fallback=refs_choice_of(t) if ys is None and best is None else None)
    calls = [{"kind": "answer", "tok": usage_of(r), "cached": r.cached}]
    rec = {"id": it.id, "subset": it.subset, "paper": it.doi, "pos": t, "n": it.n, "choice": j,
           "acc": int(j in it.answer), "util": it.rel[j], "yields": ys, "parsed": ys is not None, "error": r.error,
           "retrieved": sel, "n_ret": len(sel), "ret_same_paper": sum(S[s].doi == it.doi for s in sel),
           "ret_same_table": sum(S[s].table_id == it.table_id for s in sel),
           "ret_correct": sum(int(m["chosen_correct"]) for m in mems) if mems else 0}
    if args.arm in ("chemagent", "unfiltered"):
        rj = chat_retry(llm, args.model, judge_messages(it, j), tag="bl_judge", **GP_JUDGE)
        verdict, conf, rat = parse_judge(rj.text)
        calls.append({"kind": "judge", "tok": usage_of(rj), "cached": rj.cached})
        rec.update(verdict=verdict, confidence=conf, admitted=(verdict is True) or args.arm == "unfiltered")
        rec["admitted_choice"] = j
        if rec["admitted"]:
            rec["memory"] = mem_entry(t, j, rat)
    elif args.arm == "oracle":
        rec["admitted"] = bool(j in it.answer)
        rec["admitted_choice"] = j
        if rec["admitted"]:
            rj = chat_retry(llm, args.model, judge_messages(it, j), tag="bl_judge", **GP_JUDGE)
            _, _, rat = parse_judge(rj.text)
            calls.append({"kind": "judge_rationale", "tok": usage_of(rj), "cached": rj.cached})
            rec["memory"] = mem_entry(t, j, rat)
    elif args.arm == "dualstream_asym":
        b = cot[t]["best"]
        rec["admitted"] = bool(b is not None and b == j)
        rec["admitted_choice"] = j
        rec["streamB"] = b
        if rec["admitted"]:
            rec["memory"] = mem_entry(t, j, cot[t]["rationale"])
    else:  # dualstream (admission known up front)
        a, m = known[t]
        rec["admitted"] = a
        rec["admitted_choice"] = refs_choice[t]
        rec["streamA"], rec["streamB"] = refs_choice[t], cot[t]["best"]
        if a:
            rec["memory"] = m
    if rec.get("memory"):
        rec["memory"]["chosen_correct"] = int(rec["admitted_choice"] in it.answer)
    rec["calls"] = calls
    return rec


# memories carry their gold-correctness only for the diagnostic field ret_correct (never shown to the model)
if known:
    for t, (a, m) in known.items():
        if a:
            m["chosen_correct"] = int(refs_choice[t] in S[t].answer)

N = args.limit or len(S)
sch = StreamScheduler(N, ranks, work, known=known, workers=args.workers)
recs = sch.run(label=f"{args.arm} {args.model}")
for r in recs:
    if r.get("memory"):
        r["memory"] = {k: v for k, v in r["memory"].items() if k != "question"}  # keep the file small
out = RAW / (f"mem_{args.arm}__{args.model}.jsonl" if not args.limit else f"mem_{args.arm}__{args.model}__prefix{args.limit}.jsonl")
write_jsonl(out, recs)
acc = sum(r["acc"] for r in recs) / len(recs)
print(f"wrote {out}; acc {acc:.3f}; admitted {sum(r['admitted'] for r in recs)}; "
      f"parse failures {sum(not r['parsed'] for r in recs)}; errors {sum(bool(r['error']) for r in recs)}")
print("bl_* spend:", json.dumps(bl_spend_usd(), indent=1))
