#!/bin/bash
# Wait for DeepSeek off-peak (after 10:00 UTC on weekdays) and run the thinking-mode / shuffled-order priors.
cd "$(dirname "$0")/.."
PY=.venv/bin/python
while [ "$(date -u +%H%M)" -lt 1002 ] && [ "$(date -u +%H%M)" -ge 0600 ]; do sleep 60; done
$PY scripts/run_prior.py --model deepseek-flash --shuffle --seed 1 >> runs/logs/offpeak.log 2>&1
$PY scripts/run_prior.py --model deepseek-flash --shuffle --seed 2 >> runs/logs/offpeak.log 2>&1
$PY scripts/run_prior.py --model deepseek-v4-pro --shuffle --seed 1 >> runs/logs/offpeak.log 2>&1
$PY scripts/run_prior.py --model deepseek-flash:high --workers 48 >> runs/logs/offpeak.log 2>&1
$PY scripts/run_prior.py --model deepseek-v4-pro:low --subsets all --workers 48 >> runs/logs/offpeak.log 2>&1
echo OFFPEAK-DONE >> runs/logs/offpeak.log
