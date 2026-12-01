"""CPU-only experiment for the 'fragment assembly' variant of ISOCHRON.

Question 1 (discriminativeness): if the correct fragments were known (BRICS fragments of the gold structure),
how many distinct re-assemblies survive the exact F/C/H(+S) constraints? A small survivor set means the exact
verifier + an LLM ranker would solve the problem once fragments are right.

Question 2 (where do LLMs fail?): do the wrong direct answers of the LLM already contain the right fragments
(fragment-level recall) but assemble them wrongly? Uses runs/raw/brainstorm_C/molquest_deepseek-flash_main.jsonl.

Usage: .venv/bin/python scripts/brainstorm_C/assembly_ceiling.py
"""
from __future__ import annotations

import itertools
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import BRICS

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "brainstorm_C"))
import specverify as sv  # noqa: E402

RDLogger.DisableLog("rdApp.*")
MAX_DUMMIES = 10          # (2k-1)!! matchings: 10 dummies -> 945, 12 -> 10395
MAX_MATCHINGS = 20000


def brics_pieces(mol):
    """Fragment with BRICS, return a single disconnected mol with dummy atoms carrying isotope labels."""
    bonds = list(BRICS.FindBRICSBonds(mol))
    if not bonds:
        return None, 0
    bond_idx = [mol.GetBondBetweenAtoms(a, b).GetIdx() for (a, b), _ in bonds]
    frag = Chem.FragmentOnBonds(mol, bond_idx, addDummies=True)
    return frag, len(bond_idx)


def perfect_matchings(items):
    if not items:
        yield []
        return
    a = items[0]
    for i in range(1, len(items)):
        b = items[i]
        rest = items[1:i] + items[i + 1:]
        for m in perfect_matchings(rest):
            yield [(a, b)] + m


def reassemble(frag_mol, pairing):
    rw = Chem.RWMol(frag_mol)
    to_remove = []
    for d1, d2 in pairing:
        a1 = rw.GetAtomWithIdx(d1).GetNeighbors()[0].GetIdx()
        a2 = rw.GetAtomWithIdx(d2).GetNeighbors()[0].GetIdx()
        if a1 == a2 or rw.GetBondBetweenAtoms(a1, a2) is not None:
            return None
        bt = rw.GetBondBetweenAtoms(d1, a1).GetBondType()
        rw.AddBond(a1, a2, bt)
        to_remove += [d1, d2]
    for idx in sorted(to_remove, reverse=True):
        rw.RemoveAtom(idx)
    m = rw.GetMol()
    try:
        Chem.SanitizeMol(m)
    except Exception:
        return None
    if len(Chem.GetMolFrags(m)) != 1:
        return None
    return Chem.MolToSmiles(m)


