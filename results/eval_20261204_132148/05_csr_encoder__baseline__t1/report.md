# Debug report: 05_csr_encoder

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **submitted**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 1
- Tokens: 3713 in / 341 out  |  cost: $0.0108 (estimate from list prices)  |  wall time: 9.0s
- Stop reason: patch_applied

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Root cause

row_ptr captured nnz_total, which excludes the current element; when the last element of a row is non-zero it was missed. Should use nnz_next.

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
VERDICT: FAIL  (wall 0.86s)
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

**[step 1] LLM:** The bug is in `row_ptr`. At `in_last`, the RTL loads `nnz_total`, which doesn't include the current element. If the last element of the row is non-zero, the count is one too low.

The failures match this. Each one reports a `row_ptr` that is exactly 1 less than expected, and it happens only on rows whose last element is non-zero.

The design intent says `row_ptr` is the count up to and including this row. The fix is to load `nnz_next` instead of `nnz_total`.

**[step 1] tool `edit_file`** `{'path': 'rtl/csr_encoder.v', 'old_text': 'row_ptr <= nnz_total;', 'new_text': 'row_ptr <= nnz_next;'}`

```
edited rtl/csr_encoder.v (1 line(s) -> 1 line(s))
```
