#!/usr/bin/env python
"""Score the answer letter of every prompt with a frozen open LLM (one forward pass per prompt, no generation).

For each prompt (chat messages ending in "Answer with the letter of that option only"), the chat template is applied
with the generation prompt (Qwen3: thinking disabled), and the next-token log-probabilities of the option letters are
read from the last position. A letter's log-probability is the log-sum-exp over its single-token variants ("A", " A").

Output: one JSON line per prompt {"pid", "lp": [log p(letter_k)], "mass": sum_k p(letter_k), "top": [token, logp],
"ntok"}; resumable (prompts already in --out are skipped). A sidecar <out>.meta.json records the model revision,
library versions, GPU and the input sha256.

Usage
  python score_options.py --model Qwen/Qwen3-8B --prompts plugin_inputs/prompts.jsonl --out out/scores__qwen3-8b.jsonl
  python score_options.py --model meta-llama/Llama-3.1-8B-Instruct --prompts ... --out ... --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import sys
import time

import torch
import transformers
from transformers import AutoModelForCausalLM, AutoTokenizer

LETTERS = [chr(ord("A") + i) for i in range(26)] + [chr(ord("a") + i) for i in range(26)]


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def letter_ids(tok) -> dict:
    ids = {}
    for L in LETTERS:
        v = set()
        for s in (L, " " + L):
            t = tok.encode(s, add_special_tokens=False)
            if len(t) == 1:
                v.add(t[0])
        if not v:
            sys.exit(f"letter {L!r} is not a single token for this tokenizer")
        ids[L] = sorted(v)
    flat = [i for L in LETTERS for i in ids[L]]
    assert len(flat) == len(set(flat)), "two letters share a token id"
    return ids


def family_of(model_name: str, config) -> str:
    mt = getattr(config, "model_type", "")
    if mt.startswith("qwen3"):
        return "qwen3"
    if mt == "llama":
        return "llama"
    sys.exit(f"unsupported model_type {mt!r} (expected qwen3 or llama)")


def render(tok, messages, family: str) -> str:
    kw = {"enable_thinking": False} if family == "qwen3" else {}
    return tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, **kw)


def load(model_name: str, dtype: str):
    tok = AutoTokenizer.from_pretrained(model_name)
    try:                                               # transformers >= 5 names the argument `dtype`
        model = AutoModelForCausalLM.from_pretrained(model_name, dtype=getattr(torch, dtype), attn_implementation="sdpa")
    except TypeError:
        model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=getattr(torch, dtype),
                                                     attn_implementation="sdpa")
    model.to("cuda").eval()
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    return tok, model


@torch.inference_mode()
def score_batch(model, batch_ids: list, pad_id: int, lid: dict, ns: list) -> list:
    """Left-padded forward pass; logits of the last position only (the lm_head is applied to one position)."""
    T = max(len(x) for x in batch_ids)
    ids = torch.full((len(batch_ids), T), pad_id, dtype=torch.long)
    mask = torch.zeros((len(batch_ids), T), dtype=torch.long)
    for i, x in enumerate(batch_ids):
        ids[i, T - len(x):] = torch.tensor(x)
        mask[i, T - len(x):] = 1
    pos = (mask.cumsum(1) - 1).clamp(min=0)
    ids, mask, pos = ids.cuda(), mask.cuda(), pos.cuda()
    h = model.model(input_ids=ids, attention_mask=mask, position_ids=pos, use_cache=False).last_hidden_state[:, -1]
    logp = torch.log_softmax(model.lm_head(h).float(), dim=-1)
    top_lp, top_id = logp.max(-1)
    out = []
    for i, n in enumerate(ns):
        lp = [float(torch.logsumexp(logp[i, lid[L]], 0)) for L in LETTERS[:n]]
        out.append({"lp": lp, "mass": float(sum(math.exp(x) for x in lp)), "top_id": int(top_id[i]),
                    "top_lp": float(top_lp[i])})
    return out


def batches(order: list, lengths: list, max_tokens: int, max_bs: int):
    b, T = [], 0
    for i in order:
        T2 = max(T, lengths[i])
        if b and (T2 * (len(b) + 1) > max_tokens or len(b) >= max_bs):
            yield b
            b, T2 = [], lengths[i]
        b.append(i)
        T = T2
    if b:
        yield b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="HF id or local directory")
    ap.add_argument("--prompts", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--max-batch-tokens", type=int, default=32768)
    ap.add_argument("--max-batch-size", type=int, default=32)
    ap.add_argument("--selftest", action="store_true", help="check tokenisation, template and batching on 8 prompts")
    ap.add_argument("--shortest-first", action="store_true", help="process the shortest prompts first (to split a run "
                    "between two machines that start from opposite ends; merge by pid)")
    args = ap.parse_args()

    rows = [json.loads(l) for l in open(args.prompts)]
    tok, model = load(args.model, args.dtype)
    fam = family_of(args.model, model.config)
    lid = letter_ids(tok)
    texts = [render(tok, r["messages"], fam) for r in rows]
    enc = [tok(t, add_special_tokens=False)["input_ids"] for t in texts]
    lengths = [len(x) for x in enc]
    print(f"[info] {len(rows)} prompts; tokens mean {sum(lengths) / len(lengths):.0f}, max {max(lengths)}; "
          f"family {fam}; GPU {torch.cuda.get_device_name(0)}", flush=True)

    if args.selftest:
        print("[selftest] template tail of the first prompt:\n" + texts[0][-300:].replace("\n", "\\n"))
        pick = sorted(range(len(rows)), key=lambda i: lengths[i])
        pick = [pick[0], pick[len(pick) // 4], pick[len(pick) // 2], pick[-1]] + list(range(4))
        single = [score_batch(model, [enc[i]], tok.pad_token_id, lid, [rows[i]["n"]])[0] for i in pick]
        batch = score_batch(model, [enc[i] for i in pick], tok.pad_token_id, lid, [rows[i]["n"] for i in pick])
        worst = 0.0
        for i, s, b in zip(pick, single, batch):
            d = max(abs(x - y) for x, y in zip(s["lp"], b["lp"]))
            worst = max(worst, d)
            best = max(range(len(s["lp"])), key=lambda k: s["lp"][k])
            print(f"[selftest] pid={rows[i]['pid'][-20:]} ntok={lengths[i]} n={rows[i]['n']} letter mass={s['mass']:.3f} "
                  f"argmax={LETTERS[best]} top token={tok.decode([s['top_id']])!r} batch-vs-single max|dlogp|={d:.3f}")
        ok = worst < 0.25 and min(s["mass"] for s in single) > 0.5
        print(f"[selftest] {'PASS' if ok else 'CHECK'}: max batch difference {worst:.3f} (bf16 noise is ~0.01-0.1), "
              f"min letter mass {min(s['mass'] for s in single):.3f}")
        return

    done = set()
    if os.path.exists(args.out):
        done = {json.loads(l)["pid"] for l in open(args.out)}
    todo = [i for i in range(len(rows)) if rows[i]["pid"] not in done]
    order = sorted(todo, key=lambda i: lengths[i] if args.shortest_first else -lengths[i])
    meta = {"model": args.model, "revision": getattr(model.config, "_commit_hash", None), "family": fam,
            "dtype": args.dtype, "torch": torch.__version__, "transformers": transformers.__version__,
            "python": platform.python_version(), "gpu": torch.cuda.get_device_name(0),
            "prompts_sha256": sha256(args.prompts), "letter_token_ids": lid, "n_prompts": len(rows)}
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out + ".meta.json", "w") as f:
        json.dump(meta, f, indent=1)
    t0, k = time.time(), 0
    mt, mb = args.max_batch_tokens, args.max_batch_size
    with open(args.out, "a") as f:
        queue = list(batches(order, lengths, mt, mb))
        while queue:
            b = queue.pop(0)
            try:
                res = score_batch(model, [enc[i] for i in b], tok.pad_token_id, lid, [rows[i]["n"] for i in b])
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache()
                if len(b) == 1:
                    raise
                queue = [b[: len(b) // 2], b[len(b) // 2:]] + queue
                continue
            for i, r in zip(b, res):
                f.write(json.dumps({"pid": rows[i]["pid"], "lp": r["lp"], "mass": r["mass"],
                                    "top": [tok.decode([r["top_id"]]), r["top_lp"]], "ntok": lengths[i]}) + "\n")
            f.flush()
            k += len(b)
            if k % 500 < len(b):
                el = time.time() - t0
                print(f"[run] {k}/{len(todo)} prompts, {el / 60:.1f} min, ETA {(len(todo) - k) * el / k / 60:.1f} min",
                      flush=True)
    print(f"[done] {len(todo)} prompts in {(time.time() - t0) / 60:.1f} min -> {args.out}")


if __name__ == "__main__":
    main()
