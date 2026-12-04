# skid_buffer — design intent

One-entry pipeline stage with a skid register, valid/ready on both sides.

- A word is transferred on a side in a cycle where that side's `valid && ready` is high.
- `in_ready` must not depend combinationally on `out_ready` (that is the whole point of a
  skid buffer: it cuts the ready timing path).
- Every word accepted upstream appears downstream exactly once, in order.
- `out_data` must stay stable while `out_valid && !out_ready`.
