"""Local web app: a bill photo goes in, checked rows go to stock, doubtful rows wait for a person.

  python -m app.server            then open http://127.0.0.1:8000

Everything stays on this computer, in BILLREADER_DATA (default data/shop): the stock file and the bill photos.
"""
from __future__ import annotations

import datetime as dt
import io
import itertools
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from billreader.backends.base import make_backend
from billreader.backends.replay import UnknownPhoto
from billreader.export import table_csv
from billreader.images import BadImage, load_image
from billreader.medicines import medicine_list
from billreader.reader import read_bill
from billreader.second_look import compare, look_again, wanted
from billreader.stock import BadValue, Duplicate, Stock

STATIC = Path(__file__).parent / "static"
MAX_BYTES = 15 * 1024 * 1024
LOCAL = {"127.0.0.1", "localhost"}
app = FastAPI(title="Bill reader", description="Turns chemist purchase bills into stock.")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
# One worker: the model fits in memory once, and MLX must be used from the thread that loaded it.
_worker = ThreadPoolExecutor(max_workers=1)
_lock = threading.Lock()
_backend = _stock = None
_jobs: dict[int, dict] = {}
_looking: set[int] = set()  # bills that Patram is reading a second time
_numbers = itertools.count(1)


def data_dir() -> Path:
    folder = Path(os.environ.get("BILLREADER_DATA", "data/shop"))
    (folder / "photos").mkdir(parents=True, exist_ok=True)
    return folder


def stock() -> Stock:
    global _stock
    with _lock:
        if _stock is None:
            _stock = Stock(data_dir() / "stock.db")
        return _stock


def get_backend():
    global _backend
    if _backend is None:
        _backend = make_backend(os.environ.get("BILLREADER_BACKEND", "mlx"), os.environ.get("BILLREADER_MODEL"))
    return _backend


@app.middleware("http")
async def only_this_computer(request: Request, call_next):
    """The app has no login, so refuse requests that another website makes through the browser."""
    origin = request.headers.get("origin")
    if request.url.hostname not in LOCAL or (origin and urlsplit(origin).hostname not in LOCAL):
        return JSONResponse({"detail": "This app only answers pages opened on this computer."}, 403)
    return await call_next(request)


def _process(job: dict, data: bytes, allow_same_number: bool) -> None:
    try:
        job["stage"] = "reading"
        backend = get_backend()
        backend.progress = lambda text: job.update(text=text)
        if hasattr(backend, "set_photo"):
            backend.set_photo(data)
        bill, out = read_bill(io.BytesIO(data), backend)
        job.update(text=out.text, stage="checking", seconds=round(out.seconds, 1))
        if not bill.rows:
            raise BadImage("No medicine rows were found. Try a clearer, straighter photo.")
        # Save the photo before posting, so that a full disk cannot leave stock without its bill.
        saved = data_dir() / "photos" / "incoming"
        saved.write_bytes(data)
        bill_id = stock().add_bill(bill, data, allow_same_number)
        saved.replace(saved.with_name(str(bill_id)))
        doubtful = any(wanted(ln["as_read"]) for ln in stock().bill(bill_id)["lines"] if ln["state"] == "WAITING")
        if doubtful:
            _looking.add(bill_id)
        job.update(stage="done", bill_id=bill_id)
        if doubtful:
            _second_look(bill_id, data, backend)
    except Duplicate as e:
        job.update(stage="failed", error=str(e), duplicate_of=e.bill_id)
    except (BadImage, UnknownPhoto) as e:
        job.update(stage="failed", error=str(e))
    except FileNotFoundError as e:
        job.update(stage="failed", error=f"The model is not installed. {e}")
    except Exception:
        job.update(stage="failed", error="The reader stopped unexpectedly. Nothing was posted.")
        raise


