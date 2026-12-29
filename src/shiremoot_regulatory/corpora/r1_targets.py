"""Target URLs for the R1 corpus feasibility probe.

Three representative documents per source (PRA, FCA, EBA, BoE) chosen to
exercise a mix of HTML index pages and PDF publications. URLs are plausible
at the time of writing (14 December 2026) but must be verified in the first
probe run — regulatory sites routinely restructure their URL schemes.

When a URL fails on first run, edit this file to substitute a working
alternative, then re-run the probe. The TARGETS list is the canonical
source of truth for the probe's scope; downstream R2 corpus normalisation
reads the probe manifest to drive the full harvester build.
"""

from __future__ import annotations

from .feasibility import ProbeTarget

TARGETS: list[ProbeTarget] = [
    # PRA — Prudential Regulation Authority
    ProbeTarget(
        source="pra",
        slug="ss1-23-model-risk",
        url="https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/supervisory-statement/2023/ss123.pdf",
        expected_type="pdf",
    ),
    ProbeTarget(
        source="pra",
        slug="ss2-19-brexit-reporting-interpretation",
        url="https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/supervisory-statement/2019/ss219.pdf",
        expected_type="pdf",
    ),
    ProbeTarget(
        source="pra",
        slug="sops-index",
        url="https://www.bankofengland.co.uk/prudential-regulation/publication/statements-of-policy",
        expected_type="html",
    ),
    # FCA — Financial Conduct Authority
    ProbeTarget(
        source="fca",
        slug="handbook-index",
        url="https://www.handbook.fca.org.uk/",
        expected_type="html",
    ),
    ProbeTarget(
        source="fca",
        slug="prin-handbook",
        url="https://www.handbook.fca.org.uk/handbook/PRIN.pdf",
        expected_type="pdf",
    ),
    ProbeTarget(
        source="fca",
        slug="fg23-5-finalised-guidance",
        url="https://www.fca.org.uk/publication/finalised-guidance/fg23-05.pdf",
        expected_type="pdf",
    ),
    # EBA — European Banking Authority
    ProbeTarget(
        source="eba",
        slug="single-rulebook-index",
        url="https://www.eba.europa.eu/regulation-and-policy/single-rulebook",
        expected_type="html",
    ),
    ProbeTarget(
        source="eba",
        slug="interactive-single-rulebook",
        url="https://www.eba.europa.eu/regulation-and-policy/single-rulebook/interactive-single-rulebook",
        expected_type="html",
    ),
    ProbeTarget(
        source="eba",
        slug="irrbb-csrbb-guidelines",
        url="https://www.eba.europa.eu/sites/default/files/document_library/Publications/Guidelines/2022/EBA-GL-2022-14/1046930/Final%20Report%20on%20Guidelines%20on%20IRRBB%20and%20CSRBB.pdf",
        expected_type="pdf",
    ),
    # BoE — Bank of England
    ProbeTarget(
        source="boe",
        slug="working-papers-index",
        url="https://www.bankofengland.co.uk/working-paper/staff-working-papers",
        expected_type="html",
    ),
    ProbeTarget(
        source="boe",
        slug="financial-stability-report-index",
        url="https://www.bankofengland.co.uk/financial-stability-report",
        expected_type="html",
    ),
    ProbeTarget(
        source="boe",
        slug="mpr-2024-may",
        url="https://www.bankofengland.co.uk/-/media/boe/files/monetary-policy-report/2024/may/monetary-policy-report-may-2024.pdf",
        expected_type="pdf",
    ),
    # Added in R1 touch extended (29 Dec 2026) -- Governance Registry unblock
    ProbeTarget(
        source="fca",
        slug="fg22-5-finalised-guidance",
        url="https://www.fca.org.uk/publication/finalised-guidance/fg22-05.pdf",
        expected_type="pdf",
    ),
    ProbeTarget(
        source="pra",
        slug="ss1-23-model-risk-v2026-04",
        url="https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/supervisory-statement/2026/ss123-april-2026.pdf",
        expected_type="pdf",
    ),
    ProbeTarget(
        source="pra",
        slug="ss2-21-outsourcing-tpr",
        url="https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/supervisory-statement/2021/ss221.pdf",
        expected_type="pdf",
    ),
]
