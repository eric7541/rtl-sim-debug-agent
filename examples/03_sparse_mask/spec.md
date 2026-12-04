# sparse_mask — design intent

Element-level dynamic sparsification of one attention-score row (the masking stage of a
sparse-attention accelerator).

- Scores and the threshold are **signed** Q4.4 fixed-point numbers (8 bit, two's complement).
- For every accepted element (`in_valid`), one cycle later: `out_valid = 1`,
  `out_keep = (score >= threshold)`, `out_score = score`, `out_idx` = position in the row.
- `in_last` marks the last element of a row. One cycle later `row_done = 1` and `row_nnz`
  holds the number of kept elements in that row. Index and counter restart for the next row.
- `threshold` may change between rows.
