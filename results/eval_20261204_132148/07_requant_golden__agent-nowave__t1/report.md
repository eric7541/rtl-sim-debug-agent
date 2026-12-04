# Debug report: 07_requant_golden

- Mode: `agent-nowave`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **fixed**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **2/2 passed**
- LLM turns: 4  |  simulations: 3  |  waveform probes: 0  |  edits: 2
- Tokens: 29925 in / 2263 out  |  cost: $0.0825 (estimate from list prices)  |  wall time: 21.8s
- Stop reason: finish

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Symptom

The testbench failed against the golden vectors. Sample 13 gave -128 where -127 was expected. After that fix, sample 51 gave 85 where 84 was expected.

## Root cause

The RTL differed from the software model in two places the design note left unspecified. (1) The model clips symmetrically to [-127, 127], while the RTL clipped to -128. The first failure was x=0xf8ee, which gives -735 before clipping, and every saturated negative golden output is 0x81. (2) The model rounds exact ties half to even, while the RTL used round-half-up. x=208 gives 84.5 and the golden value is 84. Other ties confirm it: 71.5 gives 72, -6.5 gives -6, and 110.5 gives 110.

## Fix

The lower clip bound is now -127. Rounding is now half-to-even: on an exact tie (the low S bits equal HALF) with an even floor result, the adder uses HALF-1 so the tie rounds down to the even value. All 2000 vectors pass.

## Bug class

spec-mismatch-golden-model (clip range / tie rounding)

## Lesson

When the vectors are the spec, derive the unspecified conventions (clip range, tie rounding) from the golden data. Look at saturated outputs and exact-tie inputs, and fix one mismatch at a time, because each fix exposes the next.

## Confidence

high

## Patch

```diff
--- a/rtl/requant.v
+++ b/rtl/requant.v
@@ -18,7 +18,10 @@
     reg               v1;
 
     // stage 2: round to nearest, then saturate to int8
-    wire signed [23:0] rounded = (p + HALF) >>> S;
+    // round half to even: on an exact tie, add HALF-1 when the floor result is even
+    wire               tie     = (p[S-1:0] == HALF[S-1:0]);
+    wire               lsb     = p[S];
+    wire signed [23:0] rounded = (p + HALF - ((tie && !lsb) ? 24'sd1 : 24'sd0)) >>> S;
 
     always @(posedge clk or negedge rst_n) begin
         if (!rst_n) begin
@@ -31,8 +34,8 @@
             if (v1) begin
                 if (rounded > 24'sd127)
                     y <= 8'sd127;
-                else if (rounded < -24'sd128)
-                    y <= -8'sd128;
+                else if (rounded < -24'sd127)
+                      y <= -8'sd127;
                 else
                     y <= rounded[7:0];
             end
```

## Trace

### Initial simulation

```
VERDICT: FAIL  (wall 0.03s)
--- simulation output ---
[FAIL] t=195000 sample 13: got -128, expected -127
TEST FAILED (stopped at first mismatch; 13 samples matched before it)
tb/tb_requant.v:26: $finish called at 195000 (1ps)
```

**[step 1] tool `read_file`** `{'path': 'rtl/requant.v'}`

```
rtl/requant.v (RTL, editable; lines 1-41 of 41)
   1  // Requantisation stage after the attention MAC:  y = clip(round(x * M / 2^S)).
   2  // Must be bit-exact with the software quantised model (see tb/vectors).
   3  module requant #(
   4      parameter [7:0] M = 8'd13,
   5      parameter       S = 5
   6  ) (
   7      input                    clk,
   8      input                    rst_n,
   9      input                    in_valid,
  10      input      signed [15:0] x,
  11      output reg               out_valid,
  12      output reg signed [7:0]  y
  13  );
  14      localparam signed [23:0] HALF = 1 << (S - 1);
  15  
  16      // stage 1: multiply
  17      reg signed [23:0] p;
  18      reg               v1;
  19  
  20      // stage 2: round to nearest, then saturate to int8
  21      wire signed [23:0] rounded = (p + HALF) >>> S;
  22  
  23      always @(posedge clk or negedge rst_n) begin
  24          if (!rst_n) begin
  25              p <= 0; v1 <= 1'b0; out_valid <= 1'b0; y <= 0;
  26          end else begin
  27              v1 <= in_valid;
  28              if (in_valid)
  29                  p <= x * $signed({1'b0, M});
  30              out_valid <= v1;
  31              if (v1) begin
  32                  if (rounded > 24'sd127)
  33                      y <= 8'sd127;
  34                  else if (rounded < -24'sd128)
  35                      y <= -8'sd128;
  36                  else
  37                      y <= rounded[7:0];
  38              end
... [48 chars omitted]
```

