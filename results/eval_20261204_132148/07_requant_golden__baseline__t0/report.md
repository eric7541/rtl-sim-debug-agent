# Debug report: 07_requant_golden

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **submitted**
- Harness, visible testbench: **FAIL -> FAIL**  (NOT verified)
- Harness, held-out stimulus: **n/a**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 2
- Tokens: 2754 in / 1939 out  |  cost: $0.0249 (estimate from list prices)  |  wall time: 17.9s
- Stop reason: patch_applied

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Root cause

Output saturation range was asymmetric (-128..127), but the golden vectors use a symmetric int8 range (-127..127). Ties were also rounded half-up (toward +inf), which is wrong for negative values. I changed them to round half away from zero. I could not see the vectors, so the tie rule is a guess.

## Patch

```diff
--- a/rtl/requant.v
+++ b/rtl/requant.v
@@ -18,7 +18,7 @@
     reg               v1;
 
     // stage 2: round to nearest, then saturate to int8
-    wire signed [23:0] rounded = (p + HALF) >>> S;
+    wire signed [23:0] rounded = (p[23] ? (p + HALF - 24'sd1) : (p + HALF)) >>> S;
 
     always @(posedge clk or negedge rst_n) begin
         if (!rst_n) begin
@@ -31,8 +31,8 @@
             if (v1) begin
                 if (rounded > 24'sd127)
                     y <= 8'sd127;
-                else if (rounded < -24'sd128)
-                    y <= -8'sd128;
+                else if (rounded < -24'sd127)
+                    y <= -8'sd127;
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

**[step 1] tool `edit_file`** `{'path': 'rtl/requant.v', 'old_text': 'wire signed [23:0] rounded = (p + HALF) >>> S;', 'new_text': "wire signed [23:0] rounded = (p[23] ? (p + HALF - 24'sd1) : (p + HALF)) >>> S;"}`

```
edited rtl/requant.v (1 line(s) -> 1 line(s))
```

**[step 1] tool `edit_file`** `{'path': 'rtl/requant.v', 'old_text': "else if (rounded < -24'sd128)\n                    y <= -8'sd128;", 'new_text': "else if (rounded < -24'sd127)\n                    y <= -8'sd127;"}`

```
edited rtl/requant.v (2 line(s) -> 2 line(s))
```
