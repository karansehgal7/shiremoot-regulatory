# MeMo research comparator arm

**This is NOT the production retrieval path.** The production path is dense RAG
plus MMR reranker, implemented in `shiremoot_regulatory/retrieval/`. See
`docs/memo_scan_landed.md` for the full scan verdict and
`docs/reward_design.md` for why the provenance constraint makes dense RAG
the primary system.

## What lives here

The MeMo comparator arm, measured against the dense RAG baseline on three
axes at R8:

1. Accuracy on the regulatory QA benchmark
2. Noise robustness under distractor documents
3. Citation coverage (expected to be low — MeMo removes document IDs by design)

## Upstream reference

The upstream MeMo paper is Quek, Lee, Leong, Verma, Prakash, Chen, Low, Rus,
Solar-Lezama (2026), "MeMo: Memory as a Model", arXiv:2605.15156 (ICML 2026
virtual).

The official implementation is pinned at:

- Repo:    https://github.com/arunv3rma/MeMo
- Commit:  a679d322cf7723185f14603a67595bf0bdf98c69
- Date:    2026-05-21T11:14:48Z
- Message: "Align result table in README file with paper"
- Licence: MIT

Install with: `pip install -e ".[memo]"`

The `[memo]` extras group pins MeMo-compatible versions of torch, transformers,
peft, trl, vllm, accelerate, flash-attn, wandb, and openai (required by
DeepEval scoring in the MeMo evaluation pipeline).

## HuggingFace checkpoints

Glow-AI publishes three trained Memory models:

- `Glow-AI/QWEN2.5-14b_instruct-bcp300_step1-5_with_N_neg_batchsize512_best_epoch`
- `Glow-AI/GEMMA3-1b-IT-bcp300_step1-5_with_N_neg_batchsize512_best_epoch`
- `Glow-AI/QWEN2.5-1.5b_instruct-bcp300_step1-5_with_N_neg_batchsize512_best_epoch`

All three have `license=null` on the HF API as of 9 December 2026. This means
the licence is ambiguous for derivative fine-tuning work. For the R7 arm we
default to training from base `Qwen/Qwen2.5-1.5B-Instruct` (Apache-2.0) rather
than fine-tuning from the Glow-AI checkpoints, and optionally email Arun Verma
(arun.verma@smart.mit.edu) for licence clarification if the checkpoints become
needed as warm-start.

## Populated at

R7 in the sub-product roadmap. See `docs/research_scope.md` §R-slice ledger.
