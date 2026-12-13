# PT-MeMo prior-art scan — landed

Provenance-Tagged MeMo (PT-MeMo) is the conditional R9 micro-paper on the
Shiremoot Regulatory roadmap. This document records the prior-art scan
(13 December 2026), a second review pass on that scan, the reframed claim,
and the falsifiable hypotheses that gate the feasibility run.

## Verdict

**SCAN-OVERLAP.** PT-MeMo is not blocked, but the original claim ("combining
provenance-preserving reflection-QA distillation with GRPO on a Memory model
is novel") is too broad. Two of its ingredients are established prior art.
The claim is narrowed below.

## Prior-art inventory

### High overlap — must be cited as direct predecessors

| Work | Identifier | What it establishes | What it does not do |
|---|---|---|---|
| Khalifa et al., *Source-Aware Training Enables Knowledge Attribution in Language Models* | arXiv:2404.01019 (COLM 2024) | Training source document identifiers into weights, then instruction-tuning to cite them (intrinsic citation) | No RL; document-level IDs; single model |
| Huang, Chen, Pei, Dhingra, Zaheer, *Cite Pretrain: Retrieval-Free Knowledge Attribution for Large Language Models* | arXiv:2506.17585 | Active Indexing: synthetic QA pairs with citations, closest analogue of provenance-tagged reflection QA | Supervised training only, no RL; document titles; single model. Supervised citation precision roughly 24–33% at 7B |
| Tay et al., *Transformer Memory as a Differentiable Search Index* | arXiv:2202.06991 (NeurIPS 2022) | Generative retrieval: corpus and document identifiers encoded in model parameters | Returns identifiers, not answers with citations |
| Jain, Baldini Soares, Kwiatkowski, *1-PAGER: One Pass Answer Generation and Evidence Retrieval* | arXiv:2310.16568 (Findings of EMNLP 2023) | Answer and evidence produced by a single model in one decoding pass | Constrained decoding over the corpus, no RL, single model |
| Ground-GRPO, *Lessons from Training Grounded LLMs with Verifiable Rewards* | arXiv:2506.15522 | GRPO with citation and refusal rewards | Sources supplied in the prompt |
| Wei et al., *GenProve: Learning to Generate Text with Fine-Grained Provenance* | ACL 2026, 2026.acl-long.228 | Supervised then GRPO training for fine-grained provenance | Sources supplied in the prompt |

The generative-retrieval rows (DSI, 1-PAGER) were added in a review pass
after the original scan, which had omitted this line of work.

### Medium overlap

| Work | Identifier | Relation |
|---|---|---|
| *Towards Verifiable Answers: Reinforcement Learning with a Verifier* | ACL Anthology 2026.wasp-1.22 (authors to be confirmed) | RL to produce citations from parametric memory, but for bibliographic reference existence, not corpus provenance |
| Huang et al., *Training Language Models to Generate Text with Citations via Fine-grained Rewards* | arXiv:2402.04315 | RL citation rewards, retrieval setting |
| DecompTune | arXiv:2510.25766 | Supervised then GRPO attribution, given context |
| Eyuboglu et al., *Cartridges* | arXiv:2506.06266 (ICLR 2026) | Synthetic self-study distillation of a corpus; no citation mechanism |
| GRIN, *From Memorization to Absorption* | arXiv:2608.25243 | Supervised then RL knowledge injection; no provenance |

### Low overlap

Self-RAG (arXiv:2310.11511), CiteFix (ACL 2025 Industry), SearChain
(arXiv:2304.14732): retrieval-time or post-hoc attribution.

### Still to verify before any of these appear in a bibliography

- RARR (believed arXiv:2210.08726), Attributed QA (believed arXiv:2212.08037),
  MemGPT (believed arXiv:2310.08560), MemoryBank (believed arXiv:2305.10250):
  identifiers recalled, not re-verified in the scan.
- Whether Cite Pretrain's published version is ICLR 2026 (inferred, not
  confirmed).
