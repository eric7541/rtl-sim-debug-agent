# Debug report: 01_sync_fifo

- Mode: `agent-nowave`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **fixed**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 3  |  simulations: 2  |  waveform probes: 0  |  edits: 1
- Tokens: 9575 in / 784 out  |  cost: $0.0270 (estimate from list prices)  |  wall time: 7.8s
- Stop reason: finish

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Symptom

The full flag stayed high while the model occupancy was below DEPTH. rd_data was also wrong later in the run (324 errors in 404 checks).

## Root cause

The count update was `if (do_wr) count+1; else if (do_rd) count-1`. When a read and a write were accepted in the same cycle, count incremented instead of staying the same. The count drifted upward, so full asserted early, writes were dropped, and the data diverged. I found this by reading the RTL and did not probe the waveform.

## Fix

The count now increments only when do_wr && !do_rd. It decrements only when do_rd && !do_wr. It is unchanged when both are accepted. The simulation passes with all 404 checks.

## Bug class

counter-update

## Lesson

In an occupancy counter, handle the simultaneous push and pop case explicitly. An if/else-if priority chain silently miscounts when both happen in one cycle.

## Confidence

high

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

**[step 1] tool `read_file`** `{'path': 'rtl/sync_fifo.v'}`

```
rtl/sync_fifo.v (RTL, editable; lines 1-52 of 52)
   1  // Synchronous FIFO with registered read data.
   2  module sync_fifo #(
   3      parameter WIDTH = 8,
   4      parameter DEPTH = 8,
   5      parameter AW    = 3
   6  ) (
   7      input                  clk,
   8      input                  rst_n,
   9      input                  wr_en,
  10      input      [WIDTH-1:0] wr_data,
  11      output                 full,
  12      input                  rd_en,
  13      output reg [WIDTH-1:0] rd_data,
  14      output reg             rd_valid,
  15      output                 empty
  16  );
  17      reg [WIDTH-1:0] mem [0:DEPTH-1];
  18      reg [AW-1:0]    wr_ptr, rd_ptr;
  19      reg [AW:0]      count;
  20  
  21      wire do_wr = wr_en && !full;
  22      wire do_rd = rd_en && !empty;
  23  
  24      assign full  = (count == DEPTH);
  25      assign empty = (count == 0);
  26  
  27      always @(posedge clk or negedge rst_n) begin
  28          if (!rst_n) begin
  29              wr_ptr   <= 0;
  30              rd_ptr   <= 0;
  31              count    <= 0;
  32              rd_valid <= 1'b0;
  33              rd_data  <= 0;
  34          end else begin
  35              if (do_wr) begin
  36                  mem[wr_ptr] <= wr_data;
  37                  wr_ptr      <= wr_ptr + 1'b1;
  38              end
  39              if (do_rd) begin
  40                  rd_data <= mem[rd_ptr];
  41                  rd_ptr  <= rd_ptr + 1'b1;
  42              end
  43   
... [277 chars omitted]
```

**[step 2] LLM:** Simultaneous read and write case is wrong: count decrements nothing when both occur... actually it increments. Fix it.

**[step 2] tool `edit_file`** `{'path': 'rtl/sync_fifo.v', 'old_text': "            if (do_wr)\n                count <= count + 1'b1;\n            else if (do_rd)\n                count <= count - 1'b1;", 'new_text': "            if (do_wr && !do_rd)\n                count <= count + 1'b1;\n            else if (do_rd && !do_wr)\n                count <= count - 1'b1;"}`

```
edited rtl/sync_fifo.v (4 line(s) -> 4 line(s))
```

**[step 2] tool `run_simulation`** `{}`

```
VERDICT: PASS  (wall 0.05s)
--- simulation output ---
TEST PASSED (404 checks)
tb/tb_sync_fifo.v:80: $finish called at 4070000 (1ps)
```

**[step 3] tool `finish`** `{'status': 'fixed', 'symptom': 'The full flag stayed high while the model occupancy was below DEPTH. rd_data was also wrong later in the run (324 errors in 404 checks).', 'root_cause': 'The count update was `if (do_wr) count+1; else if (do_rd) count-1`. When a read and a write were accepted in the same cycle, count incremented instead of staying the same. The count drifted upward, so full asserted early, writes were dropped, and the data diverged. I found this by reading the RTL an\n... [29 chars omitted]', 'fix_summary': 'The count now increments only when do_wr && !do_rd. It decrements only when do_rd && !do_wr. It is unchanged when both are accepted. The simulation passes with all 404 checks.', 'bug_class': 'counter-update', 'lesson': 'In an occupancy counter, handle the simultaneous push and pop case explicitly. An if/else-if priority chain silently miscounts when both happen in one cycle.', 'confidence': 'high'}`

```
session closed; the harness will now verify the result independently.
```
