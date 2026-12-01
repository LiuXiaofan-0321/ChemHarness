#!/usr/bin/env python
"""E7 pool-mode budgeted task on OC20-Dense (CPU; minutes).

Per system the agent may look up the DFT adsorption energy of at most k of the
enumerated configurations (k in {1,3,5,10}). Success: the best energy found is
within 0.1 eV of (or below) the DFT global minimum over all valid
configurations (AdsorbML's success criterion, DFT-Heur+Rand ground truth).

Stream (per seed and k): write = ID systems (order shuffled by seed), then the
memory is frozen and the test splits OOD-ads, OOD-cat, OOD-both are run.

Policies (gpu_tasks/common/policy_api.py contract):
  random      uniform over the pool
  heuristic   heuristic placements first, then higher-coordination sites (a chemist's rule)
  mlip        argmin of the MLIP adsorption energy (ML anomalies pushed to the end) = stateless prior
  ledger      mlip prior + Delta-Ledger correction (chemharness.ledger); toy_ledger = stand-in
  module:attr any other policy

Prior/outcome space (logit): prior = -E_ml/tau, outcome = -E_dft/tau, tau = 0.1 eV by default.
Records never contain the system's DFT minimum; success is computed only for scoring.

Usage:
  python gpu_tasks/oc20dense/run_pool_stream.py --data /data/oc20dense --mlip-tag orb-v3-conservative-inf-omat_relax \
      --policies random heuristic mlip ledger --ks 1 3 5 10 --seeds 0 1 2
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from gpu_tasks.common.io_utils import JsonlWriter, env_fingerprint, write_json  # noqa: E402
from gpu_tasks.common.policy_api import Policy, load_policy, make_record  # noqa: E402
from gpu_tasks.oc20dense import site_features as SF  # noqa: E402

SPLITS_TEST = ("OOD-ads", "OOD-cat", "OOD-both")


class HeuristicPolicy:
    uses_memory = False

    def __init__(self, seed=0):
        self.rng = random.Random(seed)

    def __call__(self, feats, priors, history):
        best, bi = None, 0
        for i, f in enumerate(feats):
            key = (f["cat"].get("placement") == "heur", f["num"].get("n_site", 0), self.rng.random())
            if best is None or key > best:
                best, bi = key, i
        return bi


def load_data(data: Path, mlip_tag: str, split_col: str, features_file: Path | None, pool_mode: str,
              anomaly_penalty: float, tau: float):
    systems = {}
    with open(data / "systems.csv") as f:
        for r in csv.DictReader(f):
            if r.get("dft_min", "") == "":
                continue
            systems[r["system_id"]] = {"split": r.get(split_col) or r.get("split_proxy"), "dft_min": float(r["dft_min"]),
                                       "adsorbate": r["adsorbate"]}
    configs = defaultdict(dict)
    with open(data / "index.csv") as f:
        for r in csv.DictReader(f):
            configs[r["system_id"]][int(r["sid"])] = {
                "sid": int(r["sid"]), "config_id": r["config_id"], "adsorbate": r["adsorbate"],
                "dft": float(r["dft_eads"]) if r["dft_eads"] != "" else None}
    ml = {}
    for p in sorted((data / "mlip" / mlip_tag).glob("*.jsonl")):
        for line in open(p):
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "error" not in row:
                ml[int(row["sid"])] = row
    ffile = features_file or (data / "features" / f"{mlip_tag}.jsonl.gz")
    if not ffile.exists():
        alt = data / "features" / "initial.jsonl.gz"
        ffile = alt if alt.exists() else ffile
    if not ffile.exists():
        print(f"computing site descriptors -> {ffile} (one-off, CPU)")
        SF.build_feature_file(data, mlip_tag if (data / "mlip" / mlip_tag / "relaxed").exists() else None, ffile)
    desc = {}
    with gzip.open(ffile, "rt") as f:
        for line in f:
            row = json.loads(line)
            if "error" not in row["desc"]:
                desc[int(row["sid"])] = row
    pools, skipped = {}, defaultdict(int)
    for sysid, info in systems.items():
        pool = []
        for sid, c in configs.get(sysid, {}).items():
            if sid not in ml:
                skipped["no_mlip"] += 1
                continue
            if sid not in desc:
                skipped["no_features"] += 1
                continue
            if pool_mode == "valid" and c["dft"] is None:
                continue
            pool.append(dict(c, e_ml=ml[sid]["e_ml_ads"], anomalies=ml[sid].get("anomalies") or [],
                             converged=ml[sid].get("converged", True)))
        if not pool:
            skipped["empty_pool_system"] += 1
            continue
        e_pen = [p["e_ml"] + (anomaly_penalty if p["anomalies"] else 0.0) for p in pool]
        emin = min(e_pen)
        order = sorted(range(len(pool)), key=lambda i: e_pen[i])
        rank = {i: r for r, i in enumerate(order)}
        for i, p in enumerate(pool):
            p["e_ml_pen"] = e_pen[i]
            p["prior"] = -e_pen[i] / tau
            p["features"] = SF.features(p["adsorbate"], desc[p["sid"]]["desc"], p["config_id"],
                                        {"anomalies": p["anomalies"], "rank": rank[i], "gap": e_pen[i] - emin,
                                         "converged": p["converged"]})
        pools[sysid] = pool
    return systems, pools, dict(skipped)


def run_system(policy: Policy, pool: list, k: int, sysid: str, info: dict, memory: list, meta: dict,
               w_dec: JsonlWriter | None) -> dict:
    remaining = list(range(len(pool)))
    history = {"memory": memory if policy.uses_memory else [], "episode": [], "meta": dict(meta, unit=sysid)}
    best, n_invalid, recs = math.inf, 0, []
    tau = meta["tau"]
    for q in range(min(k, len(pool))):
        history["meta"]["budget_left"] = k - q
        j = policy([pool[i]["features"] for i in remaining], [pool[i]["prior"] for i in remaining], history)
        i = remaining.pop(j)
        c = pool[i]
        e = c["dft"]
        n_invalid += e is None
        if e is not None:
            best = min(best, e)
        rec = make_record(c["features"], c["prior"], None if e is None else -e / tau, e is not None, sysid,
                          sid=c["sid"], config_id=c["config_id"], e_ml=c["e_ml"], e_dft=e, query=q,
                          policy=policy.name, invalid=e is None)
        history["episode"].append(rec)
        policy.observe(rec)
        recs.append(rec)
        if w_dec is not None:
            w_dec.write({k2: v for k2, v in rec.items() if k2 != "features"} | {
                "seed": meta["seed"], "k": k, "split": info["split"], "phase": meta["phase"]})
    gap = best - info["dft_min"] if math.isfinite(best) else None
    return {"success": bool(gap is not None and gap <= 0.1 + 1e-9), "gap": gap, "n_invalid": n_invalid,
            "n_queries": len(recs), "pool_size": len(pool), "records": recs}


def bootstrap_ci(xs, n=2000, seed=0):
    if not xs:
        return [None, None]
    rng = random.Random(seed)
    ms = sorted(sum(rng.choice(xs) for _ in xs) / len(xs) for _ in range(n))
    return [ms[int(0.025 * n)], ms[int(0.975 * n) - 1]]


def mcnemar_p(b: int, c: int) -> float:
    """Exact two-sided McNemar p-value from discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--mlip-tag", default="orb-v3-conservative-inf-omat_relax")
    ap.add_argument("--features-file", type=Path, default=None)
    ap.add_argument("--split-col", default="split_proxy", choices=["split_proxy", "split_official"])
    ap.add_argument("--pool", choices=["all", "valid"], default="all",
                    help="all: every enumerated configuration (invalid DFT lookups waste a query); "
                         "valid: only configurations with a valid DFT relaxation")
    ap.add_argument("--policies", nargs="+", default=["random", "heuristic", "mlip", "ledger"])
    ap.add_argument("--policy-kwargs", default="{}")
    ap.add_argument("--ks", type=int, nargs="+", default=[1, 3, 5, 10])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--tau", type=float, default=0.1)
    ap.add_argument("--anomaly-penalty", type=float, default=5.0)
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "gpu" / "oc20dense")
    ap.add_argument("--run-name", default="e7")
    a = ap.parse_args(argv)
    rdir = a.out / a.run_name
    rdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    systems, pools, skipped = load_data(a.data, a.mlip_tag, a.split_col, a.features_file, a.pool,
                                        a.anomaly_penalty, a.tau)
    by_split = defaultdict(list)
    for s in sorted(pools):
        by_split[systems[s]["split"]].append(s)
    print(f"loaded {len(pools)} systems in {time.time() - t0:.0f}s; per split "
          f"{ {k: len(v) for k, v in by_split.items()} }; skipped {skipped}")
    write_json(rdir / "run_config.json", {"args": {k: str(v) for k, v in vars(a).items()},
                                          "n_systems": {k: len(v) for k, v in by_split.items()},
                                          "skipped": skipped, "env": env_fingerprint(["ase", "numpy"])})
    kwargs = json.loads(a.policy_kwargs)
    for pname in a.policies:  # fail fast
        if pname not in ("heuristic", "mlip", "random"):
            try:
                load_policy(pname, seed=0, **kwargs)
            except Exception as e:  # noqa: BLE001
                sys.exit(f"cannot load policy '{pname}': {type(e).__name__}: {e}\n"
                         f"(the real ledger must be importable as chemharness.ledger; use toy_ledger to test)")
    (rdir / "decisions.jsonl").unlink(missing_ok=True)  # each invocation recomputes everything (CPU minutes)
    w_dec = JsonlWriter(rdir / "decisions.jsonl")
    results = []
    for seed in a.seeds:
        for k in a.ks:
            for pname in a.policies:
                if pname == "heuristic":
                    pol = Policy("heuristic", HeuristicPolicy(seed), uses_memory=False)
                elif pname == "mlip":
                    pol = Policy("mlip", load_policy("greedy").impl, uses_memory=False)
                elif pname == "random":
                    pol = load_policy("random", seed=seed)
                else:
                    pol = load_policy(pname, seed=seed, **kwargs)
                memory = []
                write = list(by_split.get("ID", []))
                random.Random(seed).shuffle(write)
                stream = [("write", "ID", s) for s in write] + [
                    ("test", sp, s) for sp in SPLITS_TEST for s in by_split.get(sp, [])]
                frozen = False
                for phase, split, sysid in stream:
                    if phase == "test" and not frozen:
                        pol.freeze()
                        frozen = True
                        write_json(rdir / "memory" / f"{pol.name}_k{k}_seed{seed}.json",
                                   {"n_records": len(memory), "policy_state": pol.state_dict()})
                    meta = {"task": "oc20dense", "space": "logit", "tau": a.tau, "phase": phase, "seed": seed,
                            "policy": pol.name, "k": k}
                    res = run_system(pol, pools[sysid], k, sysid, systems[sysid], memory, meta, w_dec)
                    if phase == "write" and pol.uses_memory:
                        memory.extend(res["records"])
                    results.append({"seed": seed, "k": k, "policy": pol.name, "phase": phase, "split": split,
                                    "system_id": sysid, "adsorbate": systems[sysid]["adsorbate"],
                                    **{x: res[x] for x in ("success", "gap", "n_invalid", "n_queries", "pool_size")}})
            print(f"seed {seed} k {k} done ({time.time() - t0:.0f}s)")
    with open(rdir / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
    summary = summarise(results)
    write_json(rdir / "summary.json", summary)
    for key, v in sorted(summary["success_rate"].items()):
        print(f"{key:45s} {v['mean']:.3f}  [{v['ci95'][0]:.3f}, {v['ci95'][1]:.3f}]  n={v['n']}")
    for key, v in sorted(summary["paired_vs_mlip"].items()):
        print(f"{key:45s} diff={v['diff']:+.3f}  wins/losses={v['b']}/{v['c']}  McNemar p={v['p']:.3g}")
    print(f"results in {rdir}")


def summarise(results: list[dict]) -> dict:
    groups = defaultdict(list)
    for r in results:
        groups[(r["policy"], r["k"], r["split"])].append(float(r["success"]))
    sr = {f"{p} | k={k} | {sp}": {"mean": sum(v) / len(v), "ci95": bootstrap_ci(v), "n": len(v)}
          for (p, k, sp), v in groups.items()}
    idx = {(r["policy"], r["k"], r["split"], r["system_id"], r["seed"]): r["success"] for r in results}
    paired = {}
    for (p, k, sp, sysid, seed), s in idx.items():
        if p == "mlip":
            continue
        ref = idx.get(("mlip", k, sp, sysid, seed))
        if ref is None:
            continue
        d = paired.setdefault(f"{p} - mlip | k={k} | {sp}", {"b": 0, "c": 0, "n": 0, "sum": 0.0})
        d["n"] += 1
        d["sum"] += float(s) - float(ref)
        d["b"] += int(s and not ref)
        d["c"] += int(ref and not s)
    for d in paired.values():
        d["diff"] = d["sum"] / max(d["n"], 1)
        d["p"] = mcnemar_p(d["b"], d["c"])
    return {"success_rate": sr, "paired_vs_mlip": paired}


if __name__ == "__main__":
    main()
