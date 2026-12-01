"""Layer 5b — Verified structure elucidation loop (propose -> exact verify -> refine -> rank).

The LLM proposes candidate structures from the molecular formula and NMR peak lists; the exact
verifier (spectra.py: formula, symmetry-based carbon-environment bounds, 1H integration packing)
filters them; if nothing survives, the verifier's plain-English reports are sent back for one or
more refinement rounds; finally the LLM ranks the survivors. Every answer records whether it was
verified or a least-violating fallback.

Prompts and sampling parameters are identical to scripts/brainstorm_C/elucidate.py (ISOCHRON v2),
so cached model outputs are reused. Measured on MolQuest (70 real-data items, DeepSeek-V4.1-Flash):
direct 24.3% -> 8 samples + exact filter + pick 38.6%, equal to best-of-8 with LLM self-ranking;
the formula check carries the whole gain (runs/results/brainstorm_C/REPORT.md). The verifier is
therefore used as a sound admission/diagnosis tool, not claimed as the source of a gain.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from . import spectra as sv
from .llm import LLM, extract_json
from .types import Provenance, Source

SYSTEM = ("You are an expert organic chemist specialising in structure elucidation from spectroscopic data. "
          "You reason carefully about the degree of unsaturation, molecular symmetry (how many distinct carbon "
          "environments a structure would show), 1H integration patterns and multiplicities. "
          "Write SMILES carefully: correct element counts, ring closures and valences.")


def data_block(item: dict) -> str:
    parts = [f"Molecular formula: {item['formula']}"]
    if item.get("c13"):
        parts.append(f"13C NMR peak list: {item['c13']}")
    if item.get("h1"):
        parts.append(f"1H NMR peak list: {item['h1']}")
    for k, v in (item.get("extra") or {}).items():
        parts.append(f"{k.replace('_', ' ')}: {v}")
    return "\n".join(parts)


def prompt_direct(item: dict) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content":
             "Determine the structure of the unknown compound from the data below.\n\n" + data_block(item) +
             "\n\nThink step by step but concisely (degree of unsaturation, fragments from shifts/multiplicities, "
             "symmetry implied by the number of 13C signals, assembly); keep the reasoning under 300 words. "
             'Then give the final answer on the last line as JSON: {"smiles": "<SMILES>"}'}]


def prompt_propose(item: dict, K: int) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content":
             "Determine the structure of the unknown compound from the data below.\n\n" + data_block(item) +
             f"\n\nThink step by step but concisely (degree of unsaturation, fragments from shifts/multiplicities, "
             f"symmetry implied by the number of 13C signals, assembly); keep the reasoning under 300 words. Then propose {K} DISTINCT candidate structures "
             f"(most likely first; include plausible alternative connectivities/regiochemistry). Final line must be JSON: "
             '{"candidates": ["<SMILES>", ...]}'}]


def prompt_refine(K_new: int, reports: str, consistent: list[str]) -> str:
    keep = ("Candidates already CONSISTENT with every exact constraint (keep them unless you are sure they are wrong): "
            + ", ".join(f"`{c}`" for c in consistent) + "\n\n") if consistent else ""
    return ("An exact structure checker (RDKit; formula, number of distinct carbon environments from molecular symmetry, "
            "and feasibility of the 1H integration pattern) examined your candidates:\n\n" + reports + "\n\n" + keep +
            f"Propose {K_new} NEW distinct candidate structures that fix the flagged items (match the formula exactly, "
            f"have the right number of inequivalent carbons, and reproduce the integration pattern). Think briefly, then "
            'answer on the last line with JSON: {"candidates": ["<SMILES>", ...]} listing ONLY the new candidates.')


def prompt_pick(item: dict, cands: list[str], note: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content":
             "Data for an unknown compound:\n\n" + data_block(item) + "\n\n" + note +
             "Candidate structures:\n" + "\n".join(f"{i+1}. {c}" for i, c in enumerate(cands)) +
             "\n\nWhich single candidate best explains the chemical shifts, multiplicities and integrations? Think briefly, "
             'then answer on the last line with JSON: {"smiles": "<the chosen SMILES copied exactly>"}'}]


def parse_cands(text: str, key: str = "candidates") -> list[str]:
    js = extract_json(text)
    out: list[str] = []
    if js and isinstance(js.get(key), list):
        for c in js[key]:
            if isinstance(c, str):
                cs = sv.canon(c.strip())
                if cs and cs not in out:
                    out.append(cs)
    return out


def parse_single(text: str) -> str | None:
    js = extract_json(text)
    if js and isinstance(js.get("smiles"), str):
        return sv.canon(js["smiles"].strip())
    return None


@dataclass
class VerifiedElucidator:
    model: str
    n_samples: int = 4
    rounds: int = 2
    temperature: float = 0.8
    max_tokens: int = 2800
    tag: str = "elucidate"
    llm: LLM = field(default_factory=LLM)

    def _chat(self, messages, seed, temperature=None):
        t = self.temperature if temperature is None else temperature
        return self.llm.chat(self.model, messages, tag=self.tag, seed=seed, temperature=t, max_tokens=self.max_tokens)

    def _verify(self, item, smi):
        return sv.verify(smi, item["formula"], item.get("c13"), item.get("h1"), simulated=item.get("simulated", False))

    def _pick(self, item, cands, note):
        if len(cands) <= 1:
            return cands[0] if cands else None
        chosen = parse_single(self._chat(prompt_pick(item, cands, note), seed=0, temperature=0.0).text)
        if chosen not in cands:
            keys = {sv.inchikey14(c): c for c in cands}
            chosen = keys.get(sv.inchikey14(chosen) if chosen else None, cands[0])
        return chosen

    def solve(self, item: dict) -> dict:
        pool: list[str] = []
        for s in range(self.n_samples):
            smi = parse_single(self._chat(prompt_direct(item), seed=s + 1).text)
            if smi and smi not in pool:
                pool.append(smi)
        status = {c: self._verify(item, c).ok for c in pool}
        reports = [self._verify(item, c).text for c in pool]
        consistent = [c for c in pool if status[c]]
        K = max(self.n_samples, 2)
        if not consistent:
            history = [{"role": "system", "content": SYSTEM},
                       {"role": "user", "content": prompt_propose(item, K)[1]["content"]},
                       {"role": "assistant", "content": json.dumps({"candidates": pool}) if pool else '{"candidates": []}'}]
            for r in range(self.rounds):
                history.append({"role": "user", "content": prompt_refine(
                    K, "\n\n".join(reports) if reports else "(no parsable candidates were found; propose again)", consistent)})
                res = self._chat(history, seed=100 + r)
                history.append({"role": "assistant", "content": res.text})
                new = [c for c in parse_cands(res.text) if c not in pool]
                reports = []
                for c in new:
                    rep = self._verify(item, c)
                    status[c] = rep.ok
                    reports.append(rep.text)
                pool += new
                consistent = [c for c in pool if status.get(c)]
                if consistent:
                    break
        if consistent:
            final = self._pick(item, consistent, "All candidates below satisfy the exact formula/symmetry/integration constraints.\n")
            prov = Provenance(Source.DATA, "verified_candidate", notes={"n_consistent": len(consistent)})
        else:
            final = self._pick(item, pool[-K:] if pool else [], "No candidate satisfied every exact constraint; choose the least wrong.\n")
            prov = Provenance(Source.LLM_PRIOR, "unverified_fallback", notes={"n_pool": len(pool)})
        return {"smiles": final, "pool": pool, "consistent": consistent, "provenance": prov}
