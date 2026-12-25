# Chemist bill reader: photo to stock, with a gate

BharatGen Hackathon, Track 4: Built for Bharat

## Problem

A small chemist receives paper bills from many distributors. Each line has a batch number, expiry date, quantity and MRP
that must be typed into the stock register. A wrong batch or expiry is worse than a blank one, because expired or recalled
strips are then found by hand or not at all.

Bill scanning is already sold to chemists. We looked at five vendors' websites and found no published accuracy on any. A
shop cannot tell which rows to trust. Our aim was an open reader that publishes its accuracy for each field and holds the
rows it doubts.

## Approach

1. **Patram 1.5 reads the photo.** We first asked for JSON with our field names. Patram read the characters correctly but
   put some under the wrong names. Asking it to copy the printed table with its own headings fixed that.
2. **Code maps the headings** to fields and realigns shifted rows.
3. **Checks look for contradictions:** quantity × rate against amount, GST, MRP against rate, expiry against bill date, and
   Patram's own confidence in each cell.
4. **A gate decides.** Rows that pass are posted to a stock ledger. The rest wait, with the reason and the bill photo, until
   a person corrects, accepts or rejects them. The same bill cannot be posted twice.

It runs on a 16 GB Apple M1 with the community 4-bit build, using 6.5 GB of graphics memory at peak. Bills never leave the
computer. No model was trained. Prompt, checks and cut-offs were chosen on 33 practice bills, then frozen before the test
bills were read once.

## Results

| Medicine lines right | Patram 1.5 4-bit | OCR + rules baseline | Best published* |
|---|---|---|---|
| Blind, 68 bills | **108/125 (86%, range 79–91%)** | 55/125 (44%) | 81/125 (65%) |
| Holdout, 33 bills | **75/77 (97%, range 91–99%)** | 30/77 (39%) | 55/77 (71%) |

*Those models were given OCR text; Patram was given the photo. This compares whole systems, not just models.

| Blind, 34 bills | Name | Quantity | Amount | Batch | Expiry | MRP | Whole line |
|---|---|---|---|---|---|---|---|
| Patram | 98% | 96% | 91% | 83% | 98% | 98% | **76%** |
| Baseline | 84% | 51% | 62% | 78% | 81% | 36% | 35% |

**The gate.** On those 34 bills, 16 rows were wrong or invented. One got past the gate. With the baseline, 10 of 31 did.

**Synthetic GST invoices** (30 invoices, 112 lines, not tuned for): names 100%, quantity, rate and amount 89%.

**Speed and cost** (Apple M1, 16 GB, 10 pages): median 98 seconds a page, slowest 300, 0.52 pages a minute, about Rs 160 per
1,000 pages if the computer costs Rs 5 an hour. All 10 answers matched the accuracy run exactly. Full-precision and 8-bit
accuracy, and speed on an NVIDIA GPU, are **not yet measured**. The notebook to do so is in the repository.

## Failures

- **Too many rows are held.** 107 of 166 blind rows (64%) waited for a person, and many were right. On the 34 fully labelled
  bills, 23 of the 34 held medicine lines were right. Most were held over doubt about the batch number.
- **Batch numbers are the weakest field.** The one wrong row that got through had lost a digit: `211211102` became
  `21121102`.
- **Free quantity is not measured,** and doubt about it does not hold a row.
- **Faint print.** A net amount of 682.05 was read as 687.05 and not flagged.
- **Receipts that print an item over three lines** were split into three rows by our code. This caused every quantity, rate
  and amount error on the GST invoices.
- **Narrow data.** All pharmacy bills come from one chemist in Surat. The batch, expiry and MRP labels were drafted by an AI
  assistant before Patram read the bills, and are not yet confirmed by a person.
- **No chemist has tried it yet.**

## Next steps

1. Sit with chemists, watch them enter a bill, and learn whether holding this many rows saves them time.
2. Measure full precision, 8-bit and 4-bit on one GPU.
3. Hold fewer correct rows, for example by comparing a batch with earlier bills from the same distributor.
4. Collect permitted bills from other cities and distributors, and read stacked receipts.
5. Build an import for one billing program that chemists use.
