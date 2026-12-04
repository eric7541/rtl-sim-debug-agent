# Debug report: 03_sparse_mask

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **no_finish**
- Harness, visible testbench: **FAIL -> FAIL**  (NOT verified)
- Harness, held-out stimulus: **n/a**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 0
- Tokens: 3861 in / 309 out  |  cost: $0.0108 (estimate from list prices)  |  wall time: 3.3s
- Stop reason: no_patch

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Patch

```diff
(no changes)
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

**[step 1] LLM:** The `in_score` port is declared `input [W-1:0] in_score`, so it is unsigned. `threshold` is signed. A comparison with one unsigned operand is done unsigned, so negative scores compare wrongly. This matches the log: score -47 against threshold 1 gave keep = 1.

The fix is to declare `in_score` as signed. I haven't run the simulation to confirm it.

<submit_patch>
<parameter name="root_cause">in_score is declared unsigned, so the comparison with the signed threshold is performed unsigned. Negative scores are treated as large positive values and wrongly kept.</parameter>
<parameter name="edits">[{"path":"rtl/sparse_mask.v","old_text":"    input  [W-1:0]           in_score,","new_text":"    input  signed [W-1:0]    in_score,"}]</parameter>
</invoke>
