"""Shared code for the competitor-memory baselines on the RxnOptBench precedent subsets.

Stream protocol
  * questions = single_ref (850) + all_ref (310), biocatalysis dropped by rxnopt.load;
  * papers ordered by publication date (chemharness.stream.order_papers(..., "date")),
    questions inside a paper in natural id order (q2 before q10);
  * memory is written after each question; retrieval for question t sees only questions < t.

Retrieval key = online TF-IDF over the rendered question text (with the precedent rows), i.e. the
competitors' text key. IDF at step t is computed from questions 0..t only (no future text).

Exact parallel execution of a sequential memory stream (StreamScheduler): question t needs only the
admission status of the past questions ranked above its third admitted neighbour. It is launched
as soon as those are final, so the result is identical to strictly sequential processing.

Nothing shown to the model contains ids, DOIs or gold answers.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import replace
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from sklearn.feature_extraction.text import CountVectorizer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemharness import rxnopt, stream  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402

RAW = ROOT / "runs" / "baselines"            # per-question records (contain benchmark ids; not committed)
OUT = ROOT / "runs" / "results" / "baselines"  # summaries
RAW.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
BSA = ROOT / "runs" / "brainstorm_A"

SYSTEM = "You are an expert synthetic organic chemist."
MAX_WORKERS = 8  # per process; GLM runs used <= 4 in total, the GPT relay allows more
K_RETRIEVE = 3


# ----------------------------------------------------------------------------- stream
def _natkey(s: str):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]


def load_stream() -> list[rxnopt.Item]:
    items = rxnopt.load(("single_ref", "all_ref"))
    by = {}
    for it in items:
        by.setdefault(it.doi, []).append(it)
    order = stream.order_papers(sorted(by), stream.paper_dates(), "date")
    out = []
    for p in order:
        out += sorted(by[p], key=lambda it: _natkey(it.id))
    return out


def online_tfidf_rankings(texts: list[str]) -> list[np.ndarray]:
    """For each t, indices of questions s < t sorted by TF-IDF cosine (desc; ties -> more recent first).

    sklearn-default TF-IDF (raw tf, smooth idf, l2 norm) with the IDF of step t computed on texts[0..t].
    Terms absent from all of texts[0..t-1] do not affect the ranking for t (they only rescale its norm).
    """
    cv = CountVectorizer()
    X = cv.fit_transform(texts).tocsr().astype(float)
    n = X.shape[0]
    pres = (X > 0).astype(float).tocsr()
    df = np.zeros(X.shape[1])
    ranks = [np.zeros(0, int)]
    df += pres[0].toarray().ravel()
    for t in range(1, n):
        df += pres[t].toarray().ravel()
        N = t + 1
        idf = np.log((1 + N) / (1 + df)) + 1.0
        D = sp.diags(idf)
        M = X[: t + 1] @ D
        norms = np.sqrt(np.asarray(M.multiply(M).sum(1)).ravel())
        norms[norms == 0] = 1.0
        M = sp.diags(1.0 / norms) @ M
        cos = np.asarray((M[:t] @ M[t].T).todense()).ravel()
        # sort by cos desc, then by recency desc
        order = np.lexsort((-np.arange(t), -cos))
        ranks.append(order)
    return ranks


# ----------------------------------------------------------------------------- rendering
def option_desc(it: rxnopt.Item, j: int) -> str:
    o = it.options[j]
    return f"Option {j + 1}: " + "; ".join(f"{k} = {rxnopt._fmt_vals(v)}" for k, v in o.items())


def refs_messages(it: rxnopt.Item) -> list[dict]:
    """Exactly the benchmark refs-in-prompt prompt (cache hits on runs/brainstorm_A/refsprompt__*)."""
    return rxnopt.prior_messages(it, with_refs=True)


MEM_HEADER = ("Similar condition-screening problems solved earlier are shown first, each with the option that "
              "was chosen as best{rat}. Use them if they help.")


def memory_messages(it: rxnopt.Item, mems: list[dict]) -> list[dict]:
    """refs-in-prompt + top-k solved problems. With no memories it is identical to refs_messages."""
    if not mems:
        return refs_messages(it)
    has_rat = any(m.get("rationale") for m in mems)
    parts = [MEM_HEADER.format(rat=" and a short rationale" if has_rat else ""), ""]
    for i, m in enumerate(mems, 1):
        parts.append(f"### Solved problem {i}")
        parts.append(m["question"])
        parts.append(f"Chosen as best: {m['chosen']}")
        if m.get("rationale"):
            parts.append(f"Rationale: {m['rationale']}")
        parts.append("")
    parts.append("### New problem")
    parts.append(rxnopt.render_question(it, with_refs=True))
    user = "\n".join(parts) + "\n\n" + rxnopt.PRIOR_INSTR % it.n
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


JUDGE_INSTR = (
    "Check the proposed answer. Is the proposed condition set likely to be the best (highest-yield; for a "
    "stereoselective reaction, highest yield weighted by selectivity) option among the candidates? "
    'Respond with JSON only: {"verdict": "yes" or "no", "confidence": c, "rationale": "<one sentence>"} '
    "where c (0-1) is your confidence that the verdict is right and the rationale says briefly why the proposed "
    "option is or is not the best."
)


def judge_messages(it: rxnopt.Item, j: int) -> list[dict]:
    user = rxnopt.render_question(it, with_refs=True) + f"\n\nProposed answer: {option_desc(it, j)}\n\n" + JUDGE_INSTR
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


COT_INSTR = (
    "Reason step by step, in text, about which option should give the highest yield of the product (for a "
    "stereoselective reaction, the highest yield weighted by selectivity): compare the options with the previously "
    "run entries and use your chemical knowledge. Keep the reasoning under 200 words. Finish with one final line of "
    'JSON: {"best": k, "rationale": "<one sentence>"} where k is the number of the best option.'
)


def cot_messages(it: rxnopt.Item) -> list[dict]:
    user = rxnopt.render_question(it, with_refs=True) + "\n\n" + COT_INSTR
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def reversed_item(it: rxnopt.Item) -> rxnopt.Item:
    """Same question with the candidate list in reverse order (for the 2-order control)."""
    return replace(it, options=list(reversed(it.options)), rel=list(reversed(it.rel)),
                   answer=[it.n - 1 - a for a in it.answer])


# ----------------------------------------------------------------------------- parsing / choice
def parse_yields(text: str, n: int):
    d = extract_json(text or "")
    ys = None
    if d and isinstance(d.get("yields"), list) and len(d["yields"]) == n:
        try:
            ys = [max(0.0, min(100.0, float(v))) for v in d["yields"]]
        except (TypeError, ValueError):
            ys = None
    best = None
    if d is not None:
        try:
            b = int(d.get("best")) - 1
            best = b if 0 <= b < n else None
        except (TypeError, ValueError):
            best = None
    return ys, best


def choose(ys, best, n: int, fallback: int | None = None) -> int:
    """argmax of the elicited yields; ties -> the model's stated best if tied, else the lowest index."""
    if ys is None:
        if best is not None:
            return best
        return fallback if fallback is not None else 0
    v = np.asarray(ys, float)
    tied = np.flatnonzero(v >= v.max() - 1e-9)
    if best is not None and best in set(tied.tolist()):
        return int(best)
    return int(tied[0])


