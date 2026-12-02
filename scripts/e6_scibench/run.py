"""E6: query one backbone on all distinct SciBench-chem prompts (union of the 229 and 223 versions).

Arms (all cached in cache/llm_cache.sqlite via chemharness.llm):
  direct  : NL chain-of-thought, temperature 0, repeats r=0,1,2 (API nondeterminism only)
  pot     : program-of-thought, temperature 0, repeats r=0,1,2; code executed in sandbox.py
  sc      : NL CoT, temperature 0.7, 15 samples (SC seed s uses samples 5s..5s+4)
  prior   : NL CoT, temperature 0.7, 3 further independent samples (prior-recoverability probe),
            disjoint from the SC samples so that gate and probe never share a sample

Usage: python scripts/e6_scibench/run.py --model deepseek-flash [--arms direct pot sc prior] [--limit N]
Writes runs/raw/e6/<model>/<arm>.jsonl (one record per prompt key x sample).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))
from chemharness.llm import LLM  # noqa: E402
from common import RAW, parse_nl_answer, parse_number, prompt_units  # noqa: E402
from sandbox import extract_code, program_answer, run_code  # noqa: E402

NL_SYS = (
    "You are an expert in physical chemistry and quantum chemistry. Solve the problem with clear "
    "step-by-step reasoning. The problem states the unit of the answer; do not include the unit in the "
    "final answer. Express the final answer as a single decimal number (scientific notation such as "
    "1.23e-5 is allowed). Conclude with the sentence \"The answer is therefore \\boxed{[ANSWER]}.\""
)
POT_SYS = (
    "You are an expert in physical chemistry and quantum chemistry who solves problems by writing Python. "
    "Write one self-contained Python 3 program that computes the answer to the problem. Only the standard "
    "library, numpy and scipy are installed (sympy is NOT available; do any symbolic algebra by hand in "
    "comments and compute numerically). scipy.constants provides physical constants. The program "
    "must not read input, files or the network. It must print exactly one line: the final numeric answer, "
    "expressed in the unit stated in the problem, without the unit. Reply with the program only, in a "
    "single ```python code block."
)

ARMS = {
    # arm: (system prompt, temperature, list of cache seeds)
    "direct": (NL_SYS, 0.0, [0, 1, 2]),
    "pot": (POT_SYS, 0.0, [0, 1, 2]),
    "sc": (NL_SYS, 0.7, list(range(100, 115))),
    "prior": (NL_SYS, 0.7, [200, 201, 202]),
}
MAX_TOKENS = {"direct": 3000, "sc": 3000, "prior": 3000, "pot": 2500}


def user_msg(p: dict) -> str:
    u = p["unit_phys"].strip()
    tail = f" The unit of the answer is {u}." if u else " The answer is a pure number (no unit)."
    return p["text"].strip() + tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--arms", nargs="+", default=["direct", "pot", "sc", "prior"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--sc-samples", type=int, default=15)
    ap.add_argument("--cache-only", action="store_true")
    ap.add_argument("--seeds", type=int, nargs="*", default=None, help="restrict the cache seeds (runs) of each arm, e.g. --seeds 0")
    ap.add_argument("--max-tokens", type=int, default=0, help="override per-arm max_tokens (GPT models count hidden reasoning tokens)")
    args = ap.parse_args()

    prompts = prompt_units()
    keys = sorted(prompts)
    if args.limit:
        keys = keys[: args.limit]
    llm = LLM()
    if args.cache_only:  # rebuild records from cached calls only; uncached jobs come back as errors
        llm._clients = {}
    outdir = RAW / args.model.replace(":", "_")
    outdir.mkdir(parents=True, exist_ok=True)

    for arm in args.arms:
        sys_p, temp, seeds = ARMS[arm]
        if arm == "sc":
            seeds = seeds[: args.sc_samples]
        if args.seeds is not None:
            seeds = [x for x in seeds if x in args.seeds]
        jobs, meta = [], []
        for k in keys:
            msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg(prompts[k])}]
            for s in seeds:
                jobs.append(dict(messages=msgs, tag=f"e6_{arm}", max_tokens=args.max_tokens or MAX_TOKENS[arm],
                                 temperature=temp, seed=s))
                meta.append((k, s))
        t0 = time.time()
        print(f"[{args.model}] arm={arm} jobs={len(jobs)}", flush=True)
        res = llm.batch(args.model, jobs, workers=args.workers or None,
                        progress=lambda d, n: print(f"  {arm} {d}/{n} ({time.time()-t0:.0f}s)", flush=True))
        recs = []
        for (k, s), r in zip(meta, res):
            rec = {"key": k, "seed": s, "error": r.error, "cached": r.cached,
                   "usage": {"in": r.usage.get("prompt_tokens"), "out": r.usage.get("completion_tokens")},
                   "text": r.text}
            if arm == "pot":
                rec["code"] = extract_code(r.text)
            else:
                rec["pred"] = parse_nl_answer(r.text)
            recs.append(rec)
        if arm == "pot":
            def ex(rec):
                if not rec["code"]:
                    return {"ok": False, "stdout": "", "stderr": "no code"}
                return run_code(rec["code"])
            with ThreadPoolExecutor(max_workers=8) as pool:
                outs = list(pool.map(ex, recs))
            for rec, o in zip(recs, outs):
                rec["exec_ok"] = o["ok"]
                rec["stdout"] = o["stdout"][-500:]
                rec["stderr"] = o["stderr"][-300:]
                last = program_answer(o["stdout"]) if o["ok"] else None
                rec["pred"] = parse_number(last) if last else None
        n_err = sum(1 for r in recs if r["error"])
        n_none = sum(1 for r in recs if r["pred"] is None)
        print(f"  done arm={arm}: api_errors={n_err} unparsed={n_none} ({time.time()-t0:.0f}s)", flush=True)
        with open(outdir / f"{arm}.jsonl", "w") as f:
            for rec in recs:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
