"""Patram behind an OpenAI-compatible server, such as BharatGen's patched vLLM."""
from __future__ import annotations

import base64
import io
import math
import os
import time

import requests

from .base import Output


class APIBackend:
    def __init__(self, model: str):
        self.model = model
        self.url = os.environ.get("PATRAM_URL", "http://localhost:8000").rstrip("/")
        self.name = "api"

    def generate(self, image, prompt: str, max_tokens: int = 3072) -> Output:
        buf = io.BytesIO()
        image.save(buf, "PNG")
        data = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        start = time.perf_counter()
        r = requests.post(f"{self.url}/v1/chat/completions", timeout=600, json={
            "model": self.model, "temperature": 0, "max_tokens": max_tokens, "logprobs": True,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": data}}, {"type": "text", "text": prompt}]}]})
        r.raise_for_status()
        body = r.json()
        choice = body["choices"][0]
        text, ends, at = choice["message"]["content"] or "", [], 0
        for t in (choice.get("logprobs") or {}).get("content") or []:
            at += len(t["token"])
            ends.append((at, math.exp(t["logprob"])))
        usage = body.get("usage", {})
        return Output(text, time.perf_counter() - start, usage.get("prompt_tokens", 0),
                      usage.get("completion_tokens", 0), None, ends if at == len(text) else [])
