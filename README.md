# Chemist bill reader

Photograph a distributor's bill. [Patram 1.5](https://huggingface.co/bharatgenai/Patram1.5-7B) reads it, the app checks
every row, and rows that pass go into stock. Rows it is unsure about wait for a person. It runs on a 16 GB Mac, and no
bill leaves the computer.

Built for the **BharatGen Hackathon, Track 4: Built for Bharat**.

![The bill page: the photo on one side, the rows Patram read on the other, with the reason each row is waiting](docs/images/bill-page.png)

*The invoice shown is synthetic. General GST invoices have no batch or expiry, so every row waits for a person.*

**Contents:** [Background](#background) · [How it works](#how-it-works) · [Results](#results) ·
[Installation](#installation) · [Run the app](#run-the-app) · [Reproduce the results](#reproduce-the-results) ·
[Datasets](#datasets) · [Repository layout](#repository-layout) · [Limits](#limits) · [Licences](#licences-and-credits)

## Background

A small chemist receives paper bills from many distributors. Every line has a batch number, expiry date, quantity and MRP
that must be typed into the stock register. A wrong batch or expiry is worse than a blank one, because expired or recalled
strips then become hard to find.

Bill scanning is already sold to chemists. We looked at five vendors' websites and found no published accuracy on any, so
a shop cannot tell which rows to trust. This project is an open reader that publishes its accuracy for each field and
holds the rows it doubts.

## How it works

1. **Read.** Patram copies the printed table with its own headings (`billreader/reader.py`).
2. **Map.** Code matches headings to fields and realigns shifted rows (`billreader/parse.py`).
3. **Check.** Arithmetic, GST, MRP against rate, expiry dates and Patram's own confidence (`billreader/checks.py`).
4. **Post or hold.** Rows that pass go into a stock ledger, which posts each row at most once and refuses the same bill
   twice. The rest wait, with the reason and the photo, until a person corrects, accepts or rejects them
   (`billreader/stock.py`).

Two helpers support the person checking. Neither can add a row to stock:

- **Second look:** Patram reads doubtful rows again from an enlarged table, and the app shows both readings
  ([test results](docs/tuning.md#a-second-look-a-helper-not-a-gate)).
- **Similar names:** for a doubted medicine name, the app can offer up to three from a public list, with a spelling score
  ([test results](docs/tuning.md#name-suggestions-from-a-public-medicine-list)).

No model was trained. The prompt, checks and cut-offs were chosen on 33 practice bills and frozen (commit `84b6fdf`)
before Patram read the test bills once. Other software can use the same steps through a [local API](docs/api.md).

## Results

4-bit build on an Apple M1 with 16 GB. The accuracy figures do not include the two helpers.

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

**The gate.** On those 34 bills, 16 rows were wrong or invented and 1 got past it (a batch number missing one digit). The
price is work: 107 of all 166 blind rows (64%) were held, and many of those were right.

**A second kind of document.** On 30 synthetic GST invoices (112 lines) that we never tuned for, names were right on
112 lines, and quantity, rate and amount on 100.

**What quantisation costs.** 68 blind bills, same prompt and checks:

| | Lines right | Batch right | Rows held | Wrong rows past the gate | Median page, M3 Max |
|---|---|---|---|---|---|
| Full precision | 108/125 | 50/54 | 57% | 4 | 25.6 s |
| 8-bit | 107/125 | 49/54 | 57% | 4 | 22.8 s |
| 4-bit | 108/125 | 45/54 | 64% | 1 | 17.5 s |

The 4-bit accuracy is from the M1. Its M3 Max speed covers 44 bills, because the rented machine stopped early. Batch and
gate figures cover the 34 fully labelled bills.

**Speed and cost.** On the M1: median 98 seconds a page, 0.52 pages a minute, about Rs 160 per 1,000 pages if the computer
costs Rs 5 an hour.

More detail: [write-up](docs/writeup.md) ([PDF](docs/writeup.pdf)), [results record](docs/results.md),
[what was tuned](docs/tuning.md).

## Installation

You need [Git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/getting-started/installation/). uv installs a
suitable Python (3.11 to 3.13) if you do not have one.

```sh
git clone https://github.com/varshneymehul/patram-hackathon.git
cd patram-hackathon
uv sync
uv run python scripts/fetch_data.py    # 134 pharmacy bills, about 32 MB, no account needed
```

Run every command below from the `patram-hackathon` folder. What you can do depends on the computer:

| You want to | You need |
|---|---|
| Check the published accuracy | Any computer; no GPU or model |
| Try the app on sample bills | Any computer; no GPU or model |
| Read your own bills | Apple silicon Mac with 16 GB, and a 4.5 GB model download |
| Read your own bills on NVIDIA | **Written but not yet tested**; full precision needs 20 GB or more of GPU memory |

## Run the app

### Without the model: replay mode

```sh
BILLREADER_BACKEND=replay uv run python -m app.server
```

Open http://127.0.0.1:8000 and add a photo from `data/bills/dev`. Replay plays back the answers Patram saved for the
dataset's bills. It cannot read new photos, and the screen says so. Without the download above, use the synthetic invoices
in `data/bills/gst`.

In Windows PowerShell (not tested), run `$env:BILLREADER_BACKEND="replay"` first, then `uv run python -m app.server`.

### With the model, on an Apple silicon Mac

```sh
uv sync --extra mlx
uv run python scripts/fetch_model.py mlx-4bit   # 4.5 GB
uv run python -m app.server
```

To read one photo in the terminal instead: `uv run billreader photo.jpg --csv rows.csv`.

### With the model, on an NVIDIA GPU (not yet tested)

Accept the terms on the [model page](https://huggingface.co/bharatgenai/Patram1.5-7B), then:

```sh
uv sync --extra cuda
uv run hf auth login
BILLREADER_BACKEND=hf-4bit uv run python -m app.server   # or hf-8bit, or hf for full precision
```

There is also a [notebook](notebooks/full_precision_cuda.ipynb).

### Settings

| Variable | Meaning | Default |
|---|---|---|
| `BILLREADER_BACKEND` | `mlx`, `hf`, `hf-8bit`, `hf-4bit`, `api` or `replay` | `mlx` |
| `BILLREADER_MODEL` | Model folder, Hub name or served name | the backend's own |
| `BILLREADER_DATA` | Where the stock file and photos are kept | `data/shop` |
| `PORT` | Port for the app | `8000` |
| `PATRAM_URL` | Server address for the `api` backend | `http://localhost:8000` |

To start again with empty stock, set `BILLREADER_DATA` to a new folder.

## Reproduce the results

### Score the saved answers (no GPU)

Patram's raw answers are in `eval/predictions`, so this recomputes all of our accuracy figures above:

```sh
uv run python evaluate.py
```

| Look for | Expected |
|---|---|
| `mlx-4bit on blind`, medicine lines right | 108/125 = 86% |
| `mlx-4bit on holdout`, medicine lines right | 75/77 = 97% |
| `baseline-ocr-rules on blind`, medicine lines right | 55/125 = 44% |
| `mlx-4bit on blind`, whole line right | 42/55 = 76% |
| `mlx-4bit on synthetic GST invoices`, name | 112/112 = 100% |

The baseline needs the downloaded bills; without them its sections are left out.

Speed and cost from the saved timings:

```sh
uv run python benchmark.py --machine "Apple M1, 16 GB" --price-per-hour 5
```

### Read the bills again with the model

Use a new name, so that the saved answers are kept:

```sh
uv run python evaluate.py --run mlx --split blind --label my-run   # about 2 hours on an M1
uv run python benchmark.py --time mlx --label my-run --machine "your machine" --price-per-hour 5
```

The first command prints your score beside the saved ones. If it stops, run it again and it continues.

### Run the tests

```sh
uv run pytest
```

## Datasets

| Data | Used for | Where it is |
|---|---|---|
| 134 pharmacy bills: 33 practice, 33 holdout, 68 blind | Tuning and accuracy | Downloaded by `scripts/fetch_data.py` at a fixed version |
| 30 synthetic GST invoices | A second accuracy test | `data/bills/gst` |
| About 254,000 medicine names | Name suggestions only | `data/medicines` |
| Labels | Scoring | `eval/labels` |
| Patram's raw answers and timings | Reproducing results without a GPU | `eval/predictions`, `eval/second-look`, `eval/timing` |

The pharmacy photos are public, but we do not copy them here because they show shops' phone, bank and tax numbers. Sources
and versions are in [`data/README.md`](data/README.md), and how the extra labels were made is in
[`eval/labels/README.md`](eval/labels/README.md).

## Repository layout

| Path | What it holds |
|---|---|
| `billreader/` | Reading, parsing, checks, stock ledger, scoring and the ways of running Patram |
| `app/` | The local web app and its API |
| `evaluate.py`, `benchmark.py` | Accuracy, and speed and cost |
| `scripts/` | Downloads for the data and the model, and the draw that chose which bills to label |
| `data/`, `eval/` | Datasets, labels and saved answers |
| `tests/` | Automated tests |
| `notebooks/` | The NVIDIA run, not yet tested |
| `docs/` | Write-up, results, tuning, API and the [questions we plan to ask chemists](docs/chemist-interview.md) |

## Limits

- Every pharmacy bill comes from one chemist in Surat. Expect lower accuracy elsewhere.
- Batch, expiry and MRP labels were drafted by an AI assistant and are not yet confirmed by a person.
- Free quantity is not measured, and doubt about it does not hold a row.
- Many brands are missing from the medicine list, so a suggested name can be wrong.
- No chemist has tried the app yet.
- No NVIDIA GPU has been tested.
- Not tested with Tally, Marg or any other billing program.

## Licences and credits

- **Code:** Apache 2.0 ([LICENSE](LICENSE)). The line-scoring rule follows `dawasaathi/bills_eval.py`, Apache 2.0.
- **Model:** [Patram 1.5 7B](https://huggingface.co/bharatgenai/Patram1.5-7B) by BharatGen, under the terms on its model
  page. The Mac app uses the community [4-bit MLX build](https://huggingface.co/marutichintan/Patram1.5-7B-mlx-4bit).
  Neither is included here.
- **Pharmacy bills:** `rajdeepsingh67/indian-pharmacy-invoices`, CC BY 4.0, from "Medical Bills Dataset" by dhruvasingh.
- **Synthetic GST invoices:** `Divya52/indian-gst-invoices`, CC BY 4.0.
- **Medicine list:** `junioralive/Indian-Medicine-Dataset`, MIT. We could not confirm where its data came from.
- **Typeface:** Geist, SIL Open Font License 1.1 (`app/static/fonts/OFL.txt`).
