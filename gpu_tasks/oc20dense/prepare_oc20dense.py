#!/usr/bin/env python
"""Download and index OC20-Dense (AdsorbML; CC-BY-4.0) for the pool-mode task.

Official files (https://facebookresearch.github.io/fairchem/oc20dense/):
  oc20_dense_mappings.tar.gz   5 MB   oc20dense_{mapping,targets,compute,ref_energies,tags}.pkl
  oc20_dense_data.tar.gz     654 MB   data/oc20dense.lmdb (10.5 GB unpacked): 85,658 initial configurations
  oc20_dense_trajectories.tar.gz 29 GB  DFT relaxations of the 65,073 valid configurations

What is in the public release (checked 2026-12-01): 973 adsorbate+surface systems,
85,658 initial configurations (heur*/rand* placements), DFT adsorption energies
for 65,073 valid relaxations (1..286 per system, median 62). This is the
OC20-Dense *validation* split of the AdsorbML paper; the test split is not public.
The mapping has no ID/OOD subsplit label (paper: ~250 systems from each of OC20
val ID / OOD-ads / OOD-cat / OOD-both). We therefore provide:
  split_proxy     our own held-out split (default): adsorbates and catalyst
                  element-sets are hashed into halves -> ID / OOD-ads / OOD-cat /
                  OOD-both (about 25% each); no OOD adsorbate or catalyst
                  element-set ever occurs in ID.
  split_official  optional (--oc20-val-lmdb-dir + --oc20-mapping): recovered
                  from OC20's IS2RE val subsplit LMDBs (8.6 GB download), see README.

Outputs in --out:
  raw/                       downloaded archives and extracted pickles
  structures/<system>.extxyz.gz   initial structures (info: sid, config_id; arrays: tags, fixed)
  index.csv                  one row per configuration
  systems.csv                one row per system, with dft_min and split labels
  prepare_manifest.json      checksums, counts, versions

Usage:
  python gpu_tasks/oc20dense/prepare_oc20dense.py --out /data/oc20dense             # LMDB route (default)
  python gpu_tasks/oc20dense/prepare_oc20dense.py --out DIR --source trajs-file --trajs-file part.tar.gz
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

import numpy as np  # noqa: E402

from gpu_tasks.oc20dense import oc20_io  # noqa: E402

BASE = "https://dl.fbaipublicfiles.com/opencatalystproject/data/adsorbml/"
MD5 = {  # from the fairchem docs page
    "oc20dense_mapping.pkl": "3e26c3bcef01ccfc9b001931065ea6e6",
    "oc20dense_targets.pkl": "fd589b013b72e62e11a6b2a5bd1d323c",
    "oc20dense_compute.pkl": "78d25997e0aaf754df526ab37276bb89",
    "oc20dense_ref_energies.pkl": "b07c64158e4bfa5f7b9bf6263753ecc5",
    "oc20dense_tags.pkl": "1ba0bc266130f186850f5faa547b6a02",
    "oc20_dense_data.tar.gz": "0163b0e8c4df6d9c426b875a28d9178a",
    "oc20_dense_trajectories.tar.gz": "ee937e5290f8f720c914dc9a56e0281f",
}


def md5sum(path: Path, chunk=1 << 22) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def download(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  have {dest.name}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"  downloading {url}")
    if shutil.which("curl"):
        subprocess.run(["curl", "-L", "--fail", "-C", "-", "-o", str(tmp), url], check=True)
    else:
        import urllib.request

        urllib.request.urlretrieve(url, tmp)  # noqa: S310
    tmp.replace(dest)


def safe_extract(tar_path: Path, dest: Path, members_filter=None) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path) as tf:
        for m in tf.getmembers():
            p = Path(m.name)
            if p.is_absolute() or ".." in p.parts or not (m.isfile() or m.isdir()):
                continue
            if members_filter and not members_filter(m):
                continue
            tf.extract(m, dest, filter="data") if sys.version_info >= (3, 12) else tf.extract(m, dest)  # noqa: S202


def u01(s: str, salt: str) -> float:
    return int(hashlib.sha1(f"{salt}|{s}".encode()).hexdigest()[:12], 16) / float(16 ** 12)


def write_system(path: Path, frames: list) -> None:
    from ase.io import write

    with gzip.open(path, "wt") as f:
        write(f, frames, format="extxyz")


def frame(atoms, tags, sid, sysid, cfg):
    a = atoms.copy()
    fixed = np.zeros(len(a), dtype=int)
    for c in atoms.constraints:
        if c.__class__.__name__ == "FixAtoms":
            fixed[c.index] = 1
    a.set_constraint()
    a.calc = None
    a.arrays["tags_oc"] = np.asarray(tags, dtype=int)
    a.arrays["fixed"] = fixed
    # system_id is NOT stored in info: extxyz would parse "0_1190_0" back as the integer 11900.
    # Readers take the system id from the file name (structures/<system_id>.extxyz.gz).
    a.info = {"sid": int(sid), "config_id": cfg}
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--source", choices=["lmdb", "trajs", "trajs-file", "none"], default="lmdb",
                    help="where initial structures come from; 'none' = metadata only")
    ap.add_argument("--trajs-file", type=Path, help="local (possibly truncated) oc20_dense_trajectories.tar.gz")
    ap.add_argument("--keep-archives", action="store_true")
    ap.add_argument("--split-salt", default="chemharness-oc20dense-v1")
    ap.add_argument("--oc20-val-lmdb-dir", type=Path, default=None,
                    help="dir with OC20 IS2RE val_id/val_ood_ads/val_ood_cat/val_ood_both/data.lmdb (optional)")
    ap.add_argument("--oc20-mapping", type=Path, default=None, help="oc20_data_mapping.pkl (optional)")
    a = ap.parse_args()
    raw = a.out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    manifest = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "source": a.source, "md5": {}}

    print("[1/4] metadata")
    download(BASE + "oc20_dense_mappings.tar.gz", raw / "oc20_dense_mappings.tar.gz")
    safe_extract(raw / "oc20_dense_mappings.tar.gz", raw / "mappings")
    for name in ("oc20dense_mapping.pkl", "oc20dense_targets.pkl", "oc20dense_compute.pkl",
                 "oc20dense_ref_energies.pkl", "oc20dense_tags.pkl"):
        got = md5sum(raw / "mappings" / name)
        manifest["md5"][name] = {"got": got, "expected": MD5[name], "ok": got == MD5[name]}
        if got != MD5[name]:
            print(f"  WARNING md5 mismatch for {name}")
    L = lambda n: oc20_io.load_pkl(raw / "mappings" / n)  # noqa: E731
    mapping, targets, tags_by_sys = L("oc20dense_mapping.pkl"), L("oc20dense_targets.pkl"), L("oc20dense_tags.pkl")
    ref = L("oc20dense_ref_energies.pkl")
    by_sys = defaultdict(list)
    for sid, m in mapping.items():
        by_sys[m["system_id"]].append((int(sid), m))
    tgt = {s: dict(v) for s, v in targets.items()}
    print(f"  systems: {len(by_sys)} (with DFT targets: {len(tgt)}), configurations: {len(mapping)}, "
          f"valid DFT relaxations: {sum(len(v) for v in tgt.values())}")

    print("[2/4] structures")
    sdir = a.out / "structures"
    sdir.mkdir(parents=True, exist_ok=True)
    have_struct = set()
    slab_elements = {}
    if a.source == "lmdb":
        tarp = raw / "oc20_dense_data.tar.gz"
        lmdb_path = raw / "data" / "oc20dense.lmdb"
        if not lmdb_path.exists():
            download(BASE + "oc20_dense_data.tar.gz", tarp)
            got = md5sum(tarp)
            manifest["md5"]["oc20_dense_data.tar.gz"] = {"got": got, "expected": MD5["oc20_dense_data.tar.gz"]}
            print(f"  extracting (10.5 GB) ... md5 {'ok' if got == MD5['oc20_dense_data.tar.gz'] else 'MISMATCH'}")
            safe_extract(tarp, raw)
            if not a.keep_archives:
                tarp.unlink()
        import lmdb

        env = lmdb.open(str(lmdb_path), subdir=False, readonly=True, lock=False, readahead=False, meminit=False)
        with env.begin() as txn:
            for n, (sysid, items) in enumerate(sorted(by_sys.items())):
                out = sdir / f"{sysid}.extxyz.gz"
                frames = []
                for sid, m in sorted(items, key=lambda t: t[0]):
                    val = txn.get(str(sid).encode("ascii"))
                    if val is None:
                        continue
                    d = oc20_io.data_fields(oc20_io.safe_loads(val))
                    if int(np.asarray(d.get("sid", sid))) != sid:
                        print(f"  WARNING sid mismatch at key {sid}")
                    atoms = oc20_io.fields_to_atoms(d)
                    frames.append(frame(atoms, d["tags"], sid, sysid, m["config_id"]))
                if frames:
                    if not out.exists():
                        write_system(out, frames)
                    have_struct.add(sysid)
                    t = frames[0].arrays["tags_oc"]
                    slab_elements[sysid] = sorted({s for s, tg in zip(frames[0].get_chemical_symbols(), t) if tg != 2})
                if n % 50 == 0:
                    print(f"  {n}/{len(by_sys)} systems")
        env.close()
    elif a.source in ("trajs", "trajs-file"):
        tarp = a.trajs_file if a.source == "trajs-file" else raw / "oc20_dense_trajectories.tar.gz"
        if a.source == "trajs":
            download(BASE + "oc20_dense_trajectories.tar.gz", tarp)
        cfg2sid = {(m["system_id"], m["config_id"]): sid for sid, m in mapping.items()}
        cur, frames = None, []

        def flush(sysid, frames):
            n_expected = len(tgt.get(sysid, {}))
            if sysid and frames and len(frames) >= n_expected:  # only complete systems
                write_system(sdir / f"{sysid}.extxyz.gz", frames)
                have_struct.add(sysid)
                t = frames[0].arrays["tags_oc"]
                slab_elements[sysid] = sorted({s for s, tg in zip(frames[0].get_chemical_symbols(), t) if tg != 2})

        for sysid, cfg, first, _ in oc20_io.iter_traj_tar(tarp):
            if sysid != cur:
                flush(cur, frames)
                cur, frames = sysid, []
            if cfg == "surface" or (sysid, cfg) not in cfg2sid:
                continue
            tags = np.asarray(tags_by_sys[sysid])
            if len(tags) != len(first):
                continue
            frames.append(frame(first, tags, cfg2sid[(sysid, cfg)], sysid, cfg))
        flush(cur, frames)  # a truncated last system is dropped inside flush
    print(f"  structures for {len(have_struct)} systems")

    print("[3/4] splits")
    official = {}
    if a.oc20_val_lmdb_dir and a.oc20_mapping:
        official = official_splits(a.oc20_val_lmdb_dir, a.oc20_mapping, mapping)
    rows_sys, rows_cfg = [], []
    for sysid, items in sorted(by_sys.items()):
        m0 = items[0][1]
        ads = m0["adsorbate"]
        cat_id = "-".join(slab_elements[sysid]) if sysid in slab_elements else m0["mpid"]
        ood_ads, ood_cat = u01(ads, a.split_salt) < 0.5, u01(cat_id, a.split_salt + "|cat") < 0.5
        proxy = {(False, False): "ID", (True, False): "OOD-ads", (False, True): "OOD-cat", (True, True): "OOD-both"}[
            (ood_ads, ood_cat)]
        t = tgt.get(sysid, {})
        rows_sys.append({"system_id": sysid, "adsorbate": ads, "mpid": m0["mpid"],
                         "miller": "".join(map(str, m0["miller_idx"])), "catalyst_id": cat_id,
                         "n_configs": len(items), "n_valid": len(t), "dft_min": min(t.values()) if t else "",
                         "ref_energy": ref.get(sysid, ""), "split_proxy": proxy,
                         "split_official": official.get(sysid, ""), "has_structures": int(sysid in have_struct)})
        for sid, m in sorted(items, key=lambda x: x[0]):
            e = t.get(m["config_id"])
            site = np.asarray(m["adsorption_site"]).reshape(-1)
            rows_cfg.append({"sid": sid, "system_id": sysid, "config_id": m["config_id"],
                             "kind": "heur" if m["config_id"].startswith("heur") else "rand",
                             "adsorbate": m["adsorbate"], "dft_eads": "" if e is None else e,
                             "valid": int(e is not None), "site_x": site[0] if len(site) else "",
                             "site_y": site[1] if len(site) > 1 else "", "site_z": site[2] if len(site) > 2 else ""})
    for name, rows in (("systems.csv", rows_sys), ("index.csv", rows_cfg)):
        with open(a.out / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    from collections import Counter

    manifest["counts"] = {"systems": len(rows_sys), "configs": len(rows_cfg),
                          "valid": sum(r["valid"] for r in rows_cfg), "with_structures": len(have_struct),
                          "split_proxy": dict(Counter(r["split_proxy"] for r in rows_sys)),
                          "split_official": dict(Counter(r["split_official"] for r in rows_sys))}
    print("[4/4] done:", json.dumps(manifest["counts"]))
    (a.out / "prepare_manifest.json").write_text(json.dumps(manifest, indent=2, default=str))


def official_splits(val_dir: Path, oc20_mapping_path: Path, dense_mapping: dict) -> dict:
    """Label each OC20-Dense system with the OC20 val subsplit its adsorbate and bulk come from.

    OC20 val_id uses in-domain adsorbates and bulks, val_ood_ads unseen adsorbates, val_ood_cat unseen
    bulks, val_ood_both both. So ads in val_ood_ads/val_ood_both are OOD adsorbates and bulks in
    val_ood_cat/val_ood_both are OOD bulks. NOT TESTED in this repository (needs an 8.6 GB download)."""
    import lmdb

    print("  reading OC20 mapping (208 MB pickle) ...")
    oc20 = oc20_io.load_pkl(oc20_mapping_path)
    ads_by, bulk_by = defaultdict(set), defaultdict(set)
    for sub in ("val_id", "val_ood_ads", "val_ood_cat", "val_ood_both"):
        p = val_dir / sub / "data.lmdb"
        env = lmdb.open(str(p), subdir=False, readonly=True, lock=False)
        with env.begin() as txn:
            for k, v in txn.cursor():
                if not k.decode(errors="ignore").isdigit():
                    continue
                d = oc20_io.data_fields(oc20_io.safe_loads(v))
                info = oc20.get(f"random{int(np.asarray(d['sid']))}")
                if info:
                    ads_by[sub].add(info["ads_symbols"])
                    bulk_by[sub].add(info["bulk_mpid"])
        env.close()
    ood_ads = ads_by["val_ood_ads"] | ads_by["val_ood_both"]
    ood_bulk = bulk_by["val_ood_cat"] | bulk_by["val_ood_both"]
    out = {}
    for m in dense_mapping.values():
        a_ood, b_ood = m["adsorbate"] in ood_ads, m["mpid"] in ood_bulk
        out[m["system_id"]] = {(False, False): "ID", (True, False): "OOD-ads", (False, True): "OOD-cat",
                               (True, True): "OOD-both"}[(a_ood, b_ood)]
    return out


if __name__ == "__main__":
    main()
