"""SEAM-GP on the frozen holdout tables H1-H3 (+ H2a, descriptive): phase 2, run once under a hashed manifest
(spec §8.2-8.3, gate G7). PREPARED IN PHASE 1, NOT RUN: `plan` and `freeze` never read holdout data; only `run` loads
the holdout tables (scripts/arcgp/run_holdout.table_data) and it refuses unless the manifest verifies.

Subcommands
  plan     prints the protocol and the files the freeze would hash (reads no data)
  freeze   writes runs/results/seamgp/holdout_manifest.txt: sha256 of every code / result / hyperparameter file the run
           depends on, the frozen configuration (one YAML block: hyperparameters, member cap, seeds, acquisition), and
           the PROTOCOL below. Must be called only after the phase-1 gates pass. A commit hash is to be added by the
           coordinator (this script runs no git command).
  run      verifies the manifest, refuses if runs/results/seamgp/holdout.json exists (no re-runs; a documented bug fix
           needs --rerun-reason and a new manifest via `freeze --reason`), runs every configuration once, writes
           holdout.{json,md}.

Usage: .venv/bin/python -I scripts/seamgp/run_holdout.py plan | freeze | run --workers 7
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import json  # noqa: E402
import multiprocessing as mp  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seamcommon as CM  # noqa: E402
import pipeline as PL  # noqa: E402

from chemharness import seamgp as SG  # noqa: E402

MANIFEST = CM.OUT / "holdout_manifest.txt"
OUT_JSON, OUT_MD = CM.OUT / "holdout.json", CM.OUT / "holdout.md"
ARC = CM.ROOT / "runs" / "results" / "arcgp"
TABLES = ("H1", "H2", "H2a", "H3")
FAMILY = ("H1", "H2", "H3")
BUDGET = {"H1": 10, "H2": 8, "H2a": 10, "H3": 20}             # = scripts/arcgp/run_holdout.BUDGET
SEEDS = 5
COMPARATORS = ("v3", "contextual_gp", "rgpe", "data")

PROTOCOL = """\
SEAM-GP holdout protocol (phase 2; written in phase 1 before any SEAM-GP configuration saw a holdout table)
Tables / loaders / budgets / seeds / metric: exactly scripts/arcgp/run_holdout.py (H1 merck-cn, H2 nib (task = substrate
  x solvent), H2a (same data re-cut; descriptive only), H3 hte_arylation; budgets 10 / 8 / 10 / 20; 5 seeds; steps to
  the first relative response >= 0.95, budget + 1 if never; every other task is a source; transfer_bo.pick tie-break).
Model: chemharness/seamgp.py as hashed below; configuration WAHL (SEAM-GP: decision-focused Gibbs weights with
  eta = sqrt(8 log K / n), continuous Stage-A members with 16 Laplace draws, hierarchy with the Stage-D hyperparameters
  fitted on all five development tables (meta_loto.json fold ALL), lambda in {0, 1/4, 1/2, 1} by nested LOSO with the
  default 0 kept unless better by >= 0.1 step), Stage 2 = ARC-GP v3's (EI, 21-point beta grid, cap 512, eps0 0.05).
  Every other configuration of the 2^4 design, seam_map and seam_shared are run as well (descriptive).
Task distances on the holdouts: attribute Hamming groups from the loaders' task attributes; H3: the two condition
  values (concentration, temperature), standardised, as descriptor groups; no fingerprints exist for H1-H3.
Primary tests (Holm over the 4 comparators x {H1, H2, H3} = 12): d = SEAM-GP - c for c in {ARC-GP v3 (holdout.json),
  contextual GP (contextual.json), RGPE (holdout.json), the pre-selected corner 'data' (holdout.json)}; Wilcoxon
  signed-rank, campaign-bootstrap 95 % CIs. Routing is vacuous on the one-factor H2 (one main term).
