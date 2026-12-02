"""Write the pre-registration for a new table (DEOXYF or ARYL) BEFORE any outcome statistic is computed on it.

Contents: what had been seen, substrate attributes (from SMILES only), chemist roles, LLM roles (majority of 3 samples
per model, from runs/results/mech_role/llm_roles/), hypotheses with decision rules, analysis plan with the sha256 of
the frozen analysis code. After writing, the file's sha256 and a timestamp are appended to
runs/results/mech_role/prereg_hashes.txt. Reads the design columns only; prints no outcome statistic.
Usage: .venv/bin/python -I scripts/mech_role/write_prereg.py --table DEOXYF
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tables as T  # noqa: E402

FILES = {"DEOXYF": "prereg_deoxyf.md", "ARYL": "prereg_ch_arylation.md"}
CODE = ["scripts/mech_role/tables.py", "scripts/mech_role/kernel.py", "scripts/mech_role/seq_eval.py",
        "chemharness/mechrole.py", "chemharness/harness.py", "chemharness/structure.py", "chemharness/memory.py",
        "chemharness/acquire.py"]
DATA = {"DEOXYF": "data/raw/deoxyf_nielsen2018/datasets_deoxyf.csv",
        "ARYL": "data/raw/ch_arylation_wang2024/datasets_aryl-scope-ligand.csv"}

JUST = {
    ("DEOXYF", "fluoride"): "The sulfonyl fluoride is the electrophile in O-sulfonylation of the alcohol and its aryl/"
                            "perfluoroalkyl group sets the leaving-group ability of the sulfonate displaced by fluoride "
                            "(SN2); both steps are governed by steric access to the carbinol carbon, i.e. primary vs "
                            "secondary vs tertiary.",
    ("DEOXYF", "base"): "The base mediates proton transfer in sulfonylation and becomes the counter-cation of the fluoride "
                        "that performs the SN2; its strength sets the substitution / elimination balance, which again is "
                        "decided mainly by the substitution of the carbinol carbon (alternative considered: activation, "
                        "i.e. benzylic/allylic ionisation; not chosen).",
    ("ARYL", "ligand"): "In Pd/phosphine direct arylation of azoles the C-H cleavage (concerted metalation-deprotonation) "
                        "at the imidazole is usually turnover-relevant and the imidazole's N3 competes with the phosphine "
                        "for Pd; both depend on the imidazole (its C2 substitution in particular). Oxidative addition of "
                        "the aryl bromides (all activated or heteroaryl bromides) is expected to be secondary.",
}

HYP = {
    "DEOXYF": """
**H1 (role beats similarity).** In the kernel model agreement ~ 1 + a + z(Tanimoto) + z(text), the coefficient of a
(sharing the role attribute `degree`) is > 0 with a 95% campaign-bootstrap CI excluding 0, for each factor
(fluoride, base). Supporting: attribute-label permutation p < 0.05.
**H2 (specificity).** For each factor, `degree` has a larger marginal gap (mean agreement shared - not shared) than
the off-role attributes `activation` and `cyclic`.
**H3 (similarity is not the carrier).** Partial correlations of Tanimoto and of text (given role) are smaller than the
partial correlation of the role attribute.
**H4 (combination).** The fluoride x base interaction share (median over alcohols) is >= 0.3, and the transfer-form gate
selects whole-condition (full) or hybrid transfer for the majority of held-out alcohols in the chem_role arm.
**H5 (sequential).** Leave-one-alcohol-out, budget 8, 10 seeds: chem_role needs fewer steps to 95% than flat,
tanimoto, text and uniform (paired difference < 0; a CI excluding 0 counts as confirmation, otherwise as
"direction only"). LLM-role arms are reported with the same contrasts.
""",
    "ARYL": """
