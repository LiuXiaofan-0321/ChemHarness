"""Contextual-GP baseline (Krause & Ong 2011, the kernel of CGP-UCB) for few-shot transfer over categorical factorial
designs, run under the same leave-one-task-out protocol as ARC-GP v3 on T1-T5 (development) and, once, on the holdouts
H1-H3 (+ H2a, descriptive) under a separate sha256 manifest.

Model
-----
    k((c, x), (c', x')) = k_z(c, c') k_x(x, x') + sigma^2 [c = c'][x = x']
    k_z = sum_b theta_b G_b    over ARC-GP's task-context dictionary (universal 11^T, one attribute-match kernel per
                               context attribute, fingerprint similarity, identity; theta_b >= 0), restricted to the
                               kernels identifiable on the sources (Dictionary.restrict) -- ONE context kernel shared by
                               every input direction;
    k_x = exp(-sum_f [x_f != x'_f] / ell_f)   exponentiated Hamming kernel (as the RGPE / MTGP baselines).
On a full factorial k_x = sum_e lambda_e(ell) P_e (+ constant), so the model is sum_e (lambda_e K_z) (x) P_e: a context-
indexed ICM whose task covariance has the same shape for every ANOVA term (the shared-coregionalisation family of
SYNTHESIS Corollary 1).

Sources are standardised per task (zero mean, unit sd over the grid; missing cells by the additive fit, as in ARC-GP).
Hyperparameters (log theta_b, log ell_f, log sigma^2) maximise the sources' marginal likelihood (Kronecker
eigendecomposition, analytic gradients, L-BFGS-B, three deterministic starts); refitted for every target on its own
source set, never on target data.

Target phase (same conventions as the RGPE / MTGP baselines of scripts/mech_role/transfer_bo.py): exact zero-shot
posterior of the target's latent f_t on the grid given the sources; first two picks = argmax of the zero-shot mean;
afterwards the target's observations are standardised by their own mean / sd and modelled as c + f_t(x) + eps with a
vague intercept c ~ N(0, nu^2) (marginalised exactly) and eps ~ N(0, sigma^2); acquisition = log expected improvement
over the best standardised observation; ties broken by transfer_bo.pick (first maximum in a seeded random order).
Metric, budgets, seeds: seq_eval (T1-T5) and run_holdout.BUDGET / 5 seeds (holdouts).

Subcommands
  dev                 T1-T5 leave-one-task-out (development; may be re-run)
  freeze              writes runs/results/arcgp/contextual_manifest.txt (sha256 of this file, the frozen model, the
                      holdout loaders / data / v3 holdout results it is paired with, the original holdout manifest, and
                      the PROTOCOL below). Must precede `holdout`. The original holdout_manifest.txt is left untouched
                      (holdout.json records its sha256).
  holdout             verifies the contextual manifest, refuses if the holdout results already exist, runs once
  report              rewrites contextual.json / contextual.md from the stored rows

Usage: .venv/bin/python -I scripts/arcgp/contextual_gp.py dev --workers 8
       .venv/bin/python -I scripts/arcgp/contextual_gp.py freeze
       .venv/bin/python -I scripts/arcgp/contextual_gp.py holdout --workers 8
Writes runs/results/arcgp/contextual.json and contextual.md.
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
import warnings
from pathlib import Path

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "mech_role"))
sys.path.insert(0, str(ROOT / "scripts" / "arcgp"))

from chemharness import arcgp as A  # noqa: E402

OUT = ROOT / "runs" / "results" / "arcgp"
OUT_JSON, OUT_MD = OUT / "contextual.json", OUT / "contextual.md"
MANIFEST = OUT / "contextual_manifest.txt"
LOG2PI = float(np.log(2 * np.pi))
N_INIT = 2                     # picks from the zero-shot mean before the target model takes over (transfer_bo.N_INIT)
NU2 = 10.0                     # intercept prior variance (standardised units; vague)
B_THETA = (np.log(1e-4), np.log(1e2))
B_ELL = (np.log(1e-2), np.log(1e2))
B_SN2 = (np.log(1e-6), np.log(10.0))

PROTOCOL = """\
Contextual-GP (Krause & Ong 2011) holdout protocol (fixed before the baseline was run on any holdout)
Baseline: scripts/arcgp/contextual_gp.py, class ContextualGP, exactly as run on T1-T5 (development); no setting changed
  after the development run. Kernel k_z (x) k_x + sigma^2 I with k_z = sum_b theta_b G_b over ARC-GP's dictionary
  (universal, attribute match, similarity if present, identity; kernels not identifiable on the sources dropped),
  k_x = exponentiated Hamming; hyperparameters by type-II ML on the standardised sources only, three deterministic
  starts; zero-shot mean for the first two picks; then standardised target observations, vague intercept (nu^2 = 10),
  log-EI; transfer_bo.pick tie-break.
