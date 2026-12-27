# Video script, under 3 minutes

Use practice bill `bill-28`, and `bill-22` for the name suggestions; add `bill-22` before recording. **Before recording, cover the phone, bank, licence and tax numbers** on the photo, or blur
them in editing. If you use replay mode or speed up the reading, leave the on-screen label visible and say so.
If there is time to spare, add the same photo twice to show that it is refused.

| Time | On screen | Say |
|---|---|---|
| 0:00 | A paper bill, close on batch and expiry | "Every strip a chemist buys arrives on a paper bill. Someone types in the batch, expiry and MRP. One wrong digit, and an expired strip is hard to find." |
| 0:20 | The dashboard, empty | "Bill scanners exist. We checked five vendors' sites, and none said how often they are wrong. Ours does." |
| 0:32 | Click "Add a bill", drop the photo; Patram's table fills in on the right | "Patram 1.5 is reading the photo on an ordinary 16 GB Mac. Nothing leaves this computer. The video is sped up; this bill took about 100 seconds." |
| 0:55 | The check screen, with the doubtful MRP in yellow | "The checks run next. This MRP was read as 87.03. The app says that does not fit the rate, but 87.00 would. So it does not enter stock. For doubtful rows Patram looks again, closer, and shows me both readings: NTAS17, or NTA517." |
| 1:15 | Correct it to 87.00 and add it | "I look at the bill, correct it, and it posts." |
| 1:28 | The dashboard: stock, expiry labels, a medicine linking back to its bill | "Stock updates by batch, and each entry links back to its bill." |
| 1:40 | Open `bill-22`: similar names with scores | "When Patram doubts a name, the app shows similar ones with a score. I choose; it never does." |
| 1:50 | Terminal: `python evaluate.py` | "One script prints our results. On 68 bills it had not been tuned on, Patram got 108 of 125 medicine lines right. The best published score is 81, by a model given OCR text instead of the photo." |
| 2:12 | The gate line in the results | "On the 34 bills we labelled in full, 16 rows were wrong. One got past the gate." |
| 2:25 | The Failures section of the write-up | "The gate is too cautious: it held 64 percent of rows. And all these bills come from one shop in Surat." |
| 2:42 | The repository page | "The code, answers and labels are open. Next, we put it in front of chemists." |
