"""Shiremoot Regulatory — training module.

Scope: GRPO training loop wrappers around HF TRL GRPOTrainer + vLLM rollout.

Populated at R-slice R5-R8.

Submodules:
- grpo_config  : GRPO hyperparameter configuration with frozen defaults
- trainer      : TRL GRPOTrainer wrapper with LoRA adapter mounting
- rollout      : vLLM rollout integration for fast completion generation
- adapters     : PEFT LoRA configuration for Qwen2.5-0.5B and Qwen2.5-1.5B bases
"""

from __future__ import annotations

__all__: list[str] = []
