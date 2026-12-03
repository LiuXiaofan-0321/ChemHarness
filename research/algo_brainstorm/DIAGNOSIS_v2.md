# DIAGNOSIS_v2 — why ARC-GP failed its checkpoints, and a principled v2

Written 2026-12-02 by the lead ML author. Inputs: `SYNTHESIS.md` (spec, checkpoints), `B_factor_kernels.md` (pilot),
`CONTEXT.md`, `chemharness/arcgp.py`, `scripts/arcgp/run_loco.py`, `runs/results/arcgp/{REPORT_phase1.md,phase1.md,
config_log.jsonl}`, `runs/results/mech_role/transfer_bo.md`, the pilot scripts. New diagnostic code and raw outputs
are in the session scratchpad (`scratchpad/v2/`: `lab.py`, `abl*.py/json`, `loso*.py/json`, `csl*.py/json`,
`full_diag.*`, `synth.*`, `betalpd.*`; earlier single-change battery in `scratchpad/arcgp_v2/diag_variants.*`).
Everything is CPU, numpy/scipy, ≤ 8 processes. No repo code was edited, no LLM was called.

The problem is treated as pure ML: few-shot transfer optimisation over categorical full-factorial grids; tasks carry
categorical context attributes and a fingerprint-similarity kernel; completed source tasks are fully observed; the
target is optimised sequentially; metric = evaluations until a cell with ≥ 95 % of the target maximum is found
(lower is better), leave-one-task-out (LOTO). Table and attribute names are abstracted (code identifiers in Appendix A).

**Reading guide for the numbers.** "steps" = mean steps to 95 % over LOTO targets. "walk" = steps obtained by
visiting cells in the order of the zero-shot prior mean with no updating (a pure measure of the transferred prior's
ranking). Step numbers on T1–T5 below are *diagnostic only*; no v2 decision is based on them (Section 5 says what each
decision is based on). T1 has 12 targets, T2 15: one campaign moving by 10 steps moves a mean by 0.7–0.8.

---

## 0. Summary

1. **The pilot-vs-spec gap on T1 (3.25 vs 4.67) is a hypothesis-class misspecification, not an inference bug.** The
   main-effect structure on T1, T2 and T5 is *additive in two context attributes* (shared + attribute-a-specific +
   attribute-b-specific + private). The spec's class admits at most one named kernel per term, so the evidence
   selects the KL-closest wrong member — `sim` (an equal-weight average of the two per-component similarity kernels,
   i.e. a crude two-attribute kernel) or `route(a)` with a large universal share π₀. Both spread the kriging weights
   and degrade the zero-shot *ranking* (walk 4.17 vs 3.42) while the Gaussian evidence barely notices. The pilot's
   MAP cone contained both attribute kernels and therefore represented the truth. Swapping only the source model
   moves each pipeline to the other's result in both directions and on both tables (Section 2).
2. **Second cause: target-side settings (9-point β grid on raw responses + NOP) interact with threshold plateaus**
   in 2–3 T1 targets; worth +0.85 [+0.15, +1.81] steps pooled over T1+T2 with a good prior, but its sign flips with
   the prior. All other candidates (quadrature vs MAP, floors, η, ties, start point, imputation, text/identity
   kernels, scale-grid misses) are ≈ 0.
3. **The heuristic's T1 lead is mostly not a modelling lead.** Its 2.92 is the gated arm; its main-only form is 3.50
   (reproduced exactly here), and the 0.58 difference is one target rescued by the gate's "hybrid" form. Main-only,
   heuristic 3.50 ≈ pilot 3.25 ≈ v2-class 3.08. Against the spec it wins because hard masking discards π₀, which under
   the misspecified single-attribute class absorbs the missing attribute and dilutes the matched sources. On T1 every
   pipeline's steps ≈ its walk: within-target learning adds nothing; T1 is a zero-shot ranking problem.
4. **`sim` / two-attribute verdict: real, additive, not conjunctive.** Out-of-sample (LOSO) on the T1 main factor:
   route(a) +1.80, route(b) +0.06, route(a+b) +5.66, sim +5.60 nats per held-out task vs pool; per-component
   similarities reproduce the attribute numbers (+1.74 / +0.05 / +5.57 jointly). Same pattern on T5 and T2. Conjunction
   kernels (G_a ⊙ G_b) equal the identity on the crossed designs (unidentifiable) and add ≤ 0.017 nats where
   identifiable. v2 uses a lattice of additive supports with a multiplicity-corrected size prior; conjunctions only
   under strong heredity and an identifiability check (off by default).
5. **Interaction over-transfer is a bulk-vs-tail mismatch.** LOSO log score says "transfer interaction terms"
   (T2: +34.8 [+10.3, +53.9] nats/task), but the censored-likelihood score on the near-optimal region says the
   opposite (T2, r = 2: −6.4 [−17.1, −0.3]). v2 decides interaction transfer with a tail-focused proper score.
6. **v2 = four changes** (additive-support lattice; size prior; tail-focused interaction gate; wide scale grid) plus
   EI acquisition chosen by a planted-structure synthetic study (EI − NOP −0.32 [−0.55, −0.07]; greedy +0.55).
   Theorems 1–3 survive with stated modifications. Frozen and run once on T1–T5 as a *development* check: 3.83 /
   4.73 / 12.90 / 2.05 / 2.92 — beats RGPE/ICM by ≈ 6 on T1 (CI excludes 0) and on T4, ties T2/T5, never beats the
   heuristic, and loses on T3 because the tail gate under-transfers there.
7. **Verdict.** v2 will very likely beat RGPE/ICM on tasks with attribute structure, but it is unlikely to beat the
   role heuristic with a CI excluding 0 on any table, and the three untouched holdout tables found on disk are small
   or context-poor (32 × 48, 33 × 46 / 66 × 23, and a partially seen 9 × 192). The strongest honest paper is an
   identification/misspecification + bulk-vs-tail paper with a method, not a "SOTA steps" paper (Section 7).

---

## 1. What was run

| Script (scratchpad `v2/`) | Purpose | Uses target steps? |
|---|---|---|
| `lab.py` | One LOTO engine that plugs any source fit (spec BMA over any hypothesis set; pilot MAP cone) into `arcgp.TargetModel`, or the harness ridge corrector; reproduces `g2_main_nop` exactly (4.67 / 4.40, identical per target) and the pilot exactly (3.25 on T1, 4.00 on T2, identical per target) and the heuristic main-only arm exactly (3.50 / 5.20) | diagnostic |
| `abl.py`, `abl2.py`, `abl3.py`, `abl4.py` | two-directional single-change ablations spec ↔ pilot; target-model dissection with a fixed prior; prior × updater 2×2; fixed textbook routes, π₀ on/off, source scaling | diagnostic |
| `loso.py`, `loso_extra.py` | leave-one-source-out zero-shot predictive log density per ANOVA term, per hypothesis and per hypothesis class; π₀ ablation; conjunctions; calibration | **no** (source-side) |
| `csl.py`, `csl2.py` | LOSO cell-level log score and censored-likelihood score on the upper region, main-only vs full | **no** (source-side) |
| `betalpd.py` | LOSO conditional predictive density after n random observations, default vs wide scale grid; coverage | **no** (source-side) |
| `synth.py` | planted-structure synthetic study (paired worlds) | **no** (synthetic) |
| `full_diag.py` | main-only vs full model under both classes | diagnostic |
| `csl3.py` | per-interaction-term tail gate weights | **no** (source-side) |
| `v2full.py` | the frozen v2 recipe run once on T1–T5 (development check, Section 5.1) | reported only, not used for any choice |

