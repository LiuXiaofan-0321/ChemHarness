"""LLM clients for DeepSeek and Zhipu GLM with an on-disk cache and cost log.

Every call is keyed by (provider, model, messages, params). A cached answer is
returned without a network call, so repeated experiments (orders, seeds of the
ledger, ablations) cost nothing. Each record stores the model id that the
server reports, token usage and an estimated cost.

Keys are read from ~/.config/chemharness/secrets.env and never logged.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
CACHE_DB = ROOT / "cache" / "llm_cache.sqlite"
SECRETS = Path.home() / ".config" / "chemharness" / "secrets.env"

PROVIDERS = {
    "deepseek": {"base_url": "https://api.deepseek.com", "key": "DEEPSEEK_API_KEY", "max_workers": 64},
    "zhipu": {"base_url": "https://open.bigmodel.cn/api/paas/v4/", "key": "ZHIPU_API_KEY", "max_workers": 16},
    # Frontier models through their OpenAI-compatible endpoints. Add the key to
    # ~/.config/chemharness/secrets.env; a *_BASE_URL entry overrides the default endpoint.
    "openai": {"base_url": "https://api.openai.com/v1", "key": "OPENAI_API_KEY", "max_workers": 16},
    "anthropic": {"base_url": "https://api.anthropic.com/v1/", "key": "ANTHROPIC_API_KEY", "max_workers": 8},
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai/", "key": "GEMINI_API_KEY", "max_workers": 8},
    "openrouter": {"base_url": "https://openrouter.ai/api/v1", "key": "OPENROUTER_API_KEY", "max_workers": 16},
}
NATIVE_THINKING = ("deepseek", "zhipu")      # providers that take the thinking={type:...} extra body


def provider_of(name: str) -> str:
    """Route a model name to its provider. 'openrouter/<vendor>/<model>' forces OpenRouter."""
    if name.startswith("openrouter/"):
        return "openrouter"
    if name.startswith("deepseek"):
        return "deepseek"
    if name.startswith("glm"):
        return "zhipu"
    if name.startswith(("gpt-", "o1", "o3", "o4", "o5", "chatgpt")):
        return "openai"
    if name.startswith("claude"):
        return "anthropic"
    if name.startswith("gemini"):
        return "gemini"
    return "zhipu"

# USD per 1M tokens (input cache-miss, output). DeepSeek: off-peak prices from
# api-docs.deepseek.com (2026-12-01); peak is 2x. Zhipu prices are filled in
# from the pricing page when known; None means "not yet known".
_CNY = 1 / 7.2  # Zhipu prices are in RMB per 1M tokens (docs.bigmodel.cn pricing, 2026-12-01)
PRICES = {
    ("deepseek", "deepseek-flash"): (0.15, 0.60),
    ("deepseek", "deepseek-v4-pro"): (0.66, 1.98),
    ("zhipu", "glm-4.5-air"): (0.8 * _CNY, 6 * _CNY),
    ("zhipu", "glm-4.5"): (2 * _CNY, 8 * _CNY),      # not listed; assumed GLM-4.7-like
    ("zhipu", "glm-4.6"): (2 * _CNY, 8 * _CNY),      # not listed; assumed GLM-4.7-like
    ("zhipu", "glm-4.7"): (3 * _CNY, 14 * _CNY),
    ("zhipu", "glm-5"): (4 * _CNY, 18 * _CNY),
    ("zhipu", "glm-5-turbo"): (5 * _CNY, 22 * _CNY),
    ("zhipu", "glm-5.1"): (6 * _CNY, 24 * _CNY),
    ("zhipu", "glm-5.2"): (8 * _CNY, 28 * _CNY),
    ("zhipu", "glm-5.3"): (8 * _CNY, 28 * _CNY),
    ("zhipu", "glm-5.3-flash"): (0.8 * _CNY, 2.8 * _CNY),
    ("zhipu", "glm-5.3-flashx"): (2 * _CNY, 7 * _CNY),
}


def _load_secrets() -> dict:
    env = {}
    if SECRETS.exists():
        for line in SECRETS.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def model_spec(name: str) -> tuple[str, str, dict]:
    """'deepseek-flash' or 'deepseek-flash:think' or 'glm-4.5-air' -> (provider, model, extra params)."""
    think = None
    if ":" in name:
        name, mode = name.split(":", 1)
        think = mode
    provider = provider_of(name)
    if provider == "openrouter":
        name = name.split("/", 1)[1]
    extra: dict[str, Any] = {}
    if provider in NATIVE_THINKING:
        if think in (None, "nothink"):
            extra["thinking"] = {"type": "disabled"}
        else:
            extra["thinking"] = {"type": "enabled"}
            if think in ("low", "high", "max"):
                extra["reasoning_effort"] = think
    elif think in ("low", "medium", "high"):
        extra["reasoning_effort"] = think          # OpenAI-style reasoning models
    return provider, name, extra


@dataclass
class Result:
    text: str
    reasoning: str | None
    model_reported: str | None
    usage: dict
    cost_usd: float | None
    cached: bool
    error: str | None = None
    meta: dict = field(default_factory=dict)


class LLM:
    def __init__(self, cache_path: Path = CACHE_DB):
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(cache_path, check_same_thread=False, timeout=60)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS calls (key TEXT PRIMARY KEY, provider TEXT, model TEXT, tag TEXT,"
            " request TEXT, text TEXT, reasoning TEXT, model_reported TEXT, usage TEXT, cost REAL, ts REAL)"
        )
        self._lock = threading.Lock()
        secrets = _load_secrets()
        self._clients = {}
        for p, cfg in PROVIDERS.items():
            key = secrets.get(cfg["key"]) or os.environ.get(cfg["key"])
            base = secrets.get(f"{p.upper()}_BASE_URL") or os.environ.get(f"{p.upper()}_BASE_URL") or cfg["base_url"]
            hdr = secrets.get(f"{p.upper()}_EXTRA_HEADERS") or os.environ.get(f"{p.upper()}_EXTRA_HEADERS")
            if key:
                self._clients[p] = OpenAI(api_key=key, base_url=base, timeout=600, max_retries=0,
                                          default_headers=json.loads(hdr) if hdr else None)

    @staticmethod
    def key_for(provider: str, model: str, messages: list, params: dict) -> str:
        blob = json.dumps([provider, model, messages, params], sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(blob.encode()).hexdigest()

    def _get(self, key: str):
        with self._lock:
            row = self._db.execute(
                "SELECT text, reasoning, model_reported, usage, cost FROM calls WHERE key=?", (key,)
            ).fetchone()
        return row

    def _put(self, key, provider, model, tag, request, res: Result):
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO calls VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (key, provider, model, tag, json.dumps(request, ensure_ascii=False), res.text, res.reasoning,
                 res.model_reported, json.dumps(res.usage), res.cost_usd, time.time()),
            )
            self._db.commit()

    def chat(self, name: str, messages: list, *, tag: str = "", max_tokens: int | None = None,
             temperature: float | None = None, seed: int = 0, json_mode: bool = False,
             extra: dict | None = None, retries: int = 6) -> Result:
        """One chat completion. `seed` is part of the cache key so that repeated samples are distinct."""
        provider, model, think_extra = model_spec(name)
        params: dict[str, Any] = dict(think_extra)
        if extra:
            params.update(extra)
        if max_tokens:
            params["max_tokens"] = max_tokens
        if temperature is not None:
            params["temperature"] = temperature
        if json_mode:
            params["response_format"] = {"type": "json_object"}
        key = self.key_for(provider, model, messages, {**params, "_seed": seed})
        row = self._get(key)
        if row is not None:
            text, reasoning, mrep, usage, cost = row
            return Result(text, reasoning, mrep, json.loads(usage or "{}"), cost, True)
        client = self._clients.get(provider)
        if client is None:
            return Result("", None, None, {}, None, False, error=f"no key for {provider}")
        if provider in NATIVE_THINKING:
            body = {k: v for k, v in params.items() if k not in ("thinking", "reasoning_effort")}
            extra_body = {k: v for k, v in params.items() if k in ("thinking", "reasoning_effort")}
        else:
            body = dict(params)
            extra_body = {}
        delay = 2.0
        last_err = None
        for attempt in range(retries):
            try:
                t0 = time.time()
                resp = client.chat.completions.create(model=model, messages=messages, extra_body=extra_body, **body)
                ch = resp.choices[0]
                text = ch.message.content or ""
                reasoning = getattr(ch.message, "reasoning_content", None)
                usage = resp.usage.model_dump() if resp.usage else {}
                cost = None
                price = PRICES.get((provider, model))
                if price and usage:
                    cost = (usage.get("prompt_tokens", 0) * price[0] + usage.get("completion_tokens", 0) * price[1]) / 1e6
                res = Result(text, reasoning, getattr(resp, "model", None), usage, cost, False,
                             meta={"latency": time.time() - t0, "finish": ch.finish_reason})
                self._put(key, provider, model, tag, {"messages": messages, "params": params, "seed": seed}, res)
                return res
            except Exception as e:  # noqa: BLE001
                last_err = f"{type(e).__name__}: {e}"
                status = getattr(e, "status_code", None)
                if status in (400, 401, 402, 403, 404):
                    break
                time.sleep(delay)
                delay = min(delay * 2, 60)
        return Result("", None, None, {}, None, False, error=last_err)

    def batch(self, name: str, jobs: Iterable[dict], workers: int | None = None,
              progress: Callable[[int, int], None] | None = None) -> list[Result]:
        """Run many chats concurrently. Each job is a dict of chat() keyword args plus 'messages'."""
        jobs = list(jobs)
        provider = model_spec(name)[0]
        workers = workers or PROVIDERS[provider]["max_workers"]
        out: list[Result | None] = [None] * len(jobs)
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(self.chat, name, **j): i for i, j in enumerate(jobs)}
            done = 0
            for f in as_completed(futs):
                out[futs[f]] = f.result()
                done += 1
                if progress and (done % 50 == 0 or done == len(jobs)):
                    progress(done, len(jobs))
        return out  # type: ignore[return-value]

    def spend(self) -> list[tuple]:
        """(provider, model, calls, est. USD at off-peak/list price, prompt tokens, completion tokens)."""
        with self._lock:
            rows = self._db.execute(
                "SELECT provider, model, COUNT(*), SUM(json_extract(usage,'$.prompt_tokens')),"
                " SUM(json_extract(usage,'$.completion_tokens')) FROM calls GROUP BY provider, model"
            ).fetchall()
        out = []
        for prov, model, n, pt, ct in rows:
            price = PRICES.get((prov, model))
            cost = ((pt or 0) * price[0] + (ct or 0) * price[1]) / 1e6 if price else None
            out.append((prov, model, n, cost, pt, ct))
        return out


def extract_json(text: str) -> dict | None:
    """Parse the first JSON object in a model reply (tolerates code fences and surrounding prose)."""
    if not text:
        return None
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        if t.lower().startswith("json"):
            t = t[4:]
    start = t.find("{")
    if start < 0:
        return None
    depth = 0
    for i in range(start, len(t)):
        if t[i] == "{":
            depth += 1
        elif t[i] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(t[start:i + 1])
                except json.JSONDecodeError:
                    return None
    return None
