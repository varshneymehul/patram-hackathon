# What was tuned, and on what

Everything below was decided on the 33 practice (dev) bills, before Patram read any blind bill. The commit that adds this
file is the freeze point.

| Choice | Value | Evidence on dev |
|---|---|---|
| Prompt | copy the printed table, map headers in code | the JSON prompt scrambled columns on some bills |
| Shifted rows | realign when it fits clearly better | a rack number with no header moved every cell on bill-22 |
| Cut-off for batch, expiry and unproven numbers | 0.9 | see below |
| Cut-off for medicine names | 0.6 | names are often doubted but rarely wrong |
| MRP rule | flag when one changed digit fits MRP / (1 + GST) x 0.8 | caught 189.00 for 109.00 on three lines and 87.03 for 87.00 |

66 rows, 16 with a wrong name, batch, expiry or number. "Wrong" was judged by an AI assistant looking at the bills where
Patram and the dataset's OCR text disagreed, so an error both made would be missed.

| Cut-off | Rows flagged | Wrong rows not flagged |
|---|---|---|
| 0.5 | 16 | 5 |
| 0.7 | 25 | 4 |
| 0.8 | 29 | 3 |
| 0.85 | 32 | 2 |
| **0.9** | **34** | **1** |
| 0.98 | 39 | 1 |

Names use the lower of 0.6 and the cut-off. Known weak spots:

- 19 of the 34 flagged rows were in fact right.
- The row that got through reads `SN1230G` as `SN12306` with high confidence.
- The MRP rule also fires on one correctly printed MRP (12.06 on bill-51).
- Public rule on dev after tuning: 51 of 55 lines. One missed line (bill-28) has no accepted amount in its label, and
  another (bill-47) has a label that leaves out the net amount we report. The labels were not changed.

## A second look: a helper, not a gate

We tested whether Patram could clear its own doubts. For the 28 dev rows held only because Patram was unsure, it read the
table again from a 2x enlarged crop, without being told its first answer. A row would pass if name, batch and expiry
matched the first reading. The pass mark, set beforehand, was at least 6 right rows cleared and no wrong row cleared.
An AI assistant read the correct values from the enlarged bills before seeing the second readings.

| Second look | Right rows cleared | Wrong rows cleared | Median time on an Apple M1 |
|---|---|---|---|
| Enlarged crop | 13 of 16 | 4 of 12 | 66 s |
| Enlarged crop with CLAHE contrast | 13 of 16 | 4 of 12 | 65 s |

It failed as a gate, so a second look never posts a row: Patram repeated some mistakes, such as `FOLIHAR` for `FOLIHAIR`. Two of the four were
handwritten notes read as part of the name. CLAHE changed Patram's confidence but not one character of its answers.
One sideways bill was not re-read and counts as not cleared.

After seeing these results we kept it as a helper. Where the two readings differed, the first was wrong in 7 of 10 rows, so
the app shows both and a person picks. Where they agree the row still waits. `python evaluate.py --split dev` prints these
counts for the enlarged crop from the saved answers in `eval/second-look/`. The CLAHE answers were not kept.

## Name suggestions from a public medicine list

When Patram doubts a name, the app offers up to three similar names from the
[Indian Medicine Dataset](https://github.com/junioralive/Indian-Medicine-Dataset) (about 254,000 entries) with a spelling
score. A person picks one or ignores them. Matches under 0.7, another strength, or another form are not offered.

On the 53 doubted names in the 101 blind and holdout bills, the labelled name was among the suggestions for 22, only other
names were offered for 17, and nothing for 14. Many brands on these bills are not on the list, so a high score does not mean
the name is right. The 0.7 limit came from practice bills. The form rule was added after looking at suggestions on all the
bills, so this is not an unseen test. A second public list (`dmedhi/indian-medicines`, 11,825 entries) held fewer of the names.
`python evaluate.py` prints the counts once `python scripts/fetch_medicines.py` has run. The published accuracy does not use
suggestions.
