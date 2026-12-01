"""E6 add-on: realized gain from retrieving one admitted near-duplicate (run 0 only).

For each admission gate (run 0), every item that has at least one admitted near-duplicate is
re-asked at T=0 with the most similar admitted neighbour's problem and stored solution shown as a
worked example. Items without an admitted neighbour keep their stateless answer. A control arm shows
a random admitted, non-neighbour item of the same subset instead, to separate "near-duplicate
transfer" from "any worked example in context".

This is transductive (memory built from the test items themselves, order ignored), so it is an
optimistic estimate for a streaming memory, but a realized one, unlike the counting upper bound.

Usage: python scripts/e6_scibench/replay.py --model deepseek-flash [--version v229]
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402
from chemharness.llm import LLM  # noqa: E402
from common import RES, isclose, load_version, norm_text, parse_nl_answer, prompt_units, score  # noqa: E402
from run import NL_SYS, user_msg  # noqa: E402


def sim_matrix(items):
    from sklearn.feature_extraction.text import TfidfVectorizer

    def clean(t):
        t = norm_text(t)
        for p in analyze.PREAMBLES:
            t = re.sub(p, "", t)
        return t.strip()

    X = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit_transform([clean(i.text) for i in items])
    return (X @ X.T).toarray()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--version", default="v229")
    args = ap.parse_args()
    items = load_version(args.version)
    n = len(items)
    prompts = prompt_units()
    P = analyze.load_preds(args.model)
    R = analyze.per_item(args.model, items, P)
    nbrs = analyze.neighbors(items)
    S = sim_matrix(items)
    PR = [k >= 2 for k in R["prior_k"]]
    s = 0
    # stored solution text per gate
    direct_txt = [P["direct"][(it.key, 0)]["text"] for it in items]
    sc_txt = []
    for i, it in enumerate(items):
        v = R["sc_pred"][s][i]
        txt = ""
        for x in analyze.SC_SEEDS[s]:
            r = P["sc"].get((it.key, x))
            if r and isclose(r.get("pred"), v):
                txt = r["text"]
                break
        sc_txt.append(txt)
    agree = [isclose(R["dpred"][s][i], R["ppred"][s][i]) for i in range(n)]
    gates = {
        "Dual-stream agreement": (agree, R["direct"][s], direct_txt),
        "NL self-consistency >= 4/5": ([k >= 4 for k in R["sc_sup"][s]], R["sc"][s], sc_txt),
        "Oracle (gold-verified)": (R["direct"][s], R["direct"][s], direct_txt),
    }
    llm = LLM()
    rng = random.Random(0)
    out = {}
    for gname, (A, stored_correct, txt) in gates.items():
        jobs, meta = [], []
        for i, it in enumerate(items):
            cands = [j for j in nbrs[i] if A[j] and txt[j]]
            if not cands:
                continue
            j = max(cands, key=lambda b: S[i, b])
            pool = [k for k in range(n) if A[k] and txt[k] and k != i and k not in nbrs[i]
                    and items[k].subset == it.subset and items[k].key != it.key]
            k = rng.choice(pool) if pool else None
            for arm, ex in (("nbr", j), ("ctrl", k)):
                if ex is None:
                    continue
                u = ("Below is a worked example of a related problem that was solved earlier.\n\n"
                     f"Example problem: {user_msg(prompts[items[ex].key])}\n\nExample solution:\n{txt[ex]}\n\n"
                     f"Now solve the following problem.\n\n{user_msg(prompts[it.key])}")
                jobs.append(dict(messages=[{"role": "system", "content": NL_SYS}, {"role": "user", "content": u}],
                                 tag=f"e6_replay_{arm}", max_tokens=3000, temperature=0.0, seed=0))
                meta.append((i, arm, ex))
        res = llm.batch(args.model, jobs)
        new = {"nbr": {}, "ctrl": {}}
        nbr_used = {}
        for (i, arm, ex), r in zip(meta, res):
            new[arm][i] = score(parse_nl_answer(r.text), items[i])
            if arm == "nbr":
                nbr_used[i] = ex
        base = R["direct"][s]
        d = {"n": n, "n_retrieved": len(new["nbr"]), "stateless_acc": sum(base) / n}
        for arm in ("nbr", "ctrl"):
            flags = [new[arm].get(i, base[i]) if i in new["nbr"] else base[i] for i in range(n)]
            fixed = [i for i in new[arm] if new[arm][i] and not base[i]]
            broken = [i for i in new[arm] if not new[arm][i] and base[i]]
            d[arm] = {"acc": sum(flags) / n, "fixed": len(fixed), "broken": len(broken),
                      "fixed_not_prior_recoverable": sum(1 for i in fixed if not PR[i]),
                      "n_queried": len(new[arm])}
            if arm == "nbr":
                d[arm]["fixed_with_neighbour_correct"] = sum(1 for i in fixed if stored_correct[nbr_used[i]])
        d["retrieved_neighbour_stored_answer_correct"] = sum(stored_correct[j] for j in nbr_used.values())
        out[gname] = d
        print(gname, json.dumps(d))
    p = RES / f"replay_{args.model.replace(':', '_')}_{args.version}.json"
    p.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
