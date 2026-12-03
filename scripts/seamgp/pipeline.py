"""SEAM-GP per-target pipeline (leave-one-task-out): Stage A / lattice fits, member sets, nested lambda selection, Gibbs
weights and Stage-2 campaigns for every configuration of the pre-registered 2^4 design plus seam_map and seam_shared.

Configurations (chemharness/seamgp.py: shapley_config, cube_name): a 4-letter code over the factors W (decision vs
evidence weights), A (continuous Stage-A members vs v3's lattice), H (hierarchy vs flat), L (lambda learned by nested
LOSO vs fixed at its corner value: 0 under decision weights, 1 under evidence weights); upper case = on.
  WAHL = SEAM-GP;  Wahl = ARC-GP v3 (bit for bit);  wahl = v3_evidence;  wAHl = seam_evidence;  WaHL = seam_lattice;
  WAhL = seam_flat;  WAHl = seam_lambda0.
  seam_map    = WAHL with the argmax member instead of the mixture.
  seam_shared = WAHL with one relevance vector for every term (omega -> 0).
Stage 2 = ARC-GP v3's target model and acquisition (preset('v3'): EI, wide beta grid, cap 512, eps0 0.05).
"""
from __future__ import annotations

import itertools
import time
import warnings

import numpy as np

import seamcommon as CM  # noqa: F401  (sets sys.path)
from chemharness import arcgp as A
from chemharness import seamgp as SG

CUBE = [tuple(bool(x) for x in on) for on in itertools.product([1, 0], repeat=4)]
CUBE_NAMES = [SG.cube_name(on) for on in CUBE]
ALIASES = {"WAHL": "seam", "Wahl": "v3", "wahl": "v3_evidence", "wAHl": "seam_evidence", "WaHL": "seam_lattice",
           "WAhL": "seam_flat", "WAHl": "seam_lambda0"}
EXTRA = ("seam_map", "seam_shared")
ARC_CFG = A.preset("v3")


def run_campaigns(tm, cfg, y, rel, budget, seeds, steps_fn):
    """ARC-GP's campaign loop (scripts/arcgp/run_dev.run_campaigns): transfer_bo.pick tie-break."""
    import transfer_bo as TB
    Na = len(y)
    cache, st, first, picks = {}, [], [], []
    for s in range(seeds):
        order = np.random.default_rng(s).permutation(Na)
        meas = []
        for _ in range(min(budget, Na)):
            k = tuple(meas)
            if k not in cache:
                cache[k] = A.acquire(tm, meas, y[meas], cfg.acquisition)
            meas.append(TB.pick(cache[k], meas, order))
        st.append(steps_fn(rel[meas], budget))
        first.append(float(rel[meas[0]]))
        picks.append(meas)
    return st, first, picks


def zero_shot_walk(tm, rel, budget) -> int:
    pm = tm.prior_mean()
    o0 = np.argsort(-pm, kind="stable")
    hit = np.where(rel[o0] >= 0.95)[0]
    return int(hit[0] + 1) if len(hit) and hit[0] < budget else budget + 1


def build(basis, Y, Dt, dist, meta: SG.MetaPrior, budget: int, seed: int, cfg_base: SG.SeamConfig | None = None,
          want=("cont", "lattice", "shared"), log=None) -> dict:
    """Every member set of one target: (A, H) in {cont, lattice} x {hier, flat} and the shared set."""
    cfg_base = cfg_base or SG.SeamConfig()
    cap = budget + 1
    Ys, sigma, keep = A.prepare_sources(Y, basis)
    assert keep.all()
    C = len(Ys)
    out = {"Ys": Ys, "sigma": sigma, "ms": {}, "diag": {}, "sec": {}}
    flat = SG.MetaPrior.flat_prior()
    if "lattice" in want:
        alpha_h = (lambda kind: tuple(meta.alpha[kind]))
        for H, al in (("flat", None), ("hier", alpha_h)):
            t0 = time.time()
            held = SG.nested_loso_np(Y, basis, Dt, A.preset("v2"), al)
            fit = SG.lattice_fit(basis, Y, Dt, al)
            ms = SG.lattice_members(fit, held, cap)
            out["ms"][("lattice", H)] = ms
            out["sec"][f"lattice_{H}"] = round(time.time() - t0, 1)
            if H == "flat":
                out["lattice_flat_fit"], out["lattice_flat_held"] = fit, held
    if "cont" in want:
        for H, mp in (("hier", meta), ("flat", flat)):
            t0 = time.time()
            res = SG.stage_a(basis, Ys, dist, mp, C, cfg_base, seed=seed)
            ms = SG.continuous_members(basis, res["opts"], Y, cfg_base)
            out["ms"][("cont", H)] = ms
            out["sec"][f"cont_{H}"] = round(time.time() - t0, 1)
            out["diag"][f"stageA_{H}"] = stage_a_diag(res)
            if H == "hier":
                out["stageA_hier"] = res
    if "shared" in want:
        t0 = time.time()
        res = SG.fit_shared(basis, Ys, dist, meta, C, cfg_base, seed=seed)
        out["ms"][("shared", "hier")] = SG.continuous_members(basis, res["opts"], Y, cfg_base)
        out["sec"]["shared"] = round(time.time() - t0, 1)
        out["diag"]["shared"] = {"U": res.get("U_shared", np.zeros(0)).round(3).tolist(), "groups": dist.names}
    return out


