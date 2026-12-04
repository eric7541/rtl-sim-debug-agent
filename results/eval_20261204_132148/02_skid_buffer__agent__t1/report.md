# Debug report: 02_skid_buffer

- Mode: `agent`  |  Model: `claude-sonnet-5-5`
- LLM's own claim: **fixed**
- Harness, visible testbench: **FAIL -> PASS**  (verified fix)
- Harness, held-out stimulus: **3/3 passed**
- LLM turns: 3  |  simulations: 2  |  waveform probes: 0  |  edits: 1
- Tokens: 11209 in / 810 out  |  cost: $0.0305 (estimate from list prices)  |  wall time: 9.3s
- Stop reason: finish

> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above
> come from the simulator. Review the patch before applying it.

## Symptom

Output words were wrong or shifted, and 51 accepted words never appeared. 248 errors in total.

## Root cause

in_ready was `!skid_v || out_ready`. With skid_v=1 and out_ready=1, in_fire was true, but the skid-drain branch ignored in_data, so that word was dropped. This also made in_ready depend combinationally on out_ready, which the design intent forbids. I did not probe the waveform. I found it by reading the RTL, and the fix made the testbench pass.

## Fix

Changed in_ready to `!skid_v`. The skid register is now the only thing that blocks upstream, so a word is never accepted when it cannot be stored. in_ready no longer depends on out_ready.

## Bug class

handshake

## Lesson

If the spec forbids a combinational ready path, check that in_ready is a pure function of registered state. Accepting input on a cycle the datapath can't store it (here, skid full) silently drops data.

## Confidence

high

## Patch

```diff
--- a/rtl/skid_buffer.v
+++ b/rtl/skid_buffer.v
@@ -18,7 +18,7 @@
     reg         main_v, skid_v;
 
     // accept a new word as soon as downstream is draining (better throughput)
-    assign in_ready  = !skid_v || out_ready;
+    assign in_ready  = !skid_v;
     assign out_valid = main_v;
     assign out_data  = main_q;
```

## Trace

### Initial simulation

```
VERDICT: FAIL  (wall 0.04s)
--- simulation output ---
[FAIL] t=115000 out_data: got 0x6e, expected 0x89 (output word #3)
[FAIL] t=145000 out_data: got 0x2c, expected 0x6e (output word #4)
[FAIL] t=165000 out_data: got 0xd1, expected 0x2c (output word #5)
[FAIL] t=195000 out_data: got 0x4a, expected 0xd1 (output word #6)
[FAIL] t=205000 out_data: got 0x97, expected 0x4a (output word #7)
[FAIL] t=255000 out_data: got 0x05, expected 0x17 (output word #8)
[FAIL] t=315000 out_data: got 0xee, expected 0x97 (output word #9)
[FAIL] t=355000 out_data: got 0x67, expected 0x00 (output word #10)
[FAIL] t=4980000 51 accepted word(s) never appeared at the output
TEST FAILED (248 errors, 250 words checked)
tb/tb_skid_buffer.v:97: $finish called at 4980000 (1ps)
```

**[step 1] tool `read_file`** `{'path': 'rtl/skid_buffer.v'}`

```
rtl/skid_buffer.v (RTL, editable; lines 1-54 of 54)
   1  // Valid/ready skid buffer: registers the forward path and breaks the
   2  // combinational ready path between downstream and upstream.
   3  module skid_buffer #(
   4      parameter W = 8
   5  ) (
   6      input          clk,
   7      input          rst_n,
   8      // upstream
   9      input          in_valid,
  10      output         in_ready,
  11      input  [W-1:0] in_data,
  12      // downstream
  13      output         out_valid,
  14      input          out_ready,
  15      output [W-1:0] out_data
  16  );
  17      reg [W-1:0] main_q, skid_q;
  18      reg         main_v, skid_v;
  19  
  20      // accept a new word as soon as downstream is draining (better throughput)
  21      assign in_ready  = !skid_v || out_ready;
  22      assign out_valid = main_v;
  23      assign out_data  = main_q;
  24  
  25      wire in_fire  = in_valid  && in_ready;
  26      wire out_fire = out_valid && out_ready;
  27  
  28      always @(posedge clk or negedge rst_n) begin
  29          if (!rst_n) begin
  30              main_v <= 1'b0;
  31              skid_v <= 1'b0;
  32              main_q <= 0;
  33              skid_q <= 0;
  34          end else if (out_fire || !main_v) begin
  35              // main register is free to load this cycle
  36              if (skid_v) begin
  37                  main_q <= skid_q;
  38                  main_v <= 1'b1;
  39                  skid_v <= 1'b0;
  40              end e
... [499 chars omitted]
```

**[step 2] tool `edit_file`** `{'path': 'rtl/skid_buffer.v', 'old_text': '!skid_v || out_ready;', 'new_text': '!skid_v;'}`

```
edited rtl/skid_buffer.v (1 line(s) -> 1 line(s))
```

**[step 2] tool `run_simulation`** `{}`

```
VERDICT: PASS  (wall 0.04s)
--- simulation output ---
TEST PASSED (301 words checked)
tb/tb_skid_buffer.v:97: $finish called at 5310000 (1ps)
```

**[step 3] tool `finish`** `{'status': 'fixed', 'symptom': 'Output words were wrong or shifted, and 51 accepted words never appeared. 248 errors in total.', 'root_cause': 'in_ready was `!skid_v || out_ready`. With skid_v=1 and out_ready=1, in_fire was true, but the skid-drain branch ignored in_data, so that word was dropped. This also made in_ready depend combinationally on out_ready, which the design intent forbids. I did not probe the waveform. I found it by reading\n... [46 chars omitted]', 'fix_summary': 'Changed in_ready to `!skid_v`. The skid register is now the only thing that blocks upstream, so a word is never accepted when it cannot be stored. in_ready no longer depends on out_ready.', 'bug_class': 'handshake', 'lesson': "If the spec forbids a combinational ready path, check that in_ready is a pure function of registered state. Accepting input on a cycle the datapath can't store it (here, skid full) silently drops data.", 'confidence': 'high'}`

```
session closed; the harness will now verify the result independently.
```
