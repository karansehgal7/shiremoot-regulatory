# R4 — Benchmark construction (design record)

**Slice:** R4 · **Package:** `src/shiremoot_regulatory/evaluation/` · **Data:** `data/benchmark/r4_seed_qa_pairs.json` (schema `r4.1`)
**Upstream:** R3 dense RAG (`retrieve/`, PR #30) · **Downstream:** R5 GRPO reward design, R6 H-R6 tier test, R8 ablations

R4 ships the retrieval benchmark that R5 trains against and R6/R8 report on: a schema with a validator, 50 hand-authored seed QA pairs anchored to primary regulatory text, hierarchical retrieval metrics, a retriever-agnostic runner with an R3 adapter, report rendering, deterministic splits, and the LLM-expansion protocol with a human-review gate. Generation metrics (faithfulness, citation accuracy) wait for R5 outputs and are marked `TODO(R5)`.

## 1. What a QA pair is

| field | meaning |
|---|---|
| `qa_id` | stable id (`ss123-001`, `fg235-c01`, `neg-002`); `-c` marks collision probes |
| `question`, `answer` | natural-language question; reference answer written from the primary source |
| `tier` | `CRITICAL` / `MATERIAL` / `MODERATE` / `IMMATERIAL`, per `docs/reward_design.md` |
| `jurisdiction` | `uk-pra`, `uk-fca`, `eu-eba`, `uk-boe`, or `multi`; validator checks it against the targets |
| `question_type` | `factual`, `definitional`, `scope`, `inferential`, `navigation`, `temporal-validity`, `collision`, `cross-reference`, `negative` |
| `difficulty` | `easy` / `medium` / `hard` |
| `targets` | one or more `GroundTruthTarget(source, document, version, section, evidence)`; empty only for `negative` |
| `forbidden_documents` | `source/document` keys whose retrieval is a known failure (required for `collision`) |
| `verification_status` | `source-anchored` → `corpus-verified`; expansion uses `llm-candidate` → `human-reviewed` |
| `source_url`, `notes` | primary-source URL (R1 target) and authoring notes |

A target with `section=None` is **document-level**: any section of that document version matches. Section-level targets use the dot paths in §4.

`evidence` is a short phrase from the primary text. Six pairs whose phrase could not be confirmed verbatim say so in `notes`; the corpus pass (§6) confirms or corrects them.

## 2. Metrics (`evaluation/metrics.py`)

**Matching** of a retrieved section against a target:

| retrieved vs target | gain |
|---|---|
| different document or **different version** | 0.0 |
| document-level target, same document and version | 1.0 |
| same section, or a descendant (`P1.3.c` for `P1.3`) | 1.0 |
| strict ancestor (`P1` for `P1.3`) | `ANCESTOR_GAIN` = 0.5 |
| sibling or unrelated (`P1.2`, `1.3`, `P1.30`) | 0.0 |

Design choices R5 inherits:

1. **Section, not chunk, is the unit.** Chunk ids (`section_id#n`) are stripped and de-duplicated, keeping the best rank, *before* the cutoff `k`. A retriever cannot pad the top-k with sub-chunks of one section.
2. **Consume-once.** Each target is credited at most once, greedily to its best-ranked match. nDCG stays in `[0, 1]`, and a document-level target cannot be farmed by retrieving many of its sections.
3. **Descendants earn full credit, ancestors half.** A more specific section still contains the answer; a parent section points to the right region but leaves the reader to find it. 0.5 is a convention; R8 can sweep it.
4. **Version mismatch scores zero.** Citing a superseded text for a question pinned to a snapshot is a temporal-validity error, not a near miss.
5. **Reported per pair:** nDCG@k, recall@k (gain-weighted), reciprocal rank (first *full* hit only), and **forbidden rate** (share of the top-k from `forbidden_documents`; defined only where the pair names any). Aggregates are macro-averages, sliced by tier, jurisdiction and question type.
6. **Negatives are not scored for relevance.** The runner records what was retrieved for them. Abstention needs a score threshold, which is an R5 decision.

## 3. Seed set coverage

50 pairs: 34 section-level, 12 document-level, 4 negative.

| document (version) | pairs | CRIT | MAT | MOD | IMMAT |
|---|---|---|---|---|---|
| PRA SS1/23 (`v2023-05`) | 19 | 7 | 7 | 4 | 1 |
| FCA FG23/5 (`v2023-12`) | 9 | 5 | 3 | 1 | 0 |
| FCA PRIN (`v2026-12` snapshot) | 7 | 3 | 2 | 2 | 0 |
| EBA GL/2022/14 (`v2022-10`) | 5 | 0 | 3 | 1 | 1 |
| PRA SS2/19 (`v2019-04`) | 3 | 0 | 0 | 1 | 2 |
| BoE MPR May 2024 (`v2024-05`) | 3 | 1 | 1 | 0 | 1 |
| negatives (not in corpus) | 4 | 1 | 1 | 2 | 0 |
| **total** | **50** | **17** | **17** | **11** | **5** |

CRITICAL + MATERIAL = 34, which gives H-R6 (accuracy on CRITICAL+MATERIAL vs a flat-weight baseline) most of the set. IMMATERIAL is thin at 5; expansion should add to it first.

Question types: factual 15, navigation 14, temporal-validity 5, definitional 4, negative 4, collision 3, inferential 2, scope 2, cross-reference 1.

**Splits** (`split_pairs`, tier-stratified, ordered by `sha256("r4:" + qa_id)`): train 30 / val 9 / test 11. Every split holds CRITICAL and MATERIAL pairs. The order depends only on ids and salt, so adding pairs never moves a pair across tiers.

## 4. Section-path conventions (contract for R2.3 `parse()`)

The seed targets fix these paths. R2.3's per-source grammars must emit them or the benchmark stops matching.

| document | convention | examples |
|---|---|---|
| PRA SS1/23 | chapter paragraphs as `1.2`; principles `P1`, sub-principles `P1.3`, lettered items `P1.3.c` | `1.2` (scope), `P1.2` (inventory), `P4.5` |
| FCA FG23/5 | Part letter, then paragraph | `B`, `A.1.9`, `C.3.4`, `E` |
| FCA PRIN | Handbook section / provision | `2.1`, `2A.1`, `2A.1.17` |
| FCA FG22/5 (when ingested) | chapter, chapter.paragraph | `4`, `4.13` |
| PRA SS2/19 | paragraph | `1.1` |
| BoE MPR | `MPS` for the Monetary Policy Summary; chapter numbers otherwise | `MPS`, `1`, `3.4` |
| EBA GL/2022/14 | document-level only until section numbers are verified | — |

**Why the `P` prefix.** SS1/23's Introduction has a paragraph 1.2 (scope) and Principle 1 has a sub-principle 1.2 (model inventory). Without a prefix both become `pra/ss1-23/v2023-05/1.2`, and an inventory question would be scored against the scope paragraph. Pairs `ss123-016` and `ss123-018` probe this collision.

## 5. Findings from source verification

Verified against primary sources during R4. Each finding either changed this PR or is flagged for a later slice.

| # | finding | effect |
|---|---|---|
| F1 | SS1/23 Principle 1.2 is *Model inventory*; 2.4 is *Roles and responsibilities* | **Fixed here:** wrong `2.4 — "Model inventory"` examples in `section_ids.py` and `docs/r2_normalize_design.md` replaced with `P1.2` |
| F2 | SS1/23 Intro 1.2 vs Principle 1.2 id collision | `P` convention (§4); R2.3 grammar must implement it |
| F3 | FG23/5 has five Parts, A–E (A intro, B levels, C process, D guidance to firms in levels, E part-year staff); Part D paragraphs are 4.x | **Fixed here:** example `D.3` → `D.4.1`. R2.3's "Parts A–D" xfail test name undercounts |
| F4 | FG23/5 was withdrawn on 15 Oct 2025 (PS25/15) | pair `fg235-007`; any answer citing FG23/5 as current guidance is wrong |
| F5 | SS1/23 has a later version effective 23 Apr 2026; corpus holds May 2023 | pair `ss123-019`; consider harvesting the 2026 text as `v2026-04` |
| F6 | **FG22/5 is not in the R1 corpus** (no R1 target) although the FG23/5≠FG22/5 guardrail protects it | Consumer Duty questions target PRIN 2A instead; FG22/5-only questions are negatives (`neg-001`) that flip positive if FG22/5 is ingested. Collision pairs still forbid `fca/fg22-5`, which catches mis-routed ingestion |
| F7 | PRIN (in R1) had no document slug | **Fixed here:** `prin` added to `KNOWN_DOCUMENT_SLUGS`, doctype `sourcebook` |
| F8 | EBA GL/2022/14 was published 20 Oct 2022 | versions use `v2022-10`; older test fixtures using `v2022-05` / `v2022` are synthetic and left alone |
| F9 | SS2/19 is about interpreting reporting/disclosure requirements after EU withdrawal; R1 slug `ss2-19-pra-expectations-prop` misdescribes it | cosmetic; rename at the next R1 touch |
| F10 | EBA supervisory outlier test parameters live in RTS/2022/10, not the guidelines | `neg-003` hard negative |

## 6. Verification lifecycle

1. **source-anchored** (all 50 seed pairs today): evidence taken from the primary source, ids follow §4.
2. **corpus-verified**: once R2.3 `parse()` sections the R1 corpus, a script checks each `evidence` phrase is inside its target section (normalised whitespace, case-folded). Pass → flip status; fail → fix the section path or evidence, never the answer silently. *(Script lands with R2.3; it needs sectioned documents.)*
3. Any pair that fails twice is reviewed by hand before R5 uses it.

## 7. LLM-assisted expansion protocol (`evaluation/expansion.py`)

Expansion grows the set toward 200–300 pairs without letting a model invent ground truth.

- **Operators.** `paraphrase` (same targets, new wording), `hard-negative` (answer outside the corpus; targets dropped), `collision` (borrows a distractor document's vocabulary; distractor becomes forbidden), `temporal` (validity, effective dates, supersession).
- **Targets are inherited, never generated.** `make_candidate` copies targets from the seed; the model writes only the question and a note.
- **Prompts are deterministic** (`build_expansion_prompt`), so a batch can be regenerated and diffed.
- **Review gate.** CRITICAL, collision and negative candidates are reviewed in full. The rest get a seeded 20% audit; if more than 10% of the audit is rejected, the whole batch is reviewed. Accepted candidates become `human-reviewed`; rejected ones are dropped, not edited into shape.
- **Suggested first batch:** 2 paraphrases per seed (≈100), 1 hard negative per document (6), 2 more collisions per FCA document, IMMATERIAL navigation pairs to lift that tier to ~15.

The generator is a `Protocol`, so the harness carries no API client dependency. Running a batch needs a reviewer, so it is a follow-up step rather than part of this PR.

## 8. Running it

```python
from shiremoot_regulatory.evaluation import evaluate, format_markdown, load_pairs, make_r3_retriever

pairs = load_pairs()                                      # validated seed set
report = evaluate(make_r3_retriever(store, embedder), pairs, k=10)
print(format_markdown(report, title="R3 dense RAG baseline"))
```

Any callable `question -> ranked section or chunk ids` works as a retriever, so BM25, a hybrid, or an R5 policy's retrieval step are scored the same way. The R3 baseline numbers need the R1 corpus sectioned by R2.3; they are not in this PR.

## 9. Known limits

- Ground truth is pinned to the R1 snapshot versions. Temporal-validity answers rely on facts outside the corpus (F4, F5); R5 reward design must decide how to score them.
- Six evidence phrases are not verbatim-confirmed (flagged in `notes`).
- EBA targets are document-level only; their recall is easy to satisfy and will flatter EBA slices until section numbers are verified.
- `DEFAULT_SEED_PATH` resolves relative to the source tree, so it assumes an editable install (as CI uses).
