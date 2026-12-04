# Debug report: 08_exp_lut

- Mode: `agent`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **fixed**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 4  |  simulations: 2  |  waveform probes: 0  |  edits: 3
- Tokens: 22400 in / 1457 out  |  cost: $0.0594 (estimate from list prices)  |  wall time: 15.2s
- Stop reason: finish

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Symptom

Three distinct output values were wrong in 6 of 254 samples: e was 28 instead of 29 and 134 instead of 132.

## Root cause

The RTL only does lut[d], so the fault was in the data file. Three entries in exp_lut.mem disagreed with round(255*exp(-i/32)). Entry 21 was 0x86 and should be 0x84 (132), which accounts for "got 134, expected 132". Entry 70 was 0x1c and should be 0x1d (29), which accounts for "got 28, expected 29". Entry 112 was 0x09 and should be 0x08. The testbench did not flag entry 112, but it is out of order with its neighbours and does not match the formula. I found these by recomputing the formula by hand for the failing indices and scanning the table for non-monotonic values. I did not recompute every entry.

## Fix

Corrected entries 21 (0x84), 70 (0x1d) and 112 (0x08) in rtl/exp_lut.mem. The simulation now passes with all 254 samples checked.

## Bug class

bad-lut-data

## Lesson

When an RTL block is just a ROM lookup, check the data file first. Recompute the failing entries from the formula, and scan the table for non-monotonic values, because they can reveal bad entries the testbench never reads.

## Confidence

high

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
VERDICT: FAIL  (wall 0.04s)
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

**[step 1] tool `read_file`** `{'path': 'rtl/softmax_exp.v'}`

```
rtl/softmax_exp.v (RTL, editable; lines 1-24 of 24)
   1  // Exponential stage of the hardware softmax: e = round(255 * exp(-d / 32)),
   2  // where d = (row maximum) - (score) >= 0. Implemented as a 256-entry ROM.
   3  module softmax_exp (
   4      input            clk,
   5      input            rst_n,
   6      input            in_valid,
   7      input      [7:0] d,
   8      output reg       out_valid,
   9      output reg [7:0] e
  10  );
  11      reg [7:0] lut [0:255];
  12      initial $readmemh("rtl/exp_lut.mem", lut);
  13  
  14      always @(posedge clk or negedge rst_n) begin
  15          if (!rst_n) begin
  16              out_valid <= 1'b0;
  17              e         <= 8'd0;
  18          end else begin
  19              out_valid <= in_valid;
  20              if (in_valid)
  21                  e <= lut[d];
  22          end
  23      end
  24  endmodule
```

**[step 1] tool `read_file`** `{'path': 'rtl/exp_lut.mem'}`

```
rtl/exp_lut.mem (design data, editable; lines 1-257 of 257)
   1  // e[i] = round(255 * exp(-i / 32)); one entry per line, index in the comment
   2  ff // 000
   3  f7 // 001
   4  f0 // 002
   5  e8 // 003
   6  e1 // 004
   7  da // 005
   8  d3 // 006
   9  cd // 007
  10  c7 // 008
  11  c0 // 009
  12  bb // 010
  13  b5 // 011
  14  af // 012
  15  aa // 013
  16  a5 // 014
  17  a0 // 015
  18  9b // 016
  19  96 // 017
  20  91 // 018
  21  8d // 019
  22  88 // 020
  23  86 // 021
  24  80 // 022
  25  7c // 023
  26  78 // 024
  27  75 // 025
  28  71 // 026
  29  6e // 027
  30  6a // 028
  31  67 // 029
  32  64 // 030
  33  61 // 031
  34  5e // 032
  35  5b // 033
  36  58 // 034
  37  55 // 035
  38  53 // 036
  39  50 // 037
  40  4e // 038
  41  4b // 039
  42  49 // 040
  43  47 // 041
  44  45 // 042
  45  43 // 043
  46  40 // 044
  47  3e // 045
  48  3d // 046
  49  3b // 047
  50  39 // 048
  51  37 // 049
  52  35 // 050
  53  34 // 051
  54  32 // 052
  55  31 // 053
  56  2f // 054
  57  2e // 055
  58  2c // 056
  59  2b // 057
  60  2a // 058
  61  28 // 059
  62  27 // 060
  63  26 // 061
  64  25 // 062
  65  24 // 063
  66  23 // 064
  67  21 // 065
  68  20 // 066
  69  1f // 067
  70  1e // 068
  71  1e // 069
  72  1c // 070
  73  1c // 071
  74  1b // 072
  75  1a // 073
  76  19 // 074
  77  18 // 075
  78  18 // 076
  79  17 // 077
  80  16 // 078
  81  16 // 079
  82  15 // 080
  83  14 // 081
  84  14 // 082
  85  13 // 083
  86  12 // 
... [2739 chars omitted]
```

**[step 2] tool `edit_file`** `{'path': 'rtl/exp_lut.mem', 'old_text': '86 // 021', 'new_text': '84 // 021'}`

```
edited rtl/exp_lut.mem (1 line(s) -> 1 line(s))
```

**[step 2] tool `edit_file`** `{'path': 'rtl/exp_lut.mem', 'old_text': '1c // 070', 'new_text': '1d // 070'}`

```
edited rtl/exp_lut.mem (1 line(s) -> 1 line(s))
```

**[step 2] tool `edit_file`** `{'path': 'rtl/exp_lut.mem', 'old_text': '09 // 112', 'new_text': '08 // 112'}`

```
edited rtl/exp_lut.mem (1 line(s) -> 1 line(s))
```

**[step 3] tool `run_simulation`** `{}`

```
VERDICT: PASS  (wall 0.04s)
--- simulation output ---
TEST PASSED (254 samples checked)
tb/tb_softmax_exp.v:60: $finish called at 3070000 (1ps)
```

**[step 4] tool `finish`** `{'status': 'fixed', 'symptom': 'Three distinct output values were wrong in 6 of 254 samples: e was 28 instead of 29 and 134 instead of 132.', 'root_cause': 'The RTL only does lut[d], so the fault was in the data file. Three entries in exp_lut.mem disagreed with round(255*exp(-i/32)). Entry 21 was 0x86 and should be 0x84 (132), which accounts for "got 134, expected 132". Entry 70 was 0x1c and should be 0x1d (29), which accounts for "got 28, expected 29".\n... [307 chars omitted]', 'fix_summary': 'Corrected entries 21 (0x84), 70 (0x1d) and 112 (0x08) in rtl/exp_lut.mem. The simulation now passes with all 254 samples checked.', 'bug_class': 'bad-lut-data', 'lesson': 'When an RTL block is just a ROM lookup, check the data file first. Recompute the failing entries from the formula, and scan the table for non-monotonic values, because they can reveal bad entries the testbench never reads.', 'confidence': 'high'}`

```
session closed; the harness will now verify the result independently.
```
