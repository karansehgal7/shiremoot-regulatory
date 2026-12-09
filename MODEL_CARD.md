# Model card — Shiremoot Regulatory

> **Status: placeholder**. This model card is populated at R-slice R8 when
> the publication-grade GRPO run completes. The structure below mirrors the
> HuggingFace model-card template and the Shielded Q-MDP model card from
> Shiremoot Finance.

## Model details

- **Model name**: Shiremoot Regulatory (second sub-product of the Shiremoot family)
- **Base model**: Qwen2.5-7B-Instruct (T2 publication-grade) or Qwen2.5-1.5B-Instruct (T1)
- **Training method**: GRPO (Group Relative Policy Optimisation) via HuggingFace TRL
- **Adapter method**: PEFT LoRA
- **Training framework**: TRL `GRPOTrainer` + vLLM rollout
- **Training compute**: TBD (populated at R8)

## Intended use

Primary intended uses are retrieval-grounded question answering over the
PRA, FCA, EBA, and BoE regulatory corpora, under a tier-aware
audit-invariant reward that preserves citation provenance. Primary intended
users are regulatory compliance researchers and reviewers. Out-of-scope use
cases include any production decision-making without human-in-the-loop
supervisory override (per PRA SS1/23 Principle 1).

## Training data

Approximately 1,800 documents from the four regulatory corpora, collected
between December 2026 and the R8 publication run date. Snapshot manifest
with per-document SHA-256 content hashes committed to the corpus bucket.
Benchmark constructed at R4 with hand-authored seed and LLM-assisted
expansion under mandatory human review.

## Evaluation

TBD at R8. Expected metrics: retrieval recall at k, generation faithfulness
via NLI judge, citation accuracy (strict and fuzzy), tier-aware weighted
composite, noise robustness under distractor documents.

## Limitations

TBD at R8. Expected inclusions: regulatory text contains tables and
cross-referenced rules that fall outside the MeMo paper's tested domains;
multi-jurisdictional conflicts between PRA and EBA on the same topic are a
known failure mode for both the baseline and the MeMo arm.

## Ethical considerations

The model is trained on publicly available regulatory corpora under the
UK Open Government Licence v3.0 and EU Open Data terms. Attribution is
preserved through the citation-accuracy reward component. No personal data
is processed. The model is not a substitute for qualified legal or
compliance advice.

## Citation

See `CITATION.cff`.
