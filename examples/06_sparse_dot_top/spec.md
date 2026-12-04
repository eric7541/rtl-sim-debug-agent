# sparse_dot_top — design intent

Top level of a sparse dot-product datapath (score gating + MAC), three modules.

- Each accepted element (`in_valid`) carries `score`, `a`, `b`; `thr` is constant within a vector.
- An element contributes `a * b` (signed) to the vector sum iff `score >= thr` (signed).
- `in_last` marks the last element of a vector. Some cycles later `out_valid` pulses once per
  vector with `out_sum` = sum of the contributing products and `out_nnz` = number of
  contributing elements. Results come out in input order.
- `score_gate` was re-pipelined in rev B (input register added), so its latency is now
  **2 cycles**. The data pins `score/a/b` may carry arbitrary values on idle cycles.
