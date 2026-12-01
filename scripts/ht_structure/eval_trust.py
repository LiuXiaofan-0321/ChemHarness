"""Study 3 — Trust learning across a stream of campaigns (the self-improvement angle).

Campaigns of a table arrive one at a time in R = 30 sha256-seeded orders. The campaign at stream position i is
optimised (10 seeds, budget 20, packaged SequentialPlanner) with the i campaigns completed before it as sources; then
it completes (its full measured grid becomes a source) and every trust learner is updated from its measurements only.

Experts (all prior values are measured outcomes of completed campaigns; experts differ only in structure):
  LLM expert   main effects routed by the sheet's factor_routing (AttributeRouting; "none" = all sources) + the sheet's
               declared pairs (DeclaredPairs, uniform source weights unless routed). glm-4.7 / glm-4.5-air sheets from
               elicit_structure.py; for SUZUKI / BH also the cached DeepSeek one-shot declarations of brainstorm B
               (runs/results/brainstorm_B/struct/, highest-weight attribute per factor; these make no pair claims).
  data expert  DataLearnedStructure (uniform below 3 sources) + DataSelectedPairs (none below 2 sources).
  no-LLM default expert (LLM-removal ablation): FlatAttributeStructure + all pairs.
Arms: llm:<m>, data, trust:<m> (per-claim Hedge blend of LLM and data experts; chemharness.trust, lr 2.0 = package
default, prior trust 0.5), gated:<m> (GatedStructure + GatedPairs, LLM vs data), default (no-LLM default expert),
trust:nollm (Hedge blend of the no-LLM default and the data expert), flat/hybrid (best fixed no-LLM arm of forms.md).
Writes runs/results/ht_structure/trust/<TABLE>.json: steps per (order, position, arm), trust trajectories, rewards.
--with-order (POST HOC extension, added after Study 1 showed the sheets' "pairwise" landscape is wrong on AMIDE):
adds a third claim type ("order", "3way"): do three-way combination effects transfer? Each source's three-way
residual (whole-condition residual minus its two-factor tables) is transferred with flat per-source weights when an
expert says yes. LLM expert: yes iff its sheet's landscape is "combination" (no sheet said so); data expert: yes iff
the leave-one-source-out gain on completed campaigns is positive (>= 2 sources); no-LLM default: yes (then the
default expert equals flat/hybrid). Reward = explained fraction of the completed campaign's three-way residual
energy (0 for "no"). GLM experts only. Output: runs/results/ht_structure/trust_order/<TABLE>.json.
--reward top5 (POST HOC, implies --with-order; added after the order variant showed that table-level agreement rewards
favour the LLM's "no three-way" claim on AMIDE although three-way transfer is what finds its best conditions):
each claim's experts are scored by a counterfactual on the just-completed campaign: the mean relative yield of the
top-5 conditions of the trust arm's prior with that claim set to the LLM's version vs the data's version (others at
their current trust), i.e. the objective of the packaged transfer-form gate. Output: trust_top5/<TABLE>.json.
Usage: .venv/bin/python -I scripts/ht_structure/eval_trust.py --tables SUZUKI BH AMIDE --workers 2
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "hte3"))
import common as C  # noqa: E402
import elicit_structure as E  # noqa: E402
import elicit_routing as ER  # noqa: E402
from chemharness.interaction import AllPairs, DataSelectedPairs, DeclaredPairs, GatedPairs  # noqa: E402
from chemharness.structure import (AttributeRouting, DataLearnedStructure, FlatAttributeStructure,  # noqa: E402
                                   GatedStructure, UniformStructure)
from chemharness.trust import ClaimTrust, factor_agreement, pair_agreement  # noqa: E402

N_ORDERS = 30
OUTDIR = C.OUT / "trust"
ORDER = False
REWARD = "agree"          # "agree" (pre-specified) | "top5" (post hoc, objective-aligned counterfactual reward)


def blend_prior(T, t, srcn, taus, wl, wd, pwl, pwd, incl, incd, r3p):
    """Prior of a trust arm for given per-claim trust values (same arithmetic as the run code; asserted equal)."""
    W = {}
    for f in T.factors:
        tau = taus[("factor", f)]
        a, b = _norm(wl.get(f), srcn), _norm(wd.get(f), srcn)
        W[f] = {n: tau * a[n] + (1 - tau) * b[n] for n in srcn}
    PW, SH = {}, {}
    for p in T.pairs:
        tau = taus[("pair", p)]
        a, b = _norm(pwl.get(p), srcn), _norm(pwd.get(p), srcn)
        w = {n: tau * a[n] + (1 - tau) * b[n] for n in srcn}
        sc = sum(w.values())
        if sc > 0:
            PW[p], SH[p] = {n: v / sc for n, v in w.items()}, sc
    lam = 0.0
    if ("order", "3way") in taus:
        tau = taus[("order", "3way")]
        lam = tau * incl + (1 - tau) * incd
    return T.main_prior(t, W) + T.pair_prior(t, PW, SH) + lam * r3p


def r3_vec(T, t, s):
    """Three-way residual of source s over target t's candidates (whole-condition residual minus two-factor tables)."""
    v = T.vec(t, s)
    return v["res"] - sum(v["pair"][p] for p in T.pairs)


