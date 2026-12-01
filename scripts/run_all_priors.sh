#!/bin/bash
# Elicit stateless priors on RxnOptBench MC (single+all) for the model-strength / generation axis.
cd "$(dirname "$0")/.."
PY=.venv/bin/python
if [ "$1" = "deepseek" ]; then
  for m in deepseek-flash deepseek-v4-pro; do $PY scripts/run_prior.py --model $m >> runs/logs/prior_$m.log 2>&1; done
elif [ "$1" = "glm" ]; then
  for m in glm-4.5-air glm-4.5 glm-4.6 glm-4.7 glm-5 glm-5-turbo glm-5.1 glm-5.2 glm-5.3-flash:low glm-5.3:low; do
    $PY scripts/run_prior.py --model $m --workers 12 >> runs/logs/prior_${m//:/_}.log 2>&1
  done
fi
echo DONE-$1 >> runs/logs/priors_done.txt
