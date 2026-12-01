"""SciBench chemistry data, answer parsing and scoring for E6.

Data come from the official repository github.com/mandyyyyii/scibench (dataset/original):
  main branch @ e14e0ca (2024-07-08): 223 test items (atkins 105, chemmc 38, quan 33, matter 47)
  old  branch @ 8418a19 (2023-12-20): 229 test items (atkins 107, chemmc 39, quan 34, matter 49)
copied to data/raw/scibench/{main,old}/ (not redistributed; see data/raw/scibench/VERSION.txt).

Models are queried once per distinct problem text across both versions ("prompt keys"),
and each version is scored with its own gold answer.

Scoring rule (5% relative error with power-of-ten unit tolerance):
  SciBench stores the power of ten of many answers in the unit field (answer 2.2, unit
  "10^{-31} m"). The model is shown the unit with the power of ten removed (as the official
  eval_zero.py does) and asked for a plain number in that unit. A prediction p is correct iff
  isclose(p, answer_number * 10^k, rel_tol=0.05), or, when the unit carried a 10^k factor,
  isclose(p, answer_number, rel_tol=0.05) (the model answered in the 10^k-scaled unit).
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "scibench"
RAW = ROOT / "runs" / "raw" / "e6"
RES = ROOT / "runs" / "results" / "e6"
SUBSETS = ("atkins", "chemmc", "quan", "matter")
VERSIONS = {"v229": "old", "v223": "main"}
REL_TOL = 0.05

_POW = re.compile(r"10\s*\^\s*\{?\s*(-?\s*\d+)\s*\}?")


def norm_text(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()


def split_unit(unit: str) -> tuple[int, str]:
    """'$10^{-31} \\mathrm{~m}$' -> (-31, '\\mathrm{~m}'). Returns (0, unit) when no power of ten."""
    u = unit.replace("\r", " ").replace("\n", " ")
    m = list(_POW.finditer(u))
    if not m:
        phys = u
        k = 0
    else:
        k = int(m[0].group(1).replace(" ", ""))
        phys = u[m[-1].end():]
    phys = phys.replace("$", " ").strip()
    phys = re.sub(r"\s+", " ", phys)
    return k, phys


@dataclass
class Item:
    version: str        # v229 / v223
    subset: str
    idx: int            # position in the version file
    problemid: str
    key: str            # prompt key (hash of subset + normalized text)
    text: str
    unit_raw: str
    unit_phys: str
    pow10: int
    answer_number: float

    @property
    def gold(self) -> float:
        return self.answer_number * (10.0 ** self.pow10)

    @property
    def uid(self) -> str:
        return f"{self.version}/{self.subset}/{self.idx}"


def text_key(subset: str, text: str) -> str:
    return hashlib.sha1((subset + "||" + norm_text(text)).encode()).hexdigest()[:12]


def load_version(version: str) -> list[Item]:
    branch = VERSIONS[version]
    out = []
    for s in SUBSETS:
        for i, x in enumerate(json.loads((DATA / branch / f"{s}.json").read_text())):
            k, phys = split_unit(x["unit"])
            out.append(Item(version, s, i, x["problemid"].strip(), text_key(s, x["problem_text"]),
                            x["problem_text"], x["unit"], phys, k,
                            float(x["answer_number"].replace(",", ""))))
    return out


def prompt_units() -> dict[str, dict]:
    """Distinct prompts across both versions: key -> {subset, text, unit_phys}.

    If the same text appears with different physical units across versions, the v223 (current)
    unit is used; this never happens in the chemistry files (checked in prepare step)."""
    keys: dict[str, dict] = {}
    for v in ("v229", "v223"):
        for it in load_version(v):
            keys[it.key] = {"subset": it.subset, "text": it.text, "unit_phys": it.unit_phys}
    return keys


# ---------------------------------------------------------------- answer parsing
_NUM = r"[-+−]?\s*(?:\d+(?:[.,]\d+)*(?:\.\d*)?|\.\d+)(?:\s*[eE]\s*[-+−]?\s*\d+)?"


def parse_number(s: str) -> float | None:
    """Parse a number possibly written as '1.23 \\times 10^{-5}', '1.23e-5', '-273.15 K', '5,400'."""
    if s is None:
        return None
    t = s.replace("$", " ").replace("\\!", "").replace("\\,", "").replace("\\;", " ").replace("~", " ")
    t = t.replace("−", "-").replace("\\left", "").replace("\\right", "")
    t = re.sub(r"\\(?:text|mathrm|operatorname|mathbf)\s*\{([^{}]*)\}", r" \1 ", t)
    t = t.replace("\\approx", " ").replace("\\sim", " ").replace("≈", " ")
    t = t.replace("\\cdot", "×").replace("\\times", "×").replace("*", "×").replace("x 10", "× 10")
    t = t.strip()
    # \frac{a}{b}
    m = re.search(r"\\d?frac\s*\{\s*(" + _NUM + r")\s*\}\s*\{\s*(" + _NUM + r")\s*\}", t)
    if m:
        try:
            return float(_clean(m.group(1))) / float(_clean(m.group(2)))
        except (ValueError, ZeroDivisionError):
            pass
    exp_pat = r"10\s*\^\s*\{?\s*([-+]?\s*\d+(?:\.\d+)?)\s*\}?"
    m = re.search(r"(" + _NUM + r")\s*×\s*" + exp_pat, t)
    if m:
        try:
            return float(_clean(m.group(1))) * 10 ** float(m.group(2).replace(" ", ""))
        except (ValueError, OverflowError):
            pass
    m = re.match(r"\s*" + exp_pat, t)
    if m:
        try:
            return 10 ** float(m.group(1).replace(" ", ""))
        except (ValueError, OverflowError):
            pass
    m = re.search(_NUM, t)
    if not m:
        return None
    try:
        return float(_clean(m.group(0)))
    except ValueError:
        return None


def _clean(x: str) -> str:
    x = x.replace(" ", "").replace("−", "-")
    # thousands separators: 5,400 or 1,234,567 -> remove; decimal comma 1,5 -> 1.5 (rare)
    if re.fullmatch(r"[-+]?\d{1,3}(,\d{3})+(\.\d*)?([eE][-+]?\d+)?", x):
        x = x.replace(",", "")
    else:
        x = x.replace(",", ".")
    return x


def last_boxed(text: str) -> str | None:
    idx = text.rfind("\\boxed")
    if idx < 0:
        idx = text.rfind("\\fbox")
        if idx < 0:
            return None
    i = text.find("{", idx)
    if i < 0:
        return None
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
    return None


def parse_nl_answer(text: str) -> float | None:
    if not text:
        return None
    b = last_boxed(text)
    if b is not None:
        if "=" in b:
            b = b.split("=")[-1]
        v = parse_number(b)
        if v is not None:
            return v
    m = list(re.finditer(r"answer is(?: therefore)?[:\s]*([^\n]+)", text, flags=re.I))
    if m:
        return parse_number(m[-1].group(1))
    return None


def isclose(a: float | None, b: float | None, tol: float = REL_TOL) -> bool:
    if a is None or b is None or not (math.isfinite(a) and math.isfinite(b)):
        return False
    return math.isclose(a, b, rel_tol=tol, abs_tol=0.0) or (a == b)


def score(pred: float | None, it: Item) -> bool:
    if isclose(pred, it.gold):
        return True
    if it.pow10 != 0 and isclose(pred, it.answer_number):
        return True
    return False


def score_how(pred: float | None, it: Item) -> str:
    if isclose(pred, it.gold):
        return "full"
    if it.pow10 != 0 and isclose(pred, it.answer_number):
        return "scaled"
    return "wrong"
