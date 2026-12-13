# Shiremoot Regulatory

**Second sub-product of the Shiremoot family.** Deduplicated regulatory RAG with
tier-aware audit-invariant reward GRPO over the Prudential Regulation Authority,
Financial Conduct Authority, European Banking Authority, and Bank of England
regulatory corpora.

> **Status**: scaffold. The seven submodules below are namespace-reserved at
> Priority #4; each is populated at the R-slice listed in the roadmap.

> **Naming note**: this sub-product used to be called "Pillar B of Shiremoot" in
> earlier roadmap drafts. That label is retired to avoid collision with
> "Pillar B" inside the Shielded Q-MDP methods paper (arXiv), which refers to
> the Conformal gating layer of the Shiremoot Finance controller. Family-level
> members are now called sub-products; paper-internal structural labels are
> scoped to each paper. See `docs/naming_conventions.md`.

## Programme context

Shiremoot Regulatory is the second sub-product in a research programme that
operationalises Bank of England / PRA model risk compliance (SS1/23) and
adjacent UK and EU financial regulation through verifiable AI governance
primitives. The first sub-product, Shiremoot Finance
(https://github.com/karansehgal7/shiremoot-finance), ships a Shielded Q-MDP
controller with a four-layer gate (point-score, lower-bound, entropy handback,
tail-risk floor) and a conformal regulatory gate, released under the
arXiv-submitted methods paper "A Shielded Q-MDP Controller with Verifiable
Audit Invariants for Partially Observable Decision Systems under PRA SS1/23".

Shiremoot Regulatory supplies the second component of that programme: the
retrieval and reasoning layer that ingests the regulatory corpus and makes it
addressable by the shielded controller under the same audit-invariant
constraints.

## Research question

How can a dense retrieval and generation system over fragmented multi-jurisdiction
regulatory corpora be trained under Group Relative Policy Optimisation with a
tier-aware reward function that preserves citation provenance, and how does
that system compare against Memory-as-a-Model (Quek et al 2026) on accuracy,
noise robustness, and auditable attribution?

## Architecture

The production system is dense RAG with an MMR reranker, trained via GRPO with
a four-component reward (citation accuracy strict and fuzzy, NLI-based
faithfulness, hallucination penalty, tier-aware weighting). The tier-aware
component mirrors the Shielded Q-MDP four-layer gate structure on the
regulatory side, with materiality tiers CRITICAL, MATERIAL, MODERATE, and
IMMATERIAL mapping to rule-breach-implying, guidance-affecting, informational,
and procedural answer classes respectively.

A MeMo research comparator arm runs alongside the production system,
measuring whether distillation into a Memory model rivals real-time retrieval
on the three axes above. The MeMo arm is pinned at `arunv3rma/MeMo` commit
`a679d322cf7723185f14603a67595bf0bdf98c69` (2026-05-21). See
`docs/memo_scan_landed.md` for the full scan verdict and why MeMo was demoted
from pre-scan primary mechanism to post-scan research comparator.

## Package layout

```
shiremoot_regulatory/
  corpora/        R1  per-source corpus harvesters (PRA / FCA / EBA / BoE)
  extraction/     R2  PDF and HTML to markdown normalisation
  retrieval/      R3  dense RAG baseline with MMR reranker
  memo/           R7  MeMo research comparator arm (NOT production)
  rewards/        R6  tier-aware audit-invariant reward functions
  training/       R5  GRPO training loop wrappers (TRL + vLLM + PEFT LoRA)
  evaluation/     R4  benchmark loader and metric aggregation
  utils/              rate limiting, structured logging, reproducibility
```

## R-slice roadmap

| Slice | Scope | Dependency |
|-------|-------|------------|
| R1 | Corpus harvesters per source, rate limiter, snapshot manifest, per-source feasibility probe | — |
| R2 | Corpus normalisation — PDF to markdown, HTML to markdown, dedup, metadata enrichment | R1 |
| R3 | Dense RAG baseline — chunking, embeddings, FAISS index, MMR reranker, retrieve API | R2 |
| R4 | Benchmark construction — hand-authored seed, LLM-assisted expansion with human review, metrics | R2 |
| R5 | GRPO training loop — TRL integration, LoRA setup, placeholder citation reward, convergence test | R3, R4 |
| R6 | Reward refinement — citation strict and fuzzy, NLI faithfulness, hallucination penalty, tier-aware weighting | R5 |
| R7 | MeMo comparator arm — pinned at `arunv3rma/MeMo@a679d322`, measured vs baseline | R6, MeMo scan |
| R8 | Ablation suite, publication-grade run, paper writing | R7 |
| R9 | Conditional-go — Provenance-Tagged MeMo micro-paper; prior-art gate passed with reframe, feasibility gate open | R2, R7 |

See `docs/research_scope.md` for per-slice detail and `docs/reward_design.md`
for the R6 tier-invariant hypothesis.

## Installation

```bash
# Development
pip install -e ".[dev,corpora,retrieval]"

# Training (R5 onward)
pip install -e ".[dev,corpora,retrieval,train]"

# With MeMo comparator arm (R7)
pip install -e ".[dev,corpora,retrieval,train,memo]"
# Then clone and pin MeMo itself out-of-tree:
git clone https://github.com/arunv3rma/MeMo
cd MeMo && git checkout a679d322cf7723185f14603a67595bf0bdf98c69
pip install -r memo_requirements.txt
```

## Compute tiers

Development on a Windows gaming laptop covers R1 through R4 (I/O, CPU, and
embedding generation workloads). An Alienware RTX GeForce 5050 Laptop with
8 GB VRAM covers the R5 GRPO convergence smoke test on Qwen2.5-0.5B with
LoRA. Proper T1 training on Qwen2.5-1.5B runs on rented cloud GPU (Lambda
Labs L40S or equivalent, ~$30-80 per run). T2 publication-grade training on
Qwen2.5-7B runs on rented cloud (2-4x A100 80GB or 1-2x H100, ~$200-500 per
run).

## Licence

Proprietary. © Karan Sehgal 2026, all rights reserved. Patent pending. UK IPO
filing reserved. This repository is public for RAEng Route 4 assessors,
Royal Society Global Talent reviewers, PhD supervisors, and IEEE / journal
reviewer verification — not an open-source grant. No MIT, Apache, BSD, CC-BY,
or GPL variant is in play for this repository. External contributions are not
accepted on core modules, preserving sole technical authorship for programme
evidence.

## Citation

See `CITATION.cff`.