def parse_cot(text: str, n: int):
    """Last JSON object with a 'best' key in a free-text answer -> (0-based best or None, rationale)."""
    text = text or ""
    cands = re.findall(r"\{[^{}]*\"best\"[^{}]*\}", text)
    for c in reversed(cands):
        try:
            d = json.loads(c)
        except json.JSONDecodeError:
            continue
        try:
            b = int(d.get("best")) - 1
        except (TypeError, ValueError):
            continue
        if 0 <= b < n:
            return b, str(d.get("rationale", ""))[:400]
    m = re.findall(r"[Oo]ption\s+(\d+)", text[-300:])
    if m:
        b = int(m[-1]) - 1
        if 0 <= b < n:
            return b, ""
    return None, ""


def parse_judge(text: str):
    d = extract_json(text or "") or {}
    v = str(d.get("verdict", "")).strip().lower()
    verdict = True if v.startswith("y") else False if v.startswith("n") else None
    try:
        conf = float(d.get("confidence"))
    except (TypeError, ValueError):
        conf = None
    return verdict, conf, str(d.get("rationale", ""))[:400]


# ----------------------------------------------------------------------------- generation parameters / retries
FRONTIER_PREFIXES = ("gpt", "o1", "o3", "o4", "o5", "claude", "gemini")


def gen_params(model: str, kind: str) -> dict:
    """max_tokens / temperature per call kind. GLM values are the ones used for the cached GLM runs.

    Frontier reasoning models count hidden reasoning in max_tokens, so they get 8000 (as in brainstorm_A/s6).
    """
    if model.startswith(FRONTIER_PREFIXES):
        return {"max_tokens": 8000, "temperature": 0.0}
    return {"max_tokens": 300 if kind == "judge" else 1500, "temperature": 0.0}


def chat_retry(llm, model: str, messages: list, *, tag: str, seed: int = 0, max_wait_s: float = 3600, **kw):
    """llm.chat, re-tried while it returns an error (e.g. a relay concurrency 429 that outlasts the client's own
    retries). Raises instead of returning an error result, so an API failure is never scored as a model answer."""
    t0 = time.time()
    delay = 20.0
    if model.startswith("glm"):
        max_wait_s = min(max_wait_s, 300.0)   # Zhipu: a persistent 429 usually means no balance -> stop and report
    while True:
        r = llm.chat(model, messages, tag=tag, seed=seed, **kw)
        if not r.error:
            return r
        if any(c in r.error for c in ("Error code: 400", "Error code: 401", "Error code: 403", "Error code: 404",
                                      "余额不足", "无可用资源包", "'1113'", "insufficient")):
            raise RuntimeError(f"fatal API error for {model}: {r.error[:300]}")
        if time.time() - t0 > max_wait_s:
            raise RuntimeError(f"API still failing after {max_wait_s:.0f}s for {model}: {r.error[:300]}")
        time.sleep(delay)
        delay = min(delay * 1.5, 120.0)


