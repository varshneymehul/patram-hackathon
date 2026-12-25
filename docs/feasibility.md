# Does Patram 1.5 run on a 16 GB Apple M1?

Yes, in the community 4-bit MLX build (`marutichintan/Patram1.5-7B-mlx-4bit`, pinned revision, 4.5 GB). Measured on
25 December 2026 on practice (dev) bills. The Mac was in Low Power Mode with other programs open, so times vary a lot.

| Step | Finding |
|---|---|
| Peak GPU memory | 6.5 GB |
| Image preparation | 0.2 s |
| Image encoder, 16 crops | 20 to 24 s |
| Until the first token | 69 to 161 s |
| Each output token | 0.26 to 0.46 s |
| One bill, 2 to 5 lines | 147 to 313 s |

What we changed:

- **float16 instead of bfloat16.** The M1 GPU has no native bfloat16. The text for two bills was identical, and time per
  token fell from 0.46 to 0.30 s and from 0.41 to 0.26 s. These were single runs on a busy machine.
- **Output layer for the last position only.** The other positions are not needed to choose the next token.
- **Copy the table instead of filling a JSON form.** Asked for JSON with our field names, Patram read the characters
  correctly but put values under the wrong names: a GST amount as the GST percentage, or an MRP as free quantity. Asked to
  copy the table with its printed headers, it got every cell right on the bill where JSON had failed. Our code now maps
  the headers.

The project page asks for a 20 GB GPU for full precision, so that run is not possible on this machine. It was done on
a 36 GB M3 Max, with a peak of 17.5 GB. See [results](results.md).

With Low Power Mode off but other programs still busy, 131 later bills took a median of 1 minute 54 seconds. See
[results](results.md).
