# MeMo prior-art scan — landed

Scan conducted 9 December 2026 on Opus 5.5 at the user request for a
dedicated MeMo prior-art landscape scan. This document carries the verdict,
the pinned commit SHA, and the architectural caveats that bend the R7 scope.

## Verdict

**SCAN-A** against the pre-committed criteria (official repo exists, is
frozen-usable, dependencies tractable, licence permissive). The scan exceeds
the criteria because trained checkpoints are also published on HuggingFace.

An amendment attaches: MeMo's design deliberately removes document IDs from
its training data via the 5-step reflection QA synthesis pipeline. This
conflicts with the citation-accuracy reward that the Shiremoot programme's
audit-invariant framing requires. Consequence: MeMo is a R7 research
comparator arm, not the production path. The production path is dense RAG
plus MMR, which retains citations by construction.

## Paper identity

| Field | Value |
|-------|-------|
| Title | MeMo: Memory as a Model |
| Authors | Ryan Wei Heng Quek, Sanghyuk Lee, Alfred Wei Lun Leong, Arun Verma, Alok Prakash, Nancy F. Chen, Bryan Kian Hsiang Low, Daniela Rus, Armando Solar-Lezama |
| Affiliations | NUS (Institute of Data Science; CS Department), A*STAR, University of Tokyo, Liquid AI, MIT CSAIL, AI Singapore, Singapore-MIT Alliance for Research and Technology |
| Dates | v1 2026-05-14; v2 2026-05-20 |
| Categories | cs.CL, cs.AI, cs.LG |
| Venue | Listed on the ICML 2026 virtual site |
| arXiv | https://arxiv.org/abs/2605.15156 |

An older paper with the same short name, arXiv:2502.12851 "MeMo: Towards
Language Models with Associative Memory Mechanisms" by Zanzotto et al,
is unrelated to this one.

## Repository pin

| Field | Value |
|-------|-------|
| Repo | https://github.com/arunv3rma/MeMo |
| Commit SHA | `a679d322cf7723185f14603a67595bf0bdf98c69` |
| Commit date | 2026-05-21T11:14:48Z |
| Commit message | "Align result table in README file with paper" |
| Default branch | main |
| Licence | MIT |
| Stars (as of 9 Dec 2026) | 251 |
| Forks (as of 9 Dec 2026) | 44 |
| Last push | 2026-05-21T11:14:53Z |
| Maintenance posture | Frozen at paper release; not actively maintained |

The R7 arm clones this repository and checks out the pinned SHA. Shiremoot
Regulatory's `[memo]` extras group in `pyproject.toml` pins the Python
dependencies that MeMo's `memo_requirements.txt` requires, so a clean
co-install is possible.

## HuggingFace artefacts

Glow-AI publishes three trained Memory models:

- `Glow-AI/QWEN2.5-14b_instruct-bcp300_step1-5_with_N_neg_batchsize512_best_epoch`
- `Glow-AI/GEMMA3-1b-IT-bcp300_step1-5_with_N_neg_batchsize512_best_epoch`
- `Glow-AI/QWEN2.5-1.5b_instruct-bcp300_step1-5_with_N_neg_batchsize512_best_epoch`

All three have `license: null` on the HuggingFace API as of 9 December 2026.
The 1.5B checkpoint last modified 2026-05-19T09:04:11Z. The licence is
ambiguous for derivative fine-tuning work; the R7 arm defaults to training
the Memory model from base Qwen2.5-1.5B-Instruct (Apache-2.0) rather than
fine-tuning the Glow-AI checkpoints directly. Licence clarification can be
requested from Arun Verma (arun.verma@smart.mit.edu) if the checkpoints
become needed as a warm-start.

## Method

Two-model architecture. A compact Memory model (1.5B-14B parameters) stores
the corpus in its weights; a frozen Executive model (open or closed-source)
does the reasoning. The Executive is never changed, and MeMo does not require
access to the Executive's weights or logits, so it plugs into closed-source
models.

