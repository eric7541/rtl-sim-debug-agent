# Debug report: 07_requant_golden

- Mode: `agent`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **fixed**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **2/2 passed**
- LLM turns: 9  |  simulations: 3  |  waveform probes: 0  |  edits: 4
- Tokens: 58098 in / 2424 out  |  cost: $0.1404 (estimate from list prices)  |  wall time: 24.9s
- Stop reason: finish

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Symptom

Sample 13 gave -128 where -127 was expected; after fixing that, sample 51 gave 85 where 84 was expected.

## Root cause

The RTL differed from the golden software model in two ways. (1) The model clips to a symmetric range [-127,127], but the RTL clipped to [-128,127]. Sample 13 has x=-1810, which gives -735 before clipping; the vector expects 0x81 (-127). (2) The RTL rounds ties half-up, but the model rounds ties to even. Sample 51 has x=208, so x*13/32 = 84.5; the vector expects 84 and the RTL gave 85.

## Fix

Changed the negative clip bound to -127. Added tie detection (p[S-1:0]==HALF) and decrement the half-up result when it is odd, which rounds ties to even. All 2000 vectors now pass.

## Bug class

spec-from-vectors (rounding/clipping convention)

## Lesson

When the golden vectors are the spec, the unstated conventions (tie rounding, clip range) have to be inferred from the first mismatches. Work out the arithmetic of each failing sample by hand. The bench stops at the first mismatch, so fixing one convention can expose another.

## Confidence

medium

## Patch

```diff
--- a/rtl/requant.v
+++ b/rtl/requant.v
@@ -18,7 +18,10 @@
     reg               v1;
 
     // stage 2: round to nearest, then saturate to int8
+    wire               tie  = (p[S-1:0] == HALF[S-1:0]);
+    // round to nearest, ties to even
     wire signed [23:0] rounded = (p + HALF) >>> S;
+    wire signed [23:0] rounded_e = (tie && rounded[0]) ? rounded - 24'sd1 : rounded;
 
     always @(posedge clk or negedge rst_n) begin
         if (!rst_n) begin
@@ -29,12 +32,12 @@
                 p <= x * $signed({1'b0, M});
             out_valid <= v1;
             if (v1) begin
-                if (rounded > 24'sd127)
-                    y <= 8'sd127;
-                else if (rounded < -24'sd128)
-                    y <= -8'sd128;
-                else
-                    y <= rounded[7:0];
+                if (rounded_e > 24'sd127)
+                      y <= 8'sd127;
+                  else if (rounded_e < -24'sd127)
+                      y <= -8'sd127;
+                  else
+                      y <= rounded_e[7:0];
             end
         end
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

**[step 1] tool `read_file`** `{'path': 'tb/tb_requant.v'}`

```
tb/tb_requant.v (testbench, read-only; lines 1-63 of 63)
   1  `timescale 1ns/1ps
   2  // Bit-exact check of requant against golden vectors exported from the software model.
   3  // Like most vector-replay benches it stops at the first mismatch.
   4  // plusargs: +set=<0|1|2> (vector set), +novcd
   5  module tb;
   6      localparam N = 2000;
   7      reg               clk = 0, rst_n = 0;
   8      reg               in_valid = 0;
   9      reg signed [15:0] x = 0;
  10      wire              out_valid;
  11      wire signed [7:0] y;
  12  
  13      requant dut (.clk(clk), .rst_n(rst_n), .in_valid(in_valid), .x(x), .out_valid(out_valid), .y(y));
  14  
  15      always #5 clk = ~clk;
  16  
  17      reg [15:0] in_mem  [0:N-1];
  18      reg [7:0]  exp_mem [0:N-1];
  19      integer    set, in_idx = 0, out_idx = 0, lfsr = 32'h1234_5678, idle;
  20      wire signed [7:0] exp_y = exp_mem[out_idx];   // expected value for the next output
  21  
  22      always @(posedge clk) if (rst_n && out_valid) begin
  23          if (y !== exp_y) begin
  24              $display("[FAIL] t=%0t sample %0d: got %0d, expected %0d", $time, out_idx, y, exp_y);
  25              $display("TEST FAILED (stopped at first mismatch; %0d samples matched before it)", out_idx);
  26              $finish;
  27          end
  28          out_idx = out_idx + 1;
  29      end
  30  
  31      initial begin
  32          if (!$value$plusargs("set=%d", set)) set = 0;
  33          case (set)
  34         
... [1421 chars omitted]
```

**[step 2] tool `read_file`** `{'path': 'tb/vectors/in.hex', 'start_line': '1', 'end_line': '40'}`

```
tb/vectors/in.hex (test data, read-only; lines 1-40 of 2000)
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
```

**[step 2] tool `read_file`** `{'path': 'tb/vectors/exp.hex', 'start_line': '1', 'end_line': '40'}`

```
tb/vectors/exp.hex (test data, read-only; lines 1-40 of 2000)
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
```

**[step 3] tool `edit_file`** `{'path': 'rtl/requant.v', 'old_text': "                  else if (rounded < -24'sd128)\n                      y <= -8'sd128;", 'new_text': "                  else if (rounded < -24'sd127)\n                      y <= -8'sd127;"}`