---

## 2. Task 1 — Diagnosis

### 2.1 Ranked causes of the pilot-vs-spec gap (T1 3.25 vs 4.67)

Paired differences in steps; "pooled" = 27 targets of T1+T2, campaign-bootstrap 95 % CI. "S" = spec main-only
(`g2_main_nop`); "P" = pilot B. Walk = zero-shot ranking quality.

| Rank | Candidate cause | Evidence (S → P direction and P → S direction) | Verdict |
|---|---|---|---|
| **1** | **Dictionary / hypothesis content** (single named kernel per term; `sim` the only multi-component member) | P + spec source model: T1 +1.17, T2 +1.40, pooled +1.30 [0.00, +3.07]; walk 3.42 → 4.17 (T1), 4.20 → 5.20 (T2). P with cone {0, sim, I}: pooled +1.33 [+0.30, +2.89]. P with cone {0, attributes, I} only (no sim, text, identity): −0.15 [−0.56, +0.19] (= no loss). S + pilot cone: T1 −0.58, T2 −0.33. P + spec *inference* on the additive-subset class: −0.07 [−0.41, +0.22] (= pilot recovered without MAP). Mechanism confirmed out of sample (Section 3). | **Primary cause.** Consistent sign, both directions, both tables; acts on the zero-shot ranking. |
| **2** | **Target model**: raw responses + 9-point log-normal β grid + NOP vs relative responses + fixed scale + greedy | With the *same* good prior (additive subsets): S-target − P-target T1 +1.92, T2 0.00, pooled +0.85 [+0.15, +1.81]. Components with that prior: NOP +1.08 (T1), β grid +0.75, raw +0.42 (non-additive). With the spec prior the sign flips (S + greedy: +1.25 on T1). All of it sits in 2–3 T1 targets with many cells at 0.90–0.95 of the max (threshold plateaus). | Real but configuration-dependent; not a systematic bias, cannot be tuned on T1 without overfitting. |
| 3 | Raw vs normalised responses | S + relative (β grid): +0.59 [+0.11, +1.22] (worse); S + relative with fixed scale: +0.59 [0, +1.41]; P + raw: +0.42 on T1, −0.07 on T2. | Small; sign depends on the rest of the target model. The reference arms' access to the target maximum does not explain ARC's deficit (ARC gets worse, not better, when given it). |
| 4 | Target-side prequential reweighting (η) | S + η = 0: T1 0.00, T2 +0.47 (one target) | Negligible. |
| 5 | Quadrature evidence vs MAP | S + MAP hypothesis: −0.04 [−0.30, +0.19]; MAP nodes: +0.25 (T1, one target); BMA on the right class ≥ MAP cone. | None. |
| 6 | Scale grid misses | wide grid (21 pts, ±2.5, σ_β = 1): T1 0.00, T2 −0.27, pooled −0.15 [−0.52, +0.22] | None on steps; matters for coverage (Section 5, C4). |
| 7 | Safety floors (ε₀, ε₁) | exactly 0.00 on every target in both directions | None. |
| 8 | Start point / ties / seeds / imputation | identical per-target results (first pick = argmax prior in all arms; tie order and 5 vs 1 seed change nothing; imputation changes T2 by one step on one target) | None. |
| — | LOO-source score instead of evidence (G3 fallback) | main-only T1 6.08 vs 4.67 (`config_log`) | Worse; not a fix. |

### 2.2 Mechanism of cause 1

On T1 the 12 tasks are a crossed 4 × 3 design in attributes A and B. For the main factor (11 levels, d = 10), the
evidence posterior under the spec class is `sim` = 1.00 (log BF vs pool +28.4; route(A) +11.8; route(A+B) +32.2,
not in the class). `sim` is the mean of two per-component similarity kernels, i.e. a fixed 50:50 additive
two-attribute kernel. Under `sim` the kriging weights for a target spread over all sources sharing *either*
attribute with equal weight, while the two attributes are far from equally informative for this term (out of
sample, route(A) alone +1.80 vs route(B) alone +0.06 nats per task, Section 3). When `sim` is removed, `route(A)` wins but with π₀ (universal share) inflated to absorb B's contribution; its
BLUP borrows from all 11 sources. Either way the top of the zero-shot ranking degrades:

| T1 zero-shot prior (main effects only) | walk | steps (own pipeline) |
|---|---|---|
| uniform pooling (cone {0, I}) | 10.42 | 10.50 |
| spec class (BMA; `sim` selected) | 4.17 | 4.67 |
| fixed textbook routes, π₀ free (BMA) | 4.25 | 4.42 (P-target) |
| fixed textbook routes, π₀ = 0 | 3.42 | 4.17–4.92 |
| heuristic: hard mask on textbook routes, mean of matched sources | 3.50 | 3.50 (ridge) |
| pilot MAP cone (all kernels) | 3.42 | 3.25 |
| additive-subset class, size prior (BMA) | 3.50 | 3.08 (P-target) / 5.00 (S-target) |

The Gaussian evidence and LOSO log density barely separate `sim` from route(A+B) on this term (Δ LOSO 0.06 nats per
task) while the ranking differs by 0.7 steps: the likelihood is dominated by the bulk of the contrast vector (which
levels are bad), the metric by its top. This is the same bulk-vs-tail mismatch that drives interaction over-transfer
(Section 4).

### 2.3 Why the heuristic beats both on T1

1. *Form, not model.* 2.92 is the gated arm (transfer form chosen by a top-5 LOTO criterion: main 9, hybrid 3). Its
   main-only form is 3.50; the difference is one target (10 → 2). Main-only: heuristic 3.50, pilot 3.25, additive
   class 3.08 — indistinguishable on 12 targets.
2. *Versus the spec:* heuristic − spec = −1.17 on T1 but +0.80 on T2 (pooled −0.07 [−0.93, +0.78]). On T1 the
   heuristic's hard mask has π₀ = 0; ARC-GP with the *same* routes but π₀ free has walk 4.25, with π₀ = 0 walk 3.42.
   The universal component is what a misspecified single-attribute model uses to soak up the other attribute.
3. *Within-target learning is irrelevant on T1.* For every prior, steps ≈ walk (heuristic 3.50/3.50, pilot
   3.25/3.42). Replacing the ridge corrector by ARC's GP posterior never helps on T1 (heuristic prior: +0.75; spec
   prior: −0.25; pilot prior: +0.17). On T2 it helps the spec prior (walk 5.13 → steps 4.40).

### 2.4 Status of the other phase-1 observations

- *Interaction terms over-transfer*: reproduced under the v2 class too (T1 walk 3.50 → 5.00, T2 4.07 → 6.00 when
  interaction means are transferred; T3 15.4 → 8.8, where it is essential). Explained in Section 4.
- *Raw vs normalised*: tested (cause 3); not the cause.
- *Scale grid misses 12/63 T5 targets*: confirmed as a coverage defect; fixed in v2 by a source-side criterion (C4).

---

## 3. Task 2 — `sim` and the two-attribute finding

### 3.1 Out-of-sample test (LOSO zero-shot predictive log density, nats per held-out task, relative to pool)

