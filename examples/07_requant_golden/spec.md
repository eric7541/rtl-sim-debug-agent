# requant — design intent

Requantisation stage behind the attention MAC: `y = clip(round(x * M / 2^S))` with `M = 13`,
`S = 5`, `x` signed 16 bit, `y` signed 8 bit, two pipeline stages.

- The block must be **bit-exact with the quantised model on the software side**. That model is
  not part of this repository; what the hardware team receives are golden vectors exported from
  it: `tb/vectors/in.hex` (inputs, 16-bit two's complement, one sample per line) and
  `tb/vectors/exp.hex` (expected outputs, 8-bit two's complement, same order).
- Where this note is silent (how exact ties are rounded, the exact clipping range), the software
  model decides, i.e. the vectors are the specification.
- The testbench replays the vectors and stops at the first mismatch.
