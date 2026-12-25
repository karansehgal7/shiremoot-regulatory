# Corpus sources

Four jurisdictions, four publication surfaces, one shared collection method.
All four sources publish under OGL v3.0 (UK) or EU Open Data (EBA), which
permit redistribution in a research corpus with attribution. No paywall issues,
no licensed archives (Westlaw, LexisNexis) in Phase 1.

## Collection method

HTML scraping via httpx and BeautifulSoup. PDF download via httpx streaming,
extraction via pdfplumber with tesseract OCR fallback for scanned documents.
Rate limit of 1 request per second per host, with exponential backoff on 429
and 503 responses. User-Agent header identifies the scraper as research with
a contact email (K.Sehgal@kent.ac.uk) and respects robots.txt where present.

## Snapshot and reproducibility

Each pull produces a snapshot manifest entry capturing URL, fetch timestamp,
HTTP status code, SHA-256 content hash, and file path. Snapshots are
stamped by publication date and fetch date, with a bucket structure of
`corpus-YYYY-MM/<source>/<slug>`. Example: `corpus-2026-12/pra/ss1-23_v1.pdf`.

The reproducibility invariant: given a snapshot bundle plus manifest, any
downstream experiment is fully replayable without re-fetching. This mirrors
the Shielded Q-MDP paper's audit-invariant doctrine from Shiremoot Finance.
A WayBack Machine fallback is captured for every URL at fetch time, so that
reviewer re-check cycles six months after publication can resolve any
documents that have moved or been withdrawn.

## Per-source surfaces

### PRA — Prudential Regulation Authority

| Attribute | Value |
|-----------|-------|
| Primary surface | bankofengland.co.uk/prudential-regulation |
| Document types | Supervisory Statements (SS), Policy Statements (PS), Consultation Papers (CP), Statement of Policy (SoP) |
| Structured repo | PRA Rulebook at prarulebook.co.uk (URL-navigable by chapter/section with stable HTML) |
| Public JSON API | Not aware of one; verify empirically at R1 |
| Licence | Crown Copyright under Open Government Licence v3.0 |
| Expected volume | ~250 documents, ~2 GB raw |

### FCA — Financial Conduct Authority

| Attribute | Value |
|-----------|-------|
| Primary surface | fca.org.uk/publications |
| Document types | Policy Statements (PS), Consultation Papers (CP), Finalised Guidance (FG), Thematic Reviews (TR), Dear CEO letters, Handbook |
| Structured repo | FCA Handbook at handbook.fca.org.uk (structured HTML, navigable by sourcebook COBS, SYSC, SUP, PRIN) |
| Public JSON API | Not aware of one; verify empirically at R1 |
| Licence | Crown Copyright under Open Government Licence v3.0 |
| Expected volume | ~550 documents, ~4 GB raw |

### EBA — European Banking Authority

| Attribute | Value |
|-----------|-------|
| Primary surface | eba.europa.eu publications section |
| Document types | Guidelines (EBA/GL/), Regulatory Technical Standards (RTS), Implementing Technical Standards (ITS), Opinions, Reports |
| Structured repo | EBA Interactive Single Rulebook (article-level CRR/CRD navigation, structured HTML) |
| Public JSON API | Not aware of one; EBA publications search may be scrapable via query parameters; verify at R1 |
| Licence | EU Open Data (reusable with attribution) |
| Expected volume | ~400 documents, ~2 GB raw |
| Known risk | Scanned RTS/ITS PDFs will need OCR fallback |

### BoE — Bank of England

| Attribute | Value |
|-----------|-------|
| Primary surface | bankofengland.co.uk |
| Document types | Financial Stability Report (FSR), Monetary Policy Report, Working Papers, Staff Working Papers, Speeches, Financial Policy Summaries |
| Structured repo | None — papers and reports as individual PDFs |
| Public JSON API | Statistics API exists for monetary data, not for publications |
| Licence | Crown Copyright under Open Government Licence v3.0 |
| Expected volume | ~600 documents, ~2 GB raw |

## Total scope

Approximately 1,800 documents, 10 GB raw corpus across the four sources. Fits
comfortably on either the primary MSi dev laptop or the Alienware training
laptop; storage pressure is low, embedding compute pressure is the real cost.

## Attribution

A per-document `LICENSES.md` is committed to each corpus bucket at R1,
documenting source URL and applicable licence for every document. The
commit is a one-time addition per bucket; bucket turnover is monthly.


## Re-sourced targets after 15 December 2026 R1 feasibility drift re-check

Re-check performed 25 December 2026 via `r1_feasibility/recheck_drifted.py` (v3). The 4 regulator targets that returned non-200 in the original 15 December 2026 R1 probe were re-sourced from regulator landing pages, verified empirically via live HTTP GET (HTTP 200 + non-empty body + content-SHA-256 captured), and are committed below as the canonical replacements for R2 corpus ingestion. See `r1_feasibility/recheck_manifest.json` and `r1_feasibility/recheck_report.md` for the empirical verification trail.

| Source | Slug | Canonical URL | Content-type | Size (bytes) | Notes |
|---|---|---|---|---|---|
| `pra` | `sops-index` | https://www.bankofengland.co.uk/prudential-regulation/prudential-and-resolution-policy-index | `text/html` | 83740 | PRA topic-filterable Policy Index; replaces removed `/prudential-regulation/publication/statements-of-policy` root. |
| `fca` | `fg23-5-finalised-guidance` | https://www.fca.org.uk/publication/finalised-guidance/fg23-5.pdf | `application/pdf` | 176350 | FG23/5 **General Guidance on Proportionality: The Dual-regulated firms Remuneration Code (SYSC 19D)**, 5 December 2023. Direct canonical PDF per FCA `/publication/finalised-guidance/fgXX-X.pdf` pattern. **This is NOT Consumer Duty (that is FG22/5)**; FG23/5 is the dual-regulated firms remuneration proportionality guidance. R2 section-ID preservation must distinguish this from Consumer Duty citations. |
| `eba` | `irrbb-csrbb-guidelines` | https://www.eba.europa.eu/activities/single-rulebook/regulatory-activities/supervisory-review-and-evaluation-process-srep-0?version=2022 | `text/html` | 93889 | EBA Guidelines on IRRBB and CSRBB (EBA/GL/2022/14) Single Rulebook page; relocated under `/activities/single-rulebook/` with a versioned query param. |
| `boe` | `financial-stability-report-index` | https://www.bankofengland.co.uk/sitemap/financial-stability | `text/html` | 152053 | BoE Financial Stability sitemap (FSR index + ancillary pages); replaces removed `/financial-stability-report` root. Individual FSRs at `/financial-stability-report/<year>/<month>-<year>`. |

Content SHA-256 hashes for reproducibility are in `r1_feasibility/recheck_manifest.json` under each result's `content_sha256` field. The probe script `r1_feasibility/recheck_drifted.py` is idempotent and can be re-run any time future regulator-site drift is suspected.