| Term (d) | route(a₁) | route(a₂) | route(a₁+a₂) | sim | sim[comp₁] | sim[comp₂] | sim[comp₁]+sim[comp₂] |
|---|---|---|---|---|---|---|---|
| T1 main factor (10) | +1.80 | +0.06 | **+5.66** | +5.60 | +1.74 | +0.05 | +5.57 |
| T1 factor 2 (6) | −0.27 | +1.07 | **+1.37** | +1.10 | −0.17 | +1.03 | +1.27 |
| T1 factor 3 (3) | −0.22 | +0.93 | **+1.09** | +0.93 | −0.14 | +0.89 | +1.07 |
| T5 single factor (23) | +0.59 (B) | +2.70 (A) | +4.41 (A+B) | +4.44 | — | — | **+4.50** |
| T2 factor 3 (21) | +1.76 (A) | +0.20 (B) | +4.21 (A+B) | **+4.88** | (single component) | | |
| T2 factor 2 (2) | +0.25 | +0.04 | **+0.73** | +0.44 | | | |

(T1/T5 are fully crossed in two attributes; T2's tasks cross A (3 values) with B (5 values); T2 has one similarity
component.)

### 3.2 Verdict

- **Real structure, not an artefact.** The two-attribute additive support beats either single attribute out of
  sample by 1.5–3.9 nats per held-out task on T1/T5/T2 main terms. The G1 Bayes factors are of the same order as the
  summed LOSO gains (T1 main: +20.4 BF route(A+B) vs route(A); 12 × 3.86 = 46 nats LOSO), so they are not inflated by
  overfitting.
- **`sim` wins only because it is the one member that mixes both components.** Splitting it into per-component
  kernels gives exactly the single-attribute numbers; their sum gives the two-attribute number. Graded similarity adds
  something beyond identity only on T2 factor 3 (+0.6 nats) and T5 (+0.1).
- **Additive, not conjunctive.** "Effects depend on a conjunction of attributes" would be the Hadamard kernel
  G_a ⊙ G_b (tasks sharing both). On the crossed designs (T1 4×3, T2 3×5, T5 8×8) that kernel *is* the identity —
  not identifiable from the private term. Where identifiable (T2 one pair, T3 two, T4 three, T5 three coarsened
  pairs), adding {0, a, b, a⊙b, I} under strong heredity changes the class LOSO density by −0.017 … +0.008 nats.
  The finding is an additive two-way random-effects structure on the task side.
- **What this means for the scientific question.** For the T1 main factor the role attribute carries ≈ 1/3 of the
  transferable signal (+1.80 of +5.66 nats); the other attribute carries the rest additively. "Transfer follows the
  role attribute" is partially true.

### 3.3 A principled dictionary of attribute combinations

Supports are subsets S ⊆ 𝒟 of the named kernels 𝒟 = {G_a : a attribute} ∪ {similarity kernels}; every non-private
hypothesis is K_e = s_e² (π₀ 11ᵀ + Σ_{b∈S} π_b G_b + π_I I) with the existing simplex grid, floors and Jeffreys scale.

- **Prior over supports (multiplicity correction).** p(|S| = k) = 1/(K_max + 1) for k = 0 … K_max (k = 0 is pool),
  uniform over the C(|𝒟|, k) supports of size k (Scott & Berger 2010). A uniform prior over all 2^|𝒟| supports would
  put most mass on large supports simply because there are more of them; the size prior makes the prior odds of any
  specific larger support pay log C(|𝒟|, k) nats. The within-support simplex average (Jeffreys/BMA) already pays the
  Occam factor for the extra weights. Private keeps its floor ε₁.
- **Conjunctions** (G_a ⊙ G_b) are admitted only (i) under strong heredity (a, b ∈ S), (ii) when their source block
  is not I, 11ᵀ or an existing kernel (identifiability check, already in `Dictionary.restrict`), with an extra
  geometric order penalty γ = 1/2 per conjunction. Default: off (Section 3.2).
- **Cost.** |𝒟| ≤ 5 on every table → ≤ 32 supports per term; with step 0.1 the largest simplex has 210 nodes; Stage 1
  stays under 1 s per target on 63 sources.

LOSO justification of this class against the spec class (zero-shot, per main term, nats per held-out task, paired
campaign-bootstrap CI):

| Term | v2 class − spec class |
|---|---|
| T1 F1 / F2 / F3 | +0.07 [−0.63, +0.62] / +0.20 [−0.19, +0.65] / +0.11 [−0.28, +0.43] |
| T2 F1 / F2 / F3 | **+0.25 [+0.10, +0.40]** / **+0.39 [+0.05, +0.68]** / +0.23 [−1.54, +1.40] |
| T3 F1 / F2 / F3 | −0.04 [−0.07, −0.00] / **+0.34 [+0.01, +0.64]** / −0.04 [−0.12, +0.04] |
| T4 F1 / F2 | +0.19 [−0.05, +0.42] / +0.10 [−0.07, +0.27] |
| T5 F1 | −0.01 [−0.14, +0.11] |

Cell-level LOSO log score (all terms, main-only form): T2 +10.7 [+7.5, +14.3], T4 +0.70 [+0.02, +1.34], T1 +2.2
(n.s.), T3 +0.18 (n.s.) nats per held-out task. Calibration of the v2-class predictive: E[z²] = 0.91–1.21 per term
(median 0.4–0.9 — heavier tails than Gaussian, mean-calibrated).

---

## 4. Interaction over-transfer: bulk versus tail

LOSO on completed tasks, main-only vs full (interaction means transferred), nats per held-out task, CI over tasks.
"log score" = full Gaussian predictive density of all cells; "CSL(r)" = censored-likelihood score (Diks, Panchenko &
van Dijk 2011) on the region {standardised response > r}, a proper score for the density *in that region*.

| Table | class | log score: full − main | CSL r = 1.0 | CSL r = 1.645 | CSL r = 2.0 |
|---|---|---|---|---|---|
| T1 | spec | +7.3 [−7.1, +18.7] | +2.2 [−3.6, +6.7] | −0.4 [−3.8, +2.2] | −0.6 [−3.6, +1.6] |
| T1 | v2 | +6.6 [−13.7, +22.5] | +2.2 [−5.0, +8.1] | −1.1 [−5.3, +2.4] | −1.2 [−4.9, +1.5] |
| T2 | spec | **+34.8 [+10.3, +53.9]** | +0.3 [−13.3, +9.5] | −5.8 [−16.7, +0.3] | **−6.4 [−17.1, −0.3]** |
| T2 | v2 | **+38.5 [+10.0, +61.2]** | −0.3 [−16.2, +10.6] | −6.5 [−18.5, +0.8] | **−7.1 [−19.0, −0.1]** |
| T3 | v2 | +1.6 [−1.9, +4.5] | +0.1 [−2.1, +2.2] | −0.1 [−1.6, +1.2] | −0.1 [−1.3, +1.0] |
| T4 | v2 | **+0.27 [+0.05, +0.49]** | +0.08 [−0.03, +0.20] | +0.06 [−0.05, +0.18] | +0.01 [−0.06, +0.09] |

Reading: the sources say, correctly, that interaction terms transfer — in the bulk of the grid (shared patterns of
bad cells). In the near-optimal region the transferred interaction means do not help and on T2 they hurt. The
spec's G3 fallback (LOO log score) could not fix this because it scores the same bulk. A proper score restricted
to the decision-relevant region sees it, from completed tasks only. T3's large gain from whole-condition transfer
(walk 15.4 → 8.8) is *not* visible to the tail score at zero shot (CI ±1.3 nats on 10 tasks): the criterion is
honest about what 10 tasks can certify.

---

## 5. Task 3 — ARC-GP v2

Smallest set of changes; each justified only by a source-side LOSO score or the synthetic study.

