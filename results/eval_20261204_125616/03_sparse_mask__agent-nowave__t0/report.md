# Debug report: 03_sparse_mask

- Mode: `agent-nowave`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **fixed**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 3  |  simulations: 2  |  waveform probes: 0  |  edits: 1
- Tokens: 9654 in / 662 out  |  cost: $0.0259 (estimate from list prices)  |  wall time: 8.1s
- Stop reason: finish

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Symptom

out_keep and row_nnz were wrong for negative scores. Negative scores were kept even when the threshold was positive.

## Root cause

in_score was declared unsigned while threshold was signed. The expression (in_score >= threshold) is therefore evaluated as an unsigned comparison. Negative scores such as -47 became large positive values and compared as >= 1. I did not inspect waveforms, because the log and the source were enough to see it.

## Fix

Declared in_score as `signed [W-1:0]`. The comparison is now signed, and the testbench passes all 832 checks.

## Bug class

signedness

## Lesson

In Verilog, one unsigned operand makes the whole comparison unsigned. Check that every operand of a signed comparison is declared signed, including module ports.

## Confidence

high

## Patch

```diff
--- a/rtl/sparse_mask.v
+++ b/rtl/sparse_mask.v
@@ -9,7 +9,7 @@
     input                    rst_n,
     input                    in_valid,
     input                    in_last,
-    input  [W-1:0]           in_score,
+    input  signed [W-1:0]    in_score,
     input  signed [W-1:0]    threshold,
     output reg               out_valid,
     output reg               out_keep,
```

## Trace

### Initial simulation

```
VERDICT: FAIL  (wall 0.04s)
--- simulation output ---
[FAIL] t=775000 out_keep: got 1, expected 0 (idx=2 score=-47 threshold=1)
[FAIL] t=785000 out_keep: got 1, expected 0 (idx=3 score=-26 threshold=1)
[FAIL] t=795000 out_keep: got 1, expected 0 (idx=4 score=-43 threshold=1)
[FAIL] t=815000 out_keep: got 1, expected 0 (idx=6 score=-33 threshold=1)
[FAIL] t=815000 row_nnz: got 7, expected 3
[FAIL] t=835000 out_keep: got 1, expected 0 (idx=0 score=-79 threshold=18)
[FAIL] t=845000 out_keep: got 1, expected 0 (idx=1 score=-106 threshold=18)
[FAIL] t=855000 out_keep: got 1, expected 0 (idx=2 score=-11 threshold=18)
TEST FAILED (349 errors in 832 checks)
tb/tb_sparse_mask.v:104: $finish called at 8350000 (1ps)
```

**[step 1] tool `read_file`** `{'path': 'rtl/sparse_mask.v'}`

```
rtl/sparse_mask.v (RTL, editable; lines 1-55 of 55)
   1  // Element-level dynamic sparsification of one attention row.
   2  // Keeps score[i] when score[i] >= threshold (signed fixed-point, Q4.4),
   3  // and reports the number of kept elements at the end of the row.
   4  module sparse_mask #(
   5      parameter W  = 8,
   6      parameter IW = 6
   7  ) (
   8      input                    clk,
   9      input                    rst_n,
  10      input                    in_valid,
  11      input                    in_last,
  12      input  [W-1:0]           in_score,
  13      input  signed [W-1:0]    threshold,
  14      output reg               out_valid,
  15      output reg               out_keep,
  16      output reg signed [W-1:0] out_score,
  17      output reg [IW-1:0]      out_idx,
  18      output reg               row_done,
  19      output reg [IW:0]        row_nnz
  20  );
  21      reg [IW-1:0] idx;
  22      reg [IW:0]   nnz;
  23  
  24      wire keep = (in_score >= threshold);
  25      wire [IW:0] nnz_next = nnz + {{IW{1'b0}}, keep};
  26  
  27      always @(posedge clk or negedge rst_n) begin
  28          if (!rst_n) begin
  29              idx       <= 0;
  30              nnz       <= 0;
  31              out_valid <= 1'b0;
  32              out_keep  <= 1'b0;
  33              out_score <= 0;
  34              out_idx   <= 0;
  35              row_done  <= 1'b0;
  36              row_nnz   <= 0;
  37          end else begin
  38              out_
... [623 chars omitted]
```

**[step 2] LLM:** in_score is unsigned, so the comparison is unsigned. I'll make it signed.

**[step 2] tool `edit_file`** `{'path': 'rtl/sparse_mask.v', 'old_text': '    input  [W-1:0]           in_score,', 'new_text': '    input  signed [W-1:0]    in_score,'}`

```
edited rtl/sparse_mask.v (1 line(s) -> 1 line(s))
```

**[step 2] tool `run_simulation`** `{}`

```
VERDICT: PASS  (wall 0.04s)
--- simulation output ---
TEST PASSED (832 checks)
tb/tb_sparse_mask.v:104: $finish called at 8350000 (1ps)
```

**[step 3] tool `finish`** `{'status': 'fixed', 'symptom': 'out_keep and row_nnz were wrong for negative scores. Negative scores were kept even when the threshold was positive.', 'root_cause': 'in_score was declared unsigned while threshold was signed. The expression (in_score >= threshold) is therefore evaluated as an unsigned comparison. Negative scores such as -47 became large positive values and compared as >= 1. I did not inspect waveforms, because the log and the source were enough t\n... [9 chars omitted]', 'fix_summary': 'Declared in_score as `signed [W-1:0]`. The comparison is now signed, and the testbench passes all 832 checks.', 'bug_class': 'signedness', 'lesson': 'In Verilog, one unsigned operand makes the whole comparison unsigned. Check that every operand of a signed comparison is declared signed, including module ports.', 'confidence': 'high'}`

```
session closed; the harness will now verify the result independently.
```
