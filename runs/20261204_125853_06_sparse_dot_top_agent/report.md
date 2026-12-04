# Debug report: 06_sparse_dot_top

- Mode: `agent`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **fixed**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 3  |  simulations: 2  |  waveform probes: 0  |  edits: 1
- Tokens: 14987 in / 867 out  |  cost: $0.0386 (estimate from list prices)  |  wall time: 7.2s
- Stop reason: finish

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Symptom

out_sum wrong for many vectors; out_nnz apparently fine.

## Root cause

score_gate latency became 2 cycles (rev B) but the a/b operand delay line in sparse_dot_top was still 1 stage, so g_keep and g_valid were applied to operands one cycle too late (misaligned). Found by reading the code, not by waveform.

## Fix

Added a second register stage for a and b so the operands match the gate's 2-cycle latency. Simulation passes with 50 vectors checked.

## Bug class

pipeline-alignment

## Lesson

When a submodule's latency changes, re-check every parallel side-path (delay lines for data) that must stay aligned with its outputs.

## Confidence

high

## Patch

```diff
--- a/rtl/sparse_dot_top.v
+++ b/rtl/sparse_dot_top.v
@@ -21,10 +21,12 @@
         .g_valid(g_valid), .g_last(g_last), .g_keep(g_keep));
 
     // delay line: align operands with the gate decision
-    reg signed [7:0] a_d1, b_d1;
+    reg signed [7:0] a_q, b_q, a_d1, b_d1;
     always @(posedge clk) begin
-        a_d1 <= a;
-        b_d1 <= b;
+        a_q  <= a;
+        b_q  <= b;
+        a_d1 <= a_q;
+        b_d1 <= b_q;
     end
 
     wire signed [7:0] a_gated = g_keep ? a_d1 : 8'sd0;
```

## Bug journal

- Retrieved at start: J002, J001
- Stored after verification: J003

## Trace

### Initial simulation

```
VERDICT: FAIL  (wall 0.05s)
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

### Retrieved journal entries

```
[J002] 04_fxp_mac | class: signedness | lesson: An unsigned intermediate wire or reg in an expression makes the whole expression unsigned, so operands are zero-extended. Declare intermediate signals signed whenever they hold signed data.
[J001] 03_sparse_mask | class: signedness | lesson: In Verilog, a relational compare is signed only if both operands are signed. One unsigned port makes the whole compare unsigned, so declare data ports signed or use $signed.
```

**[step 1] tool `read_file`** `{'path': 'rtl/sparse_dot_top.v'}`

```
rtl/sparse_dot_top.v (RTL, editable; lines 1-51 of 51)
   1  // Sparse dot product: sum over i of a[i]*b[i] for elements whose attention
   2  // score passes the threshold. Also reports how many elements were kept.
   3  module sparse_dot_top (
   4      input                    clk,
   5      input                    rst_n,
   6      input                    in_valid,
   7      input                    in_last,
   8      input      signed [7:0]  score,
   9      input      signed [7:0]  thr,
  10      input      signed [7:0]  a,
  11      input      signed [7:0]  b,
  12      output                   out_valid,
  13      output     signed [23:0] out_sum,
  14      output reg [6:0]         out_nnz
  15  );
  16      wire g_valid, g_last, g_keep;
  17  
  18      score_gate u_gate (
  19          .clk(clk), .rst_n(rst_n),
  20          .in_valid(in_valid), .in_last(in_last), .score(score), .thr(thr),
  21          .g_valid(g_valid), .g_last(g_last), .g_keep(g_keep));
  22  
  23      // delay line: align operands with the gate decision
  24      reg signed [7:0] a_d1, b_d1;
  25      always @(posedge clk) begin
  26          a_d1 <= a;
  27          b_d1 <= b;
  28      end
  29  
  30      wire signed [7:0] a_gated = g_keep ? a_d1 : 8'sd0;
  31  
  32      dot_acc u_acc (
  33          .clk(clk), .rst_n(rst_n),
  34          .in_valid(g_valid), .in_last(g_last),
  35          .a(a_gated), .b(b_d1),
  36          .out_valid(out_valid), .out_sum(out_sum));
  37  
  38      // 