| # | Change | Justification (source-side / synthetic) | Rejected alternatives and why |
|---|---|---|---|
| **C1** | Hypothesis class = lattice of **additive supports** S ⊆ {attribute kernels} ∪ {similarity kernels} (Section 3.3), replacing {pool, route(a), sim} | LOSO zero-shot density > spec on 9/11 main terms, CI > 0 on 3, worst −0.04; cell-level LOSO +10.7 nats on T2; misspecification diagnosis (Section 2.2); synthetic study (Section 6.3) | per-component similarity kernels as extra lattice members: +0.03–0.05 nats over C1, within noise — optional ablation |
| **C2** | **Size prior** over supports (uniform over size, uniform within size) | needed for C1 to be a proper model-space prior (multiplicity); LOSO size prior ≥ uniform prior on all 11 main terms (Δ 0 to +0.12 nats per task); avoids posterior drift to large supports as |𝒟| grows | uniform over supports (multiplicity-inflated) |
| **C3** | **Interaction term e transfers its mean with weight w_e = σ(Σ_sources ΔCSL_e)**, where ΔCSL_e is the leave-one-source-out censored-likelihood gain at r = Φ⁻¹(0.95) = 1.645 from transferring e alone (others private), computed on the target's sources only; with weight 1 − w_e the term is private (variance kept). Main effects keep the evidence-based BMA. | Section 4: the log score/evidence is the wrong criterion for interactions; the tail score is proper, source-side, and reproduces the over-transfer from completed tasks alone. r fixed from the metric (near-optimal region ≈ top 5 %), not tuned. Gate weights it produces (mean over LOTO source sets): T1 0.98 / 0.08 / 0.93 / 0.99 (F1×F2, F1×F3, F2×F3, remainder); T2 0.00 / 0.00 / 0.07 / 0.21; T3 0.03 / 0.84 / 0.31 / 0.69; T4 0.89 | evidence (G3 primary, fails), LOO log score (G3 fallback, fails), "main effects only" (loses T3's whole-condition transfer by construction), a joint gate over all interaction terms (T1 sum −13.2 → all private; T3 −1.3 → weight 0.21) — the per-term version is the factorised Gibbs posterior; it was chosen after the joint gate's source-side scores were seen, but before the development run of Section 5.1 |
| **C4** | **Scale**: β grid 21 points, log β̄ ± 2.5, σ_β = 1 | coverage of all LOTO targets (default misses 1/12, 1/15, 1/10, 3/37, 12/63 targets on T1–T5; the wide grid misses 0, 0, 0, 0, 4/63); conditional LOSO predictive density after n ∈ {2, 4, 8} random observations: wide − default = −0.021, +0.044, +0.018, +0.002, +0.120 nats per held-out cell on T1–T5 (`betalpd.json`) | fixed scale (needs the target maximum = information the target does not have) |
| **C5** | **Acquisition** fixed by the synthetic study: **EI over the structure mixture** (synthetic: EI − NOP −0.32 [−0.55, −0.07], greedy − NOP +0.55 [+0.38, +0.74]) | Section 6.3 (paired worlds) | choosing by T1/T2 steps (post hoc) |

Kept unchanged (no source-side reason to change): Jeffreys/simplex BMA (MAP is neutral), π₀ in every support (LOSO:
removing it costs 0.005–0.20 nats, so the T1 walk gain from π₀ = 0 is rejected as post hoc), floors ε₀ = 0.05,
ε₁ = 0.01 (cost 0; carry Theorem 3b), η = 1, raw responses (the target maximum is not observable), Gaussian
standardisation (rank copula: −0.017 nats/cell in the phase-1 recalibration).

### 5.1 Development-set run of the frozen recipe (post hoc by construction; reported, not used to tune)

C1–C5 were fixed by the criteria above, then run once on T1–T5 (`v2full.py`; full model with the C3 gate, EI,
wide grid, cap 512). Paired differences v2 − reference, campaign-bootstrap 95 % CI:

| | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| v2 (frozen) | 3.83 | 4.73 | 12.90 | **2.05** | 2.92 |
| − heuristic (gated, textbook roles) | +0.92 [−0.67, +2.50] | −0.20 [−2.93, +2.60] | +2.70 [−3.10, +8.60] | −0.48 [−1.00, +0.04] | −0.03 [−0.64, +0.58] |
| − RGPE | **−5.95 [−9.53, −2.53]** | −1.16 [−3.47, +1.32] | +3.89 [−1.99, +9.86] | **−0.92 [−1.53, −0.35]** | −0.18 [−0.68, +0.31] |
| − ICM | **−6.25 [−10.25, −2.67]** | **−1.73 [−3.33, −0.20]** | +2.00 [−4.10, +8.20] | −0.59 [−1.22, +0.03] | −0.30 [−0.81, +0.25] |
| − similarity weighting | **−5.33 [−9.92, −1.00]** | −0.20 [−3.60, +3.07] | **+4.80 [+0.90, +9.00]** | **−0.73 [−1.35, −0.16]** | −0.14 [−0.44, +0.16] |
| − spec ARC-GP (main) | −0.83 [−3.58, +1.75] | +0.33 [−1.47, +2.53] | −1.70 [−7.70, +3.90] | −0.35 [−0.78, +0.05] | 0.00 |

(Uncorrected CIs; Holm over this family would remove most of the marginal ones.) Read honestly: v2 fixes the
spec's G2/G3 failure modes on T1/T2/T4, beats the transfer-BO baselines where attribute structure exists, does not
beat the role heuristic anywhere, and **C3 under-transfers on T3** (whole-condition transfer gave 7.7 when forced
on; the tail score cannot certify it from 9 sources). T3 is the predicted weak point of C3 and stays one.

### 5.2 Which theorems still hold

| Result | Status under v2 |
|---|---|
| Lemma 1 (ANOVA diagonalisation) | unchanged |
| Theorem 1 (identifiability, concentration in d_e) | **holds** with (A3) required for the union of kernels in the lattice — checked: full rank on all five tables (min σ_min/σ_max 0.017–0.037); nested supports are distinguished because named elements carry π ≥ π_min. The union bound grows from log(K+3) to log 2^|𝒟| = |𝒟| log 2, i.e. d₀ grows linearly in |𝒟|. Conjunctions fail (A3) on crossed designs, which is why they are gated by identifiability. Remark (a) (misspecification ⇒ concentration on the KL projection) is exactly what G1 observed; v2 removes the misspecification on these tables |
| Corollary 1 (shared coregionalisation inconsistent) | unchanged |
| Theorem 2 (value of a structural prior) | holds with M = |H_e| (now 2^|𝒟| + 1); an LLM vote for attribute a tilts the prior on all supports containing a; the crossover log(1+κ)/Δ is unchanged in form, κ = ρM/(1−ρ) grows with M |
| Theorem 3(a) (per-term regret) | unchanged (conditional on a structure) |
| Theorem 3(b) (mixture ≤ cold start + log 1/ε₀) | **holds**: it needs only fixed prior mass on S_⊥ and Bayesian updating on the target; Stage-1 weights may come from any source-side rule, including C3's tail-score weights |
| Theorem 3(c) (TS remark) | holds; H(S) ≤ Σ_e |𝒟| log 2 |
| Proposition 4 (certificate) | unchanged |
| New: Proposition 5 (projection bias) | if the true support is {a, b} and the class only has single supports, the KL projection inflates π₀ (or selects the averaged kernel) and the BLUP weight on a-matched sources shrinks by a factor computable from the design; zero-shot ranking loss follows. Worth stating: it explains G1 and the T1 gap |
| New: tail-score selection (C3) | consistency of CSL-based selection for the region-restricted density is standard (Diks et al. 2011, properness); no regret claim |

