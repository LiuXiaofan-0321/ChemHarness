"""The packaged decoder must reproduce Brainstorm A's published numbers from cached model outputs.

DeepSeek-V4.1-Flash, RxnOptBench v0.2.6 precedent subsets (runs/results/brainstorm_A/REPORT.md):
  single_ref (850): rule 0.631, DSD 0.640, margin-gated DSD 0.649
  all_ref    (310): design centre 0.423, DSD 0.426
Skipped when the benchmark data or the cached model outputs are not on this machine.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_A"))

PRIOR_FILE = ROOT / "runs" / "brainstorm_A" / "prior_refctl__deepseek-flash.jsonl"
pytestmark = pytest.mark.skipif(not PRIOR_FILE.exists(), reason="cached priors not available")


@pytest.fixture(scope="module")
def scored():
    from chemharness import rxnopt
    from chemharness.decode import DesignStructuredDecoder, DSDConfig
    from chemharness.design import DesignCompiler
    from chemharness.ledger import prior_relative
    import common as A                      # brainstorm A: cache-only client and reply parser
    from s4_refs_structured import load_refctl_prior

    pr = load_refctl_prior("deepseek-flash")
    cl = A.Client()
    comp = DesignCompiler()
    decs = {"rule": DesignStructuredDecoder(DSDConfig(margin=0.0, rule_only=True)),
            "dsd": DesignStructuredDecoder(DSDConfig(margin=0.0)),
            "dsd_m5": DesignStructuredDecoder(DSDConfig(margin=5.0))}
    acc = {s: {k: [] for k in decs} for s in ("single_ref", "all_ref")}
    for it in rxnopt.load(("single_ref", "all_ref")):
        ys = pr.get(it.id)
        if ys is None:
            continue
        p = prior_relative(ys, it.n)
        txt = cl.cached("deepseek-flash", rxnopt.prior_messages(it, with_refs=True), max_tokens=1500, temperature=0.0)
        yp = A.parse_prior(txt, it.n) if txt else None
        design = comp.compile(it)
        for k, dec in decs.items():
            d = dec.decide(design, p, np.asarray(yp) if yp is not None else None)
            acc[it.subset][k].append(int(d.choice in it.answer))
    return {s: {k: float(np.mean(v)) for k, v in d.items()} | {"n": len(d["rule"])} for s, d in acc.items()}


def test_single_ref(scored):
    s = scored["single_ref"]
    assert s["n"] == 850
    assert abs(s["rule"] - 0.631) < 0.002
    assert abs(s["dsd"] - 0.640) < 0.002
    assert abs(s["dsd_m5"] - 0.649) < 0.002


def test_all_ref(scored):
    s = scored["all_ref"]
    assert s["n"] == 310
    assert abs(s["rule"] - 0.423) < 0.002
    assert abs(s["dsd"] - 0.426) < 0.002
