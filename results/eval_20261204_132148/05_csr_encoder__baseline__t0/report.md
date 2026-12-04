# Debug report: 05_csr_encoder

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **submitted**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 1
- Tokens: 3713 in / 337 out  |  cost: $0.0108 (estimate from list prices)  |  wall time: 10.2s
- Stop reason: patch_applied

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Root cause

row_ptr was loaded with nnz_total (count before the current element), omitting the last element of the row if it is non-zero; should use nnz_next.

## Patch

```diff
--- a/rtl/csr_encoder.v
+++ b/rtl/csr_encoder.v
@@ -45,7 +45,7 @@
                 nnz_total <= nnz_next;
                 col       <= in_last ? {CW{1'b0}} : col + 1'b1;
                 if (in_last)
-                    row_ptr <= nnz_total;
+                    row_ptr <= nnz_next;
             end
         end
     end
```

## Trace

### Initial simulation

```
VERDICT: FAIL  (wall 0.73s)
--- simulation output ---
[FAIL] t=685000 row 4 row_ptr: got 17, expected 18
[FAIL] t=1025000 row 3 row_ptr: got 8, expected 9
[FAIL] t=1115000 row 4 row_ptr: got 10, expected 11
[FAIL] t=1505000 row 6 row_ptr: got 17, expected 18
[FAIL] t=1685000 row 0 row_ptr: got 2, expected 3
[FAIL] t=1795000 row 1 row_ptr: got 6, expected 7
[FAIL] t=1855000 row 2 row_ptr: got 9, expected 10
[FAIL] t=1945000 row 0 row_ptr: got 0, expected 1
TEST FAILED (28 errors in 851 checks)
tb/tb_csr_encoder.v:105: $finish called at 8540000 (1ps)
```

**[step 1] LLM:** The bug is in `row_ptr`. It is loaded with `nnz_total`, which doesn't include the last element of the row. It should be loaded with `nnz_next`.

This explains the log. When the last element of a row is non-zero, `row_ptr` comes out one too low. When the last element is zero, `nnz_next` equals `nnz_total`, so the value is correct.

The fix is to change `row_ptr <= nnz_total` to `row_ptr <= nnz_next`.

**[step 1] tool `edit_file`** `{'path': 'rtl/csr_encoder.v', 'old_text': 'row_ptr <= nnz_total;', 'new_text': 'row_ptr <= nnz_next;'}`

```
edited rtl/csr_encoder.v (1 line(s) -> 1 line(s))
```