---

## 6. Task 4 — Honest evaluation plan

### 6.1 What is already post hoc

All of T1–T5 steps have been seen, and Sections 2–4 looked at them. C1–C4 are justified by source-side scores
computed on the same tables (allowed, but those tables also motivated the changes). **Any T1–T5 steps result for v2
is a development-set result** and must be reported as such. The headline must come from tables that never entered
any decision, plus the synthetic study and the task-stream protocol.

### 6.2 Untouched multi-task factorial tables on disk

Search: every folder of `data/raw/`, `data/derived/`, and a disk-wide search for tabular files. Only design-level
metadata was inspected for the candidates below (factor levels, task counts, crossing); two marginal outcome
summaries (overall mean/sd/quantiles of the outcome column of H1 and H2, printed while checking the design) were seen
— no per-task, per-factor or transfer statistic.

| ID | File | Tasks × grid | Factors (levels) | Context attributes | Status |
|---|---|---|---|---|---|
| **H1** | `hte3_bandit_opt/datasets_merck-cn.csv` | **32 × 48** | 2 (6 × 8), complete grids | two component identities (6 and 11 values), **partially crossed (32 of 66 combinations)**; no structures in the file (a similarity kernel needs structures fetched and frozen before evaluation) | untouched; outcome is a bounded ratio in [0, 1] (not a yield); 1 task is constant (drop as target, keep out of sources) |
| **H2a** | `hte3_bandit_opt/datasets_nib-{etoh,meoh}.csv` merged | **33 × 46** | 2 (23 × 2) | none beyond task identity (pool / private / similarity only if structures are added) | untouched; context-poor: tests transfer-BO machinery, not attribute routing |
| **H2b** | same data, re-cut | **66 × 23** | 1 (23) | task identity (33) × second attribute (2), **fully crossed 33 × 2** | same data as H2a — count H2a/H2b as one dataset in any multiplicity correction; the additive two-attribute structure is testable here |
| **H3** | `hte_arylation/experiment_index.csv` | **9 × 192** | 3 (4 × 12 × 4) | two ordinal 3-level process attributes, **fully crossed 3 × 3**; a similarity kernel = RBF on the standardised attribute values | partially seen: loaded as one single task in an earlier brainstorm (`scripts/brainstorm_B/hte_data.py`); never used as a multi-task table or in any ARC decision. Secondary only |
| — | `amidation`, `deoxyf`, `aryl-scope-ligand`, `cn-processed`, `hte_suzuki`, `hte` | — | — | — | = T1–T5 (used) |
| — | `rxnoptbench` | — | — | — | question fragments (2–10 cells per item), not complete tables |
| — | `edbo_desc`, `moleculariq`, `molpuzzle`, `molquest`, `scibench` | — | — | — | not multi-task factorial outcome tables |

Power note: H1 and H2 have 23–48 cells per task; with budgets 8–10 the metric will sit near its floor (as on T4/T5,
where |Δ| ≤ 0.6 between every pair of arms). Expect wide CIs.

### 6.3 Synthetic planted-structure study (pilot run here; the full study is pre-registered)

Pilot (`synth.py`, 30 worlds × 12 targets, paired; T1-like 4 × 3 crossed task design + one nuisance attribute; grid
11 × 7 × 4; planted: main factor additive in A and B (π = 0.1/0.5/0.3/0.1), factors 2–3 routed by B, interactions
mostly private; logistic link with task offsets; energies copied from T1; budget 20):

| Arm (30 worlds × 12 targets, paired) | steps | walk | − (v2 class, NOP) [world-bootstrap CI] |
|---|---|---|---|
| spec class (single named kernel + sim), NOP | 4.67 | 5.46 | +0.22 [−0.02, +0.50] |
| **v2 class (additive lattice, size prior), NOP** | 4.45 | 5.26 | 0 |
| v2 class, greedy | 5.00 | 5.26 | +0.55 [+0.38, +0.74] |
| v2 class, EI | **4.13** | 5.26 | **−0.32 [−0.55, −0.07]** |
| oracle supports fixed (weights still inferred), NOP | 4.58 | 5.38 | +0.13 [−0.02, +0.32] |
| hard single-attribute routing with the *correct dominant* attributes + ridge corrector | 6.53 | 7.10 | +2.08 [+1.49, +2.68] |

Reading: under a planted additive two-attribute structure the v2 class reaches oracle-support performance and the
spec class loses 0.22 steps (CI touches 0 — the planted effect is milder than on T1); the hard-routing heuristic,
which is right about the dominant attribute but ignores the second one, loses 2 steps. EI beats NOP and greedy —
the opposite of the spec's G3 switch to greedy, which had been decided on T1+T2 steps. This pilot fixes C5.

Full pre-registered study (to run before the holdouts, results reported whatever they are):

- Designs: crossed 4×3 and 8×8, partially crossed (H1-like, 50 % of combinations), and a 2-attribute crossed design
  with 33 × 2 tasks (H2b-like); C ∈ {6, 12, 32}.
- Planted supports per term: single attribute, additive pair, graded similarity, private; interaction terms either
  private, or *bulk-shared/tail-private* (shared low-response structure, task-specific near-optimal cells), or fully
  shared — the third case is where C3 must *not* block transfer.
- Arms: v2, spec ARC-GP, v2 without C3, v2 without C1, oracle structure, hard-routing heuristic with correct and with
  permuted roles, RGPE, ICM.
- Checks with pre-stated pass criteria: (i) C1: v2 − spec ≤ −0.5 steps on additive-pair worlds and ≥ −0.2 (no loss)
  on single-attribute worlds; (ii) C3: v2 − v2-without-C3 ≤ 0 on bulk-shared/tail-private worlds and ≤ +0.3 on
  fully-shared worlds; (iii) Theorem 1 rate: P(wrong support) vs d_e is log-linear; (iv) Theorem 3(b): planted
  outlier target never > cold start + 1 step on average; (v) acquisition choice (C5) made here, once.

### 6.4 Pre-registered v2 protocol for the holdouts

1. **Freeze.** One commit containing `chemharness/arcgp_v2.py`, the runner, the holdout loaders (pandas only), the
   arm list, budgets, seeds, metrics, analysis script and this protocol. Record `sha256sum` of every file in a
   manifest `runs/results/arcgp_v2/PREREG_MANIFEST.sha256` and commit the manifest *before* the first holdout run.
   Hyperparameters frozen: step 0.1, π_min 0.1, size prior, ε₀ 0.05, ε₁ 0.01, η 1, β grid 21 pts ± 2.5 σ_β 1,
   C3 threshold r = 1.645 with per-term nested gate, EI acquisition (fixed in 6.3), cap 512 / prune 0.01, no LLM
   prior in the primary arm.
2. **Holdout preprocessing frozen in advance.** H1: outcome = the bounded ratio column; constant tasks never targets
   or sources; attributes = the two component identities. H2a: 33 × 46, no attributes. H2b: 66 × 23 with attributes
   (task identity, second attribute); LOTO holds out single tasks (a sibling sharing the identity stays a source —
   stated as part of the task definition). H3 secondary. Budgets: 10 for 46–48-cell grids, 8 for 23-cell grids, 20
   for 192 cells. Seeds 5. Any structure-derived similarity kernel or textbook role annotation must be written,
   hashed and committed before step 3; otherwise those arms are omitted.
