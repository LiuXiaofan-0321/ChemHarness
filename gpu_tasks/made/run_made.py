#!/usr/bin/env python
"""E5 driver: paired MADE episodes, stateless prior vs Delta-Ledger (and baselines).

Protocol (per seed):
  1. write stream: 20 ternary/quaternary intermetallic systems (order as listed,
     or shuffled per seed). Every policy runs one episode per system; a
     memory-using policy accumulates the records of its own oracle queries.
  2. memory is frozen (policy.freeze()) and saved.
  3. test streams: 10 quinary intermetallics (near transfer) and 15
     chalcogenide/halide/oxide systems (far transfer), memory frozen.

Each round, the proposer (LLM) returns ~20 candidates (prototype + decoration
+ p_stable). The policy picks --picks-per-round of them one at a time; after
each pick the MADE environment calls the oracle and the outcome is appended to
the episode history before the next pick. Budget: 50 oracle queries.

Everything is logged as JSONL under <out>/<run-name>/ (see README). The run is
resumable: completed episodes are skipped and memory is rebuilt from their
records.

Example (CPU dry run, no GPU, no API):
  python gpu_tasks/made/run_made.py --made-root ~/MADE --data-dir gpu_tasks/made/dryrun_data \
      --proposer stub --oracle stub --budget 3 --only-systems Al-Li-V --phases write --run-name dry
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import random
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from pymatgen.core import Composition  # noqa: E402

from gpu_tasks.common.io_utils import JsonlWriter, env_fingerprint, read_jsonl, write_json  # noqa: E402
from gpu_tasks.common.policy_api import Policy, load_policy, make_record  # noqa: E402
from gpu_tasks.made import made_common as MC  # noqa: E402
from gpu_tasks.made import prototypes as P  # noqa: E402
from gpu_tasks.made.features import candidate_features, composition_features  # noqa: E402
from gpu_tasks.made.proposer import (  # noqa: E402
    LLMProposer, StubProposer, history_line, json_safe, realise,
)

log = logging.getLogger("run_made")


class LLMUnavailable(RuntimeError):
    """Every attempt of an LLM call returned an API error (network, key, quota)."""


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--made-root", type=Path, required=True, help="clone of github.com/diffractivelabs/MADE")
    ap.add_argument("--data-dir", type=Path, required=True, help="frozen MP entries from prepare_made_data.py")
    ap.add_argument("--systems", type=Path, default=HERE / "systems.json")
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "gpu" / "made")
    ap.add_argument("--run-name", default="e5")
    ap.add_argument("--seeds", type=int, nargs="+", default=[0])
    ap.add_argument("--policies", nargs="+", default=["greedy", "ledger"],
                    help="greedy (stateless) | ledger (chemharness.ledger) | toy_ledger (stand-in) | "
                         "retrieval (greedy + retrieved notes in the prompt) | random | module:attr")
    ap.add_argument("--policy-kwargs", default="{}", help="JSON kwargs for the memory policy factory")
    ap.add_argument("--phases", nargs="+", default=["write", "near", "far"], choices=["write", "near", "far"])
    ap.add_argument("--far-per-class", type=int, default=5, choices=[5, 10])
    ap.add_argument("--write-order", choices=["listed", "shuffled"], default="listed")
    ap.add_argument("--only-systems", nargs="*", default=None, help="restrict to these system ids, e.g. Al-Li-V")
    ap.add_argument("--max-systems-per-phase", type=int, default=0)
    ap.add_argument("--proposer", choices=["llm", "stub"], default="llm")
    ap.add_argument("--model", default="deepseek-flash", help="model name understood by chemharness/llm.py")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--llm-cache", type=Path, default=None, help="default: <out>/llm_cache.sqlite")
    ap.add_argument("--oracle", choices=["orb", "mace", "stub"], default="orb")
    ap.add_argument("--oracle-cache", type=Path, default=None, help="default: <out>/oracle_cache.sqlite")
    ap.add_argument("--device", default="auto")
    ap.add_argument("--fmax", type=float, default=0.02)
    ap.add_argument("--steps", type=int, default=500)
    ap.add_argument("--budget", type=int, default=50)
    ap.add_argument("--stability-tol", type=float, default=0.1)
    ap.add_argument("--max-atoms", type=int, default=20)
    ap.add_argument("--n-candidates", type=int, default=20)
    ap.add_argument("--picks-per-round", type=int, default=5)
    ap.add_argument("--prompt-memory", type=int, default=10, help="notes shown to the 'retrieval' baseline")
    ap.add_argument("--no-uniqueness-filter", action="store_true",
                    help="do not drop candidates that match an already known/evaluated structure")
    ap.add_argument("--log-level", default="INFO")
    return ap.parse_args(argv)


# --------------------------------------------------------------------------- helpers
def build_policy(name: str, seed: int, kwargs: dict) -> tuple[Policy, int]:
    """Returns (policy, n_prompt_notes)."""
    if name == "retrieval":
        p = load_policy("greedy", seed=seed)
        return Policy("retrieval", p.impl, uses_memory=True), -1
    if name in ("ledger", "toy_ledger") or ":" in name:
        return load_policy(name, seed=seed, **kwargs), 0
    return load_policy(name, seed=seed), 0


def retrieval_notes(memory: list[dict], elements: list[str], k: int) -> list[str]:
    """Most similar past outcomes by shared element groups (a simple retrieval-memory baseline)."""
    if k <= 0 or not memory:
        return []
    groups = set(composition_features(Composition({e: 1 for e in elements}))["cat"]["group_sig"].split("+"))

    def score(r):
        g = set(r["features"]["cat"].get("group_sig", "").split("+"))
        return (len(g & groups) / max(1, len(g | groups)), r.get("success", False))

    ranked = sorted(memory, key=score, reverse=True)
    out, seen = [], set()
    for r in ranked:
        c = r["features"]["cat"]
        key = (c.get("prototype"), c.get("anon_formula"), c.get("group_sig"))
        if key in seen:
            continue
        seen.add(key)
        res = "new stable phase" if r.get("success") else f"not a discovery (e_above_hull={r.get('e_above_hull', float('nan')):.2f})"
        out.append(f"- {r.get('system')}: {c.get('prototype')} {c.get('reduced_formula')} "
                   f"(groups {c.get('group_sig')}, VEC {c.get('vec_bin')}): {res}")
        if len(out) >= k:
            break
    return out


class Run:
    def __init__(self, args):
        self.args = args
        self.dir = args.out / args.run_name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.w_cand = JsonlWriter(self.dir / "candidates.jsonl")
        self.w_rec = JsonlWriter(self.dir / "records.jsonl")
        self.w_round = JsonlWriter(self.dir / "rounds.jsonl")
        self.w_ep = JsonlWriter(self.dir / "episodes.jsonl")
        self.w_struct = JsonlWriter(self.dir / "selected_structures.jsonl")
        self.done = {e["episode_uid"]: e for e in read_jsonl(self.dir / "episodes.jsonl")}
        self.oracle, self.ostats, self.otag = MC.make_oracle(
            args.oracle, args.made_root, args.device, args.fmax, args.steps,
            args.oracle_cache or (args.out / "oracle_cache.sqlite"))
        if args.proposer == "llm":
            self.proposer = LLMProposer(args.model, args.llm_cache or (args.out / "llm_cache.sqlite"),
                                        temperature=args.temperature)
        else:
            self.proposer = StubProposer(seed=0)

    # ------------------------------------------------------------------ episode
    def episode(self, seed: int, policy: Policy, notes_k: int, phase: str, sclass: str, elements: list[str],
                memory: list[dict]) -> tuple[list[dict], dict]:
        a = self.args
        sid = MC.system_id(elements)
        uid = f"s{seed}|{policy.name}|{phase}|{sid}"
        t_start = time.time()
        o0 = self.ostats.snapshot() if self.ostats else {}
        dataset = MC.FrozenPhaseDiagramDataset(elements, MC.frozen_path(a.data_dir, elements))
        env = MC.make_env(dataset, self.oracle, budget=a.budget, tol=a.stability_tol, max_atoms=a.max_atoms)
        o_init = self.ostats.snapshot() if self.ostats else {}
        h0 = P.h0_templates(env.initial_structures, max_atoms=a.max_atoms)
        h0_by_id = {t.id: t for t in h0}
        known = MC.known_phases(env, a.stability_tol)
        notes = retrieval_notes(memory, elements, a.prompt_memory) if notes_k < 0 else []
        history = {"memory": memory if policy.uses_memory else [], "episode": [],
                   "meta": {"task": "made", "space": "prob", "phase": "write" if phase == "write" else "test",
                            "unit": sid, "seed": seed, "policy": policy.name, "budget_left": a.budget}}
        hist_lines, evaluated_keys, records = [], set(), []
        n_round, n_fail, llm_cost, llm_in, llm_out, n_fallback = 0, 0, 0.0, 0, 0, 0
        while not env.is_done() and n_round < 4 * a.budget:
            budget_left = a.budget - env.query_count
            ctx = {"system": sid, "elements": sorted(elements), "max_atoms": a.max_atoms, "budget_left": budget_left,
                   "known": known, "history_lines": hist_lines, "notes": notes, "h0": h0}
            seed_key = f"{seed}|{sid}|{phase}|r{n_round}"
            cands, meta = self.proposer.propose(ctx, a.n_candidates, seed_key)
            calls = meta.get("calls", [])
            if calls and all(c.get("error") for c in calls):  # API down / bad key / no credit: stop, do not fake it
                raise LLMUnavailable(calls[-1]["error"])
            for c in calls:
                llm_cost += c.get("cost_usd") or 0.0
                llm_in += (c.get("usage") or {}).get("prompt_tokens", 0) or 0
                llm_out += (c.get("usage") or {}).get("completion_tokens", 0) or 0
            valid, rejected = self._screen(cands, h0_by_id, elements, env, evaluated_keys)
            if not valid:  # keep the budget well defined: fall back to random decorations this round
                n_fallback += 1
                fb_seed = int(hashlib.sha1(seed_key.encode()).hexdigest()[:6], 16)
                fb, _ = StubProposer(seed=fb_seed).propose(ctx, a.n_candidates, seed_key + "|fb")
                for c in fb:
                    c.origin = "fallback"
                valid, rej2 = self._screen(fb, h0_by_id, elements, env, evaluated_keys)
                for k2, v2 in rej2.items():
                    rejected["fallback:" + k2] = rejected.get("fallback:" + k2, 0) + v2
            self.w_round.write({"episode_uid": uid, "round": n_round, "n_proposed": len(cands), "n_valid": len(valid),
                                "rejected": rejected, "llm": meta, "budget_left": budget_left})
            remaining = list(range(len(valid)))
            picks = []
            for _ in range(min(a.picks_per_round, budget_left, len(valid))):
                history["meta"]["budget_left"] = a.budget - env.query_count
                j = policy([valid[i].features for i in remaining], [valid[i].p_stable for i in remaining], history)
                i = remaining.pop(j)
                c = valid[i]
                q0 = self.ostats.snapshot() if self.ostats else {}
                try:
                    obs, _ = env.step(c.structure)
                except Exception as e:  # noqa: BLE001  oracle/relaxation failure: no budget used
                    n_fail += 1
                    log.warning("oracle failed on %s: %s", c.label(), e)
                    picks.append((i, {"oracle_error": f"{type(e).__name__}: {e}"}))
                    continue
                q1 = self.ostats.snapshot() if self.ostats else {}
                success = bool(obs["is_stable"] and obs["is_newly_discovered"])
                qidx = env.query_count
                rec = make_record(c.features, c.p_stable, 1.0 if success else 0.0, success, sid,
                                  system=sid, system_class=sclass, phase=phase, seed=seed, policy=policy.name,
                                  query=qidx, round=n_round, prototype=c.proto_id, decoration=c.decoration,
                                  formula=obs["reduced_formula"], e_above_hull=obs["e_above_hull"],
                                  formation_energy_per_atom=obs["formation_energy_per_atom"],
                                  energy_per_atom=obs["energy_per_atom"], is_stable=obs["is_stable"],
                                  is_novel=obs["is_newly_discovered"], origin=c.origin, episode_uid=uid)
                history["episode"].append(rec)
                policy.observe(rec)
                records.append(rec)
                self.w_rec.write(rec)
                self.w_struct.write({"episode_uid": uid, "query": qidx, "structure": c.structure.as_dict(),
                                     "success": success})
                hist_lines.append(history_line(qidx, c, obs))
                evaluated_keys.add(c.key)
                oracle = {k: obs[k] for k in ("energy_per_atom", "formation_energy_per_atom", "e_above_hull",
                                              "is_stable", "is_newly_discovered", "reduced_formula")}
                oracle["seconds"] = round(q1.get("seconds", 0) - q0.get("seconds", 0), 3)
                oracle["cache_hit"] = bool(q1.get("hits", 0) - q0.get("hits", 0))
                oracle["relax_steps"] = q1.get("relax_steps", 0) - q0.get("relax_steps", 0)
                picks.append((i, {"query": qidx, "oracle": oracle, "success": success}))
                # symmetry-equivalent duplicates of what was just evaluated are no longer worth a query
                remaining = [k for k in remaining if not _match(env, valid[k].structure, c.structure)]
                if env.is_done() or not remaining:
                    break
            picked = dict(picks)
            order = {i: n for n, (i, _) in enumerate(picks)}
            for i, c in enumerate(valid):
                self.w_cand.write({"episode_uid": uid, "seed": seed, "policy": policy.name, "phase": phase,
                                   "system": sid, "round": n_round, "cand": i, "prototype": c.proto_id,
                                   "decoration": c.decoration, "formula": c.structure.composition.reduced_formula,
                                   "n_atoms": len(c.structure), "origin": c.origin, "prior": c.p_stable,
                                   "features": c.features, "selected": i in picked, "pick_order": order.get(i),
                                   **(picked.get(i) or {})})
            n_round += 1
            if n_fail > 2 * a.budget:
                log.error("too many oracle failures, aborting episode %s", uid)
                break
        o_end = self.ostats.snapshot() if self.ostats else {}
        fm = MC.final_metrics(env)
        summary = {
            "episode_uid": uid, "seed": seed, "policy": policy.name, "phase": phase, "system": sid,
            "system_class": sclass, "n_elements": len(elements), "budget": a.budget, "queries": env.query_count,
            "rounds": n_round, "fallback_rounds": n_fallback, "oracle_failures": n_fail,
            "n_successes": sum(r["success"] for r in records),
            "curve": MC.compact_history(env), "final": fm,
            "msun_count": fm.get("novelty_stable_unique_novel_count"),
            "msun_fraction": fm.get("novelty_stable_unique_novel_fraction"),
            "audc": fm.get("discovery_curve_area_under_discovery_curve_normalized"),
            "llm": {"model": a.model if a.proposer == "llm" else "stub", "cost_usd": round(llm_cost, 6),
                    "prompt_tokens": llm_in, "completion_tokens": llm_out},
            "oracle": {"tag": self.otag, "init_seconds": round(o_init.get("seconds", 0) - o0.get("seconds", 0), 2),
                       "query_seconds": round(o_end.get("seconds", 0) - o_init.get("seconds", 0), 2),
                       "init_relax_steps": o_init.get("relax_steps", 0) - o0.get("relax_steps", 0),
                       "query_relax_steps": o_end.get("relax_steps", 0) - o_init.get("relax_steps", 0),
                       "relaxations": o_end.get("relaxations", 0) - o0.get("relaxations", 0),
                       "calls": o_end.get("calls", 0) - o0.get("calls", 0),
                       "cache_hits": o_end.get("hits", 0) - o0.get("hits", 0),
                       "n_h0_structures": len(env.initial_structures)},
            "wall_seconds": round(time.time() - t_start, 1),
            "memory_size": len(memory) if policy.uses_memory else 0,
        }
        self.w_ep.write(json_safe(summary))
        log.info("%s: queries=%d successes=%d mSUN=%s audc=%s oracle=%.0fs wall=%.0fs", uid, env.query_count,
                 summary["n_successes"], summary["msun_count"], summary["audc"],
                 summary["oracle"]["init_seconds"] + summary["oracle"]["query_seconds"], summary["wall_seconds"])
        return records, summary

    def _screen(self, cands, h0_by_id, elements, env, evaluated_keys):
        """Build structures, apply MADE-orchestrator-like static filters, attach features."""
        from made.evaluation.metrics import is_smact_valid
        from made.utils.convex_hull_utils import extract_structure_from_entry

        a = self.args
        valid, rejected, keys = [], {}, set()
        attempted = None
        for c in cands:
            err = realise(c, h0_by_id, a.max_atoms)
            if err is None and not set(map(str, c.structure.composition.elements)) <= set(elements):
                err = "element outside system"
            if err is None and not is_smact_valid(c.structure):
                err = "smact invalid"
            if err is None and (c.key in evaluated_keys or c.key in keys):
                err = "duplicate"
            if err is None and not a.no_uniqueness_filter:
                if attempted is None:
                    attempted = [s for s in (extract_structure_from_entry(e) for e in env.observed_entries) if s]
                if any(_match(env, c.structure, s) for s in attempted):
                    err = "matches known/evaluated structure"
            if err is not None:
                k = err.split(":")[0][:40]
                rejected[k] = rejected.get(k, 0) + 1
                continue
            if err is None and not a.no_uniqueness_filter and any(_match(env, c.structure, v.structure) for v in valid):
                rejected["duplicate within round"] = rejected.get("duplicate within round", 0) + 1
                continue
            keys.add(c.key)
            c.features = candidate_features(c.structure, c.proto_id, c.family, c.spacegroup, c.source, elements)
            valid.append(c)
        return valid, rejected


def _match(env, s1, s2) -> bool:
    if s1.composition.reduced_composition != s2.composition.reduced_composition:
        return False
    try:
        return bool(env.structure_matcher.fit(s1, s2))
    except Exception:  # noqa: BLE001
        return False


def main(argv=None):
    a = parse_args(argv)
    logging.basicConfig(level=getattr(logging, a.log_level), format="[%(asctime)s] %(levelname)s %(name)s: %(message)s")
    for noisy in ("httpx", "openai", "made", "pymatgen"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    run = Run(a)
    write_json(run.dir / "run_config.json", {"args": {k: str(v) for k, v in vars(a).items()},
                                             "env": env_fingerprint(["made", "orb-models", "pymatgen", "ase",
                                                                     "mace-torch", "openai"])})
    systems = MC.load_systems(a.systems, a.far_per_class)
    kwargs = json.loads(a.policy_kwargs)
    for n in a.policies:  # fail fast, before any GPU or API time is spent
        try:
            build_policy(n, 0, kwargs)
        except Exception as e:  # noqa: BLE001
            sys.exit(f"cannot load policy '{n}': {type(e).__name__}: {e}\n"
                     f"(the real ledger must be importable as chemharness.ledger; use toy_ledger to test the plumbing)")
    all_records = read_jsonl(run.dir / "records.jsonl")
    for seed in a.seeds:
        policies = [build_policy(n, seed, kwargs) for n in a.policies]
        memories = {p.name: [] for p, _ in policies}
        # resume: memory = records of this seed's completed write episodes, replayed in logged order
        for p, _ in policies:
            for r in all_records:
                if (r.get("seed") == seed and r.get("policy") == p.name and r.get("phase") == "write"
                        and r.get("episode_uid") in run.done):
                    memories[p.name].append(r)
                    p.observe(r)
        for phase in a.phases:
            plist = list(systems[phase])
            if phase == "write" and a.write_order == "shuffled":
                random.Random(seed).shuffle(plist)
            if a.only_systems:
                plist = [x for x in plist if MC.system_id(x[1]) in set(a.only_systems)]
            if a.max_systems_per_phase:
                plist = plist[: a.max_systems_per_phase]
            if phase != "write":
                for p, _ in policies:
                    if not getattr(p, "_frozen", False):
                        p.freeze()
                        p._frozen = True
                        write_json(run.dir / "memory" / f"{p.name}_seed{seed}.json",
                                   {"n_records": len(memories[p.name]), "policy_state": p.state_dict()})
            for sclass, elements in plist:
                for p, notes_k in policies:
                    uid = f"s{seed}|{p.name}|{phase}|{MC.system_id(elements)}"
                    mem = memories[p.name]
                    if uid in run.done:  # resume: already done (its records are in memory)
                        continue
                    try:
                        recs, _ = run.episode(seed, p, notes_k, phase, sclass, elements, mem)
                    except FileNotFoundError as e:
                        log.error("missing frozen data for %s: %s (run prepare_made_data.py)", uid, e)
                        continue
                    except LLMUnavailable as e:
                        sys.exit(f"LLM API unavailable during {uid}: {e}\nFix the key/quota/network and rerun the "
                                 f"same command; finished episodes are kept.")
                    except Exception:  # noqa: BLE001
                        log.error("episode %s crashed:\n%s", uid, traceback.format_exc())
                        continue
                    if phase == "write":
                        mem.extend(recs)
        log.info("seed %d finished; memory sizes %s", seed, {k: len(v) for k, v in memories.items()})
    log.info("done. results in %s", run.dir)


if __name__ == "__main__":
    main()
