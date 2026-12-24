"""What every way of running Patram returns."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Output:
    text: str
    seconds: float
    prompt_tokens: int = 0
    output_tokens: int = 0
    first_token_seconds: float | None = None
    # (end position in text, probability) for each token, when the backend exposes it
    token_probs: list[tuple[int, float]] = field(default_factory=list)


def make_backend(name: str, model: str | None = None):
    """name: mlx | hf | hf-4bit | hf-8bit | api | replay"""
    if name == "mlx":
        from .mlx import MLXBackend
        return MLXBackend(model or "models/mlx-4bit")
    if name.startswith("hf"):
        from .hf import HFBackend
        return HFBackend(model or "bharatgenai/Patram1.5-7B", bits={"hf": None, "hf-8bit": 8, "hf-4bit": 4}[name])
    if name == "api":
        from .openai_api import APIBackend
        return APIBackend(model or "patram")
    if name == "replay":
        from .replay import ReplayBackend
        return ReplayBackend()
    raise ValueError(f"Unknown backend {name!r}. Use mlx, hf, hf-4bit, hf-8bit, api or replay.")
