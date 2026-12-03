"""Test L2: every arm once (research/prereg/test_L2_prereg.md; rules in research/prereg/test_L2_addendum.md).

The arms are test L's, with unchanged settings (scripts/test_L/run.py, frozen at 7bd377b):
  - LLM arms: test L's `run_llm` itself, pointed at the L2 question file / output directory / manifest through that
    module's globals (same backbones, generation parameters, parser, SQLite cache and retry rule).
  - Non-LLM arms: `model_job` below is test L's `model_job` with one change forced by the L2 tables' missing cells
    (test L's tables were complete): ARC-GP and the contextual GP are fitted on the source matrix with NaN for missing
    cells (they impute additively inside, as on the development tables); NN-copy and kNN-mean read the additively
    imputed matrix (the same values the retrieval prompt shows), and kNN-mean's relative response divides by the
    maximum of the source's imputed row. On complete rows both are identical to test L. Helper functions
    (first_max, cgp_post_mean) and every ARC-GP / contextual-GP call and setting are test L's.

Subcommands
  freeze   runs/results/test_L2/manifest.txt: sha256 of every repository module imported, the four data files, the
           question file, the pre-registration, the addendum, the metadata and the build summary.
  models   verifies the manifest; non-LLM arms on every question -> runs/test_L2/models.json (refuses if it exists).
  llm      verifies the manifest; the two LLM arms x two settings for one backbone -> runs/test_L2/llm__<model>.jsonl.
  smoke    pipeline check of `models` on --limit targets per table of a question file built with --synthetic, output
           to --out (outside the repository).

Usage: .venv/bin/python -I scripts/test_L2/run_l2.py freeze
       .venv/bin/python -I scripts/test_L2/run_l2.py models --workers 8
       .venv/bin/python -I scripts/test_L2/run_l2.py llm --model glm-4.5-air --workers 3
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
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
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
sys.path.insert(0, str(ROOT / "scripts" / "test_L2"))

import build_l2 as B2  # noqa: E402
import run as RUN  # noqa: E402      (scripts/test_L/run.py, frozen)

from chemharness import arcgp as A  # noqa: E402

assert Path(RUN.__file__).resolve() == ROOT / "scripts" / "test_L" / "run.py"

QDIR, QFILE, RES = B2.QDIR, B2.QFILE, B2.RES
MANIFEST = RES / "manifest.txt"
MODELS = QDIR / "models.json"
PREREG = ROOT / "research" / "prereg" / "test_L2_prereg.md"
ADDENDUM = ROOT / "research" / "prereg" / "test_L2_addendum.md"
METADATA = RES / "metadata.json"
DATA = [B2.LD.FILES[tb] for tb in B2.TABLES]
TIE_TOL = RUN.TIE_TOL
SETTINGS = RUN.SETTINGS

_Q: dict = {}
_DATA: dict = {}


def install():
    """Point test L's runner at the L2 files (module globals only)."""
    RUN.QDIR, RUN.QFILE, RUN.MANIFEST = QDIR, QFILE, MANIFEST


# ================================================================================================ manifest
def code_files() -> list:
    import analyze_l2  # noqa: F401
    mods = RUN.code_files()
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if f and Path(f).resolve().is_relative_to(ROOT) and ".venv" not in Path(f).parts:
            mods.append(str(Path(f).resolve().relative_to(ROOT)))
    mods.append(str(Path(__file__).resolve().relative_to(ROOT)))
    return sorted(set(mods))


def freeze(reason: str | None):
    if MANIFEST.exists() and not reason:
        raise SystemExit("manifest exists; re-freezing needs --reason")
    L = ["# Test L2 manifest (sha256). Written by scripts/test_L2/run_l2.py freeze (step 3 of the pre-registration).",
         f"# created {time.strftime('%Y-%m-%d %H:%M:%S')}" + (f"; re-freeze reason: {reason}" if reason else ""),
         "# code (every repository module imported by build / run / analyze, incl. test L's frozen scripts), data, "
         "question file (git-ignored, per-question), pre-registration, addendum, metadata, build summary.", ""]
    for f in code_files():
        L.append(f"{RUN.sha(ROOT / f)}  {f}")
    for p in DATA + [QFILE, PREREG, ADDENDUM, METADATA, B2.SUMMARY]:
        L.append(f"{RUN.sha(p)}  {Path(p).resolve().relative_to(ROOT)}")
    MANIFEST.write_text("\n".join(L) + "\n")
    print(MANIFEST.read_text())


def check_manifest():
    install()
    RUN.check_manifest()


