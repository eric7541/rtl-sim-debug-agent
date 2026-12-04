# Debug report: 01_sync_fifo

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **submitted**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 1
- Tokens: 3223 in / 410 out  |  cost: $0.0105 (estimate from list prices)  |  wall time: 3.7s
- Stop reason: patch_applied

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Root cause

count increments on do_wr even when a simultaneous do_rd occurs; occupancy should remain unchanged, so count drifts upward and full asserts early.

## Patch

```diff
--- a/rtl/sync_fifo.v
+++ b/rtl/sync_fifo.v
@@ -43,9 +43,9 @@
             rd_valid <= do_rd;
 
             // occupancy tracking
-            if (do_wr)
+            if (do_wr && !do_rd)
                 count <= count + 1'b1;
-            else if (do_rd)
+            else if (do_rd && !do_wr)
                 count <= count - 1'b1;
         end
     end
```

## Trace

### Initial simulation

```
VERDICT: FAIL  (wall 0.05s)
--- simulation output ---
[FAIL] t=165000 full flag: got 1, expected 0 (model occupancy=5)
[FAIL] t=175000 full flag: got 1, expected 0 (model occupancy=6)
[FAIL] t=185000 full flag: got 1, expected 0 (model occupancy=7)
[FAIL] t=325000 full flag: got 1, expected 0 (model occupancy=7)
[FAIL] t=345000 full flag: got 1, expected 0 (model occupancy=7)
[FAIL] t=405000 full flag: got 1, expected 0 (model occupancy=7)
[FAIL] t=405000 rd_data: got 171, expected 156 (model occupancy=7)
[FAIL] t=415000 rd_data: got 60, expected 40 (model occupancy=7)
TEST FAILED (324 errors in 404 checks)
tb/tb_sync_fifo.v:80: $finish called at 4070000 (1ps)
```

**[step 1] LLM:** The bug is in the occupancy counter. When a read and a write are both accepted in the same cycle, the code takes the `if (do_wr)` branch and increments `count`. The read is ignored, so `count` drifts upward. That makes `full` assert too early, and the early `full` then drops writes, which corrupts the data.

The fix is to handle the simultaneous case explicitly. When `do_wr` and `do_rd` are both true, `count` stays the same.

**[step 1] tool `edit_file`** `{'path': 'rtl/sync_fifo.v', 'old_text': "            if (do_wr)\n                count <= count + 1'b1;\n            else if (do_rd)\n                count <= count - 1'b1;", 'new_text': "            if (do_wr && !do_rd)\n                count <= count + 1'b1;\n            else if (do_rd && !do_wr)\n                count <= count - 1'b1;"}`

```
edited rtl/sync_fifo.v (4 line(s) -> 4 line(s))
```
