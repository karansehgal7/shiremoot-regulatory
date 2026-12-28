# R2 — Corpus Normalisation Design

**Status:** LOCKED 26 December 2026 (R2.1 scaffold shipping this PR).
**Supersedes:** nothing. Extends `docs/research_scope.md` §R2 locked 9 December 2026.
**Successor PRs (as designed):** R2.2 PDF→MD; R2.3 HTML→MD + section-ID parsers; R2.4 dedup + metadata; R2.5 end-to-end pipeline + manifest.

**As-shipped reconciliation (28 Dec 2026):** the R2.3 and R2.5 scopes were tightened mid-flight and the trailing pieces were silently bumped off each slice. Actually shipped: R2.2 PDF→MD (c1f8352+84b23d0), R2.3 HTML→MD only (0c5ce7c — parse() dropped), R2.4 dedup only (1e72499 — metadata bumped), R2.5 metadata only (3ba2948 — pipeline + manifest dropped). The two dropped pieces land as follow-on slices that complete this design doc's scope: **R2.6 `section_ids.parse()` + FG23/5↔FG22/5 collision refusal** (f6539fb, PR #32) and **R2.7 `pipeline.run_corpus()` + corpus-level `manifest.json`** (this slice). After R2.7 lands, every "Successor PR" row in this doc is served by ≥1 merged commit on main.

## 0. Why

R1 harvests raw regulator artefacts — PRA SS1/23, PRA SS2/19, FCA Handbook + PRIN, EBA Single Rulebook + SREP 2022, FCA FG23/5, BoE working papers, BoE MPR May 2024, BoE Financial Stability sitemap — as PDF bytes and HTML bytes with per-doc SHA-256 manifests. Nothing downstream can retrieve, chunk, embed, train, or reward-score against them until they are **sectioned Markdown with canonical section identifiers**.

R2 is the normalisation layer that produces that sectioned corpus. It is the gate blocking R3 (dense RAG baseline), R4 (benchmark construction), and R5 (GRPO training).

## 1. Pipeline

```
raw_bytes  --(pdf_to_md | html_to_md)-->  markdown
markdown   --(section_ids.parse)-->        SectionedDocument
documents  --(dedup.near_dup_clusters)-->  deduped set
documents  --(metadata.enrich)-->          enriched set
enriched   --(manifest.write)-->           corpus-YYYY-MM/manifest.json
```

Each arrow is one R2 sub-slice (R2.2 → R2.3 → R2.4 → R2.5).

## 2. Section-ID schema (LOCKED)

```
<source>/<document>/<version>/<section>
```

| Field      | Values                                                                                  | Notes                                                                                                      |
|------------|-----------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------|
| `source`   | `pra`, `fca`, `eba`, `boe`                                                              | Pinned in `ALLOWED_SOURCES` frozenset.                                                                     |
| `document` | doc-slug (e.g. `ss1-23`, `fg23-5`, `irrbb-csrbb`, `financial-stability-report`)         | Pinned in `KNOWN_DOCUMENT_SLUGS` frozenset. Unknown slugs REJECTED by `validate_schema`.                   |
| `version`  | `v<YYYY>-<MM>` (month-granular) or `v<YYYY>` (year-granular for pre-2020 archive docs)  | Validated by `VERSION_RE = ^v\d{4}(-\d{2})?$`. Day-granular NOT permitted.                                 |
| `section`  | Hierarchical dot notation: `A.1`, `A.1.2`, `B.2.2.a`                                    | Must start with alphanumeric. Per-source grammar in `section_ids.parse` decides the actual path structure. |

### Canonical examples

```
fca/fg23-5/v2023-12/A.1          FG23/5 Part A §1 — "Introduction"
fca/fg23-5/v2023-12/B.2.2        FG23/5 Part B §2.2 — "Proportionality levels"
fca/fg23-5/v2023-12/D.4.1        FG23/5 Part D ¶4.1 — "Guidance to firms in levels"
pra/ss1-23/v2023-05/P1.2         SS1/23 Principle 1.2 — "Model inventory" (P-prefix: see docs/r4_benchmark_design.md §4)
eba/irrbb-csrbb/v2022/5.1        EBA IRRBB Chapter 5 §1
boe/financial-stability-report/v2024-06/foreword
```

## 3. Identity guardrails

### 3.1 FG23/5 ≠ FG22/5 (CRITICAL)

| Document | Full title                                                                                            | Published      | Domain                                               |
|----------|-------------------------------------------------------------------------------------------------------|----------------|------------------------------------------------------|
| `fg23-5` | *General Guidance on Proportionality: Dual-regulated firms Remuneration Code (SYSC 19D)*              | 5 Dec 2023     | SYSC 19D remuneration proportionality                |
| `fg22-5` | *Final Non-Handbook Guidance for firms on the Consumer Duty*                                          | Jul 2022       | Consumer Duty (Principle 12, PRIN 2A)                |
| `prin`   | *FCA Handbook — Principles for Businesses (PRIN)* (added R4; corpus snapshot of the live sourcebook)  | live (2026-12) | Principles 1–12, PRIN 2A Consumer Duty               |

**Risk:** A corpus-ingestion bug that routes FG23/5 content under `fca/fg22-5/...` (or vice versa) would silently mis-route reward signal during R5 GRPO training. Scalar accuracy metrics would not catch this — Consumer Duty questions would be answered with remuneration-rule citations and the model would optimise against that wrong target.