- Authors of the 2026.wasp-1.22 workshop paper.
- Whether any RL-trained generative-retrieval work produces answers with
  citations (not only identifiers). The review pass did not search this
  specifically; it is the most likely remaining threat to the reframed claim.

## The reframed claim

PT-MeMo does not claim that training identifiers into weights is new, or
that citation rewards are new. It claims the intersection, which no
published work found covers:

1. **GRPO on top of an Active-Indexing-trained Memory model**, so citation
   from weights alone is reinforcement-trained rather than imitation-trained.
2. **A privileged verifier.** The reward is computed against the
   section-indexed corpus, which the policy never sees at inference. A citation
   scores only if the identifier exists and the cited section entails the
   claim (see `docs/reward_design.md`).
3. **Section-level, versioned identifiers** (`pra/ss1-23/v2023-05/2.4`)
   rather than document titles, with hierarchical partial credit.
4. **End-to-end provenance through a decoupled architecture.** MeMo's
   Executive model decomposes queries and calls the Memory model several
   times. Whether citations survive that protocol and reach the final answer
   has not been measured anywhere.

## Experiment arms

| Arm | Memory model training | Role |
|---|---|---|
| A0 | MeMo as published (no identifiers) | Provenance floor |
| A1 | Active-Indexing-style supervised training with section IDs | Published-method baseline |
| A2 | A1 + GRPO with the R9 reward (PT-MeMo) | Treatment |
| A3 | Dense RAG + MMR (the R3 production system) | Retrieval reference |

A0–A2 are each evaluated twice: queried directly, and through the MeMo
Executive protocol.

## Falsifiable hypotheses

Verdicts use paired bootstrap confidence intervals (1,000 replicates, 95%),
the same verdict semantics as the Shielded Q-MDP paper's H1–H6.

- **H-R9.1 (core).** A2 achieves higher strict section-level citation
  precision than A1 on the same corpus and questions. Passes if the CI of
  (A2 − A1) lies entirely above zero. This is Gate 2 for R9.
- **H-R9.2 (protocol survival).** Of the correct citations the Memory model
  produces, a measurable fraction is lost by the time the Executive writes
  its final answer, and a citation-carrying protocol variant (structured
  citation slots in Executive–Memory messages) reduces that loss. Survival
  rates are reported for both protocol variants regardless of the test
  outcome.
- **H-R9.3 (abstention).** A2 has a lower hallucination rate on
  unanswerable questions than A1, without reducing answerable-question
  accuracy by more than a pre-registered tolerance (set before the run).
- **H-R9.4 (no accuracy tax).** A2's answer accuracy is not worse than A1's
  beyond the same tolerance. Provenance training must not buy citations at
  the cost of answers.

## Scale and compute

- Plumbing checks: Qwen2.5-0.5B on the local RTX 5050 laptop. Results at this
  scale are not reported.
- Gate 2 run: Qwen2.5-1.5B on rented compute, 100-document PRA subcorpus.
- If H-R9.1 fails at 1.5B, one retry at 3B before a decision.

## Kill criterion

If H-R9.1 fails to reject its null at both 1.5B and 3B, R9 is retired as a
micro-paper. The result may still be written up as a short negative-result
note, since a documented failure of RL to improve intrinsic citation at small
scale is itself informative.

## Logged for later, not in the micro-paper

- **Provenance under model merging.** MeMo adds new corpora by merging
  Memory models. Whether merging corrupts learned citations is untested and
  directly relevant to regulation that changes over time. Candidate follow-up.
- **Governed hybrid routing.** Cite Pretrain reports that combining internal
  and external citations improves robustness, so the combination itself is
  not new. A tiered, audit-logged routing gate between the Memory model and
  the dense RAG path, modelled on the Shielded Q-MDP handback, belongs in the
  main R8 Regulatory paper, not in PT-MeMo.

## Scan provenance

- Prior-art scan run on Opus 5.5, 13 December 2026.
- Review pass and reframe, 13 December 2026, added generative retrieval (DSI,
  1-PAGER) to the inventory and introduced the privileged-verifier and
  protocol-survival framing.
