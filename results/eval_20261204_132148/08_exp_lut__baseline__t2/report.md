# Debug report: 08_exp_lut

- Mode: `baseline`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **submitted**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 1  |  simulations: 0  |  waveform probes: 0  |  edits: 3
- Tokens: 3984 in / 1281 out  |  cost: $0.0208 (estimate from list prices)  |  wall time: 13.3s
- Stop reason: patch_applied

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Root cause

Three entries in exp_lut.mem are wrong. Index 21 holds 0x86 but should be 0x84. Index 70 holds 0x1c but should be 0x1d. Index 112 holds 0x09 but should be 0x08. The first two cause the logged failures. The third is a non-monotonic entry that the sampled indices did not hit.

## Patch

```diff
--- a/rtl/exp_lut.mem
+++ b/rtl/exp_lut.mem
@@ -20,7 +20,7 @@
 91 // 018
 8d // 019
 88 // 020
-86 // 021
+84 // 021
 80 // 022
 7c // 023
 78 // 024
@@ -69,7 +69,7 @@
 1f // 067
 1e // 068
 1e // 069
-1c // 070
+1d // 070
 1c // 071
 1b // 072
 1a // 073
@@ -111,7 +111,7 @@
 08 // 109
 08 // 110
 08 // 111
-09 // 112
+08 // 112
 07 // 113
 07 // 114
 07 // 115
```

## Trace

### Initial simulation

```
VERDICT: FAIL  (wall 0.03s)
--- simulation output ---
[FAIL] t=635000 sample 47: e got 28, expected 29
[FAIL] t=875000 sample 68: e got 28, expected 29
[FAIL] t=1455000 sample 114: e got 28, expected 29
[FAIL] t=1865000 sample 150: e got 134, expected 132
[FAIL] t=2115000 sample 171: e got 134, expected 132
[FAIL] t=2665000 sample 218: e got 134, expected 132
TEST FAILED (6 errors in 254 samples)
tb/tb_softmax_exp.v:60: $finish called at 3070000 (1ps)
```

**[step 1] tool `edit_file`** `{'path': 'rtl/exp_lut.mem', 'old_text': '86 // 021', 'new_text': '84 // 021'}`

```
edited rtl/exp_lut.mem (1 line(s) -> 1 line(s))
```

**[step 1] tool `edit_file`** `{'path': 'rtl/exp_lut.mem', 'old_text': '1c // 070', 'new_text': '1d // 070'}`

```
edited rtl/exp_lut.mem (1 line(s) -> 1 line(s))
```

**[step 1] tool `edit_file`** `{'path': 'rtl/exp_lut.mem', 'old_text': '09 // 112', 'new_text': '08 // 112'}`

```
edited rtl/exp_lut.mem (1 line(s) -> 1 line(s))
```
