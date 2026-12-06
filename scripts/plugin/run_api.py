"""Secondary arms of the plug-in experiment on API backbones (research/prereg/plugin_prereg.md section 4).

GLM-4.7 and GPT-6-Luna answer the A1 and A2 prompts (both option orders) by generation; the first standalone option
letter of the reply is the answer (unparsed replies score 0). Calls go through the project's SQLite-cached client
(scripts/baselines/common.py: chat_retry re-tries API errors and never scores them). Accuracy is the mean over the two
orders. Per-prompt records (benchmark ids): runs/plugin/api__<model>.jsonl (git-ignored); aggregates are written by
`summary`: runs/results/plugin/api_results.{json,md}.

Usage: .venv/bin/python -I scripts/plugin/run_api.py run --model glm-4.7 --workers 3
       .venv/bin/python -I scripts/plugin/run_api.py summary
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as P  # noqa: E402

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("bl_common", P.ROOT / "scripts" / "baselines" / "common.py")
B = importlib.util.module_from_spec(_spec)                # baselines: LLM client, chat_retry, run_pool, gen_params
_spec.loader.exec_module(B)

MODELS = ("glm-4.7", "gpt-6-luna")
ARMS = ("A1", "A2")
TABLES = ("H1", "H2", "H3", "K", "C", "S", "R", "B", "A")


def parse_letter(text: str, n: int):
    """The reply's option letter: the whole reply if it is one letter (markdown and punctuation stripped), else
    'option / answer / choice X', else the last standalone valid letter of the last non-empty line."""
    valid = set(P.LETTERS[:n])
    t = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    bare = t.strip("*`'\"., \n()[]")
    if bare in valid:
        return bare
    for m in re.finditer(r"(?:option|answer(?:\s+is)?|choice)\s*[:\-]?\s*\**\(?([A-Za-z])\b", t, flags=re.I):
        if m.group(1) in valid:
            return m.group(1)
    lines = [ln for ln in t.splitlines() if ln.strip()]
    for ln in ([lines[-1]] if lines else []) + [t]:
        hits = [m.group(1) for m in re.finditer(r"(?<![A-Za-z])([A-Za-z])(?![A-Za-z])", ln) if m.group(1) in valid]
        if hits:
            return hits[-1]
    return None


def run(model: str, workers: int, limit: int | None):
    out = P.RAW / f"api__{model}.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(l)["pid"] for l in out.read_text().splitlines()}
    rows = [json.loads(l) for l in P.PROMPTS.read_text().splitlines()]
    jobs = [r for r in rows if r["arm"] in ARMS and r["pid"] not in done]
    if limit:
        jobs = jobs[:limit]
    llm = B.LLM()
    gp = B.gen_params(model, "answer")

    def fn(r):
        res = B.chat_retry(llm, model, r["messages"], tag="plugin_api", seed=0, **gp)
        L = parse_letter(res.text, r["n"])
        return {"pid": r["pid"], "letter": L, "choice": None if L is None else r["perm"][P.LETTERS.index(L)],
                "text": res.text, "usage": res.usage, "cached": res.cached, "model_reported": res.model_reported}

    t0 = time.time()
    res = B.run_pool(fn, [(r,) for r in jobs], workers=workers, label=model, log_every=100)
    with out.open("a") as f:
        for x in res:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(f"[api] {model}: {len(res)} calls in {time.time() - t0:.0f}s; unparsed {sum(x['letter'] is None for x in res)}")


def summary():
    plug = {(r["src"], r["qid"], r["setting"]): r for r in map(json.loads, P.PLUGIN.read_text().splitlines())}
    meta = {r["pid"]: r for r in map(json.loads, P.PROMPTS.read_text().splitlines())}
    rng = np.random.default_rng(P.SEED)
    out = {}
    for model in MODELS:
        p = P.RAW / f"api__{model}.jsonl"
        if not p.exists():
            continue
        acc = {}
        for x in map(json.loads, p.read_text().splitlines()):
            m = meta[x["pid"]]
            r = plug[(m["src"], m["qid"], m["setting"])]
            if x["choice"] is None:
                c = 0.0
            elif m["src"] == "rxnopt":
                c = float(x["choice"] in r["answer"])
            else:
                c = float(r["rel"][x["choice"]] >= 0.95)
            acc.setdefault((m["src"], m["qid"], m["setting"]), {}).setdefault(m["arm"], []).append(c)
        res = {}
        keys = [k for k, v in acc.items() if all(len(v.get(a, [])) == 2 for a in ARMS)]
        rx = [k for k in keys if k[0] == "rxnopt" and plug[k]["split"] == "test"]
        ho = [k for k in keys if k[0] != "rxnopt" and k[2] == "Z"]
        for name, ks in (("rxnopt_test", rx), ("heldout_Z", ho)):
            a = {arm: np.array([np.mean(acc[k][arm]) for k in ks]) for arm in ARMS}
            d = a["A2"] - a["A1"]
            if name == "rxnopt_test":
                pp = np.array([plug[k]["paper"] for k in ks])
                up = np.unique(pp)
                idx = {u: np.flatnonzero(pp == u) for u in up}
                bs = np.array([d[np.concatenate([idx[u] for u in rng.choice(up, len(up))])].mean() for _ in range(4000)])
                est = d.mean()
                accs = {arm: float(a[arm].mean()) for arm in ARMS}
            else:
                tb = np.array([plug[k]["table"] for k in ks])
                ts = [t for t in TABLES if (tb == t).any()]
                idx = {t: np.flatnonzero(tb == t) for t in ts}
                est = np.mean([d[idx[t]].mean() for t in ts])
                bs = np.array([np.mean([d[rng.choice(idx[t], len(idx[t]))].mean() for t in ts]) for _ in range(4000)])
                accs = {arm: float(np.mean([a[arm][idx[t]].mean() for t in ts])) for arm in ARMS}
            res[name] = {"n": len(ks), "acc": accs, "A2-A1": {
                "est": float(est), "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)),
                "p": float(min(1, 2 * min((bs <= 0).mean(), (bs >= 0).mean())))}}
        out[model] = res
    P.RES.mkdir(parents=True, exist_ok=True)
    (P.RES / "api_results.json").write_text(json.dumps(out, indent=1))
    L = ["# Plug-in experiment, secondary API arms (A1 vs A2 by generation)", "",
         "| backbone | population | n | A1 % | A2 % | A2 - A1 points [95% CI] (p) |", "|---|---|---|---|---|---|"]
    for m, res in out.items():
        for name, e in res.items():
            c = e["A2-A1"]
            L.append(f"| {m} | {name} | {e['n']} | {100 * e['acc']['A1']:.1f} | {100 * e['acc']['A2']:.1f} | "
                     f"{100 * c['est']:+.1f} [{100 * c['lo']:+.1f}, {100 * c['hi']:+.1f}] ({c['p']:.3f}) |")
    (P.RES / "api_results.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run")
    r.add_argument("--model", required=True, choices=MODELS)
    r.add_argument("--workers", type=int, default=3)
    r.add_argument("--limit", type=int)
    sp.add_parser("summary")
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.model, a.workers, a.limit)
    else:
        summary()


if __name__ == "__main__":
    main()
