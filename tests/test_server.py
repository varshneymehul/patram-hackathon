import io
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import server
from billreader import second_look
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
        return Output(ANSWER, 1.0, token_probs=[(len(ANSWER), 1.0)])


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("BILLREADER_DATA", str(tmp_path))
    monkeypatch.setattr(server, "_backend", Fake())
    monkeypatch.setattr(server, "_stock", None)
    return TestClient(server.app, base_url="http://127.0.0.1")


def png(shade=255) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), (shade,) * 3).save(buf, "PNG")
    return buf.getvalue()


def send(client, photo, **form):
    job = client.post("/api/bills", files={"file": ("b.png", photo)}, data=form).json()["job"]
    for _ in range(200):
        state = client.get(f"/api/jobs/{job}").json()
        if state["stage"] in ("done", "failed"):
            return state
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_photo_to_stock_with_a_person_in_between(client):
    done = send(client, png())
    assert [ln["state"] for ln in client.get(f"/api/bills/{done['bill_id']}").json()["lines"]] == ["POSTED", "WAITING"]
    assert client.get(f"/api/bills/{done['bill_id']}/photo").content == png()
    line = client.get("/api/waiting").json()[0]
    values = {**{k: line["as_read"][k] for k in ("name", "batch", "expiry", "qty", "mrp")}, "name": "=1+1", "batch": "EDITED9"}
    assert client.post(f"/api/lines/{line['id']}/confirm", json={"values": {**values, "batch": ""}}).status_code == 422
    assert client.post(f"/api/lines/{line['id']}/confirm", json={"values": values}).status_code == 200
    assert client.post(f"/api/lines/{line['id']}/confirm", json={"values": values}).status_code == 409
    assert {r["name"] for r in client.get("/api/stock").json()} == {"GOOD TAB", "=1+1"}
    text = client.get("/api/stock.csv").text
    assert "EDITED9" in text and "'=1+1" in text


def test_same_photo_and_same_number_are_refused(client):
    send(client, png())
    assert client.post("/api/bills", files={"file": ("b.png", png())}).status_code == 409


def test_failure_is_reported_and_posts_nothing(client, monkeypatch):
    monkeypatch.setattr(Fake, "generate", lambda *a: Output("I cannot read this.", 1.0))
    state = send(client, png())
    assert state["stage"] == "failed" and "No medicine rows" in state["error"] and client.get("/api/stock").json() == []


def test_not_an_image_gives_a_readable_400(client):
    res = client.post("/api/bills", files={"file": ("b.png", b"hello")})
    assert res.status_code == 400 and res.json()["detail"]


def test_too_large(client, monkeypatch):
    monkeypatch.setattr(server, "MAX_BYTES", 10)
    assert client.post("/api/bills", files={"file": ("b.png", png())}).status_code == 413


def test_other_websites_are_refused(client):
    assert client.get("/api/stock", headers={"Origin": "https://example.com"}).status_code == 403
    assert client.get("/api/stock", headers={"Host": "example.com"}).status_code == 403


def test_home(client):
    assert "Add a bill" in client.get("/").text


def test_pages_and_their_files_load(client):
    for path in ("/", "/add", "/bills/1", "/static/app.css", "/static/bill.js", "/static/fonts/geist.woff2"):
        assert client.get(path).status_code == 200, path
    assert client.get("/api/bills").json() == []


SECOND = "| Product | Batch | Expiry |\n|---|---|---|\n| GOOD TAB | ZZ | 01/24 |\n| BAD TAB | %s | 01/24 |"


class Doubting(Fake):
    second = SECOND % "B8"

    def generate(self, image, prompt):
        if prompt == second_look.PROMPT:
            if isinstance(self.second, Exception):
                raise self.second
            return Output(self.second, 1.0)
        at = ANSWER.index("B2")
        return Output(ANSWER, 1.0, token_probs=[(at, 1.0), (at + 2, .4), (len(ANSWER), 1.0)])


def settled(client, bill_id):
    for _ in range(200):
        bill = client.get(f"/api/bills/{bill_id}").json()
        if not bill["looking_again"]:
            return bill
        time.sleep(0.02)
    raise AssertionError("second look did not finish")


@pytest.mark.parametrize("batch,differs", [("B8", ["batch"]), ("B2", [])])
def test_second_look_is_shown_but_never_posts_or_changes_a_row(client, monkeypatch, batch, differs):
    backend = Doubting()
    backend.second = SECOND % batch
    monkeypatch.setattr(server, "_backend", backend)
    good, bad = settled(client, send(client, png())["bill_id"])["lines"]
    assert bad["state"] == "WAITING" and bad["as_read"]["batch"] == "B2" and bad["as_read"]["second"]["differs"] == differs
    assert good["state"] == "POSTED" and good["batch"] == "B1" and "second" not in good["as_read"]


def test_failed_second_look_leaves_the_bill_usable(client, monkeypatch):
    backend = Doubting()
    backend.second = RuntimeError("out of memory")
    monkeypatch.setattr(server, "_backend", backend)
    done = send(client, png())
    assert done["stage"] == "done"
    assert "second" not in settled(client, done["bill_id"])["lines"][1]["as_read"]


def test_no_second_look_when_patram_was_sure(client):
    assert not settled(client, send(client, png())["bill_id"])["lines"][1]["as_read"].get("second")