Gate G7: SEAM-GP - v3 <= +0.25 on each of H1, H2, H3, and SEAM-GP beats RGPE (d < 0) on >= 2 of them.
Check: the configuration Wahl must reproduce the stored v3 holdout rows seed by seed.
No re-runs after results are seen; a bug fix requires a documented reason and a new manifest.
"""


def frozen_config() -> str:
    meta = json.loads((CM.OUT / "meta_loto.json").read_text())["folds"]["ALL"]
    cfg = SG.SeamConfig().as_dict()
    lines = ["frozen:", "  seamgp_config:"] + [f"    {k}: {json.dumps(v)}" for k, v in cfg.items()]
    lines += ["  stage2: preset('v3') of chemharness/arcgp.py", f"  seeds: {SEEDS}", f"  budgets: {json.dumps(BUDGET)}",
              "  meta_prior: " + json.dumps(meta), "  commit: <to be added by the coordinator>"]
    return "\n".join(lines)


def manifest_files() -> list:
    return ["chemharness/seamgp.py", "chemharness/arcgp.py", "scripts/seamgp/seamcommon.py", "scripts/seamgp/pipeline.py",
            "scripts/seamgp/run_holdout.py", "scripts/arcgp/run_holdout.py", "scripts/arcgp/run_loco.py",
            "scripts/mech_role/transfer_bo.py", "scripts/mech_role/seq_eval.py", "scripts/mech_role/tables.py",
            "runs/results/seamgp/meta_loto.json", "runs/results/seamgp/phase1.json",
            "runs/results/seamgp/dev_rows.jsonl", "runs/results/arcgp/holdout.json",
            "runs/results/arcgp/holdout_manifest.txt", "runs/results/arcgp/contextual.json", "tests/test_seamgp.py"]


def write_manifest(reason):
    L = ["# SEAM-GP holdout manifest (sha256). Written by scripts/seamgp/run_holdout.py freeze.",
         f"# created {time.strftime('%Y-%m-%d %H:%M:%S')}" + (f"; re-freeze reason: {reason}" if reason else ""), ""]
    for f in manifest_files():
        L.append(f"{CM.sha(CM.ROOT / f)}  {f}")
    L += ["", frozen_config(), "", PROTOCOL]
    MANIFEST.write_text("\n".join(L) + "\n")


def check_manifest():
    txt = MANIFEST.read_text()
    bad = []
    for line in txt.splitlines():
        parts = line.split("  ", 1)
        if len(parts) == 2 and len(parts[0]) == 64:
            if not (CM.ROOT / parts[1]).exists() or CM.sha(CM.ROOT / parts[1]) != parts[0]:
                bad.append(parts[1])
    if bad:
        raise SystemExit(f"SEAM-GP holdout manifest mismatch, refusing to run: {bad}")
    if PROTOCOL not in txt:
        raise SystemExit("protocol text changed since freeze, refusing to run")


# ------------------------------------------------------------------------------------------------ run (phase 2)
def holdout_distances(cs) -> SG.Distances:
    attrs = {a: [c.attrs[a] for c in cs] for a in cs[0].attrs}
    desc = None
    if cs[0].table == "H3":
        desc = np.array([[float(c.attrs["conc"]), float(c.attrs["temp"])] for c in cs])
    return SG.build_distances(attrs, None, None, desc)


def job(args):
    tb, ti, meta_d = args
    warnings.simplefilter("ignore", RuntimeWarning)
    import run_holdout as H                                  # scripts/arcgp/run_holdout.py (loads holdout data)
    d = H.table_data(tb)
    basis = d["basis"]
    src = [i for i in range(len(d["cs"])) if i != ti]
    Dt = d["D"].restrict(src, ti)
    dist = holdout_distances(d["cs"]).restrict(src, ti)
    t = d["cs"][ti]
    import seq_eval as SE
    out = PL.run_target(basis, d["Y"][src], Dt, dist, SG.MetaPrior.from_dict(meta_d), d["idx"][ti], t.y, t.rel,
                        BUDGET[tb], SEEDS, SE.steps, seed=ti)
    return {"table": tb, "ti": ti, "target": t.name, "n_sources": len(src), **out}


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan")
    fz = sub.add_parser("freeze")
    fz.add_argument("--reason", default=None)
    rn = sub.add_parser("run")
    rn.add_argument("--workers", type=int, default=7)
    rn.add_argument("--rerun-reason", default=None)
    a = ap.parse_args()
    if a.cmd == "plan":
        print(PROTOCOL)
        print("files hashed at freeze:\n  " + "\n  ".join(manifest_files()))
        print(frozen_config())
        return
    if a.cmd == "freeze":
        if MANIFEST.exists() and not a.reason:
            raise SystemExit("manifest exists; re-freezing needs --reason")
        write_manifest(a.reason)
        CM.log_config({"script": "run_holdout.py", "event": "freeze", "manifest_sha256": CM.sha(MANIFEST)})
        print(MANIFEST.read_text()[:3000])
        return
    check_manifest()
    if OUT_JSON.exists() and not a.rerun_reason:
        raise SystemExit("SEAM-GP holdout results exist: run once (a documented bug fix needs --rerun-reason)")
    import run_holdout as H
    meta = json.loads((CM.OUT / "meta_loto.json").read_text())["folds"]["ALL"]
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "manifest_sha256": CM.sha(MANIFEST),
           "rerun_reason": a.rerun_reason, "rows": {}}
    CM.log_config({"script": "run_holdout.py", "event": "run start", "manifest_sha256": res["manifest_sha256"]})
    ctx = mp.get_context("fork")
    for tb in TABLES:
        n = len(H.table_data(tb)["cs"])
        with ctx.Pool(a.workers) as p:
            res["rows"][tb] = p.map(job, [(tb, i, meta) for i in range(n)], chunksize=1)
        print(f"[holdout] {tb}: WAHL {np.mean([r['res']['WAHL']['steps'] for r in res['rows'][tb]]):.2f}", flush=True)
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    CM.log_config({"script": "run_holdout.py", "event": "run done"})
    print("STAGE seamgp-holdout-done (analysis: compare against holdout.json / contextual.json per PROTOCOL)")


if __name__ == "__main__":
    main()
