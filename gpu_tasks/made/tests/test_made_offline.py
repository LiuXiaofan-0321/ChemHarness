"""Offline tests for the MADE package (no GPU, no API key, no MP key).

Needs the MADE environment (made, pymatgen, ...). The end-to-end test also needs
a MADE clone: set MADE_ROOT=/path/to/MADE (otherwise it is skipped).
Run:  MADE_ROOT=~/MADE python -m pytest -q gpu_tasks/made/tests
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from pymatgen.core import Composition  # noqa: E402

from gpu_tasks.common.policy_api import load_policy  # noqa: E402
from gpu_tasks.made import prototypes as P  # noqa: E402
from gpu_tasks.made.features import candidate_features, composition_features  # noqa: E402
from gpu_tasks.made.proposer import StubProposer, build_user_prompt, parse_candidates  # noqa: E402

MADE_ROOT = os.environ.get("MADE_ROOT")


def _expected_ratio(template: str, deco: dict) -> Composition:
    comp = {}
    for lab, n in re.findall(r"([A-Z])(\d*)", template):
        el = deco[lab]
        comp[el] = comp.get(el, 0) + (int(n) if n else 1)
    return Composition(comp).reduced_composition


@pytest.mark.parametrize("proto", P.BUILTIN, ids=lambda p: p.id)
def test_prototype_stoichiometry(proto):
    pool = ["Fe", "Al", "Ni", "Sn", "O"]
    deco = {lab: pool[i] for i, lab in enumerate(proto.labels)}
    b = P.build_builtin(proto, deco)
    assert b.structure is not None, b.error
    assert len(b.structure) <= 20
    assert b.meta["min_dist"] > 0.5
    assert b.structure.composition.reduced_composition == _expected_ratio(proto.template, deco), proto.id


def test_h0_template_substitution():
    s = P.build_builtin(P.BY_ID["L1_2_Cu3Au"], {"A": "Al", "B": "Li"}).structure
    t = P.h0_templates([s])[0]
    b = P.build_h0(t, {t.labels[0]: "V", t.labels[1]: "Al"})
    assert b.structure is not None and set(map(str, b.structure.composition.elements)) <= {"V", "Al"}


def test_features_and_keys():
    s = P.build_builtin(P.BY_ID["B2_CsCl"], {"A": "Ni", "B": "Al"}).structure
    f = candidate_features(s, "B2_CsCl", "bcc", "Pm-3m", "builtin", ["Al", "Ni", "Zr"])
    assert f["keys"][0] == "all" and len(f["keys"]) == 5
    assert f["cat"]["group_sig"] == "late_tm+p_metal"
    assert abs(f["num"]["vec"] - (10 + 3) / 2) < 1e-9
    c = composition_features(Composition("LiCoO2"))
    assert c["cat"]["has_anion"] == "True"


def test_parse_candidates_rejects_bad_rows():
    obj = {"candidates": [
        {"prototype": "B2_CsCl", "decoration": {"A": "Al", "B": "Li"}, "p_stable": 0.4},
        {"prototype": "B2_CsCl", "decoration": {"A": "Al", "B": "Li"}, "p_stable": 0.4},  # duplicate
        {"prototype": "nope", "decoration": {"A": "Al"}, "p_stable": 0.4},
        {"prototype": "B2_CsCl", "decoration": {"A": "Cu", "B": "Li"}, "p_stable": 0.4},  # element outside
        {"prototype": "L1_2_Cu3Au", "decoration": {"A": "Al", "B": "V"}, "p_stable": 35},  # percent
    ]}
    cands, bad = parse_candidates(obj, ["Al", "Li", "V"], set())
    assert len(cands) == 2 and bad == 3
    assert abs(cands[1].p_stable - 0.35) < 1e-9


def test_prompt_and_stub():
    ctx = {"system": "Al-Li-V", "elements": ["Al", "Li", "V"], "budget_left": 50, "known": ["AlLi (Fd-3m)"],
           "history_lines": [], "notes": [], "h0": []}
    assert "L1_2_Cu3Au" in build_user_prompt(ctx, 20)
    cands, _ = StubProposer(0).propose(ctx, 20, "k")
    assert len(cands) == 20


def test_policies_contract():
    feats = [{"keys": ["all", "a"], "cat": {}, "num": {}}, {"keys": ["all", "b"], "cat": {}, "num": {}}]
    hist = {"memory": [{"features": {"keys": ["all", "a"]}, "residual": -1.0},
                       {"features": {"keys": ["all", "b"]}, "residual": 0.8}],
            "episode": [], "meta": {"space": "prob"}}
    assert load_policy("greedy")(feats, [0.6, 0.4], hist) == 0
    assert load_policy("toy_ledger", eta=3.0, kappa=0.5)(feats, [0.6, 0.4], hist) == 1
    assert load_policy("gpu_tasks.common.policies:greedy_prior")(feats, [0.1, 0.9], hist) == 1


@pytest.mark.skipif(not MADE_ROOT, reason="set MADE_ROOT to a MADE clone")
def test_end_to_end_stub(tmp_path):
    py = sys.executable
    subprocess.run([py, str(ROOT / "gpu_tasks/made/make_dryrun_data.py"), "--made-root", MADE_ROOT,
                    "--systems", "Al-Li-V", "--out", str(tmp_path / "data")], check=True)
    subprocess.run([py, str(ROOT / "gpu_tasks/made/run_made.py"), "--made-root", MADE_ROOT, "--data-dir",
                    str(tmp_path / "data"), "--out", str(tmp_path / "runs"), "--run-name", "t", "--proposer", "stub",
                    "--oracle", "stub", "--budget", "6", "--picks-per-round", "3", "--policies", "greedy", "toy_ledger",
                    "--phases", "write", "--only-systems", "Al-Li-V"], check=True)
    eps = [json.loads(line) for line in open(tmp_path / "runs/t/episodes.jsonl")]
    assert len(eps) == 2 and all(e["queries"] == 6 for e in eps)
    recs = [json.loads(line) for line in open(tmp_path / "runs/t/records.jsonl")]
    assert len(recs) == 12 and all(r["features"]["keys"][0] == "all" for r in recs)
    # resume: a second invocation does nothing new
    subprocess.run([py, str(ROOT / "gpu_tasks/made/run_made.py"), "--made-root", MADE_ROOT, "--data-dir",
                    str(tmp_path / "data"), "--out", str(tmp_path / "runs"), "--run-name", "t", "--proposer", "stub",
                    "--oracle", "stub", "--budget", "6", "--policies", "greedy", "toy_ledger", "--phases", "write",
                    "--only-systems", "Al-Li-V"], check=True)
    assert len(open(tmp_path / "runs/t/episodes.jsonl").readlines()) == 2
