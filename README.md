# Chemist bill reader

Photograph a distributor's bill. [Patram 1.5](https://huggingface.co/bharatgenai/Patram1.5-7B) reads it, the app checks
every row, and rows that pass go into stock. Rows it is unsure about wait for a person. It runs on a 16 GB Mac, and no
bill leaves the computer.

Built for the BharatGen Hackathon, Track 4.

## Results

Read once, after the prompt, checks and cut-offs were frozen (commit `84b6fdf`). 4-bit build, Apple M1.

| Medicine lines right | Patram 1.5 4-bit (ours) | Our OCR + rules baseline | Best published |
|---|---|---|---|
| Blind, 68 bills | **108/125 (86%)** | 55/125 (44%) | 81/125 (65%), GLM-5.2 |
| Holdout, 33 bills | **75/77 (97%)** | 30/77 (39%) | 55/77 (71%), DawaSaathi 4B |

The published models were given OCR text. Patram was given the photo, so this compares whole systems, not just models.

| Field, 34 blind bills | Patram | Baseline |
|---|---|---|
| Name | 54/55 | 46/55 |
| Quantity | 53/55 | 28/55 |
| Amount | 50/55 | 34/55 |
| Batch | 45/54 | 42/54 |
| Expiry | 53/54 | 44/54 |
| MRP | 54/55 | 20/55 |
| Whole line | 42/55 (76%) | 19/55 (35%) |

**The gate:** on those 34 bills, 16 rows were wrong or invented and 1 got past it (a batch number missing one digit). The
price is work: 107 of all 166 blind rows (64%) were held, and many of those were right.

**Second look:** Patram reads doubtful rows again from an enlarged table, and the app shows a person both readings. It never
adds a row to stock by itself, because on practice bills both readings sometimes shared a mistake
([test results](docs/tuning.md#a-second-look-a-helper-not-a-gate)). The accuracy figures here do not include it.

**Similar names:** when Patram doubts a medicine name, the app can offer up to three from a public list, with a spelling score.
A person picks. Many brands are missing from the list ([test results](docs/tuning.md#name-suggestions-from-a-public-medicine-list)).

**Speed on the M1:** median 98 seconds a page, 0.52 pages a minute, about Rs 160 per 1,000 pages if the computer costs Rs 5
an hour ([how this was measured](docs/results.md#speed-and-cost)).

**Quantisation:** on an Apple M3 Max, full precision got 108/125 blind lines right and 8-bit 107/125, against 108/125 for 4-bit.
Full precision read more batch numbers correctly: 50/54 against 45/54. It took a median of 25.6 seconds a page, and 4-bit 17.5
([details](docs/results.md#full-precision-8-bit-and-4-bit-on-one-gpu)).

**Limits you should know**

- Every pharmacy bill comes from one chemist in Surat. Expect lower accuracy elsewhere.
- Batch, expiry and MRP labels were drafted by an AI assistant and are not yet confirmed by a person.
- No NVIDIA GPU has been tested.
- Not tested with Tally, Marg or any other billing program.

More detail: [write-up](docs/writeup.md), [what was tuned](docs/tuning.md), [results record](docs/results.md).

## Check the numbers

Needs [uv](https://docs.astral.sh/uv/). No GPU, model or account: Patram's raw answers are in `eval/predictions`.

```sh
git clone https://github.com/varshneymehul/patram-hackathon.git
cd patram-hackathon
uv sync
uv run python scripts/fetch_data.py   # bills and OCR text, needed for the baseline
uv run python evaluate.py
```

## Try the app without a GPU

```sh
BILLREADER_BACKEND=replay uv run python -m app.server
```

Open http://127.0.0.1:8000 and add a photo from `data/bills/dev`. Replay plays back Patram's saved answers for the
dataset's bills. It cannot read new ones, and the screen says so.

## Read your own bills

On an Apple silicon Mac with 16 GB:

```sh
uv sync --extra mlx
uv run python scripts/fetch_model.py mlx-4bit   # 4.5 GB
uv run python scripts/fetch_medicines.py       # optional, 32 MB, for name suggestions
uv run python -m app.server
```

On an NVIDIA GPU (**written but not yet run**; full precision needs 20 GB or more, and you must accept the terms on the
model page and sign in to Hugging Face):

```sh
uv sync --extra cuda
BILLREADER_BACKEND=hf-4bit uv run python -m app.server   # or hf for full precision
```

Read a fresh set yourself with `evaluate.py --run mlx --split blind` after moving the saved answers away. Time it with
`benchmark.py --time mlx --machine "..." --price-per-hour ...`.

## How it works

1. **Read.** Patram copies the printed table with its own headings (`billreader/reader.py`).
2. **Map.** Code matches headings to fields and realigns shifted rows (`parse.py`).
3. **Check.** Arithmetic, GST, MRP against rate, expiry dates and Patram's own confidence (`checks.py`).
4. **Post or hold.** The ledger posts each row at most once and refuses the same bill twice (`stock.py`).

Other software can use the same steps through a [local API](docs/api.md).

## Data and licences

Code: Apache 2.0. Pharmacy bills: `rajdeepsingh67/indian-pharmacy-invoices`, CC BY 4.0, from "Medical Bills Dataset" by
dhruvasingh. Synthetic GST invoices: `Divya52/indian-gst-invoices`, CC BY 4.0. The line-scoring rule follows
`dawasaathi/bills_eval.py`, Apache 2.0. No model was trained. Bill photos are not in this repository because they show
phone, bank and tax numbers. The optional medicine list is
`junioralive/Indian-Medicine-Dataset`, MIT; we could not confirm where its data came from, and it is downloaded, not included.
The app uses the Geist typeface, SIL Open Font License 1.1 (`app/static/fonts/OFL.txt`).
