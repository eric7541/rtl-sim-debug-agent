"""Tools the LLM can call, and their implementation on top of the workspace."""
from __future__ import annotations

from .journal import Journal
from .simulator import SimResult, run_sim
from .vcd import VCD
from .workspace import EditError, Workspace

TOOL_SCHEMAS: list[dict] = [
    {
        "name": "run_simulation",
        "description": "Compile the current working copy (RTL + testbench) with Icarus Verilog and run the "
                       "testbench. Returns the harness verdict (PASS/FAIL/COMPILE_ERROR/TIMEOUT), compiler "
                       "messages, the first failure lines and the end of the log. A fresh waveform dump is "
                       "written on every run. Call this after every edit to check your hypothesis.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "read_file",
        "description": "Read a file of the working copy (RTL, testbench, or data such as vectors and LUTs) with "
                       "line numbers. Optionally restrict to a line range; long files are paged.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path as shown in the file list."},
                "start_line": {"type": "integer"},
                "end_line": {"type": "integer"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "list_signals",
        "description": "List signals recorded in the waveform of the most recent simulation run. "
                       "Pattern is a glob over full hierarchical names, e.g. 'tb.dut.*'.",
        "input_schema": {
            "type": "object",
            "properties": {"pattern": {"type": "string", "description": "Glob, default '*'."}},
            "required": [],
        },
    },
    {
        "name": "probe_signals",
        "description": "Query the waveform of the most recent simulation run: returns a table of the selected "
                       "signals over a time window. With sample_on=<clock> you get one row per rising clock "
                       "edge holding the values the flip-flops sample at that edge (cycle-accurate view); "
                       "without it, one row per value change. Use the failure times printed by the testbench "
                       "to choose the window. Internal signals of the design are available.",
        "input_schema": {
            "type": "object",
            "properties": {
                "signals": {"type": "array", "items": {"type": "string"},
                            "description": "Hierarchical names (or unique suffixes), e.g. ['tb.dut.count']."},
                "t_start": {"type": "integer", "description": "Window start in simulation time units."},
                "t_end": {"type": "integer", "description": "Window end in simulation time units."},
                "sample_on": {"type": "string", "description": "Clock signal to sample on, e.g. 'tb.clk'."},
                "radix": {"type": "string", "enum": ["hex", "dec", "sdec", "bin"],
                          "description": "Number format for vectors (sdec = signed decimal). Default hex."},
                "max_rows": {"type": "integer", "description": "Default 40, maximum 120."},
            },
            "required": ["signals"],
        },
    },
    {
        "name": "edit_file",
        "description": "Replace one exact occurrence of old_text by new_text in an editable design file (RTL or "
                       "design data such as a LUT) of the working copy. old_text must be unique in the file. "
                       "Testbench and test-data files are read-only. Keep patches "
                       "minimal: fix the root cause, do not rewrite the module.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "old_text": {"type": "string"},
                "new_text": {"type": "string"},
            },
            "required": ["path", "old_text", "new_text"],
        },
    },
    {
        "name": "search_journal",
        "description": "Look into the user's personal bug journal (verified root causes and lessons from "
                       "earlier debugging sessions on this and other designs). Pass an entry id such as "
                       "'J003' to read that entry in full, or free text to search by symptom / bug class.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Entry id(s) or symptom / bug class."}},
            "required": ["query"],
        },
    },
    {
        "name": "finish",
        "description": "End the session. Call it when the simulation passes after your fix, when you cannot "
                       "find a fix, or when you conclude that the testbench/spec (not the RTL) is wrong. "
                       "The harness re-runs the simulation itself; do not claim 'fixed' without a PASS.",
        "input_schema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["fixed", "not_fixed", "testbench_suspect"]},
                "symptom": {"type": "string", "description": "What was observed, one or two sentences."},
                "root_cause": {"type": "string",
                               "description": "The actual defect and the waveform evidence for it."},
                "fix_summary": {"type": "string", "description": "What was changed and why it is correct."},
                "bug_class": {"type": "string",
                              "description": "Short reusable tag, e.g. 'signedness', 'handshake', 'off-by-one', "
                                             "'pipeline-alignment', 'counter-update'."},
                "lesson": {"type": "string",
                           "description": "One general, design-independent lesson worth remembering next time."},
                "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
            },
            "required": ["status", "symptom", "root_cause", "fix_summary", "bug_class", "lesson", "confidence"],
        },
    },
]

