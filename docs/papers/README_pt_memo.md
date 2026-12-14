# Provenance-Tagged MeMo: Recovering Section-Level Attribution in Memory-as-a-Model via Reinforcement Learning with a Privileged Citation Verifier

**Author**: Karan Sehgal (sole-authored, Kent Business School alumnus, K.Sehgal@kent.ac.uk)
**Repository**: shiremoot-regulatory
**Prior-art scan commit**: `e4e355a` (PR #6, 13 December 2026) — PT-MeMo scan landed
**Track B update commit**: `88e3b04` (PR #7, 14 December 2026) — RING + A2' + H-R9.5 added
**Date drafted**: 14 December 2026
**Draft status**: Drafts 1-4 methodology-complete — Evaluation section (§VII) stubbed pending feasibility run at Qwen2.5-1.5B rented compute

## Files

| File | Contents |
|---|---|
| `pt_memo.tex` | Full IEEE conference template paper draft (~1,400 lines of LaTeX). All 10 sections drafted; Evaluation section (§VII) stubbed with planned table/figure structure. Sections drafted: Introduction, Background (MeMo + regulatory context), Related Work (RING + 6 cleared threats + sibling paper), Method (3 design choices + 5 experimental arms), Falsifiable Hypotheses (H-R9.1 through H-R9.5 formal specs with kill criterion), Experimental Setup, Evaluation (stubbed), Discussion (cross-pillar invariant), Threats to Validity, Conclusion. Two appendices: commit hashes and scan provenance. |
| `pt_memo.bib` | BibTeX file with 30+ citations: MeMo (arXiv:2605.15156), RING (arXiv:2608.01630), GSPO, DeepSeekMath, DeepSeek-R1, TRL, vLLM, PEFT, LoRA, RAG (Lewis), Source-Aware Training (Khalifa), Cite Pretrain, RARR, Attributed QA, RICHES, DSI, 1-PAGER, CIKM'25 generative retrieval, TCA, EG-GRPO, Retrieval-GRPO, Beyond Reasoning, Knowledgeable-R1, SR-KI, Cartridges, Qwen2.5, PRA SS1/23, ISA 315/540, SM&CR, sibling hypothesis-suite paper. |
| `README_pt_memo.md` | This file — build instructions, venue ladder, pre-submission checklist including Track C citation re-verification. |

## Build

```bash
# From docs/papers/ directory:
pdflatex pt_memo.tex
bibtex pt_memo
pdflatex pt_memo.tex
pdflatex pt_memo.tex
```

Or import into Overleaf (same workflow as sibling hypothesis-suite paper).

## Target venue ladder

**Workshop / short-paper targets** (primary):
1. **NeurIPS 2027 Safe ML Workshop** — strongest fit for RL-trained parametric retrieval with safety-relevant citation accuracy. Verify deadline via web search (typically mid-September for December workshop).
2. **ICLR 2027 Trustworthy AI Workshop** — fit for provenance-preservation framing. Verify deadline via web search.
3. **IEEE TAI short paper** — fast acceptance path if the empirical results land before the workshop deadlines.

**Full conference targets** (secondary, if the method scales to 3B with convincing results):
4. **EMNLP 2027** — fit for cited-answer-generation framing. Verify deadline via web search.
5. **NAACL 2027** — fit for parametric retrieval framing.

**Fallback**:
6. arXiv preprint first (standard move)
7. ACM TOIS (Transactions on Information Systems) for a journal extension once the full evaluation lands

## Pre-submission checklist

### Track C citation re-verification (BLOCKING before submission)

The following citations from the Related Work section were not freshly verified in Track A or Track B scans. Before any peer-reviewed submission, a short Opus 5.5 scan pass must re-verify each one:

- [ ] **Self-RAG** (Asai et al. 2024) — not explicitly scanned in Track A or Track B
- [ ] **CiteFix** — not explicitly scanned
- [ ] **RARR** (Gao et al. 2023) — cited from original rule-out list, not freshly verified
- [ ] **Attributed QA** (Bohnet et al. 2022) — cited from original rule-out list, not freshly verified
- [ ] **MemGPT** — cited from original rule-out list, not freshly verified
- [ ] **MemoryBank** — cited from original rule-out list, not freshly verified

Each verification should confirm: (a) the work exists and the citation is accurate; (b) the work does not occupy PT-MeMo's narrowed claim space; (c) the methodological distinction from PT-MeMo is accurately stated in §III.

### RING venue verification

- [ ] Verify the publication venue of RING (Xu et al. arXiv:2608.01630) via targeted search. If published at a peer-reviewed venue, update the citation accordingly. If arXiv-only, state so in the bibliography note.

### Author list expansion for generative-retrieval citations

The following BibTeX entries currently have `Authors to be verified` in the author field; expand before submission:
- [ ] `tca2026` (arXiv:2608.12049)
- [ ] `eggrpo2026` (arXiv:2605.14434)
- [ ] `retrievalgrpo2026` (arXiv:2511.13885)
- [ ] `beyondreasoning2026` (arXiv:2605.07153)
- [ ] `knowledgeabler1` (arXiv:2506.05154)
- [ ] `srki2026` (arXiv:2511.06446, AAAI 2026)
- [ ] `cikm2025generative` (dl.acm.org/doi/10.1145/3746252.3761136)
- [ ] `xu2025gspo` (full citation for Group Sequence Policy Optimisation)

### Feasibility run (BLOCKING for the Evaluation section)

- [ ] Rent L40S 48 GB cloud compute (Lambda Labs or RunPod, ~$30-80 per run)
- [ ] Run A0 baseline (classical RAG with BGE-M3 + FAISS + MMR + Qwen2.5-1.5B generator)
- [ ] Run A1 (published MeMo baseline, Qwen2.5-1.5B)
- [ ] Run A2 (PT-MeMo primary, Qwen2.5-1.5B, verifier reward)
- [ ] Run A2' (PT-MeMo with RING LCS-overlap reward ported, Qwen2.5-1.5B)
- [ ] Run A3 (PT-MeMo without Memory-Executive split, Qwen2.5-1.5B)
- [ ] Compute section-level provenance accuracy per arm with 10,000 paired-bootstrap replications
- [ ] Verify H-R9.1 and H-R9.5 verdicts
- [ ] If H-R9.1 passes: rent larger compute (A100 or H100) and run A2 + A2' at Qwen2.5-3B; verify H-R9.4
- [ ] Ship empirical results as Draft 5

### Figure production

- [ ] Figure 1: PT-MeMo architecture diagram (Memory-Executive decoupling + verifier reward loop + abstention-to-RAG handback)
- [ ] Figure 2: Section-level provenance accuracy bar chart across five arms with paired-bootstrap error bars
- [ ] Figure 3 (optional): Attribution breakdown by SS1/23 principle family

## Known structural notes

### Evaluation section is stubbed

Section VII (Evaluation) contains the planned table and figure structure but no numerical results. The stub is explicitly marked in italics so a reviewer reading Draft 4 cannot mistake it for completed empirical work. Draft 5 fills this section with actual results from the feasibility run.

### Kill criterion is explicit

Section V (H-R9.5) specifies the kill criterion: if the LCS-overlap reward wins the A2' ablation at both 1.5B and 3B scales, the verifier-reward novelty is retired. This is deliberately prominent in the paper — a reviewer sceptical of the verifier-reward claim can see upfront that the paper has a falsification pre-committed, strengthening its reviewer-defensibility.

### Cross-pillar invariant hook

Section IX.A (Discussion) explicitly invokes the cross-pillar information-preservation invariant that connects this paper to the sibling hypothesis-suite paper. This is the Royal Society-grade framing move — provenance preservation at the model-output level + tamper-evident reproducibility at the validation-harness level = information-preservation invariant under PRA SS1/23 Principle 1 and ISA 315/540.

## Authorship

Sole-authored. Kent Business School alumnus. K.Sehgal@kent.ac.uk.

No supervisor contribution. Acknowledgements thank Quek et al. (MeMo upstream) for the open codebase that made PT-MeMo's design possible.

## Licensing

Paper text: proprietary, pending publication at workshop or journal.
PT-MeMo implementation (when shipped): proprietary licence with patent-pending status, per shiremoot-regulatory LICENSE + NOTICE.md + PATENTS.md pattern.
