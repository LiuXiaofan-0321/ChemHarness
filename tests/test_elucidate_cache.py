"""The packaged elucidation loop reuses brainstorm C's cached model outputs (no new calls)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RAW = ROOT / "runs" / "raw" / "brainstorm_C" / "molquest_deepseek-flash_main.jsonl"
pytestmark = pytest.mark.skipif(not RAW.exists(), reason="brainstorm C records not available")


def test_spectra_formula_check():
    from chemharness.spectra import verify
    assert verify("CCO", "C2H6O", None, None).formula_ok
    assert not verify("CCC", "C2H6O", None, None).formula_ok


def test_loop_runs_from_cache_without_new_calls():
    sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_C"))
    import specverify as sv
    from chemharness.elucidate import VerifiedElucidator
    from chemharness.llm import LLM
    data = sv.load_molquest(ROOT / "data" / "raw" / "molquest" / "molecules_260201.json")
    rec = json.loads(open(RAW).readline())
    item = next(it for it in data if it.get("id") == rec.get("id"))
    llm = LLM()
    tag = "test_elucidate_cache"            # cache hits write nothing; a new call would be logged under this tag

    def n_tagged():
        return llm._db.execute("SELECT COUNT(*) FROM calls WHERE tag=?", (tag,)).fetchone()[0]

    n_before = n_tagged()
    out = VerifiedElucidator("deepseek-flash", n_samples=4, llm=llm, tag=tag).solve(item)
    n_after = n_tagged()
    assert out["pool"], "no cached candidates were found (cache miss)"
    assert isinstance(out["smiles"], str)
    assert n_after == n_before          # everything came from the cache
