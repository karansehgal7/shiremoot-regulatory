# R9 Track B Update — PT-MeMo Verification Scan Landed

**Date**: 14 December 2026
**Scan model**: Opus 5.5 (verification pass); Opus 4.7 (verdict processing)
**Operator**: K. Sehgal
**R9 status**: conditional-go STAYS — prior-art gate PASSED with further-narrowed claim; feasibility gate OPEN

---

## Scope

This document supplements `docs/pt_memo_scan_landed.md` with the Track B verification scan findings and documents the delta for `docs/reward_design.md`. The parent scan document identified the broad PT-MeMo neighbourhood; this update adds the closest prior art (RING) found by the Track B verification pass, introduces a new ablation arm (A2') to test the reframed claim, introduces a new falsifiable hypothesis (H-R9.5), and locks the sharpened contribution statement.

Future revisions of `docs/pt_memo_scan_landed.md` and `docs/reward_design.md` should merge the inserts in §8 and §9 of this document into those files directly; this standalone delta preserves the full Track B provenance trail in the meantime.

---

## 1. Track B scan brief (sent to Opus 5.5)

The Track B brief was a narrow-scope verification pass targeting five specific neighbourhoods that the Track A broad scan may have missed:

1. RL-trained generative retrieval that outputs **answers with citations** (not just document IDs)
2. RL for citation-aware generation where the citations resolve to **internal knowledge** rather than an external corpus
3. RL for parametric knowledge recall **with evidence** (not just answer accuracy)
4. RL for **provenance-tagged** memory in LLMs
5. RL for **retrieval-from-weights** (as opposed to retrieval-from-corpus)

Each neighbourhood was accompanied by a specific rule-out criterion: find the closest published work, state whether it occupies PT-MeMo's claimed space, and if yes, state what dimension of overlap and what remains distinct.

## 2. Track B verdict

**Verdict: FURTHER-NARROW — not blocked.**

One new high-overlap work was identified (RING), and the PT-MeMo claim must be narrowed to drop "first RL retrieval/evidence from weights" and sharpen to the five remaining distinct dimensions.

## 3. New prior art — RING

### Citation details

- **Paper**: Retrieval-Internalized Generation (RING)
- **Authors**: Xu, Pang, Chen, Wei, Deng, Gao, Wu, Hu, Shen, Cheng
- **Affiliation**: Institute of Computing Technology, Chinese Academy of Sciences (ICT-CAS) + Xiaohongshu
- **arXiv**: 2608.01630 (dated inferred as August 2026)
- **Venue**: UNCONFIRMED — must be verified via web search before formal citation in any paper
- **Group continuity**: same authors (Xu, Pang, Shen, Cheng) as SearChain; the ICT-CAS group is actively publishing in this space, expect further variants

### Architectural overlap with PT-MeMo

RING internalises a corpus of retrievable evidence into the parameters of a single large language model via Continued Pre-Training (CPT) + Supervised Fine-Tuning (SFT) + Reinforcement Learning (GSPO, not GRPO), with the retrieval expertise concentrated in a Mixture-of-Memory Experts (MoE) architectural conversion. At inference, a single forward pass emits a `<retrieval>...</retrieval>` block containing recalled evidence fragments, followed by an `<answer>...</answer>` block containing the generated response.

**Three material dimensions of overlap:**

1. RL-trained retrieval directly from model parameters (no external corpus at inference)
2. End-to-end training over the retrieval-then-generate path (no pipeline decomposition)
3. Reward signal applied to the recalled evidence, not just the answer

### Dimensions where RING does NOT occupy PT-MeMo's space

1. **Reward signal**: RING uses Longest Common Subsequence (LCS) overlap between recalled evidence titles/content and ground-truth evidence as its search reward. PT-MeMo proposes a privileged-verifier reward where a separate verifier model with ground-truth corpus access adjudicates attribution correctness.

2. **Answer attribution**: RING's `<answer>` block contains **no inline citations**; the `<retrieval>` block carries evidence text separately. PT-MeMo produces cited answers where each atomic claim in the answer carries a hierarchical source identifier of the form `<source>/<document>/<version>/<section>`.

3. **Model split**: RING uses a single model (MoE-converted). PT-MeMo decouples into Memory (recall, parametrised) and Executive (synthesis + citation) models, communicating via a 3-stage protocol.

4. **Provenance metric**: RING evaluates on QA accuracy and evidence recall; PT-MeMo introduces a strict section-level provenance accuracy metric (did each cited claim's section identifier match the source).

5. **Abstention-to-RAG handback**: PT-MeMo defines a first-class abstention path — if the Memory model's confidence falls below threshold, control hands back to a traditional RAG pipeline with full corpus access. RING has no abstention mechanism.

### Tightening note on trainer-vs-reward separation

RING uses GSPO (Group Sequence Policy Optimization) as its RL trainer; PT-MeMo uses GRPO via TRL's `GRPOTrainer`. For the A2' ablation (see §6), we port **only RING's reward function** into our GRPO pipeline — not RING's trainer and not its MoE architectural conversion. Mixing a reward function from one paper with a trainer from another framework is standard and reviewer-defensible, provided the paper explicitly notes the mix and discusses the independence of the two choices in the design-space analysis.

## 4. Cleared threats

### RICHES (Jain et al, EMNLP 2024, 2024.emnlp-main.502)

Constrained decoding with interleaved retrieval; **no RL training**. Prompting/decoding approach only. Does not occupy PT-MeMo's RL-trained-citation space.

### Generative retrieval with RL (CIKM'25 dl.acm.org/doi/10.1145/3746252.3761136, TCA arXiv:2608.12049, EG-GRPO arXiv:2605.14434, Retrieval-GRPO arXiv:2511.13885)

All emit retrieval identifiers (docids, semantic cluster IDs) as output, not cited answers with resolved evidence. Score PT-MeMo distinct.

### SR-KI (AAAI 2026, arXiv:2511.06446)

Supervised attention + KV-cache knowledge integration. Narrows PT-MeMo slightly: SR-KI shows that knowledge can be injected post-training via KV-cache rather than full weight updates, which is a feasibility-relevant comparator. But SR-KI is supervised, not RL-trained, and does not produce cited answers. Not a direct threat; cite as feasibility comparator in §II Background.

### Beyond Reasoning (arXiv:2605.07153), EMNLP 2026 traversal variants, Knowledgeable-R1 (arXiv:2506.05154)

All use RL for parametric knowledge recall but with binary answer-accuracy rewards, no citation signal. Motivation references only, not prior-art threats.

## 5. Reframed narrowed claim

**Previous (broad) claim** — DROPPED:
> "First RL-trained retrieval from model weights with provenance."

**Reframed (narrowed) claim** — LOCKED:
> *The first citation-verifier reward (with privileged corpus access) for RL-trained parametric retrieval, demonstrated inside a decoupled Memory/Executive protocol with versioned section-level identifiers, measured as end-to-end provenance preservation and ablated against the LCS-overlap search reward of Xu et al. 2026 (RING, arXiv:2608.01630).*

Five dimensions of novelty remain, each defensible and each unoccupied in RING:

1. Privileged-verifier reward (RING uses LCS overlap)
2. Decoupled Memory/Executive protocol (RING is single-model MoE)
3. Versioned section-level identifiers (RING uses title/content text)
4. Provenance preservation as evaluation metric (RING uses QA accuracy + evidence recall)
5. Abstention-to-RAG handback path (RING has no abstention)

## 6. New experimental arm — A2'

Added to the R9 experiment design:

**Arm A2': RING-style LCS-overlap reward baseline**

| Property | Setting |
|---|---|
| Base model | Qwen2.5-1.5B (same as PT-MeMo A2) |
| Trainer | GRPO (TRL `GRPOTrainer`, not GSPO — mixing reward function from paper X with trainer from framework Y is reviewer-defensible) |
| Reward | LCS between recalled evidence text and ground-truth evidence passage (RING formulation) |
| Protocol | PT-MeMo Memory-Executive 3-stage pipeline (architecture retained, reward swapped) |
| Purpose | Direct head-to-head against A2 (verifier reward) on identical architecture |

**Rationale**: every reviewer will ask "why not just use RING's reward function?" This arm answers that question with data. If A2 (verifier reward) beats A2' (LCS reward) on section-level provenance accuracy, the verifier-reward novelty is demonstrated; if they tie, the simpler LCS reward wins by Occam and the verifier-reward novelty is retired in favour of the remaining four dimensions.

## 7. New falsifiable hypothesis — H-R9.5

**H-R9.5 (verifier reward vs LCS-overlap reward)**:
> On the PT-MeMo evaluation set, the mean section-level provenance accuracy of Arm A2 (verifier-based reward) exceeds that of Arm A2' (RING LCS-overlap reward) by a margin whose paired-bootstrap 95% confidence interval excludes zero.

**Verdict semantics** (mirroring the H1-H6 tri-valued paired-bootstrap pattern established in the Falsifiable Hypothesis Suite paper):

- **VERIFIER_WINS**: CI lower bound > 0 (verifier reward decisively better)
- **LCS_WINS**: CI upper bound < 0 (LCS reward decisively better — retire verifier design)
- **INCONCLUSIVE**: CI straddles zero (both rewards perform similarly — retain verifier for principled reasons, re-test at larger scale)

**Kill criterion for R9 extended**: if H-R9.1 passes but H-R9.5 reports LCS_WINS at both 1.5B and 3B, retire the verifier-reward novelty claim and reframe PT-MeMo around the remaining four dimensions (split Memory/Executive, versioned section IDs, provenance metric, abstention-to-RAG).

## 8. Insert for `docs/pt_memo_scan_landed.md` (to be merged in a follow-up PR)

The following two blocks are to be added to `docs/pt_memo_scan_landed.md`:

### 8a. New row in the high-overlap table

```
| RING (Xu et al. 2026, arXiv:2608.01630) | HIGH | RL-trained retrieval from weights (CPT+SFT+GSPO MoE); emits unattributed <answer> block | Reframe required — see §Track B verdict |
```

### 8b. New section at the end of the document

```
## Track B verdict addendum (14 Dec 2026)

The Track B verification scan identified RING (Xu et al. 2026) as the closest
prior art to the broad PT-MeMo claim. RING occupies three of the four
dimensions originally claimed as novel; five dimensions remain distinct.

See `docs/r9_track_b_update.md` for full details including the reframed
narrowed claim, new ablation arm A2', and new falsifiable hypothesis H-R9.5.
```

## 9. Insert for `docs/reward_design.md` (to be merged in a follow-up PR)

The following paragraph is to be added to the PT-MeMo reward section of `docs/reward_design.md`:

> **Design choice: verifier reward vs. LCS-overlap reward.** The closest published alternative to our proposed verifier reward is the LCS-overlap search reward of RING (Xu et al. 2026, arXiv:2608.01630), which computes the Longest Common Subsequence between the model's recalled evidence block and the ground-truth evidence passage, then uses this overlap score as the search reward signal within a GSPO training loop. We propose a privileged-verifier reward instead, in which a separate verifier model with full ground-truth corpus access adjudicates whether each atomic claim in the generated answer resolves to its cited section identifier. Three considerations motivate this choice. First, LCS overlap rewards text similarity, not attribution correctness — a recall of the correct evidence passage with the wrong citation token earns full LCS reward. Second, LCS overlap is only computable when ground-truth evidence passages are available at training time; the verifier-reward design generalises to any corpus where section-level ground truth exists. Third, LCS rewards favour verbose recall; the verifier reward is agnostic to recall length and favours precision. These three considerations are testable by ablation (Arm A2' — see `docs/r9_track_b_update.md`), and the ablation outcome determines whether the verifier-reward novelty claim is retained in the final paper.

## 10. R9 status after Track B

| Gate | Status | Evidence |
|---|---|---|
| Prior-art gate | **PASSED** | 16 works reviewed, RING identified, 5 novelty dimensions remain defensible |
| Feasibility gate | **OPEN** | Awaiting H-R9.1 + H-R9.5 at Qwen2.5-1.5B rented compute |
| Kill criterion | **UPDATED** | H-R9.5 reporting LCS_WINS at both 1.5B and 3B retires verifier-reward claim |
| Window pressure | **MODERATE-HIGH** | ICT-CAS group actively publishing (SearChain → RING → ...); land PT-MeMo before next RING variant |

## 11. Scan provenance

- **Track A scan**: Opus 5.5, 14 December 2026 (morning session, UK)
- **Track B scan**: Opus 5.5, 14 December 2026 (afternoon session, UK)
- **Verdict processing**: Opus 4.7, 14 December 2026, 18:42 UK local
- **Operator**: K. Sehgal (Shiremoot programme principal)
- **Verified citations (direct arXiv access by Opus 5.5)**: MeMo (2605.15156), RING (2608.01630), Cite Pretrain (2506.17585), Khalifa 2024 (2404.01019), DSI (2202.06991), 1-PAGER (2310.16568), RICHES (2024.emnlp-main.502), Ground-GRPO (2506.15522), GenProve (2026.acl-long.228), SR-KI (2511.06446), TCA (2608.12049), EG-GRPO (2605.14434), Retrieval-GRPO (2511.13885), Knowledgeable-R1 (2506.05154), Cartridges (2506.06266), Beyond Reasoning (2605.07153)
- **Unverified citations flagged for pre-publication re-check**: RARR, Attributed QA, MemGPT, MemoryBank (not freshly verified by Opus 5.5 in Track B pass; verify before citing in final PT-MeMo paper)

---

**Next action for R9**: proceed to feasibility gate testing at Qwen2.5-1.5B with Arms A0, A1, A2, A2' running H-R9.1 + H-R9.5 as the go/no-go.

**Next action for PT-MeMo paper draft**: open drafting track once H1-H6 (Falsifiable Hypothesis Suite) paper ships drafts 1-4. PT-MeMo paper is position 6a in the publication ladder.