3. **Run once.** Arms: v2 (primary), spec ARC-GP, RGPE, ICM (as in `transfer_bo.py`), uniform pooling, data-learned
   routing, hard routing with pre-registered roles (if any), cold start, random.
4. **Report.** Primary metric: steps to 95 % of the target maximum (as T1–T5). Secondary (pre-declared, less
   threshold-sensitive): mean simple regret over the budget; relative response of the first pick; zero-shot walk.
   Paired campaign-bootstrap CIs (4000), Holm over the family {v2 vs each arm} × {H1, H2 (one family member), H3}.
   Floors (mean number of near-optimal cells per task) reported next to every table. No re-runs, no post hoc arms;
   deviations listed.
5. **Decision rule (written now).** "v2 improves on transfer-BO" requires v2 − RGPE < 0 with Holm-adjusted p < 0.05
   on H1 or H2b. "v2 matches the heuristic" requires the CI of v2 − heuristic to exclude +0.5 steps. Anything else
   is reported as a null result.

### 6.5 Task-stream protocol

On H1, H2b and the T1–T5 development tables: 20 random task orders; after k completed tasks (k ∈ {2, 3, 4, 6, 8, 12,
…, C − 1}) the next task is the target. Arms: v2 (no prior), v2 + structural prior (votes elicited and frozen before
the stream is run), v2 + deliberately permuted prior, RGPE, uniform. Report steps vs k and posterior mass on the
full-data support vs k; Theorem 2 predicts the crossover k* ≈ log(1+κ)/Δ with Δ the measured prequential slope.
The stream is the only setting where the structural prior can matter, and the one no transfer-BO baseline can enter.

---

## 7. Task 5 — Verdict

**Will v2 beat the heuristic on the holdouts?** Unlikely to be shown. The frozen recipe on the development tables
(Section 5.1) is +0.92 [−0.67, +2.50] behind the heuristic on T1, level on T2/T4/T5 and behind on T3. With a
matched target model the v2 class equals the heuristic's main-only form (T1 3.08 vs 3.50; diagnostic, post hoc), and
the heuristic's gated form is still ahead on T1 by one target. On the holdouts the heuristic needs pre-registered roles; where it has them,
both sit near the metric floor on 23–48-cell grids; where it has none (H2a), it degenerates to uniform pooling and v2
should win — but that is a win over pooling, not over role routing.

**Will v2 beat RGPE / ICM?** Plausibly on tables with real attribute structure: the frozen recipe beats them by ≈ 6
steps on T1 and by 0.6–0.9 on T4 (CIs excluding 0 for RGPE on both), and the mechanism (per-term support identified
before any target data) is the one RGPE cannot represent (Corollary 1). It loses to them on T3 (n.s.). On H1/H2b
the margin will be smaller because grids are small; a CI excluding 0 on at least one holdout is possible, not likely
to be large. On a T3-like holdout (interaction-dominated) v2 may lose.

**The strongest honest algorithmic paper available** is therefore not "new SOTA steps", but:

1. *Identification under misspecification for multi-task BO.* Per-term task covariances over a lattice of additive
   context supports; Theorem 1 + the new projection-bias proposition explain, and predict, exactly the failure seen
   in G1: a misspecified class concentrates confidently on the wrong (KL-closest) member, which costs ranking quality
   while barely costing likelihood. The planted study tests it quantitatively.
2. *Bulk-versus-tail: why likelihood-selected transfer hurts optimisation, and a proper fix.* Evidence and LOO log
   score select transfer that improves the bulk of the response surface and degrades the near-optimal region;
   tail-restricted proper scoring (censored likelihood) on completed tasks detects this before any target data. This
   is a general, novel-for-BO point with a clean empirical demonstration (T2: +35 nats bulk vs −6 nats tail).
3. *Measured answer to the structure question*: on every table the transferable signal is additive across context
   attributes; role attributes carry part of it.
4. *Results*: development tables (reported as such), untouched holdouts run once under a hashed protocol, the task
   stream, the synthetic study, and transfer-BO baselines — with nulls reported as nulls.

If the holdouts come back null against the heuristic, the paper's claim is "a principled model that recovers what
the hand-built rule does where the rule is right, explains why naive likelihood-based transfer fails, and loses
nothing against transfer-BO baselines" — a solid but not spectacular ICML submission. Claims of beating hand-built
routing should not appear in the abstract unless H1/H2b support them.

---

## Appendix A — code identifiers

T1 = `SUZUKI` (factors F1/F2/F3 = `ligand`/`base`/`solvent`; attributes A/B = `leaving_group`/`boron_species`;
components comp₁/comp₂ = `electrophile`/`nucleophile`). T2 = `BH` (F1/F2/F3 = `ligand`/`base`/`additive`; A/B/C =
`halogen`/`arene`/`ring`). T3 = `AMIDE`. T4 = `DEOXYF`. T5 = `ARYL` (A/A'/B/B' = `aryl_bromide`/`arbr_class`/
`imidazole`/`imid_c2`). "sim" = mean over components of fingerprint Tanimoto kernels; "sim[comp]" = one component.

## Appendix B — key raw numbers

- Exact reproductions: spec main-only 4.67 / 4.40 (T1/T2); pilot B 3.25 / 4.00; heuristic main-only 3.50 / 5.20.
- Full-model diagnostic (`full_diag.json`, cap 512): T1 spec main 4.67 / full 7.00; v2 class main 5.33 / full 6.50;
  T2 4.40 / 5.80 and 3.93 / 6.40; T3 14.60 / 9.70 and 14.20 / 7.70 (walks in Section 2.4).
- `abl.json`, `abl2.json`: all single-change variants with per-target vectors; `loso.json`: per-hypothesis LOSO per
  term for all five tables; `loso_extra.json`: π₀, conjunctions, calibration; `csl*.json` (incl. per-term gate `csl3.json`); `betalpd.json`;
  `synth.json`; `v2full.json` (frozen-recipe development run with per-target gate weights).

---

## 8. Addendum (coordinator brief): v2 as the one model that replaces every heuristic arm

Added after the brief "v2 must subsume attribute routing, flat attributes, data-learned routing, the transfer-form
gate, the structure gate and the ridge corrector; target ≤ best heuristic + 0.3 on every table". New source-side runs
for this section: `llmprior.py/json` (structural prior in a task stream, held-out LPD), `amls.py/json` (argmax log
score). No setting below was chosen by target steps.

### 8.1 Every heuristic is a corner of v2 (so the heuristics become ablations)

Notation: for a main term e with support S, the target's transferred mean is Σ_c w_c P_e ỹ_c with BLUP weights
w = T⁻¹k, T = Σ_b π_b G_b[src, src], k = Σ_b π_b G_b[src, t].

