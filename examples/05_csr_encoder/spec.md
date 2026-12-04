# csr_encoder — design intent

Converts a dense matrix, streamed row by row, into CSR form (as used by row-wise /
Gustavson SpGEMM front-ends).

- `clear` (one cycle, never together with `in_valid`) starts a new matrix.
- For every accepted element with `in_data != 0`, one cycle later `nz_valid = 1` with
  `nz_data` = the value and `nz_col` = its column index inside the row.
- `in_last` marks the last element of a row. One cycle later `row_valid = 1` and `row_ptr`
  = number of non-zeros in the matrix **up to and including this row** (CSR `row_ptr[i+1]`).
