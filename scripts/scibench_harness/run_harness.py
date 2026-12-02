"""Structure harness on SciBench chemistry: the model writes a typed, unit-annotated structure; trusted sources
supply constants/molar masses/unit conversion; the sandbox evaluates; exact checks trigger a targeted repair.

Per prompt key and seed s (T=0, seeds 0,1,2 = independent API calls):
  attempt0 : structure call                      -> sandbox -> checks (independent = E6 direct-CoT answer, same seed)
  repair1  : if hard failures or magnitude flag  -> repair call with report (no cross-check info)   [H1]
  repair2  : if also/only the cross flag         -> repair call with report incl. cross info         [H2]
             (identical report text => identical cached call, so repair2 costs only on cross-flagged items)
Every structure is also evaluated with the model's own constant / molar-mass values (ablation, no extra call).

Variant `tmpl` adds a Prop.1-respecting memory of verified equation templates (streaming order, admitted only when
all exact checks pass and the value agrees with the independent chain-of-thought answer).

Usage: python scripts/scibench_harness/run_harness.py --model glm-4.7 [--runs 3] [--variant base|tmpl] [--limit N]
Writes runs/raw/scibench_harness/<model>/harness_<variant>.jsonl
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
from sbh import (MAX_WORKERS, mt, RAW, Retriever, load_direct, prompt_units, run_code, stream_keys,  # noqa: E402
                    usage_of, user_msg, write_jsonl)
from prompts import REPAIR_HINT, REPAIR_USER, STRUCT_SYS, STRUCT_SYS_V2, TEMPLATE_HINT  # noqa: E402
import re  # noqa: E402

from chemharness.llm import LLM, extract_json  # noqa: E402
from chemharness.quantities import (Structure, autofill_constants, check_result, compile_program,  # noqa: E402
                                    latex_unit_to_pint, parse_program_output)

HARD = {"unknown_constant", "unknown_unit", "bad_given", "bad_formula", "undefined_symbol", "dimension_in_step",
        "offset_unit", "eval_error", "dimension_mismatch", "not_scalar", "non_finite", "internal", "no_output",
        "bad_json", "sandbox_error"}
MAX_TOKENS = 2500


def evaluate(st: Structure, independent: float | None) -> dict:
    """Sandbox-evaluate a structure with trusted values and with model values; return a serialisable record."""
    out = {}
    for tag, mv in (("trusted", False), ("model", True)):
        prog = compile_program(st, use_model_values=mv)
        r = run_code(prog, timeout=30)
        po = parse_program_output(r["stdout"]) if r["ok"] else {"ok": False, "error": "sandbox_error",
                                                                 "message": (r["stderr"] or "")[-300:]}
        v = check_result(st, po, independent=independent)
        v_nosign = check_result(st, po, independent=independent, apply_sign_rule=False)
        out[tag] = {"value": v.value, "raw": v.raw_value, "value_nosign": v_nosign.value, "sign_flipped": v.sign_flipped,
                    "failures": v.failures, "messages": v.messages, "dims": po.get("dims"), "units_raw": po.get("units_raw")}
    return out


def last_json_block(text: str) -> dict | None:
    """The last ```json fenced block (v2 replies start with a derivation that may contain braces)."""
    blocks = re.findall(r"```(?:json|JSON)?\s*\n(\{.*?\})\s*```", text or "", flags=re.S)
    for b in reversed(blocks):
        try:
            return json.loads(b)
        except json.JSONDecodeError:
            d = extract_json(b)
            if d is not None:
                return d
    return extract_json(text or "")


def parse_structure(text: str, unit_pint: str) -> tuple[Structure | None, str | None]:
    d = last_json_block(text or "")
    if d is None:
        return None, "bad_json: reply contains no parsable JSON object"
    try:
        st = Structure.from_json(d)
    except ValueError as e:
        return None, f"bad_json: {e}"
    st.target_unit = unit_pint  # the requested unit is set by the harness, not the model
    st.autofilled = autofill_constants(st)
    return st, None


def report_text(failures: list[str], messages: list[str]) -> str:
    return "\n".join(f"- [{f}] {m}" for f, m in zip(failures, messages)) or "- (none)"


def template_of(st: Structure) -> str:
    g = ", ".join(f"{x['symbol']} [{x.get('unit') or '1'}]" for x in st.given)
    c = ", ".join(str(x.get("name")) for x in st.constants)
    s = "; ".join(f"{x['symbol']} = {x['expr']}" for x in st.steps)
    return f"target {st.target_expr} [{st.target_unit}], kind {st.kind}; given: {g}; constants: {c}; steps: {s}"


PROMPTS = {"v1": (STRUCT_SYS, 2500), "v2": (STRUCT_SYS_V2, 3500)}
PROMPT_VERSION = "v2"


def solve_one(llm: LLM, model: str, key: str, p: dict, seed: int, direct: dict, templates: list[str]) -> dict:
    sys_prompt, max_tokens = PROMPTS[PROMPT_VERSION]
    max_tokens = mt(model, max_tokens)
    unit_pint = latex_unit_to_pint(p["unit_phys"])
    dr = direct.get((key, seed))
    ind = dr.get("pred") if dr else None
    umsg = user_msg(p)
    if templates:
        umsg += TEMPLATE_HINT.format(templates="\n".join(f"- {t}" for t in templates))
    msgs = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": umsg}]
    rec = {"key": key, "seed": seed, "unit_pint": unit_pint, "direct_pred": ind, "n_templates": len(templates), "prompt": PROMPT_VERSION,
           "calls": [], "attempt0": None, "repair1": None, "repair2": None}
    r0 = llm.chat(model, msgs, tag="sb_struct", max_tokens=max_tokens, temperature=0.0, seed=seed)
    rec["calls"].append({"stage": "attempt0", "usage": usage_of(r0), "cached": r0.cached, "error": r0.error})
    if r0.error:
        rec["attempt0"] = {"error": r0.error}
        return rec

    def attempt(text: str) -> dict:
        st, err = parse_structure(text, unit_pint)
        if st is None:
            return {"structure": None, "text": (text or "")[-600:], "trusted": {"value": None, "failures": ["bad_json"], "messages": [err]},
                    "model": {"value": None, "failures": ["bad_json"], "messages": [err]}}
        ev = evaluate(st, ind)
        ev["structure"] = st.raw
        ev["kind"] = st.kind
        ev["estimate"] = st.estimate
        ev["n_tabulated"] = sum(1 for g in st.given if str(g.get("from", "")).lower().startswith("tab"))
        ev["template"] = template_of(st)
        ev["autofilled"] = list(getattr(st, "autofilled", []))
        ev["unit_policy"] = (ev["trusted"].get("failures") and "requested_unit_inconsistent" in ev["trusted"]["failures"]) and "declared" or "requested"
        return ev

    a0 = attempt(r0.text)
    rec["attempt0"] = a0
    f0, m0 = a0["trusted"]["failures"], a0["trusted"]["messages"]
    struct_json = json.dumps(a0.get("structure"), ensure_ascii=False, indent=1) if a0.get("structure") else a0.get("text", "")

    def repair(stage: str, keep: set[str]) -> dict | None:
        fl = [(f, m) for f, m in zip(f0, m0) if f in keep]
        if not fl:
            return None
        rep = report_text([f for f, _ in fl], [m for _, m in fl])
        if PROMPT_VERSION != "v1":
            rep += "\n" + REPAIR_HINT
        rmsgs = msgs + [{"role": "assistant", "content": r0.text},
                        {"role": "user", "content": REPAIR_USER.format(report=rep, structure=struct_json)}]
        r1 = llm.chat(model, rmsgs, tag="sb_repair", max_tokens=max_tokens, temperature=0.0, seed=seed)
        rec["calls"].append({"stage": stage, "usage": usage_of(r1), "cached": r1.cached, "error": r1.error})
        if r1.error:
            return {"error": r1.error}
        a = attempt(r1.text)
        a["report"] = rep
        return a

    rec["repair1"] = repair("repair1", HARD | {"magnitude"})
    rec["repair2"] = repair("repair2", HARD | {"magnitude", "cross"})
    return rec


def final_value(rec: dict, stage: str = "repair1", field: str = "trusted", key: str = "value") -> float | None:
    """Policy: the repaired structure wins if it evaluates; otherwise attempt0's value (if any)."""
    a0 = rec.get("attempt0") or {}
    v0 = (a0.get(field) or {}).get(key)
    rp = rec.get(stage)
    if rp and not rp.get("error"):
        v1 = (rp.get(field) or {}).get(key)
        if v1 is not None:
            return v1
    return v0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--variant", default="base", choices=["base", "tmpl"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=MAX_WORKERS)
    ap.add_argument("--prompt", default="v2", choices=list(PROMPTS))
    args = ap.parse_args()
    global PROMPT_VERSION
    PROMPT_VERSION = args.prompt

    prompts = prompt_units()
    keys = stream_keys()
    if args.limit:
        keys = keys[: args.limit]
    direct = load_direct(args.model)
    llm = LLM()
    out = RAW / args.model.replace(":", "_") / (f"harness_{args.variant}.jsonl" if args.prompt == "v2" else f"harness_{args.variant}_{args.prompt}.jsonl")
    t0 = time.time()
    recs: list[dict] = []
    if args.variant == "base":
        jobs = [(k, s) for k in keys for s in range(args.runs)]
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = [pool.submit(solve_one, llm, args.model, k, prompts[k], s, direct, []) for k, s in jobs]
            for i, f in enumerate(futs):
                recs.append(f.result())
                if (i + 1) % 50 == 0:
                    print(f"  {i+1}/{len(jobs)} ({time.time()-t0:.0f}s)", flush=True)
                    write_jsonl(out, recs)
    else:
        retr = Retriever(prompts)
        for s in range(args.runs):
            memory: dict[str, tuple[str, str]] = {}   # key -> (dimensionality signature, template)
            i = 0
            while i < len(keys):
                chunk = keys[i:i + args.workers]
                def job(k):
                    unit_pint = latex_unit_to_pint(prompts[k]["unit_phys"])
                    cands = [c for c, (dim, _) in memory.items() if dim == unit_pint]
                    tops = retr.top(k, cands, k=2, min_sim=0.15)
                    return solve_one(llm, args.model, k, prompts[k], s, direct, [memory[c][1] for c, _ in tops])
                with ThreadPoolExecutor(max_workers=args.workers) as pool:
                    rs = list(pool.map(job, chunk))
                for r in rs:
                    recs.append(r)
                    # admission: all exact checks pass (incl. cross agreement) at the H2 stage
                    a = r.get("repair2") or r.get("attempt0") or {}
                    tr = a.get("trusted") or {}
                    if tr.get("value") is not None and not tr.get("failures") and a.get("template"):
                        memory[r["key"]] = (r["unit_pint"], a["template"])
                i += len(chunk)
                if (len(recs)) % 40 < args.workers:
                    print(f"  run {s}: {i}/{len(keys)} mem={len(memory)} ({time.time()-t0:.0f}s)", flush=True)
                    write_jsonl(out, recs)
    write_jsonl(out, recs)
    n_err = sum(1 for r in recs if (r.get("attempt0") or {}).get("error"))
    n_val = sum(1 for r in recs if final_value(r) is not None)
    print(f"done {len(recs)} records, api_errors={n_err}, with value (H1)={n_val} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
