---
title: Chemist Bill Reader - Plan
type: feat
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Chemist Bill Reader - Plan

## Goal Capsule

- **Objective:** A chemist can turn a paper distributor bill into stock rows they can trust, because every row that may be wrong is marked before it is saved.
- **Means:** Patram 1.5 reads the bill image; deterministic checks and the model's own confidence decide which rows are flagged (KTD2, KTD3).
- **Authority:** Product Contract, then KTDs, then unit details.
- **Stop conditions:** Patram cannot run on any machine available to the run; a label file would have to be edited after predictions were seen; publishing or spending is needed without the user's approval.
- **Execution profile:** One local branch, no remote. The user publishes the repository, records the video and submits.
- **Deadline:** 28 December 2026; exact time is not stated on the hackathon page.

## Product Contract

### Summary

A local web app and command-line tool. The user uploads a bill photo, Patram returns the bill's lines as JSON, checks mark unsure rows, and the user corrects and exports a CSV. One script reproduces every published number.

### Problem Frame

Distributors hand small chemists paper bills. Each line's batch, expiry, quantity and price must be typed into stock records. Vendors already sell photo import from Rs 400 per 1,000 scans upward, but none of the five sites checked publishes accuracy on real bills, so a chemist cannot tell how often a wrong batch or expiry slips through.

### Key Decisions

- **Chemist purchase bills are the target document** (session-settled: user-approved — chosen over Form 20 election result sheets: labelled real bills with published scores exist and shops already pay for the feature). Governs R1, R6.
- **Published accuracy and unsure-row flags are the pitch** (session-settled: user-approved — chosen over a plain photo-to-stock table: several vendors already sell that). Governs R3, R7, R8.

### Requirements

**Reading**
- R1. A bill image yields one row per product line: medicine, pack, batch, expiry, quantity, free quantity, MRP, rate, GST percent, amount.
- R2. Patram 1.5 does all reading; no other model or OCR engine supplies a field value.
- R3. Each row is marked OK or CHECK, with a plain-language reason for every CHECK.
- R4. A field Patram cannot read is blank and flagged, never guessed by later code.

**Using**
- R5. The user can edit any cell, add or delete rows, and export the result as CSV.

**Proving**
- R6. Accuracy is reported per field on at least 30 real bills, plus the public blind-set score on all 68 blind bills.
- R7. The headline metric is silent errors: wrong rows not marked CHECK. It is reported beside the share of rows flagged.
- R8. One command runs the evaluation and prints results; saved raw outputs let it re-score without a GPU.
- R9. Results compare Patram with a non-Patram baseline, and one quantisation level with another, on a named machine.
- R10. Speed, response time and cost per 1,000 pages come from measured runs, with the price assumption printed.
- R11. No tuning, prompt edit or training uses the blind set or any benchmark test split.
- R12. Images shown in documentation have phone, bank and tax identifiers masked.

### Acceptance Examples

- AE1. Covers R3. Quantity 20, rate 37.20, amount 744.00 and no other problem gives OK.
- AE2. Covers R3. The same row read with quantity 26 gives CHECK, with a reason naming quantity, rate and amount.
- AE3. Covers R3, R4. Expiry read as `13/24` gives CHECK, and the printed text is kept for the user to correct.

### Scope Boundaries

- Out: handwriting-only bills, Indian-script bills, accounts, login, stock history, direct Marg or Tally integration.
- Out: fine-tuning. Four days do not allow training plus honest evaluation.

#### Deferred to Follow-Up Work

- Chemist interviews, the video, publishing and the HackerEarth submission need the user.

## Planning Contract

### Key Technical Decisions

