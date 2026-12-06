#!/usr/bin/env bash
# 2-minute check per model: tokenisation of the option letters, chat template, batched vs single scoring.
set -euo pipefail
cd "$(dirname "$0")"
PROMPTS="${1:-plugin_inputs/prompts.jsonl}"
python score_options.py --model "${QWEN:-models/Qwen3-8B}" --prompts "$PROMPTS" --out /tmp/selftest_q.jsonl --selftest
python score_options.py --model "${LLAMA:-models/Llama-3.1-8B-Instruct}" --prompts "$PROMPTS" --out /tmp/selftest_l.jsonl --selftest
