#!/bin/bash
# GLM generation axis on a deterministic ~1/3 subset of questions, at most 3 models at a time.
cd "$(dirname "$0")/.."
PY=.venv/bin/python
for m in glm-4.6 glm-4.7 glm-5.1 glm-5.3:low glm-5 glm-5.2 glm-5-turbo glm-5.3-flash:low; do
  $PY scripts/run_prior.py --model "$m" --subset_frac 0.32 --workers 3 >> "runs/logs/prior_gen_${m//:/_}.log" 2>&1 &
  sleep 2
  while [ "$(jobs -rp | wc -l)" -ge 3 ]; do sleep 30; done
done
wait
echo GEN-DONE >> runs/logs/prior_gen_done.txt
