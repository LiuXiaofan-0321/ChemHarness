#!/usr/bin/env python
"""Synthetic stand-in for prepare_made_data.py, for CPU dry runs without an MP API key.

Writes <out>/<system>.json.gz in the frozen format: elemental phases plus the
binary phases that are on the hull in MADE's own 2025-02-01 energy snapshot
(energies per atom from that CSV), with structures built from a matching
prototype (the real MP structures are not in the snapshot). Good enough to
exercise environment construction, the oracle, the LLM loop and logging; NOT a
substitute for the real ground truth.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from pymatgen.core import Composition  # noqa: E402

from gpu_tasks.made import prototypes as P  # noqa: E402

ELEMENTAL = {"fcc": "A1_fcc", "bcc": "A2_bcc", "hcp": "A3_hcp"}
BY_ANON = {"AB": "B2_CsCl", "AB3": "L1_2_Cu3Au", "AB2": "C15_MgCu2", "AB5": "D2_d_CaCu5"}
SG2PROTO = {"Fm-3m": "A1_fcc", "Im-3m": "A2_bcc", "P6_3/mmc": "A3_hcp"}


def _single_element(formula: str) -> str:
    try:
        els = Composition(formula).elements
    except Exception:  # noqa: BLE001
        return ""
    return str(els[0]) if len(els) == 1 else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--made-root", type=Path, required=True)
    ap.add_argument("--systems", nargs="+", default=["Al-Li-V"])
    ap.add_argument("--out", type=Path, default=HERE / "dryrun_data")
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.made_root / "data" / "2025-02-01-mp-energies.csv")))
    a.out.mkdir(parents=True, exist_ok=True)
    for sid in a.systems:
        els = sid.split("-")
        entries = []
        for el in els:  # ground-state elemental entry from the snapshot
            cands = [r for r in rows if r["formula"] == el or _single_element(r["formula"]) == el]
            best = min(cands, key=lambda r: float(r["energy_per_atom"]))
            proto = SG2PROTO.get(best["spacegroup_symbol"], "A2_bcc")
            b = P.build_builtin(P.BY_ID[proto], {"A": el})
            s = b.structure
            entries.append({"entry_id": best["material_id"] + "-synthetic", "material_id": best["material_id"],
                            "composition": {el: float(len(s))}, "energy": float(best["energy_per_atom"]) * len(s),
                            "structure": s.as_dict()})
        for x, y in itertools.combinations(els, 2):  # on-hull binaries with a simple matching prototype
            for r in rows:
                try:
                    comp = Composition(r["formula"])
                except Exception:  # noqa: BLE001
                    continue
                if {str(e) for e in comp.elements} != {x, y} or float(r["energy_above_hull"]) > 1e-6:
                    continue
                anon = comp.anonymized_formula
                if anon not in BY_ANON:
                    continue
                proto = P.BY_ID[BY_ANON[anon]]
                minor, major = sorted(comp.elements, key=lambda e: comp[e])
                deco = {"A": str(minor), "B": str(major)} if anon != "AB3" else {"A": str(major), "B": str(minor)}
                if anon == "AB2":
                    deco = {"A": str(minor), "B": str(major)}
                if anon == "AB5":
                    deco = {"A": str(minor), "B": str(major)}
                b = P.build_builtin(proto, deco)
                if b.structure is None or b.structure.composition.reduced_formula != comp.reduced_formula:
                    continue
                s = b.structure
                entries.append({"entry_id": r["material_id"] + "-synthetic", "material_id": r["material_id"],
                                "composition": {str(k): float(v) for k, v in s.composition.items()},
                                "energy": float(r["energy_per_atom"]) * len(s), "structure": s.as_dict()})
        path = a.out / f"{'-'.join(sorted(els))}.json.gz"
        with gzip.open(path, "wt") as f:
            json.dump({"elements": sorted(els), "entries": entries, "synthetic": True,
                       "note": "dry-run stand-in built from MADE's 2025-02-01 snapshot energies; not real MP data"}, f)
        print(f"{path}: {len(entries)} entries ({[e['material_id'] for e in entries]})")


if __name__ == "__main__":
    main()