| Heuristic arm | v2 component | Corner that reproduces it exactly |
|---|---|---|
| Attribute routing r(f) (hard mask, uniform fallback) | main-term support lattice | S = {r(f)}, π₀ → 0⁺, π_I = δ → 0⁺, source scaling "centre and divide by max" (instead of sd). Then w_c = 1/(n_a + δ) on the n_a matched sources → their simple mean; with no matched source, k ∝ π₀1 → equal weights (the uniform fallback). |
| Flat attributes (weight = share of shared attributes, floor) | lattice support "all attributes" | S = all attributes, equal fixed π, **nugget limit** π_I → 1: T⁻¹k → k/π_I, so w ∝ kernel row = share of matching attributes; π₀ plays the floor. |
| Similarity weighting (power γ) | similarity member of the lattice | S = {s^∘γ} (elementwise power; PSD by the Schur product theorem), nugget limit → w ∝ s^γ. |
| Uniform pooling | pool support | T = 11ᵀ + δI → equal weights (exact). |
| Data-learned routing | structure posterior | hard MAP over {pool} ∪ {route(a)} with the same-minus-different correlation statistic in place of the evidence (the method-of-moments estimator of the same covariance model); vertices only. |
| Structure gate (accept proposal iff LOO agreement ≥ fallback) | structure posterior with the structural prior | H_e = {proposal, fallback}, hard selection by LOO correlation; v2's soft posterior with an LLM-tilted prior is the Bayesian version. |
| Transfer-form gate (main / hybrid / full by LOO top-5 mean) | per-interaction-term weights w_e (C3) | main: all w_e = 0; full: every term transferred with one shared support (the context-ICM corner); hybrid: main terms routed, interaction terms transferred with the factor-averaged source weights; selection by the gate's top-5 statistic instead of a proper score. |
| Ridge corrector (α = 10, one-hot + prior-as-feature + intercept, starts after 2) | Stage-2 target model | Kernel ridge = GP posterior mean with K = α⁻¹(Σ_f O_f + m mᵀ) and unit noise, where the one-hot Gram O_f = (N/L_f)(P_f + 11ᵀ/N). So: main-term variances v_f = N/(αL_f) (in noise units), interaction variances 0, target scale learned linearly through the prior feature (Gaussian, variance α⁻¹, around 1) instead of the β grid, intercept by sample centring (≈ flat prior), acquisition = prior mean until n = 2. Exact up to the intercept treatment. |
| Greedy planner | acquisition | greedy posterior mean. |
| Observing y / max_target | observation scale | fixed β = 1/max_target. This uses the target maximum, which is unavailable when deploying, so it is an oracle corner, not an option. |

Implementation consequence: `ARCConfig.corner ∈ {None, "route", "flat", "similarity", "uniform", "data", "gate",
"forms", "ridge"}` presets, plus unit tests showing that each corner's zero-shot prior equals the heuristic's prior to
1e-9 (route, flat, similarity, uniform) and that the ridge corner matches `OnlineCorrector` up to the intercept
treatment. In the paper every heuristic arm then appears as "v2 restricted to corner X". These are ablations with
one code path.

### 8.2 The structural (LLM role-vote) prior

**Votes on disk** (`runs/results/mech_role/llm_roles/`, pooled over three backbones, 9 votes per factor):
- T1: F1 ← A 9/9, F2 ← B 9/9, F3 ← B 8/9.
- T2: F1 ← A 9/9, F2 "none" 9/9, F3 ← C 7/9.
- T3: F1 "none" 8/9, F2 ← elec 8/9, F3 ← steric 6/9.
- T4: F1 ← degree 8/9, F2 split.
- T5: imid_c2 5/9, arbr_class 4/9.