```
edited rtl/requant.v (2 line(s) -> 2 line(s))
```

**[step 3] tool `run_simulation`** `{}`

```
VERDICT: FAIL  (wall 0.03s)
--- simulation output ---
[FAIL] t=595000 sample 51: got 85, expected 84
TEST FAILED (stopped at first mismatch; 51 samples matched before it)
tb/tb_requant.v:26: $finish called at 595000 (1ps)
```

**[step 4] tool `read_file`** `{'path': 'tb/vectors/in.hex', 'start_line': '52', 'end_line': '52'}`

```
tb/vectors/in.hex (test data, read-only; lines 52-52 of 2000)
  52  00d0
```

**[step 5] tool `edit_file`** `{'path': 'rtl/requant.v', 'old_text': '    wire signed [23:0] rounded = (p + HALF) >>> S;', 'new_text': "    wire signed [23:0] base = p >>> S;\n    wire               tie  = (p[S-1:0] == HALF[S-1:0]);\n    // round to nearest, ties to even\n    wire signed [23:0] rounded = (p + HALF) >>> S;\n    wire signed [23:0] rounded_e = (tie && rounded[0]) ? rounded - 24'sd1 : rounded;"}`

```
edited rtl/requant.v (1 line(s) -> 5 line(s))
```

**[step 6] tool `read_file`** `{'path': 'rtl/requant.v', 'start_line': '14', 'end_line': '45'}`

```
rtl/requant.v (RTL, editable; lines 14-45 of 45)
  14      localparam signed [23:0] HALF = 1 << (S - 1);
  15  
  16      // stage 1: multiply
  17      reg signed [23:0] p;
  18      reg               v1;
  19  
  20      // stage 2: round to nearest, then saturate to int8
  21      wire signed [23:0] base = p >>> S;
  22      wire               tie  = (p[S-1:0] == HALF[S-1:0]);
  23      // round to nearest, ties to even
  24      wire signed [23:0] rounded = (p + HALF) >>> S;
  25      wire signed [23:0] rounded_e = (tie && rounded[0]) ? rounded - 24'sd1 : rounded;
  26  
  27      always @(posedge clk or negedge rst_n) begin
  28          if (!rst_n) begin
  29              p <= 0; v1 <= 1'b0; out_valid <= 1'b0; y <= 0;
  30          end else begin
  31              v1 <= in_valid;
  32              if (in_valid)
  33                  p <= x * $signed({1'b0, M});
  34              out_valid <= v1;
  35              if (v1) begin
  36                  if (rounded > 24'sd127)
  37                      y <= 8'sd127;
  38                    else if (rounded < -24'sd127)
  39                        y <= -8'sd127;
  40                  else
  41                      y <= rounded[7:0];
  42              end
  43          end
  44      end
  45  endmodule
```

**[step 7] tool `edit_file`** `{'path': 'rtl/requant.v', 'old_text': "                if (rounded > 24'sd127)\n                      y <= 8'sd127;\n                    else if (rounded < -24'sd127)\n                        y <= -8'sd127;\n                  else\n                      y <= rounded[7:0];", 'new_text': "                if (rounded_e > 24'sd127)\n                      y <= 8'sd127;\n                  else if (rounded_e < -24'sd127)\n                      y <= -8'sd127;\n                  else\n                      y <= rounded_e[7:0];"}`

```
edited rtl/requant.v (6 line(s) -> 6 line(s))
```

**[step 7] tool `edit_file`** `{'path': 'rtl/requant.v', 'old_text': '    wire signed [23:0] base = p >>> S;\n', 'new_text': ''}`

```
edited rtl/requant.v (1 line(s) -> 0 line(s))
```

**[step 8] tool `run_simulation`** `{}`

```
VERDICT: PASS  (wall 0.06s)
--- simulation output ---
TEST PASSED (2000 samples bit-exact)
tb/tb_requant.v:61: $finish called at 21520000 (1ps)
```

**[step 9] tool `finish`** `{'status': 'fixed', 'symptom': 'Sample 13 gave -128 where -127 was expected; after fixing that, sample 51 gave 85 where 84 was expected.', 'root_cause': 'The RTL differed from the golden software model in two ways. (1) The model clips to a symmetric range [-127,127], but the RTL clipped to [-128,127]. Sample 13 has x=-1810, which gives -735 before clipping; the vector expects 0x81 (-127). (2) The RTL rounds ties half-up, but the model rounds ties to \n... [88 chars omitted]', 'fix_summary': 'Changed the negative clip bound to -127. Added tie detection (p[S-1:0]==HALF) and decrement the half-up result when it is odd, which rounds ties to even. All 2000 vectors now pass.', 'bug_class': 'spec-from-vectors (rounding/clipping convention)', 'lesson': 'When the golden vectors are the spec, the unstated conventions (tie rounding, clip range) have to be inferred from the first mismatches. Work out the arithmetic of each failing sample by hand. The bench stops at the first mismatch, so fixing one convention can expose another.', 'confidence': 'medium'}`

```
session closed; the harness will now verify the result independently.
```