- KTD1. **One reader interface with three backends:** MLX on Apple Silicon, Transformers on CUDA, and an OpenAI-compatible endpoint for vLLM. The local machine is an M1 with 16 GB, while judges are likelier to have CUDA.
- KTD2. **Patram outputs the line table as JSON in one call; code only parses and normalises.** This keeps R2 true and response time to one generation.
- KTD3. **Flags come from three signals:** arithmetic (quantity x rate against the printed amount, allowing discount and GST), format and range checks, and the lowest token probability within the row where a backend exposes it. The confidence cut-off is chosen on dev bills only.
- KTD4. **The 4-bit MLX community build is the first local model**, pinned to a commit. Its bundled Python is compared with the official files before it is run. Its card states it has had no comprehensive accuracy test, so results are labelled as this build's, not BharatGen's.
- KTD5. **Quantisation comparison is 4-bit against 8-bit on the M1, run one at a time.** Only about 14 GB of disk is free and the two builds need roughly 13 GB together. Full precision runs through the Transformers backend when a CUDA machine is supplied.
- KTD6. **Two baselines:** the scores published with the blind set, stated as OCR-text input, and a rule-based parser over the OCR text shipped with the dataset.
- KTD7. **New batch, expiry and MRP labels are drafted from images before any prediction on those bills, hashed, and committed first.** They are described as AI-drafted until a person confirms them.
- KTD8. **App is FastAPI with one static page.** No build step to break on a judge's machine.

### High-Level Technical Design

Directional only.

```mermaid
flowchart LR
  A[Bill image] --> B[Prepare: orient, resize]
  B --> C[Patram backend]
  C --> D[Parse JSON]
  D --> E[Normalise fields]
  E --> F[Checks and confidence]
  F --> G[Editable table]
  G --> H[CSV]
  C --> I[(Saved raw output)]
  I --> J[Evaluation script]
```

### Assumptions

- The user can later provide a CUDA machine (Kaggle, Colab or rented) for full precision. If not, the report says that comparison was not run.
- The dataset's `required` lines cover tablets and capsules only, so public scoring follows its rules and extra product lines are not errors.
- Four blind bills were opened while choosing the dataset, before any prompt existed. The write-up discloses this.
- Greedy decoding is used everywhere, so re-runs should match on the same machine.

### Risks

| Risk | Response |
|---|---|
| Patram too slow or too large for the M1 | U1 measures this first; lower the crop count, then fall back to a CUDA run by the user |
| 4-bit build misreads small digits | This is a result to publish, and flags are measured against it |
| One Surat chemist's bills only | Say so; add the synthetic GST test split as a second benchmark |
| JSON cut off on long bills | Detect truncation, keep complete rows, flag the bill |
| 8-bit does not fit in memory | Report the failure and leave the cell empty |

### Sources

- Bills and protocol: `rajdeepsingh67/indian-pharmacy-invoices` (CC BY 4.0). 68 blind bills, 125 required lines; best published blind score 81/125.
- Synthetic GST: `Divya52/indian-gst-invoices` (CC BY 4.0), fixed test split.
- Model: `bharatgenai/Patram1.5-7B` (Apache 2.0, gated); `marutichintan/Patram1.5-7B-mlx-4bit` and `-8bit`.
- Price to beat: coremedix.pro, 250 scans for Rs 100.

## Implementation Units

### U1. Prove Patram runs here

- **Goal:** Know whether Patram reads a dev bill on the M1, and how long it takes.
- **Requirements:** R2, R10. **Dependencies:** none.
- **Files:** `pyproject.toml`, `.gitignore`, `scripts/fetch_model.py`, `scripts/fetch_data.py`, `docs/feasibility.md`
- **Approach:** Pin revisions, verify bundled code per KTD4, read two dev bills, record time and memory.
- **Execution note:** Smoke-first. Everything after depends on this result.
- **Test scenarios:** Test expectation: none -- download and measurement scripts, proved by the recorded run.
- **Verification:** A dev bill's lines appear in Patram's saved output.

### U2. Parse, normalise and check rows

- **Goal:** Turn raw model text into rows marked OK or CHECK.
- **Requirements:** R1, R3, R4. **Dependencies:** none.
- **Files:** `billreader/schema.py`, `billreader/parse.py`, `billreader/checks.py`, `tests/test_parse.py`, `tests/test_checks.py`
- **Approach:** Per KTD2 and KTD3.
- **Execution note:** Test-first.
- **Test scenarios:** AE1, AE2 and AE3. JSON in a code fence parses. Truncated JSON keeps complete rows and flags the bill. `1*10`, `10X15` and `15'S` give packs 10, 15 and 15. `6/24`, `06-2024` and `JUN-24` give the same expiry. Expiry before the bill date gives CHECK. Rate above MRP gives CHECK. A discounted line that reconciles gives OK. Missing batch gives CHECK. Row confidence below the cut-off gives CHECK.
- **Verification:** Tests pass.

