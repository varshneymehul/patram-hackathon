"""Download the labelled pharmacy bills (CC BY 4.0) and unpack images into data/bills/<split>/."""
import json
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parent.parent
REPO = "rajdeepsingh67/indian-pharmacy-invoices"

if __name__ == "__main__":
    for split in ("dev", "holdout", "blind"):
        f = hf_hub_download(REPO, f"data/{split}-00000-of-00001.parquet", repo_type="dataset",
                            local_dir=ROOT / "data" / "raw")
        out = ROOT / "data" / "bills" / split
        out.mkdir(parents=True, exist_ok=True)
        rows = []
        for r in pq.read_table(f).to_pylist():
            name = f"{r['id']}.jpg"
            (out / name).write_bytes(r.pop("image")["bytes"])
            rows.append({**r, "file": name})
        (out / "labels.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
        print(split, len(rows), "bills")
