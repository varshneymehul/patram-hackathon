# Data

| Folder | What | In this repository? | Source and licence |
|---|---|---|---|
| `bills/gst` | 30 synthetic GST invoices, a fixed sample of the test split | Yes | [`Divya52/indian-gst-invoices`](https://huggingface.co/datasets/Divya52/indian-gst-invoices), revision `fece40b`, CC BY 4.0. Files renamed to `.jpg`, otherwise unchanged |
| `medicines` | About 254,000 Indian medicine names, used only for name suggestions | Yes | [Indian Medicine Dataset](https://github.com/junioralive/Indian-Medicine-Dataset), commit `7c06a88`, MIT (`medicines/LICENSE`). We could not confirm where its data came from |
| `bills/dev`, `bills/holdout`, `bills/blind` | 134 photos of pharmacy purchase bills, with OCR text | **No, download them** | [`rajdeepsingh67/indian-pharmacy-invoices`](https://huggingface.co/datasets/rajdeepsingh67/indian-pharmacy-invoices), revision `f839f14`, CC BY 4.0, from "Medical Bills Dataset" by dhruvasingh |

Download the pharmacy bills (about 32 MB, no account needed):

```sh
uv run python scripts/fetch_data.py
```

They are not copied here because they show real shops' phone, bank and tax numbers. Please do not commit them.

The labels and Patram's saved answers for every bill are in [`eval/`](../eval). `scripts/fetch_gst.py` and
`scripts/fetch_medicines.py` rebuild the two committed datasets from their sources.

The app keeps its own stock file and bill photos in `data/shop`, which Git ignores.
