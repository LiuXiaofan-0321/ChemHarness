"""Test L3 analysis (research/prereg/test_L3_prereg.md sections 3-5; research/prereg/test_L3_addendum.md section 4).

Only one of the seven candidates qualified (addendum section 3), so by section 3 of the pre-registration L3 adds no
tables: the primary test L3-P1 is computed on the nine tables of tests L and L2 (H1, H2, H3, K, C, S, R, B, A), from
their per-question records (runs/test_L/, runs/test_L2/; hashed in runs/results/test_L3/manifest.txt).

Test L's analysis (scripts/test_L/analyze.py, frozen) runs unchanged through its module globals, with test L2's loader
of the two record directories (scripts/test_L2/analyze_l2.py `load_both`):
  - L3-P1: ARC-GP (all sources) - LLM-retrieval, setting Z (= the frozen code's 'L-P1'); equal weight per table;
    stratified target bootstrap, 4,000 resamples, numpy default_rng(20261206); two-sided; Holm over GLM-4.5-Air,
    GLM-4.7, GPT-6-Luna. Holds on a backbone if estimate > 0 and Holm p < 0.01; holds if on >= 2 of 3 backbones.
    (The frozen code's own 'holds' flag uses 0.05; it is reported but is not the L3 criterion.)
  - Secondaries: setting R; the similarity-gap contrast (frozen 'L-P2'); accuracy by similarity stratum; per table.
  - Section 5 under the section-3 branch (addendum section 4): the test "is reported, and decides nothing new"; the
    paper keeps "consistent in direction, not established".

Subcommands
  freeze   runs/results/test_L3/manifest.txt (sha256 of code, data, the L / L2 per-question records and manifests, the
           pre-registration, the addendum and the metadata); refuses if it exists.
  (none)   verifies the manifest, then writes runs/results/test_L3/results.json and results.md (aggregates only).
Usage: .venv/bin/python -I scripts/test_L3/analyze_l3.py freeze
       .venv/bin/python -I scripts/test_L3/analyze_l3.py
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts" / "test_L", ROOT / "scripts" / "test_L2"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import analyze as AN  # noqa: E402      (scripts/test_L/analyze.py, frozen)
import analyze_l2 as A2  # noqa: E402   (scripts/test_L2/analyze_l2.py, frozen)

assert Path(AN.__file__).resolve() == ROOT / "scripts" / "test_L" / "analyze.py"
assert Path(A2.__file__).resolve() == ROOT / "scripts" / "test_L2" / "analyze_l2.py"

RES = ROOT / "runs" / "results" / "test_L3"
MANIFEST = RES / "manifest.txt"
OUT_JSON, OUT_MD = RES / "results.json", RES / "results.md"
TABLES = A2.TABLES_L + A2.TABLES_L2          # H1, H2, H3, K, C, S, R, B, A
SEED = 20261206
ALPHA = 0.01
PRIMARY = AN.PRIMARY
DATA = sorted((ROOT / "data" / "raw" / "l3").glob("*/*.parquet"))
RECORDS = [d / f for d in (A2.QDIR_L, A2.QDIR_L2) for f in
           ["questions.json", "models.json"] + [f"llm__{b}.jsonl" for b in PRIMARY]]
DOCS = [ROOT / "research" / "prereg" / "test_L3_prereg.md", ROOT / "research" / "prereg" / "test_L3_addendum.md",
        RES / "metadata.json", RES / "metadata.md", RES / "data_sha256.txt",
        ROOT / "runs" / "results" / "test_L" / "manifest.txt", ROOT / "runs" / "results" / "test_L2" / "manifest.txt"]
CODE = [Path(__file__).resolve(), ROOT / "scripts" / "test_L3" / "load.py", Path(A2.__file__).resolve(),
        Path(AN.__file__).resolve()]


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def freeze():
    if MANIFEST.exists():
        raise SystemExit("manifest exists")
    L = ["# Test L3 manifest (sha256). Written by scripts/test_L3/analyze_l3.py freeze (step 3 of the pre-registration).",
         f"# created {time.strftime('%Y-%m-%d %H:%M:%S')}. L3 adds no tables (addendum section 3): no L3 questions; the "
         "primary test reads the per-question records of tests L and L2 (git-ignored) listed here.",
         "# code, the seven candidate data files, L / L2 per-question records, L / L2 manifests, pre-registration, "
         "addendum, metadata.", ""]
    for p in CODE + DATA + RECORDS + DOCS:
        L.append(f"{sha(p)}  {Path(p).resolve().relative_to(ROOT)}")
    MANIFEST.write_text("\n".join(L) + "\n")
    print(MANIFEST.read_text())


def check_manifest():
    if not MANIFEST.exists():
        raise SystemExit("no manifest: run `freeze` first")
    bad = [parts[1] for parts in (ln.split("  ", 1) for ln in MANIFEST.read_text().splitlines())
           if len(parts) == 2 and len(parts[0]) == 64 and
           (not (ROOT / parts[1]).exists() or sha(ROOT / parts[1]) != parts[0])]
    if bad:
        raise SystemExit(f"manifest mismatch, refusing to run: {bad}")


def pct(e, sign=True) -> str:
    if e is None or e.get("est") is None:
        return "-"
    f = (lambda x: f"{100 * x:+.1f}") if sign else (lambda x: f"{100 * x:.1f}")
    return f"{f(e['est'])} [{f(e['ci'][0])}, {f(e['ci'][1])}]"


def main():
    check_manifest()
    AN.TABLES, AN.SEED, AN.DESCRIPTIVE, AN.load = TABLES, SEED, (), A2.load_both
    assert AN.NB == 4000
    res = AN.analyse()
    tests = {}
    for s in ("Z", "R"):
        T = res["settings"][s]["tests"]
        for test in ("L-P1", "L-P2", "arc3_minus_retrieval"):
            for b in PRIMARY:
                e = T[b][test]
                e["holds_alpha_0.01"] = bool(e["est"] is not None and e["est"] > 0 and e["p_holm"] < ALPHA)
        tests[s] = {b: {k: T[b][k] for k in ("L-P1", "L-P2", "arc3_minus_retrieval")} for b in PRIMARY}
    holds = {b: tests["Z"][b]["L-P1"]["holds_alpha_0.01"] for b in PRIMARY}
    n_hold = sum(holds.values())
    l3p1 = n_hold >= 2
    decision = {
        "branch_section_3": "fewer than two candidates qualified (1 of 7: ac784568): L3 adds no tables; the primary test "
                            "is computed on the nine tables of L and L2 at alpha 0.01; it is reported and decides "
                            "nothing new",
        "L3-P1_holds_per_backbone_alpha_0.01": holds, "n_backbones_holding": n_hold,
        "L3-P1_criterion_met": l3p1,
        "section_5": "otherwise branch (by the section-3 reading fixed in the addendum before computing): the paper keeps "
                     "'consistent in direction, not established'; no further test will be run"}
    S = res["settings"]
    strata = {s: {a: {st: S[s]["arms"][a]["acc_by_stratum"][st] for st in AN.STRATA} for a in S[s]["arms"]}
              for s in ("Z", "R")}
    out = {"tables": list(TABLES), "bootstrap_seed": SEED, "n_boot": AN.NB, "alpha": ALPHA, "decision": decision,
           "tests": tests, "accuracy_by_stratum": strata, "full": res,
           "manifest_sha256": sha(MANIFEST)}
    OUT_JSON.write_text(json.dumps(out, indent=1))
    # ---------------------------------------------------------------- report
    L = ["# Test L3: final look of the group-sequential static test (run once)", "",
         "Generated by `scripts/test_L3/analyze_l3.py` under `runs/results/test_L3/manifest.txt`. Pre-registration: "
         "`research/prereg/test_L3_prereg.md`; inclusion decisions and analysis rules: "
         "`research/prereg/test_L3_addendum.md`.", "",
         "**Inclusion (section 3).** One candidate of seven qualified (`ac784568`, Nano CN photochemistry informers, "
         "18 aryl halides x 96 cells); the other six fail rule 1 (one task, one condition, 5 tasks, or at most 8 cells). "
         "Fewer than two qualified, so L3 adds no tables: the primary test is computed on the nine tables of tests L and "
         "L2 (H1, H2, H3, K, C, S, R, B, A) from their per-question records, at alpha = 0.01. That test was already "
         "computed at alpha = 0.05 (test L2, seed 20261205); here it is reported and decides nothing new. No arm was "
         "run and no LLM call was made in L3.", "",
         "Accuracy = share of questions whose answer has relative response >= 0.95 on the target, in %. Pooled = equal "
         "weight per table. 95% CIs and two-sided p from the stratified target bootstrap (4,000 resamples, seed "
         "20261206). Holm over GLM-4.5-Air, GLM-4.7 and GPT-6-Luna; 'holds' = estimate > 0 and Holm p < 0.01.", "",
         "## Summary", "", "| backbone | test | estimate (pp) [95% CI] | p | Holm p | holds at 0.01 | holds at 0.05 |",
         "|---|---|---|---|---|---|---|"]
    for s, test, lab in (("Z", "L-P1", "**L3-P1 (primary)**: ARC-GP(all) - LLM-retrieval, Z, nine tables"),
                         ("R", "L-P1", "same, setting R"),
                         ("Z", "L-P2", "similarity-gap contrast: gap(LLM-retrieval) - gap(ARC-GP), Z"),
                         ("R", "L-P2", "similarity-gap contrast, R"),
                         ("Z", "arc3_minus_retrieval", "ARC-GP(3) - LLM-retrieval, Z"),
                         ("R", "arc3_minus_retrieval", "ARC-GP(3) - LLM-retrieval, R")):
        for b in PRIMARY:
            e = tests[s][b][test]
            L.append(f"| {b} | {lab} | {pct(e)} | {e['p']:.4f} | {e['p_holm']:.4f} | {e['holds_alpha_0.01']} | "
                     f"{e['holds']} |")
    L += ["", f"**L3-P1** holds on {n_hold} of 3 backbones at alpha = 0.01 "
              f"({', '.join(f'{b}: {v}' for b, v in holds.items())}); criterion (>= 2 of 3) "
              f"{'met' if l3p1 else 'not met'}.", "",
          "**Decision (section 5, read with section 3 as fixed in the addendum before computing).** L3 added no "
          "tables, so this test decides nothing new: the paper keeps \"consistent in direction, not established\". No "
          "further look will be run.", "",
          "Secondaries not applicable: L3-P1 on the L3 tables alone and the similarity-gap contrast on L3 alone (there "
          "are no L3 tables).", "", "## Accuracy in the similarity strata (nine tables pooled, %)", "",
          "| arm | Z: suffices | Z: misleads | R: suffices | R: misleads |", "|---|---|---|---|---|"]
    for a in S["Z"]["arms"]:
        b, _, arm = a.rpartition("|")
        lab = f"{b} {AN.LABEL[arm]}" if b else AN.LABEL[arm]
        L.append(f"| {lab} | {pct(strata['Z'][a]['suffices'], False)} | {pct(strata['Z'][a]['misleads'], False)} | "
                 f"{pct(strata['R'][a]['suffices'], False) if a in strata['R'] else '-'} | "
                 f"{pct(strata['R'][a]['misleads'], False) if a in strata['R'] else '-'} |")
    L += ["", f"Questions per stratum (Z): {S['Z']['strata']['total']}; (R): {S['R']['strata']['total']}.", "",
          "## Per-table and full results (nine tables, equal table weight; frozen test-L report layout)", ""]
    part = A2.md_of(res, TABLES).split("\n", 4)[4]
    L.append(part.replace("## Setting", "### Setting").replace("### Accuracy", "#### Accuracy")
             .replace("### Tests", "#### Tests").replace("## LLM parsing", "### LLM parsing")
             .replace("| holds |", "| holds (frozen flag, 0.05) |"))
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L[:40]))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "freeze":
        freeze()
    else:
        sys.exit(main())
