# Debug report: 03_sparse_mask

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **submitted**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 1
- Tokens: 3861 in / 289 out  |  cost: $0.0106 (estimate from list prices)  |  wall time: 3.1s
- Stop reason: patch_applied

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Root cause

in_score is declared unsigned, so the comparison with threshold is evaluated as unsigned; negative scores are wrongly kept. Declare in_score signed.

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

**[step 1] LLM:** The `in_score` port is declared `input [W-1:0] in_score`, so it is unsigned. The compare `in_score >= threshold` is therefore unsigned, because one operand is unsigned. That is why negative scores are kept when they shouldn't be. The fix is to declare `in_score` as signed.

**[step 1] tool `edit_file`** `{'path': 'rtl/sparse_mask.v', 'old_text': '    input  [W-1:0]           in_score,', 'new_text': '    input  signed [W-1:0]    in_score,'}`

```
edited rtl/sparse_mask.v (1 line(s) -> 1 line(s))
```