**How it enters v2.** The prior is an *inclusion tilt* on the lattice:
p_ρ(S) ∝ p_size(S) · [(1 − ρ) + ρ · q(S)/E_{p_size}[q]], where q(S) is the vote share of attributes contained in S
(the "none" share goes to pool). A vote for A therefore supports every support that contains A, including {A, B}. The
structural prior can never remove private or the floors. ρ is fitted by leave-one-table-out empirical Bayes (the
spec's θ fit), with a default of ρ = 0.25.

**Source-side value** (`llmprior.json`): k random completed tasks plus one held-out task, 40 draws. The figure is the
held-out LPD gain over ρ = 0, summed over main terms, in nats per task.

| | k = 3 | k = 4 | k = 6 | k = 10 |
|---|---|---|---|---|
| T1, ρ = 0.5 | +0.08 [+0.01, +0.16] | +0.11 [+0.02, +0.19] | +0.18 [+0.09, +0.26] | +0.02 |
| T1, votes moved to the wrong attribute | −0.04 | −0.03 | +0.17 | +0.08 |
| T2, ρ = 0.5 | −0.15 [−0.38, +0.06] | −0.07 | −0.08 | −0.01 |
| T3, ρ = 0.5 | +0.05 | +0.10 [+0.04, +0.16] | +0.12 [+0.06, +0.19] | — |
| T5, ρ = 0.5 | −0.05 | −0.05 | +0.03 | 0.00 |

The prior is worth at most 0.1–0.25 nats per task, only when few tasks are complete, and it vanishes by k ≈ 10, as
Theorem 2 predicts. On T1 the "wrong" votes help almost as much. Both attributes matter there, so any tilt away from
pool helps. On T2 the votes are partly wrong (F2, F3) and cost up to 0.15 nats, which is bounded and not significant.
The prior is principled and cheap. It is not a source of large step gains on LOTO tables with 9–63 sources; its
place is the task-stream protocol.

**How much prior mass would force route(A) on T1?** On all 12 tasks of the T1 main term:
- log evidence of `sim` exceeds route(A) by 16.6 nats.
- In the v2 lattice, {A, B} exceeds {A} by 20.3 nats.

Reaching even a 50 % posterior on route(A) needs prior odds of e^16.6 ≈ 1.6 × 10⁷ against `sim`, or e^20.3 ≈ 6 × 10⁸
against {A, B}. That means ρ within about 10⁻⁷ of 1. This is a hard constraint dressed as a prior, i.e. a hack.

It would also be wrong. Out of sample, route(A) predicts held-out tasks 3.8 nats per task *worse* than {A, B} and
3.8 worse than `sim` (Section 3.1). **`sim` is the better structure than route(A), and {A, B} is better still (by
0.06 nats over `sim`).** The heuristic's T1 advantage does not come from route(A) being the right structure. It comes
from the hard mask's π₀ = 0, which avoids diluting the matched sources under a misspecified single-attribute model
(Section 2.3). The lattice removes that misspecification without forcing anything. The textbook vote "F1 ← A" is
*consistent* with the data's answer {A, B}; under the inclusion tilt it supports it.

### 8.3 Raw vs normalised, acquisition, interaction over-transfer: decisions

**Response scale.** v2 observes raw responses with an integrated unknown affine map: intercept with a vague prior,
and scale β on the wide grid (C4). Reasons:
- The normalised responses used by the heuristic arms divide by the target's true maximum, which is oracle
  information. Section 2.1 shows ARC does not gain from it (+0.59 [+0.11, +1.22] worse with it).
- For a fair paper table, also report the heuristic arms with the ridge corrector fed y / (running max of
  observations). This is the deployable version of their normalisation.

**Acquisition.**
- Default is EI over the structure × scale mixture, fixed by the synthetic study: EI − NOP −0.32 [−0.55, −0.07];
  greedy − NOP +0.55 [+0.38, +0.74].
- NOP and greedy are ablations.
- The phase-1 switch to greedy was decided on T1+T2 steps and is withdrawn.

**Interaction over-transfer (C3).** No proper score computed from 9–15 completed tasks reproduces "main-only on
T1/T2, transfer on T3/T4" cleanly:

| Gate weight on transferring all interaction terms (σ of the summed LOSO score difference) | T1 | T2 | T3 | T4 |
|---|---|---|---|---|
| tail censored likelihood, r = 1.645 (C3 as frozen) | 0.00 | 0.00 | 0.21 | 0.90 |
| argmax log score, log P(argmax ∈ near-optimal set) (`amls.json`) | 0.45 | 0.21 | **0.99** | 0.94 |
| whole-grid log score / evidence (spec G3) | 1.00 | 1.00 | 1.00 | 1.00 |

The argmax log score is the proper log score of the decision variable itself, so it is the better-founded criterion.
It also prefers the v2 class to the spec class (T2 +0.14 [+0.01, +0.29] nats/task). Its T1/T2 signal, however, is
near 0, giving roughly 50/50 mixtures.

**Pre-registered resolution, fixed now.** Both gates are implemented. The *synthetic study* decides the primary one
before any holdout run, by the pass criteria in Section 6.3 (bulk-shared/tail-private worlds must not over-transfer;
fully-shared worlds must transfer). Both are reported on the holdouts.

Disclosure: the argmax score was introduced after the development run showed the tail-score gate under-transferring
on T3. That is a forking path, which is why it is not adopted on development data.

### 8.4 Can v2 meet "≤ best heuristic + 0.3 on every table"?

The target compares v2 with the minimum over 9–11 heuristic arms on 10–37 targets. That minimum is optimistic.
Resampling targets, re-selecting the best arm and evaluating it on an independent resample gives an expected optimism
of +0.13, +0.69, +1.40, +0.19, +0.16 steps on T1–T5.

| | best heuristic arm (recorded) | its optimism | frozen v2 (development, Section 5.1) | target ≤ best + 0.3 | target ≤ best + optimism + 0.3 |
|---|---|---|---|---|---|
| T1 | 2.92 (textbook routing, gated) | +0.13 | 3.83 | missed (+0.91) | missed |
| T2 | 4.47 (descriptor similarity) | +0.69 | 4.73 | met (+0.26) | met |
| T3 | 8.10 (fingerprint similarity, whole-condition) | +1.40 | 12.90 | missed (+4.80) | missed |
| T4 | 2.53 (textbook routing) | +0.19 | **2.05** | met | met |
| T5 | 2.95 (textbook routing) | +0.16 | 2.92 | met | met |

Large wins over RGPE/ICM are kept: −5.95 and −6.25 on T1, −0.92 and −0.59 on T4, all with CIs excluding 0 except
ICM on T4.

**Honest assessment.**
- **T1:** the remaining +0.9 is one gate-rescued target plus 2–3 targets with near-threshold plateaus. Nothing in
  the source-side toolbox targets it without tuning on T1.
- **T3:** the miss is the interaction gate. With interaction transfer on, the v2 class reached 7.70 (diagnostic,
  `full_diag`), and the argmax-score gate (weight 0.99) would turn it on. But that gate was found after seeing T3, so
  T3 can no longer certify it.

The coordinator's target is therefore met on 3/5 tables by the frozen recipe. It is *possibly* met on 4/5 with the
argmax gate, which only the synthetic study and the holdouts may decide. It is unlikely on T1 without step-tuning.
Report it this way.

### 8.5 Implementable v2 spec (pseudocode-level changes to `chemharness/arcgp.py`)

```
# --- dictionary / hypotheses --------------------------------------------------------------------------
def simplex_nodes(kind, step, pi_min, k=1)       # NEW: generic k named elements (compositions; see lab.simplex)
def support_lattice(term, D, include_sim=True, max_size=None, conj=False):
    named = ([a for a in D.names if a.startswith("a:")] if term.kind != "remainder" else []) \
            + (["s"] if include_sim and "s" in D.names else [])
    H = [Hypothesis("private", ("I",)), Hypothesis("pool", ("0","I"), simplex_nodes("pool"))]
    for k in 1..min(len(named), max_size or ∞):
        for S in combinations(named, k):
            H.append(Hypothesis("route:"+"+".join(S), ("0",)+S+("I",), simplex_nodes("named", k=k)))
    if conj: add {0,a,b,a⊙b,I} for identifiable a⊙b with a,b in S   (strong heredity; off by default)
    return H                                          # replaces hypotheses_for (kept as corner "spec")

def lattice_log_prior(H, votes=None, rho=0.0):     # replaces hypothesis_log_prior
    size-uniform: p(H) = 1/n_sizes · 1/|{h: |S_h| = |S_H|}|      (pool = size 0; private keeps 1/|H| share)
    if votes: p ← p · ((1-rho) + rho · q(S)/E_p[q]),  q(S) = Σ_{a∈S} vote(a) + vote(none)·[S = pool]

# --- Stage 1: term_fit unchanged (already support-generic). ARCGP.fit:
for term in basis.terms:
    H = support_lattice(term, D, cfg.include_sim); lp = lattice_log_prior(H, votes[term], rho)
    fit = term_fit(term, H, W, D, C, lp, "evidence")
    if term.kind != "main" and cfg.gate != "none":
        w_e = interaction_gate(term, sources, D, cfg.gate, cfg.gate_r)   # NEW, below
        fit.log_post = log(w_e · exp(fit.log_post) + (1 - w_e) · [h == private])

def interaction_gate(term, sources, D, kind, r):   # nested leave-one-source-out on the target's sources only
    s = 0
    for j in sources:
        fit Stage 1 on sources \ {j} (main terms + this term), zero-shot predictive N(m_j, diag s2_j) or joint draws
        if kind == "csl":   s += CSL_r(transfer e) - CSL_r(e private)          # censored likelihood, r = 1.645
        if kind == "amls":  s += log P(argmax ∈ A_j | transfer e) - log P(... | e private)   # 2-4k joint draws
    return sigmoid(s)

# --- Stage 2 (TargetModel): unchanged except defaults
ARCConfig: hset="lattice", include_sim=True, prior="size", rho=fitted LOTO (default 0.25 if degenerate),
           gate="csl"|"amls" (chosen by the synthetic study), gate_r=1.645,
           n_beta=21, beta_halfwidth=2.5, sigma_beta=1.0, acquisition="ei", cap=512, prune=1e-2,
           eps0=0.05, eps1=0.01, eta=1.0, step=0.1, pi_min=0.1, standardise="sd"
ARCConfig.corner presets (8.1): "route", "flat", "similarity", "uniform", "data", "gate", "forms", "ridge", "spec"

# --- tests (tests/test_arcgp_v2.py)
lattice nodes sum to 1, floors respected; size prior normalised; corner priors == heuristic priors (1e-9);
ridge corner == OnlineCorrector (intercept-treatment tolerance); gate == 0/1 reproduces main/full forms;
lab.py numbers reproduced: spec 4.67/4.40, pilot 3.25/4.00, LOSO tables of Sections 3-4.
```

Cost: Stage 1 grows to at most 32 supports × 210 nodes per term (< 1 s per target on 63 sources). The nested gate
costs about C × (number of interaction terms) Stage-1 fits per target (seconds). The full LOTO pass on T1–T5 takes
about 10 min on 4 processes (measured with `v2full.py`).

### 8.6 Final test

The held-out tables of Section 6.2 (H1 32 × 48, H2b 66 × 23 / H2a 33 × 46, H3 secondary) are run once under the
Section 6.4 protocol. Additions:
- (i) every heuristic arm is run as its v2 corner and as the original code, so the "one model" claim is checked on
  untouched data;
- (ii) both interaction gates are reported, with the primary chosen by the synthetic study beforehand;
- (iii) the structural prior is reported in the task stream on H1/H2b, with votes elicited and hashed before the
  stream runs.

Success for the coordinator's goal is defined now: on each holdout, v2 − (best corner chosen on the *development*
tables) ≤ +0.3 steps, and v2 − RGPE < 0 with Holm-adjusted p < 0.05 on at least one of H1/H2b.
