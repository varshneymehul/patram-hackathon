"""Local web app: photograph a bill, check the rows, save a CSV. Nothing is stored on disk.

  python -m app.server            then open http://127.0.0.1:8000
"""
from __future__ import annotations

import io
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from billreader.backends.base import make_backend
from billreader.export import to_csv
from billreader.images import BadImage
from billreader.reader import read_bill

MAX_BYTES = 15 * 1024 * 1024
app = FastAPI(title="Bill reader")
# One worker: the model fits in memory once, and MLX must be used from the thread that loaded it.
_worker = ThreadPoolExecutor(max_workers=1)
_backend = None


def get_backend():
    global _backend
    if _backend is None:
        _backend = make_backend(os.environ.get("BILLREADER_BACKEND", "mlx"), os.environ.get("BILLREADER_MODEL"))
    return _backend


def _read(data: bytes) -> dict:
    bill, out = read_bill(io.BytesIO(data), get_backend())
    return {**bill.as_dict(), "seconds": round(out.seconds, 1)}


@app.get("/")
def home() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/api/read")
def read(file: UploadFile = File(...)) -> dict:
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "This photo is larger than 15 MB. Please use a smaller one.")
    try:
        return _worker.submit(_read, data).result()
    except BadImage as e:
        raise HTTPException(400, str(e)) from e
    except FileNotFoundError as e:
        raise HTTPException(503, f"The model is not installed. {e}") from e


class Rows(BaseModel):
    rows: list[dict[str, str | float | int | None]]


@app.post("/api/csv")
def csv(body: Rows) -> Response:
    return Response(to_csv(body.rows), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="stock.csv"'})


def main() -> None:
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))


if __name__ == "__main__":
    main()
