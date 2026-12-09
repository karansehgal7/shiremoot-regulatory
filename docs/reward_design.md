# Reward design

The GRPO reward for the dense RAG production path has four components:
citation accuracy (strict and fuzzy), NLI-based faithfulness, hallucination
penalty, and tier-aware weighting across answer classes. This document
specifies each component, the composition rule, and the R6 hypothesis being
tested.

## Component 1 — citation accuracy

Strict citation accuracy: binary 1.0 if every citation in the generated answer
appears in the retrieved context and resolves to a valid source identifier
(e.g. "SS1/23 §2.4"), 0.0 otherwise.

Fuzzy citation accuracy: continuous 0.0 to 1.0, measuring the fraction of
citations that are present, resolve to valid identifiers, and reference
material within the correct document family. A citation of "SS1/23" where the
retrieved context only supports "SS2/21" scores 0.0; a citation of "SS1/23
§2.4" where the context supports "SS1/23 §2.5" scores partial credit.

Rationale: citation provenance is the non-negotiable production constraint
for a regulatory QA system. Reviewers and compliance officers need to be able
to trace every claim back to a named source.

## Component 2 — NLI-based faithfulness

Cross-encoder NLI judge scoring each generated claim against the retrieved
context. A claim supported by the context scores 1.0; a claim contradicted
scores -1.0; a claim neither supported nor contradicted scores 0.0. Mean over
claims in the answer.

Judge model candidates: DeBERTa-v3 NLI, Mistral-NLI, or an LLM judge via API
(expensive but higher ceiling). R6 benchmarks all three.

## Component 3 — hallucination penalty

Explicit penalty for ungrounded factual claims. Detected via two signals:
(a) claims that fail the NLI faithfulness check with no supporting context,
(b) claims containing specific numerical values (percentages, thresholds,
dates) that do not appear in the retrieved context. Penalty magnitude
calibrated at R6.

## Component 4 — tier-aware weighting

The hypothesis under test at R6. Answers are tagged with a materiality tier:

| Tier | Semantic | Expected weight |
|------|----------|-----------------|
| CRITICAL | Rule-breach-implying (e.g. capital adequacy below minimum) | Highest |
| MATERIAL | Guidance-affecting (e.g. SMF reporting obligations) | High |
| MODERATE | Informational (e.g. background on a thematic review) | Medium |
| IMMATERIAL | Procedural (e.g. where to find a document) | Low |

The tier assignment mirrors the Shielded Q-MDP four-layer gate from Shiremoot
Finance on the regulatory side. The R6 hypothesis is that a reward weighted
by tier produces a system that is better calibrated to regulatory risk than a
flat-weight reward.

## Composition rule

For an answer A on query Q with retrieved context C:

```
R(A, Q, C) = w_tier(A) * [
    w_1 * citation_strict(A, C)
  + w_2 * citation_fuzzy(A, C)
  + w_3 * faithfulness_nli(A, C)
  - w_4 * hallucination(A, C)
]
```

Component weights w_1 through w_4 are calibrated at R6 on the regulatory QA
benchmark. The tier weight w_tier is either flat (control) or tier-aware
(treatment); the comparison is the R6 experiment.

## R6 hypothesis — tier-aware invariant

H-R6: Tier-aware weighting across CRITICAL / MATERIAL / MODERATE /
IMMATERIAL answer classes produces a GRPO-trained policy with higher
retrieval-grounded accuracy on CRITICAL and MATERIAL queries than a
flat-weight baseline, without regression on MODERATE and IMMATERIAL
queries.

Null: No significant difference, or regression on lower tiers that outweighs
gains on higher tiers.

If H-R6 rejects the null, the tier-aware invariant is confirmed and used in
the R8 publication run. If H-R6 fails to reject, the invariant is reported
as a negative result in the paper. Either outcome is reviewer-legitimate.

## PT-MeMo reward (R9 candidate)

If R9 proceeds, the MeMo Memory model is trained via GRPO with the same four-
component reward above, applied to the Memory model's answers to Executive
sub-queries. The source identifiers retained by the modified reflection QA
synthesis provide the ground truth for the citation accuracy components.

The hypothesis for PT-MeMo: provenance-tagged reflection QA synthesis plus
citation-rewarded GRPO on the Memory model recovers citation coverage to
within 10 percentage points of the dense RAG baseline, while retaining MeMo's
noise robustness advantage.
