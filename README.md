# Shiremoot Regulatory

**Reference implementation** of the deduplicated regulatory retrieval and tier-aware
audit-invariant reward **Group Relative Policy Optimisation (GRPO)** architecture
over the Prudential Regulation Authority, Financial Conduct Authority, European
Banking Authority, and Bank of England regulatory corpora.

> **Status**: R1 through R4 and R2.6 / R2.7 CLOSED (main at `afef3d4`); R5 GRPO
> training loop is the next open gate. Section-ID grammars and end-to-end corpus
> pipeline both shipped 28 December 2026. Current test baseline: 237 passed /
> 8 skipped / 6 xfailed. CI-env preflight discipline validated on **seven
> consecutive single clean PRs** (R2.4 → R2.5 → R3 → R4 → R2.6 → R2.7 → housekeeping v1).

> **Naming note**: this repository was called "Pillar B of Shiremoot" in earlier
> roadmap drafts. That label is retired to avoid collision with "Pillar B" inside
> the Shielded Q-MDP methods paper (IEEE TAI Manuscript ID `TAI-2026-Dec-A-03129`,
> under peer review since 26 December 2026), which refers to the Conformal gating
> layer of the Shiremoot Finance controller. Family-level members are now called
> **reference implementations** of the Information-Preservation Theorem under
> PRA SS1/23 Principle 1 and ISA 315 / ISA 540 (Revised); paper-internal
> structural labels are scoped to each paper. See `docs/naming_conventions.md`.

---

## Reviewer map

Every research claim in this repository maps to a locatable artefact. The table
below is the audit entry point for Royal Society / PhD / IEEE / Anthropic
Fellows reviewers. Every claim is verifiable against the cited code path,
falsifiable by the named test, and reproducible by the cited command. No claim
is asserted without a locatable reference.

