# Debug report: 05_csr_encoder

- Mode: `agent`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **fixed**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 3  |  simulations: 2  |  waveform probes: 0  |  edits: 1
- Tokens: 11583 in / 680 out  |  cost: $0.0300 (estimate from list prices)  |  wall time: 8.6s
- Stop reason: finish

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Symptom

row_ptr was one too low on some rows (e.g. got 17, expected 18). The error showed up only when the last element of the row was non-zero.

## Root cause

At in_last, row_ptr was loaded from the registered nnz_total. That value does not include the current element, which may itself be a non-zero. The spec says row_ptr counts non-zeros up to and including the row. I didn't probe the waveform. The RTL and the failure pattern were enough to show the cause.

## Fix

Changed `row_ptr <= nnz_total` to `row_ptr <= nnz_next`. nnz_next already includes the current element. The simulation passes with all 851 checks.

## Bug class

off-by-one

## Lesson

When a value is captured on the same cycle as the last element of a group, use the next-state value that includes that element. The registered running total is one element behind.

## Confidence

high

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

## Bug journal

- Retrieved at start: none
- Stored after verification: J001

## Trace

### Initial simulation

```
VERDICT: FAIL  (wall 0.05s)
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

**[step 1] tool `read_file`** `{'path': 'rtl/csr_encoder.v'}`

```
rtl/csr_encoder.v (RTL, editable; lines 1-52 of 52)
   1  // Dense-row to CSR stream encoder.
   2  // Emits (value, column) for every non-zero element and, at the end of each row,
   3  // the CSR row pointer (cumulative number of non-zeros up to and including that row).
   4  module csr_encoder #(
   5      parameter DW = 8,
   6      parameter CW = 6,
   7      parameter PW = 12
   8  ) (
   9      input               clk,
  10      input               rst_n,
  11      input               clear,      // start a new matrix (row pointer restarts at 0)
  12      input               in_valid,
  13      input               in_last,    // last element of the current row
  14      input      [DW-1:0] in_data,
  15      output reg          nz_valid,
  16      output reg [DW-1:0] nz_data,
  17      output reg [CW-1:0] nz_col,
  18      output reg          row_valid,
  19      output reg [PW-1:0] row_ptr
  20  );
  21      reg [CW-1:0] col;
  22      reg [PW-1:0] nnz_total;
  23  
  24      wire          is_nz    = in_valid && (in_data != 0);
  25      wire [PW-1:0] nnz_next = nnz_total + {{(PW-1){1'b0}}, is_nz};
  26  
  27      always @(posedge clk or negedge rst_n) begin
  28          if (!rst_n) begin
  29              col       <= 0;
  30              nnz_total <= 0;
  31              nz_valid  <= 1'b0;
  32              nz_data   <= 0;
  33              nz_col    <= 0;
  34              row_valid <= 1'b0;
  35              row_ptr   <= 0;
  36          end else begin
  37     
... [610 chars omitted]
```

**[step 2] LLM:** row_ptr should use nnz_next, so it includes the current element when that element is the last one in the row.

**[step 2] tool `edit_file`** `{'path': 'rtl/csr_encoder.v', 'old_text': 'row_ptr <= nnz_total;', 'new_text': 'row_ptr <= nnz_next;'}`

```
edited rtl/csr_encoder.v (1 line(s) -> 1 line(s))
```

**[step 2] tool `run_simulation`** `{}`

```
VERDICT: PASS  (wall 0.05s)
--- simulation output ---
TEST PASSED (851 checks)
tb/tb_csr_encoder.v:105: $finish called at 8540000 (1ps)
```

**[step 3] tool `finish`** `{'status': 'fixed', 'symptom': 'row_ptr was one too low on some rows (e.g. got 17, expected 18). The error showed up only when the last element of the row was non-zero.', 'root_cause': "At in_last, row_ptr was loaded from the registered nnz_total. That value does not include the current element, which may itself be a non-zero. The spec says row_ptr counts non-zeros up to and including the row. I didn't probe the waveform. The RTL and the failure pattern were enough to show the caus\n... [2 chars omitted]", 'fix_summary': 'Changed `row_ptr <= nnz_total` to `row_ptr <= nnz_next`. nnz_next already includes the current element. The simulation passes with all 851 checks.', 'bug_class': 'off-by-one', 'lesson': 'When a value is captured on the same cycle as the last element of a group, use the next-state value that includes that element. The registered running total is one element behind.', 'confidence': 'high'}`

```
session closed; the harness will now verify the result independently.
```
