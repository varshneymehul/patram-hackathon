# Results record

Blind, GST and holdout bills were read once on 25 December 2026, after the freeze commit `84b6fdf`. The raw answers were
committed (`c95d57d`) before they were scored. `python evaluate.py` prints every figure with 95% ranges.

## What changed after the freeze

Nothing that affects the published figures. We added replay mode, live progress text and one error message. A review then
found that rows passed too easily when a model server sends no confidence values; those rows are now held. All 164 saved
answers have confidence values, so no figure moved. After
seeing the scores we changed one measure, and it made our result look worse. "Wrong rows that would reach stock" had left
out rows with a misread medicine name. Counting them moved it from 12 to 16 before the gate; it stayed at 1 after it.

## Checks on the headline number

- The dataset author's own quantity and amount rule, run on our rows, also gives 108/125.
- Our scorer reproduces two published scores: GLM-5.2 81/125 and DeepSeek-V4.1-Flash 71/125.
- Brand, quantity and amount labels are identical to the dataset's.
- Four blind bills were opened while choosing the dataset, before any prompt existed.

## What went wrong on the blind bills

17 of 125 lines failed.

| Cause | Lines |
|---|---|
| Medicine name read differently from the label | 8 |
| Amount misread or missing | 7 |
| Quantity misread | 2 |

- **Four of the eight name misses may be label errors.** On bills 015 and 079 Patram read "PRUGO" and the label says
  "Prubu". The print looks like PRUGO to us. They still count as misses.
- **Batch numbers are the weakest field.** Typical errors: `9` for `3`, and one digit lost from `211211102`.
- **Two errors were not flagged:** that lost digit (bill 059), and a faint net amount of 682.05 read as 687.05 (bill 016),
  though the row's own taxable value and GST add up to 682.05. The amount is not posted to stock.

All 13 invented rows were held by the gate. They were misread names and two "challan number" lines read as products.

**Free quantity is not measured.** It has no labels, and Patram's doubt about it does not hold a row, so a misread free
quantity can reach stock.

## Synthetic GST invoices

30 invoices, 112 lines, a layout we never tuned for: invoice number 30/30, name 112/112, quantity, rate and amount 100/112,
GST 99/112. All 12 lines that failed on quantity, rate and amount failed in our code: four receipts print one item over
three lines, and we split each into three rows. We left this unfixed so that the score stays a first reading.

## Speed and cost

Apple M1, 16 GB, 4-bit, one page at a time, 10 practice bills read afresh on 25 December 2026
(`eval/timing/mlx-4bit/dev.jsonl`). All 10 answers were identical to the accuracy run.

| | All 10 pages | Without the interrupted page |
|---|---|---|
| Median response time | 98 s | 97 s |
| Slowest page | 300 s | 123 s |
| Pages a minute | 0.52 | 0.63 |
| Cost per 1,000 pages at Rs 5 an hour | Rs 160 | Rs 132 |

We quote the first column. During one page the Mac's load average reached 39, against 3 to 8 for the others, and that page
took 300 s. The median time to the first token was 47 s.

Rs 5 an hour is an assumption: a Rs 60,000 computer used 11 hours a day for three years, without electricity. Change it with
`python benchmark.py --machine "Apple M1, 16 GB" --price-per-hour 5`.

The 131 blind, GST and holdout bills, read while other programs were busy, took a median of 114 s.