def stage_a_diag(res: dict) -> dict:
    """Per term: option posterior p_A, the MAP context mode's learnability (all / active parameters) and shares."""
    d = {"m_table": np.round(res["m_table"], 3).tolist(), "omega": res["omega"], "terms": {}}
    for o in res["opts"]:
        p = np.exp(o.log_post())
        ctx = [i for i, m in enumerate(o.modes) if m.kind == "ctx"]
        best = max(ctx, key=lambda i: p[i]) if ctx else None
        top = int(np.argmax(p))
        e = {"kind": o.term.kind, "d": o.term.d, "p_A": {m.name: round(float(x), 4) for m, x in zip(o.modes, p)},
             "map": o.modes[top].name}
        if best is not None:
            md = o.modes[best]
            k = md.r
            s = SG._softmax0(md.theta[:k + 1])
            pi = 0.9 * s
            pi[-1] += 0.1
            e.update({"ctx_mode": md.name, "lam": md.lam, "lam_active": md.lam_active, "p": int(len(md.theta)),
                      "pi": np.round(pi, 3).tolist()})
        pool = next((m for m in o.modes if m.kind == "pool"), None)
        if pool is not None:
            e["lam_pool"] = pool.lam
        d["terms"][o.term.name] = e
    return d


def target_configs() -> dict:
    from dataclasses import replace
    out = {nm: SG.shapley_config(on) for nm, on in zip(CUBE_NAMES, CUBE)}
    out["seam_map"] = replace(SG.shapley_config((1, 1, 1, 1)), select="map")
    out["seam_shared"] = replace(SG.shapley_config((1, 1, 1, 1)), shared=True)
    return out


def member_key(cfg: SG.SeamConfig) -> tuple:
    if cfg.shared:
        return ("shared", "hier")
    return ("cont" if cfg.members == "continuous" else "lattice", "hier" if cfg.hierarchy else "flat")


def run_target(basis, Y, Dt, dist, meta, avail, y, rel, budget, seeds, steps_fn, seed=0, names=None,
               want=("cont", "lattice", "shared")) -> dict:
    """Every configuration on one target. Returns per-configuration results and diagnostics."""
    warnings.simplefilter("ignore", RuntimeWarning)
    t0 = time.time()
    cfgs = target_configs()
    if names is not None:
        cfgs = {k: v for k, v in cfgs.items() if k in names}
    need = set(member_key(c) for c in cfgs.values())
    want = tuple(w for w in want if any(k[0] == w for k in need))
    B = build(basis, Y, Dt, dist, meta, budget, seed, want=want)
    cap = budget + 1
    out = {"res": {}, "diag": B["diag"], "sec_build": B["sec"], "lambda": {}, "check": {}}
    losses = {}
    for key in need:
        ms = B["ms"][key]
        losses[key] = SG.member_losses(ms.held, ms.main, ms.rows, ms.Mtau(), ms.near, ms.obs, cap, ms.S)
    # exactness check of the v3 corner: same loss table as arcgp.decision_weights
    if ("lattice", "flat") in need:
        fit, held = B["lattice_flat_fit"], B["lattice_flat_held"]
        arc = A.ARCGP(basis, ARC_CFG).fit(Y, Dt, walk_cap=cap, held=held)
        out["check"]["v3_loss_equal"] = bool(np.array_equal(arc.decision["loss"], losses[("lattice", "flat")]))
    # nested lambda selection (shared inner replays per member set)
    t1 = time.time()
    lam = {}
    for key in need:
        learn = {k: c for k, c in cfgs.items() if member_key(c) == key and c.lam == "learned"}
        if learn:
            rep = SG.select_lambda(B["ms"][key], learn, cap)
            lam.update(rep)
    out["sec_lambda"] = round(time.time() - t1, 1)
    out["lambda"] = lam
    # Stage 2 per configuration
    src = SG.StageTwoSource(basis, ARC_CFG, [basis.project(B["Ys"], t) for t in basis.terms], B["sigma"])
    for name, c in cfgs.items():
        t2 = time.time()
        key = member_key(c)
        ms = B["ms"][key]
        lmb = lam[name]["lambda"] if c.lam == "learned" else c.default_lambda()
        lw, eta = SG.weights_for(ms, losses[key], c, lmb)
        plan = SG.plan_from(ms, lw, c.cap)
        tm = A.TargetModel(src, avail, plan=plan)
        st, first, picks = run_campaigns(tm, ARC_CFG, y, rel, budget, seeds, steps_fn)
        pw = np.exp(lw - lw.max())
        pw = pw / pw.sum()
        out["res"][name] = {"steps": float(np.mean(st)), "per_seed": st, "first_rel": float(np.mean(first)),
                            "walk": zero_shot_walk(tm, rel, budget), "lambda": lmb, "eta": float(eta), "K": int(ms.K),
                            "ess": float(1.0 / np.sum(pw ** 2)), "n_structures": int(tm.n_structures),
                            "mean_walk_w": float(pw @ losses[key] / ms.n * (cap - 1) + 1),
                            "min_mean_walk": float(losses[key].min() / ms.n * (cap - 1) + 1),
                            "sec": round(time.time() - t2, 1)}
    out["sec"] = round(time.time() - t0, 1)
    return out
