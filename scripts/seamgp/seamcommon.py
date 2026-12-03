"""Shared helpers of the SEAM-GP scripts: task-distance dictionaries per table (attributes, Tanimoto, fingerprint
principal coordinates shared across tables, DFT-descriptor principal coordinates), statistics, the configuration log.

Fingerprint principal coordinates (spec §2.2): leading eigenvectors of the centred Tanimoto kernel over every task of the
development tables T1-T5 (Morgan r = 2, 2048 bits; a task's bit vector = OR over its substrate components), unsupervised
and shared across tables. Phase 1 deliberately computes them on the development tasks only (the spec says "all
sequential-table tasks"; holdout tasks are projected out of sample with the frozen eigenvectors in phase 2, so no
holdout data is read before the freeze). Descriptor coordinates: the leading principal components of the per-table
standardised EDBO DFT descriptors (SUZUKI, BH only); raw descriptors (dozens per component) would exceed p_e <= 60.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts" / "mech_role", ROOT / "scripts" / "arcgp"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from chemharness import seamgp as SG  # noqa: E402

OUT = ROOT / "runs" / "results" / "seamgp"
WORK = ROOT / "runs" / "seamgp"
CONFIG_LOG = OUT / "config_log.jsonl"
PC_FILE = WORK / "fp_pcs.npz"
SHORT = {"SUZUKI": "T1", "BH": "T2", "AMIDE": "T3", "DEOXYF": "T4", "ARYL": "T5"}
D_MAX = 8


def log_config(entry: dict):
    OUT.mkdir(parents=True, exist_ok=True)
    entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), **entry}
    with open(CONFIG_LOG, "a") as f:
        f.write(json.dumps(entry, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)) + "\n")


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ fingerprints
def task_bits(cs) -> np.ndarray:
    from rdkit import Chem
    from rdkit.Chem import rdFingerprintGenerator
    gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    out = np.zeros((len(cs), 2048), bool)
    for i, c in enumerate(cs):
        for comp, (_, smi) in c.substrates.items():
            m = Chem.MolFromSmiles(smi)
            if m is None:
                continue
            out[i] |= np.array(list(gen.GetFingerprintAsNumPy(m)), bool)
    return out


def tanimoto(X: np.ndarray, Y: np.ndarray) -> np.ndarray:
    X, Y = X.astype(float), Y.astype(float)
    inter = X @ Y.T
    union = X.sum(1)[:, None] + Y.sum(1)[None] - inter
    return np.where(union > 0, inter / np.maximum(union, 1e-12), 1.0)


def fingerprint_pcs(tables=None, k: int = D_MAX) -> dict:
    """Kernel PCA of the centred Tanimoto kernel over every development task (cached in runs/seamgp/fp_pcs.npz)."""
    import tables as T
    tables = tuple(tables or T.TABLES)
    if PC_FILE.exists():
        z = np.load(PC_FILE, allow_pickle=True)
        if tuple(z["tables"]) == tables:
            return {"bits": z["bits"], "V": z["V"], "lam": z["lam"], "rowmean": z["rowmean"], "mean": float(z["mean"]),
                    "index": json.loads(str(z["index"]))}
    import run_loco as R
    bits, index = [], {}
    for tb in tables:
        cs = R.table_data(tb)["cs"]
        index[tb] = [len(bits) + i for i in range(len(cs))]
        bits += list(task_bits(cs))
    Bm = np.array(bits)
    Kt = tanimoto(Bm, Bm)
    n = len(Kt)
    rowmean = Kt.mean(0)
    mean = float(Kt.mean())
    Kc = Kt - rowmean[None] - rowmean[:, None] + mean
    lam, V = np.linalg.eigh(Kc)
    order = np.argsort(-lam)[:k]
    lam, V = lam[order], V[:, order]
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / ".gitignore").write_text("*\n")
    np.savez(PC_FILE, bits=Bm, V=V, lam=lam, rowmean=rowmean, mean=mean, tables=np.array(tables),
             index=json.dumps(index))
    return {"bits": Bm, "V": V, "lam": lam, "rowmean": rowmean, "mean": mean, "index": index}


def project_pcs(pc: dict, bits_new: np.ndarray) -> np.ndarray:
    """Out-of-sample kernel-PCA coordinates (Nystrom): u = (k - rowmean - mean(k) + mean) V / sqrt(lam)."""
    k = tanimoto(bits_new, pc["bits"])
    kc = k - pc["rowmean"][None] - k.mean(1, keepdims=True) + pc["mean"]
    return kc @ pc["V"] / np.sqrt(np.maximum(pc["lam"], 1e-12))[None]


def coords_of(pc: dict, tb: str) -> np.ndarray:
    idx = pc["index"][tb]
    return pc["V"][idx] * np.sqrt(np.maximum(pc["lam"], 0.0))[None]


# ------------------------------------------------------------------------------------------------ descriptors
def dft_coords(cs, k: int = D_MAX) -> np.ndarray | None:
    """Leading principal components of the table-standardised EDBO DFT descriptors (concatenated over components)."""
    import pandas as pd
    from rdkit import Chem
    import tables as T
    tb = cs[0].table
    if tb not in ("SUZUKI", "BH"):
        return None
    base = T.ROOT / "data" / "raw" / "edbo_desc"
    files = {"SUZUKI": {"electrophile": base / "suzuki" / "electrophile_dft.csv",
                        "nucleophile": base / "suzuki" / "nucleophile_dft.csv"},
             "BH": {"aryl_halide": base / "aryl_amination" / "aryl_halide_dft.csv"}}[tb]
    flat = lambda s: Chem.MolToSmiles(Chem.MolFromSmiles(s), isomericSmiles=False)  # noqa: E731
    blocks = []
    for comp, fp in files.items():
        df = pd.read_csv(fp)
        smi_col = [c for c in df.columns if c.endswith("_SMILES")][0]
        num = df.select_dtypes("number")
        canon = {flat(s): i for i, s in enumerate(df[smi_col])}
        idx = [canon[flat(c.substrates[comp][1])] for c in cs]
        blocks.append(num.to_numpy(float)[idx])
    X = np.concatenate(blocks, 1)
    X = X[:, X.std(0) > 1e-12]
    Z = (X - X.mean(0)) / X.std(0)
    U, s, _ = np.linalg.svd(Z, full_matrices=False)
    k = min(k, len(s))
    return U[:, :k] * s[None, :k]


# ------------------------------------------------------------------------------------------------ distances
_DIST: dict = {}


def table_distances(tb: str, pc: dict | None = None) -> SG.Distances:
    """Distance dictionary over all tasks of a development table (rows in run_loco.table_data order)."""
    if tb in _DIST:
        return _DIST[tb]
    import kernel as K
    import run_loco as R
    import tables as T
    d = R.table_data(tb)
    cs = d["cs"]
    attrs = {a: [c.attrs[a] for c in cs] for a in T.ATTRS[tb]}
    sim, _ = K.tanimoto_matrices(cs)
    pc = pc or fingerprint_pcs()
    pcs = coords_of(pc, tb)
    desc = dft_coords(cs)
    _DIST[tb] = SG.build_distances(attrs, sim, pcs, desc)
    return _DIST[tb]


def restrict(dist: SG.Distances, src: list, tgt: int | None, groups=("attr", "fp", "desc")) -> SG.Distances:
    """Restrict to the sources (+ target) with D_f = D_r = min(8, C - 2) coordinates (spec risk 2)."""
    C = len(src)
    kmax = max(1, min(D_MAX, C - 2))
    keep = [i for i, (n, c) in enumerate(zip(dist.names, dist.cls)) if c in groups and
            not ((n.startswith("pc:") or n.startswith("desc:")) and int(n.split(":")[1]) >= kmax)]
    sub = SG.Distances([dist.names[i] for i in keep], [dist.cls[i] for i in keep], dist.D[keep], [], None,
                       dict(dist.dropped))
    return sub.restrict(src, tgt)


# ------------------------------------------------------------------------------------------------ statistics
def boot(v, rng, nb: int = 4000) -> list:
    v = np.asarray(v, float)
    idx = rng.integers(0, len(v), (nb, len(v)))
    m = v[idx].mean(1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def boot_p(dd, rng, nb: int = 4000) -> float:
    dd = np.asarray(dd, float)
    if np.all(dd == 0):
        return 1.0
    idx = rng.integers(0, len(dd), (nb, len(dd)))
    m = dd[idx].mean(1)
    return float(min(1.0, 2 * min((m <= 0).mean(), (m >= 0).mean())))


def wilcoxon_p(dd) -> float:
    from scipy.stats import wilcoxon
    dd = np.asarray(dd, float)
    if np.all(dd == 0):
        return 1.0
    try:
        return float(wilcoxon(dd, zero_method="wilcox", alternative="two-sided").pvalue)
    except ValueError:
        return 1.0


def holm(ps: list) -> list:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    run, out = 0.0, [1.0] * len(ps)
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


def cluster_boot(groups: dict, rng, nb: int = 4000, stat=None) -> list:
    """Table-cluster bootstrap of the target-pooled mean: groups = table -> per-target values."""
    keys = sorted(groups)
    stat = stat or (lambda xs: float(np.mean(xs)))
    vals = []
    for _ in range(nb):
        pick = rng.integers(0, len(keys), len(keys))
        vals.append(stat(np.concatenate([np.asarray(groups[keys[i]], float) for i in pick])))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def strat_boot(groups: dict, rng, nb: int = 4000, equal: bool = True) -> list:
    """Within-table (stratified) campaign bootstrap of the table-averaged (equal) or target-pooled mean."""
    keys = sorted(groups)
    arrs = [np.asarray(groups[k], float) for k in keys]
    vals = []
    for _ in range(nb):
        ms = [a[rng.integers(0, len(a), len(a))] for a in arrs]
        vals.append(float(np.mean([m.mean() for m in ms])) if equal else float(np.concatenate(ms).mean()))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]