### U3. Reader backends

- **Goal:** One call reads an image on any supported machine.
- **Requirements:** R1, R2. **Dependencies:** U1, U2.
- **Files:** `billreader/backends/base.py`, `billreader/backends/mlx.py`, `billreader/backends/hf.py`, `billreader/backends/openai_api.py`, `billreader/reader.py`, `billreader/cli.py`, `tests/test_reader.py`
- **Approach:** Per KTD1. Each returns text, timings, token counts and optional token probabilities.
- **Test scenarios:** A fake backend's text flows through to flagged rows. A sideways image is turned upright using its EXIF tag. An unreadable file gives a clear error. A backend without probabilities still flags by the other checks.
- **Verification:** The command-line tool prints a real dev bill's table.

### U4. Labels and evaluation

- **Goal:** One command prints every published accuracy number.
- **Requirements:** R6, R7, R8, R9, R11. **Dependencies:** U2, U3.
- **Files:** `evaluate.py`, `billreader/scoring.py`, `billreader/baseline.py`, `eval/labels/`, `eval/predictions/`, `tests/test_scoring.py`
- **Approach:** Label at least 30 blind bills, picked by a fixed seed, per KTD7. Freeze prompt and cut-off on dev, then run blind once. Report Wilson intervals.
- **Test scenarios:** A perfect prediction scores 100 percent. A wrong batch on an OK row counts as one silent error, and on a CHECK row as none. A missed line counts as wrong in every field. An invented line is counted separately. Amount within 0.5 of any listed amount matches.
- **Verification:** `python evaluate.py` prints the tables from saved outputs with no model present.

### U5. Speed, cost and quantisation

- **Goal:** Measured pages per minute, response time, cost and quantisation effect.
- **Requirements:** R9, R10. **Dependencies:** U4.
- **Files:** `benchmark.py`, `eval/results/`, `notebooks/full_precision_cuda.ipynb`, `tests/test_cost.py`
- **Approach:** Per KTD5. Cost is hourly price divided by measured pages per hour.
- **Test scenarios:** 60 pages an hour at Rs 30 an hour gives Rs 500 per 1,000 pages. Median and 95th percentile are right on a known list.
- **Verification:** Results name the machine, model revision and price assumption.

### U6. Web app

- **Goal:** Upload, review, correct, export.
- **Requirements:** R3, R5. **Dependencies:** U3.
- **Files:** `app/server.py`, `app/static/index.html`, `tests/test_server.py`
- **Approach:** Per KTD8. The image sits beside the table, and CHECK rows show their reasons.
- **Test scenarios:** Upload returns rows and reasons. A non-image upload gives a 400 with a readable message. Edited cells appear in the CSV. A cell beginning with `=` is neutralised in the CSV.
- **Verification:** A dev bill completes the whole path in a browser.

### U7. Documentation

- **Goal:** A stranger can run it, and the write-up is ready for the user to finish.
- **Requirements:** R12. **Dependencies:** U4, U5, U6.
- **Files:** `README.md`, `LICENSE`, `docs/writeup.md`, `docs/video-script.md`, `docs/chemist-interview.md`
- **Approach:** Every number is copied from evaluation output, with failures and unrun comparisons stated.
- **Test scenarios:** Test expectation: none -- documentation.
- **Verification:** README commands work from a clean environment.

## Verification Contract

- `uv run pytest` passes.
- `uv run python evaluate.py` prints accuracy, silent errors and flagged share from saved outputs.
- Label hashes are committed before the matching prediction files.
- The browser path in U6 works on a real dev bill.

## Definition of Done

- R1 to R12 are met, or the write-up names what was not run and why.
- No number appears in documentation that the scripts do not print.
- Abandoned experiments are removed, and no model weights or unmasked bill images are committed.
