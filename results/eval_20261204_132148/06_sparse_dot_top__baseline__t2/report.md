# Debug report: 06_sparse_dot_top

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **submitted**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 2
- Tokens: 4348 in / 689 out  |  cost: $0.0156 (estimate from list prices)  |  wall time: 5.3s
- Stop reason: patch_applied

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Root cause

Operand delay line is 1 cycle but score_gate latency is now 2 cycles, so a/b are misaligned with g_keep/g_valid/g_last. Add a second delay stage.

## Patch

```diff
--- a/rtl/sparse_dot_top.v
+++ b/rtl/sparse_dot_top.v
@@ -21,18 +21,20 @@
         .g_valid(g_valid), .g_last(g_last), .g_keep(g_keep));
 
     // delay line: align operands with the gate decision
-    reg signed [7:0] a_d1, b_d1;
+    reg signed [7:0] a_d1, b_d1, a_d2, b_d2;
     always @(posedge clk) begin
         a_d1 <= a;
         b_d1 <= b;
+        a_d2 <= a_d1;
+        b_d2 <= b_d1;
     end
 
-    wire signed [7:0] a_gated = g_keep ? a_d1 : 8'sd0;
+    wire signed [7:0] a_gated = g_keep ? a_d2 : 8'sd0;
 
     dot_acc u_acc (
         .clk(clk), .rst_n(rst_n),
         .in_valid(g_valid), .in_last(g_last),
-        .a(a_gated), .b(b_d1),
+        .a(a_gated), .b(b_d2),
         .out_valid(out_valid), .out_sum(out_sum));
 
     // kept-element counter (aligned with out_valid)
```

## Trace

### Initial simulation

```
VERDICT: FAIL  (wall 0.04s)
--- simulation output ---
[FAIL] t=155000 vector #0 out_sum: got 561, expected -1908
[FAIL] t=485000 vector #3 out_sum: got -2463, expected 2350
[FAIL] t=585000 vector #4 out_sum: got -1530, expected -1976
[FAIL] t=825000 vector #5 out_sum: got -21869, expected -5509
[FAIL] t=975000 vector #6 out_sum: got 7791, expected -328
[FAIL] t=1145000 vector #7 out_sum: got -15948, expected 4157
[FAIL] t=1325000 vector #8 out_sum: got 6454, expected 12874
[FAIL] t=1375000 vector #9 out_sum: got -13348, expected -11354
TEST FAILED (46 errors, 50 vectors checked)
tb/tb_sparse_dot_top.v:98: $finish called at 6630000 (1ps)
```

**[step 1] LLM:** The gate now has a latency of 2 cycles, but the operand delay line in `sparse_dot_top` is only 1 cycle deep. That means `a` and `b` are misaligned with `g_keep`. The fix is to add a second delay stage.

The `out_nnz` counter is aligned with `g_valid`, `g_last` and `g_keep`, so it needs no change. The testbench reports no `out_nnz` errors in the first eight failures, which fits. Only `out_sum` is wrong.

I'll change the delay line to two stages: `a_d1 <= a; a_d2 <= a_d1`, and the same for `b`. Then I'll use `a_d2` and `b_d2` downstream.

**[step 1] tool `edit_file`** `{'path': 'rtl/sparse_dot_top.v', 'old_text': "    reg signed [7:0] a_d1, b_d1;\n    always @(posedge clk) begin\n        a_d1 <= a;\n        b_d1 <= b;\n    end\n\n    wire signed [7:0] a_gated = g_keep ? a_d1 : 8'sd0;", 'new_text': "    reg signed [7:0] a_d1, b_d1, a_d2, b_d2;\n    always @(posedge clk) begin\n        a_d1 <= a;\n        b_d1 <= b;\n        a_d2 <= a_d1;\n        b_d2 <= b_d1;\n    end\n\n    wire signed [7:0] a_gated = g_keep ? a_d2 : 8'sd0;"}`

```
edited rtl/sparse_dot_top.v (7 line(s) -> 9 line(s))
```

**[step 1] tool `edit_file`** `{'path': 'rtl/sparse_dot_top.v', 'old_text': '.b(b_d1),', 'new_text': '.b(b_d2),'}`

```
edited rtl/sparse_dot_top.v (1 line(s) -> 1 line(s))
```