**H1 (role beats similarity).** In agreement ~ 1 + a + z(Tanimoto) + z(text), the coefficient of a (sharing the
imidazole) is > 0 with a 95% campaign-bootstrap CI excluding 0. Supporting: attribute-label permutation p < 0.05.
**H2 (which substrate).** Pairs sharing the imidazole agree better than pairs sharing the aryl bromide (marginal gap of
`imidazole` > gap of `aryl_bromide`), and in agreement ~ z(T_imidazole) + z(T_aryl_bromide) the imidazole component
has the larger coefficient.
**H3 (similarity is not the carrier).** Partial correlations of Tanimoto and of text (given role) are smaller than the
partial correlation of the role attribute.
**H5 (sequential).** Leave-one-pair-out (63 sources), budget 8, 5 seeds: chem_role needs fewer steps to 95% than
flat, tanimoto, text and uniform (paired difference < 0; a CI excluding 0 counts as confirmation). The LLM role
arms (see below) are compared head-to-head with chem_role; where they disagree with the chemist (aryl bromide vs
imidazole), the data decide which role assignment is right.
""",
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True, choices=list(FILES))
    a = ap.parse_args()
    tb = a.table
    cs = T.load(tb)
    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    L = [f"# Pre-registration: mechanistic roles for the {tb} table ({T.REACTION[tb]})", "",
         f"Written {now}, BEFORE any outcome statistic (yield summary, main effect, correlation, search result) was "
         "computed on this table by this study.", "",
         "## What had been seen when this was written",
         "- The file's design columns: substrate SMILES/names and condition levels; grid completeness (row counts, no "
         "missing yields). No yield value was printed or summarised.",
         "- The earlier hte3 agent (2026-12-01) recorded only the grid dimensions of this file (data/raw/hte3_bandit_opt/"
         "SOURCE.txt) and did not use it.",
         "- Literature knowledge: the author of these roles (an LLM agent, Claude) knows the source papers in general terms "
         "(Nielsen 2018: optimal sulfonyl fluoride / base pairs depend on the alcohol class; Wang 2024: some ligands are "
         "generally good across substrate pairs). It does not recall per-substrate results. The roles are therefore "
         "pre-registered relative to the data analysis, not blind to the publication.",
         "- Results on the three other tables (SUZUKI, BH, AMIDE) of this study had been computed (kernel analysis and sequential evaluation); the new tables had only been put through a code-path dry run with random synthetic yields (no real outcome used).", "",
         f"## Data\n`{DATA[tb]}` sha256 `{sha(T.ROOT / DATA[tb])}`; {len(cs)} campaigns x {len(cs[0].cands)} conditions; "
         f"factors {cs[0].factors}.", "",
         "## Substrate attributes (computed from SMILES only; scripts/mech_role/tables.py)"]
    attrs = list(T.ATTRS[tb])
    for k, v in T.ATTRS[tb].items():
        L.append(f"- `{k}`: {v}")
    L += ["", "| campaign | " + " | ".join(attrs) + " | substrate SMILES |", "|---" * (len(attrs) + 2) + "|"]
    for c in cs:
        smi = "; ".join(s for _, s in c.substrates.values())
        L.append(f"| {c.name} | " + " | ".join(str(c.attrs[x]) for x in attrs) + f" | `{smi}` |")
    L += ["", "## Chemist roles (pre-registered)", "", "| factor | elementary step | attribute | justification |",
          "|---|---|---|---|"]
    for f, (step, at) in T.CHEM_ROLES[tb].items():
        L.append(f"| {f} | {step} | `{at}` | {JUST[(tb, f)]} |")
    L += ["", "## LLM roles (pre-registered; 3 samples at T = 0.7, majority)", "",
          "Prompt: reaction class, factor names, substrate list (names/SMILES) and the attribute list above; no yields, "
          "no condition levels (scripts/mech_role/elicit_roles.py).", "",
          "| model | factor | majority attribute | votes | step (first majority sample) | file sha256 |", "|---|---|---|---|---|---|"]
    for p in sorted((T.OUT / "llm_roles").glob(f"*__{tb}.json")):
        d = json.loads(p.read_text())
        if not d.get("majority"):
            errs = {s.get("error") for s in d["samples"]}
            L.append(f"| {d['model']} | - | no valid answer | - | {sorted(e for e in errs if e)[:1]} | `{sha(p)[:16]}` |")
            continue
        for f, v in d["majority"].items():
            L.append(f"| {d['model']} | {f} | `{v['attribute']}` | {v['votes']} | {v['step'][:90]} | `{sha(p)[:16]}` |")
    L += ["", "## Hypotheses and decision rules", HYP[tb].strip(), "",
          "## Analysis plan (code frozen; sha256 at registration)",
          "- Kernel analysis: `scripts/mech_role/kernel.py --tables " + tb + "` exactly as run on SUZUKI/BH/AMIDE: Pearson "
          "agreement of main-effect profiles (Spearman and top-1 transfer as sensitivity), campaign bootstrap 2000, "
          "permutation 1000, leave-one-campaign-out R2, off-role and LLM-role variants, factor-pair and whole-condition "
          "profiles.",
          "- Sequential evaluation: `scripts/mech_role/seq_eval.py --tables " + tb + "`: packaged ChemHarness.optimise, "
          "transfer-form gate, leave-one-campaign-out, budget 8, steps to >= 95% of the campaign maximum (9 = not "
          "reached); arms random, cold, uniform, flat, data (DataLearnedStructure), chem_role, llm_role:<model>, "
          "tanimoto, text (SimilarityStructure); campaign bootstrap 4000, paired deltas.",
          "- Nothing in this plan will be changed after outcomes are seen; any later analysis is labelled exploratory.", "",
          "| file | sha256 |", "|---|---|"]
    for f in CODE:
        L.append(f"| `{f}` | `{sha(T.ROOT / f)}` |")
    out = T.OUT / FILES[tb]
    out.write_text("\n".join(L) + "\n")
    h = sha(out)
    with open(T.OUT / "prereg_hashes.txt", "a") as fh:
        fh.write(f"{now}  {h}  {out.relative_to(T.ROOT)}\n")
    print("wrote", out, h)


if __name__ == "__main__":
    main()