def r3_gain(T, held, others, w=None):
    """Explained fraction of held-out campaign's own three-way residual energy by the (weighted) mean of others'."""
    y = r3_vec(T, held, held)
    E = float((y ** 2).sum())
    if E <= 0 or not others:
        return float("nan")
    w = w or {o: 1.0 for o in others}
    tot = sum(w[o] for o in others if w[o] > 0)
    pred = sum(w[o] * r3_vec(T, held, o) for o in others if w[o] > 0) / tot
    return float(np.clip((E - ((y - pred) ** 2).sum()) / E, -1.0, 1.0))


def llm_experts(table: str) -> dict:
    """label -> (AttributeRouting, DeclaredPairs or None)."""
    out = {}
    for m in ("glm-4.7", "glm-4.5-air"):
        agg = E.load(m, table)["aggregate"]
        route = {f: a for f, a in agg["factor_routing"].items() if a}
        dec = {tuple(k.split("|")): v for k, v in agg["declared_pairs"].items()}
        out[m] = (AttributeRouting(route), DeclaredPairs(dec))
    if table in ("SUZUKI", "BH"):
        for m in ("deepseek-v4-pro", "deepseek-flash"):
            r = ER.cached_routing(m, "named", table)
            if r is not None:
                out[f"{m}/named"] = (AttributeRouting(dict(r)), None)
    return out


class _NoPairs:
    def pair_weights(self, target, sources, factors):
        return {}


def stream_orders(names, table):
    rng = np.random.default_rng(C.stable_seed("ht_trust_orders", table))
    return [list(rng.permutation(names)) for _ in range(N_ORDERS)]


