"""Shiremoot Regulatory — rewards module.

Scope: Tier-aware audit-invariant reward functions for GRPO training.

Populated at R-slice R6.

Submodules:
- base         : Abstract RewardFunction protocol with tier-aware composition
- citation     : Strict and fuzzy citation accuracy reward
- faithfulness : NLI-based faithfulness scorer using cross-encoder judge
- hallucination : Hallucination penalty for ungrounded claims
- tiered       : Tier-aware composite reward mirroring Shielded Q-MDP four-layer gate
"""

from __future__ import annotations

__all__: list[str] = []
