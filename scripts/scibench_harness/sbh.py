"""Shared helpers for the SciBench harness scripts: data (via E6 common), stream order, direct-CoT lookup,
record IO and TF-IDF retrieval."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import importlib.util as _ilu  # noqa: E402


def _load(name: str, path: Path):
    spec = _ilu.spec_from_file_location(name, path)
    mod = _ilu.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_e6 = _load("e6_common", ROOT / "scripts" / "e6_scibench" / "common.py")
_sb = _load("e6_sandbox", ROOT / "scripts" / "e6_scibench" / "sandbox.py")
E6_RAW, Item, isclose, load_version, norm_text = _e6.RAW, _e6.Item, _e6.isclose, _e6.load_version, _e6.norm_text
parse_nl_answer, parse_number, prompt_units, score, score_how, split_unit = (
    _e6.parse_nl_answer, _e6.parse_number, _e6.prompt_units, _e6.score, _e6.score_how, _e6.split_unit)
extract_code, program_answer, run_code = _sb.extract_code, _sb.program_answer, _sb.run_code

RAW = ROOT / "runs" / "raw" / "scibench_harness"
RES = ROOT / "runs" / "results" / "scibench_harness"
MAX_WORKERS = 4

PREAMBLES = [r"Assume that all gases are perfect and that data refer to 298\.15 K unless otherwise stated\.",
             r"Assume all gases are perfect unless stated otherwise\.",
             r"Unless otherwise stated, thermodynamic data are for 298\.15 K\."]


def user_msg(p: dict) -> str:
    u = p["unit_phys"].strip()
    tail = f" The unit of the answer is {u}." if u else " The answer is a pure number (no unit)."
    return p["text"].strip() + tail


def stream_keys() -> list[str]:
    """Fixed streaming order over the union of prompts: the 229-item (paper) version in file order, then the
    prompts that only exist in the 223-item version. Memory arms process items in this order."""
    seen, out = set(), []
    for v in ("v229", "v223"):
        for it in load_version(v):
            if it.key not in seen:
                seen.add(it.key)
                out.append(it.key)
    return out


def load_direct(model: str) -> dict[tuple[str, int], dict]:
    """E6 direct-CoT records (key, seed) -> record, from runs/raw/e6/<model>/direct.jsonl."""
    p = E6_RAW / model.replace(":", "_") / "direct.jsonl"
    out = {}
    if p.exists():
        for line in p.open():
            r = json.loads(line)
            if not r.get("error"):
                out[(r["key"], r["seed"])] = r
    return out


def load_e6_arm(model: str, arm: str) -> dict[tuple[str, int], dict]:
    p = E6_RAW / model.replace(":", "_") / f"{arm}.jsonl"
    out = {}
    if p.exists():
        for line in p.open():
            r = json.loads(line)
            if not r.get("error"):
                out[(r["key"], r["seed"])] = r
    return out


def write_jsonl(path: Path, recs: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.open() if l.strip()]


def clean_text(t: str) -> str:
    t = norm_text(t)
    for p in PREAMBLES:
        t = re.sub(p, "", t)
    return t.strip()


class Retriever:
    """TF-IDF cosine retrieval over problem texts (fit on all prompts; only earlier admitted items are candidates)."""

    def __init__(self, prompts: dict[str, dict]):
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.keys = sorted(prompts)
        self.pos = {k: i for i, k in enumerate(self.keys)}
        X = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit_transform(
            [clean_text(prompts[k]["text"]) for k in self.keys])
        self.S = (X @ X.T).toarray()

    def top(self, key: str, candidates: list[str], k: int = 3, min_sim: float = 0.0) -> list[tuple[str, float]]:
        i = self.pos[key]
        sc = [(c, float(self.S[i, self.pos[c]])) for c in candidates if c != key]
        sc.sort(key=lambda x: -x[1])
        return [(c, s) for c, s in sc[:k] if s >= min_sim]


def usage_of(r) -> dict:
    return {"in": r.usage.get("prompt_tokens") or 0, "out": r.usage.get("completion_tokens") or 0}


def mt(model: str, default: int) -> int:
    """max_tokens: GPT models count hidden reasoning tokens, so give them at least 8000."""
    return max(default, 8000) if model.startswith(("gpt-", "o1", "o3", "o4", "openrouter/")) else default


# ---------------------------------------------------------------------------- dev split (SciBench *_sol.json)
DEV_BRANCH = "main"


def load_dev() -> list:
    """The 43 SciBench chemistry dev items (`*_sol.json`, with worked solutions). They are disjoint from the 229/223
    test prompts (checked: 0 shared prompt keys) and are the only items used for design decisions. Items carry the
    same fields as test items (`Item`) plus `.solution`; `key` is prefixed 'dev/' so it can never collide."""
    from pathlib import Path as _P
    out = []
    for s in _e6.SUBSETS:
        for i, x in enumerate(json.loads((_e6.DATA / DEV_BRANCH / f"{s}_sol.json").read_text())):
            k, phys = split_unit(x["unit"])
            it = Item("dev", s, i, x["problemid"].strip(), "dev/" + _e6.text_key(s, x["problem_text"]), x["problem_text"],
                      x["unit"], phys, k, float(str(x["answer_number"]).replace(",", "").strip()))
            it.solution = x.get("solution", "")
            out.append(it)
    return out


def dev_prompts() -> dict[str, dict]:
    return {it.key: {"subset": it.subset, "text": it.text, "unit_phys": it.unit_phys} for it in load_dev()}