def evaluate_table(table: str) -> str:
    fp = OUTDIR / f"{table}.json"
    if fp.exists():
        return str(fp)
    t0 = time.time()
    T = C.Table(table)
    F, P = T.factors, T.pairs
    cache = {}
    experts = llm_experts(table)
    if ORDER:
        experts = {m: e for m, e in experts.items() if m.startswith("glm")}
        lands = {m: E.load(m, table)["aggregate"]["landscape"] for m in experts}
    data_main = DataLearnedStructure(list(T.attrs))
    data_pairs = DataSelectedPairs(AllPairs(None), min_sources=2, cache=cache)
    flat = FlatAttributeStructure(list(T.attrs))
    default_pairs = AllPairs(flat)
    trusted = list(experts) + ["nollm"]
    orders = stream_orders(T.names, table)
    steps = {}                    # arm -> [order][position] mean steps over seeds
    targets = []                  # [order][position] -> campaign name
    trust_traj = {m: [] for m in trusted}     # [order] -> list over positions of {claim: tau before the campaign}
    rewards = {m: [] for m in trusted}
    for oi, order in enumerate(orders):
        trusts = {m: ClaimTrust(lr=2.0, prior_llm=0.5) for m in trusted}
        targets.append(list(order))
        for m in trusted:
            trust_traj[m].append([])
        for i, t in enumerate(order):
            srcn = list(order[:i])
            S = T.sources(srcn)
            tc = T.target_campaign(t)
            arms = {}
            if not srcn:
                z = np.zeros(len(T.by[t].cands))
                names = (["data", "default", "flat/hybrid", "trust:nollm"] + [f"llm:{m}" for m in experts]
                         + [f"trust:{m}" for m in experts] + [f"gated:{m}" for m in experts])
                arms = {a: z for a in names}
                for m in trusted:
                    snap0 = {f"{c[0]}:{c[1] if c[0] == 'factor' else '|'.join(c[1])}": trusts[m].trust(c)
                             for c in [("factor", f) for f in F] + [("pair", p) for p in P]}
                    if ORDER:
                        snap0["order:3way"] = trusts[m].trust(("order", "3way"))
                    trust_traj[m][oi].append(snap0)
            else:
                wd = data_main.weights(tc, S, F)
                pwd = data_pairs.pair_weights(tc, S, F)
                wf = flat.weights(tc, S, F)
                pwf = default_pairs.pair_weights(tc, S, F)
                ex = {"nollm": (wf, pwf)}
                for m, (rt, dp) in experts.items():
                    ex[m] = (rt.weights(tc, S, F), dp.pair_weights(tc, S, F) if dp is not None else {})
                inc = {}
                r3p = np.zeros(len(T.by[t].cands))
                if ORDER:
                    per_src = {n: float(np.mean([wf[f][n] for f in F])) for n in srcn}
                    tot = sum(per_src.values())
                    r3p = sum(per_src[n] * r3_vec(T, t, n) for n in srcn) / tot
                    gains = [r3_gain(T, u, [o for o in srcn if o != u]) for u in srcn] if len(srcn) >= 2 else []
                    gains = [g for g in gains if np.isfinite(g)]
                    inc = {"data": float(bool(gains) and np.mean(gains) > 0), "nollm": 1.0}
                    for m in experts:
                        inc[m] = float(lands[m] == "combination")
                arms["data"] = T.main_prior(t, wd) + T.pair_prior(t, pwd) + inc.get("data", 0.0) * r3p
                arms["default"] = T.main_prior(t, wf) + T.pair_prior(t, pwf) + inc.get("nollm", 0.0) * r3p
                arms["flat/hybrid"] = T.form_prior(t, wf, "hybrid", srcn)
                for m in trusted:
                    wl, pwl = ex[m]
                    tr = trusts[m]
                    snap = {}
                    W = {}
                    for f in F:
                        tau = tr.trust(("factor", f))
                        snap[f"factor:{f}"] = tau
                        a = _norm(wl.get(f), srcn)
                        b = _norm(wd.get(f), srcn)
                        W[f] = {n: tau * a[n] + (1 - tau) * b[n] for n in srcn}
                    PW, SH = {}, {}
                    for p in P:
                        tau = tr.trust(("pair", p))
                        snap["pair:" + "|".join(p)] = tau
                        a, b = _norm(pwl.get(p), srcn), _norm(pwd.get(p), srcn)
                        w = {n: tau * a[n] + (1 - tau) * b[n] for n in srcn}
                        sc = sum(w.values())
                        if sc > 0:
                            PW[p], SH[p] = {n: v / sc for n, v in w.items()}, sc
                    lam = 0.0
                    if ORDER:
                        tau = tr.trust(("order", "3way"))
                        snap["order:3way"] = tau
                        lam = tau * inc[m] + (1 - tau) * inc["data"]
                    trust_traj[m][oi].append(snap)
                    arms[f"trust:{m}"] = T.main_prior(t, W) + T.pair_prior(t, PW, SH) + lam * r3p
                    if m != "nollm":
                        arms[f"llm:{m}"] = T.main_prior(t, wl) + T.pair_prior(t, pwl) + inc.get(m, 0.0) * r3p
                        rt, dp = experts[m]
                        gs = GatedStructure(rt, fallback=data_main, min_sources=3)
                        gpo = GatedPairs(dp if dp is not None else _NoPairs(), fallback=data_pairs, min_sources=2, cache=cache)
                        g3 = (inc[m] if ORDER and inc[m] >= inc["data"] else inc.get("data", 0.0))   # LLM "no" has gain 0
                        arms[f"gated:{m}"] = (T.main_prior(t, gs.weights(tc, S, F)) + T.pair_prior(t, gpo.pair_weights(tc, S, F))
                                              + (g3 if ORDER else 0.0) * r3p)
            for a, p in arms.items():
                steps.setdefault(a, [[] for _ in orders])[oi].append(float(np.mean(T.run(t, p))))
            # campaign t completes: score both experts' claims on its measurements, update trust
            if srcn and REWARD == "top5":
                rel = T.by[t].rel
                claims = [("factor", f) for f in F] + [("pair", p) for p in P] + ([("order", "3way")] if ORDER else [])
                for m in trusted:
                    wl, pwl = ex[m]
                    taus = {c: trusts[m].trust(c) for c in claims}
                    args_ = (wl, wd, pwl, pwd, inc.get(m, 0.0), inc.get("data", 0.0), r3p)
                    assert np.allclose(blend_prior(T, t, srcn, taus, *args_), arms[f"trust:{m}"])
                    rec = {"order": oi, "position": i, "target": t}
                    upd = []
                    for c in claims:
                        rl = float(np.mean(rel[np.argsort(-blend_prior(T, t, srcn, {**taus, c: 1.0}, *args_))[:5]]))
                        rd = float(np.mean(rel[np.argsort(-blend_prior(T, t, srcn, {**taus, c: 0.0}, *args_))[:5]]))
                        upd.append((c, rl, rd))
                        rec[f"{c[0]}:{c[1] if c[0] != 'pair' else '|'.join(c[1])}"] = [rl, rd]
                    for c, rl, rd in upd:                     # simultaneous update from the same pre-update trust
                        trusts[m].update(c, rl, rd)
                    rewards[m].append(rec)
            elif srcn:
                true_me, true_pt = T._me[t], T._pt.tables[t]
                for m in trusted:
                    wl, pwl = ex[m]
                    rec = {"order": oi, "position": i, "target": t}
                    for f in F:
                        se = {n: T._me[n][f] for n in srcn}
                        rl, rd = factor_agreement(wl.get(f, {}), se, true_me[f]), factor_agreement(wd.get(f, {}), se, true_me[f])
                        trusts[m].update(("factor", f), rl, rd)
                        rec[f"factor:{f}"] = [rl, rd]
                    for p in P:
                        tabs = {n: T._pt.tables[n][p] for n in srcn}
                        rl, rd = pair_agreement(pwl.get(p), tabs, true_pt[p]), pair_agreement(pwd.get(p), tabs, true_pt[p])
                        trusts[m].update(("pair", p), rl, rd)
                        rec["pair:" + "|".join(p)] = [rl, rd]
                    if ORDER:
                        g = r3_gain(T, t, srcn, {n: float(np.mean([wf[f][n] for f in F])) for n in srcn})
                        rl, rd = g * inc[m], g * inc["data"]
                        trusts[m].update(("order", "3way"), rl, rd)
                        rec["order:3way"] = [rl, rd]
                    rewards[m].append(rec)
        print(f"{table} order {oi + 1}/{len(orders)} ({time.time() - t0:.0f}s)", flush=True)
    res = {"table": table, "n_orders": len(orders), "targets": targets, "steps": steps, "trust": trust_traj,
           "rewards": rewards, "experts": {m: {"route": e[0].route, "pairs": {"|".join(p): r for p, r in (e[1].declared.items() if e[1] else [])}}
                                           for m, e in experts.items()}, "seconds": time.time() - t0}
    OUTDIR.mkdir(parents=True, exist_ok=True)
    fp.write_text(json.dumps(res))
    return str(fp)


def _norm(ws, names):
    if not ws:
        return {n: 0.0 for n in names}
    tot = sum(w for w in ws.values() if w > 0)
    if tot <= 0:
        return {n: 0.0 for n in names}
    return {n: max(ws.get(n, 0.0), 0.0) / tot for n in names}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", nargs="+", default=list(C.TABLES))
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--with-order", action="store_true")
    ap.add_argument("--reward", choices=("agree", "top5"), default="agree")
    args = ap.parse_args()
    global ORDER, OUTDIR, REWARD
    if args.with_order:
        ORDER, OUTDIR = True, C.OUT / "trust_order"
    if args.reward == "top5":
        ORDER, REWARD, OUTDIR = True, "top5", C.OUT / "trust_top5"
    with Pool(min(args.workers, 2)) as pool:
        for r in pool.imap_unordered(evaluate_table, args.tables):
            print("wrote", r, flush=True)


if __name__ == "__main__":
    main()