def _second_look(bill_id: int, data: bytes, backend) -> None:
    """The bill is already saved and usable, so a failure here only means there is nothing to compare."""
    try:
        backend.progress = None
        second = look_again(io.BytesIO(data), backend)
        stock().add_second_look(bill_id, lambda first: compare(first, second))
    except UnknownPhoto:
        pass
    except Exception:
        logging.getLogger("uvicorn.error").exception("The second look at bill %s failed.", bill_id)
    finally:
        _looking.discard(bill_id)


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/add", include_in_schema=False)
@app.get("/bills/{bill_id}", include_in_schema=False)
def bill_page(bill_id: int | None = None) -> FileResponse:
    """The same page adds a new bill and reviews one that was read earlier."""
    return FileResponse(STATIC / "bill.html")


@app.get("/api/mode")
def mode() -> dict:
    return {"replay": os.environ.get("BILLREADER_BACKEND") == "replay"}


@app.post("/api/bills", status_code=202)
def add_bill(file: UploadFile = File(...), allow_same_number: bool = Form(False)) -> dict:
    """Queue a bill photo. Follow it at /api/jobs/{job}."""
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "This photo is larger than 15 MB. Please use a smaller one.")
    try:
        load_image(io.BytesIO(data))
    except BadImage as e:
        raise HTTPException(400, str(e)) from e
    known = stock().find_photo(data)
    if known:
        raise HTTPException(409, str(Duplicate(known, True)))
    number = next(_numbers)
    _jobs[number] = {"stage": "queued", "text": ""}
    _worker.submit(_process, _jobs[number], data, allow_same_number)
    return {"job": number}


@app.get("/api/jobs/{job}")
def job(job: int) -> dict:
    """stage is queued, reading, checking, done or failed."""
    if job not in _jobs:
        raise HTTPException(404, "No such job.")
    return dict(_jobs[job])


@app.get("/api/bills")
def bills() -> list[dict]:
    return stock().bills()


@app.get("/api/bills/{bill_id}")
def bill(bill_id: int) -> dict:
    try:
        looking = bill_id in _looking  # before the rows, so that a finished look is never reported without its result
        found = stock().bill(bill_id)
    except KeyError as e:
        raise HTTPException(404, "No such bill.") from e
    for line in found["lines"]:
        read, second = line["as_read"], line["as_read"].get("second") or {}
        if line["state"] == "WAITING" and ("name" in read["unsure"] or "name" in second.get("differs", [])) and medicine_list():
            line["suggestions"] = medicine_list().suggest(read["name"], second.get("name", ""))
    return {**found, "looking_again": looking}


@app.get("/api/bills/{bill_id}/photo")
def photo(bill_id: int) -> Response:
    path = data_dir() / "photos" / str(bill_id)
    if not path.exists():
        raise HTTPException(404, "No such photo.")
    return Response(path.read_bytes(), media_type="image/jpeg", headers={"X-Content-Type-Options": "nosniff"})


@app.get("/api/waiting")
def waiting() -> list[dict]:
    return stock().waiting()


class Values(BaseModel):
    values: dict[str, str | float | int | None]


@app.post("/api/lines/{line_id}/confirm")
def confirm(line_id: int, body: Values) -> dict:
    """Post a waiting row with the values a person has checked."""
    try:
        stock().confirm(line_id, body.values)
    except BadValue as e:
        raise HTTPException(422, str(e)) from e
    except KeyError as e:
        raise HTTPException(409, "This row is no longer waiting.") from e
    return {"ok": True}


@app.post("/api/lines/{line_id}/reject")
def reject(line_id: int) -> dict:
    try:
        stock().reject(line_id)
    except KeyError as e:
        raise HTTPException(409, "This row is no longer waiting.") from e
    return {"ok": True}


@app.get("/api/stock")
def on_hand(as_of: dt.date | None = None) -> list[dict]:
    """Stock by medicine, batch, expiry and MRP. expiry_state is judged on as_of, or today."""
    return stock().on_hand(as_of)


@app.get("/api/stock.csv")
def stock_csv() -> Response:
    columns = ["name", "batch", "expiry", "mrp", "strips"]
    return Response(table_csv(columns, stock().on_hand()), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="stock.csv"'})


def main() -> None:
    import uvicorn
    medicine_list()  # about 2 s now; far slower once the model fills the memory
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))


if __name__ == "__main__":
    main()
