"""Test L: every arm once (research/prereg/similarity_vs_structure_prereg.md section L; research/prereg/test_L_addendum.md).

Subcommands
  freeze   writes runs/results/test_L/manifest.txt: sha256 of every repository module the run imports, the three test-L
           scripts, the data files, the question file, the pre-registration, the addendum and the build summary.
  models   verifies the manifest; non-LLM arms on every question (NN-copy, kNN-mean, ARC-GP v3 on all sources and on
           the 3 retrieved sources, contextual GP on all sources), settings Z and R; writes runs/test_L/models.json
           (refuses if it exists).
  llm      verifies the manifest; the two LLM arms x two settings for one backbone through the SQLite cache (API errors
           are re-tried by baselines/common.chat_retry, never scored); writes runs/test_L/llm__<model>.jsonl (refuses
           if it exists).
  smoke    pipeline check of `models` on the first --limit targets per table, output to --out (outside the repo; not
           inspected beyond errors / shapes / timing).

Usage: .venv/bin/python -I scripts/test_L/run.py freeze
       .venv/bin/python -I scripts/test_L/run.py models --workers 8
       .venv/bin/python -I scripts/test_L/run.py llm --model glm-4.5-air --workers 3
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import hashlib
import json
import multiprocessing as mp
import sys
import time
import traceback
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts" / "mech_role", ROOT / "scripts" / "arcgp", ROOT / "scripts" / "holdout_v2",
           ROOT / "scripts" / "test_L"):
    sys.path.insert(0, str(_p))

import build as BLD  # noqa: E402

from chemharness import arcgp as A  # noqa: E402

QDIR = BLD.QDIR
QFILE = BLD.QFILE
RES = BLD.RES
MANIFEST = RES / "manifest.txt"
MODELS = QDIR / "models.json"
PREREG = ROOT / "research" / "prereg" / "similarity_vs_structure_prereg.md"
ADDENDUM = ROOT / "research" / "prereg" / "test_L_addendum.md"
DATA = [ROOT / "data" / "raw" / "hte3_bandit_opt" / "datasets_merck-cn.csv",
        ROOT / "data" / "raw" / "hte3_bandit_opt" / "datasets_nib-etoh.csv",
        ROOT / "data" / "raw" / "hte3_bandit_opt" / "datasets_nib-meoh.csv",
        ROOT / "data" / "raw" / "hte_arylation" / "experiment_index.csv"]
TIE_TOL = 1e-6                  # model scores: options within TIE_TOL * (1 + |max|) of the maximum are tied
SETTINGS = ("Z", "R")
LLM_ARMS = ("knowledge", "retrieval")

_Q: dict = {}
_DATA: dict = {}


# ================================================================================================ manifest
def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def code_files() -> list:
    import analyze  # noqa: F401
    import contextual_gp  # noqa: F401
    import run_holdout  # noqa: F401
    import run_v2  # noqa: F401
    import protodec  # noqa: F401
    sys.path.insert(0, str(ROOT / "scripts" / "baselines"))
    import common  # noqa: F401
    from chemharness import llm  # noqa: F401
    mods = []
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if f and Path(f).resolve().is_relative_to(ROOT) and ".venv" not in Path(f).parts:
            mods.append(str(Path(f).resolve().relative_to(ROOT)))
    mods.append(str(Path(__file__).resolve().relative_to(ROOT)))
    return sorted(set(mods) | {"scripts/holdout_v2/reaction.proto"})


def freeze(reason: str | None):
    if MANIFEST.exists() and not reason:
        raise SystemExit("manifest exists; re-freezing needs --reason")
    import run_v2 as V
    L = ["# Test L manifest (sha256). Written by scripts/test_L/run.py freeze (step 3 of section L).",
         f"# created {time.strftime('%Y-%m-%d %H:%M:%S')}" + (f"; re-freeze reason: {reason}" if reason else ""),
         "# code (every repository module imported by build / run / analyze), data, question file (git-ignored, "
         "per-question), pre-registration, addendum, build summary.", ""]
    for f in code_files():
        L.append(f"{sha(ROOT / f)}  {f}")
    for p in DATA + [V.DEFAULT["K"], V.DEFAULT["C"], QFILE, PREREG, ADDENDUM, BLD.SUMMARY]:
        L.append(f"{sha(p)}  {Path(p).resolve().relative_to(ROOT)}")
    MANIFEST.write_text("\n".join(L) + "\n")
    print(MANIFEST.read_text())


def check_manifest():
    if not MANIFEST.exists():
        raise SystemExit("no manifest: run `freeze` first")
    bad = []
    for line in MANIFEST.read_text().splitlines():
        parts = line.split("  ", 1)
        if len(parts) == 2 and len(parts[0]) == 64:
            if not (ROOT / parts[1]).exists() or sha(ROOT / parts[1]) != parts[0]:
                bad.append(parts[1])
    if bad:
        raise SystemExit(f"manifest mismatch, refusing to run: {bad}")


# ================================================================================================ helpers
def load_questions() -> list:
    return json.loads(QFILE.read_text())["questions"]


def first_max(score, tol: float) -> tuple:
    s = np.asarray(score, float)
    mx = float(np.max(s))
    tied = np.flatnonzero(s >= mx - tol * (1.0 + abs(mx)))
    return int(tied[0]), [int(x) for x in tied]


def src_rel_grid(d: dict, s: int) -> np.ndarray:
    g = np.full(d["basis"].N, np.nan)
    g[d["idx"][s]] = d["cs"][s].rel
    return g


def cgp_post_mean(ma: np.ndarray, Sa: np.ndarray, s2: float, O: list, y: np.ndarray) -> np.ndarray:
    """Contextual-GP posterior mean on the target's cells after observations y (raw) at O: exactly the mean of
    contextual_gp.target_scores (standardised observations, vague intercept, noise s2)."""
    import contextual_gp as CG
    import transfer_bo as TB
    from scipy.linalg import cho_factor, cho_solve
    ys = TB.standardise(y)
    KO = Sa[np.ix_(O, O)] + CG.NU2 + s2 * np.eye(len(O))
    cf = cho_factor(KO, lower=True)
    KxO = Sa[:, O] + CG.NU2
    return ma + KxO @ cho_solve(cf, ys - ma[O])


# ================================================================================================ non-LLM arms
def model_job(qid: str) -> dict:
    warnings.simplefilter("ignore", RuntimeWarning)
    import contextual_gp as CG
    t0 = time.time()
    q = _Q[qid]
    tb, ti = q["table"], q["ti"]
    d = _DATA[tb]
    cs, basis = d["cs"], d["basis"]
    t = cs[ti]
    y = t.y
    avail = d["idx"][ti]
    O = list(q["R_rows"])
    budget = q["budget"]
    out = {"qid": qid, "res": {}, "errors": {}}
    sets = {s: q["options"][s] for s in SETTINGS if q["options"][s] is not None}
    # NN-copy and kNN-mean (data only)
    top = q["top3"]
    for s, opts in sets.items():
        g = [int(avail[p]) for p in opts]
        v = d["Y"][top[0], g]
        k, tied = first_max(v, 0.0)
        out["res"].setdefault("nn_copy", {})[s] = {"pick": k, "tied": tied}
        rm = np.mean([src_rel_grid(d, j)[g] for j in top], 0)
        k, tied = first_max(rm, 0.0)
        out["res"].setdefault("knn_mean", {})[s] = {"pick": k, "tied": tied, "score": rm.tolist()}
    # ARC-GP v3 (holdout preset), all sources and the 3 retrieved sources
    src_all = [j for j in range(len(cs)) if j != ti]
    for arm, src in (("arc_all", src_all), ("arc_3", sorted(top))):
        try:
            Dt = d["D"].restrict(src, ti)
            Y = d["Y"][src]
            held = A.nested_loso(Y, basis, Dt, A.preset("v2"))
            arc = A.ARCGP(basis, A.preset("v3")).fit(Y, Dt, walk_cap=budget + 1, held=held)
            tm = arc.target_model(avail)
            m = {"Z": tm.prior_mean(), "R": tm.condition(O, y[O]).mean()}
            for s, opts in sets.items():
                sc = m[s][opts]
                k, tied = first_max(sc, TIE_TOL)
                out["res"].setdefault(arm, {})[s] = {"pick": k, "tied": tied, "score": sc.tolist()}
            out.setdefault("info", {})[arm] = {"kernels": Dt.names, "n_sources": len(src)}
        except Exception as e:                       # noqa: BLE001
            out["errors"][arm] = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}"
    # contextual GP (one shared context kernel), all sources
    try:
        Dt = d["D"].restrict(src_all, ti)
        gp = CG.fit_for_target(basis, d["Y"][src_all], Dt)
        mz, S = gp.zero_shot()
        ma, Sa = mz[avail], S[np.ix_(avail, avail)]
        m = {"Z": ma, "R": cgp_post_mean(ma, Sa, gp.s2, O, y[O])}
        for s, opts in sets.items():
            sc = m[s][opts]
            k, tied = first_max(sc, TIE_TOL)
            out["res"].setdefault("cgp", {})[s] = {"pick": k, "tied": tied, "score": sc.tolist()}
        out.setdefault("info", {})["cgp"] = {"hyper": gp.hyper()}
    except Exception as e:                           # noqa: BLE001
        out["errors"]["cgp"] = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}"
    out["sec"] = round(time.time() - t0, 2)
    return out


def run_models(workers: int, limit: int | None, out_path: Path):
    global _Q, _DATA
    Q = load_questions()
    if limit:
        keep = []
        for tb in BLD.TABLES:
            keep += [q for q in Q if q["table"] == tb][:limit]
        Q = keep
    _Q = {q["qid"]: q for q in Q}
    _DATA = BLD.load_tables()
    t0 = time.time()
    order = sorted(_Q, key=lambda k: -_DATA[_Q[k]["table"]]["basis"].N)     # big grids first
    with mp.get_context("fork").Pool(workers) as p:
        res = []
        for i, r in enumerate(p.imap_unordered(model_job, order, chunksize=1), 1):
            res.append(r)
            if i % 20 == 0 or i == len(order):
                print(f"[models] {i}/{len(order)} ({time.time() - t0:.0f}s); errors so far "
                      f"{sum(bool(x['errors']) for x in res)}", flush=True)
    res = {r["qid"]: r for r in res}
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0)),
           "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
           "manifest_sha256": sha(MANIFEST) if MANIFEST.exists() else None,
           "rows": [res[q["qid"]] for q in Q]}
    out_path.write_text(json.dumps(out))
    errs = {r["qid"]: list(r["errors"]) for r in out["rows"] if r["errors"]}
    print(f"[models] wrote {out_path}; {len(out['rows'])} questions; errors: {errs if errs else 'none'}; "
          f"mean sec {np.mean([r['sec'] for r in out['rows']]):.1f}")
    print("STAGE models-done", flush=True)


# ================================================================================================ LLM arms
def run_llm(model: str, workers: int, limit: int | None):
    sys.path.insert(0, str(ROOT / "scripts" / "baselines"))
    import common as C
    out_path = QDIR / f"llm__{model}.jsonl"
    if out_path.exists() and not limit:
        raise SystemExit(f"{out_path.name} exists: every arm is run once")
    Q = load_questions()
    if limit:
        Q = Q[:limit]
    jobs = [(q, s, a) for q in Q for s in SETTINGS if q["options"][s] is not None for a in LLM_ARMS]
    llm = C.LLM()
    gp = C.gen_params(model, "answer")

    def fn(q, s, a):
        r = C.chat_retry(llm, model, q["messages"][f"{a}_{s}"], tag="test_L", seed=0, **gp)
        n = len(q["options"][s])
        ys, best = C.parse_yields(r.text, n)
        return {"qid": q["qid"], "setting": s, "arm": a, "n": n, "yields": ys, "best": best,
                "choice": C.choose(ys, best, n), "parse_yields_ok": ys is not None, "parse_best_ok": best is not None,
                "text": r.text, "model_reported": r.model_reported, "usage": r.usage, "cached": r.cached}

    t0 = time.time()
    res = C.run_pool(fn, jobs, workers=workers, label=model, log_every=50)
    with open(out_path if not limit else QDIR / f"smoke_llm__{model}.jsonl", "w") as f:
        for r in res:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    pt = sum(int((r["usage"] or {}).get("prompt_tokens") or 0) for r in res)
    ct = sum(int((r["usage"] or {}).get("completion_tokens") or 0) for r in res)
    print(f"[llm] {model}: {len(res)} calls ({sum(r['cached'] for r in res)} cached) in {time.time() - t0:.0f}s; "
          f"parse failures: yields {sum(not r['parse_yields_ok'] for r in res)}, best "
          f"{sum(not r['parse_best_ok'] for r in res)}; tokens {pt} in / {ct} out", flush=True)
    print(f"STAGE llm-done {model}", flush=True)


# ================================================================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["freeze", "models", "llm", "smoke"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--reason", default=None)
    a = ap.parse_args()
    if a.cmd == "freeze":
        freeze(a.reason)
    elif a.cmd == "smoke":
        run_models(a.workers, a.limit or 2, Path(a.out))
    elif a.cmd == "models":
        check_manifest()
        if MODELS.exists():
            raise SystemExit("models.json exists: every arm is run once")
        run_models(a.workers, None, MODELS)
    elif a.cmd == "llm":
        check_manifest()
        run_llm(a.model, a.workers, a.limit)


if __name__ == "__main__":
    main()
