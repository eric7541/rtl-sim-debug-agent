# Benchmark summary

Model: `claude-sonnet-5-5`, trials per case: 3. 'visible' = the testbench the LLM saw; 'held-out' = same testbench with unseen seeds (10x longer) or unseen vector sets.

| mode | runs | visible pass | held-out pass | LLM turns | sim runs | probes | tokens in/out | wall s | cost $ |
|---|---|---|---|---|---|---|---|---|---|
| agent | 24 | 24/24 | 24/24 | 3.58 | 2.12 | 0.0 | 16419/992 | 10.93 | 1.0262 |
| agent-nowave | 24 | 24/24 | 24/24 | 3.17 | 2.17 | 0.0 | 13412/1053 | 11.44 | 0.8965 |
| baseline | 24 | 20/24 | 20/24 | 1.0 | 0.0 | 0.0 | 3503/627 | 6.6 | 0.3185 |

## Per case

| case | mode | trial | visible | held-out | turns | sims | probes | stop | wall s |
|---|---|---|---|---|---|---|---|---|---|
| 01_sync_fifo | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 7 |
| 01_sync_fifo | agent | 1 | PASS | PASS | 3 | 2 | 0 | finish | 7 |
| 01_sync_fifo | agent | 2 | PASS | PASS | 3 | 2 | 0 | finish | 7 |
| 01_sync_fifo | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 7 |
| 01_sync_fifo | agent-nowave | 1 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 01_sync_fifo | agent-nowave | 2 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 01_sync_fifo | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 4 |
| 01_sync_fifo | baseline | 1 | PASS | PASS | 1 | 0 | 0 | patch_applied | 4 |
| 01_sync_fifo | baseline | 2 | PASS | PASS | 1 | 0 | 0 | patch_applied | 4 |
| 02_skid_buffer | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 10 |
| 02_skid_buffer | agent | 1 | PASS | PASS | 3 | 2 | 0 | finish | 9 |
| 02_skid_buffer | agent | 2 | PASS | PASS | 3 | 2 | 0 | finish | 9 |
| 02_skid_buffer | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 11 |
| 02_skid_buffer | agent-nowave | 1 | PASS | PASS | 3 | 2 | 0 | finish | 10 |
| 02_skid_buffer | agent-nowave | 2 | PASS | PASS | 3 | 2 | 0 | finish | 10 |
| 02_skid_buffer | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 5 |
| 02_skid_buffer | baseline | 1 | PASS | PASS | 1 | 0 | 0 | patch_applied | 5 |
| 02_skid_buffer | baseline | 2 | PASS | PASS | 1 | 0 | 0 | patch_applied | 6 |
| 03_sparse_mask | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 03_sparse_mask | agent | 1 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 03_sparse_mask | agent | 2 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 03_sparse_mask | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 9 |
| 03_sparse_mask | agent-nowave | 1 | PASS | PASS | 3 | 2 | 0 | finish | 10 |
| 03_sparse_mask | agent-nowave | 2 | PASS | PASS | 3 | 2 | 0 | finish | 10 |
| 03_sparse_mask | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 4 |
| 03_sparse_mask | baseline | 1 | FAIL | - | 1 | 0 | 0 | no_patch | 3 |
| 03_sparse_mask | baseline | 2 | PASS | PASS | 1 | 0 | 0 | patch_applied | 3 |
| 04_fxp_mac | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 04_fxp_mac | agent | 1 | PASS | PASS | 3 | 2 | 0 | finish | 9 |
| 04_fxp_mac | agent | 2 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 04_fxp_mac | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 04_fxp_mac | agent-nowave | 1 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 04_fxp_mac | agent-nowave | 2 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 04_fxp_mac | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 3 |
| 04_fxp_mac | baseline | 1 | PASS | PASS | 1 | 0 | 0 | patch_applied | 4 |
| 04_fxp_mac | baseline | 2 | PASS | PASS | 1 | 0 | 0 | patch_applied | 4 |
| 05_csr_encoder | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 05_csr_encoder | agent | 1 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 05_csr_encoder | agent | 2 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 05_csr_encoder | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 05_csr_encoder | agent-nowave | 1 | PASS | PASS | 3 | 2 | 0 | finish | 8 |
| 05_csr_encoder | agent-nowave | 2 | PASS | PASS | 3 | 2 | 0 | finish | 20 |
| 05_csr_encoder | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 10 |
| 05_csr_encoder | baseline | 1 | PASS | PASS | 1 | 0 | 0 | patch_applied | 9 |
| 05_csr_encoder | baseline | 2 | PASS | PASS | 1 | 0 | 0 | patch_applied | 7 |
| 06_sparse_dot_top | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 15 |
| 06_sparse_dot_top | agent | 1 | PASS | PASS | 3 | 2 | 0 | finish | 10 |
| 06_sparse_dot_top | agent | 2 | PASS | PASS | 3 | 2 | 0 | finish | 9 |
| 06_sparse_dot_top | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 7 |
| 06_sparse_dot_top | agent-nowave | 1 | PASS | PASS | 3 | 2 | 0 | finish | 7 |
| 06_sparse_dot_top | agent-nowave | 2 | PASS | PASS | 3 | 2 | 0 | finish | 7 |
| 06_sparse_dot_top | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 6 |
| 06_sparse_dot_top | baseline | 1 | PASS | PASS | 1 | 0 | 0 | patch_applied | 5 |
| 06_sparse_dot_top | baseline | 2 | PASS | PASS | 1 | 0 | 0 | patch_applied | 5 |
| 07_requant_golden | agent | 0 | PASS | PASS | 6 | 3 | 0 | finish | 18 |
| 07_requant_golden | agent | 1 | PASS | PASS | 6 | 3 | 0 | finish | 18 |
| 07_requant_golden | agent | 2 | PASS | PASS | 9 | 3 | 0 | finish | 25 |
| 07_requant_golden | agent-nowave | 0 | PASS | PASS | 5 | 4 | 0 | finish | 22 |
| 07_requant_golden | agent-nowave | 1 | PASS | PASS | 4 | 3 | 0 | finish | 22 |
| 07_requant_golden | agent-nowave | 2 | PASS | PASS | 4 | 3 | 0 | finish | 25 |
| 07_requant_golden | baseline | 0 | FAIL | - | 1 | 0 | 0 | patch_applied | 18 |
| 07_requant_golden | baseline | 1 | FAIL | - | 1 | 0 | 0 | patch_applied | 14 |
| 07_requant_golden | baseline | 2 | FAIL | - | 1 | 0 | 0 | patch_applied | 7 |
| 08_exp_lut | agent | 0 | PASS | PASS | 3 | 2 | 0 | finish | 14 |
| 08_exp_lut | agent | 1 | PASS | PASS | 4 | 2 | 0 | finish | 15 |
| 08_exp_lut | agent | 2 | PASS | PASS | 4 | 2 | 0 | finish | 15 |
| 08_exp_lut | agent-nowave | 0 | PASS | PASS | 3 | 2 | 0 | finish | 16 |
| 08_exp_lut | agent-nowave | 1 | PASS | PASS | 3 | 2 | 0 | finish | 13 |
| 08_exp_lut | agent-nowave | 2 | PASS | PASS | 3 | 2 | 0 | finish | 12 |
| 08_exp_lut | baseline | 0 | PASS | PASS | 1 | 0 | 0 | patch_applied | 7 |
| 08_exp_lut | baseline | 1 | PASS | PASS | 1 | 0 | 0 | patch_applied | 8 |
| 08_exp_lut | baseline | 2 | PASS | PASS | 1 | 0 | 0 | patch_applied | 13 |