Training data: a frozen Generator model transforms the corpus into a
reflection question-answer dataset in five steps — fact extraction,
consolidation, verification and rewriting, entity surfacing (for the reversal
curse), and cross-document synthesis. The final dataset embeds no document
identifiers.

Training: ordinary supervised fine-tuning on the reflection QA dataset,
token-level negative log-likelihood loss. Full SFT and LoRA both supported
via DeepSpeed ZeRO-2. The paper is SFT-only; GRPO is not in the MeMo pipeline.

Inference: the Executive queries the Memory model in three stages —
grounding (split query into atomic sub-questions), entity identification
(iterative follow-up until one candidate remains), answer seeking (fetch
supporting facts, synthesise answer). One query can use up to 16 Memory calls
plus a final synthesis step.

Updating: new corpora are added via model merging (Linear, SLERP, Task
Vectors, TIES, DARE variants). Merging saves 5.5x compute at 10 corpora but
costs 11-19 points of accuracy against full retraining.

## Headline results (from the paper, accuracy %)

| Benchmark | Executive | MeMo | Best RAG baseline |
|-----------|-----------|------|-------------------|
| NarrativeQA | Gemini-3.0-Flash | 53.58 | HippoRAG2 23.21 |
| NarrativeQA | Qwen2.5-32B | 26.85 | HippoRAG2 21.39 |
| MuSiQue | Gemini-3.0-Flash | 60.20 | HippoRAG2 57.00 |
| MuSiQue | Qwen2.5-32B | 48.30 | HippoRAG2 42.17 |
| BrowseComp-Plus | Gemini-3.0-Flash | 66.67 | HippoRAG2 66.33 |
| BrowseComp-Plus | Qwen2.5-32B | 54.22 | HippoRAG2 56.11 |

Under distractor noise, dense RAG baselines lose 5-6 points; MeMo moves by
+0.55 and -1.77. Noise robustness is MeMo's strongest result.

## Known limitations (authors' own)

- One-time training cost that grows with update frequency
- Memory model capacity is finite; scaling with corpus size is not
  characterised
- Evaluated only on three English QA benchmarks; no tables, code, formal
  logic, or multilingual corpora — regulatory text has all of these
- The paper's impact statement concedes MeMo "may obscure the provenance of
  retrieved information"

## Independent reproduction (sourav-dhar/MEMo)

A from-scratch rebuild on ~$60 of Modal compute, at ~1/1000th of the paper's
budget. On 41 held-out questions, Memory alone scored 27%, the three-stage
protocol scored 22%, and BM25 retrieval scored 83%. The small Memory model
invented answers to unanswerable questions 93% of the time; the protocol
reduced that to 87%. Rank-8 model recalled 78% of training pairs but answered
only 7% of held-out questions.

These numbers are noisy (±15 point intervals at 41 questions) and the corpus
is 60 news documents, so they cannot be taken as paper-scale verdicts. What
they do show: at small-data and small-model regime, MeMo doesn't beat plain
BM25.

## Impact on R7 scope

The R7 arm uses MeMo as a research comparator measured on three axes:

1. Accuracy on the regulatory QA benchmark (expected close to dense RAG
   baseline)
2. Noise robustness under distractor documents (expected MeMo wins)
3. Citation coverage (expected MeMo loses by design, because document IDs are
   removed during reflection QA synthesis)

No full MeMo retraining at paper scale (72 H100-hours for NarrativeQA alone)
on owned hardware. Options are (a) use released Glow-AI 1.5B as inference-only
smoke test against a regulatory-adjacent query set, (b) rent cloud compute
for a fresh Memory model trained on a PRA subcorpus at 1.5B scale, (c) skip
retraining entirely and only measure the Glow-AI released checkpoint's
behaviour on Shiremoot's benchmark via cross-corpus transfer. Decision held
to R7.

## PT-MeMo (R9 conditional)

The prior-art check for the Provenance-Tagged MeMo hypothesis landed on
13 December 2026 with verdict SCAN-OVERLAP and a reframed, narrower claim.
See `docs/pt_memo_scan_landed.md` for the inventory, the reframe, and the
falsifiable hypotheses, and `docs/reward_design.md` for the reward design.