# ================================================================================================ non-LLM arms
def rel_grid(d: dict, s: int) -> np.ndarray:
    """Relative response of source s on every grid cell: imputed row / its maximum (test L: c.rel on a complete row)."""
    r = d["Y"][s]
    m = r.max()
    return r / m if m > 0 else np.zeros_like(r)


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
    Yfit = d["Y_nan"]                       # ARC-GP / contextual GP: NaN for missing cells (imputed inside)
    out = {"qid": qid, "res": {}, "errors": {}}
    sets = {s: q["options"][s] for s in SETTINGS if q["options"][s] is not None}
    top = q["top3"]
    for s, opts in sets.items():
        g = [int(avail[p]) for p in opts]
        v = d["Y"][top[0], g]               # imputed matrix (= the values the retrieval prompt shows)
        k, tied = RUN.first_max(v, 0.0)
        out["res"].setdefault("nn_copy", {})[s] = {"pick": k, "tied": tied}
        rm = np.mean([rel_grid(d, j)[g] for j in top], 0)
        k, tied = RUN.first_max(rm, 0.0)
        out["res"].setdefault("knn_mean", {})[s] = {"pick": k, "tied": tied, "score": rm.tolist()}
    src_all = [j for j in range(len(cs)) if j != ti]
    for arm, src in (("arc_all", src_all), ("arc_3", sorted(top))):
        try:
            Dt = d["D"].restrict(src, ti)
            Y = Yfit[src]
            held = A.nested_loso(Y, basis, Dt, A.preset("v2"))
            arc = A.ARCGP(basis, A.preset("v3")).fit(Y, Dt, walk_cap=budget + 1, held=held)
            tm = arc.target_model(avail)
            m = {"Z": tm.prior_mean(), "R": tm.condition(O, y[O]).mean()}
            for s, opts in sets.items():
                sc = m[s][opts]
                k, tied = RUN.first_max(sc, TIE_TOL)
                out["res"].setdefault(arm, {})[s] = {"pick": k, "tied": tied, "score": sc.tolist()}
            out.setdefault("info", {})[arm] = {"kernels": Dt.names, "n_sources": len(src)}
        except Exception as e:                       # noqa: BLE001
            out["errors"][arm] = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}"
    try:
        Dt = d["D"].restrict(src_all, ti)
        gp = CG.fit_for_target(basis, Yfit[src_all], Dt)
        mz, S = gp.zero_shot()
        ma, Sa = mz[avail], S[np.ix_(avail, avail)]
        m = {"Z": ma, "R": RUN.cgp_post_mean(ma, Sa, gp.s2, O, y[O])}
        for s, opts in sets.items():
            sc = m[s][opts]
            k, tied = RUN.first_max(sc, TIE_TOL)
            out["res"].setdefault("cgp", {})[s] = {"pick": k, "tied": tied, "score": sc.tolist()}
        out.setdefault("info", {})["cgp"] = {"hyper": gp.hyper()}
    except Exception as e:                           # noqa: BLE001
        out["errors"]["cgp"] = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}"
    out["sec"] = round(time.time() - t0, 2)
    return out


def run_models(workers: int, limit: int | None, qfile: Path, out_path: Path, synthetic: int | None):
    global _Q, _DATA
    Q = json.loads(qfile.read_text())
    assert Q.get("synthetic") == synthetic, "question file and table data disagree on --synthetic"
    Q = Q["questions"]
    if limit:
        keep = []
        for tb in B2.TABLES:
            keep += [q for q in Q if q["table"] == tb][:limit]
        Q = keep
    _Q = {q["qid"]: q for q in Q}
    _DATA = B2.load_tables(synthetic)
    for q in Q:                                         # the question file and the tables must match
        assert _DATA[q["table"]]["cs"][q["ti"]].name == q["target"]
    t0 = time.time()
    order = sorted(_Q, key=lambda k: (-len(_DATA[_Q[k]["table"]]["cs"]) * _DATA[_Q[k]["table"]]["basis"].N, k))
    with mp.get_context("fork").Pool(workers) as p:
        res = []
        for i, r in enumerate(p.imap_unordered(model_job, order, chunksize=1), 1):
            res.append(r)
            if i % 10 == 0 or i == len(order):
                print(f"[models] {i}/{len(order)} ({time.time() - t0:.0f}s); errors so far "
                      f"{sum(bool(x['errors']) for x in res)}", flush=True)
    res = {r["qid"]: r for r in res}
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0)),
           "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
           "manifest_sha256": RUN.sha(MANIFEST) if MANIFEST.exists() and synthetic is None else None,
           "synthetic": synthetic, "rows": [res[q["qid"]] for q in Q]}
    out_path.write_text(json.dumps(out))
    errs = {r["qid"]: list(r["errors"]) for r in out["rows"] if r["errors"]}
    secs = {}
    for r in out["rows"]:
        secs.setdefault(r["qid"].split(":")[0], []).append(r["sec"])
    print(f"[models] wrote {out_path}; {len(out['rows'])} questions; errors: {errs if errs else 'none'}; sec per "
          f"question by table: " + ", ".join(f"{k} mean {np.mean(v):.1f} max {np.max(v):.1f}" for k, v in secs.items()))
    print("STAGE models-done", flush=True)


# ================================================================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["freeze", "models", "llm", "smoke"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--synthetic", type=int, default=None)
    ap.add_argument("--reason", default=None)
    a = ap.parse_args()
    if a.cmd == "freeze":
        freeze(a.reason)
    elif a.cmd == "smoke":
        if a.synthetic is None or not a.out:
            raise SystemExit("smoke needs --synthetic and --out (outside the repository)")
        run_models(a.workers, a.limit or 2, Path(a.out) / "questions.json", Path(a.out) / "smoke_models.json",
                   a.synthetic)
    elif a.cmd == "models":
        check_manifest()
        if MODELS.exists():
            raise SystemExit("models.json exists: every arm is run once")
        run_models(a.workers, None, QFILE, MODELS, None)
    elif a.cmd == "llm":
        check_manifest()
        RUN.run_llm(a.model, a.workers, a.limit)


if __name__ == "__main__":
    main()
