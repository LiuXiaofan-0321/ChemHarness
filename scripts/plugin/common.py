"""Shared code for the effect-space plug-in experiment (research/prereg/plugin_prereg.md).

The plug-in is ARC-GP, frozen; the LLM is frozen. The only trained part is a 3-parameter gate that fuses the LLM's
option distribution with the plug-in's scores, fitted with ARC-GP's decision loss (expected regret).

Prompts. Every LLM arm shows the options labelled A, B, C, ... and asks for one letter. Each prompt is scored in the
original and the reversed option order (`perm` maps display position -> original option index); the arm's option
log-probabilities are the mean over the two orders, renormalised over the options.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "runs" / "plugin"                       # per-question files (benchmark text and ids): git-ignored
RES = ROOT / "runs" / "results" / "plugin"           # aggregates only
PROMPTS = RAW / "prompts.jsonl"
PLUGIN = RAW / "plugin_scores.jsonl"
GPU_OUT = RAW / "gpu_out"
SEED = 20261207
LETTERS = [chr(ord("A") + i) for i in range(26)] + [chr(ord("a") + i) for i in range(26)]   # 2 questions have > 26 options
SYSTEM = "You are an expert synthetic organic chemist."
ARMS = ("A0", "A1", "A2")                            # knowledge / similar cases or measured rows / evidence card

_DEF = re.compile(r"^Option (\d+): (.*)$")
_RET = re.compile(r"^(?P<pre>.*): Option (?P<k>\d+)(?P<post>(?: \([^)]*\))? -> .*)$")
_INSTR_SPLIT = ("\n\nFor every option, estimate",)


def instruction(n: int) -> str:
    letters = ", ".join(LETTERS[:n])
    return ("Which option is most likely to give the best outcome for this reaction (the highest yield or "
            "response; for a stereoselective reaction, the highest yield weighted by selectivity)? "
            f"Answer with the letter of that option only, one of: {letters}.")


def strip_instruction(user: str) -> str:
    for s in _INSTR_SPLIT:
        if s in user:
            return user.split(s)[0]
    raise ValueError("instruction not found")


def relabel(text: str, perm: list[int]) -> str:
    """Rewrite 'Option k' (1-based, original order) as letters in display order `perm` (display pos -> original idx).

    Option-definition lines and per-source retrieval lines are reordered into display order; every other line is kept.
    """
    n = len(perm)
    lines = text.split("\n")
    out, i = [], 0
    while i < len(lines):
        m = _DEF.match(lines[i])
        if m:                                          # a run of option-definition lines
            run = {}
            while i < len(lines) and (m := _DEF.match(lines[i])):
                run[int(m.group(1)) - 1] = m.group(2)
                i += 1
            assert sorted(run) == list(range(n)), (sorted(run), n)
            out += [f"Option {LETTERS[d]}: {run[perm[d]]}" for d in range(n)]
            continue
        m = _RET.match(lines[i])
        if m:                                          # a run of retrieval lines of one source
            pre, run = m.group("pre"), {}
            while i < len(lines) and (m := _RET.match(lines[i])) and m.group("pre") == pre:
                run[int(m.group("k")) - 1] = m.group("post")
                i += 1
            keep = [d for d in range(n) if perm[d] in run]
            assert len(keep) == len(run), "retrieval line for an unknown option"
            out += [f"{pre}: Option {LETTERS[d]}{run[perm[d]]}" for d in keep]
            continue
        assert not re.search(r"\bOption \d+\b", lines[i]), lines[i][:120]
        out.append(lines[i])
        i += 1
    res = "\n".join(out)
    assert not re.search(r"\bOption \d+\b", res)
    return res


def card(scores: np.ndarray, perm: list[int], kind: str, extra: dict | None = None) -> str:
    """Evidence card of the plug-in, options in display order."""
    s = np.asarray(scores, float)
    sd = s.std()
    z = (s - s.mean()) / sd if sd > 1e-12 else np.zeros_like(s)
    order = sorted(range(len(perm)), key=lambda d: -z[perm[d]])
    if kind == "rxnopt":
        head = ("Evidence from a statistical model of this screening table. It estimates each condition's effect from "
                "the previously run entries that differ in that condition; it uses no chemical knowledge, only the "
                "measured entries. Score = standardised probability that the option is the best (higher is better).")
    else:
        head = ("Evidence from a statistical model fitted to the measured outcomes of the other substrates in this "
                "screening table. For each condition it learns which substrate features decide how that condition's "
                "effect carries over to a new substrate; it uses no chemical knowledge, only the measurements. "
                "Score = standardised predicted outcome for this reaction (higher is better).")
    lines = [head]
    if sd <= 1e-12:
        lines.append("The measured data do not distinguish the options: every option has the same score.")
        return "\n".join(lines)
    lines += [f"  Option {LETTERS[d]}: score {z[perm[d]]:+.2f}" for d in range(len(perm))]
    groups, prev = [], None                            # tied options (equal score) are joined by '='
    for d in order:
        if prev is not None and abs(z[perm[d]] - z[perm[prev]]) <= 1e-9:
            groups[-1].append(LETTERS[d])
        else:
            groups.append([LETTERS[d]])
        prev = d
    lines.append("Model's ranking (best first; '=' marks a tie): " + ", ".join(" = ".join(g) for g in groups[:5]))
    return "\n".join(lines)


def messages(user: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def zscore(v) -> np.ndarray:
    v = np.asarray(v, float)
    sd = v.std()
    return (v - v.mean()) / sd if sd > 1e-12 else np.zeros_like(v)
