"""Replays answers Patram gave earlier, for showing the app on a machine that cannot run the model.

It only knows photos that were read before; any other photo is refused, never guessed.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from ..second_look import PROMPT as SECOND_LOOK
from .base import Output


class UnknownPhoto(ValueError):
    pass


class ReplayBackend:
    def __init__(self, predictions: str = "eval/predictions/mlx-4bit", images: str = "data/bills",
                 second_looks: str = "eval/second-look", tokens_per_second: float = 40):
        self.name, self.pace, self.progress, self._photo = "replay", tokens_per_second, None, None
        self.answers, self.second = self._load(predictions, images), self._load(second_looks, images)
        if not self.answers:
            raise FileNotFoundError("No saved answers with their photos. Run: python scripts/fetch_data.py")

    @staticmethod
    def _load(folder: str, images: str) -> dict[str, dict]:
        found = {}
        for file in Path(folder).glob("*.jsonl"):
            for line in file.read_text().splitlines():
                r = json.loads(line)
                photo = Path(images) / file.stem / f"{r['id']}.jpg"
                if photo.exists():
                    found[hashlib.sha256(photo.read_bytes()).hexdigest()] = r
        return found

    def set_photo(self, data: bytes) -> None:
        self._photo = hashlib.sha256(data).hexdigest()

    def generate(self, image, prompt: str) -> Output:
        r = (self.second if prompt == SECOND_LOOK else self.answers).get(self._photo)
        if r is None:
            raise UnknownPhoto("Replay mode only knows the sample bills. To read a new photo, run the app with the model.")
        for at, _ in r.get("token_probs", [])[::4]:
            if self.progress:
                self.progress(r["text"][:at])
            time.sleep(4 / self.pace)
        return Output(r["text"], r["seconds"], token_probs=[tuple(t) for t in r.get("token_probs", [])])
