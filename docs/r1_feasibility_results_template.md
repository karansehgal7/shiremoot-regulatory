# R1 Corpus Feasibility Probe — Results Log

A dated log of probe runs, kept in version control alongside the code. Each entry records what the probe found and what action was taken.

## Template entry

```
## YYYY-MM-DD HH:MM UTC — <descriptive label>

**Command**: `python scripts/run_r1_feasibility.py --verbose`
**Manifest**: `r1_feasibility/manifest.json` (not committed to the repo; local artefact only)
**Report**: `r1_feasibility/report.md` (not committed; local artefact only)

### Summary
- Total targets: 12
- Successful: NN
- Failed: NN

### Per-source results
- PRA: 3/3 OK | notes
- FCA: 3/3 OK | notes
- EBA: 3/3 OK | notes
- BoE: 3/3 OK | notes

### Failures
(copy failure detail from report.md if any)

### Actions taken
- (list URL updates, special-handler additions, source-specific notes added to docs/corpus_sources.md)

### Next
- Proceed to R1 full-harvester build / blocked on X / retry next week
```

---

## 2026-MM-DD — (first run, KS to fill)

**Command**: `python scripts/run_r1_feasibility.py --verbose`

Results pending first execution.

---

## Standing notes

The probe's manifest.json and r1_feasibility/ response bodies are local artefacts. Only this log file (`r1_feasibility_results.md`) and source quirks (`docs/corpus_sources.md`) are version-controlled. The response bodies may be large and the manifest contains machine timestamps that would noise up the git history.

To make a local run reproducible by the auditor: zip the `r1_feasibility/` directory and attach it as an evidence artefact alongside the dated log entry above.
