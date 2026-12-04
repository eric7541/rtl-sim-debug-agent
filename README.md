# rtlagent — an LLM agent that debugs failing RTL simulations in a closed loop

`rtlagent` takes a Verilog design whose testbench is failing, and works on it the way a
verification engineer would: it runs the simulator, reads the failure log, **queries the
waveform** around the failure, forms a hypothesis, patches the RTL in a private working copy,
re-simulates, and repeats until the testbench passes. A harness (not the LLM) then confirms the
fix on the visible testbench and on **held-out stimulus the LLM never saw**, and the verified
root cause is stored in a personal **bug journal** whose lessons are put in front of the model at
the start of every later session.

It was built for my own work on FPGA accelerators for sparse attention, where most of my time
in the RTL phase goes not into writing logic but into the loop
*simulate → open waveform → find the first wrong cycle → guess → edit → simulate again*.

> Course project for CSE554 Advanced Data Mining (UNIST), Assignment #2
> "AI for My Research: Build Something You Would Actually Use".

## What it does

```
            ┌───────────────────────────── harness (Python) ──────────────────────────────┐
 RTL + TB ──►  reproduce failure ──► load lessons from past bugs (bug journal)             │
            │            │                                                                │
            │            ▼                                                                │
            │   ┌──────────────── LLM (Claude, tool use) ────────────────┐                │
            │   │ run_simulation   compile + run with Icarus Verilog      │               │
            │   │ read_file        sources with line numbers              │  loop until   │
            │   │ list_signals     what is in the waveform                │  finish or    │
            │   │ probe_signals    cycle-accurate table of chosen signals │  step budget  │
            │   │ edit_file        patch RTL in the working copy only     │               │
            │   │ search_journal   read past lessons in full              │               │
            │   │ finish           root cause, fix, general lesson        │               │
            │   └─────────────────────────────────────────────────────────┘               │
            │            ▼                                                                │
            │   independent verification: visible TB + held-out seeds  ──► report.md,     │
            │   patch.diff, and (only if verified) a new bug-journal entry                │
            └──────────────────────────────────────────────────────────────────────────────┘
```

Design decisions that matter:

- **The LLM never decides whether it succeeded.** The verdict comes from the simulator output.
  A run where the model says "fixed" but the testbench still fails is recorded as not verified.
- **Testbench files are read-only for the agent**, so it cannot "fix" a failure by weakening the
  check. If it believes the testbench is wrong it must say so (`status = testbench_suspect`).
- **Held-out check.** After a visible pass the harness re-runs the testbench with different
  seeds and 10x more stimulus, to catch patches that only fit the stimulus the model saw.
- **Your files are never modified** unless you pass `--apply` and confirm. The output is a diff.
- **Only verified lessons enter the journal**, so the memory is not polluted by wrong guesses.
- **Waveforms are queried, not dumped.** The model asks for specific signals and a time window
  and gets a small table (optionally one row per clock edge), instead of a multi-megabyte VCD.

## Why not just paste the code into a chatbot?

| | chatbot | rtlagent |
|---|---|---|
| Sees the actual simulation behaviour | only the text you paste | runs the simulator itself, as often as needed |
| Internal signals / timing | not available | `probe_signals` on any signal in the hierarchy |
| Knows whether its fix works | no, you have to try it | yes, verified on visible and held-out stimulus |
| Second attempt after a wrong guess | manual copy/paste round trip | automatic, with the new evidence |
| Memory of my past bugs | none | bug journal of verified lessons, shown at the start of each session |
| Output | prose and a code block | reviewed-ready diff + evidence trail (`report.md`) |

The repository contains a one-shot **baseline** mode (`python -m rtlagent baseline`) that gives
the same model the same sources and log but no tools, so this comparison can be measured
(`python -m rtlagent eval`).

## Install

Requirements: Python 3.10+ (developed and tested with 3.13), Icarus Verilog, an Anthropic API key.

```bash
# 1. simulator
sudo apt install iverilog            # Ubuntu / Debian
brew install icarus-verilog          # macOS
conda install -c conda-forge iverilog   # no root access (e.g. a lab server)

# 2. python dependency
pip install -r requirements.txt

# 3. key (never commit it)
export ANTHROPIC_API_KEY=sk-ant-...
```

The model defaults to `claude-sonnet-5-5`; override with `--model` or `RTLAGENT_MODEL`.

## Quick start

```bash
# 0. no API key needed: check the benchmark (buggy designs fail, reference designs pass)
python -m rtlagent selfcheck examples
python -m unittest discover -s tests          # harness tests, no LLM involved

# 1. see a failure
python -m rtlagent sim examples/06_sparse_dot_top

# 2. let the agent debug it
python -m rtlagent debug examples/06_sparse_dot_top --journal demo_journal.jsonl

# 3. memory across sessions: the lesson from 03 is retrieved when 04 fails in a related way
python -m rtlagent debug examples/03_sparse_mask --journal demo_journal.jsonl
python -m rtlagent debug examples/04_fxp_mac     --journal demo_journal.jsonl
python -m rtlagent journal list --journal demo_journal.jsonl

# 4. chatbot-style reference: one shot, no tools
python -m rtlagent baseline examples/06_sparse_dot_top

# 5. full comparison (6 cases x 3 modes; roughly 10-20 minutes)
python -m rtlagent eval examples --trials 1
```

