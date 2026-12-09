# Research scope

Second sub-product of the Shiremoot family. The research question, programme
context, and R-slice ledger below are the anchor for all downstream design
decisions; changes to this document carry over into the paper submission
anchor and the reward design.

## Research question

How can a dense retrieval and generation system over fragmented
multi-jurisdiction regulatory corpora be trained under Group Relative Policy
Optimisation with a tier-aware reward function that preserves citation
provenance, and how does that system compare against Memory-as-a-Model
(Quek et al 2026) on accuracy, noise robustness, and auditable attribution?

## Programme position

Shiremoot Regulatory is the second sub-product of the Shiremoot research
programme. Shiremoot Finance (first sub-product) supplies the Shielded Q-MDP
controller; this sub-product supplies the retrieval and reasoning layer that
feeds regulatory knowledge into the controller under the same audit-invariant
constraints.

The programme-level theoretical invariant is information preservation under
regulatory accountability: Shiremoot Finance preserves decision provenance
via the tamper-evident SHA-256 audit trail on controller actions; Shiremoot
Regulatory preserves source provenance via citation-aware retrieval and
citation-accurate generation. Both invariants trace back to PRA SS1/23
Principle 1 (named accountability) and to the ISA 315/540 audit requirements
on model-supported processes.

## R-slice ledger

### R1 — corpus harvesters (~2 weeks)

Per-source harvesters for the Prudential Regulation Authority, Financial
Conduct Authority, European Banking Authority, and Bank of England. Each
harvester includes a token-bucket rate limiter (1 req/sec per host), robust
retry logic, and a snapshot manifest that captures URL, fetch timestamp, HTTP
status, SHA-256 content hash, and file path for every fetched document.

R1 opens with a per-source feasibility probe (three test documents per source,
end to end) to measure scraper surface before building full pullers. If a
source requires JavaScript rendering (EBA publications search is the
suspected candidate), that source gets a dedicated Playwright-based puller
while the others stay on httpx.

Deliverables: `shiremoot_regulatory/corpora/{pra,fca,eba,boe,manifest}.py`,
reproducibility invariant documented in `docs/corpus_sources.md`,
attribution file in `corpus-YYYY-MM/LICENSES.md`.

### R2 — corpus normalisation (~1-2 weeks)

PDF and HTML to markdown with structural metadata preserved. PDFs branch on
quality — structured PDFs go through pdfplumber; scanned RTS and ITS
documents from EBA go through tesseract OCR with confidence telemetry logged
per document. HTML goes through BeautifulSoup and markdownify. A near-duplicate
dedup pass removes repeated boilerplate using shingling and minhash.

Deliverables: `shiremoot_regulatory/extraction/{pdf,html,dedup}.py` with
quality telemetry logged to the manifest extension.

### R3 — dense RAG baseline (~1 week)

The production retrieval system. Section-boundary-aware chunking preserves
rule hierarchy (e.g. SS1/23 §2.4 stays as an addressable unit), with BGE-m3
or E5-large-v2 embeddings, FAISS vector store, and an MMR reranker for
diversity. Top-level `retrieve(query, k)` API surfaces the baseline for the
training and evaluation layers.

### R4 — benchmark construction (~2 weeks)

The regulatory QA benchmark. R4 opens with 50 hand-authored QA pairs covering
known SS/PS/CP documents — enough to smoke-test the training loop. Full
benchmark grows in parallel with R5-R6 using LLM-assisted expansion with
mandatory human review. Metrics: retrieval recall at k, generation
faithfulness via NLI judge, citation accuracy strict and fuzzy. This is the
component that will most likely bottleneck the paper timeline; building a
reviewer-defensible benchmark is a paper in itself.

### R5 — GRPO training loop (~1-2 weeks)

TRL `GRPOTrainer` integration with vLLM for rollout and PEFT LoRA for
memory-efficient adaptation. R5 lands with a placeholder exact-match citation
reward and the first T1 convergence test on Qwen2.5-0.5B. If loss drops and
reward moves monotonically, the pipeline works; capability is then scaled on
T2 at R8.

### R6 — reward function refinement (~2 weeks)

The four-component reward: strict and fuzzy citation accuracy, NLI-based
faithfulness via cross-encoder judge, hallucination penalty for ungrounded
claims, and tier-aware weighting across CRITICAL / MATERIAL / MODERATE /
IMMATERIAL answer classes. The tier-aware component is tested as a
hypothesis — R6 compares flat weighting against tier-aware weighting and
reports whichever is stronger as the honest result. Full detail in
`docs/reward_design.md`.

### R7 — MeMo comparator arm (~2-3 weeks)

The MeMo research arm, pinned at `arunv3rma/MeMo@a679d322`. R7 measures
MeMo against the dense RAG baseline on accuracy, noise robustness, and
citation coverage. Expected result on the third axis is low MeMo coverage
because MeMo's 5-step reflection QA synthesis pipeline deliberately removes
document IDs from training data. See `docs/memo_scan_landed.md` for the
scan verdict that drives this R7 scope.

### R8 — ablations, publication-grade run, paper writing (~3-4 weeks)

Full ablation suite across embedding model, reranker, reward components, and
MeMo arm. T2 publication-grade GRPO run on Qwen2.5-7B. Paper submission as
the Shiremoot Regulatory methods paper, sole-authored Karan Sehgal, Kent
Business School, K.Sehgal@kent.ac.uk, per the author convention locked on
the Shielded Q-MDP paper.

### R9 — PT-MeMo micro-paper (conditional)

Conditional on (a) prior-art scan ruling out Self-RAG, Attributed QA, RARR,
CiteFix, SearChain, MemGPT, MemoryBank, and Cartridges combinations at this
exact point in the design space, and (b) small-scale feasibility probe on a
100-doc PRA subcorpus confirming citation accuracy is learnable at
Qwen2.5-0.5B scale.

If both pass, PT-MeMo becomes a micro-paper: provenance-tagged reflection QA
synthesis plus RL on the Memory model with citation reward. The idea fills
an author-admitted gap in Quek et al's impact statement and gives GRPO a
principled role in the MeMo family. Target venue candidates: NeurIPS Safe ML
Workshop 2027, ICLR 2027 Trustworthy AI, or IEEE TAI short paper.

## Cross-pillar invariants with Shiremoot Finance

The Shiremoot family shares a four-layer gate structure. Finance uses it for
decision control (point-score, lower-bound, entropy handback, tail-risk
floor). Regulatory uses it for reward composition (citation strict and fuzzy,
NLI faithfulness, hallucination penalty, tier-aware weighting). The cross-
pillar invariant is tested empirically in R6 — if tier-aware weighting fails
to improve the reward signal, we drop the invariant and report the honest
negative result.