**[step 1] tool `read_file`** `{'path': 'tb/vectors/in.hex'}`

```
tb/vectors/in.hex (test data, read-only; lines 1-400 of 2000)
   1  ff6e
   2  ff05
   3  00f8
   4  0128
   5  00db
   6  ff2c
   7  ff1b
   8  0108
   9  0117
  10  ffb8
  11  0128
  12  016b
  13  ff06
  14  f8ee
  15  ff5c
  16  ff67
  17  011c
  18  ff8d
  19  011c
  20  0051
  21  ff14
  22  ffa6
  23  00f4
  24  0015
  25  00a4
  26  ffd2
  27  ffcd
  28  0007
  29  0033
  30  fffa
  31  ff1e
  32  0080
  33  0032
  34  00c8
  35  ff23
  36  011e
  37  0015
  38  003a
  39  0125
  40  ff1a
  41  ffe8
  42  ff16
  43  0011
  44  009c
  45  005f
  46  0037
  47  00ac
  48  ff4b
  49  ffb3
  50  ff58
  51  006b
  52  00d0
  53  009f
  54  fff0
  55  008c
  56  fff1
  57  0043
  58  0059
  59  fa9a
  60  ff6e
  61  ffc2
  62  ff8e
  63  fed8
  64  00f7
  65  0117
  66  ff54
  67  00e3
  68  02aa
  69  ff0b
  70  0110
  71  006c
  72  00c1
  73  ff13
  74  ffa9
  75  ff44
  76  ff09
  77  0118
  78  ff3b
  79  0201
  80  ffa8
  81  ff6c
  82  0037
  83  00b9
  84  00c7
  85  ffa4
  86  0013
  87  ff3c
  88  ffe3
  89  ff79
  90  ffa6
  91  00a3
  92  0100
  93  0451
  94  ff31
  95  ffdf
  96  ff7f
  97  ffb8
  98  00d6
  99  ffb8
 100  ff9b
 101  006e
 102  ffbc
 103  00cc
 104  fef1
 105  04d4
 106  ffdd
 107  0034
 108  0039
 109  fe05
 110  ff3c
 111  ff9d
 112  00c2
 113  fed5
 114  0034
 115  ff2a
 116  ff4e
 117  04b4
 118  ffa0
 119  ff8a
 120  0028
 121  0069
 122  ff2a
 123  ff82
 124  f8a0
 125  00b0
 126  ff69
 127  00b9
 128  003a
 129  0105
 130  fee2
 131  ff
... [3027 chars omitted]
```

**[step 1] tool `read_file`** `{'path': 'tb/vectors/exp.hex'}`

