"""Offline tests for the OC20-Dense package (no GPU, no download).

Run:  python -m pytest -q gpu_tasks/oc20dense/tests
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import pickle
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from gpu_tasks.oc20dense import oc20_io  # noqa: E402
from gpu_tasks.oc20dense import run_pool_stream as RPS  # noqa: E402
from gpu_tasks.oc20dense import site_features as SF  # noqa: E402


# ---------------------------------------------------------------- safe unpickling
class _Evil:
    def __reduce__(self):
        return (os.system, ("echo pwned",))


def test_safe_unpickler_blocks_code():
    with pytest.raises(pickle.UnpicklingError):
        oc20_io.safe_loads(pickle.dumps(_Evil()))


def test_safe_unpickler_reads_plain_and_numpy():
    import numpy as np
    from collections import defaultdict

    d = defaultdict(list)
    d["0_1_2"].append(("rand1", -0.5))
    obj = {"a": np.arange(4), "t": d}
    back = oc20_io.safe_loads(pickle.dumps(obj))
    assert back["t"]["0_1_2"][0] == ("rand1", -0.5)
    assert back["a"].tolist() == [0, 1, 2, 3]


# ---------------------------------------------------------------- chemistry helpers
def test_adsorbate_parsing():
    assert SF.parse_adsorbate("*CH2*O")[1] == ["C", "O"]
    assert SF.adsorbate_class("*CH2*O") == "C1"
    assert SF.adsorbate_class("*CH*CH") == "C2"
    assert SF.adsorbate_class("*ONOH") == "N"
    assert SF.adsorbate_class("*OH") == "O/H"
    assert SF.adsorbate_class("*H") == "H"


def test_site_descriptor_on_fcc111():
    from ase.build import add_adsorbate, fcc111

    slab = fcc111("Pt", size=(3, 3, 3), vacuum=8.0)
    tags = [1 if t == 1 else 0 for t in slab.get_tags()]  # ASE layer tags: 1 = top layer -> OC20 tag 1 (surface)
    for site, expect in (("ontop", "top"), ("bridge", "bridge"), ("fcc", "hollow3")):
        s = slab.copy()
        add_adsorbate(s, "O", 1.9 if site == "ontop" else 1.2, site)
        d = SF.site_descriptor(s, tags + [2], "*O")
        assert d["site"] == expect, (site, d)
        assert d["binding_el"] == "O" and d["site_family"] == "noble_tm"
    f = SF.features("*O", d, "heur3")
    assert f["keys"][0] == "all" and f["cat"]["placement"] == "heur"


def test_anomaly_desorbed():
    from ase.build import add_adsorbate, fcc111

    slab = fcc111("Cu", size=(2, 2, 3), vacuum=8.0)
    tags = [1 if t == 1 else 0 for t in slab.get_tags()] + [2, 2]
    init = slab.copy()
    add_adsorbate(init, "O", 1.2, "fcc")
    add_adsorbate(init, "H", 2.2, "fcc")
    final = init.copy()
    final.positions[-2:, 2] += 6.0  # adsorbate floats away
    assert "adsorbate_desorbed" in SF.detect_anomalies(init, final, tags)
    assert SF.detect_anomalies(init, init.copy(), tags) == []


# ---------------------------------------------------------------- synthetic end-to-end
ADS = ["*O", "*OH", "*H", "*CH3", "*CO", "*COH", "*CH2*O", "*CH*CH", "*NH2", "*N*NH", "*OH2", "*CHO"]
SITES = [("top", 1), ("bridge", 2), ("hollow3", 3)]
FAMS = ["noble_tm", "magnetic_tm", "early_tm"]


def make_synthetic(root: Path, n_sys=160, n_cfg=25, seed=0):
    """Systems whose MLIP prior is wrong in a way that depends on (adsorbate class x site):
    top sites are over-bound by 0.45 eV for O/H and N adsorbates and bridge sites by 0.3 eV for C1,
    which flips the MLIP ranking relative to the true (hollow-preferring) energies."""
    rng = random.Random(seed)
    tag = "fake_relax"
    (root / "mlip" / tag).mkdir(parents=True)
    (root / "features").mkdir()
    sysrows, cfgrows, mlrows, frows = [], [], [], []
    sid = 0
    for s in range(n_sys):
        ads = rng.choice(ADS)
        cls = SF.adsorbate_class(ads)
        split = ["ID", "ID", "OOD-ads", "OOD-cat", "OOD-both"][s % 5]
        sysid = f"syn_{s}"
        offset = rng.gauss(0, 1)
        energies = {}
        for c in range(n_cfg):
            site, n = rng.choice(SITES)
            fam = rng.choice(FAMS)
            true = offset + {"top": 0.25, "bridge": 0.1, "hollow3": 0.0}[site] + rng.gauss(0, 0.2)
            bias = (-0.45 if (site == "top" and cls in ("O/H", "N")) else 0.0) + (-0.3 if (site == "bridge" and cls == "C1") else 0.0)
            e_ml = true + bias + rng.gauss(0, 0.05) + 1.7
            valid = rng.random() > 0.1
            cfg = f"{'heur' if c < 8 else 'rand'}{c}"
            cfgrows.append({"sid": sid, "system_id": sysid, "config_id": cfg, "kind": cfg[:4], "adsorbate": ads,
                            "dft_eads": true if valid else "", "valid": int(valid)})
            if valid:
                energies[cfg] = true
            mlrows.append({"sid": sid, "system_id": sysid, "config_id": cfg, "e_ml_ads": e_ml, "anomalies": [],
                           "converged": True})
            desc = {"binding_el": SF.parse_adsorbate(ads)[1][0], "site": site, "n_site": n, "site_elements": "Pt",
                    "site_family": fam, "site_major_el": "Pt", "cn_site_mean": 9.0, "cn_site_min": 9.0,
                    "height": 1.5, "dmin_slab": 2.0, "surface_family_frac": {fam: 1.0},
                    "bulk_class": "intermetallic", "n_ads_atoms": 2}
            frows.append({"sid": sid, "basis": "initial", "adsorbate": ads, "config_id": cfg, "desc": desc})
            sid += 1
        sysrows.append({"system_id": sysid, "adsorbate": ads, "mpid": "mp-0", "miller": "111", "catalyst_id": "X",
                        "n_configs": n_cfg, "n_valid": len(energies), "dft_min": min(energies.values()),
                        "ref_energy": 0.0, "split_proxy": split, "split_official": "", "has_structures": 1})
    for name, rows in (("systems.csv", sysrows), ("index.csv", cfgrows)):
        with open(root / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    with open(root / "mlip" / tag / "shard000of001.jsonl", "w") as f:
        for r in mlrows:
            f.write(json.dumps(r) + "\n")
    with gzip.open(root / "features" / f"{tag}.jsonl.gz", "wt") as f:
        for r in frows:
            f.write(json.dumps(r) + "\n")
    return tag


def test_pool_stream_synthetic(tmp_path):
    tag = make_synthetic(tmp_path / "data")
    RPS.main(["--data", str(tmp_path / "data"), "--mlip-tag", tag, "--policies", "random", "heuristic", "mlip",
              "toy_ledger", "--ks", "1", "3", "--seeds", "0", "--out", str(tmp_path / "out"), "--run-name", "t"])
    summ = json.loads((tmp_path / "out" / "t" / "summary.json").read_text())
    sr = summ["success_rate"]
    for k in (1, 3):
        ood_ml = sum(sr[f"mlip | k={k} | {s}"]["mean"] for s in RPS.SPLITS_TEST) / 3
        ood_led = sum(sr[f"toy_ledger | k={k} | {s}"]["mean"] for s in RPS.SPLITS_TEST) / 3
        ood_rand = sum(sr[f"random | k={k} | {s}"]["mean"] for s in RPS.SPLITS_TEST) / 3
        assert ood_ml > ood_rand  # the prior carries signal
        assert ood_led > ood_ml   # the class x site residual learned on ID transfers to OOD
    rows = list(csv.DictReader(open(tmp_path / "out" / "t" / "results.csv")))
    assert {r["phase"] for r in rows} == {"write", "test"}
    dec = [json.loads(line) for line in open(tmp_path / "out" / "t" / "decisions.jsonl")]
    assert all("dft_min" not in d for d in dec)  # the hidden optimum never enters a record


def test_real_ledger_adapter_synthetic(tmp_path):
    """chemharness.ledger through gpu_tasks/common/ledger_adapter.py (skipped if it cannot be loaded)."""
    from gpu_tasks.common.policy_api import load_policy

    try:
        load_policy("ledger")
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"chemharness.ledger not loadable: {e}")
    tag = make_synthetic(tmp_path / "data")
    RPS.main(["--data", str(tmp_path / "data"), "--mlip-tag", tag, "--policies", "mlip", "ledger",
              "--ks", "1", "--seeds", "0", "--out", str(tmp_path / "out"), "--run-name", "t"])
    sr = json.loads((tmp_path / "out" / "t" / "summary.json").read_text())["success_rate"]
    ood = lambda p: sum(sr[f"{p} | k=1 | {s}"]["mean"] for s in RPS.SPLITS_TEST) / 3  # noqa: E731
    assert ood("ledger") > ood("mlip")
