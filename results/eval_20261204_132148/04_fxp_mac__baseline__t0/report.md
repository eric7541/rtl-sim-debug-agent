# Debug report: 04_fxp_mac

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **submitted**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 1
- Tokens: 2773 in / 330 out  |  cost: $0.0088 (estimate from list prices)  |  wall time: 3.2s
- Stop reason: patch_applied

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Root cause

prod is declared unsigned 16-bit, so acc + prod zero-extends the product instead of sign-extending it. Negative products corrupt the sum.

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

**[step 1] LLM:** The bug is in how the product is declared. `prod` is an unsigned 16-bit wire, so `acc + prod` zero-extends it to 24 bits. Negative products then turn into large positive values. Vectors 0 to 2 use only non-negative operands and pass, which fits this.

The fix is to declare `prod` as `wire signed [15:0]`. Then `acc + prod` sign-extends it, because both operands are signed.

**[step 1] tool `edit_file`** `{'path': 'rtl/fxp_mac.v', 'old_text': 'wire        [15:0]   prod = a * b;', 'new_text': 'wire signed [15:0]   prod = a * b;'}`

```
edited rtl/fxp_mac.v (1 line(s) -> 1 line(s))
```
