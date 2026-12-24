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
