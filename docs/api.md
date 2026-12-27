# Connecting other software

The app is the reference for how a billing or stock program can use the reader. It answers only on this computer.
Interactive documentation: `http://127.0.0.1:8000/docs`.

| Step | Call |
|---|---|
| Send a bill photo | `POST /api/bills` (form field `file`) returns `{"job": 1}` |
| Follow it | `GET /api/jobs/1` until `stage` is `done` (gives `bill_id`) or `failed` (gives `error`) |
| See what happened to each row | `GET /api/bills/{bill_id}`: rows are `POSTED`, `WAITING` or `REJECTED`, with reasons |
| All bills, newest first | `GET /api/bills`: how many rows of each are posted, waiting or rejected |
| Patram's second reading of doubtful rows | `GET /api/bills/{bill_id}`: poll while `looking_again` is true, then see `as_read.second` on waiting rows. `differs` lists the fields to compare; it never posts a row. Rows with a doubted name may also have `suggestions` |
| Rows a person must check | `GET /api/waiting` |
| Post a checked row | `POST /api/lines/{id}/confirm` with `{"values": {"name", "batch", "expiry", "qty", "free", "mrp", "rate"}}` |
| Leave a row out | `POST /api/lines/{id}/reject` |
| Stock | `GET /api/stock` or `GET /api/stock.csv` |

Rules the ledger keeps: a row posts at most once; the same photo is refused; the same bill number and date is refused
unless `allow_same_number=true`; stock is the sum of postings, each linked to its bill line.

**Not tested with Tally, Marg or any other product.** Those would need their own import format or connector.
