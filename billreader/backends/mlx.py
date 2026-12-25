"""Patram on Apple Silicon, using the inference code shipped with the community MLX build."""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

from .base import Output


class MLXBackend:
    def __init__(self, path: str):
        self.path = Path(path).resolve()
        if not (self.path / "patram_mlx.py").exists():
            raise FileNotFoundError(f"No model in {self.path}. Run: python scripts/fetch_model.py mlx-4bit")
        sys.path.insert(0, str(self.path))
        import patram_mlx
        self.lib = patram_mlx
        self.model = patram_mlx.PatramMLX(self.path)
        self._speed_up()
        self.processor = patram_mlx.load_processor(self.path)
        eos = json.loads((self.path / "generation_config.json").read_text()).get("eos_token_id")
        self.eos = set(eos if isinstance(eos, list) else [eos])
        self.name = f"mlx-{self.model.bits}bit" if self.model.bits else "mlx-full"
        self.progress = None  # called now and then with the text so far

    def _speed_up(self) -> None:
        """Two changes that gave the same text on the dev bills we compared, about a third faster per token on an M1."""
        import mlx.core as mx
        w = self.model.w
        # M1 and M2 GPUs (families 13 and 14) have no native bfloat16. Later ones keep the weights as published.
        old = mx.device_info()["architecture"].startswith(("applegpu_g13", "applegpu_g14"))
        for name in w:
            if old and w[name].dtype == mx.bfloat16:
                w[name] = w[name].astype(mx.float16)
        # Only the last position is needed to pick the next token.
        linear = self.model.linear
        self.model.linear = lambda x, p: linear(x[:, -1:] if p == "lm_head" else x, p)

    def generate(self, image, prompt: str, max_tokens: int = 3072) -> Output:
        import mlx.core as mx
        start = time.perf_counter()
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            image.save(f.name)
            inputs = self.lib.prepare(self.processor, prompt, [f.name])
        prompt_tokens = int(inputs["input_ids"].shape[1])
        kwargs, cache, ids, probs, first = self.lib.mlx_inputs(inputs), None, [], [], None
        for _ in range(max_tokens):
            logits, cache = self.model.forward(**kwargs, cache=cache)
            p = mx.softmax(logits[0, -1].astype(mx.float32))
            token = int(mx.argmax(p).item())
            if first is None:
                first = time.perf_counter() - start
                mx.clear_cache()
            if token in self.eos:
                break
            ids.append(token)
            probs.append(float(p[token].item()))
            kwargs = {"ids": mx.array([[token]])}
            if self.progress and len(ids) % 4 == 0:
                self.progress(self.processor.tokenizer.decode(ids, skip_special_tokens=True))
        cache = None
        mx.clear_cache()
        text, token_probs = decode_with_positions(self.processor.tokenizer, ids, probs)
        return Output(text, time.perf_counter() - start, prompt_tokens, len(ids), first, token_probs)


def decode_with_positions(tokenizer, ids, probs) -> tuple[str, list[tuple[int, float]]]:
    """Decode token by token so each probability can be tied to a place in the text."""
    pieces, ends, at = [], [], 0
    for i, p in zip(ids, probs):
        piece = tokenizer.decode([i], skip_special_tokens=True, clean_up_tokenization_spaces=False)
        pieces.append(piece)
        at += len(piece)
        ends.append((at, p))
    whole = tokenizer.decode(ids, skip_special_tokens=True, clean_up_tokenization_spaces=False)
    # Multi-byte characters split over tokens make the pieces differ from the whole; positions are then unusable.
    return (whole, ends) if "".join(pieces) == whole else (whole, [])
