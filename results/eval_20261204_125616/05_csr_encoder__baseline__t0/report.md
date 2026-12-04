# Debug report: 05_csr_encoder

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **submitted**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 1
- Tokens: 3709 in / 374 out  |  cost: $0.0112 (estimate from list prices)  |  wall time: 4.1s
- Stop reason: patch_applied

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Root cause

row_ptr captured nnz_total (count before the current element) instead of nnz_next, so a non-zero last element of a row was not counted.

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
VERDICT: FAIL  (wall 0.04s)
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

**[step 1] LLM:** The bug is in how `row_ptr` is captured. It uses `nnz_total`, which is the count before the current element. When the last element of a row is non-zero, that element is left out of the count. The spec wants the count up to and including the row, so the fix is to use `nnz_next`.

This matches the log: the failures are all off by one (got 17, expected 18, and so on). They would only show up when the last element of the row is non-zero.

Nothing else needs to change. `nnz_total` still updates to `nnz_next`. `nz_data` and `nz_col` are only used when `nz_valid` is set, so they are fine.

**[step 1] tool `edit_file`** `{'path': 'rtl/csr_encoder.v', 'old_text': 'row_ptr <= nnz_total;', 'new_text': 'row_ptr <= nnz_next;'}`

```
edited rtl/csr_encoder.v (1 line(s) -> 1 line(s))
```
