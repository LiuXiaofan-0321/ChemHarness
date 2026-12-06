#!/usr/bin/env bash
# Score every prompt with Qwen3-8B and Llama-3.1-8B-Instruct (bf16, one A100), then pack the outputs.
# Usage:  bash run.sh [path/to/plugin_inputs/prompts.jsonl]
# Model paths: set QWEN=/local/dir and LLAMA=/local/dir to use pre-downloaded copies (see download.py).
set -euo pipefail
cd "$(dirname "$0")"
PROMPTS="${1:-plugin_inputs/prompts.jsonl}"
QWEN="${QWEN:-models/Qwen3-8B}"
LLAMA="${LLAMA:-models/Llama-3.1-8B-Instruct}"
OUT=out
mkdir -p "$OUT"
[ -f "$PROMPTS" ] || { echo "prompts file not found: $PROMPTS"; exit 1; }
echo "prompts sha256: $(sha256sum "$PROMPTS" | cut -d' ' -f1)"
for pair in "qwen3-8b:$QWEN" "llama-3.1-8b:$LLAMA"; do
  tag="${pair%%:*}"; model="${pair#*:}"
  echo "=== $tag ($model) $(date)"
  python score_options.py --model "$model" --prompts "$PROMPTS" --out "$OUT/scores__$tag.jsonl" \
    2>&1 | tee -a "$OUT/log__$tag.txt"
done
(cd "$OUT" && sha256sum scores__*.jsonl scores__*.meta.json > SHA256SUMS)
tar czf plugin_gpu_out.tar.gz "$OUT"
echo "packed: $(pwd)/plugin_gpu_out.tar.gz  (send this file back; it contains benchmark question ids, keep it private)"
