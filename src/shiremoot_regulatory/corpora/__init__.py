"""Shiremoot Regulatory — corpora module.

Scope: Per-source regulatory corpus harvesters with rate limiting and snapshot manifests.

Populated at R-slice R1.

Submodules:
- base         : Abstract CorpusSource interface and Document dataclass
- pra          : Prudential Regulation Authority harvester (bankofengland.co.uk + prarulebook.co.uk)
- fca          : Financial Conduct Authority harvester (fca.org.uk + handbook.fca.org.uk)
- eba          : European Banking Authority harvester (eba.europa.eu + Interactive Single Rulebook)
- boe          : Bank of England harvester (FSR, Working Papers, Staff Working Papers)
- manifest     : Snapshot manifest with SHA-256 content hashing and reproducibility replay
"""

from __future__ import annotations

__all__: list[str] = []
