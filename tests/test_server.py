import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import server
from billreader.backends.base import Output

ANSWER = """Supplier: ABC
Date: 06/01/2022

| Product | Batch | Exp | Qty | MRP | Rate | GST% | Amount |
|---|---|---|---|---|---|---|---|
| GOOD TAB | B1 | 01/24 | 2 | 82.85 | 59.18 | 12 | 118.36 |
| BAD TAB | B2 | 01/24 | 3 | 82.85 | 59.18 | 12 | 999.00 |
"""


class Fake:
    name = "fake"

    def generate(self, image, prompt):
        return Output(ANSWER, 1.0)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(server, "_backend", Fake())
    return TestClient(server.app)


def png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), "white").save(buf, "PNG")
    return buf.getvalue()


def test_upload_returns_rows_and_reasons(client):
    body = client.post("/api/read", files={"file": ("b.png", png())}).json()
    assert [r["status"] for r in body["rows"]] == ["OK", "CHECK"]
    assert "does not match amount" in body["rows"][1]["reasons"][0]


def test_not_an_image_gives_a_readable_400(client):
    res = client.post("/api/read", files={"file": ("b.png", b"hello")})
    assert res.status_code == 400 and res.json()["detail"]


def test_too_large(client, monkeypatch):
    monkeypatch.setattr(server, "MAX_BYTES", 10)
    assert client.post("/api/read", files={"file": ("b.png", png())}).status_code == 413


def test_csv_holds_edits_and_neutralises_formulas(client):
    text = client.post("/api/csv", json={"rows": [{"name": "=1+1", "batch": "EDITED9", "qty": 2}]}).text
    assert "EDITED9" in text and "'=1+1" in text


def test_home(client):
    assert "Choose a bill photo" in client.get("/").text