def main():
    items = sv.load_molquest(ROOT / "data/raw/molquest/molecules_260201.json")
    items = [it for it in items if sv.graph_facts(it["smiles"]).n_heavy <= 32 and it.get("c13") and it.get("h1")]
    rows = []
    for it in items:
        mol = Chem.MolFromSmiles(it["smiles"])
        frag, nb = brics_pieces(mol)
        if frag is None:
            rows.append({"id": it["id"], "n_heavy": mol.GetNumHeavyAtoms(), "n_brics": 0, "status": "no_brics_bonds"})
            continue
        dummies = [a.GetIdx() for a in frag.GetAtoms() if a.GetAtomicNum() == 0]
        if len(dummies) > MAX_DUMMIES:
            rows.append({"id": it["id"], "n_heavy": mol.GetNumHeavyAtoms(), "n_brics": nb, "status": "too_many_fragments"})
            continue
        gold_key = sv.inchikey14(it["smiles"])
        seen: dict[str, str] = {}
        for k, pairing in enumerate(perfect_matchings(dummies)):
            if k >= MAX_MATCHINGS:
                break
            smi = reassemble(frag, pairing)
            if smi is None:
                continue
            key = sv.inchikey14(smi)
            if key and key not in seen:
                seen[key] = smi
        n_assemblies = len(seen)
        surv_fch = []
        surv_fchs = []
        for key, smi in seen.items():
            rep = sv.verify(smi, it["formula"], it["c13"], it["h1"], simulated=False, use_shift=True)
            if rep.formula_ok and rep.c_ok and rep.h_ok:
                surv_fch.append(key)
                if rep.s_ok:
                    surv_fchs.append(key)
        rows.append({"id": it["id"], "n_heavy": mol.GetNumHeavyAtoms(), "n_brics": nb, "status": "ok",
                     "n_assemblies": n_assemblies, "truth_in_assemblies": gold_key in seen,
                     "surv_FCH": len(surv_fch), "truth_surv_FCH": gold_key in surv_fch,
                     "surv_FCHS": len(surv_fchs), "truth_surv_FCHS": gold_key in surv_fchs})
    ok = [r for r in rows if r["status"] == "ok"]
    print(f"MolQuest (<=32 heavy atoms): {len(rows)} molecules; BRICS re-assembly enumerable for {len(ok)}; "
          f"{sum(1 for r in rows if r['status']=='no_brics_bonds')} have no BRICS bonds; "
          f"{sum(1 for r in rows if r['status']=='too_many_fragments')} have > {MAX_DUMMIES//2} BRICS bonds (skipped).")
    if ok:
        na = np.array([r["n_assemblies"] for r in ok]); s1 = np.array([r["surv_FCH"] for r in ok]); s2 = np.array([r["surv_FCHS"] for r in ok])
        print(f"distinct re-assemblies per molecule: median {np.median(na):.0f}, mean {na.mean():.1f}, max {na.max()}")
        print(f"survivors after exact F,C,H filter: median {np.median(s1):.0f}, mean {s1.mean():.1f}; truth survives in {np.mean([r['truth_surv_FCH'] for r in ok])*100:.1f}%")
        print(f"survivors after F,C,H + 13C shift windows: median {np.median(s2):.0f}, mean {s2.mean():.1f}; truth survives in {np.mean([r['truth_surv_FCHS'] for r in ok])*100:.1f}%")
        print(f"fraction of molecules where the exact constraints leave <= 3 candidates: FCH {np.mean(s1<=3)*100:.0f}%, FCHS {np.mean(s2<=3)*100:.0f}%; "
              f"unique survivor: FCH {np.mean(s1==1)*100:.0f}%, FCHS {np.mean(s2==1)*100:.0f}%")
        print(f"mean reduction factor (assemblies / survivors): FCH {np.mean(na/np.maximum(s1,1)):.1f}x, FCHS {np.mean(na/np.maximum(s2,1)):.1f}x")
        for lo, hi in ((0, 15), (16, 20), (21, 32)):
            sub = [r for r in ok if lo <= r["n_heavy"] <= hi]
            if sub:
                print(f"  {lo}-{hi} heavy atoms (n={len(sub)}): assemblies median {np.median([r['n_assemblies'] for r in sub]):.0f}, "
                      f"survivors FCH median {np.median([r['surv_FCH'] for r in sub]):.0f}, FCHS median {np.median([r['surv_FCHS'] for r in sub]):.0f}")
    # ---- Question 2: fragment recall of wrong direct answers
    raw = ROOT / "runs/raw/brainstorm_C/molquest_deepseek-flash_main.jsonl"
    if raw.exists():
        recs = [json.loads(l) for l in open(raw)]
        fr_wrong, fr_right = [], []
        for r in recs:
            d = r["methods"]["direct"]
            if not d["final"]:
                continue
            gold_fr = set(Chem.MolToSmiles(f) for f in BRICS.BRICSDecompose(Chem.MolFromSmiles(r["gold"]), returnMols=True)) if Chem.MolFromSmiles(r["gold"]) else set()
            pred_fr = set(Chem.MolToSmiles(f) for f in BRICS.BRICSDecompose(Chem.MolFromSmiles(d["final"]), returnMols=True)) if Chem.MolFromSmiles(d["final"]) else set()
            if not gold_fr:
                continue
            rec_ = len(gold_fr & pred_fr) / len(gold_fr)
            (fr_right if d["constitution"] else fr_wrong).append(rec_)
        print(f"\nFragment-level recall (BRICS fragments of gold found in the answer): wrong direct answers mean {np.mean(fr_wrong)*100:.0f}% "
              f"(n={len(fr_wrong)}; fraction with >= 50% of fragments right: {np.mean(np.array(fr_wrong)>=0.5)*100:.0f}%, all fragments right: {np.mean(np.array(fr_wrong)==1.0)*100:.0f}%); "
              f"correct answers {np.mean(fr_right)*100:.0f}% (n={len(fr_right)}).")
    json.dump(rows, open(ROOT / "runs/results/brainstorm_C/assembly_ceiling_molquest.json", "w"), indent=1)


if __name__ == "__main__":
    main()