| Claim | Code | Test | Reproduce | CI | Licence |
|-------|------|------|-----------|----|---------|
| **R2.6** Per-source section-ID grammars correctly parse FG23/5 Parts A–E, SS1/23 `P`-prefix for principles (resolves Introduction ¶1.2 ↔ Principle 1.2 collision), PRIN rule-type suffix stripping (G/R/E/UK), BoE MPR `MPS` sections, with FG23/5 ↔ FG22/5 identity collision refusal via symmetric `_DOCUMENT_SIGNALS` detector | `src/shiremoot_regulatory/normalize/section_ids.py` — `parse() -> SectionedDocument` + `_DOCUMENT_SIGNALS` collision detector | `tests/unit/test_normalize/test_section_ids.py` — `test_fg235_parts_abcd_extracted_from_sample_markdown` + `test_fg235_never_collides_with_fg225` + `test_ss123_principle_sub_id_uses_p_prefix` (both R2.1 strict-xfail markers flipped to passing) | `pip install -e ".[dev,corpora,normalize]" && pytest tests/unit/test_normalize/test_section_ids.py -v` | Merged at squash SHA `f6539fb` (PR #32) — ruff lint + ruff format 95 files + mypy strict 54 source files + pytest 217 passed / 8 skipped / 7 xfailed, CI green in 2m12s | `LICENSE` (research-visibility) |
| **R2.7** End-to-end corpus pipeline chaining harvester → PDF→MD / HTML→MD normalisation → `section_ids.parse()` → MinHash-LSH deduplication → metadata enrichment → atomic `manifest.json` write with per-document error isolation and full SHA-256 provenance | `src/shiremoot_regulatory/normalize/pipeline.py` — `run_corpus()` orchestrator + `CorpusDocumentTarget` + `Harvester` Protocol + `HttpxHarvester` + `Manifest` / `ManifestDocumentRow` / `ManifestDedupCluster` / `ManifestError` frozen dataclasses + `sha256_file()` helper | `tests/unit/test_normalize/test_pipeline.py` — 21 tests: happy-path all 4 regulators, per-source grammar flow (SS1/23 P-prefix + PRIN rule-suffix strip + MPR MPS + FG23/5 Parts), FG23/5 ↔ FG22/5 collision parse-stage error isolation, determinism (`test_pipeline_is_deterministic`), atomic write (no `.tmp` leftover), `test_corpus_targets_cover_every_r4_benchmark_document_pair` invariant | `pytest tests/unit/test_normalize/test_pipeline.py -v` | Merged at squash SHA `0ff5f5a` (PR #33) — all four CI gates green in 2m18s | `LICENSE` |
| **R3** Dense RAG baseline — section-boundary-aware chunking with lossless `chunk_id = section_id#index` round-trip; **BGE-m3** embeddings (Chen et al., 2024) with lazy load; **FAISS IndexFlatIP** (Johnson, Douze and Jégou, 2017) with manifest-SHA-256 cache keying; **Maximal Marginal Relevance (MMR)** reranker (Carbonell and Goldstein, 1998) at λ = 0.5 default | `src/shiremoot_regulatory/retrieve/` — `chunking.py` + `embeddings.py` (`BGEM3Embedder` + `Embedder` Protocol) + `vector_store.py` (`VectorStore.manifest_sha` deterministic over chunk content) + `reranker.py` (`DEFAULT_LAMBDA = 0.5`) + `query.py` | `tests/unit/test_retrieve/` — 41 tests across 5 files using deterministic `HashEmbedder` + `CloneEmbedder` fakes for offline CI | `pip install -e ".[dev,corpora,normalize,retrieval]" && pytest tests/unit/test_retrieve/ -v` | Merged at squash SHA `f099432` (PR #30) — ruff lint pass, ruff format 86 files, mypy strict 52 files, pytest 102 passed + 8 skipped + 2 xfailed | `LICENSE` |
| **R4** Reviewer-grade benchmark: 50 source-anchored seed pairs with tier distribution CRITICAL 17 / MATERIAL 17 / MODERATE 11 / IMMATERIAL 5; hierarchical nDCG + recall@k + MRR + forbidden-citation rate; section-level scoring unit; descendant = full credit, ancestor = 0.5 (`ANCESTOR_GAIN`); version mismatch = 0 | `src/shiremoot_regulatory/evaluation/` — `benchmark.py` + `metrics.py` + `runner.py` + `reports.py` + `expansion.py` (LLM-expansion protocol with human-review gate); `data/benchmark/r4_seed_qa_pairs.json` (schema `r4.1`, tier-stratified splits 30 / 9 / 11) | `tests/unit/test_evaluation/` — 79 tests including tier-coverage invariants + `test_r3_retriever_recall_meets_minimum_on_train_split` | `pytest tests/unit/test_evaluation/ -v` | Merged at squash SHA `7356904` (PR #31, Opus 5.5 handoff) — all four CI gates green pre-merge | `LICENSE` |
| **Information-Preservation Theorem** (load-bearing from draft 1; cross-pillar invariant with Shiremoot Finance). For any decision system operating under the statutory framework, the information content linking input evidence E to output verdict V must be preserved and independently re-derivable end-to-end. **This repository instantiates the theorem on the regulatory-retrieval side** via parametric retrieval with versioned section-indexed provenance preserved across the Memory / Executive protocol under a privileged-corpus GRPO citation-verifier reward | Cross-repo: `src/shiremoot_regulatory/normalize/section_ids.py` (versioned section-indexed provenance primitive) + forthcoming `src/shiremoot_regulatory/training/` (R5 GRPO loop) + forthcoming `src/shiremoot_regulatory/rewards/` (R6 citation-verifier) | R4 benchmark invariants + forthcoming R5 falsifiable hypothesis structure H-R9.1 through H-R9.5 | PT-MeMo manuscript at `docs/papers/` (methodology-complete drafts 1–4 at SHA `f8b1888`) | — | `LICENSE` + CC BY 4.0 Zenodo artefacts |
| **FG23/5 identity guardrail** FG23/5 (remuneration proportionality, Dual-regulated firms SYSC 19D, published 5 December 2023) MUST NEVER collide with FG22/5 (Consumer Duty, July 2022). FG23/5 was withdrawn 15 October 2025 via PS25/15; corpus copy predates withdrawal | `src/shiremoot_regulatory/normalize/section_ids.py` — `_DOCUMENT_SIGNALS` symmetric detector | `test_fg235_never_collides_with_fg225` (R2.6 flipped from strict-xfail) | `pytest tests/unit/test_normalize/test_section_ids.py::test_fg235_never_collides_with_fg225 -v` | CI green at `f6539fb` | `LICENSE` |

---

## Programme context

Shiremoot Regulatory is one of two **reference implementations** in a research
programme that operationalises Bank of England / PRA model risk compliance
(SS1/23) and adjacent UK and EU financial regulation through verifiable AI
governance primitives. The first reference implementation,
[Shiremoot Finance](https://github.com/karansehgal7/shiremoot-finance), ships a
**Shielded Q-MDP controller** — Q denoting the Q-function / action-value from
classical reinforcement learning after Littman, Cassandra and Kaelbling (1995) —
with a four-layer uncertainty gate: (i) **Inductive Conformal Prediction (ICP)**
point-score with finite-sample marginal-coverage guarantees (Vovk, Gammerman
and Shafer, 2005); (ii) **Conformalised Quantile Regression (CQR)** strictly
stricter lower bound (Romano, Patterson and Candès, 2019); (iii) Shannon-entropy
handback to a named Senior Manager Function holder; (iv) action-specific
tail-risk quantile floor via Conditional Value-at-Risk extracted from a
**Quantile Regression DQN** head (Dabney, Rowland, Bellemare and Munos, 2018).
Released under IEEE Transactions on Artificial Intelligence submission
(Manuscript ID `TAI-2026-Dec-A-03129`, under peer review since 26 December 2026)
and the sole-authored arXiv preprint "A Shielded Q-MDP Controller with
Verifiable Audit Invariants for Partially Observable Decision Systems under
PRA SS1/23" (Zenodo DOI `10.5281/zenodo.25268320`, CC BY 4.0).

Shiremoot Regulatory supplies the retrieval and reasoning layer that ingests the
regulatory corpus and makes it addressable by the shielded controller under the
same audit-invariant constraints. Both reference implementations are joint
instantiations of a single **Information-Preservation Theorem** with three
properties: (P1) verdict reconstruction given input evidence E and the
model-weight digest σ_Θ; (P2) admissibility witness recoverable from E and σ_Θ
via the four calibration-set quantiles {q_{1−α_j}}_{j=1}^{4}; (P3) tamper
evidence at 2^{-128} concrete security under the SHA-256 (NIST FIPS 180-4)
collision-resistance assumption.

On the Finance side (companion repo), these properties are instantiated through
tamper-evident SHA-256 audit-trail hashing on every controller commit action.
On the Regulatory side (this repo), the same theorem is instantiated through
parametric retrieval with versioned section-indexed provenance preserved across
the Memory / Executive protocol under **Group Relative Policy Optimisation
(GRPO)** — critic-free preference optimisation in which the learned value
baseline is replaced by a group-relative advantage estimator over k rollouts,
with Kullback–Leibler-to-reference regularisation preserving the on-policy
guarantees of standard policy-gradient reinforcement learning (after
Shao et al., 2024).

## Research question

How can a dense retrieval and generation system over fragmented
multi-jurisdiction regulatory corpora be trained under **Group Relative Policy
Optimisation** with a tier-aware **privileged-corpus citation-verifier reward**
that preserves section-level provenance, and how does that system compare
against Memory-as-a-Model (Quek et al., 2026) on accuracy, noise robustness,
and auditable attribution?

## Architecture

The production system is **dense retrieval-augmented generation (RAG)** with a
**Maximal Marginal Relevance (MMR)** reranker (Carbonell and Goldstein, 1998)
at λ = 0.5 default, trained via GRPO with a four-component reward:
- **Citation-accuracy strict** — exact match on `source/document/version/section` tuple
- **Citation-accuracy fuzzy** — hierarchical partial credit by tree distance in section-identifier space (descendant = 1.0, ancestor = 0.5, version mismatch = 0)
- **Natural Language Inference (NLI) faithfulness** — entailment score of generated claim against cited section body
- **Tier-aware weighting** — mirrors the Shielded Q-MDP four-layer gate structure on the regulatory side, with materiality tiers CRITICAL / MATERIAL / MODERATE / IMMATERIAL mapping to rule-breach-implying, guidance-affecting, informational, and procedural answer classes respectively

A **Memory-as-a-Model (MeMo)** research comparator arm (Quek et al., 2026,
arXiv:2605.15156, MIT CSAIL + NUS + A*STAR + Liquid AI + AI Singapore) runs
alongside the production system, measuring whether distillation into a Memory
model rivals real-time retrieval on accuracy, noise robustness, and citation
coverage. The MeMo arm is pinned at `arunv3rma/MeMo` commit
`a679d322cf7723185f14603a67595bf0bdf98c69` (2026-05-21). See
`docs/memo_scan_landed.md` for the full prior-art scan verdict and the
rationale for demoting MeMo from pre-scan primary mechanism to post-scan
research comparator — its 5-step reflection QA synthesis pipeline deliberately
removes document identifiers from training data, which conflicts with the
citation-accuracy reward that the Finance paper's audit-invariant framing
requires.

## Package layout

```
src/shiremoot_regulatory/
  corpora/        R1  per-source corpus harvesters (PRA / FCA / EBA / BoE),
                      rate limiting, snapshot manifest
  normalize/      R2  PDF→Markdown (pdfplumber + OCR fallback) +
                      HTML→Markdown (BeautifulSoup + readability-lxml) +
                      deduplication via 5-gram word shingling + 128 MinHash
                      permutations + LSH (Jaccard 0.85 same-source /
                      0.95 cross-source) + union-find clustering +
                      metadata enrichment + section-ID parse grammars (R2.6)
                      + end-to-end pipeline with atomic manifest.json (R2.7)
  retrieve/       R3  dense RAG baseline — section-boundary-aware chunking,
                      BGE-m3 embeddings (Chen et al., 2024), FAISS IndexFlatIP
                      with manifest-SHA-256 cache keying, MMR reranker, query API
  evaluation/     R4  benchmark loader + hierarchical nDCG / recall@k / MRR +
                      forbidden-rate + LLM-expansion protocol + runner
  training/       R5  GRPO training loop wrappers (HuggingFace TRL GRPOTrainer
                      + vLLM rollout + PEFT LoRA) [OPEN]
  rewards/        R6  tier-aware audit-invariant reward functions
                      (citation strict + fuzzy + NLI faithfulness +
                      hallucination penalty + tier weighting) [OPEN]
  memo/           R7  MeMo research comparator arm (NOT production) [OPEN]
  utils/              rate limiting, structured logging, reproducibility
```

## R-slice roadmap and ship status

| Slice | Scope | Status | Merge SHA |
|-------|-------|--------|-----------|
| **R1** | Corpus harvesters per source, rate limiter, snapshot manifest, per-source feasibility probe (12 target URLs, 25 Dec recheck 4/4 pass on drifted URLs) | ✅ CLOSED | `49b9bce` |
| **R2.1** | Scaffold `normalize/` submodule + section-ID schema (`source/document/version/section`) + FG23/5 guardrail (xfail-strict tests) | ✅ CLOSED | `b8f9b39` |
| **R2.2** | PDF → Markdown via pdfplumber with OCR fallback | ✅ CLOSED | `84b23d0` |
| **R2.3** | HTML → Markdown via BeautifulSoup + readability-lxml + markdownify | ✅ CLOSED | `0c5ce7c` |
| **R2.4** | Near-duplicate clustering via 5-gram word shingling + 128 MinHash permutations (Broder, 1997) + LSH (Leskovec, Rajaraman and Ullman, 2014) + union-find connected components | ✅ CLOSED | `1e72499` |
| **R2.5** | Metadata enrichment — jurisdiction, doctype (8-prefix mapping), publication date (ISO-8601 parsed from version slug), internal-references extraction | ✅ CLOSED | `3ba2948` |
| **R2.6** | `section_ids.parse()` per-source grammars (fg-style Part sticky, PRIN rule-type suffix, SS1/23 P-prefix zone switching, BoE MPR MPS, generic fallback) + FG23/5 ↔ FG22/5 identity collision detector; flips 2 R2.1 xfail tests | ✅ CLOSED | `f6539fb` |
| **R2.7** | End-to-end pipeline — `run_corpus()` orchestrator chaining harvester → pdf/html → parse → dedup → enrich → atomic `manifest.json`; per-document error isolation; R4 benchmark alignment invariant | ✅ CLOSED | `0ff5f5a` |
| **R3** | Dense RAG baseline — section-boundary-aware chunking, BGE-m3 embeddings (lazy load), FAISS IndexFlatIP with manifest-SHA cache keying, MMR reranker (λ = 0.5), query API | ✅ CLOSED | `f099432` |
| **R4** | Benchmark construction — 50 source-anchored seed pairs (CRITICAL 17 / MATERIAL 17 / MODERATE 11 / IMMATERIAL 5), hierarchical nDCG + recall + MRR + forbidden rate, LLM-assisted expansion protocol, tier-stratified splits 30 / 9 / 11 | ✅ CLOSED | `7356904` |
| **Housekeeping v1** | Deleted 3 stray tracked files (`commit_msg.txt`, duplicate root `r1_feasibility_run_log.txt`, shell-redirection accident) + empty `retrieval/` placeholder package (6 files, superseded by `retrieve/`) + its xfail test | ✅ CLOSED | `afef3d4` |
| **R1 touch (extended, 5 items)** | Add FG22/5 (Consumer Duty) + SS1/23 v2026-04 (April 2026 revision) + **SS2/21 (Outsourcing and third-party risk management)** harvester targets; rename `ss2-19-pra-expectations-prop` → `ss2-19-brexit-reporting-interpretation`; flip `neg-001` to positive pair once FG22/5 is ingested. SS2/21 addition unblocks Shiremoot Governance Registry empirical layer | ⏳ OPEN | — |
| **Corpus-verification script** | Reads `data/corpus-YYYY-MM/manifest.json`, cross-checks each R4 seed pair's evidence phrase against target section body (normalised whitespace, case-folded), flips `verification_status: source-anchored → corpus-verified` | ⏳ OPEN | — |
| **R5** | GRPO training loop — TRL `GRPOTrainer` + vLLM rollout + PEFT LoRA + placeholder exact-match citation reward + T1 convergence smoke on Qwen2.5-0.5B (local Alienware 8 GB VRAM), then Qwen2.5-1.5B via 4-bit QLoRA | ⏳ OPEN | — |
| **R6** | Reward refinement — citation strict + fuzzy + NLI faithfulness + hallucination penalty + tier-aware weighting + temporal-validity scoring (FG23/5 withdrawal, SS1/23 April 2026 revision awareness) | ⏳ OPEN | — |
| **R7** | MeMo comparator arm pinned at `arunv3rma/MeMo@a679d322` — measured vs dense RAG baseline on accuracy + noise robustness + citation coverage | ⏳ OPEN | — |
| **R8** | Ablation suite + T2 publication-grade run at Qwen2.5-7B + paper writing | ⏳ OPEN | — |
| **R9** | Provenance-Tagged MeMo (PT-MeMo) micro-paper — prior-art gate passed with reframe at SHA `4251cc8`, drafts 1–4 methodology-complete at SHA `f8b1888`, feasibility gate OPEN | ⏳ CONDITIONAL-GO | — |

**Current test baseline** at main `afef3d4`: **237 passed / 8 skipped / 6 xfailed**.

**CI preflight discipline** validated on SEVEN consecutive single clean PRs
under the locked 4-gate workflow (ruff check → ruff format --check → mypy
strict → pytest + coverage): R2.4 → R2.5 → R3 → R4 → R2.6 → R2.7 → housekeeping v1.

See `docs/research_scope.md` for per-slice detail and `docs/reward_design.md`
for the R6 tier-invariant hypothesis.

## Shiremoot Governance Registry (companion scope — 7th reference implementation)

The upcoming **Shiremoot Governance Registry** (Q2 2027+ build) is the
composition-layer reference implementation that wraps Shiremoot Finance and
Shiremoot Regulatory into a formal **Information-Preservation Protocol** from
three primitives:

1. **Merkle-anchored provenance** — SHA-256 content-addressed evidence vault
   with hash-chained audit, instantiated git-native first (GPG-signed tags +
   signed commits + submodules) with per-review-comment / per-PMA /
   per-SLA-breach evidence-record granularity;
2. **Shielded POMDP decision processes** — action committed only if the
   deterministic shield proof holds across the four-layer uncertainty gate
   (ICP + CQR + Shannon-entropy + CVaR tail-risk);
3. **Retrieval-augmented verification** — separate verifier from actor, with
   the verifier scored on provenance-preservation metrics rather than on task
   reward.

Includes a **Cryptographic Bill of Materials (CBOM)** inventory layer aligned
with the UK **National Cyber Security Centre** crypto-agility migration
roadmap (discovery by 2028, essential systems by 2031, complete migration by
2035) — hybrid Ed25519 + **ML-DSA-65 (NIST FIPS 204)** commit-root signatures
and hybrid X25519 + **ML-KEM-768 (NIST FIPS 203)** key establishment, with
SHA-384 / **SHA-3-256 (NIST FIPS 202)** hash-agility substitution available on
drop-in replacement of the hash primitive. The CBOM layer addresses
harvest-now-decrypt-later risk for the seven-year PRA regulatory retention of
model-risk records.

SS2/21 outsourcing and third-party-risk corpus coverage (added in the next
R1 touch above) provides the empirical anchor for the Governance Registry
theorem paper targeting NeurIPS 2027 SafeGenAI workshop and ICLR 2027
Trustworthy ML workshop.

## Installation

```bash
# Development + corpus harvesters + normalisation
pip install -e ".[dev,corpora,normalize]"

# + dense retrieval (R3 onwards)
pip install -e ".[dev,corpora,normalize,retrieval]"

# Training (R5 onwards)
pip install -e ".[dev,corpora,normalize,retrieval,train]"

# With MeMo comparator arm (R7)
pip install -e ".[dev,corpora,normalize,retrieval,train,memo]"
# Then clone and pin MeMo itself out-of-tree:
git clone https://github.com/arunv3rma/MeMo
cd MeMo && git checkout a679d322cf7723185f14603a67595bf0bdf98c69
pip install -r memo_requirements.txt
```

## Compute tiers

Development on a Windows MSI gaming laptop covers R1 through R4 (I/O, CPU, and
embedding-generation workloads). An **Alienware RTX GeForce 5050 Laptop GPU
(8 GB VRAM)** covers R5 GRPO convergence smoke tests on Qwen2.5-0.5B with
LoRA, then Qwen2.5-1.5B via 4-bit QLoRA (local-first execution — compute plan
corrected 24 December 2026, supersedes 13 December 2026 cloud-rental plan).
Cloud rental (Lambda Labs or RunPod L40S 48 GB, ~$30–80 per run) becomes the
fallback only if local 1.5B QLoRA hits a hard ceiling. T2 publication-grade
training on Qwen2.5-7B still runs on rented cloud (2–4× A100 80 GB or 1–2×
H100, ~$200–500 per run) if the paper calls for it. Honest caveat: 0.5B
results may be uninformative per Cite Pretrain (arXiv:2506.17585), which
reports supervised-only intrinsic citation-precision ceiling of 24–33% at 7B.

## Licence

Research-visibility licence. © Karan Sehgal 2026, all rights reserved. UK IPO
filing reserved. This repository is public under a research-visibility licence
for RAEng Route 4 assessors, Royal Society Global Talent reviewers, PhD
supervisors, and IEEE / journal reviewer verification — not an open-source
grant. No MIT, Apache, BSD, CC-BY, or GPL variant is in play for this
repository. External contributions are not accepted on core modules,
preserving sole technical authorship for programme evidence. Zenodo
reproducibility artefacts under CERN provenance are released separately under
**CC BY 4.0** (see Shiremoot Finance Zenodo DOIs `10.5281/zenodo.25268320`
for the Shielded Q-MDP preprint and `10.5281/zenodo.25267682` for the H1–H6
Falsifiable Hypothesis Suite preprint).

No AI-assistant co-authorship attribution appears in any commit history, pull
request body, or release note. Verified git log policy maintained across the
Shiremoot programme repositories.

## Citation

See `CITATION.cff`.
