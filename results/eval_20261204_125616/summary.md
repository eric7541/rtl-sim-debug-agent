# Benchmark summary

Model: `claude-sonnet-5-5`, trials per case: 1. 'visible' = the testbench the LLM saw; 'held-out' = same testbench, unseen seeds, 10x longer.

| mode | runs | visible pass | held-out pass | LLM turns | sim runs | probes | tokens in/out | wall s | cost $ |
|---|---|---|---|---|---|---|---|---|---|
| agent | 6 | 6/6 | 6/6 | 3.0 | 2.0 | 0.0 | 11441/726 | 7.76 | 0.1809 |
| agent-nowave | 6 | 6/6 | 6/6 | 3.0 | 2.0 | 0.0 | 9783/760 | 8.7 | 0.163 |
| baseline | 6 | 6/6 | 6/6 | 1.0 | 0.0 | 0.0 | 3543/439 | 4.2 | 0.0688 |

## Per case

| case | mode | trial | visible | held-out | turns | sims | probes | stop | wall s |
|---|---|---|---|---|---|---|---|---|---|
| 01_sync_fifo | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 7 |
| 01_sync_fifo | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 7 |
| 01_sync_fifo | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 4 |
| 02_skid_buffer | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 9 |
| 02_skid_buffer | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 10 |
| 02_skid_buffer | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 4 |
| 03_sparse_mask | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 6 |
| 03_sparse_mask | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 03_sparse_mask | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 3 |
| 04_fxp_mac | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 04_fxp_mac | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 9 |
| 04_fxp_mac | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 4 |
| 05_csr_encoder | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 7 |
| 05_csr_encoder | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 9 |
| 05_csr_encoder | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 4 |
| 06_sparse_dot_top | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 10 |
| 06_sparse_dot_top | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 9 |
| 06_sparse_dot_top | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 5 |
