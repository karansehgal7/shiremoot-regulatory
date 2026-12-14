# R1 Corpus Feasibility Probe — Plan and Execution Guide

## Scope

Twelve test URLs across four regulatory sources (PRA, FCA, EBA, BoE), three per source, mixing HTML index pages and PDF publications. The probe fetches each URL, records response metadata (status, content-type, size, SHA-256), writes response bodies to `r1_feasibility/<source>/<slug>.*`, and generates a manifest + markdown report.

This is the **exploratory** feasibility probe — no parsing, no normalisation, no deduplication. Those are R2 and later responsibilities. The probe's job is to measure scraper surface so the full R1 harvester build can be properly scoped.

## Why these twelve URLs

Each source gets three targets chosen to exercise distinct scraper surfaces:

| Source | Target 1 (HTML index) | Target 2 (PDF publication) | Target 3 (another type) |
|---|---|---|---|
| PRA | Statements of Policy index page | SS1/23 PDF (model risk management) | SS2/19 PDF |
| FCA | Handbook root page | PRIN handbook PDF | FG23/5 finalised guidance PDF |
| EBA | Single Rulebook page | Interactive Single Rulebook page | IRRBB/CSRBB Guidelines PDF |
| BoE | Working Papers index page | Financial Stability Report index page | May 2024 Monetary Policy Report PDF |

HTML index pages test whether the source hands us a browseable table of contents or hides everything behind JavaScript. PDF publications test whether the source serves content directly or redirects to a consent wall. Mixing types catches the quirks of each source's publication pipeline.

## Running the probe

From the shiremoot-regulatory repo root (D:\shiremoot-regulatory):

```powershell
# Install the corpora extras (first-time setup only):
pip install -e ".[corpora]"

# Run the probe:
python scripts/run_r1_feasibility.py --verbose

# Or with a different output directory:
python scripts/run_r1_feasibility.py --output-root tmp/r1_probe --verbose
```

The probe takes ~30-60 seconds (rate-limited to 1 request per second per host).

## Expected outputs

After a successful run:

```
r1_feasibility/
├── pra/
│   ├── ss1-23-model-risk.pdf
│   ├── ss2-19-pra-expectations-prop.pdf
│   └── sops-index.html
├── fca/
│   ├── handbook-index.html
│   ├── prin-handbook.pdf
│   └── fg23-5-finalised-guidance.pdf
├── eba/
│   ├── single-rulebook-index.html
│   ├── interactive-single-rulebook.html
│   └── irrbb-csrbb-guidelines.pdf
├── boe/
│   ├── working-papers-index.html
│   ├── financial-stability-report-index.html
│   └── mpr-2024-may.pdf
├── manifest.json          # machine-readable per-target results
└── report.md              # human-readable summary
```

## What the probe measures

For each target:
- **HTTP status code**: did the URL respond at all
- **Content-Type header**: does the response match `expected_type`
- **Content length**: how large is the response
- **SHA-256 digest**: for later deduplication and reproducibility
- **Elapsed time**: baseline for later rate-limit tuning

For each source (aggregated):
- Success rate
- Mix of HTML/PDF responses
- Any failure modes (404, timeout, WAF challenge, redirect loop)

## What the probe does NOT measure

- **Pagination depth**: for index pages, the probe records only the landing page; full enumeration of paginated results is an R1 full-harvester job.
- **JavaScript-rendered content**: the probe uses httpx (no browser), so pages that render their table of contents via JavaScript will appear empty or minimal. If an index page comes back thin, add a note to `docs/corpus_sources.md` that this source needs Playwright or similar for full harvesting.
- **Authentication**: no sources currently require authentication, but if one starts (for example, EBA moves content behind a login), the probe will fail with a 401 or 403 and the failure mode is recorded.
- **Content parsing**: the probe saves raw bytes. PDF text extraction and HTML section-boundary detection are R2 normalisation responsibilities.

## Interpreting the report

The probe generates `r1_feasibility/report.md` after each run, with a per-source summary table and per-target detail blocks. The report is the primary artefact to inspect after a probe run.

### Green path (all 12 targets succeed)

Proceed directly to R1 full-harvester scoping based on the per-source content structures observed in the saved responses.

### Yellow path (1-3 failures)

Common failure modes and remediations:

- **404 Not Found**: the URL has moved. Find the current URL via the source's search or navigation and update `r1_targets.py`.
- **403 Forbidden or WAF challenge**: the source is rate-limiting or blocking the User-Agent. Try increasing `--rate-limit` to 3.0 or 5.0 seconds, or request access directly from the source's data team.
- **Timeout**: the source is slow. Increase `REQUEST_TIMEOUT_SECONDS` in `feasibility.py` and retry.
- **Content-Type mismatch**: the source is serving HTML in place of expected PDF (consent wall) or vice versa. Add a special-case handler in the source's eventual scraper module.

### Red path (4+ failures)

The probe has hit a systemic issue (network outage, pervasive WAF block, or outdated target set). Pause and investigate before re-running.

## Updating the probe

The targets list in `src/shiremoot_regulatory/corpora/r1_targets.py` is the canonical source of truth. To add or replace a target, edit this file and re-run the probe. Targets removed from the list are not probed; targets added are picked up on the next run without any other code change.

## Downstream users

The probe's output (manifest.json and the saved response bodies) feeds R2 corpus normalisation:
- `manifest.json` records which sources work out-of-the-box and which need special handling
- the saved HTML and PDF bodies are the initial fixtures R2 uses to design section-boundary detection and PDF text extraction

The probe is not a one-shot utility — run it periodically (monthly) to catch URL rot and content-structure drift across the regulatory sources.

## Links

- Full R1 scope (per the 9 Dec 2026 scope session): harvesters per-source + rate limiter + snapshot manifest + feasibility probe for each of PRA/FCA/EBA/BoE (~2 weeks of work)
- This feasibility probe is the kick-off for the full R1 build
