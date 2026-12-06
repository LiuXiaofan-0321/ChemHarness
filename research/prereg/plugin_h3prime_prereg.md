# Pre-registration: H3′, LLM consensus as a knowledge source on top of the plug-in

*Written 2026-12-06, after the plug-in experiment (`plugin_prereg.md`), in which H3 was not established. H3′ is a new hypothesis about a new rule. It was designed on the RxnOptBench development papers only. Pushed before the rule is evaluated on any test-split question.*

## 1. Background and what was seen

**H3 failed.** In the plug-in experiment, H3 (LLM + plug-in > plug-in alone, on the test-split papers) was not established: −0.4 points for Qwen3-8B, +1.2 for Llama-3.1-8B. That result stands and is reported as is.

**What we saw on the test split, by stratum (H3's arms only).** The fused model beat the plug-in on familiar questions (+5.0 and +8.0) and lost on unfamiliar ones (−2.8 and −4.5). Familiarity is defined with the answer key, so it is not available at test time.

**Design study, on the 343 development-split questions only** (`scripts/plugin/h3_dev.py`, `h3_dev2.py`):
- **Order consistency is not a usable signal.** This is the open LLM giving the same answer with the options forward and reversed. The LLM trails the plug-in whether or not it is consistent (by 14–21 points).
- **Agreement among the five API LLMs, answering without data, is a usable signal.** The five are GLM-4.5-Air, GLM-4.7, GPT-6-Luna, GPT-6.2-Sol and DeepSeek-V4.1-Flash; their outputs were cached in earlier runs.
  - When all five choose the same option (75 of 343 questions), that option is right 66.7% of the time, against 59.6% for the plug-in.
  - At every lower level of agreement the plug-in is better, by 11–23 points.
- **Rule U5 on dev:** 60.8% against 58.7% for the plug-in alone (+2.1). Adding the open backbone as a sixth required voter is slightly worse (+1.4 to +1.8).

## 2. The rule (fixed; no fitted parameters)

**U5.** If the five API LLMs, each answering the question without the measured rows, choose the same single option (no ties), answer that option. Otherwise answer the plug-in's choice (expected accuracy over exact ties of P(best), as for P).

The no-data answers are the cached outputs of the earlier runs: the argmax of each model's estimated yields under the benchmark's no-rows prompt. No new LLM call is made.

## 3. Hypothesis and test

**H3′.** On the 817 RxnOptBench questions from test-split papers, accuracy(U5) − accuracy(P) > 0.

**Test.** Paired, paper-clustered bootstrap, 4,000 resamples, seed 20261208, two-sided p = min(1, 2·min(P*(m ≤ 0), P*(m ≥ 0))). One test, with no correction, since U5 does not depend on the open backbone.

**H3′ holds if** the difference is positive with p < 0.05.

**Expected power is low.** The dev effect is about 2 points, and the two rules differ on roughly 8% of questions, which gives roughly 35–45% power. A null result is therefore likely, and it will be reported as "not established".

## 4. Secondary (reported, no decision)

- U5 − P on all 1,160 questions. This includes the development questions, so it is not independent.
- U5 − P within the familiar and unfamiliar strata (test split).
- The share of questions where U5 switches away from the plug-in, and the accuracy on those questions.
- U6 (U5 plus agreement of the open backbone's A0), per backbone.
- U5 − A1 per open backbone: does LLM knowledge plus the plug-in beat the LLM given the rows?

## 5. What the paper may say

- **If H3′ holds:** LLM knowledge, in the form of agreement among several LLMs answering without data, adds to the plug-in on new papers. The gain is confined to questions on which the LLMs agree unanimously.
- **If H3′ fails:** the paper says that we found no test-time signal that lets LLM knowledge add to the plug-in on new papers.

Either way, the paper reports the first H3 result and the order in which H3 and H3′ were designed. No third attempt will be presented as confirmatory.

## 6. Disclosures

- This is the second attempt at the H3 question. The idea of a familiarity proxy came from the stratified test-split results of H3. The rule itself, its threshold (unanimity) and its voters were chosen on development questions only.
- The design and this file were written by the assistant (Claude) at the authors' request ("try H3").
