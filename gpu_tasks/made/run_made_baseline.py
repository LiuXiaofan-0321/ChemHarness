#!/usr/bin/env python
"""Run MADE's own agents (Hydra configs in <MADE>/configs/agent) on the same frozen data and oracle cache.

Needed for the paper's relative metrics: AF and EF are defined against the
random-generator baseline policy (agent config `random_generator_baseline`),
5 episodes per system. Other native agents (e.g. `llm_react_orchestrator`,
`chemeleon_mlip_ranking_chain_filter`) can be run on a subset as references.

The episode loop is the one in MADE's scripts/run_benchmark.py:
    state = env.get_state(); _, struct = agent(state); env.step(struct)
Output rows use the same episodes.jsonl / records.jsonl format as run_made.py,
with policy = "made:<agent_config>".

Example:
  python gpu_tasks/made/run_made_baseline.py --made-root ~/MADE --data-dir data/made_frozen_mp \
      --agent random_generator_baseline --episodes 5 --phases write near far
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from gpu_tasks.common.io_utils import JsonlWriter, env_fingerprint, read_jsonl, write_json  # noqa: E402
from gpu_tasks.made import made_common as MC  # noqa: E402
from gpu_tasks.made.proposer import json_safe  # noqa: E402

log = logging.getLogger("run_made_baseline")


def build_agent(made_root: Path, agent: str, seed: int, extra: list[str]):
    from hydra import compose, initialize_config_dir
    from hydra.core.global_hydra import GlobalHydra
    from hydra.utils import instantiate

    GlobalHydra.instance().clear()
    overrides = [f"agent={agent}", "++agent.max_stoichiometry=20", "logger.use_wandb=false"]
    if agent != "llm_react_orchestrator":
        overrides.append("++agent.planner.max_stoichiometry=20")
    if agent == "random_generator_baseline":
        overrides += [f"agent.planner.seed={seed}", f"agent.scorer.seed={seed}",
                      f"++agent.generator.base_generator.seed={seed}"]
    overrides += extra
    with initialize_config_dir(config_dir=str(made_root / "configs"), version_base=None):
        cfg = compose(config_name="config", overrides=overrides)
    return instantiate(cfg.agent), overrides


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--made-root", type=Path, required=True)
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--systems", type=Path, default=HERE / "systems.json")
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "gpu" / "made")
    ap.add_argument("--run-name", default="made_baselines")
    ap.add_argument("--agent", default="random_generator_baseline")
    ap.add_argument("--agent-override", action="append", default=[], help="extra Hydra override, repeatable")
    ap.add_argument("--episodes", type=int, default=5)
    ap.add_argument("--seed-offset", type=int, default=0)
    ap.add_argument("--phases", nargs="+", default=["write", "near", "far"])
    ap.add_argument("--far-per-class", type=int, default=5, choices=[5, 10])
    ap.add_argument("--only-systems", nargs="*", default=None)
    ap.add_argument("--max-systems-per-phase", type=int, default=0)
    ap.add_argument("--oracle", choices=["orb", "mace", "stub"], default="orb")
    ap.add_argument("--oracle-cache", type=Path, default=None)
    ap.add_argument("--device", default="auto")
    ap.add_argument("--budget", type=int, default=50)
    ap.add_argument("--stability-tol", type=float, default=0.1)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s %(name)s: %(message)s")
    for noisy in ("made", "pymatgen", "httpx", "LiteLLM", "dspy"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    a.made_root, a.data_dir, a.out = a.made_root.resolve(), a.data_dir.resolve(), a.out.resolve()
    a.systems = a.systems.resolve()
    rdir = a.out / a.run_name
    rdir.mkdir(parents=True, exist_ok=True)
    os.chdir(a.made_root)  # MADE agent configs use paths relative to the repo root (./data/...)
    oracle, stats, tag = MC.make_oracle(a.oracle, a.made_root, a.device,
                                        cache_path=(a.oracle_cache or (a.out / "oracle_cache.sqlite")).resolve())
    write_json(rdir / f"run_config_{a.agent}.json", {"args": {k: str(v) for k, v in vars(a).items()},
                                                    "env": env_fingerprint(["made", "orb-models", "pymatgen"])})
    w_ep, w_rec = JsonlWriter(rdir / "episodes.jsonl"), JsonlWriter(rdir / "records.jsonl")
    done = {e["episode_uid"] for e in read_jsonl(rdir / "episodes.jsonl")}
    systems = MC.load_systems(a.systems, a.far_per_class)
    pname = f"made:{a.agent}"
    for phase in a.phases:
        plist = systems[phase]
        if a.only_systems:
            plist = [x for x in plist if MC.system_id(x[1]) in set(a.only_systems)]
        if a.max_systems_per_phase:
            plist = plist[: a.max_systems_per_phase]
        for sclass, els in plist:
            sid = MC.system_id(els)
            for ep in range(a.episodes):
                seed = a.seed_offset + ep
                uid = f"s{seed}|{pname}|{phase}|{sid}"
                if uid in done:
                    continue
                t0, o0 = time.time(), stats.snapshot()
                try:
                    ds = MC.FrozenPhaseDiagramDataset(els, MC.frozen_path(a.data_dir, els))
                    env = MC.make_env(ds, oracle, budget=a.budget, tol=a.stability_tol)
                    o_init = stats.snapshot()
                    agent, overrides = build_agent(a.made_root, a.agent, seed, a.agent_override)
                    n = 0
                    while not env.is_done():
                        state = env.get_state()
                        _, struct = agent(state)
                        obs, _ = env.step(struct)
                        n += 1
                        w_rec.write({"episode_uid": uid, "seed": seed, "policy": pname, "phase": phase, "system": sid,
                                     "query": env.query_count, "formula": obs["reduced_formula"],
                                     "e_above_hull": obs["e_above_hull"], "is_stable": obs["is_stable"],
                                     "is_novel": obs["is_newly_discovered"],
                                     "success": bool(obs["is_stable"] and obs["is_newly_discovered"])})
                except Exception:  # noqa: BLE001
                    log.error("episode %s failed:\n%s", uid, traceback.format_exc())
                    continue
                o1 = stats.snapshot()
                fm = MC.final_metrics(env)
                w_ep.write(json_safe({
                    "episode_uid": uid, "seed": seed, "policy": pname, "phase": phase, "system": sid,
                    "system_class": sclass, "n_elements": len(els), "budget": a.budget, "queries": env.query_count,
                    "curve": MC.compact_history(env), "final": fm,
                    "msun_count": fm.get("novelty_stable_unique_novel_count"),
                    "msun_fraction": fm.get("novelty_stable_unique_novel_fraction"),
                    "audc": fm.get("discovery_curve_area_under_discovery_curve_normalized"),
                    "oracle": {"tag": tag, "init_seconds": round(o_init["seconds"] - o0["seconds"], 2),
                               "query_seconds": round(o1["seconds"] - o_init["seconds"], 2),
                               "query_relax_steps": o1["relax_steps"] - o_init["relax_steps"],
                               "calls": o1["calls"] - o0["calls"], "cache_hits": o1["hits"] - o0["hits"]},
                    "hydra_overrides": overrides, "wall_seconds": round(time.time() - t0, 1)}))
                log.info("%s: mSUN=%s audc=%s wall=%.0fs", uid, fm.get("novelty_stable_unique_novel_count"),
                         fm.get("discovery_curve_area_under_discovery_curve_normalized"), time.time() - t0)


if __name__ == "__main__":
    main()
