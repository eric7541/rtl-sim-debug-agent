# rtlagent

LLM agent that debugs a failing Verilog simulation in a loop: run the simulator, read the log,
patch the RTL in a working copy, run again. A harness (not the LLM) checks the result on the
visible testbench and on held-out stimulus, and verified fixes are saved to a bug journal.

CSE554 Advanced Data Mining (UNIST), Assignment #2.

## How it works

```
RTL + TB -> reproduce failure -> load past lessons (journal)
         -> LLM loop: run_simulation / read_file / list_signals / probe_signals /
                      edit_file / search_journal / finish
         -> harness verify: visible TB + held-out seeds or vectors
         -> report.md, patch.diff, journal entry (only if verified)
```

- The pass/fail verdict comes from the simulator, not from the model.
- Testbench and golden data are read-only for the agent.
- Original files are not changed unless `--apply` is given and confirmed.
- `baseline` mode: same model, one prompt, no tools. Used for comparison.

## Install

Python 3.10+, Icarus Verilog, Anthropic API key.

```bash
sudo apt install iverilog        # or: brew install icarus-verilog
                                 # or: conda install -c conda-forge iverilog
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
```

Default model is `claude-sonnet-5-5` (`--model` or `RTLAGENT_MODEL` to change).

## Usage

```bash
python -m rtlagent selfcheck examples          # no API key: buggy fails, golden passes
python -m unittest discover -s tests           # no API key: harness tests

python -m rtlagent sim      examples/07_requant_golden   # just run the testbench
python -m rtlagent debug    examples/07_requant_golden   # agent
python -m rtlagent baseline examples/07_requant_golden   # one-shot, no tools
python -m rtlagent eval     examples --trials 3          # all cases, 3 modes
python -m rtlagent journal list
```

Each run writes `runs/<time>_<name>_<mode>/` with `report.md`, `patch.diff`, `result.json`.

Own design, without a project file:

```bash
python -m rtlagent debug --rtl rtl/a.v rtl/b.v --tb tb/tb_a.v --top tb_a --spec intent.md
```

or put a `project.json` next to it (see `examples/*/project.json`). Keys: `rtl`, `tb`, `top`,
`spec`, `sim_args`, `heldout_args`, optional `rtl_data` (editable ROM/LUT files), `data`
(read-only vectors), `heldout_data`.

The testbench has to be self-checking: print `TEST PASSED` at the end, `TEST FAILED` or a
`[FAIL]` line on mismatch, and dump `dump.vcd` with `$dumpvars`.

## Benchmark

`examples/` has 8 small designs with one seeded bug each. `golden/` holds the reference fix and
is never copied into the agent's working copy. All designs were made for this project.

| case | design | bug |
|---|---|---|
| 01_sync_fifo | sync FIFO | counter wrong on simultaneous read+write |
| 02_skid_buffer | valid/ready skid buffer | `in_ready` change drops a word under back-pressure |
| 03_sparse_mask | threshold mask for attention scores | port not `signed`, unsigned compare |
| 04_fxp_mac | signed fixed-point MAC | product wire unsigned |
| 05_csr_encoder | dense row to CSR | row pointer off by one |
| 06_sparse_dot_top | 3-module sparse dot product | delay line one cycle short |
| 07_requant_golden | requantiser vs golden vectors | clipping range and tie rounding differ from the software model; TB stops at first mismatch |
| 08_exp_lut | exp ROM for softmax | 3 wrong ROM entries, one not hit by the visible test |

07 and 08 were added after the first evaluation, because one-shot answers solved all of 01-06.

## Results

claude-sonnet-5-5, 8 cases x 3 modes x 3 trials = 72 sessions. Solved = visible and held-out pass.

| | agent | agent-nowave | baseline |
|---|---|---|---|
| cases 01-06 (18 runs) | 18/18 | 18/18 | 17/18 |
| case 07 (3 runs) | 3/3 | 3/3 | 0/3 |
| case 08 (3 runs) | 3/3 | 3/3 | 3/3 |
| all (24 runs) | 24/24 | 24/24 | 20/24 |
| mean LLM turns | 3.58 | 3.17 | 1.00 |
| mean wall time | 10.9 s | 11.4 s | 6.6 s |
| est. cost per run | $0.043 | $0.037 | $0.013 |

- For 01-06 the one-shot baseline is as good as the agent and about 3x cheaper. Its one miss was
  a format failure (fix described in text, no patch submitted).
- 07 is the only case where the loop made a difference.
- The waveform tools were never called in any session, so they are not validated here.
- In 08 every mode also fixed the entry the visible test does not read, so the held-out check
  did not catch anything.

Per-run records are in `results/`.

## Limitations

- Icarus Verilog only.
- Small designs, 3 trials, one model. Not tested on a real accelerator yet.
- A passing testbench is not a proof; anything the testbench does not check can still break.
- Root cause and lesson are LLM text and are not verified, only pass/fail is.
- The design is sent to an external API, so no confidential RTL.

## Tools

Icarus Verilog, Anthropic Python SDK (Claude API). Code and documentation were written with the
help of Claude as an AI coding assistant, which the assignment permits.
