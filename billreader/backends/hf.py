"""Patram through Hugging Face Transformers, for CUDA machines. Full precision, 8-bit or 4-bit."""
from __future__ import annotations

import os
import time

from .base import Output
from .mlx import decode_with_positions


class HFBackend:
    def __init__(self, model: str, bits: int | None = None):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig
        self.torch = torch
        token = os.environ.get("HF_TOKEN")
        dtype = torch.bfloat16 if torch.cuda.is_available() and torch.cuda.is_bf16_supported() else torch.float16
        extra = {}
        if bits == 8:
            extra["quantization_config"] = BitsAndBytesConfig(load_in_8bit=True)
        elif bits == 4:
            extra["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=dtype)
        self.processor = AutoProcessor.from_pretrained(model, trust_remote_code=True, token=token)
        self.model = AutoModelForImageTextToText.from_pretrained(
            model, trust_remote_code=True, torch_dtype=dtype, device_map="auto", token=token, **extra).eval()
        self.name = f"hf-{bits}bit" if bits else f"hf-{str(dtype).split('.')[-1]}"

    def generate(self, image, prompt: str, max_tokens: int = 1536) -> Output:
        torch = self.torch
        start = time.perf_counter()
        messages = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}]
        text = self.processor.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(text=text, images=[image], return_tensors="pt").to(self.model.device)
        n = int(inputs["input_ids"].shape[1])
        with torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False,
                                      output_scores=True, return_dict_in_generate=True)
        ids = out.sequences[0, n:].tolist()
        probs = [float(torch.softmax(s[0].float(), -1)[i]) for s, i in zip(out.scores, ids)]
        text, token_probs = decode_with_positions(self.processor.tokenizer, ids, probs)
        return Output(text, time.perf_counter() - start, n, len(ids), None, token_probs)