Every run writes `runs/<time>_<project>_<mode>/` with `report.md` (root cause, patch, full
tool trace), `patch.diff`, `result.json` and the working copy.

## Using it on your own design

Either pass files directly:

```bash
python -m rtlagent debug --rtl rtl/attn_core.v rtl/topk.v --tb tb/tb_attn_core.v \
       --top tb_attn_core --spec docs/attn_core_intent.md --apply
```

or drop a `project.json` next to the design and run `python -m rtlagent debug path/to/dir`:

```json
{
  "name": "attn_core",
  "rtl": ["rtl/*.v"],
  "tb": ["tb/tb_attn_core.v"],
  "top": "tb_attn_core",
  "spec": "docs/intent.md",
  "sim_args": ["+seed=1"],
  "heldout_args": [["+seed=11"], ["+seed=12"]]
}
```

What the testbench must do:

- be self-checking and print `TEST PASSED` at the end of a clean run, and `TEST FAILED` or a
  line containing `[FAIL]` / `ERROR` on a mismatch (ideally with `$time` and got/expected values);
- call `$dumpfile("dump.vcd"); $dumpvars(0, <top>);` so that the waveform tools have data.

`spec` is optional but helps a lot: a few lines stating what the block is supposed to do.

## Benchmark

`examples/` holds six small designs related to sparse-attention / SpGEMM datapaths. Each has a
buggy `rtl/`, a self-checking random testbench with a reference model, a short intent note, and
a reference fix in `golden/`. **`golden/` is never copied into the agent's working copy**; it is
only used by `selfcheck`. All designs and bugs were written for this project (no confidential
or third-party RTL).

| case | design | seeded bug | class |
|---|---|---|---|
| 01_sync_fifo | synchronous FIFO | occupancy counter mishandles simultaneous read+write | counter update |
| 02_skid_buffer | valid/ready skid buffer | "throughput optimisation" on `in_ready` drops a word under back-pressure | handshake |
| 03_sparse_mask | threshold masking of attention scores | score port not declared `signed`, comparison becomes unsigned | signedness |
| 04_fxp_mac | signed fixed-point MAC | product wire unsigned, zero-extended into the accumulator | signedness |
| 05_csr_encoder | dense row to CSR encoder | row pointer misses a non-zero last element | off-by-one |
| 06_sparse_dot_top | 3-module sparse dot product | gate re-pipelined to 2 cycles, operand delay line still 1 cycle | pipeline alignment |

`python -m rtlagent eval` runs three modes on every case and reports visible pass, held-out
pass, LLM turns, simulator runs, waveform probes, tokens and time:

- `agent` — the full tool set;
- `agent-nowave` — ablation without `list_signals` / `probe_signals`;
- `baseline` — one shot, no tools.

The bug journal is switched off during `eval` so that cases cannot leak into each other.
Results of my own runs are in `results/` and discussed in the report.

## Repository layout

```
rtlagent/
  __main__.py    CLI (debug, baseline, sim, eval, selfcheck, journal)
  agent.py       closed-loop agent, system prompt, harness verification
  baseline.py    one-shot reference without tools
  tools.py       tool schemas + implementations
  simulator.py   Icarus Verilog wrapper, verdict extraction
  vcd.py         dependency-free VCD reader and waveform query
  workspace.py   project description, private working copy, patch/diff
  journal.py     persistent bug journal (lexical pre-ranking, LLM picks what is relevant)
  llm.py         Claude Messages API back-end (+ scripted test double)
  evalbench.py   benchmark runner and self-check
  report.py      Markdown report per run
examples/        six benchmark cases
tests/           harness tests (no LLM, no network)
```

## Limitations (see the report for the measured ones)

- Icarus Verilog only; SystemVerilog assertions, UVM and vendor IP are out of reach.
- The benchmark designs are small (tens to ~150 lines). Success there does not show that the
  agent scales to a full accelerator, and a strong model can solve several of them by reading.
- A passing testbench is not a proof. The held-out check uses the same testbench with other
  seeds, so anything the testbench does not check (e.g. a timing-path rule in the intent note)
  can still be violated by a "fix".
- Root cause, explanation and lesson are LLM text. They are usually consistent with the
  evidence but are not verified; only the pass/fail verdicts are.
- The journal is pre-ranked lexically (BM25) and the model decides what is relevant. With a few
  dozen entries this is fine; a journal of hundreds would need embedding-based retrieval, and an
  old lesson can still mislead the model on a new bug.
- LLM calls cost money and take tens of seconds per turn; the tool is meant for the bugs that
  are worth a few minutes, not for every typo.

## Acknowledgements

- [Icarus Verilog](https://github.com/steveicarus/iverilog) for simulation.
- [Anthropic Python SDK](https://github.com/anthropics/anthropic-sdk-python) and the Claude API
  as the LLM back-end.
- Code and documentation were developed with the help of Claude (Anthropic) as an AI coding
  assistant, which the assignment explicitly permits. The benchmark designs are synthetic.
