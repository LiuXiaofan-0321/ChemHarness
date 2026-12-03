"""SEAM-GP phase 1: leave-one-task-out development run on T1-T5 (spec §8.1), every configuration of the pre-registered
2^4 design plus seam_map and seam_shared, with the Stage-D hyperparameters fitted leave-one-table-out
(runs/results/seamgp/meta_loto.json, fold = the target's table).

Protocol (identical to scripts/arcgp/run_dev.py): five tables, leave-one-task-out (sources = every other non-constant
task), budgets / seeds / metric of seq_eval (BUDGET, SEEDS, steps), transfer_bo.pick tie-break, Stage 2 = ARC-GP v3's.
Rows: runs/results/seamgp/dev_rows.jsonl (one line per target, appended as targets finish; --resume skips done targets).
Analysis: scripts/seamgp/analyse.py.

Usage: .venv/bin/python -I scripts/seamgp/run_dev.py --workers 7
       .venv/bin/python -I scripts/seamgp/run_dev.py --tables SUZUKI --limit 2      (smoke; rows not saved)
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

ROWS = CM.OUT / "dev_rows.jsonl"
META = CM.OUT / "meta_loto.json"
ORDER = ("BH", "SUZUKI", "AMIDE", "DEOXYF", "ARYL")          # heavy tables first


def _json(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    return str(o)


def job(args):
    tb, ti, meta_d = args
    warnings.simplefilter("ignore", RuntimeWarning)
    import run_loco as R
    import seq_eval as SE
    d = R.table_data(tb)
    basis = d["basis"]
    src = [i for i in range(len(d["cs"])) if i != ti and not d["const"][i]]
    Dt = d["D"].restrict(src, ti)
    dist = CM.restrict(CM.table_distances(tb), src, ti)
    t = d["cs"][ti]
    meta = SG.MetaPrior.from_dict(meta_d)
    out = PL.run_target(basis, d["Y"][src], Dt, dist, meta, d["idx"][ti], t.y, t.rel, SE.BUDGET[tb], SE.SEEDS[tb],
                        SE.steps, seed=ti)
    return {"table": tb, "ti": ti, "target": t.name, "n_sources": len(src), "groups": dist.names, **out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--tables", nargs="+", default=list(ORDER))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    import run_loco as R
    meta = json.loads(META.read_text())["folds"]
    done = set()
    if a.resume and ROWS.exists():
        for line in ROWS.read_text().splitlines():
            r = json.loads(line)
            done.add((r["table"], r["ti"]))
    jobs = []
    for tb in a.tables:
        n = len(R.table_data(tb)["cs"]) if a.limit is None else a.limit
        jobs += [(tb, i, meta[tb]) for i in range(n) if (tb, i) not in done]
    CM.log_config({"script": "run_dev.py", "event": "start", "tables": a.tables, "n_jobs": len(jobs),
                   "limit": a.limit, "configs": {k: v.as_dict() for k, v in PL.target_configs().items()},
                   "meta_file_sha256": CM.sha(META), "seamgp_sha256": CM.sha(CM.ROOT / "chemharness" / "seamgp.py"),
                   "pipeline_sha256": CM.sha(Path(__file__).resolve().parent / "pipeline.py")})
    t0 = time.time()
    ctx = mp.get_context("fork")
    with ctx.Pool(a.workers, maxtasksperchild=4) as p:
        for k, r in enumerate(p.imap_unordered(job, jobs, chunksize=1)):
            msg = " ".join(f"{c}={r['res'][c]['steps']:.1f}" for c in ("WAHL", "Wahl", "wahl", "WaHL"))
            print(f"[{k + 1}/{len(jobs)}] {r['table']} {r['ti']} {msg} check={r['check']} {r['sec']:.0f}s "
                  f"({time.time() - t0:.0f}s)", flush=True)
            if a.limit is None:
                with open(ROWS, "a") as f:
                    f.write(json.dumps(r, default=_json) + "\n")
    CM.log_config({"script": "run_dev.py", "event": "done", "sec": round(time.time() - t0, 1)})
    print("STAGE dev-done", flush=True)


if __name__ == "__main__":
    main()