def run_pool(fn, args_list, workers: int, label: str = "", log_every: int = 25):
    """Map fn over args_list with a thread pool, logging progress; keeps input order."""
    out = [None] * len(args_list)
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fn, *a): i for i, a in enumerate(args_list)}
        done = 0
        for f in __import__("concurrent.futures").futures.as_completed(futs):
            try:
                out[futs[f]] = f.result()
            except Exception:
                ex.shutdown(wait=False, cancel_futures=True)   # do not keep calling a failing API
                raise
            done += 1
            if done % log_every == 0 or done == len(args_list):
                print(f"  [{label}] {done}/{len(args_list)} ({time.time() - t0:.0f}s)", flush=True)
    return out


def usage_of(res) -> tuple[int, int]:
    u = res.usage or {}
    return int(u.get("prompt_tokens") or 0), int(u.get("completion_tokens") or 0)


# ----------------------------------------------------------------------------- budget
def bl_spend_usd() -> dict:
    """USD spent on calls tagged bl_* (by model), from the cache DB, at the PRICES table."""
    from chemharness.llm import PRICES
    db = sqlite3.connect(ROOT / "cache" / "llm_cache.sqlite", timeout=60)
    rows = db.execute("SELECT provider, model, COUNT(*), SUM(json_extract(usage,'$.prompt_tokens')),"
                      " SUM(json_extract(usage,'$.completion_tokens')) FROM calls WHERE tag LIKE 'bl_%'"
                      " GROUP BY provider, model").fetchall()
    out = {}
    for prov, model, n, pt, ct in rows:
        pr = PRICES.get((prov, model))
        usd = ((pt or 0) * pr[0] + (ct or 0) * pr[1]) / 1e6 if pr else None
        out[model] = {"calls": n, "prompt_tokens": pt, "completion_tokens": ct, "usd": usd,
                      "cny": usd * 7.2 if usd is not None else None}
    return out


# ----------------------------------------------------------------------------- scheduler
class StreamScheduler:
    """Run a memory stream with exact sequential semantics but up to `workers` questions in flight.

    work(t, sel) -> record dict that must contain "admitted" (bool) and, if admitted, "memory" (dict).
    `known`: optional {t: (admitted, memory)} known before the run (admission independent of the stream).
    """

    def __init__(self, n: int, ranks: list[np.ndarray], work, known: dict | None = None,
                 workers: int = MAX_WORKERS, k: int = K_RETRIEVE, window: int = 400, log_every: int = 50):
        self.n, self.ranks, self.work, self.workers, self.k = n, ranks, work, workers, k
        self.window, self.log_every = window, log_every
        self.admitted: list[bool | None] = [None] * n
        self.memory: list[dict | None] = [None] * n
        if known:
            for t, (a, m) in known.items():
                self.admitted[t] = a
                self.memory[t] = m
        self.records: list[dict | None] = [None] * n

    def retrieval(self, t: int):
        sel = []
        for s in self.ranks[t]:
            a = self.admitted[s]
            if a is None:
                return None
            if a:
                sel.append(int(s))
                if len(sel) == self.k:
                    break
        return sel

    def run(self, label: str = "") -> list[dict]:
        pending = list(range(self.n))
        running = {}
        done = 0
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=self.workers) as ex:
            while pending or running:
                launched = True
                while launched and len(running) < self.workers:
                    launched = False
                    for t in pending[: self.window]:
                        sel = self.retrieval(t)
                        if sel is not None:
                            mems = [self.memory[s] for s in sel]
                            running[ex.submit(self.work, t, sel, mems)] = t
                            pending.remove(t)
                            launched = True
                            break
                if not running:
                    raise RuntimeError("scheduler deadlock")
                fin, _ = wait(list(running), return_when=FIRST_COMPLETED)
                for f in fin:
                    t = running.pop(f)
                    rec = f.result()
                    self.records[t] = rec
                    self.admitted[t] = bool(rec["admitted"])
                    self.memory[t] = rec.get("memory") if rec["admitted"] else None
                    done += 1
                    if done % self.log_every == 0 or done == self.n:
                        na = sum(1 for a in self.admitted if a)
                        print(f"  [{label}] {done}/{self.n} done, admitted {na}, in flight {len(running)}, "
                              f"{time.time() - t0:.0f}s", flush=True)
        return self.records  # type: ignore[return-value]


def write_jsonl(path: Path, recs: list[dict]):
    with open(path, "w") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in open(path)]
