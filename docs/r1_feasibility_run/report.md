# R1 Corpus Feasibility Probe — Results

**Generated**: 2026-12-15T13:15:52.197312+00:00
**Total targets**: 12
**Successful**: 8
**Failed**: 4

## Per-source summary

| Source | Targets | OK | Fail | Notes |
|---|---|---|---|---|
| BOE | 3 | 2 | 1 | 1 failure(s) — see detail below |
| EBA | 3 | 2 | 1 | 1 failure(s) — see detail below |
| FCA | 3 | 2 | 1 | 1 failure(s) — see detail below |
| PRA | 3 | 2 | 1 | 1 failure(s) — see detail below |

## Per-target detail

### BOE

- **working-papers-index** — OK
  - URL: `https://www.bankofengland.co.uk/working-paper/staff-working-papers`
  - Expected type: html
  - Status: 200
  - Content-Type: text/html; charset=utf-8
  - Length: 72,455 bytes
  - SHA-256: `3f2463c2ece6e06d91ad454f2dabfd94602e9105125dca9b0e67c7c90b7ef42d`
  - Saved: `r1_feasibility\boe\working-papers-index.html`
  - Elapsed: 0.22s

- **financial-stability-report-index** — FAIL
  - URL: `https://www.bankofengland.co.uk/financial-stability-report`
  - Expected type: html
  - Error: HTTP 404
  - Status: 404
  - Elapsed: 0.41s

- **mpr-2024-may** — OK
  - URL: `https://www.bankofengland.co.uk/-/media/boe/files/monetary-policy-report/2024/may/monetary-policy-report-may-2024.pdf`
  - Expected type: pdf
  - Status: 200
  - Content-Type: application/pdf
  - Length: 4,080,211 bytes
  - SHA-256: `ef429d83fb9e0cceed81f5ba84d7bffc55c66c20f0ae7b4479a0ced5a8bf60d4`
  - Saved: `r1_feasibility\boe\mpr-2024-may.pdf`
  - Elapsed: 4.47s

### EBA

- **single-rulebook-index** — OK
  - URL: `https://www.eba.europa.eu/regulation-and-policy/single-rulebook`
  - Expected type: html
  - Status: 200
  - Content-Type: text/html; charset=utf-8
  - Length: 52,946 bytes
  - SHA-256: `0e691f0cad9c1053008376d2c4bcf841b40db11ba9e67e028f3ac1ed1a850720`
  - Saved: `r1_feasibility\eba\single-rulebook-index.html`
  - Elapsed: 0.47s

- **interactive-single-rulebook** — OK
  - URL: `https://www.eba.europa.eu/regulation-and-policy/single-rulebook/interactive-single-rulebook`
  - Expected type: html
  - Status: 200
  - Content-Type: text/html; charset=utf-8
  - Length: 62,087 bytes
  - SHA-256: `e4ea53cb034527e27ed1c3da1697f47d09163e3d44d4ed394a0fb075ac5ddcf3`
  - Saved: `r1_feasibility\eba\interactive-single-rulebook.html`
  - Elapsed: 0.25s

- **irrbb-csrbb-guidelines** — FAIL
  - URL: `https://www.eba.europa.eu/sites/default/files/document_library/Publications/Guidelines/2022/EBA-GL-2022-14/1046930/Final%20Report%20on%20Guidelines%20on%20IRRBB%20and%20CSRBB.pdf`
  - Expected type: pdf
  - Error: HTTP 404
  - Status: 404
  - Elapsed: 0.33s

### FCA

- **handbook-index** — OK
  - URL: `https://www.handbook.fca.org.uk/`
  - Expected type: html
  - Status: 200
  - Content-Type: text/html; charset=utf-8
  - Length: 3,671 bytes
  - SHA-256: `8741b5e5f1ff70cf3de3e524446131a43a1c2cce1751458a43e0faa45a2bdddc`
  - Saved: `r1_feasibility\fca\handbook-index.html`
  - Elapsed: 1.36s

- **prin-handbook** — OK
  - URL: `https://www.handbook.fca.org.uk/handbook/PRIN.pdf`
  - Expected type: pdf
  - Status: 200
  - Content-Type: text/html; charset=utf-8
  - Length: 2,557 bytes
  - SHA-256: `f4459a47fb5c989f39a3d57b95c6a6adf9dbf01c3f1252d75370af29cb755661`
  - Saved: `r1_feasibility\fca\prin-handbook.pdf`
  - Elapsed: 0.31s

- **fg23-5-finalised-guidance** — FAIL
  - URL: `https://www.fca.org.uk/publication/finalised-guidance/fg23-05.pdf`
  - Expected type: pdf
  - Error: HTTP 404
  - Status: 404
  - Elapsed: 0.22s

### PRA

- **ss1-23-model-risk** — OK
  - URL: `https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/supervisory-statement/2023/ss123.pdf`
  - Expected type: pdf
  - Status: 200
  - Content-Type: application/pdf
  - Length: 1,096,596 bytes
  - SHA-256: `6165a8ba699e9c7ffb6a693711f6a07b555021aa823e1a79582d9bc2e8052de7`
  - Saved: `r1_feasibility\pra\ss1-23-model-risk.pdf`
  - Elapsed: 1.30s

- **ss2-19-pra-expectations-prop** — OK
  - URL: `https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/supervisory-statement/2019/ss219.pdf`
  - Expected type: pdf
  - Status: 200
  - Content-Type: application/pdf
  - Length: 1,795,082 bytes
  - SHA-256: `1347dc23346db0b6ab942f0c3de0a470f8bda0fe9e0023ee87639994a1f9c2cc`
  - Saved: `r1_feasibility\pra\ss2-19-pra-expectations-prop.pdf`
  - Elapsed: 1.55s

- **sops-index** — FAIL
  - URL: `https://www.bankofengland.co.uk/prudential-regulation/publication/statements-of-policy`
  - Expected type: html
  - Error: HTTP 404
  - Status: 404
  - Elapsed: 0.39s

## Next R-slice actions

- For each FAIL target: investigate the failure mode (404, redirect loop, WAF challenge, rate-limit lockout) and either swap the target URL or add targeted handling in the source's scraper.
- For each OK HTML target: inspect the saved HTML to determine section-boundary markers for section-level chunking (R2 normalisation).
- For each OK PDF target: inspect the saved PDF to determine whether pdfplumber text extraction is adequate or whether an OCR fallback is required for scanned pages (R2 normalisation).
- Record source-specific quirks (consent cookies, JavaScript-rendered content, paywalls, API token requirements) in `docs/corpus_sources.md`.
