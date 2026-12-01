"""E1 (K0 gate) evaluation of the Δ-Ledger on the Ahneman/Doyle Buchwald-Hartwig HTE table.

Campaign = one aryl halide; candidates = its measured (ligand, base, additive) combinations;
relative utility y = yield / campaign max. Prior p = prior_relative(mean of the LLM's three axis
scores). The ledger (chemharness.ledger.Ledger, scopes global -> halogen / ring -> arene) learns
the residual e = y - p from WRITE campaigns and is then frozen and applied to TEST campaigns.

Splits (paired: every method answers the same held-out campaigns)
  far      hold out arenes: write on 3 arenes (9 campaigns), test on the other 2 (6) -- all 10 rotations
  near     hold out a halogen: write on 2 halogens (10 campaigns), test on the third (5) -- 3 rotations
  loco     (supplementary) leave one campaign out: both its arene and halogen are seen
  addcold  (supplementary) near split x 5 additive folds; the held-out additives are also absent from
           the write campaigns, so only descriptors (not identities) can carry information to them

Measurements
  rho      out-of-sample R^2 of the within-campaign-centred residual (pooled SSE/SST over held-out
           campaigns; each campaign averaged over the rotations that hold it out)
  decision top-1 relative utility, top-1 >= 0.95, top-5 coverage (best of top 5, and best >= 0.95),
           for the prior alone (kappa = 0) and ledger-corrected p + kappa*ê (kappa = 0.5, 1);
           ties broken uniformly at random (64 shared permutations)
  floor    the same ledger trained with a constant prior (features only, no LLM)
  search   budget of 20 sequential picks per held-out campaign: random, prior order, prior +
           campaign-level ledger, prior + frozen write ledger, prior + write ledger + campaign ledger

Usage: python -I scripts/e1_hte/evaluate.py [--workers 6]
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))
from chemharness.ledger import Ledger, prior_relative  # noqa: E402
import data as D  # noqa: E402

RES = D.ROOT / "runs" / "results" / "e1"
PRIOR_DIR = RES / "priors"
MODELS = ["deepseek-flash", "deepseek-v4-pro", "glm-4.7-flash", "glm-4.5-flash"]
VARIANTS = ["named", "masked"]
SCOPES = ("global", "halogen", "ring", "arene")
LAMBDAS = {"global": 1.0, "halogen": 4.0, "ring": 4.0, "arene": 8.0}
KAPPAS = (0.5, 1.0)
FSETS = ["chem", "chem_noid", "identity", "text"]
PRIMARY_FS = "chem"
N_PERM = 64
N_BOOT = 4000
BUDGET = 20
ALPHA_CAMPAIGN = 10.0
HIT = 0.95

# ---------------------------------------------------------------- shared state (inherited by workers)
CS = D.campaigns()
CBYID = {c.id: c for c in CS}
ADD_NAMES = sorted(D.ADDITIVES.values())
_rng = np.random.default_rng(0)
_perm = list(ADD_NAMES)
_rng.shuffle(_perm)
ADD_FOLD = {a: i % 5 for i, a in enumerate(_perm)}


class Item:
    """Lightweight question object for the Ledger: one campaign."""

    def __init__(self, c: D.Campaign):
        self.id, self.n, self.c = c.id, c.n, c


ITEMS = {c.id: Item(c) for c in CS}
_FCACHE: dict = {}


def feature_fn_for(fs: str):
    f = D.FEATURE_SETS[fs]
    cache = _FCACHE.setdefault(fs, {})

    def ff(item, j):
        k = item.c.cands[j]
        v = cache.get(k)
        if v is None:
            v = cache[k] = f(k)
        return v
    return ff


def context_fn(item):
    return D.context(item.c)


def load_priors() -> tuple[dict, dict]:
    """prior key -> {campaign id -> relative prior p}; and raw axis scores."""
    P, raw = {}, {}
    for m in MODELS:
        for v in VARIANTS:
            fp = PRIOR_DIR / f"{m}__{v}.json"
            if not fp.exists():
                continue
            r = json.loads(fp.read_text())
            if r.get("n_parsed", 0) < len(CS):
                print(f"skipping prior {m}|{v}: only {r.get('n_parsed')} campaigns parsed", flush=True)
                continue
            key = f"{m}|{v}"
            P[key], raw[key] = {}, {}
            for c in CS:
                sc = r["campaigns"][c.id]["scores"]
                raw[key][c.id] = sc
                if sc is None:
                    P[key][c.id] = prior_relative(None, c.n)
                    continue
                s = [(sc["ligands"][l] + sc["bases"][b] + sc["additives"][a]) / 3.0 for l, b, a in c.cands]
                P[key][c.id] = prior_relative(s, c.n)
    P["const|floor"] = {c.id: prior_relative(None, c.n) for c in CS}
    return P, raw


PRIORS, RAW_SCORES = load_priors()


# ---------------------------------------------------------------- splits
def make_splits() -> list[dict]:
    S = []
    for w in itertools.combinations(D.ARENES, 3):
        S.append(dict(kind="far", name="arene:" + "+".join(w), write=[c.id for c in CS if c.arene in w],
                      test=[c.id for c in CS if c.arene not in w]))
    for h in D.HALOGENS:
        S.append(dict(kind="near", name=f"halogen:{h}", write=[c.id for c in CS if c.halogen != h],
                      test=[c.id for c in CS if c.halogen == h]))
    for c in CS:
        S.append(dict(kind="loco", name=f"loco:{c.id}", write=[x.id for x in CS if x.id != c.id], test=[c.id]))
    for h in D.HALOGENS:
        for f in range(5):
            S.append(dict(kind="addcold", name=f"addcold:{h}:{f}", fold=f,
                          write=[c.id for c in CS if c.halogen != h], test=[c.id for c in CS if c.halogen == h]))
    # low-data learning curve: write on k random campaigns, test on all others (10 draws per k)
    rng = np.random.default_rng(7)
    for k in LOW_K:
        for d in range(10):
            w = sorted(rng.choice([c.id for c in CS], k, replace=False).tolist())
            S.append(dict(kind=f"low{k}", name=f"low{k}:{d}", write=w, test=[c.id for c in CS if c.id not in w]))
    return S


LOW_K = (1, 2, 3, 6)
SPLITS = make_splits()


def rows_of(cid: str, split: dict, role: str) -> np.ndarray:
    c = CBYID[cid]
    if split["kind"] != "addcold":
        return np.arange(c.n)
    held = np.array([ADD_FOLD[a] == split["fold"] for _, _, a in c.cands])
    return np.where(held)[0] if role == "test" else np.where(~held)[0]


# ---------------------------------------------------------------- one ledger fit
def run_task(args):
    si, pkey, fs = args
    sp = SPLITS[si]
    P = PRIORS[pkey]
    led = Ledger(feature_fn=feature_fn_for(fs), context_fn=context_fn, scopes=SCOPES, lambdas=dict(LAMBDAS))
    for cid in sp["write"]:
        it = ITEMS[cid]
        rows = rows_of(cid, sp, "write")
        if sp["kind"] == "addcold":
            # CV groups = additives, so the ridge strength is chosen for transfer to unseen additives
            by_add = defaultdict(list)
            for j in rows:
                by_add[it.c.cands[j][2]].append(int(j))
            for a, js in by_add.items():
                led.add(it, js, it.c.rel, P[cid], group=a)
        else:
            led.add(it, list(rows), it.c.rel, P[cid], group=cid)
    led.fit()
    preds = {cid: led.predict_residual(ITEMS[cid], ITEMS[cid].n, P[cid]).tolist() for cid in sp["test"]}
    eff = led.top_effects(25) if (fs == PRIMARY_FS and sp["kind"] == "near") else []
    return si, pkey, fs, preds, led.alpha_, len(led.obs), eff


# ---------------------------------------------------------------- metrics
def r2_parts(y, p, eh, rows):
    e = (y - p)[rows]
    f = np.asarray(eh)[rows]
    e = e - e.mean()
    f = f - f.mean()
    return float(np.sum((e - f) ** 2)), float(np.sum(e ** 2))


def perms_for(cid: str, n: int) -> np.ndarray:
    rng = np.random.default_rng(D._hash(cid, 2 ** 31))
    return np.stack([rng.permutation(n) for _ in range(N_PERM)])


PERMS = {c.id: perms_for(c.id, c.n) for c in CS}


def decision(score, y, rows, perms) -> dict:
    """Top-1 / top-5 metrics with uniform random tie-breaking (shared permutations)."""
    score = np.asarray(score)[rows]
    y = y[rows]
    t1, h1, t5, h5 = [], [], [], []
    for pm in perms:
        # random secondary key: position in permutation
        sec = np.empty(len(rows))
        sec[pm] = np.arange(len(rows))
        order = np.lexsort((sec, -np.round(score, 12)))
        t1.append(y[order[0]])
        h1.append(float(y[order[0]] >= HIT))
        m5 = y[order[:5]].max()
        t5.append(m5)
        h5.append(float(m5 >= HIT))
    return {"top1": float(np.mean(t1)), "hit95": float(np.mean(h1)), "top5": float(np.mean(t5)),
            "top5_hit95": float(np.mean(h5))}


def boot_mean(vals: dict[str, float], seed=0):
    keys = sorted(vals)
    v = np.array([vals[k] for k in keys])
    if len(v) == 0:
        return {"mean": float("nan"), "lo": float("nan"), "hi": float("nan"), "n": 0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(v), (N_BOOT, len(v)))
    bs = v[idx].mean(axis=1)
    return {"mean": float(v.mean()), "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)),
            "n": len(v)}


def boot_ratio(sse: dict, sst: dict, seed=0):
    keys = sorted(sse)
    a = np.array([sse[k] for k in keys])
    b = np.array([sst[k] for k in keys])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), (N_BOOT, len(a)))
    bs = 1 - a[idx].sum(1) / b[idx].sum(1)
    return {"r2": float(1 - a.sum() / b.sum()), "lo": float(np.percentile(bs, 2.5)),
            "hi": float(np.percentile(bs, 97.5)), "n": len(a),
            "median_campaign_r2": float(np.median(1 - a / b))}


# ---------------------------------------------------------------- budgeted search
def dense_feats(cid: str, fs: str = PRIMARY_FS) -> np.ndarray:
    c = CBYID[cid]
    ff = feature_fn_for(fs)
    rows = [ff(ITEMS[cid], j) for j in range(c.n)]
    vocab = sorted({k for r in rows for k in r})
    ix = {k: i for i, k in enumerate(vocab)}
    X = np.zeros((c.n, len(vocab)))
    for i, r in enumerate(rows):
        for k, v in r.items():
            X[i, ix[k]] = v
    return X


DENSE = {}


def campaign_ridge_pred(Phi, p_eff, y, picked, alpha):
    """Campaign-level ledger: identical to Ledger(scopes=('global',), center=True).fit(alpha) on the
    picked observations with prior p_eff; returns the predicted residual for all candidates."""
    X = np.hstack([Phi, p_eff[:, None], np.ones((len(p_eff), 1))])
    Xo = X[picked]
    eo = (y - p_eff)[picked]
    Xc = Xo - Xo.mean(0)
    ec = eo - eo.mean()
    # dual ridge (n_obs << n_features)
    K = Xc @ Xc.T
    a = np.linalg.solve(K + alpha * np.eye(len(picked)), ec)
    w = Xc.T @ a
    return X @ w


def search(y, p_eff, Phi, adaptive: bool, seed: int, budget=BUDGET, alpha=ALPHA_CAMPAIGN):
    rng = np.random.default_rng(seed)
    jit = rng.random(len(y)) * 1e-9
    avail = np.ones(len(y), bool)
    picked = []
    for t in range(budget):
        sc = p_eff.copy()
        if adaptive and len(picked) >= 2:
            sc = p_eff + campaign_ridge_pred(Phi, p_eff, y, picked, alpha)
        sc = np.round(sc, 12) + jit
        sc[~avail] = -np.inf
        j = int(np.argmax(sc))
        picked.append(j)
        avail[j] = False
    tr = y[picked]
    best = np.maximum.accumulate(tr)
    hit = np.where(tr >= HIT)[0]
    return {"steps": int(hit[0] + 1) if len(hit) else budget + 1, "reached": int(len(hit) > 0),
            "best1": float(best[0]), "best5": float(best[4]), "best10": float(best[9]), "best20": float(best[-1])}


def verify_campaign_ridge():
    """Check that the numpy campaign-level ledger equals chemharness Ledger on a random case."""
    c = CS[4]
    it = ITEMS[c.id]
    rng = np.random.default_rng(1)
    p = PRIORS["const|floor"][c.id] * 0 + rng.random(c.n)
    picked = list(rng.choice(c.n, 12, replace=False))
    led = Ledger(feature_fn=feature_fn_for(PRIMARY_FS), context_fn=context_fn, scopes=("global",),
                 lambdas={"global": 1.0}, min_obs=2)
    led.add(it, picked, c.rel, p, group=c.id)
    led.fit(base_alpha=ALPHA_CAMPAIGN, cv=False)
    a = led.predict_residual(it, c.n, p)
    b = campaign_ridge_pred(DENSE[c.id], p, c.rel, picked, ALPHA_CAMPAIGN)
    return float(np.max(np.abs(a - b)))


def search_task(args):
    si, cid, pkey, ehat = args
    c = CBYID[cid]
    y = c.rel
    p = PRIORS[pkey][cid]
    eh = np.asarray(ehat)
    Phi = DENSE[cid]
    out = defaultdict(list)
    for s in range(20):
        rng = np.random.default_rng(1000 + s)
        order = rng.permutation(c.n)
        tr = y[order[:BUDGET]]
        hit = np.where(tr >= HIT)[0]
        best = np.maximum.accumulate(tr)
        out["random"].append({"steps": int(hit[0] + 1) if len(hit) else BUDGET + 1, "reached": int(len(hit) > 0),
                              "best1": float(best[0]), "best5": float(best[4]), "best10": float(best[9]),
                              "best20": float(best[-1])})
        out["prior_static"].append(search(y, p, Phi, False, s))
    for s in range(5):
        out["prior+campaign"].append(search(y, p, Phi, True, s))
        out["prior+write_static"].append(search(y, p + eh, Phi, False, s))
        out["prior+write+campaign"].append(search(y, p + eh, Phi, True, s))
    agg = {m: {k: float(np.mean([r[k] for r in v])) for k in v[0]} for m, v in out.items()}
    return si, cid, pkey, agg


# ---------------------------------------------------------------- prior diagnostics
def prior_diagnostics() -> dict:
    out = {}
    for key, P in PRIORS.items():
        if key.startswith("const"):
            continue
        sp, sp_add, top1 = {}, {}, {}
        for c in CS:
            p = P[c.id]
            sp[c.id] = float(spearmanr(p, c.rel).statistic)
            sc = RAW_SCORES[key][c.id]
            if sc:
                adds = sorted(D.ADDITIVES.values())
                obs = [np.mean([y for (l, b, a), y in zip(c.cands, c.yields) if a == ad]) for ad in adds]
                sp_add[c.id] = float(spearmanr([sc["additives"][a] for a in adds], obs).statistic)
            top1[c.id] = decision(p, c.rel, np.arange(c.n), PERMS[c.id])["top1"]
        out[key] = {"spearman_candidates": boot_mean(sp), "spearman_additives": boot_mean(sp_add),
                    "prior_top1": boot_mean(top1), "per_campaign_spearman": sp}
    # named vs masked agreement, and cross-model shared residuals
    agree = {}
    for m in MODELS:
        a, b = f"{m}|named", f"{m}|masked"
        if a in PRIORS and b in PRIORS:
            agree[m] = float(np.mean([spearmanr(PRIORS[a][c.id], PRIORS[b][c.id]).statistic for c in CS]))
    shared, prior_corr = {}, {}
    for v in VARIANTS:
        keys = [f"{m}|{v}" for m in MODELS if f"{m}|{v}" in PRIORS]
        for a, b in itertools.combinations(keys, 2):
            rs = []
            for c in CS:
                ea = c.rel - PRIORS[a][c.id]
                eb = c.rel - PRIORS[b][c.id]
                rs.append(np.corrcoef(ea - ea.mean(), eb - eb.mean())[0, 1])
            shared[f"{a} vs {b}"] = float(np.mean(rs))
            prior_corr[f"{a} vs {b}"] = float(np.mean([np.corrcoef(PRIORS[a][c.id], PRIORS[b][c.id])[0, 1] for c in CS]))
    # share of within-campaign variance of the relative yield that the prior's residual retains
    resid_share = {k: float(np.mean([np.var(c.rel - P[c.id]) / np.var(c.rel) for c in CS]))
                   for k, P in PRIORS.items() if not k.startswith("const")}
    return {"per_prior": out, "named_vs_masked_spearman": agree, "residual_corr_between_models": shared,
            "prior_corr_between_models": prior_corr, "residual_var_over_yield_var": resid_share}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    t0 = time.time()
    pkeys = list(PRIORS)
    print("priors:", pkeys, flush=True)
    for c in CS:
        DENSE[c.id] = dense_feats(c.id)
    dev = verify_campaign_ridge()
    print(f"campaign ridge vs chemharness Ledger max |diff| = {dev:.2e}", flush=True)
    assert dev < 1e-3  # sklearn's sparse ridge solver inside Ledger is iterative (tol 1e-4)

    tasks = []
    for si, sp in enumerate(SPLITS):
        fsets = FSETS if sp["kind"] in ("far", "near", "addcold") else \
            [PRIMARY_FS, "identity"] if sp["kind"] == "loco" else [PRIMARY_FS]
        for pk in pkeys:
            for fs in fsets:
                tasks.append((si, pk, fs))
    print(f"{len(tasks)} ledger fits", flush=True)
    import multiprocessing as mp
    fits = {}
    with mp.get_context("fork").Pool(args.workers) as pool:
        for k, r in enumerate(pool.imap_unordered(run_task, tasks, chunksize=4)):
            si, pk, fs, preds, alpha, nobs, eff = r
            fits[(si, pk, fs)] = (preds, alpha, nobs, eff)
            if (k + 1) % 100 == 0:
                print(f"  {k+1}/{len(tasks)} fits ({time.time()-t0:.0f}s)", flush=True)

    # ---- rho and decisions per (kind, prior, fs)
    results = {"rho": {}, "decision": {}, "alphas": {}, "top_effects": {}}
    per_campaign = {}
    for kind in ("far", "near", "loco", "addcold") + tuple(f"low{k}" for k in LOW_K):
        sis = [i for i, s in enumerate(SPLITS) if s["kind"] == kind]
        for pk in pkeys:
            for fs in FSETS:
                if (sis[0], pk, fs) not in fits:
                    continue
                sse, sst, cnt = defaultdict(float), defaultdict(float), defaultdict(int)
                dec = defaultdict(lambda: defaultdict(list))
                alphas = []
                for si in sis:
                    preds, alpha, nobs, eff = fits[(si, pk, fs)]
                    alphas.append(alpha)
                    if eff and pk.endswith("named") and kind == "near":
                        results["top_effects"][f"{pk}|{SPLITS[si]['name']}"] = eff
                    for cid, eh in preds.items():
                        c = CBYID[cid]
                        rows = rows_of(cid, SPLITS[si], "test")
                        p = PRIORS[pk][cid]
                        a, b = r2_parts(c.rel, p, eh, rows)
                        sse[cid] += a
                        sst[cid] += b
                        cnt[cid] += 1
                        perms = PERMS[cid] if len(rows) == c.n else \
                            np.stack([np.random.default_rng(q).permutation(len(rows)) for q in range(N_PERM)])
                        eh = np.asarray(eh)
                        dec["prior"][cid].append(decision(p, c.rel, rows, perms))
                        for kp in KAPPAS:
                            dec[f"ledger_k{kp}"][cid].append(decision(p + kp * eh, c.rel, rows, perms))
                key = f"{kind}|{pk}|{fs}"
                sse_m = {k: sse[k] / cnt[k] for k in sse}
                sst_m = {k: sst[k] / cnt[k] for k in sst}
                results["rho"][key] = boot_ratio(sse_m, sst_m)
                results["alphas"][key] = alphas
                D_ = {}
                for meth, byc in dec.items():
                    pcm = {cid: {m: float(np.mean([r[m] for r in lst])) for m in lst[0]} for cid, lst in byc.items()}
                    D_[meth] = {m: boot_mean({cid: v[m] for cid, v in pcm.items()}) for m in
                                ("top1", "hit95", "top5", "top5_hit95")}
                    per_campaign[f"{key}|{meth}"] = pcm
                # paired differences vs the prior
                for meth in [f"ledger_k{kp}" for kp in KAPPAS]:
                    for m in ("top1", "hit95", "top5", "top5_hit95"):
                        diff = {cid: per_campaign[f"{key}|{meth}"][cid][m] - per_campaign[f"{key}|prior"][cid][m]
                                for cid in per_campaign[f"{key}|prior"]}
                        D_[meth][f"d_{m}"] = boot_mean(diff)
                results["decision"][key] = D_
                per_campaign[f"{key}|sse_sst"] = {k: (sse_m[k], sst_m[k]) for k in sse_m}
    print(f"metrics done ({time.time()-t0:.0f}s)", flush=True)

    # ---- budgeted search (far + near, primary features, write correction kappa = 1)
    stasks = []
    for si, sp in enumerate(SPLITS):
        if sp["kind"] not in ("far", "near"):
            continue
        for pk in pkeys:
            preds = fits[(si, pk, PRIMARY_FS)][0]
            for cid in sp["test"]:
                stasks.append((si, cid, pk, preds[cid]))
    print(f"{len(stasks)} search runs", flush=True)
    sres = defaultdict(lambda: defaultdict(dict))
    with mp.get_context("fork").Pool(args.workers) as pool:
        for si, cid, pk, agg in pool.imap_unordered(search_task, stasks, chunksize=4):
            kind = SPLITS[si]["kind"]
            for meth, v in agg.items():
                sres[(kind, pk, meth)].setdefault(cid, []).append(v)
    results["search"] = {}
    for (kind, pk, meth), byc in sres.items():
        pcm = {cid: {k: float(np.mean([r[k] for r in lst])) for k in lst[0]} for cid, lst in byc.items()}
        results["search"][f"{kind}|{pk}|{meth}"] = {k: boot_mean({cid: v[k] for cid, v in pcm.items()})
                                                    for k in ("steps", "reached", "best1", "best5", "best10", "best20")}
        per_campaign[f"search|{kind}|{pk}|{meth}"] = pcm
    print(f"search done ({time.time()-t0:.0f}s)", flush=True)

    results["prior_diagnostics"] = prior_diagnostics()
    results["meta"] = {
        "source_url": D.SOURCE_URL.read_text().strip(), "rows": int(sum(c.n for c in CS)), "campaigns": len(CS),
        "scopes": SCOPES, "lambdas": LAMBDAS, "kappas": KAPPAS, "feature_sets": FSETS, "primary_fs": PRIMARY_FS,
        "alpha_campaign": ALPHA_CAMPAIGN, "budget": BUDGET, "n_perm": N_PERM, "n_boot": N_BOOT,
        "additive_folds": ADD_FOLD, "campaign_ridge_check": dev, "low_k": LOW_K,
        "splits": [{k: v for k, v in sp.items()} for sp in SPLITS],
        "campaign_stats": {c.id: {"halogen": c.halogen, "arene": c.arene, "n": c.n, "max_yield": float(c.yields.max()),
                                  "n_ge_95": int((c.rel >= HIT).sum()), "mean_rel": float(c.rel.mean())} for c in CS},
        "runtime_s": time.time() - t0,
    }
    (RES / "e1_results.json").write_text(json.dumps(results, indent=1))
    (RES / "e1_per_campaign.json").write_text(json.dumps(per_campaign))
    print(f"wrote {RES/'e1_results.json'} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
