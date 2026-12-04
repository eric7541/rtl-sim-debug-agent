# Debug report: 04_fxp_mac

- Mode: `agent`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **fixed**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 3  |  simulations: 2  |  waveform probes: 0  |  edits: 1
- Tokens: 11207 in / 672 out  |  cost: $0.0291 (estimate from list prices)  |  wall time: 7.8s
- Stop reason: finish

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Symptom

out_sum was wrong for vectors containing negative products. The values were too large, which is consistent with zero-extension.

## Root cause

The wire `prod` was declared unsigned ([15:0]). In `acc + prod` the expression is therefore unsigned, so negative products were zero-extended to 24 bits instead of sign-extended. I found this by reading the RTL and did not probe the waveform.

## Fix

Declared `prod` as `wire signed [15:0]`. The sum now sign-extends the product, and the simulation passes all 543 checks.

## Bug class

signedness

## Lesson

An unsigned intermediate wire or reg in an expression makes the whole expression unsigned, so operands are zero-extended. Declare intermediate signals signed whenever they hold signed data.

## Confidence

high

## Patch

```diff
--- a/rtl/fxp_mac.v
+++ b/rtl/fxp_mac.v
@@ -12,7 +12,7 @@
     output reg signed [AW-1:0]  out_sum
 );
     reg  signed [AW-1:0] acc;
-    wire        [15:0]   prod = a * b;
+    wire signed [15:0]   prod = a * b;
     wire signed [AW-1:0] sum  = acc + prod;
 
     always @(posedge clk or negedge rst_n) begin
```

## Bug journal

- Retrieved at start: J001
- Stored after verification: J002

## Trace

### Initial simulation

```
VERDICT: FAIL  (wall 0.04s)
--- simulation output ---
[FAIL] t=315000 vector #3 out_sum: got 142312, expected 11240
[FAIL] t=455000 vector #4 out_sum: got 323526, expected -4154
[FAIL] t=495000 vector #5 out_sum: got 190196, expected -6412
[FAIL] t=535000 vector #7 out_sum: got 63031, expected -2505
[FAIL] t=675000 vector #8 out_sum: got 436375, expected -22377
[FAIL] t=835000 vector #9 out_sum: got 280480, expected 18336
[FAIL] t=955000 vector #10 out_sum: got 336948, expected 9268
[FAIL] t=965000 vector #11 out_sum: got 63328, expected -2208
TEST FAILED (54 errors in 543 checks)
tb/tb_fxp_mac.v:72: $finish called at 5460000 (1ps)
```

### Retrieved journal entries

```
[J001] 03_sparse_mask | class: signedness | lesson: In Verilog, a relational compare is signed only if both operands are signed. One unsigned port makes the whole compare unsigned, so declare data ports signed or use $signed.
```

**[step 1] tool `read_file`** `{'path': 'rtl/fxp_mac.v'}`

```
rtl/fxp_mac.v (RTL, editable; lines 1-36 of 36)
   1  // Signed fixed-point multiply-accumulate (dot product of two streamed vectors).
   2  module fxp_mac #(
   3      parameter AW = 24
   4  ) (
   5      input                       clk,
   6      input                       rst_n,
   7      input                       in_valid,
   8      input                       in_last,
   9      input      signed [7:0]     a,
  10      input      signed [7:0]     b,
  11      output reg                  out_valid,
  12      output reg signed [AW-1:0]  out_sum
  13  );
  14      reg  signed [AW-1:0] acc;
  15      wire        [15:0]   prod = a * b;
  16      wire signed [AW-1:0] sum  = acc + prod;
  17  
  18      always @(posedge clk or negedge rst_n) begin
  19          if (!rst_n) begin
  20              acc       <= 0;
  21              out_valid <= 1'b0;
  22              out_sum   <= 0;
  23          end else begin
  24              out_valid <= 1'b0;
  25              if (in_valid) begin
  26                  if (in_last) begin
  27                      out_sum   <= sum;
  28                      out_valid <= 1'b1;
  29                      acc       <= 0;
  30                  end else begin
  31                      acc <= sum;
  32                  end
  33              end
  34          end
  35      end
  36  endmodule
```

**[step 2] LLM:** prod is unsigned 16-bit, so it gets zero-extended when added. I'll make it signed.

**[step 2] tool `edit_file`** `{'path': 'rtl/fxp_mac.v', 'old_text': '    wire        [15:0]   prod = a * b;', 'new_text': '    wire signed [15:0]   prod = a * b;'}`

```
edited rtl/fxp_mac.v (1 line(s) -> 1 line(s))
```

**[step 2] tool `run_simulation`** `{}`

```
VERDICT: PASS  (wall 0.04s)
--- simulation output ---
TEST PASSED (543 checks)
tb/tb_fxp_mac.v:72: $finish called at 5460000 (1ps)
```

**[step 3] tool `finish`** `{'status': 'fixed', 'symptom': 'out_sum was wrong for vectors containing negative products. The values were too large, which is consistent with zero-extension.', 'root_cause': 'The wire `prod` was declared unsigned ([15:0]). In `acc + prod` the expression is therefore unsigned, so negative products were zero-extended to 24 bits instead of sign-extended. I found this by reading the RTL and did not probe the waveform.', 'fix_summary': 'Declared `prod` as `wire signed [15:0]`. The sum now sign-extends the product, and the simulation passes all 543 checks.', 'bug_class': 'signedness', 'lesson': 'An unsigned intermediate wire or reg in an expression makes the whole expression unsigned, so operands are zero-extended. Declare intermediate signals signed whenever they hold signed data.', 'confidence': 'high'}`

```
session closed; the harness will now verify the result independently.
```
