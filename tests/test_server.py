import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import server
from billreader.backends.base import Output

ANSWER = ('{"supplier":"ABC","invoice_no":"1","date":"06/01/2022","items":['
          '{"name":"GOOD TAB","pack":"1*10","batch":"B1","expiry":"01/24","qty":"2","free":null,"mrp":"82.85","rate":"59.18","discount":"5","gst":"12","amount":"118.36"},'
          '{"name":"BAD TAB","pack":"1*10","batch":"B2","expiry":"01/24","qty":"3","free":null,"mrp":"82.85","rate":"59.18","discount":"5","gst":"12","amount":"999.00"}],"total":null}')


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
