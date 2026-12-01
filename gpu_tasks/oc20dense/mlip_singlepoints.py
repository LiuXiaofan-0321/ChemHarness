#!/usr/bin/env python
"""MLIP energies for every OC20-Dense configuration (the prior for the pool-mode task). GPU.

For each system: relax (or single-point) the clean slab once (adsorbate atoms
removed from the first configuration, same fixed atoms), then every adsorbate
configuration from its initial placement. Writes one JSON line per
configuration:
  e_total, e_slab, e_ml_ads = e_total - e_slab   (no gas-phase references: they
      are constant within a system, so rankings are unaffected; the ledger's
      hierarchy absorbs per-adsorbate offsets)
  steps, converged, fmax, anomalies (dissociated / desorbed / surface changed /
  intercalated, fairchem's criteria), seconds
and, with --mode relax, the relaxed structure to relaxed/<system>.extxyz.gz.

Models (pick with --model):
  orb-v3-conservative-inf-omat  default; open weights, Apache-2.0 (orb-models); the MADE oracle model
  orb-v3-direct-20-omat         ~2-4x faster, non-conservative forces
  mace-mp-medium                MACE-MP-0 medium (MIT code; MP-trained weights)
  uma-s-1p1                     UMA small, task oc20. Weights are GATED on Hugging Face (accept the
                                licence at huggingface.co/facebook/UMA, then `huggingface-cli login`);
                                needs `pip install fairchem-core` in a separate environment.
Note: OC20 DFT is RPBE; orb/MACE are PBE(+U)-trained. Absolute adsorption energies
therefore differ by a smooth offset; within-system ranking is what the prior uses.

Parallelism: run several shards per GPU (each process holds one model copy):
  for i in 0 1 2 3; do python mlip_singlepoints.py --data D --shard $i --num-shards 4 & done; wait
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

import numpy as np  # noqa: E402

from gpu_tasks.oc20dense.site_features import detect_anomalies  # noqa: E402


def make_calc(model: str, device: str):
    if device == "auto":
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
    if model.startswith("orb-"):
        from orb_models.forcefield import pretrained
        from orb_models.forcefield.calculator import ORBCalculator

        fn = getattr(pretrained, model.replace("-", "_"))
        return ORBCalculator(fn(device=device, compile=False), device=device)
    if model == "mace-mp-medium":
        from mace.calculators import mace_mp

        return mace_mp(model="medium", device=device, default_dtype="float32")
    if model.startswith("uma-"):
        from fairchem.core import FAIRChemCalculator, pretrained_mlip

        return FAIRChemCalculator(pretrained_mlip.get_predict_unit(model, device=device), task_name="oc20")
    raise ValueError(model)


def read_frames(path: Path):
    from ase.constraints import FixAtoms
    from ase.io import read

    with gzip.open(path, "rt") as f:
        frames = read(f, index=":", format="extxyz")
    for a in frames:
        if "fixed" in a.arrays and a.arrays["fixed"].any():
            a.set_constraint(FixAtoms(mask=a.arrays["fixed"].astype(bool)))
    return frames


def run_one(atoms, calc, mode, fmax, steps, optimizer):
    from ase.optimize import FIRE, LBFGS

    a = atoms.copy()
    a.calc = calc
    t0 = time.time()
    n, conv = 0, True
    if mode == "relax":
        if optimizer == "lbfgs":
            opt = LBFGS(a, maxstep=0.2, memory=50, damping=1.2, alpha=80.0, logfile=None)
        else:
            opt = FIRE(a, logfile=None)
        conv = bool(opt.run(fmax=fmax, steps=steps))
        n = int(opt.nsteps)
    e = float(a.get_potential_energy())
    f = a.get_forces()
    fm = float(np.sqrt((f ** 2).sum(axis=1)).max()) if len(f) else 0.0
    return a, e, n, conv, fm, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True, help="output dir of prepare_oc20dense.py")
    ap.add_argument("--model", default="orb-v3-conservative-inf-omat")
    ap.add_argument("--mode", choices=["relax", "sp"], default="relax")
    ap.add_argument("--fmax", type=float, default=0.05)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--optimizer", choices=["lbfgs", "fire"], default="lbfgs")
    ap.add_argument("--device", default="auto")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--systems", nargs="*", default=None)
    ap.add_argument("--max-configs-per-system", type=int, default=0, help="debug: cap configurations")
    ap.add_argument("--no-save-relaxed", action="store_true")
    a = ap.parse_args()

    odir = a.data / "mlip" / f"{a.model}_{a.mode}"
    (odir / "relaxed").mkdir(parents=True, exist_ok=True)
    out = odir / f"shard{a.shard:03d}of{a.num_shards:03d}.jsonl"
    done = set()
    if out.exists():
        for line in open(out):
            try:
                done.add(json.loads(line)["sid"])
            except Exception:  # noqa: BLE001
                pass
    files = sorted((a.data / "structures").glob("*.extxyz.gz"))
    if a.systems:
        files = [f for f in files if f.name.split(".")[0] in set(a.systems)]
    files = [f for i, f in enumerate(files) if i % a.num_shards == a.shard]
    calc = make_calc(a.model, a.device)
    meta = {"model": a.model, "mode": a.mode, "fmax": a.fmax, "steps": a.steps, "optimizer": a.optimizer}
    (odir / "settings.json").write_text(json.dumps(meta, indent=2))
    t_all, n_all = time.time(), 0
    with open(out, "a") as w:
        for fi, path in enumerate(files):
            frames = read_frames(path)
            if a.max_configs_per_system:
                frames = frames[: a.max_configs_per_system]
            todo = [fr for fr in frames if int(fr.info["sid"]) not in done]
            if not todo:
                continue
            sysid = path.name.split(".")[0]  # file name, see prepare_oc20dense.frame()
            tags = frames[0].arrays["tags_oc"]
            slab = frames[0][[i for i, t in enumerate(tags) if t != 2]]
            slab_relaxed, e_slab, *_ = run_one(slab, calc, a.mode, a.fmax, a.steps, a.optimizer)
            relaxed_frames = []
            for fr in todo:
                try:
                    rel, e, n, conv, fm, dt = run_one(fr, calc, a.mode, a.fmax, a.steps, a.optimizer)
                    anomalies = detect_anomalies(fr, rel, fr.arrays["tags_oc"], final_slab_atoms=slab_relaxed) \
                        if a.mode == "relax" else []
                    row = {"sid": int(fr.info["sid"]), "system_id": sysid, "config_id": fr.info["config_id"],
                           "e_total": e, "e_slab": e_slab, "e_ml_ads": e - e_slab, "steps": n, "converged": conv,
                           "fmax": fm, "anomalies": anomalies, "seconds": round(dt, 3), "natoms": len(fr)}
                    if a.mode == "relax" and not a.no_save_relaxed:
                        rel.calc = None
                        rel.info = dict(fr.info)
                        rel.arrays["tags_oc"] = fr.arrays["tags_oc"]
                        rel.arrays["fixed"] = fr.arrays["fixed"]
                        rel.set_constraint()
                        relaxed_frames.append(rel)
                except Exception as ex:  # noqa: BLE001
                    row = {"sid": int(fr.info["sid"]), "system_id": sysid, "config_id": fr.info["config_id"],
                           "error": f"{type(ex).__name__}: {ex}"}
                w.write(json.dumps(row) + "\n")
                w.flush()
                n_all += 1
            if relaxed_frames:
                from ase.io import write

                with gzip.open(odir / "relaxed" / f"{sysid}.shard{a.shard}.extxyz.gz", "at") as f:
                    write(f, relaxed_frames, format="extxyz")
            el = time.time() - t_all
            print(f"[shard {a.shard}] {fi + 1}/{len(files)} systems, {n_all} configs, {el / max(n_all, 1):.2f} s/config",
                  flush=True)
    print(f"done: {n_all} configurations in {time.time() - t_all:.0f} s -> {out}")


if __name__ == "__main__":
    main()