```
tb/vectors/exp.hex (test data, read-only; lines 1-400 of 2000)
   1  c5
   2  9a
   3  65
   4  78
   5  59
   6  aa
   7  a3
   8  6b
   9  71
  10  e3
  11  78
  12  7f
  13  9a
  14  81
  15  bd
  16  c2
  17  73
  18  d1
  19  73
  20  21
  21  a0
  22  db
  23  63
  24  09
  25  43
  26  ed
  27  eb
  28  03
  29  15
  30  fe
  31  a4
  32  34
  33  14
  34  51
  35  a6
  36  74
  37  09
  38  18
  39  77
  40  a3
  41  f6
  42  a1
  43  07
  44  3f
  45  27
  46  16
  47  46
  48  b6
  49  e1
  50  bc
  51  2b
  52  54
  53  41
  54  fa
  55  39
  56  fa
  57  1b
  58  24
  59  81
  60  c5
  61  e7
  62  d2
  63  88
  64  64
  65  71
  66  ba
  67  5c
  68  7f
  69  9c
  70  6e
  71  2c
  72  4e
  73  a0
  74  dd
  75  b4
  76  9c
  77  72
  78  b0
  79  7f
  80  dc
  81  c4
  82  16
  83  4b
  84  51
  85  db
  86  08
  87  b0
  88  f4
  89  c9
  90  db
  91  42
  92  68
  93  7f
  94  ac
  95  f3
  96  cc
  97  e3
  98  57
  99  e3
 100  d7
 101  2d
 102  e4
 103  53
 104  92
 105  7f
 106  f2
 107  15
 108  17
 109  81
 110  b0
 111  d8
 112  4f
 113  87
 114  15
 115  a9
 116  b8
 117  7f
 118  d9
 119  d0
 120  10
 121  2b
 122  a9
 123  cd
 124  81
 125  48
 126  c3
 127  4b
 128  18
 129  6a
 130  8c
 131  b1
 132  c0
 133  d7
 134  de
 135  de
 136  ea
 137  0d
 138  34
 139  9f
 140  81
 141  79
 142  5d
 143  57
 144  c5
 145  8e
 146  d2
 147  c4
 148  4b
 149  b8
 150  0d
 151  63
 152  b2
 153  9e
 154  f9
 155  af
 156  70
 157  a0
 158  58
 159  d9
 160  
... [2228 chars omitted]
```

**[step 2] tool `edit_file`** `{'path': 'rtl/requant.v', 'old_text': "                else if (rounded < -24'sd128)\n                      y <= -8'sd128;", 'new_text': "                else if (rounded < -24'sd127)\n                      y <= -8'sd127;"}`

```
edited rtl/requant.v (2 line(s) -> 2 line(s))
```

**[step 2] tool `run_simulation`** `{}`

```
VERDICT: FAIL  (wall 0.03s)
--- simulation output ---
[FAIL] t=595000 sample 51: got 85, expected 84
TEST FAILED (stopped at first mismatch; 51 samples matched before it)
tb/tb_requant.v:26: $finish called at 595000 (1ps)
```

**[step 3] tool `edit_file`** `{'path': 'rtl/requant.v', 'old_text': '    wire signed [23:0] rounded = (p + HALF) >>> S;', 'new_text': "    // round half to even: on an exact tie, add HALF-1 when the floor result is even\n    wire               tie     = (p[S-1:0] == HALF[S-1:0]);\n    wire               lsb     = p[S];\n    wire signed [23:0] rounded = (p + HALF - ((tie && !lsb) ? 24'sd1 : 24'sd0)) >>> S;"}`

```
edited rtl/requant.v (1 line(s) -> 4 line(s))
```

**[step 3] tool `run_simulation`** `{}`

```
VERDICT: PASS  (wall 0.05s)
--- simulation output ---
TEST PASSED (2000 samples bit-exact)
tb/tb_requant.v:61: $finish called at 21520000 (1ps)
```

**[step 4] tool `finish`** `{'status': 'fixed', 'symptom': 'The testbench failed against the golden vectors. Sample 13 gave -128 where -127 was expected. After that fix, sample 51 gave 85 where 84 was expected.', 'root_cause': 'The RTL differed from the software model in two places the design note left unspecified. (1) The model clips symmetrically to [-127, 127], while the RTL clipped to -128. The first failure was x=0xf8ee, which gives -735 before clipping, and every saturated negative golden output is 0x81. (2) The mode\n... [186 chars omitted]', 'fix_summary': 'The lower clip bound is now -127. Rounding is now half-to-even: on an exact tie (the low S bits equal HALF) with an even floor result, the adder uses HALF-1 so the tie rounds down to the even value. All 2000 vectors pass.', 'bug_class': 'spec-mismatch-golden-model (clip range / tie rounding)', 'lesson': 'When the vectors are the spec, derive the unspecified conventions (clip range, tie rounding) from the golden data. Look at saturated outputs and exact-tie inputs, and fix one mismatch at a time, because each fix exposes the next.', 'confidence': 'high'}`

```
session closed; the harness will now verify the result independently.
```
