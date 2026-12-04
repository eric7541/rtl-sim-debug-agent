"""One-shot baseline: what you get by pasting everything into a chatbot once.

The LLM sees the same spec, sources and failure log as the agent, but has no
simulator, no waveform access and no second attempt. Its patch is applied and
then checked by the same harness.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .agent import Console, RunResult, _indent, heldout_check
from .llm import Usage
from .tools import ToolBox
from .workspace import EditError, Project, Workspace

BASELINE_SYSTEM = """You are an experienced RTL design-verification engineer. A Verilog testbench is failing. \
You are given the design intent, all source files and the simulation log. Find the root cause in the RTL \
and submit a minimal patch by calling submit_patch exactly once. You cannot run the simulator. \
Testbench files must not be changed."""

SUBMIT_TOOL = {
    "name": "submit_patch",
    "description": "Submit the fix as exact text replacements in the editable design files.",
    "input_schema": {
        "type": "object",
        "properties": {
            "root_cause": {"type": "string"},
            "edits": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "old_text": {"type": "string", "description": "Exact text to replace (unique in the file)."},
                        "new_text": {"type": "string"},
                    },
                    "required": ["path", "old_text", "new_text"],
                },
            },
        },
        "required": ["root_cause", "edits"],
    },
}


def run_baseline(project: Project, llm, run_dir: str | Path, log: Console | None = None) -> RunResult:
    log = log or Console()
    t0 = time.time()
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    ws = Workspace(project, run_dir)
    box = ToolBox(ws)
    usage = Usage()
    res = RunResult(project=project.name, mode="baseline", model=llm.model, run_dir=str(run_dir))

    log(f"== {project.name}: one-shot baseline ==", "bold")
    first = box.simulate()
    res.initial_verdict = first.verdict
    res.events.append({"type": "initial_sim", "verdict": first.verdict, "output": first.summary()})

    spec = project.spec_text().strip()
    # Same starting information as a person would paste into a chat: all design files and the
    # testbench in full; bulk test data (golden vectors) only by name and size.
    sources = "\n\n".join(
        f"===== {f} ({ws.role(f)}) =====\n{ws.raw(f)}"
        for f in project.rtl + project.rtl_data + project.tb)
    if project.data:
        sources += "\n\nTest data files (not shown): " + ", ".join(
            f"{f} ({len(ws.raw(f).splitlines())} lines)" for f in project.data)
    prompt = (
        f"Project: {project.name}\n\n"
        + (f"Design intent:\n{spec}\n\n" if spec else "")
        + f"Sources:\n{sources}\n\nSimulation result:\n{first.summary()}\n\n"
        + "Call submit_patch with your fix."
    )
    resp = llm.chat(BASELINE_SYSTEM, [{"role": "user", "content": prompt}], [SUBMIT_TOOL])
    usage.add(resp)
    res.steps = 1
    call = next((b for b in resp.blocks if b.get("type") == "tool_use" and b.get("name") == "submit_patch"), None)
    for b in resp.blocks:
        if b.get("type") == "text" and b.get("text", "").strip():
            res.events.append({"type": "llm_text", "step": 1, "text": b["text"]})
    if call is None:
        res.stop_reason = "no_patch"
    else:
        args = call.get("input") or {}
        res.finish = {"status": "submitted", "root_cause": args.get("root_cause", "")}
        res.status = "submitted"
        log("  root cause (LLM): " + str(args.get("root_cause", ""))[:400], "cyan")
        res.stop_reason = "patch_applied"
        for e in args.get("edits", []):
            try:
                out = ws.edit(e.get("path", ""), e.get("old_text", ""), e.get("new_text", ""))
            except EditError as exc:
                out = f"ERROR: {exc}"
                res.stop_reason = "patch_apply_error"
            res.events.append({"type": "tool", "step": 1, "name": "edit_file", "input": e, "output": out,
                               "is_error": out.startswith("ERROR")})
            log(_indent(out), "dim")

    res.diff = ws.diff()
    res.edits = ws.edits
    final = box.simulate(count=False)
    res.final_verdict = final.verdict
    res.verified = final.passed and bool(res.diff)
    if res.verified:
        res.heldout_passed, res.heldout_total = heldout_check(box, project)
    res.sim_runs = 0                      # the LLM itself never ran a simulation
    res.input_tokens, res.output_tokens = usage.input_tokens, usage.output_tokens
    res.cost_usd = usage.cost_usd(llm.model)
    res.wall_s = time.time() - t0
    log(f"  visible testbench after the one-shot patch: {final.verdict}", "green" if res.verified else "red")
    if res.heldout_total is not None:
        log(f"  held-out stimulus: {res.heldout_passed}/{res.heldout_total} passed",
            "green" if res.heldout_ok else "red")

    (run_dir / "patch.diff").write_text(res.diff)
    (run_dir / "result.json").write_text(json.dumps(res.to_json(), indent=2, ensure_ascii=False))
    from .report import write_report
    write_report(res, run_dir / "report.md")
    return res
