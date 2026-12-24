"""Download a fixed 30-invoice sample of the test split of Divya52/indian-gst-invoices (synthetic, CC BY 4.0)."""
import json
import random
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parent.parent
REPO, REVISION, SEED, COUNT = "Divya52/indian-gst-invoices", "fece40b9a96ac3949934fc05c714853a5283d730", 20261225, 30


def get(name: str) -> str:
    return hf_hub_download(REPO, f"synthetic/{name}", repo_type="dataset", revision=REVISION, local_dir=ROOT / "data" / "raw")


if __name__ == "__main__":
    rows = [json.loads(x) for x in Path(get("metadata.jsonl")).read_text().splitlines()]
    test = sorted((r for r in rows if r["split"] == "test"), key=lambda r: r["id"])
    picked = sorted(random.Random(SEED).sample(test, COUNT), key=lambda r: r["id"])
    out = ROOT / "data" / "bills" / "gst"
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        for r, path in zip(picked, pool.map(lambda r: get(r["file_name"]), picked)):
            shutil.copy(path, out / f"{r['id']}.jpg")  # opened by content, so the suffix does not matter
    labels = []
    for r in picked:
        d = json.loads(r["label"])
        labels.append({"id": r["id"], "level": r["level"], "invoice_no": d["invoice_number"], "items": [
            {"name": i["description"], "qty": i["quantity"], "rate": i["rate"], "gst": i["gst_rate"],
             "amounts": [a for a in (i["taxable_value"], i["total"]) if a is not None]} for i in d["line_items"]]})
    (ROOT / "eval" / "labels" / "public_gst.jsonl").write_text("".join(json.dumps(x) + "\n" for x in labels))
    print(len(labels), "invoices,", sum(len(x["items"]) for x in labels), "lines")
