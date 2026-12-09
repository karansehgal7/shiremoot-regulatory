# Shiremoot Regulatory

> **Shiremoot Regulatory** is the second sub-product in the Shiremoot research family. Its scope is Pillar B of the four-pillar architecture — Memory-as-a-Model distillation and deduplicated retrieval augmented generation with Group Relative Policy Optimisation over the Prudential Regulation Authority, Financial Conduct Authority, European Banking Authority, and Bank of England regulatory corpora.

**Author:** Karan Sehgal — Canterbury, Kent, United Kingdom — `K.Sehgal@kent.ac.uk`.
**Licence:** Proprietary — see [`LICENSE`](LICENSE). © Karan Sehgal 2026. All rights reserved. Patent pending.

**Family landing page:** [`karansehgal7/shiremoot`](https://github.com/karansehgal7/shiremoot) — the Shiremoot research programme umbrella, with full family overview, publication ladder, and research-programme roadmap.

**Previous sub-product:** [`karansehgal7/shiremoot-finance`](https://github.com/karansehgal7/shiremoot-finance) — Pillar A, shielded Q-MDP controller (release `v1.0.0-slice10`, methods paper arXiv preprint pending moderation announcement).

---

## Status

**Scope session pending.** This repository is scaffolded as the second sub-product in the Shiremoot family; the proper scope session — covering MeMo library stack decision, regulatory corpus source selection, GRPO training infrastructure choice, sub-slice carving, and initial module layout plan — is the next workstream.

Until the scope session lands and the first implementation commit is pushed, this repository contains only the scaffold structure: licence and notice files, package skeleton, CI workflow, and a single sanity test to establish continuous integration green from day one.

---

## Research questions

The two Pillar B research questions this sub-product will address:

- **Q3 — RAG citation faithfulness.** Under what retrieval-citation-faithfulness guarantees can a retrieval-augmented language model system be operated inside a PRA-regulated model inventory?
- **Q4 — GRPO auditability.** Does a Group Relative Policy Optimisation objective improve auditability compared with supervised fine-tuning on the same corpus?

---

## Regulatory framing

Shiremoot Regulatory is engineered against the supervisory frameworks that currently shape the retrieval-augmented and language-model components of agentic AI in UK regulated finance.

| Framework | Role in this sub-product |
|---|---|
| **PRA FS2/24** — Feedback Statement on AI and ML | Primary anchor for regulator-supervised retrieval-augmented language-model deployments |
| **FCA AI principles** | Secondary anchor on the conduct-regulatory surface of AI in UK financial services |
| **PRA DP5/22** — Discussion Paper on AI model risk | Contextualising discussion |
| **BoE / FCA Artificial Intelligence in UK Financial Services 2026** | Sector-wide adoption pattern reference |

The shared six-finding ACCA/CA compliance baseline inherited from the Shiremoot programme applies in full. See the Shiremoot Finance repository's [`docs/research_scope.md`](https://github.com/karansehgal7/shiremoot-finance/blob/main/docs/research_scope.md) §5 for the baseline specification; this repository will add Pillar B-specific compliance assertions once the scope session locks the module layout.

---

## Methodological anchor

**MeMo (Memory-as-a-Model).** The primary methodological anchor is Mu et al., *Memory-as-a-Model*, arXiv:2605.15156 — a technique for distilling a finite curated corpus into a parameterised memory model. The Shiremoot Regulatory scope session will decide whether to build on the direct reference implementation, build on a downstream derivative, or defer to a dense-RAG baseline with a maximal marginal relevance reranker, pending the outcome of a prior-art landscape scan (planned as a separate micro-slice between scope and implementation).

**GRPO (Group Relative Policy Optimisation).** The secondary methodological anchor is Shao et al., *Group Relative Policy Optimisation* — a reinforcement learning from verifiable reward technique used in place of supervised fine-tuning for auditability-critical decision paths.

---

## Repository structure

```
shiremoot-regulatory/
├── shiremoot_regulatory/          # Python package
│   └── __init__.py                # package marker + version
├── tests/                         # test suite
│   ├── __init__.py
│   └── test_scaffold.py           # scaffold sanity test
├── docs/                          # documentation
│   └── README.md                  # scope session output lands here
├── pinkmate/                      # pinkmate-agentic-gtm pinned submodule
├── .github/
│   └── workflows/
│       └── ci.yml                 # pytest + ruff + mypy on push/PR
├── pyproject.toml                 # package metadata + build config
├── README.md                      # this file
├── LICENSE                        # proprietary licence
├── NOTICE.md                      # reserved-rights notice
├── PATENTS.md                     # patent reservation statement
└── .gitignore
```

The package namespace is `shiremoot_regulatory`; module structure crystallises after the Priority #3 scope session.

---

## Installation (scaffold)

This section documents installation at scaffold maturity; implementation-specific installation instructions arrive with the first working module.

### Prerequisites
- Python 3.11 or later
- Git with submodule support
- Access to the PinkMate submodule via git credentials (private)

### Clone with submodule
```bash
git clone --recurse-submodules git@github.com:karansehgal7/shiremoot-regulatory.git
cd shiremoot-regulatory
```

If the repository was cloned without `--recurse-submodules`:
```bash
git submodule init
git submodule update
```

### Install
```bash
pip install -e .
```

### Run tests
```bash
pytest -v
```

At scaffold maturity, the test suite contains a single passing sanity test. Implementation-specific tests arrive with the first module commit.

---

## Place in the Shiremoot research family

| Sub-product | Scope | Status |
|---|---|---|
| Shiremoot Finance | Pillar A — shielded Q-MDP policy control | ✅ Shipped |
| **Shiremoot Regulatory** *(this repository)* | Pillar B — MeMo + deduplicated RAG + GRPO | ⚡ Scaffold; scope session next |
| Shiremoot Fairness | Pillar C.1 — AIF360-grade fairness audit | ⏸ Planned |
| Shiremoot Stress | Pillar C.2 — WGAN-GP crisis-regime stress testing | ⏸ Planned |
| Shiremoot Cyber | CP16/22 operational resilience + sovereign open-weight distillation | ⏸ Planned |
| Shiremoot Treasury | Pillar D — FRN-mapped constrained liquidity optimisation | ⏸ Planned |
| Shiremoot Forecasting | Tiered time-series governance under SS1/23 | ⏸ Planned |
| Shiremoot Advisory | BoE / PRA / FCA regulatory consulting engagement framework | ⏸ Planned |

See [`karansehgal7/shiremoot`](https://github.com/karansehgal7/shiremoot) for the full programme context, dependency graph between sub-products, and publication ladder.

---

## Contributing

External contributions to the `shiremoot_regulatory/` core modules are not accepted. This repository is sole-independent-contribution research evidence. Contributions to tests, documentation, and scripts may be accepted at the discretion of the maintainer under a signed Contributor Licence Agreement.

---

## Research-contribution framing

The Shiremoot programme is sole-authored research by Karan Sehgal. Each sub-product repository is structured as a sole-independent-contribution research artefact — external contributions to core modules are not accepted, and each repository carries its own research-programme narrative for independent reviewer verification. The programme's public artefacts are maintained for independent academic verification by peer reviewers at the venues to which papers in the programme are submitted, including NeurIPS Safe ML workshops, IEEE IJCNN, IEEE TNNLS, IEEE TAI, ACM FAccT, and related trust, safety, and governance venues.

---

## Correspondence

**Karan Sehgal** — Canterbury, Kent, United Kingdom.
Correspondence: `K.Sehgal@kent.ac.uk`.

For commercial licensing, evaluation access under non-disclosure agreement, or regulatory consulting engagements, contact the author directly.

---

*Shiremoot Regulatory brings the same institutional lineage — the pre-Norman county assembly where Crown law, tax, and justice were administered by a named supervisor with a record another body could later re-examine — to the regulatory retrieval and verifiable reasoning surface of agentic AI in PRA-supervised finance.*