Tables, loaders, budgets, seeds, metric: identical to scripts/arcgp/run_holdout.py (H1, H2, H2a, H3; budgets 10 / 8 /
  10 / 20; 5 seeds; steps to the first relative response >= 0.95, budget + 1 if never; secondary: mean simple regret,
  first-pick relative response). Constant tasks dropped as in run_holdout.load.
Comparison: paired by task with ARC-GP v3 from runs/results/arcgp/holdout.json (run earlier under
  holdout_manifest.txt): d = v3 - contextual GP; campaign-bootstrap 95% CIs (4000) and two-sided bootstrap p; Holm over
  {H1, H2, H3}. H2a is descriptive only. The baseline is run once; a documented bug fix needs --rerun-reason and a new
  manifest (freeze --reason).
"""


# ================================================================================================ the model
def hamming_stack(codes: np.ndarray) -> np.ndarray:
    """(m, N, N) mismatch indicators [x_f != x'_f] per factor."""
    codes = np.asarray(codes, int)
    return np.stack([(codes[:, f][:, None] != codes[:, f][None, :]).astype(float) for f in range(codes.shape[1])])


class ContextualGP:
    """Product-kernel contextual GP on complete source grids. G: (B, n, n) context kernels over the C sources (rows
    0..C-1) and optionally the target (row C); names: their dictionary names; H: (m, N, N) Hamming mismatch stack."""

    def __init__(self, G: np.ndarray, names: list, H: np.ndarray, n_src: int):
        self.G, self.names, self.H, self.C = np.asarray(G, float), list(names), H, int(n_src)
        self.B, self.m, self.N = self.G.shape[0], H.shape[0], H.shape[1]
        self.GS = self.G[:, :self.C, :self.C]
        self._kx_cache: dict = {}

    # -------------------------------------------------------------------------------------------- likelihood
    def _unpack(self, p):
        return np.exp(p[:self.B]), np.exp(p[self.B:self.B + self.m]), float(np.exp(p[-1]))

    def _kx(self, ell):
        key = tuple(np.round(ell, 12))
        if key not in self._kx_cache:
            if len(self._kx_cache) > 4:
                self._kx_cache.clear()
            Kx = np.exp(-np.tensordot(1.0 / ell, self.H, 1))
            b, Qx = np.linalg.eigh(Kx)
            self._kx_cache[key] = (Kx, np.maximum(b, 0.0), Qx)
        return self._kx_cache[key]

    def nll(self, p, Y):
        """Negative log marginal likelihood of the standardised sources Y (C, N) and its gradient."""
        theta, ell, s2 = self._unpack(p)
        Kz = np.einsum("b,bij->ij", theta, self.GS)
        a, Qz = np.linalg.eigh(Kz)
        a = np.maximum(a, 0.0)
        Kx, b, Qx = self._kx(ell)
        Yt = Qz.T @ Y @ Qx
        D = a[:, None] * b[None, :] + s2
        iD = 1.0 / D
        At = Yt * iD
        f = 0.5 * float((Yt * At).sum() + np.log(D).sum() + Y.size * LOG2PI)
        A_ = Qz @ At @ Qx.T                                    # alpha = K^-1 vec(Y) as a C x N matrix
        AKx = A_ @ Kx
        g = np.empty_like(p)
        for i in range(self.B):                                  # d K / d log theta_i = theta_i G_i (x) K_x
            Gi = self.GS[i]
            quad = theta[i] * float((A_ * (Gi @ AKx)).sum())
            dz = np.einsum("ij,ij->j", Qz, Gi @ Qz)
            tr = theta[i] * float((dz[:, None] * b[None, :] * iD).sum())
            g[i] = 0.5 * (tr - quad)
        KzA = Kz @ A_
        for f_ in range(self.m):                                 # d K / d log ell_f = K_z (x) (K_x o H_f / ell_f)
            Mf = Kx * self.H[f_] / ell[f_]
            quad = float(((KzA @ Mf) * A_).sum())
            dx = np.einsum("ij,ij->j", Qx, Mf @ Qx)
            tr = float((a[:, None] * dx[None, :] * iD).sum())
            g[self.B + f_] = 0.5 * (tr - quad)
        g[-1] = 0.5 * s2 * (float(iD.sum()) - float((A_ * A_).sum()))
        return f, g

    def fit(self, Y: np.ndarray):
        """Type-II ML on the standardised sources Y (C, N); three deterministic starts."""
        Y = np.asarray(Y, float)
        self.Y = Y
        bounds = [B_THETA] * self.B + [B_ELL] * self.m + [B_SN2]
        best = None
        for le, lt in ((0.0, np.log(0.3)), (np.log(0.3), np.log(1.0)), (np.log(3.0), np.log(0.1))):
            x0 = np.r_[np.full(self.B, lt), np.full(self.m, le), np.log(0.1)]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                r = minimize(self.nll, x0, args=(Y,), jac=True, method="L-BFGS-B", bounds=bounds,
                             options={"maxiter": 300})
            if best is None or r.fun < best.fun:
                best = r
        self.p, self.nll_opt = best.x, float(best.fun)
        self.theta, self.ell, self.s2 = self._unpack(self.p)
        return self

    def hyper(self) -> dict:
        return {"theta": dict(zip(self.names, np.round(self.theta, 5).tolist())),
                "ell": np.round(self.ell, 4).tolist(), "sigma2": round(self.s2, 6), "nll": round(self.nll_opt, 3)}

    # -------------------------------------------------------------------------------------------- zero shot
    def zero_shot(self, t: int | None = None):
        """Exact posterior of the target's latent f_t (row t of G, default C) on the grid given the sources:
        mean (N,), covariance (N, N) (standardised units)."""
        t = self.C if t is None else t
        theta, ell, s2 = self.theta, self.ell, self.s2
        Kz = np.einsum("b,bij->ij", theta, self.GS)
        a, Qz = np.linalg.eigh(Kz)
        a = np.maximum(a, 0.0)
        Kx, b, Qx = self._kx(ell)
        kts = np.einsum("b,bi->i", theta, self.G[:, :self.C, t])
        ktt = float(np.einsum("b,b->", theta, self.G[:, t, t]))
        D = a[:, None] * b[None, :] + s2
        Yt = Qz.T @ self.Y @ Qx
        u = Qz.T @ kts
        mean = Qx @ ((u @ (Yt / D)) * b)
        v = ktt * b - b ** 2 * ((u ** 2)[:, None] / D).sum(0)
        cov = (Qx * np.maximum(v, 0.0)) @ Qx.T
        return mean, cov


def target_scores(m: np.ndarray, S: np.ndarray, s2: float, O, y, nu2: float = NU2):
    """log-EI scores on the available cells after observations y (raw) at O (>= N_INIT): standardised observations,
    model c + f + eps, f ~ N(m, S), c ~ N(0, nu2), eps ~ N(0, s2)."""
    import transfer_bo as TB
    O = list(O)
    ys = TB.standardise(y)
    KO = S[np.ix_(O, O)] + nu2 + s2 * np.eye(len(O))
    cf = cho_factor(KO, lower=True)
    KxO = S[:, O] + nu2
    mu = m + KxO @ cho_solve(cf, ys - m[O])
    var = np.diag(S) + nu2 - np.einsum("ij,ji->i", KxO, cho_solve(cf, KxO.T))
    return TB.log_ei(mu, np.sqrt(np.maximum(var, 1e-12)), float(ys.max()))


def run_campaign(m: np.ndarray, S: np.ndarray, s2: float, y: np.ndarray, budget: int, seed: int, cache: dict) -> list:
    """Picks (indices into the available cells) of one campaign; y = the target's raw responses on those cells."""
    import transfer_bo as TB
    Na = len(m)
    order = np.random.default_rng(seed).permutation(Na)
    meas = []
    for _ in range(min(budget, Na)):
        if len(meas) < N_INIT:
            score = m
        else:
            key = tuple(meas)
            if key not in cache:
                cache[key] = target_scores(m, S, s2, meas, y[meas])
            score = cache[key]
        meas.append(TB.pick(score, meas, order))
    return meas


def fit_for_target(basis: A.AnovaBasis, Y_src: np.ndarray, Dt: A.Dictionary):
    """ContextualGP fitted on the raw source responses Y_src (C, N; NaN = missing) with the dictionary restricted to
    the sources + target (target = last row)."""
    Ys, _, keep = A.prepare_sources(Y_src, basis)
    assert keep.all()
    gp = ContextualGP(Dt.G, Dt.names, hamming_stack(basis.codes), len(Ys)).fit(Ys)
    return gp


def term_cos2(basis: A.AnovaBasis, pred: np.ndarray, truth: np.ndarray) -> dict:
    """Per main term: squared cosine between the term projections of a zero-shot mean and the truth."""
    out = {}
    for t in basis.terms:
        if t.kind != "main":
            continue
        p, q = basis.project(pred, t), basis.project(truth, t)
        den = float((p @ p) * (q @ q))
        out[t.name] = float((p @ q) ** 2 / den) if den > 0 else 0.0
    return out


# ================================================================================================ evaluation runs
def _regret(rel_picks, budget):
    best = np.maximum.accumulate(np.asarray(rel_picks, float))
    return float(np.mean(1.0 - best[:budget]))


def job(args):
    """One leave-one-task-out target (development or holdout table)."""
    tb, ti, kind = args
    warnings.simplefilter("ignore", RuntimeWarning)
    import seq_eval as SE
    t0 = time.time()
    if kind == "dev":
        import run_loco as R
        d = R.table_data(tb)
        budget, seeds = SE.BUDGET[tb], SE.SEEDS[tb]
        src = [i for i in range(len(d["cs"])) if i != ti and not d["const"][i]]
    else:
        import run_holdout as H
        d = H.table_data(tb)
        budget, seeds = H.BUDGET[tb], 5
        src = [i for i in range(len(d["cs"])) if i != ti]
    cs, basis = d["cs"], d["basis"]
    t = cs[ti]
    Dt = d["D"].restrict(src, ti)
    gp = fit_for_target(basis, d["Y"][src], Dt)
    m, S = gp.zero_shot()
    avail = d["idx"][ti]
    ma, Sa = m[avail], S[np.ix_(avail, avail)]
    y, rel = t.y, t.rel
    cache, st, rg, fr = {}, [], [], []
    for s in range(seeds):
        pk = run_campaign(ma, Sa, gp.s2, y, budget, s, cache)
        st.append(SE.steps(rel[pk], budget))
        rg.append(_regret(rel[pk], budget))
        fr.append(float(rel[pk[0]]))
    o0 = np.argsort(-ma, kind="stable")
    hit = np.where(rel[o0] >= 0.95)[0]
    walk = int(hit[0] + 1) if len(hit) and hit[0] < budget else budget + 1
    return {"target": t.name, "steps": float(np.mean(st)), "per_seed": st, "regret": float(np.mean(rg)),
            "first_rel": float(np.mean(fr)), "walk": walk, "hyper": gp.hyper(), "kernels": Dt.names,
            "sec": round(time.time() - t0, 1)}


def boot(v, rng, nb=4000):
    v = np.asarray(v, float)
    idx = rng.integers(0, len(v), (nb, len(v)))
    m = v[idx].mean(1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def boot_p(dd, rng, nb=4000) -> float:
    dd = np.asarray(dd, float)
    if np.all(dd == 0):
        return 1.0
    idx = rng.integers(0, len(dd), (nb, len(dd)))
    m = dd[idx].mean(1)
    return float(min(1.0, 2 * min((m <= 0).mean(), (m >= 0).mean())))


def holm(ps: list) -> list:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    run, out = 0.0, [1.0] * len(ps)
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


def references(tb: str, kind: str) -> dict:
    """Per-task steps of v3 (and RGPE / MTGP) from the frozen result files: arm -> {target: steps}."""
    if kind == "dev":
        d = json.loads((OUT / "dev_v3.json").read_text())
        rows = d["raw"][tb]["arc"]
        out = {"v3": {r["target"]: r["res"]["v3"]["steps"] for r in rows}}
        tbo = json.loads((ROOT / "runs" / "results" / "mech_role" / "transfer_bo.json").read_text())["tables"][tb]
        for a in ("rgpe", "mtgp"):
            out[a] = {r["target"]: r["res"][a]["steps"] for r in tbo["rows"]}
        return out
    d = json.loads((OUT / "holdout.json").read_text())["tables"][tb]
    return {a: {r["target"]: r["res"][a]["steps"] for r in d["rows"]} for a in ("v3", "rgpe", "mtgp")}


def summarise(tb: str, kind: str, rows: list) -> dict:
    rng, prng = np.random.default_rng(0), np.random.default_rng(1)
    names = [r["target"] for r in rows]
    v = np.array([r["steps"] for r in rows])
    ref = references(tb, kind)
    out = {"n": len(rows), "contextual_gp": {"mean": float(v.mean()), "ci": boot(v, rng),
                                             "regret": float(np.mean([r["regret"] for r in rows])),
                                             "first_rel": float(np.mean([r["first_rel"] for r in rows])),
                                             "walk": float(np.mean([r["walk"] for r in rows]))},
           "refs": {}, "paired": {}}
    for a, m in ref.items():
        w = np.array([m[nm] for nm in names])
        out["refs"][a] = {"mean": float(w.mean()), "ci": boot(w, rng)}
        dd = w - v                                        # reference minus contextual GP (v3 - KO for a = v3)
        out["paired"][f"{a} - contextual_gp"] = {"d": float(dd.mean()), "ci": boot(dd, rng), "p": boot_p(dd, prng),
                                                 "n_fewer": int((dd < 0).sum()), "n_more": int((dd > 0).sum()),
                                                 "n_tie": int((dd == 0).sum())}
    th = {}
    for r in rows:
        for k, val in r["hyper"]["theta"].items():
            th.setdefault(k, []).append(val)
    out["theta_median"] = {k: float(np.median(x)) for k, x in th.items()}
    out["ell_median"] = np.median(np.array([r["hyper"]["ell"] for r in rows]), 0).tolist()
    out["sigma2_median"] = float(np.median([r["hyper"]["sigma2"] for r in rows]))
    return out


# ================================================================================================ manifest
def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def manifest_files() -> list:
    import run_holdout as H
    return (["scripts/arcgp/contextual_gp.py", "chemharness/arcgp.py", "scripts/arcgp/run_holdout.py",
             "scripts/arcgp/run_loco.py", "scripts/mech_role/transfer_bo.py", "scripts/mech_role/seq_eval.py",
             "scripts/mech_role/tables.py", "runs/results/arcgp/holdout.json", "runs/results/arcgp/holdout_manifest.txt",
             "runs/results/arcgp/contextual_dev.json"] + list(H.DATA))


def write_manifest(reason: str | None):
    L = ["# Contextual-GP holdout manifest (sha256). Written by scripts/arcgp/contextual_gp.py freeze.",
         f"# created {time.strftime('%Y-%m-%d %H:%M:%S')}" + (f"; re-freeze reason: {reason}" if reason else ""),
         "# A new entry next to holdout_manifest.txt (left unchanged so that holdout.json's manifest_sha256 stays valid).",
         ""]
    for f in manifest_files():
        L.append(f"{sha(ROOT / f)}  {f}")
    L += ["", PROTOCOL]
    MANIFEST.write_text("\n".join(L) + "\n")


def check_manifest():
    txt = MANIFEST.read_text()
    bad = []
    for line in txt.splitlines():
        parts = line.split("  ", 1)
        if len(parts) == 2 and len(parts[0]) == 64:
            if not (ROOT / parts[1]).exists() or sha(ROOT / parts[1]) != parts[0]:
                bad.append(parts[1])
    if bad:
        raise SystemExit(f"contextual manifest mismatch, refusing to run: {bad}")
    if PROTOCOL not in txt:
        raise SystemExit("protocol text changed since freeze, refusing to run")


# ================================================================================================ report
def fmt(e):
    return f"{e['mean']:.2f} [{e['ci'][0]:.2f}, {e['ci'][1]:.2f}]"


def write_md(res: dict):
    SHORT = {"SUZUKI": "T1", "BH": "T2", "AMIDE": "T3", "DEOXYF": "T4", "ARYL": "T5"}
    L = ["# Contextual-GP baseline (Krause & Ong 2011) vs ARC-GP v3", "",
         "Generated by `scripts/arcgp/contextual_gp.py`. Product kernel k_z (x) k_x, k_z = sum_b theta_b G_b over ARC-GP's "
         "context dictionary (one task kernel for every input direction), k_x = exponentiated Hamming; hyperparameters by "
         "type-II ML on the standardised sources of each target; zero-shot mean for the first two picks, then "
         "standardised target observations + vague intercept, log-EI. Same budgets, seeds, metric and tie-break as the "
         "v3 runs. d = v3 - contextual GP (negative = v3 better); 95% campaign-bootstrap CIs; lower steps are better.",
         ""]
    for kind, title in (("dev", "Development tables T1-T5 (post hoc for v3; first run for the contextual GP)"),
                        ("holdout", "Holdout tables (contextual GP run once under contextual_manifest.txt)")):
        if kind not in res:
            continue
        L += [f"## {title}", "",
              "| table | n | contextual GP | v3 | v3 - CGP [95% CI] (p; Holm) | RGPE | MTGP | CGP first rel | CGP walk |",
              "|---|---|---|---|---|---|---|---|---|"]
        for tb, s in res[kind]["tables"].items():
            p = s["paired"]["v3 - contextual_gp"]
            hp = f"; Holm {p['p_holm']:.3f}" if "p_holm" in p else ""
            lab = SHORT.get(tb, tb) + (" (descriptive)" if tb == "H2a" else "")
            L.append(f"| {lab} {tb if tb in SHORT else ''} | {s['n']} | {fmt(s['contextual_gp'])} | {fmt(s['refs']['v3'])} | "
                     f"{p['d']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}] ({p['p']:.3f}{hp}) | "
                     f"{s['refs']['rgpe']['mean']:.2f} | {s['refs']['mtgp']['mean']:.2f} | "
                     f"{s['contextual_gp']['first_rel']:.2f} | {s['contextual_gp']['walk']:.2f} |")
        L += ["", "Fitted context-kernel weights (median over targets): " + "; ".join(
            f"{SHORT.get(tb, tb)} " + ", ".join(f"{k} {v:.3g}" for k, v in s["theta_median"].items())
            for tb, s in res[kind]["tables"].items()), ""]
        if kind == "holdout" and res[kind].get("deviations"):
            L += ["Disclosures: " + " ".join(res[kind]["deviations"]), ""]
    if "verdict" in res:
        L += ["## Reading", ""] + [f"- {x}" for x in res["verdict"]]
    OUT_MD.write_text("\n".join(L) + "\n")


def save(res):
    OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    write_md(res)


def verdict(res: dict) -> list:
    out = []
    for kind in ("dev", "holdout"):
        if kind not in res:
            continue
        for tb, s in res[kind]["tables"].items():
            p = s["paired"]["v3 - contextual_gp"]
            sig = (f"Holm p = {p['p_holm']:.3f}" if "p_holm" in p else
                   ("CI excludes 0" if p["ci"][1] < 0 or p["ci"][0] > 0 else "CI includes 0"))
            out.append(f"{kind} {tb}: v3 - CGP = {p['d']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}] ({sig}); "
                       f"v3 faster on {p['n_fewer']}, slower on {p['n_more']}, tied on {p['n_tie']} tasks.")
    return out


# ================================================================================================ main
def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    dv = sub.add_parser("dev")
    dv.add_argument("--workers", type=int, default=8)
    dv.add_argument("--tables", nargs="+", default=None)
    fz = sub.add_parser("freeze")
    fz.add_argument("--reason", default=None)
    ho = sub.add_parser("holdout")
    ho.add_argument("--workers", type=int, default=8)
    ho.add_argument("--rerun-reason", default=None)
    sub.add_parser("report")
    a = ap.parse_args()
    warnings.simplefilter("ignore", RuntimeWarning)
    import tables as T
    res = json.loads(OUT_JSON.read_text()) if OUT_JSON.exists() else {}
    ctx = mp.get_context("fork")
    if a.cmd == "dev":
        tbs = a.tables or list(T.TABLES)
        res.setdefault("dev", {"tables": {}, "rows": {}})
        import run_loco as R
        for tb in tbs:
            t0 = time.time()
            n = len(R.table_data(tb)["cs"])
            with ctx.Pool(a.workers) as p:
                rows = p.map(job, [(tb, i, "dev") for i in range(n)], chunksize=1)
            res["dev"]["rows"][tb] = rows
            res["dev"]["tables"][tb] = summarise(tb, "dev", rows)
            s = res["dev"]["tables"][tb]
            print(f"[cgp dev] {tb}: CGP {s['contextual_gp']['mean']:.2f}  v3 {s['refs']['v3']['mean']:.2f}  "
                  f"d {s['paired']['v3 - contextual_gp']['d']:+.2f}  {time.time() - t0:.0f}s", flush=True)
        _holm(res, "dev")
        res["dev"]["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        # development rows also go to a separate file that the holdout manifest hashes
        (OUT / "contextual_dev.json").write_text(json.dumps(res["dev"], indent=1, default=str))
        res["verdict"] = verdict(res)
        save(res)
        return
    if a.cmd == "freeze":
        if MANIFEST.exists() and not a.reason:
            raise SystemExit("contextual manifest exists; re-freezing needs --reason")
        write_manifest(a.reason)
        print(MANIFEST.read_text()[:1500])
        return
    if a.cmd == "report":
        for kind in ("dev", "holdout"):
            if kind in res:
                for tb, rows in res[kind]["rows"].items():
                    res[kind]["tables"][tb] = summarise(tb, kind, rows)
        for kind in ("dev", "holdout"):
            if kind in res:
                _holm(res, kind)
        res["verdict"] = verdict(res)
        save(res)
        return
    # holdout: run once
    check_manifest()
    if "holdout" in res and not a.rerun_reason:
        raise SystemExit("contextual-GP holdout results exist: run once (a documented bug fix needs --rerun-reason)")
    import run_holdout as H
    res["holdout"] = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "manifest_sha256": sha(MANIFEST),
                      "rerun_reason": a.rerun_reason, "tables": {}, "rows": {},
                      "deviations": ["The contextual GP was implemented and run on T1-T5 after the ARC-GP holdout run; "
                                     "it is a new baseline, its own holdout run is the first and only one."]}
    for tb in H.TABLES:
        t0 = time.time()
        n = len(H.table_data(tb)["cs"])
        with ctx.Pool(a.workers) as p:
            rows = p.map(job, [(tb, i, "holdout") for i in range(n)], chunksize=1)
        res["holdout"]["rows"][tb] = rows
        res["holdout"]["tables"][tb] = summarise(tb, "holdout", rows)
        s = res["holdout"]["tables"][tb]
        print(f"[cgp holdout] {tb}: CGP {s['contextual_gp']['mean']:.2f}  v3 {s['refs']['v3']['mean']:.2f}  "
              f"d {s['paired']['v3 - contextual_gp']['d']:+.2f}  {time.time() - t0:.0f}s", flush=True)
    _holm(res)
    res["holdout"]["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    res["verdict"] = verdict(res)
    save(res)
    print("STAGE contextual-holdout-done", flush=True)


def _holm(res, kind="holdout"):
    """Holm over the family of tables: {H1, H2, H3} (holdout; H2a descriptive) or T1-T5 (development)."""
    fam = [tb for tb in (("H1", "H2", "H3") if kind == "holdout" else res[kind]["tables"]) if tb in res[kind]["tables"]]
    ps = [res[kind]["tables"][tb]["paired"]["v3 - contextual_gp"]["p"] for tb in fam]
    for tb, q in zip(fam, holm(ps)):
        res[kind]["tables"][tb]["paired"]["v3 - contextual_gp"]["p_holm"] = q


if __name__ == "__main__":
    main()
