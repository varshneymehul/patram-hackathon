# Batch, expiry and MRP labels

`fields_blind.jsonl` adds batch, expiry and MRP for the tablet and capsule lines of 34 bills from the public blind set.
The bills were drawn at random by `scripts/pick_label_set.py` (seed 20261225).

- Drafted on 25 December 2026 by an AI assistant (Claude) reading each bill image, then compared with the OCR text
  shipped with the dataset. Five of 55 lines disagreed and were re-read enlarged.
- **Not yet confirmed by a person.** Scores that use this file should say so until that is done.
- Committed before Patram read any of these bills. `SHA256SUMS` fixes the content.
- `null` means a person could not read it with certainty; it is not scored. This affects one line (blind-072, first line).
- A list under `batch` holds every accepted reading. Case, spaces and punctuation are ignored when comparing.
- Brand, quantity, pack and amount labels are the dataset authors' own.

Source images: `rajdeepsingh67/indian-pharmacy-invoices`, CC BY 4.0, from "Medical Bills Dataset" by dhruvasingh (Kaggle).
