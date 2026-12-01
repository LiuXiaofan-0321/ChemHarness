#!/bin/bash
# After the off-peak DeepSeek priors finish, run the prompt-based memory baselines (E3) on DeepSeek-flash;
# after all GLM priors finish, run them on GLM-4.5-Air (weak backbone).
cd "$(dirname "$0")/.."
PY=.venv/bin/python
until grep -q OFFPEAK-DONE runs/logs/offpeak.log 2>/dev/null; do sleep 60; done
$PY scripts/e3_baselines.py --model deepseek-flash --workers 48 >> runs/logs/e3_baselines_deepseek-flash.log 2>&1
while pgrep -f "run_prior.py --model glm" > /dev/null; do sleep 60; done
$PY scripts/e3_baselines.py --model glm-4.5-air --workers 12 >> runs/logs/e3_baselines_glm-4.5-air.log 2>&1
echo E3BASE-DONE >> runs/logs/e3_baselines_done.txt
