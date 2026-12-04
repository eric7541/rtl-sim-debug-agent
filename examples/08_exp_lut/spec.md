# softmax_exp — design intent

Exponential stage of the hardware softmax used in the attention block.

- `d` is the non-negative distance of a score to the row maximum (8 bit, unsigned).
- One cycle after `in_valid`, `out_valid = 1` and `e = round(255 * exp(-d / 32))`.
- The function is stored in a 256-entry ROM, `rtl/exp_lut.mem` (one hex value per line, the
  index is in the trailing comment). The file was produced by a generator script that is not in
  this repository; it is design data and may be corrected by hand.
