"""Idea #2 pilot: SMILES-orbit voting vs ordinary self-consistency on MolecularIQ single_count (tool-free).

Conditions (same backbone, same number of calls per item):
  direct      canonical question SMILES, greedy
  sc5         same SMILES string, 5 samples at T=0.8, majority vote
  orbit5      5 random re-serialisations of the same molecule (RDKit doRandom), T=0.8, majority vote
  orbit5g     5 random re-serialisations, greedy (T=0): diversity comes only from the representation orbit

Usage: .venv/bin/python scripts/brainstorm_C/orbit_pilot.py --model glm-4.5-air --limit 120 --workers 2
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, RDLogger

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemharness.llm import LLM, extract_json  # noqa: E402

RDLogger.DisableLog("rdApp.*")
RAW = ROOT / "runs" / "raw" / "brainstorm_C"
RES = ROOT / "runs" / "results" / "brainstorm_C"

SYSTEM = ("You are an expert cheminformatician. Answer molecular counting questions about a SMILES string without any software: "
          "parse the SMILES carefully (ring closures, branches, aromaticity), reason briefly (under 200 words), "
          "then give the final JSON object on the last line.")


def random_smiles(smi: str, seed: int) -> str | None:
    m = Chem.MolFromSmiles(smi)
    if m is None:
        return None
    return Chem.MolToSmiles(m, doRandom=True, canonical=False, isomericSmiles=True) if seed else Chem.MolToSmiles(m)


def canon(smi):
    m = Chem.MolFromSmiles(smi)
    return Chem.MolToSmiles(m) if m else None


def answer_of(text: str, key: str):
    js = extract_json(text)
    if not js:
        return None
    if key in js:
        v = js[key]
    elif len(js) == 1:
        v = list(js.values())[0]
    else:
        return None
    if isinstance(v, (int, float)):
        return int(round(v))
    if isinstance(v, str):
        s = v.strip()
        if re.fullmatch(r"-?\d+", s):
            return int(s)
        return s
    return None


def norm_target(v):
    if isinstance(v, (int, float)):
        return int(round(v))
    return str(v).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="glm-4.5-air")
    ap.add_argument("--limit", type=int, default=120)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--tag", default="orbit")
    args = ap.parse_args()
    df = pd.read_parquet(ROOT / "data/raw/moleculariq/data/single_count-00000-of-00001.parquet")
    rows = df.to_dict("records")
    rng = random.Random(args.seed)
    rng.shuffle(rows)
    # stratify: round-robin over features
    byf = {}
    for r in rows:
        byf.setdefault(r["features"], []).append(r)
    items = []
    while len(items) < args.limit and any(byf.values()):
        for f in list(byf):
            if byf[f] and len(items) < args.limit:
                items.append(byf[f].pop())
    llm = LLM()

    def ask(question: str, seed: int, temperature: float):
        res = llm.chat(args.model, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}],
                       tag=f"bC_moleculariq_{args.tag}", seed=seed, temperature=temperature, max_tokens=1200)
        u = res.usage or {}
        return res.text, int(u.get("prompt_tokens", 0) or 0), int(u.get("completion_tokens", 0) or 0)

    def work(r):
        meta = json.loads(r["metadata"]) if isinstance(r["metadata"], str) else r["metadata"]
        q_smi = meta["smiles"]
        target = json.loads(r["target"]) if isinstance(r["target"], str) else r["target"]
        key = list(target.keys())[0]
        gold = norm_target(target[key])
        q = r["question"]
        assert q_smi in q, "question SMILES not found"
        out = {"uid": r["uid"], "features": r["features"], "complexity_bin": r["complexity_bin"], "gold": gold, "key": key, "methods": {}}
        # direct
        t, pi, po = ask(q, 0, 0.0)
        a = answer_of(t, key)
        out["methods"]["direct"] = {"answer": a, "correct": a == gold, "pin": pi, "pout": po}
        # sc5
        answers, pin, pout = [], 0, 0
        for s in range(1, 6):
            t, pi, po = ask(q, s, 0.8)
            answers.append(answer_of(t, key)); pin += pi; pout += po
        vote = Counter(x for x in answers if x is not None)
        a = vote.most_common(1)[0][0] if vote else None
        out["methods"]["sc5"] = {"answers": answers, "answer": a, "correct": a == gold, "pin": pin, "pout": pout,
                                 "any_correct": gold in answers}
        # orbit5 (T=0.8) and orbit5g (T=0)
        for name, temp in (("orbit5", 0.8), ("orbit5g", 0.0)):
            answers, pin, pout = [], 0, 0
            for s in range(1, 6):
                rs = random_smiles(q_smi, s)
                qq = q.replace(q_smi, rs)
                t, pi, po = ask(qq, s, temp)
                answers.append(answer_of(t, key)); pin += pi; pout += po
            vote = Counter(x for x in answers if x is not None)
            a = vote.most_common(1)[0][0] if vote else None
            out["methods"][name] = {"answers": answers, "answer": a, "correct": a == gold, "pin": pin, "pout": pout,
                                    "any_correct": gold in answers, "agreement": (vote.most_common(1)[0][1] / 5) if vote else 0}
        return out

    recs = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(work, it) for it in items]
        for i, f in enumerate(as_completed(futs), 1):
            try:
                recs.append(f.result())
            except Exception as e:  # noqa: BLE001
                print("ERR", repr(e), file=sys.stderr)
            if i % 20 == 0 or i == len(items):
                print(f"  {i}/{len(items)}", file=sys.stderr)
    out_raw = RAW / f"moleculariq_{args.model}_{args.tag}.jsonl"
    with open(out_raw, "w") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    # summary
    rng2 = np.random.default_rng(0)
    summ = {"model": args.model, "n": len(recs), "methods": {}}
    base = np.array([r["methods"]["direct"]["correct"] for r in recs], float)
    for m in ("direct", "sc5", "orbit5", "orbit5g"):
        a = np.array([r["methods"][m]["correct"] for r in recs], float)
        idx = rng2.integers(0, len(a), size=(4000, len(a)))
        d = {"acc": float(a.mean()), "acc_ci": [float(np.percentile(a[idx].mean(1), 2.5)), float(np.percentile(a[idx].mean(1), 97.5))],
             "tokens_out_per_item": float(np.mean([r["methods"][m]["pout"] for r in recs]))}
        if m != "direct":
            dd = (a[idx] - base[idx]).mean(1)
            d["delta_vs_direct"] = float(a.mean() - base.mean()); d["delta_ci"] = [float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))]
            d["any_correct"] = float(np.mean([r["methods"][m]["any_correct"] for r in recs]))
        summ["methods"][m] = d
    sc = np.array([r["methods"]["sc5"]["correct"] for r in recs], float)
    ob = np.array([r["methods"]["orbit5"]["correct"] for r in recs], float)
    idx = rng2.integers(0, len(sc), size=(4000, len(sc)))
    dd = (ob[idx] - sc[idx]).mean(1)
    summ["orbit5_minus_sc5"] = {"delta": float(ob.mean() - sc.mean()), "ci": [float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))]}
    # by complexity bin
    summ["by_complexity"] = {}
    for b in sorted(set(r["complexity_bin"] for r in recs)):
        sub = [r for r in recs if r["complexity_bin"] == b]
        summ["by_complexity"][b] = {m: float(np.mean([r["methods"][m]["correct"] for r in sub])) for m in ("direct", "sc5", "orbit5", "orbit5g")}
        summ["by_complexity"][b]["n"] = len(sub)
    json.dump(summ, open(RES / f"moleculariq_{args.model}_{args.tag}.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
