# R9 Track B + Track C Update — PT-MeMo Prior-Art Dossier

**Date**: 14 December 2026 (Track B landed) + 14 December 2026 (Track C integrated)
**Scan models**: Opus 5.5 (Track A broad, Track B verification, Track C pre-submission); Opus 4.7 (verdict processing)
**Operator**: K. Sehgal
**R9 status**: conditional-go STAYS — prior-art gate PASSED with reframed claim after three scan passes; feasibility gate OPEN

---

## Scope

This document supplements `docs/pt_memo_scan_landed.md` with findings from two verification scan passes:

- **Track B** (14 Dec 2026, landed at commit 88e3b04 via PR #7): identified RING (arXiv:2608.01630) as closest prior art, introduced ablation arm A2' and hypothesis H-R9.5.
- **Track C** (14 Dec 2026, integrated into this document): pre-submission re-verification of six works from the original rule-out list (Self-RAG, CiteFix, RARR, Attributed QA, MemGPT, MemoryBank); refined RING reward description from "LCS overlap only" to full composite reward; tightened three of five novelty-dimension claims.

The parent scan document identified the broad PT-MeMo neighbourhood. These Track B+C updates refine the characterisation of RING (which the original scan understated), verify six previously-unverified works, and sharpen the claim wording.

---

## 1. Track B scan brief (sent to Opus 5.5)

Narrow-scope verification pass targeting five specific neighbourhoods that the Track A broad scan may have missed:

1. RL-trained generative retrieval that outputs answers with citations (not just document IDs)
2. RL for citation-aware generation where the citations resolve to internal knowledge
3. RL for parametric knowledge recall with evidence (not just answer accuracy)
4. RL for provenance-tagged memory in LLMs
5. RL for retrieval-from-weights (as opposed to retrieval-from-corpus)

## 2. Track B verdict

**Verdict: FURTHER-NARROW — not blocked.** RING identified as closest prior art; PT-MeMo claim narrowed to five remaining distinct dimensions.

## 3. RING — closest prior art (Track B + Track C corrections)

### Citation details (corrected in Track C)

- **Paper**: RING: Retrieval-Internalized Generation for Continual Large-Scale Knowledge Injection
- **Authors**: Shicheng Xu (first author — **not** Wenhao Xu as earlier draft stated), Liang Pang, Liyi Chen, Zihao Wei, Jingcheng Deng, Yan Gao, Yi Wu, Yao Hu, Huawei Shen, Xueqi Cheng
- **Affiliations**: State Key Laboratory of AI Safety, Institute of Computing Technology, CAS + University of Chinese Academy of Sciences + Xiaohongshu Inc.
- **arXiv**: 2608.01630 — arXiv-only preprint at the Draft 4 cutoff; re-check for peer-reviewed venue before camera-ready.
- **Group continuity**: same authors (Xu, Pang, Shen, Cheng) as SearChain; the ICT-CAS group is actively publishing in this space, expect further variants.

### RING's RL reward — composite, not LCS-only (corrected in Track C)

**Earlier Track B description (superseded)**: "RING uses Longest Common Subsequence (LCS) overlap between recalled evidence titles/content and ground-truth evidence as its search reward."

**Corrected Track C description**: RING's reinforcement-learning reward is composite, with three terms:

1. A **format term** — rewards well-formed `<retrieval>...</retrieval>` + `<answer>...</answer>` output structure.
2. A **search term** — normalised LCS overlap between the model's recalled evidence block and the ground-truth evidence passage titles and content, combined with an exact-match check.
3. An **answer term** — judged by a separate large language model (Qwen3-30B-A3B in the published configuration). The judge scores whether the generated answer is correct overall.

**Critical property of RING's answer judge**: it does **not** hold privileged ground-truth corpus access. It scores the answer against the question, not against a passage mapping.

### Architectural overlap with PT-MeMo (unchanged from Track B)

RING internalises a corpus of retrievable evidence into the parameters of a single large language model via Continued Pre-Training (CPT) + Supervised Fine-Tuning (SFT) + Reinforcement Learning (GSPO), with the retrieval expertise concentrated in a Mixture-of-Memory Experts (MoE) architectural conversion. At inference, a single forward pass emits a `<retrieval>...</retrieval>` block containing recalled evidence fragments, followed by an `<answer>...</answer>` block containing the generated response.

**Three material dimensions of overlap:**

1. RL-trained retrieval directly from model parameters (no external corpus at inference)
2. End-to-end training over the retrieval-then-generate path (no pipeline decomposition)
3. Reward signal applied to the recalled evidence, not just the answer

### Dimensions where RING does NOT occupy PT-MeMo's space (five remaining after Track B + Track C)

1. **Reward privilege and granularity** (reframed in Track C): RING's answer judge scores overall answer correctness **without** privileged corpus access. PT-MeMo's verifier scores **per-claim attribution** **with** privileged ground-truth corpus access. The distinction is not "LLM judge vs no LLM judge" but "non-privileged answer-correctness judge vs privileged per-claim attribution verifier".

2. **Answer attribution**: RING's `<answer>` block contains no inline citations; the `<retrieval>` block carries evidence text separately. PT-MeMo produces cited answers where each atomic claim carries a hierarchical source identifier of the form `<source>/<document>/<version>/<section>`.

3. **Model split**: RING uses a single model (MoE-converted). PT-MeMo decouples into Memory (recall, parametrised) and Executive (synthesis + citation) models, communicating via a 3-stage protocol.

4. **Provenance metric granularity** (reframed in Track C): RING evaluates on QA accuracy and evidence recall. PT-MeMo introduces a **versioned section-level** provenance accuracy metric at `<source>/<document>/<version>/<section>` resolution. The attribution-measurement principle itself is not novel (Attributed QA, Bohnet et al. 2022, is the standard reference); the novelty is the versioned, section-level granularity required by the regulatory audit setting.

5. **Parametric-first abstention** (reframed in Track C): RING has no abstention mechanism. PT-MeMo defines a first-class abstention path — if the Memory model's confidence falls below threshold, control hands back to a traditional RAG pipeline with full corpus access. This parametric-first-with-abstention design is **architecturally related to Self-RAG's on-demand retrieval decision** (Asai et al. ICLR 2024 oral), with the inversion that Self-RAG's base case is retrieval-off-by-default whereas PT-MeMo's base case is parametric-first.

---

## 4. Reframed narrowed claim (locked after Track C)

**Previous (broad) claim** — DROPPED:
> "First RL-trained retrieval from model weights with provenance."

**Reframed (narrowed) claim** — LOCKED:
> *The first privileged-verifier reward (with privileged ground-truth corpus access, scoring per-claim attribution) for RL-trained parametric retrieval, demonstrated inside a decoupled Memory/Executive protocol with versioned hierarchical section-level identifiers (`<source>/<document>/<version>/<section>` resolution), measured as end-to-end provenance preservation and ablated against the full composite reward of Xu et al. 2026 (RING, arXiv:2608.01630) comprising format, LCS-overlap search, and non-privileged LLM-judged answer terms.*

Five dimensions of novelty remain after Track B + Track C, each defensible and each unoccupied in RING:

1. Privileged-verifier reward with per-claim attribution granularity (RING uses non-privileged composite reward)
2. Decoupled Memory/Executive protocol (RING is single-model MoE)
3. Versioned hierarchical section-level identifiers at `<source>/<document>/<version>/<section>` resolution (RING uses title/content text; SR-KI uses KB triple IDs)
4. Versioned section-level provenance preservation as evaluation metric (RING uses QA accuracy; Attributed QA measures general attribution but not at this granularity)
5. Parametric-first abstention with RAG handback (RING has no abstention; Self-RAG has adaptive retrieval but with inverted default)

---

## 5. Revised experimental arm A2' (Track C correction)

**Earlier Track B description (superseded)**: "Arm A2' ports RING's LCS-overlap search reward only."

**Corrected Track C description**: Arm A2' ports RING's **full composite reward** (format term + LCS-overlap search term + non-privileged LLM-judged answer term, matching RING's published specification). This correction is important because a reviewer could otherwise say the baseline was weakened on purpose.

**Arm A2' revised specification**:

| Property | Setting |
|---|---|
| Base model | Qwen2.5-1.5B (same as PT-MeMo A2) |
| Trainer | GRPO (TRL `GRPOTrainer`, not GSPO) |
| Reward | **Full composite**: format term + LCS-overlap search term + LLM-judged answer term (judge: Qwen3-30B-A3B or similar, **no** privileged corpus access) |
| Protocol | PT-MeMo Memory-Executive 3-stage pipeline (architecture retained, reward swapped) |
| Purpose | Direct head-to-head against A2 (privileged verifier reward) isolating the **reward privilege and granularity dimension** |

**Rationale**: the A2 vs A2' comparison now cleanly isolates the single design dimension that differs — the reward's privileged corpus access and per-claim attribution granularity. Architecture, identifier format, abstention mechanism, and trainer are all held constant. A reviewer cannot argue the baseline was weakened; the composite reward being ported is RING's own specification.

---

## 6. Falsifiable hypothesis H-R9.5 (Track C restatement)

**H-R9.5 (privileged verifier reward vs RING composite non-privileged reward)**:
> On the PT-MeMo evaluation set, the mean section-level provenance accuracy of Arm A2 (privileged verifier reward with per-claim attribution scoring) exceeds that of Arm A2' (RING full composite reward with non-privileged LLM answer judge) by a margin whose paired-bootstrap 95% confidence interval excludes zero.

**Verdict semantics**:
- **PRIVILEGED_WINS**: CI lower bound > 0 (privileged verifier decisively better)
- **COMPOSITE_WINS**: CI upper bound < 0 (RING composite non-privileged reward decisively better — retire privileged verifier design)
- **INCONCLUSIVE**: CI straddles zero

**Kill criterion**: if H-R9.5 reports COMPOSITE_WINS at both 1.5B and 3B scales, retire the privileged-verifier-reward novelty claim and reframe PT-MeMo around the remaining four dimensions.

---

## 7. Track C pre-submission citation re-verification (14 Dec 2026)

Pre-submission re-verification pass covering six works that appeared on the original rule-out list but were not freshly verified in Track A or Track B. Each verified under the three-part rule-out test: a work OCCUPIES PT-MeMo's space if it does all three of (i) uses RL for training, (ii) produces cited answers with internal evidence attribution, (iii) operates on parametric retrieval from model weights. **All six cleared.**

### 7.1 Self-RAG — CLEARED

- **Citation**: Asai, Wu, Wang, Sil, Hajishirzi. "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection." ICLR 2024 (oral). arXiv:2310.11511.
- **Method**: single LM trained via supervised fine-tuning on special "reflection tokens" (retrieval tokens + critique tokens) to adaptively retrieve and self-critique.
- **Rule-out test**: fails (i) — supervised, not RL; fails (iii) — external retriever, not parametric.
- **Impact on PT-MeMo**: tightened Dim 5 to "parametric-first abstention with RAG handback"; cited Self-RAG as the architectural precedent for the on-demand retrieval decision. The paper now positions PT-MeMo as a reinforcement-learning-trained, parametric-first variant of the same adaptive-retrieval principle.

### 7.2 CiteFix — CLEARED

- **Citation**: Maheshwari, Tenneti, Nakkiran. "CiteFix: Enhancing RAG Accuracy Through Post-Processing Citation Correction." ACL 2025 Industry Track, pages 310-317. arXiv:2504.15629. (Amazon.)
- **Method**: post-generation citation correction via keyword + semantic matching, fine-tuned BERTScore model, and lightweight LLM check.
- **Rule-out test**: fails all three. Post-hoc, no RL, external retrieval.
- **Impact on PT-MeMo**: added to Related Work §III.D as a post-hoc attribution method; distinct from PT-MeMo's at-inference cited-answer production.

### 7.3 RARR — CLEARED

- **Citation**: Gao, Dai, Pasupat, Chen, Chaganty, Fan, Zhao, Lao, Lee, Juan, Guu. ACL 2023, pages 16477-16508. arXiv:2210.08726. (Existing bib entry was correct.)
- **Method**: post-hoc attribution via few-shot prompting and web search.
- **Rule-out test**: fails all three.
- **Impact on PT-MeMo**: existing Related Work §III.D citation retained.

### 7.4 Attributed QA — CLEARED, bib corrected

- **Citation**: Bohnet et al. arXiv:2212.08037 (arXiv-only; no peer-reviewed venue found).
- **Method**: evaluation framework and architecture benchmark for attributed question answering. Takes a question, returns (answer, unit-ID) pair.
- **Rule-out test**: fails (i) — no RL.
- **Impact on PT-MeMo**: this is the **standard reference** for attribution measurement. Dim 4 reframed from "provenance preservation as evaluation metric" to "**versioned section-level** provenance preservation as evaluation metric"; Attributed QA cited as the general attribution-measurement precedent in both §III.C and §VII.
- **Bib correction**: the earlier draft had made-up and missing names in the author list. **Corrected full list of 22 authors**: Bohnet, Tran, Verga, Aharoni, Andor, Soares, Ciaramita, Eisenstein, Ganchev, Herzig, Hui, Kwiatkowski, Ma, Ni, Saralegui (Lierni Sestorain), Schuster, Cohen, Collins, Das, Metzler, Petrov, Webster. (Removed "Sapiezynski, Piotr" and "Saralegui, Alexander" — both were hallucinated.)

### 7.5 MemGPT — CLEARED

- **Citation** (v2): Packer, Wooders, Lin, Fang, Patil, Stoica, Gonzalez. arXiv:2310.08560. (UC Berkeley. arXiv-only.)
- **Method**: external virtual-memory paging architecture, inspired by OS hierarchical memory. Function-calling interface for paging between fixed context and external storage.
- **Rule-out test**: fails all three.
- **Impact on PT-MeMo**: added to Related Work §III.G as an external memory architecture; distinct from PT-MeMo's parametric retrieval.

### 7.6 MemoryBank — CLEARED

- **Citation**: Zhong, Guo, Gao, Ye, Wang. AAAI 2024, DOI 10.1609/AAAI.V38I17.29946. arXiv:2305.10250.
- **Method**: external long-term memory store for sustained chat, with Ebbinghaus forgetting-curve-based updates.
- **Rule-out test**: fails all three.
- **Impact on PT-MeMo**: added to Related Work §III.G alongside MemGPT.

---

## 8. SR-KI tightening (Track C refinement)

The AAAI 2026 version of SR-KI (Yu, Huang, Liu) is trained to **predict each piece of knowledge together with its ID**, providing supervised parametric source-ID attribution over knowledge-base triples. This is the strongest published precedent for parametric source-ID output.

**Distinction from PT-MeMo** (three dimensions):

1. SR-KI is supervised-only; PT-MeMo uses RL with the privileged verifier reward.
2. SR-KI operates over knowledge-base (subject, relation, object) triple IDs; PT-MeMo operates over versioned hierarchical section identifiers of the form `<source>/<document>/<version>/<section>`.
3. SR-KI injects knowledge through the KV cache; PT-MeMo updates weights.

**Impact on Dim 3 claim**: PT-MeMo does not claim to be the first parametric source-ID-outputting method. Dim 3 rests on the **combination** of RL + privileged verifier + versioned hierarchical section identifiers.

**Updated citation**: Bohan Yu, Wei Huang, Kang Liu. AAAI 2026, Singapore, pages 34486-34494, DOI 10.1609/aaai.v40i41.40747. arXiv:2511.06446.

---

## 9. R9 status after Track B + Track C

| Gate | Status | Evidence |
|---|---|---|
| Prior-art gate | **PASSED** | 22+ works reviewed across Tracks A/B/C; RING identified; all 6 Track C works cleared; 5 novelty dimensions remain defensible |
| Feasibility gate | **OPEN** | Awaiting H-R9.1 + H-R9.5 at Qwen2.5-1.5B rented compute |
| Kill criterion | **UPDATED (Track C)** | H-R9.5 reporting COMPOSITE_WINS at both 1.5B and 3B retires privileged-verifier-reward claim; reframe around remaining four dimensions |
| Window pressure | **MODERATE-HIGH** | ICT-CAS group (RING authors) actively publishing in this space |

---

## 10. Scan provenance

- **Track A scan**: Opus 5.5, 13 December 2026 (broad scan)
- **Track B scan**: Opus 5.5, 14 December 2026 (RL-trained retrieval-from-weights verification)
- **Track C scan**: Opus 5.5, 14 December 2026 (pre-submission citation re-verification for 6 works; author list verification for 7 "to be verified" bib entries)
- **Verdict processing**: Opus 4.7, 14 December 2026
- **Operator**: K. Sehgal (Shiremoot programme principal)

### Verified citations after all three tracks

MeMo (2605.15156), RING (2608.01630 — authors corrected), Cite Pretrain (2506.17585), Khalifa 2024 (2404.01019), DSI (2202.06991), 1-PAGER (2310.16568), RICHES (2024.emnlp-main.502), Ground-GRPO (2506.15522), GenProve (2026.acl-long.228), SR-KI (2511.06446, AAAI 2026 — full citation locked), TCA (2608.12049, CIKM '26 Rome — author list locked), EG-GRPO (2605.14434, CIKM '26 — author list locked pending Wang ordering check), Retrieval-GRPO (2511.13885 — year corrected to 2025), Knowledgeable-R1 (2506.05154, ICLR 2026 — title corrected to "Resisting Contextual Interference in RAG via Parametric-Knowledge Reinforcement"), Cartridges (2506.06266), Beyond Reasoning (2605.07153 — author list locked), **Self-RAG (2310.11511, ICLR 2024 oral — NEW)**, **CiteFix (2504.15629, ACL 2025 Industry Track — NEW)**, **MemGPT (2310.08560 — NEW)**, **MemoryBank (2305.10250, AAAI 2024 — NEW)**, CIKM '25 generative retrieval (10.1145/3746252.3761136, first author Bo Xu; full co-author list still pending ACM DL fetch).

### One remaining open item for camera-ready

- Full co-author list for `xu2025grdriven` (CIKM '25 generative retrieval, DOI 10.1145/3746252.3761136): ACM page was not successfully fetched in Track C; confirmed first author Bo Xu. Fetch from ACM DL and update before camera-ready.

---

**Next action for R9**: proceed to feasibility gate testing at Qwen2.5-1.5B with Arms A0, A1, A2, A2' (now with full composite reward), A3 running H-R9.1 + H-R9.5 as the go/no-go.

**Next action for PT-MeMo paper draft**: Draft 5 fills the Evaluation section with real feasibility-run numbers; Draft 6 is arXiv v1.
