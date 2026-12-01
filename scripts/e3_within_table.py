"""E3-B: learning from outcomes already paid for in the same screening table.

RxnOptBench "reference" questions show 2-5 earlier rows of the same table (conditions + observed
outcome); the matching "control" questions are identical without them. Arms, per backbone:
  stateless      model scores the candidate options only                         (control prompt)
  refs_prompt    references shown in the prompt (the benchmark's own setting)
  ledger_refs    the model scores options AND the reference rows blind (one call, same scale);
                 residuals on the reference rows (observed - estimated yield) are attributed
                 additively to the condition values they contain (ridge, per question), and the
                 option estimates are corrected: choose argmax(p + ê)
  ledger_refs+prompt   same correction applied on top of the refs_prompt estimates
Outputs runs/results/e3_within_table.{json,md}; per-question records in runs/e3/within_table/.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chemharness import rxnopt, stream  # noqa: E402
from chemharness.llm import LLM, extract_json  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs"


def norm(c: str) -> str:
    c = re.sub(r"\(.*?\)", " ", c.lower())
    return re.sub(r"[^a-z0-9]+", " ", c).strip()


def ref_as_option(ref: dict, keys: list[str]) -> dict:
    conds = ref.get("conditions", {})
    return {k: rxnopt._vals(conds.get(k)) for k in keys}


def ref_yield(ref: dict) -> float | None:
    oc = ref.get("outcome", {})
    y = oc.get("yield")
    if y is None:
        return None
    ee = oc.get("ee")
    if ee is not None:  # usefulness on the same scale the prompt asks for
        y = y * (0.5 + abs(float(ee)) / 200.0)
    return float(y)


def option_feats(opt: dict) -> dict:
    f = {}
    for k, vs in opt.items():
        for c, s in vs:
            f[f"{k}|{norm(c)}"] = 1.0
    return f


def additive_correction(ref_opts, ref_res, opts, alpha: float = 1.0) -> np.ndarray:
    """Ridge on identity features of the reference rows; predicts residual for the options."""
    vocab = {}
    for o in ref_opts + opts:
        for k in option_feats(o):
            vocab.setdefault(k, len(vocab))
    def mat(os_):
        X = np.zeros((len(os_), len(vocab)))
        for i, o in enumerate(os_):
            for k, v in option_feats(o).items():
                X[i, vocab[k]] = v
        return X
    Xr, Xo = mat(ref_opts), mat(opts)
    r = np.asarray(ref_res)
    mu = r.mean()
    # shrink towards the mean residual of the table; features absent from refs get only the mean
    w = np.linalg.solve(Xr.T @ Xr + alpha * np.eye(len(vocab)), Xr.T @ (r - mu))
    return mu + Xo @ w


def parse(text, n):
    d = extract_json(text)
    if not d or not isinstance(d.get("yields"), list) or len(d["yields"]) != n:
        return None
    try:
        return [float(v) for v in d["yields"]]
    except (TypeError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--alpha", type=float, default=1.0)
    args = ap.parse_args()
    ref_items = rxnopt.load(("single_ref", "all_ref"))
    ctl = {it.id: it for it in rxnopt.load(("single_refctl", "all_refctl"))}
    llm = LLM()
    summary = {}
    for model in args.models:
        jobs_comb, jobs_prompt, keep = [], [], []
        for it in ref_items:
            refs = [r for r in it.refs if ref_yield(r) is not None]
            if len(refs) < 2:
                continue
            keys = list(it.varying_keys)
            comb = copy.copy(it)
            comb.options = it.options + [ref_as_option(r, keys) for r in refs]
            comb.refs = []
            jobs_comb.append(dict(messages=rxnopt.prior_messages(comb), tag="e3w_comb", max_tokens=1500, temperature=0.0))
            jobs_prompt.append(dict(messages=rxnopt.prior_messages(it, with_refs=True), tag="e3w_refprompt",
                                    max_tokens=1500, temperature=0.0))
            keep.append((it, refs, comb))
        rc = llm.batch(model, jobs_comb)
        rp = llm.batch(model, jobs_prompt)
        recs = []
        for (it, refs, comb), a, b in zip(keep, rc, rp):
            yc = parse(a.text, comb.n)
            yp = parse(b.text, it.n)
            if yc is None:
                continue
            n = it.n
            p_opt = np.asarray(yc[:n])
            p_ref = np.asarray(yc[n:])
            obs = np.asarray([ref_yield(r) for r in refs])
            corr = additive_correction(comb.options[n:], obs - p_ref, comb.options[:n], args.alpha)
            def pick(v):
                v = np.asarray(v, dtype=float)
                return int(np.argmax(v + 1e-9 * np.arange(len(v))[::-1]))
            arms = {"stateless": pick(p_opt), "ledger_refs": pick(p_opt + corr)}
            if yp is not None:
                arms["refs_prompt"] = pick(yp)
                arms["ledger_refs+prompt"] = pick(np.asarray(yp) + corr)
            rec = {"id": it.id, "paper": it.doi, "subset": it.subset, "n": n, "n_refs": len(refs)}
            for k, j in arms.items():
                rec[f"acc_{k}"] = int(j in it.answer)
                rec[f"util_{k}"] = it.rel[j]
            recs.append(rec)
        (OUT / "e3" / "within_table").mkdir(parents=True, exist_ok=True)
        tag = model.replace(":", "_")
        with open(OUT / "e3" / "within_table" / f"{tag}.jsonl", "w") as f:
            for r in recs:
                f.write(json.dumps(r) + "\n")
        res = {}
        for sub in ("single_ref", "all_ref"):
            rr = [r for r in recs if r["subset"] == sub and "acc_refs_prompt" in r]
            row = {"n": len(rr)}
            for k in ("stateless", "refs_prompt", "ledger_refs", "ledger_refs+prompt"):
                row[f"acc_{k}"] = float(np.mean([r[f"acc_{k}"] for r in rr]))
            for k in ("refs_prompt", "ledger_refs", "ledger_refs+prompt"):
                m, ci, _ = stream.paired_ci(rr, f"acc_{k}", "acc_stateless")
                row[f"d_{k}"] = m
                row[f"ci_{k}"] = ci
            m, ci, _ = stream.paired_ci(rr, "acc_ledger_refs+prompt", "acc_refs_prompt")
            row["d_ledger_on_top_of_prompt"] = m
            row["ci_ledger_on_top_of_prompt"] = ci
            res[sub] = row
            print(f"{model:24s} {sub:10s} n={row['n']:4d} stateless={row['acc_stateless']:.3f} "
                  f"refs_prompt={row['acc_refs_prompt']:.3f} ledger_refs={row['acc_ledger_refs']:.3f} "
                  f"both={row['acc_ledger_refs+prompt']:.3f}  ledger-on-top Δ={m:+.3f} [{ci[0]:+.3f},{ci[1]:+.3f}]", flush=True)
        summary[model] = res
    (OUT / "results").mkdir(parents=True, exist_ok=True)
    prev = {}
    p = OUT / "results" / "e3_within_table.json"
    if p.exists():
        prev = json.loads(p.read_text())
    prev.update(summary)
    p.write_text(json.dumps(prev, indent=1))
    print("spend:", [r for r in llm.spend() if r[1] in [m.split(':')[0] for m in args.models]])


if __name__ == "__main__":
    main()