... [494 chars omitted]
```

**[step 1] tool `read_file`** `{'path': 'rtl/score_gate.v'}`

```
rtl/score_gate.v (RTL, editable; lines 1-33 of 33)
   1  // Threshold gate for attention scores.
   2  // rev B: input register added for timing closure -> total latency is 2 cycles.
   3  module score_gate (
   4      input                clk,
   5      input                rst_n,
   6      input                in_valid,
   7      input                in_last,
   8      input  signed [7:0]  score,
   9      input  signed [7:0]  thr,
  10      output reg           g_valid,
  11      output reg           g_last,
  12      output reg           g_keep
  13  );
  14      reg              v1, l1;
  15      reg signed [7:0] s1, t1;
  16  
  17      always @(posedge clk or negedge rst_n) begin
  18          if (!rst_n) begin
  19              v1 <= 1'b0; l1 <= 1'b0; s1 <= 0; t1 <= 0;
  20              g_valid <= 1'b0; g_last <= 1'b0; g_keep <= 1'b0;
  21          end else begin
  22              // stage 1: register inputs
  23              v1 <= in_valid;
  24              l1 <= in_last;
  25              s1 <= score;
  26              t1 <= thr;
  27              // stage 2: compare
  28              g_valid <= v1;
  29              g_last  <= l1;
  30              g_keep  <= (s1 >= t1);
  31          end
  32      end
  33  endmodule
```

**[step 1] tool `read_file`** `{'path': 'rtl/dot_acc.v'}`

```
rtl/dot_acc.v (RTL, editable; lines 1-31 of 31)
   1  // Signed multiply-accumulate with end-of-vector flush.
   2  module dot_acc (
   3      input                    clk,
   4      input                    rst_n,
   5      input                    in_valid,
   6      input                    in_last,
   7      input      signed [7:0]  a,
   8      input      signed [7:0]  b,
   9      output reg               out_valid,
  10      output reg signed [23:0] out_sum
  11  );
  12      reg  signed [23:0] acc;
  13      wire signed [15:0] prod = a * b;
  14      wire signed [23:0] sum  = acc + prod;
  15  
  16      always @(posedge clk or negedge rst_n) begin
  17          if (!rst_n) begin
  18              acc <= 0; out_valid <= 1'b0; out_sum <= 0;
  19          end else begin
  20              out_valid <= 1'b0;
  21              if (in_valid) begin
  22                  if (in_last) begin
  23                      out_sum   <= sum;
  24                      out_valid <= 1'b1;
  25                      acc       <= 0;
  26                  end else
  27                      acc <= sum;
  28              end
  29          end
  30      end
  31  endmodule
```

**[step 2] LLM:** Operand delay is 1 cycle but gate latency is 2. Add a second delay stage.

**[step 2] tool `edit_file`** `{'path': 'rtl/sparse_dot_top.v', 'old_text': '    reg signed [7:0] a_d1, b_d1;\n    always @(posedge clk) begin\n        a_d1 <= a;\n        b_d1 <= b;\n    end', 'new_text': '    reg signed [7:0] a_q, b_q, a_d1, b_d1;\n    always @(posedge clk) begin\n        a_q  <= a;\n        b_q  <= b;\n        a_d1 <= a_q;\n        b_d1 <= b_q;\n    end'}`

```
edited rtl/sparse_dot_top.v (5 line(s) -> 7 line(s))
```

**[step 2] tool `run_simulation`** `{}`

```
VERDICT: PASS  (wall 0.05s)
--- simulation output ---
TEST PASSED (50 vectors checked)
tb/tb_sparse_dot_top.v:98: $finish called at 6630000 (1ps)
```

**[step 3] tool `finish`** `{'status': 'fixed', 'symptom': 'out_sum wrong for many vectors; out_nnz apparently fine.', 'root_cause': 'score_gate latency became 2 cycles (rev B) but the a/b operand delay line in sparse_dot_top was still 1 stage, so g_keep and g_valid were applied to operands one cycle too late (misaligned). Found by reading the code, not by waveform.', 'fix_summary': "Added a second register stage for a and b so the operands match the gate's 2-cycle latency. Simulation passes with 50 vectors checked.", 'bug_class': 'pipeline-alignment', 'lesson': "When a submodule's latency changes, re-check every parallel side-path (delay lines for data) that must stay aligned with its outputs.", 'confidence': 'high'}`

```
session closed; the harness will now verify the result independently.
```
