#!/usr/bin/env python
"""Freeze the Materials Project ground truth for every E5 system (run once, CPU only, needs internet).

MADE's PhaseDiagramDataset queries the live MP API at every episode
(mpr.get_entries_in_chemsys(elements, additional_criteria={"thermo_types": ["GGA_GGA+U"]})).
MP changes over time, so we make exactly the same call once per system, store
the entries (composition, corrected energy, structure) as JSON, and the drivers
read these files instead. The MP database version and the overlap with MADE's
own energy snapshot (data/2025-02-01-mp-energies.csv) are recorded.

Usage:
  export MATERIALS_PROJECT_API_KEY=...   # free account at materialsproject.org
  python gpu_tasks/made/prepare_made_data.py --made-root ~/MADE --out data/made_frozen_mp
Options:
  --far-per-class 10        also freeze the 15 extra far-transfer systems
  --restrict-to-snapshot    drop entries whose material id is not in MADE's 2025-02-01 snapshot
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from gpu_tasks.made.made_common import load_systems, system_id  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--made-root", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=HERE.parents[1] / "data" / "made_frozen_mp")
    ap.add_argument("--systems", type=Path, default=HERE / "systems.json")
    ap.add_argument("--far-per-class", type=int, default=10, choices=[5, 10])
    ap.add_argument("--restrict-to-snapshot", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    key = os.environ.get("MATERIALS_PROJECT_API_KEY") or os.environ.get("MP_API_KEY")
    if not key:
        sys.exit("Set MATERIALS_PROJECT_API_KEY (free key from https://next-gen.materialsproject.org/api)")
    from mp_api.client import MPRester
    import importlib.metadata as md

    snap_ids = set()
    snap = a.made_root / "data" / "2025-02-01-mp-energies.csv"
    if snap.exists():
        with open(snap) as f:
            snap_ids = {row["material_id"] for row in csv.DictReader(f)}
    systems = load_systems(a.systems, a.far_per_class)
    todo = [els for phase in ("write", "near", "far") for _, els in systems[phase]]
    a.out.mkdir(parents=True, exist_ok=True)
    manifest = {"retrieved_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "mp_api": md.version("mp-api"),
                "thermo_types": ["GGA_GGA+U"], "restrict_to_snapshot": a.restrict_to_snapshot, "systems": {}}
    with MPRester(key) as mpr:
        try:
            manifest["mp_database_version"] = mpr.get_database_version()
        except Exception as e:  # noqa: BLE001
            manifest["mp_database_version"] = f"unknown ({e})"
        for els in todo:
            sid = system_id(els)
            path = a.out / f"{sid}.json.gz"
            if path.exists() and not a.force:
                print(f"skip {sid} (exists)")
                continue
            for attempt in range(5):
                try:
                    entries = mpr.get_entries_in_chemsys(elements=els, additional_criteria={"thermo_types": ["GGA_GGA+U"]})
                    break
                except Exception as e:  # noqa: BLE001
                    print(f"  {sid}: attempt {attempt} failed: {e}")
                    time.sleep(5 * (attempt + 1))
            else:
                print(f"FAILED {sid}")
                continue
            rows, n_in, n_out = [], 0, 0
            for e in entries:
                s = getattr(e, "structure", None)
                if s is None:
                    continue
                mid = None
                m = re.match(r"(mp-\d+|mvc-\d+)", str(getattr(e, "entry_id", "") or ""))
                if m:
                    mid = m.group(1)
                in_snap = mid in snap_ids if snap_ids else None
                n_in += bool(in_snap)
                n_out += in_snap is False
                if a.restrict_to_snapshot and in_snap is False:
                    continue
                rows.append({"entry_id": str(getattr(e, "entry_id", "")), "material_id": mid,
                             "composition": {str(k): float(v) for k, v in e.composition.items()},
                             "energy": float(e.energy), "in_2025_02_01_snapshot": in_snap,
                             "structure": s.as_dict()})
            with gzip.open(path, "wt") as f:
                json.dump({"elements": sorted(els), "entries": rows,
                           "mp_database_version": manifest["mp_database_version"]}, f)
            manifest["systems"][sid] = {"n_entries": len(rows), "n_in_snapshot": n_in, "n_not_in_snapshot": n_out}
            print(f"{sid}: {len(rows)} entries ({n_in} in 2025-02-01 snapshot, {n_out} not)")
    old = {}
    mp = a.out / "manifest.json"
    if mp.exists():
        old = json.loads(mp.read_text()).get("systems", {})
    manifest["systems"] = {**old, **manifest["systems"]}
    mp.write_text(json.dumps(manifest, indent=2))
    print(f"wrote {mp}")


if __name__ == "__main__":
    main()