WAVEFORM_TOOLS = {"list_signals", "probe_signals"}


def tool_schemas(use_waveform: bool = True, use_journal: bool = True) -> list[dict]:
    out = []
    for t in TOOL_SCHEMAS:
        if not use_waveform and t["name"] in WAVEFORM_TOOLS:
            continue
        if not use_journal and t["name"] == "search_journal":
            continue
        out.append(t)
    return out


class ToolBox:
    """Executes tool calls against one workspace and keeps usage counters."""

    def __init__(self, ws: Workspace, journal: Journal | None = None, max_sims: int = 15):
        self.ws = ws
        self.journal = journal
        self.max_sims = max_sims
        self.sim_runs = 0
        self.probes = 0
        self.last_sim: SimResult | None = None
        self._vcd: VCD | None = None
        self.finished: dict | None = None

    # -------------------------------------------------------------- simulation
    def simulate(self, extra_args: list[str] | None = None, count: bool = True) -> SimResult:
        p = self.ws.project
        res = run_sim(self.ws.dir, self.ws.sources, top=p.top,
                      plusargs=(p.sim_args if extra_args is None else extra_args), timeout_s=p.timeout_s)
        if count:
            self.sim_runs += 1
        if extra_args is None:
            self.last_sim = res
            self._vcd = None
        return res

    def _waves(self) -> VCD:
        if self.last_sim is None or not self.last_sim.vcd_path:
            raise EditError("no waveform available: the last run produced no dump.vcd "
                            "(compile error, or the testbench does not call $dumpvars).")
        if self._vcd is None:
            self._vcd = VCD(self.last_sim.vcd_path)
        return self._vcd

    # ---------------------------------------------------------------- dispatch
    def dispatch(self, name: str, args: dict) -> tuple[str, bool]:
        """Returns (result text, is_error)."""
        try:
            if name == "run_simulation":
                if self.sim_runs >= self.max_sims:
                    return (f"simulation budget exhausted ({self.max_sims} runs). "
                            f"Call finish with your best conclusion."), True
                return self.simulate().summary(), False
            if name == "read_file":
                return self.ws.read(args["path"], args.get("start_line"), args.get("end_line")), False
            if name == "list_signals":
                return self._waves().list_signals(args.get("pattern") or "*"), False
            if name == "probe_signals":
                self.probes += 1
                out = self._waves().probe(
                    list(args["signals"]), int(args.get("t_start") or 0), args.get("t_end"),
                    args.get("sample_on"), args.get("radix") or "hex",
                    max(1, min(int(args.get("max_rows") or 40), 120)))
                return out, out.startswith("ERROR")
            if name == "edit_file":
                return self.ws.edit(args["path"], args["old_text"], args["new_text"]), False
            if name == "search_journal":
                if self.journal is None:
                    return "(bug journal is disabled for this run)", False
                return Journal.render(self.journal.search(args.get("query", ""))), False
            if name == "finish":
                self.finished = dict(args)
                return "session closed; the harness will now verify the result independently.", False
            return f"unknown tool '{name}'", True
        except EditError as exc:
            return f"ERROR: {exc}", True
        except KeyError as exc:
            return f"ERROR: missing argument {exc}", True
        except Exception as exc:        # tool failures are reported to the LLM, not raised
            return f"ERROR: {type(exc).__name__}: {exc}", True
