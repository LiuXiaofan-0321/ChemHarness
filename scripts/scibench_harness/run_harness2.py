"""H3: structure-level self-consistency with execution and disagreement-triggered escalation (SciBench chemistry).

Per item and run seed s (all LLM calls are counted, cached or not):
  A  structure call (v3 prompt: typed structure + numeric operators, T=0, seed s) -> trusted values -> sandbox ->
     exact checks -> one targeted repair if a hard check (or the magnitude check) fails            [1 call, +repair]
  B  chain-of-thought call (the E6 direct-CoT prompt, T=0, seed s; shared with the direct baseline)   [1 call]
  if A and B agree within 5 %: answer = executed structure value. Otherwise escalate:
  C  second structure sample (T=0.7, seed 1000+s) -> executed value                               [1 call, +repair]
  if any two of {A, B, C} agree: majority. Otherwise:
  D  second chain-of-thought sample (T=0.7, seed 1000+s)                                          [1 call]
  if any two of {A, B, C, D} agree: majority (ties -> the pair containing an executed value); otherwise FALLBACK.
The FALLBACK rule and the agreement tolerance are design choices frozen on the dev split (see analyze2.py).

--split dev   : the 43 `*_sol.json` items; with --collect-all every item gets all four views so that the policy
                can be evaluated offline (adaptive call counts are recomputed by the analysis).
--split test  : the 242 distinct test prompts (229-item and 223-item versions); adaptive calls only.

Usage: python scripts/scibench_harness/run_harness2.py --model gpt-6-luna --split dev --seeds 0 --collect-all
       python scripts/scibench_harness/run_harness2.py --model gpt-6-luna --split test --seeds 0 1
Writes runs/raw/scibench_harness/<model>/h3_<split>.jsonl (records are merged with an existing file by (key, seed)).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sbh import (RAW, dev_prompts, isclose, mt, parse_nl_answer, prompt_units, read_jsonl, run_code,  # noqa: E402
                 stream_keys, usage_of, user_msg, write_jsonl)
from prompts2 import COT_SYS, REPAIR_HINT, REPAIR_USER, STRUCT_SYS_V3  # noqa: E402
from run_harness import HARD, last_json_block, report_text, template_of  # noqa: E402

from chemharness.llm import LLM  # noqa: E402
from chemharness.quantities import (Structure, autofill_constants, check_result, compile_program,  # noqa: E402
                                    latex_unit_to_pint, parse_program_output)

AGREE_TOL = 0.05


def agree(a, b, pow10: int = 0, tol: float = AGREE_TOL) -> bool:
    """Two answers agree if they are within tol, or differ exactly by the dataset's power-of-ten unit factor
    (SciBench shows the unit with its 10^k stripped and the official scorer accepts both scalings)."""
    if a is None or b is None:
        return False
    if isclose(a, b, tol):
        return True
    if pow10:
        f = 10.0 ** pow10
        return isclose(a, b * f, tol) or isclose(a * f, b, tol)
    return False


def pow10_map() -> dict[str, int]:
    from sbh import load_version
    out = {}
    for v in ("v229", "v223"):
        for it in load_version(v):
            out[it.key] = it.pow10
    return out
STRUCT_TOKENS = 3500
COT_TOKENS = 3000   # the E6 direct arm used 3000 on GLM and mt() -> 8000 on GPT; identical params => cache sharing


def parse_structure(text: str, unit_pint: str):
    d = last_json_block(text or "")
    if d is None:
        return None, "bad_json: reply contains no parsable JSON object"
    try:
        st = Structure.from_json(d)
    except ValueError as e:
        return None, f"bad_json: {e}"
    st.target_unit = unit_pint
    st.autofilled = autofill_constants(st)
    return st, None


def evaluate(st: Structure) -> dict:
    """Trusted-source evaluation in the sandbox plus the model-value ablation (no cross/independent check here)."""
    out = {}
    for tag, mv in (("trusted", False), ("model", True)):
        prog = compile_program(st, use_model_values=mv)
        r = run_code(prog, timeout=60)
        po = parse_program_output(r["stdout"]) if r["ok"] else {"ok": False, "error": "sandbox_error",
                                                                 "message": (r["stderr"] or "")[-300:]}
        v = check_result(st, po, independent=None)
        v_nosign = check_result(st, po, independent=None, apply_sign_rule=False)
        out[tag] = {"value": v.value, "raw": v.raw_value, "value_nosign": v_nosign.value, "sign_flipped": v.sign_flipped,
                    "failures": v.failures, "messages": v.messages, "dims": po.get("dims"), "units_raw": po.get("units_raw")}
    return out


def attempt(text: str, unit_pint: str) -> dict:
    st, err = parse_structure(text, unit_pint)
    if st is None:
        return {"structure": None, "text": (text or "")[-600:],
                "trusted": {"value": None, "failures": ["bad_json"], "messages": [err]},
                "model": {"value": None, "failures": ["bad_json"], "messages": [err]}}
    ev = evaluate(st)
    ev["structure"] = st.raw
    ev["kind"] = st.kind
    ev["estimate"] = st.estimate
    ev["n_tabulated"] = sum(1 for g in st.given if str(g.get("from", "")).lower().startswith("tab"))
    ops = [op for op in ("integrate(", "nsolve(", "nsum(", "deriv(", "eigvals(", "minimize(", "maximize(")
           if any(op in str(s.get("expr", "")) for s in st.steps) or op in st.target_expr]
    ev["operators"] = ops
    ev["template"] = template_of(st)
    ev["autofilled"] = list(getattr(st, "autofilled", []))
    return ev


def structure_view(llm: LLM, model: str, umsg: str, unit_pint: str, seed: int, temperature: float, rec: dict,
                   stage: str) -> dict:
    """One structure call with at most one targeted repair. Returns {attempt0, repair, value, calls}."""
    max_tokens = mt(model, STRUCT_TOKENS)
    msgs = [{"role": "system", "content": STRUCT_SYS_V3}, {"role": "user", "content": umsg}]
    r0 = llm.chat(model, msgs, tag="sb2_struct", max_tokens=max_tokens, temperature=temperature, seed=seed)
    rec["calls"].append({"stage": stage, "usage": usage_of(r0), "cached": r0.cached, "error": r0.error})
    view = {"attempt0": None, "repair": None, "value": None, "value_nosign": None, "value_model": None}
    if r0.error:
        view["attempt0"] = {"error": r0.error}
        return view
    a0 = attempt(r0.text, unit_pint)
    view["attempt0"] = a0
    f0, m0 = a0["trusted"]["failures"], a0["trusted"]["messages"]
    fl = [(f, m) for f, m in zip(f0, m0) if f in HARD or f == "magnitude"]
    final = a0
    if fl:
        rep = report_text([f for f, _ in fl], [m for _, m in fl]) + "\n" + REPAIR_HINT
        struct_json = json.dumps(a0.get("structure"), ensure_ascii=False, indent=1) if a0.get("structure") else a0.get("text", "")
        rmsgs = msgs + [{"role": "assistant", "content": r0.text},
                        {"role": "user", "content": REPAIR_USER.format(report=rep, structure=struct_json)}]
        r1 = llm.chat(model, rmsgs, tag="sb2_repair", max_tokens=max_tokens, temperature=temperature, seed=seed)
        rec["calls"].append({"stage": stage + "_repair", "usage": usage_of(r1), "cached": r1.cached, "error": r1.error})
        if r1.error:
            view["repair"] = {"error": r1.error}
        else:
            a1 = attempt(r1.text, unit_pint)
            a1["report"] = rep
            view["repair"] = a1
            if (a1.get("trusted") or {}).get("value") is not None:
                final = a1
    tr = final.get("trusted") or {}
    view["value"] = tr.get("value")
    view["value_nosign"] = tr.get("value_nosign")
    view["value_model"] = (final.get("model") or {}).get("value")
    view["failures"] = tr.get("failures", [])
    view["repaired"] = bool(fl)
    view["clean"] = tr.get("value") is not None and not tr.get("failures")
    return view


def cot_view(llm: LLM, model: str, umsg: str, seed: int, temperature: float, rec: dict, stage: str) -> dict:
    msgs = [{"role": "system", "content": COT_SYS}, {"role": "user", "content": umsg}]
    r = llm.chat(model, msgs, tag="sb2_cot", max_tokens=mt(model, COT_TOKENS), temperature=temperature, seed=seed)
    rec["calls"].append({"stage": stage, "usage": usage_of(r), "cached": r.cached, "error": r.error})
    if r.error:
        return {"error": r.error, "value": None}
    return {"value": parse_nl_answer(r.text), "tail": (r.text or "")[-300:]}


def majority(cands: list[tuple[str, float | None]], pow10: int = 0) -> tuple[float | None, str | None, int]:
    """Value supported by the most agreeing candidates (>= 2); ties -> first candidate in list order (executed first).
    Returns (value, winner-name, support)."""
    best, who, bestn = None, None, 1
    for name, v in cands:
        if v is None:
            continue
        n = sum(1 for _, w in cands if agree(v, w, pow10))
        if n > bestn:
            best, who, bestn = v, name, n
    return best, who, bestn


def decide(rec: dict, fallback: str = "struct_clean_else_cot") -> dict:
    """Frozen decision policy over the recorded views. Also returns the adaptive call list it would have used."""
    A, B = rec["struct0"], rec["cot0"]
    k = rec.get("pow10", 0) or 0
    v1, c1 = A.get("value"), B.get("value")
    stages = ["struct0", "cot0"]
    if agree(v1, c1, k):
        return {"pred": v1, "route": "agree", "stages": stages}
    C = rec.get("struct1")
    if C is None:
        return {"pred": None, "route": "missing_struct1", "stages": stages}
    stages.append("struct1")
    v2 = C.get("value")
    val, who, n = majority([("struct0", v1), ("struct1", v2), ("cot0", c1)], k)
    if n >= 2:
        return {"pred": val, "route": f"vote3:{who}", "stages": stages}
    D = rec.get("cot1")
    if D is None:
        return {"pred": None, "route": "missing_cot1", "stages": stages}
    stages.append("cot1")
    c2 = D.get("value")
    val, who, n = majority([("struct0", v1), ("struct1", v2), ("cot0", c1), ("cot1", c2)], k)
    if n >= 2:
        return {"pred": val, "route": f"vote4:{who}", "stages": stages}
    # no two views agree
    if fallback == "cot":
        pred, who = c1, "cot0"
    elif fallback == "struct":
        pred, who = v1, "struct0"
    else:  # struct_clean_else_cot: an executed structure that passed every exact check, else the CoT answer
        if A.get("clean"):
            pred, who = v1, "struct0"
        elif C.get("clean"):
            pred, who = v2, "struct1"
        else:
            pred, who = c1, "cot0"
        if pred is None:
            pred, who = next(((v, nm) for nm, v in (("cot0", c1), ("struct0", v1), ("struct1", v2), ("cot1", c2)) if v is not None), (None, None))
    return {"pred": pred, "route": f"fallback:{who}", "stages": stages}


TEMPLATE_HINT = (
    "\n\nVerified equation templates from worked examples of the same quantity type (each was executed and matched the "
    "example's reference answer; they contain structure only, no numbers of this problem):\n{templates}"
)


class DevTemplates:
    """Prop.1-respecting memory: typed structures written for the 43 dev items that, executed with trusted values,
    matched the dev reference answer. Retrieved for a test prompt by equal target dimensionality and TF-IDF similarity
    (top-2, cosine >= 0.15). Zero extra calls at test time; the test items never enter the memory."""

    def __init__(self, model: str, test_prompts: dict[str, dict]):
        from sbh import Retriever, dev_prompts, load_dev, read_jsonl, score
        import pint
        ureg = pint.UnitRegistry()

        def dim(unit_pint: str) -> str:
            try:
                return str(ureg.parse_units(unit_pint).dimensionality) if unit_pint else "dimensionless"
            except Exception:
                return "?"
        dev = {it.key: it for it in load_dev()}
        dp = dev_prompts()
        self.templates: dict[str, tuple[str, str]] = {}
        for r in read_jsonl(RAW / model.replace(":", "_") / "h3_dev.jsonl"):
            a = (r["struct0"].get("repair") if (r["struct0"].get("repair") or {}).get("template") and (r["struct0"]["repair"].get("trusted") or {}).get("value") is not None
                 else r["struct0"].get("attempt0")) or {}
            if r["key"] in dev and score(r["struct0"].get("value"), dev[r["key"]]) and a.get("template"):
                self.templates[r["key"]] = (dim(r["unit_pint"]), a["template"])
        self.retr = Retriever({**test_prompts, **dp})
        self.dim = dim

    def for_prompt(self, key: str, unit_pint: str) -> list[str]:
        d = self.dim(unit_pint)
        cands = [k for k, (dd, _) in self.templates.items() if dd == d]
        return [self.templates[c][1] for c, _ in self.retr.top(key, cands, k=2, min_sim=0.15)]


def solve_item(llm: LLM, model: str, key: str, p: dict, seed: int, collect_all: bool, pow10: int = 0,
               templates: list[str] | None = None) -> dict:
    unit_pint = latex_unit_to_pint(p["unit_phys"])
    umsg = user_msg(p)
    rec = {"key": key, "seed": seed, "unit_pint": unit_pint, "pow10": pow10, "calls": [], "n_templates": len(templates or [])}
    smsg = umsg + (TEMPLATE_HINT.format(templates="\n".join(f"- {t}" for t in templates)) if templates else "")
    rec["struct0"] = structure_view(llm, model, smsg, unit_pint, seed, 0.0, rec, "struct0")
    rec["cot0"] = cot_view(llm, model, umsg, seed, 0.0, rec, "cot0")
    v1, c1 = rec["struct0"].get("value"), rec["cot0"].get("value")
    if collect_all or not agree(v1, c1, pow10):
        rec["struct1"] = structure_view(llm, model, smsg, unit_pint, 1000 + seed, 0.7, rec, "struct1")
        v2 = rec["struct1"].get("value")
        _, _, n = majority([("struct0", v1), ("struct1", v2), ("cot0", c1)], pow10)
        if collect_all or n < 2:
            rec["cot1"] = cot_view(llm, model, umsg, 1000 + seed, 0.7, rec, "cot1")
    d = decide(rec)
    rec.update(pred=d["pred"], route=d["route"], stages_used=d["stages"])
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--split", default="dev", choices=["dev", "test"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0])
    ap.add_argument("--collect-all", action="store_true", help="dev only: fetch all four views for every item")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--every", type=int, default=1, help="test only: a fixed stratified subset (every k-th prompt in stream order)")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--tag", default="", help="suffix for the output file (prompt / variant experiments on dev)")
    ap.add_argument("--templates", default="none", choices=["none", "dev"],
                    help="dev: prepend verified dev-item equation templates (test split only; output file h3_test_tmpl.jsonl)")
    args = ap.parse_args()
    if args.templates == "dev" and not args.tag:
        args.tag = "tmpl"
    if args.split == "dev":
        from sbh import load_dev
        prompts = dev_prompts()
        keys = list(prompts)
        p10 = {it.key: it.pow10 for it in load_dev()}
    else:
        prompts = prompt_units()
        keys = stream_keys()
        p10 = pow10_map()
    if args.limit:
        keys = keys[: args.limit]
    if args.every > 1:
        keys = keys[:: args.every]
        if not args.tag:
            args.tag = f"every{args.every}"
    llm = LLM()
    tmpl = DevTemplates(args.model, prompts) if (args.templates == "dev" and args.split == "test") else None
    out = RAW / args.model.replace(":", "_") / f"h3_{args.split}{('_' + args.tag) if args.tag else ''}.jsonl"
    old = {(r["key"], r["seed"]): r for r in read_jsonl(out)}
    jobs = [(k, s) for s in args.seeds for k in keys]
    t0 = time.time()
    done: dict[tuple, dict] = {}

    def save():
        merged = dict(old)
        merged.update(done)
        write_jsonl(out, [merged[k] for k in sorted(merged, key=lambda x: (x[1], x[0]))])

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(solve_item, llm, args.model, k, prompts[k], s, args.collect_all and args.split == "dev", p10.get(k, 0),
                            tmpl.for_prompt(k, latex_unit_to_pint(prompts[k]["unit_phys"])) if tmpl else None): (k, s)
                for k, s in jobs}
        for i, f in enumerate(futs):
            r = f.result()
            done[(r["key"], r["seed"])] = r
            if (i + 1) % 20 == 0 or i + 1 == len(jobs):
                print(f"  h3 {args.split} {i+1}/{len(jobs)} calls={sum(len(x['calls']) for x in done.values())} ({time.time()-t0:.0f}s)", flush=True)
                save()
    save()
    n_err = sum(1 for r in done.values() if any(c.get("error") for c in r["calls"]))
    routes = {}
    for r in done.values():
        routes[r["route"].split(":")[0]] = routes.get(r["route"].split(":")[0], 0) + 1
    print(f"done {len(done)} records -> {out}; api_errors={n_err}; routes={routes}; "
          f"calls/item={sum(len(r['calls']) for r in done.values())/max(1,len(done)):.2f} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
