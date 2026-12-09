# Naming conventions

Locked 9 December 2026 to prevent reviewer-visible terminology collisions
between the Shiremoot family taxonomy and the internal structure of any one
sub-product's methods paper.

## Family-level

Members of the Shiremoot family are **sub-products**, not Pillars. Each
sub-product has a human-readable name and a repository under the
`karansehgal7/` namespace.

- Shiremoot Finance        → `shiremoot-finance`   (first sub-product)
- Shiremoot Regulatory     → `shiremoot-regulatory` (second sub-product)
- Shiremoot Fairness       → `shiremoot-fairness`   (third sub-product)
- Shiremoot Stress         → `shiremoot-stress`     (fourth sub-product)
- Shiremoot Cyber          → `shiremoot-cyber`      (fifth sub-product)
- Shiremoot Treasury       → `shiremoot-treasury`   (sixth sub-product)
- Shiremoot Forecasting    → `shiremoot-forecasting` (future sub-product)
- Shiremoot Climate        → separate Lane 3 family, own umbrella

Ordering is by ship date, not by priority or taxonomy.

## Paper-internal

Each sub-product's methods paper uses its own internal structural vocabulary
without reusing family-level labels.

### Shielded Q-MDP methods paper (arXiv-committed)

Uses Pillars A, B, C, D for the four-layer gate structure of the controller:

- Pillar A — Shielded Q-MDP controller with four-layer gate (point-score,
  lower-bound, entropy handback, tail-risk floor)
- Pillar B — Conformal gating with tier-aware theta
- Pillar C — Neural challenger-champion and GAN adversarial stress
- Pillar D — FSCS and ACCA/CA treasury compliance

These labels are **immutable** because the paper is on arXiv. They must not be
reused at the family level.

### Shiremoot Regulatory methods paper (this repository, drafted at R8)

Uses R-slice labels R1-R8 for the roadmap and does not reuse Pillar
nomenclature. Internal structural labels for the paper itself will be chosen
at drafting time without collision with the Finance paper.

## Why the collision matters

A reviewer reading both papers encounters "Pillar B" meaning Conformal
gating in the Finance paper and "Pillar B" meaning Regulatory in earlier
Shiremoot roadmap drafts. The same label refers to two different things in
two different papers of the same research programme. Avoiding this requires
scoping structural labels to their paper and reserving family-level labels
for family-level objects.

## Migration note

Earlier drafts (pre-9 Dec 2026) used "Pillar B of Shiremoot Finance roadmap"
to refer to Shiremoot Regulatory. The migration retires that phrasing;
backward-lookup for that label resolves to "Shiremoot Regulatory, second
sub-product". The umbrella repository README carries the corrected
terminology after the W-U.2 fix (pending as of this document's authoring).