**Mitigation:** `section_ids.parse()` MUST raise `ValueError` if the `document` argument disagrees with evidence in the source text. The failing test `test_fg235_never_collides_with_fg225` in `tests/unit/test_normalize/test_section_ids.py` pins this contract. The test is `xfail(strict=True)` under R2.1 and must flip to passing when R2.3 ships.

### 3.2 Cross-regulator quote vs duplicate

EBA guidelines routinely cite PRA SS1/23 and FCA Handbook verbatim; PRA statements of policy routinely cite EBA RTS verbatim. These are **citations, not duplicates**. The R2.4 dedup layer uses:
- **Jaccard ≥ 0.85** for same-source near-dup clustering.
- **Jaccard ≥ 0.95** for cross-source near-dup clustering.

The stricter cross-source threshold tolerates 10-15% content overlap as legitimate citation before flagging a section as a cross-source dup.

## 4. PDF→MD approach (R2.2)

1. pdfplumber char-level extraction (preserves font + position metadata).
2. Heading detection via font-size clustering (`sklearn.cluster.KMeans(n_clusters=3)` over observed sizes: body, h2, h1).
3. Regex fallback when font metadata is unreliable:
   - FCA FG-style: `^Part [A-Z]:?\s+` + `^\d+(\.\d+)*\s+` for numbered sub-sections.
   - PRA SS-style: `^\d+(\.\d+)*\s+[A-Z]` for numbered sections.
   - BoE WP-style: `^(Chapter|Section)\s+\d+` for chapter/section headings.
4. OCR fallback via pytesseract for scanned EBA RTS docs (opt-in, triggered when a page yields < 50 extractable chars). Deferred to R2.2.1 if any R1-harvested PDF actually requires it.

## 5. HTML→MD approach (R2.3)

1. BeautifulSoup parse of raw bytes (lxml backend).
2. Boilerplate strip per source via CSS-selector allowlist (nav, footer, cookie banners, "Related documents" blocks).
3. markdownify conversion with `heading_style="ATX"` for consistent `#`-level headings downstream.
4. Anchor preservation: every `<a id="...">` becomes a trailing `{#anchor-id}` after the heading so cross-doc references survive the conversion for R2.4 reference-graph enrichment.

## 6. Dedup approach (R2.4)

- 5-gram word shingles (whitespace-split, lowercase, punctuation stripped).
- 128 MinHash permutations (datasketch default; ~2% estimation error at this count).
- LSH index with the two thresholds above.
- Cluster representative: earliest `version` slug among members (e.g. v2022 beats v2023 for the same content).

## 7. Metadata enrichment (R2.4)

Per-doc enriched fields:
- `jurisdiction`: `uk-pra` | `uk-fca` | `eu-eba` | `uk-boe` (explicit, not just source slug).
- `doctype`: inferred from doc-slug prefix (`ss` → supervisory-statement, `fg` → finalised-guidance, etc.) with PDF/HTML metadata fallback.
- `publication_date`: ISO-8601, extracted from PDF XMP metadata or HTML `<meta>` tag.
- `internal_references`: list of `SectionId` strings this doc cites (regex-detected over section bodies).

## 8. Manifest (R2.5)

`corpus-YYYY-MM/manifest.json`:

```json
{
  "corpus_version": "2026-12",
  "generated_at": "2026-12-28T04:00:00Z",
  "documents": [
    {
      "source": "fca",
      "document": "fg23-5",
      "version": "v2023-12",
      "raw_sha256": "2b0ba4df...",
      "markdown_sha256": "ac11d20e...",
      "jurisdiction": "uk-fca",
      "doctype": "finalised-guidance",
      "publication_date": "2023-12-05",
      "sections": {
        "A.1":   { "sha256": "...", "char_count": 847 },
        "A.2":   { "sha256": "...", "char_count": 1203 },
        "B.2.2": { "sha256": "...", "char_count": 612 }
      },
      "internal_references": [
        "fca/fg23-5/v2023-12/B.2.2",
        "pra/ss1-23/v2023-05/2.4"
      ]
    }
  ],
  "dedup_clusters": [
    {
      "representative": "pra/ss1-23/v2023-05/3.1",
      "members": ["eba/irrbb-csrbb/v2022/5.1"],
      "jaccard_estimate": 0.91
    }
  ]
}
```

## 9. Sub-slice ship order

| PR | Scope                                                                                                        | Blocking for   |
|----|--------------------------------------------------------------------------------------------------------------|----------------|
| #18 R2.1 | Scaffold: submodule + 5 skeletons + schema validator + xfail tests + this design doc + `[normalize]` extras  | R2.2, R2.3     |
| #19 R2.2 | `pdf_to_md.pdf_to_markdown` + tests on SS1/23 + SS2/19 + MPR PDFs                                             | R2.3 (needs markdown) |
| #20 R2.3 | `html_to_md.html_to_markdown` + per-source `section_ids.parse` grammars + FG23/5 vs FG22/5 refusal (flip xfail to pass) | R2.4           |
| #21 R2.4 | `dedup.near_dup_clusters` + `metadata.enrich`                                                                | R2.5           |
| #22 R2.5 | End-to-end pipeline + manifest + integration tests on all 12 canonical URLs from R1                          | R3 (dense RAG) |
