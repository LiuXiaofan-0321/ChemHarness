"""Re-evaluate stored harness structures offline with the current chemharness.quantities (no LLM calls).

The model's outputs (attempt0 / repair structures) are kept; only the trusted-source evaluation and the exact
checks are recomputed. If the re-evaluated attempt0 no longer needs a repair, the stored repair is ignored and
its call is dropped from the compute accounting (policy: repair only on failure). The previous file is kept as
<name>.v<k>.jsonl.

Usage: python scripts/scibench_harness/reevaluate.py --model glm-4.7 --file harness_base.jsonl
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sbh import RAW, read_jsonl, write_jsonl  # noqa: E402
from run_harness import HARD, evaluate, template_of  # noqa: E402

from chemharness.quantities import Structure, autofill_constants  # noqa: E402


def reeval(a: dict, unit_pint: str, ind) -> dict:
    if not a or a.get("error") or not a.get("structure"):
        return a
    try:
        st = Structure.from_json(a["structure"])
    except ValueError as e:
        a["trusted"] = {"value": None, "failures": ["bad_json"], "messages": [str(e)]}
        a["model"] = dict(a["trusted"])
        return a
    st.target_unit = unit_pint
    st.autofilled = autofill_constants(st)
    ev = evaluate(st, ind)
    a.update(ev)
    a["autofilled"] = list(st.autofilled)
    a["template"] = template_of(st)
    a["unit_policy"] = "declared" if "requested_unit_inconsistent" in ev["trusted"]["failures"] else "requested"
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--file", default="harness_base.jsonl")
    args = ap.parse_args()
    path = RAW / args.model / args.file
    k = 0
    while (path.with_suffix(f".v{k}.jsonl")).exists():
        k += 1
    shutil.copy(path, path.with_suffix(f".v{k}.jsonl"))
    recs = read_jsonl(path)
    for r in recs:
        unit, ind = r["unit_pint"], r.get("direct_pred")
        r["attempt0"] = reeval(r.get("attempt0"), unit, ind)
        a0 = r["attempt0"] or {}
        f0 = set((a0.get("trusted") or {}).get("failures", []))
        need1 = bool(f0 & (HARD | {"magnitude"}))
        need2 = bool(f0 & (HARD | {"magnitude", "cross"}))
        r["repair1"] = reeval(r.get("repair1"), unit, ind) if need1 and r.get("repair1") else None
        r["repair2"] = reeval(r.get("repair2"), unit, ind) if need2 and r.get("repair2") else None
        r["repair_missing"] = [s for s, need in (("repair1", need1), ("repair2", need2)) if need and r.get(s) is None]
        keep = {"attempt0"} | ({"repair1"} if r["repair1"] else set()) | ({"repair2"} if r["repair2"] else set())
        r["calls"] = [c for c in r["calls"] if c["stage"] in keep]
    write_jsonl(path, recs)
    miss = sum(1 for r in recs if r["repair_missing"])
    print(f"re-evaluated {len(recs)} records -> {path} (backup .v{k}); records needing a repair that was never called: {miss}")


if __name__ == "__main__":
    main()
