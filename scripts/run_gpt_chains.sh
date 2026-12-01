#!/bin/bash
# GPT runs (relay endpoint in secrets.env). Chain 1: generation axis on the 32% subset. Chain 2: precedent subsets.
cd "$(dirname "$0")/.."
PY=.venv/bin/python
(
  for m in gpt-5.6-luna gpt-6-luna gpt-6.1-sol gpt-6.2-sol; do
    $PY scripts/run_prior.py --model $m --subset_frac 0.32 --workers 6 >> runs/logs/gpt_gen.log 2>&1
    echo "GEN-DONE $m $(date +%T)" >> runs/logs/gpt_gen.log
  done
  echo "GPT-CHAIN1-DONE $(date +%T)" >> runs/logs/gpt_gen.log
) &
(
  cd scripts/brainstorm_A
  for m in gpt-6.2-sol gpt-6-luna; do
    ../../$PY s6_refs_prompt_run.py --model $m --workers 8 >> ../../runs/logs/gpt_refs.log 2>&1
    echo "REFS-DONE $m $(date +%T)" >> ../../runs/logs/gpt_refs.log
  done
  echo "GPT-CHAIN2-DONE $(date +%T)" >> ../../runs/logs/gpt_refs.log
) &
wait
