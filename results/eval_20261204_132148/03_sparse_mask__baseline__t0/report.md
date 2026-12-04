# Debug report: 03_sparse_mask

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **submitted**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 2
- Tokens: 3861 in / 406 out  |  cost: $0.0118 (estimate from list prices)  |  wall time: 3.8s
- Stop reason: patch_applied

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Root cause

in_score is declared unsigned, so the comparison with the signed threshold is done unsigned. Negative scores are wrongly kept. Declaring in_score signed makes the comparison signed.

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
@@ -21,7 +21,7 @@
     reg [IW-1:0] idx;
     reg [IW:0]   nnz;
 
-    wire keep = (in_score >= threshold);
+    wire keep = ($signed(in_score) >= $signed(threshold));
     wire [IW:0] nnz_next = nnz + {{IW{1'b0}}, keep};
 
     always @(posedge clk or negedge rst_n) begin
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

**[step 1] LLM:** The `in_score` port is declared `input [W-1:0] in_score`, so it is unsigned. `threshold` is signed. In `in_score >= threshold`, one operand is unsigned, so Verilog treats the whole comparison as unsigned. A negative score then looks like a large positive value and is wrongly kept.

The fix is to declare `in_score` as signed. I also made the comparison explicit with `$signed`.

**[step 1] tool `edit_file`** `{'path': 'rtl/sparse_mask.v', 'old_text': '    input  [W-1:0]           in_score,', 'new_text': '    input  signed [W-1:0]    in_score,'}`

```
edited rtl/sparse_mask.v (1 line(s) -> 1 line(s))
```

**[step 1] tool `edit_file`** `{'path': 'rtl/sparse_mask.v', 'old_text': 'wire keep = (in_score >= threshold);', 'new_text': 'wire keep = ($signed(in_score) >= $signed(threshold));'}`

```
edited rtl/sparse_mask.v (1 line(s) -> 1 line(s))
```
