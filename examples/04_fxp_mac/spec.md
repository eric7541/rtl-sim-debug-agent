# fxp_mac — design intent

Streaming dot product of two vectors of **signed** 8-bit fixed-point values.

- Each cycle with `in_valid`, the signed product `a * b` is added to an internal accumulator.
- `in_last` marks the last element of a vector. One cycle later `out_valid = 1` and
  `out_sum` holds the signed sum of all products of that vector; the accumulator restarts at 0.
- Vectors may follow each other back-to-back and may contain idle cycles (`in_valid = 0`).
