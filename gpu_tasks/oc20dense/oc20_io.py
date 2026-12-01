"""Readers for the OC20-Dense release that never execute code from the downloaded files.

* The five metadata files (oc20dense_*.pkl) are pickles. They are read with an
  allow-list unpickler: only dict/list/defaultdict/OrderedDict and numpy array
  reconstruction are permitted.
* The LMDB (data/oc20dense.lmdb) stores one pickled torch_geometric `Data`
  object per configuration. We map the torch_geometric classes to inert stub
  classes (so torch_geometric is not needed) and rebuild tensors with
  torch.load(weights_only=True). Fields used: atomic_numbers, pos, cell, tags,
  fixed, sid, natoms.
* The ASE trajectories (trajs/<system_id>/<system_id>_<config_id>.traj) are
  ASE's ULM format (JSON + raw arrays, no pickle). They can be streamed out of
  the .tar.gz without unpacking it to disk; a truncated download is handled
  (systems whose files are all complete are kept).
"""
from __future__ import annotations

import collections
import io
import pickle
import tarfile
from pathlib import Path
from typing import Iterator

import numpy as np


class _Stub:
    """Inert stand-in for torch_geometric Data / storages: just keeps the pickled state."""

    def __setstate__(self, state):
        self.__dict__.update(state if isinstance(state, dict) else {"_state": state})


class StubData(_Stub):
    pass


class StubStorage(_Stub):
    pass


def _load_from_bytes_safe(b: bytes):
    import torch

    return torch.load(io.BytesIO(b), weights_only=True)


def _allowed():
    allowed = {
        ("collections", "defaultdict"): collections.defaultdict,
        ("collections", "OrderedDict"): collections.OrderedDict,
        ("builtins", "dict"): dict, ("builtins", "list"): list, ("builtins", "tuple"): tuple,
        ("builtins", "set"): set, ("builtins", "float"): float, ("builtins", "int"): int,
        ("numpy", "dtype"): np.dtype, ("numpy", "ndarray"): np.ndarray,
        # protocol-2 object reconstruction (older PyG pickles); the class itself still goes through find_class
        ("copyreg", "_reconstructor"): __import__("copyreg")._reconstructor, ("builtins", "object"): object,
    }
    try:
        from numpy._core import multiarray as _ma  # numpy >= 2
    except ImportError:  # pragma: no cover
        from numpy.core import multiarray as _ma
    for mod in ("numpy.core.multiarray", "numpy._core.multiarray"):
        allowed[(mod, "_reconstruct")] = _ma._reconstruct
        allowed[(mod, "scalar")] = _ma.scalar
    return allowed


class SafeUnpickler(pickle.Unpickler):
    ALLOWED = None

    def find_class(self, module, name):
        if SafeUnpickler.ALLOWED is None:
            SafeUnpickler.ALLOWED = _allowed()
        if (module, name) in SafeUnpickler.ALLOWED:
            return SafeUnpickler.ALLOWED[(module, name)]
        if module.startswith("torch_geometric.data.data"):
            return StubData
        if module.startswith("torch_geometric.data.storage"):
            return StubStorage
        if (module, name) == ("torch._utils", "_rebuild_tensor_v2"):
            import torch._utils

            return torch._utils._rebuild_tensor_v2
        if (module, name) == ("torch.storage", "_load_from_bytes"):
            return _load_from_bytes_safe
        raise pickle.UnpicklingError(f"blocked global {module}.{name}")


def safe_loads(b: bytes):
    return SafeUnpickler(io.BytesIO(b)).load()


def load_pkl(path: Path):
    with open(path, "rb") as f:
        return SafeUnpickler(f).load()


def data_fields(obj) -> dict:
    """Flatten a (stub) PyG Data object into {name: numpy array or scalar}."""
    store = obj.__dict__.get("_store")
    mapping = store.__dict__.get("_mapping", {}) if store is not None else {
        k: v for k, v in obj.__dict__.items() if not k.startswith("_")}
    out = {}
    for k, v in mapping.items():
        if hasattr(v, "detach"):
            v = v.detach().cpu().numpy()
        out[k] = v
    return out


def fields_to_atoms(d: dict):
    from ase import Atoms
    from ase.constraints import FixAtoms

    z = np.asarray(d["atomic_numbers"]).astype(int).reshape(-1)
    pos = np.asarray(d["pos"], dtype=float).reshape(-1, 3)
    cell = np.asarray(d["cell"], dtype=float).reshape(3, 3)
    atoms = Atoms(numbers=z, positions=pos, cell=cell, pbc=True)
    if "tags" in d:
        atoms.set_tags(np.asarray(d["tags"]).astype(int).reshape(-1))
    if "fixed" in d:
        fixed = np.asarray(d["fixed"]).astype(bool).reshape(-1)
        if fixed.any():
            atoms.set_constraint(FixAtoms(mask=fixed))
    return atoms


def iter_lmdb(path: Path) -> Iterator[tuple[int, dict]]:
    """Yield (lmdb index, fields) for every Data object in an OC20-style LMDB file."""
    import lmdb

    env = lmdb.open(str(path), subdir=False, readonly=True, lock=False, readahead=True, meminit=False,
                    max_readers=1)
    with env.begin() as txn:
        for key, val in txn.cursor():
            try:
                k = int(key.decode("ascii"))
            except (UnicodeDecodeError, ValueError):
                continue  # e.g. the "length" key
            obj = safe_loads(val)
            if isinstance(obj, StubData) or hasattr(obj, "__dict__"):
                yield k, data_fields(obj)
    env.close()


def iter_traj_tar(tar_path: Path | None = None, fileobj=None, first_frame_only: bool = True,
                  keep_last: bool = False) -> Iterator[tuple[str, str, object, object]]:
    """Stream (system_id, config_id, initial_atoms, final_atoms|None) out of oc20_dense_trajectories.tar.gz.

    Tolerates a truncated archive (stops at the first incomplete member)."""
    from ase.io.trajectory import TrajectoryReader

    mode = "r|gz"
    tf = tarfile.open(name=str(tar_path) if tar_path else None, fileobj=fileobj, mode=mode)
    try:
        for m in tf:
            if not m.isfile() or not m.name.endswith(".traj"):
                continue
            try:
                f = tf.extractfile(m)
                data = f.read() if f is not None else None
            except (tarfile.ReadError, EOFError, OSError):
                break
            if data is None or len(data) < m.size:
                break
            parts = Path(m.name).parts
            sysid = parts[-2]
            cfg = Path(m.name).stem[len(sysid) + 1:]
            try:
                tr = TrajectoryReader(io.BytesIO(data))
                first = tr[0]
                last = tr[len(tr) - 1] if keep_last else None
                tr.close()
            except Exception:  # noqa: BLE001
                continue
            yield sysid, cfg, first, last
    except (tarfile.ReadError, EOFError, OSError, Exception):  # noqa: BLE001  truncated stream
        return
    finally:
        try:
            tf.close()
        except Exception:  # noqa: BLE001
            pass
