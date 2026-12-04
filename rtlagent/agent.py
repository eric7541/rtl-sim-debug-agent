"""The closed-loop debugging agent.

LLM proposes -> harness executes (simulate / probe waveform / edit) -> LLM observes -> ...
The final verdict always comes from the harness, never from the LLM's own claim.
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .journal import Journal
from .llm import Usage
from .tools import ToolBox, tool_schemas
from .workspace import Project, Workspace

SYSTEM_PROMPT = """You are an experienced RTL design-verification engineer. A Verilog testbench is failing and \
your job is to find the root cause in the RTL and fix it, working in a closed loop with a real simulator.

How to work:
1. Read the failure output and the relevant source. Form a concrete hypothesis.
2. Before editing, confirm the hypothesis with evidence from the waveform (probe_signals) whenever the \
bug is not obvious from the log alone: look at the cycles around the FIRST failure, including internal signals.
3. Apply a minimal patch with edit_file, then call run_simulation. If it still fails, use the new \
evidence; do not stack speculative edits.
4. When the simulation passes, call finish. If you run out of ideas, call finish with status 'not_fixed'.

Rules:
- The testbench, its golden data and the design-intent document define correct behaviour. Testbench \
and test-data files are read-only.
- Fix the root cause in a way that is correct for all inputs. Never special-case the stimulus of this \
particular test, and never weaken functionality to make the check pass.
- If the evidence shows that the testbench or the spec is wrong rather than the RTL, do not force the \
RTL to match: call finish with status 'testbench_suspect' and explain.
- Past entries from the bug journal are hints from earlier sessions, not facts about this design. Verify.
- Be economical: every tool call costs time. State briefly what you are checking and why before each call.
- In finish, the 'lesson' must be general (useful on a different design), and 'root_cause' must cite the \
evidence you actually observed."""


@dataclass
class RunResult:
    project: str
    mode: str
    model: str
    status: str = "no_finish"            # what the LLM claimed
    verified: bool = False               # harness: visible testbench passes after the patch
    heldout_passed: int | None = None    # harness: number of held-out configurations passed
    heldout_total: int | None = None
    steps: int = 0
    sim_runs: int = 0
    probes: int = 0
    edits: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float | None = None
    wall_s: float = 0.0
    stop_reason: str = ""
    diff: str = ""
    finish: dict = field(default_factory=dict)
    initial_verdict: str = ""
    final_verdict: str = ""
    journal_hits: list[str] = field(default_factory=list)
    journal_saved: str | None = None
    run_dir: str = ""
    events: list[dict] = field(default_factory=list)

    @property
    def heldout_ok(self) -> bool | None:
        if self.heldout_total is None:
            return None
        return self.heldout_passed == self.heldout_total

    def to_json(self) -> dict:
        d = asdict(self)
        d["heldout_ok"] = self.heldout_ok
        return d


class Console:
    """Small colour logger so the live trace is readable in a terminal recording."""
    C = {"dim": "\033[2m", "bold": "\033[1m", "cyan": "\033[36m", "green": "\033[32m",
         "red": "\033[31m", "yellow": "\033[33m", "magenta": "\033[35m", "off": "\033[0m"}

    def __init__(self, enabled: bool = True, color: bool = True):
        self.enabled, self.color = enabled, color

    def __call__(self, text: str = "", style: str | None = None) -> None:
        if not self.enabled:
            return
        if style and self.color:
            text = f"{self.C[style]}{text}{self.C['off']}"
        print(text, flush=True)


def _indent(text: str, n: int = 6, max_lines: int = 14) -> str:
    lines = text.splitlines()
    if len(lines) > max_lines:
        lines = lines[:max_lines] + [f"... ({len(lines) - max_lines} more lines)"]
    return "\n".join(" " * n + ln for ln in lines)


def heldout_check(box: ToolBox, project: Project) -> tuple[int, int] | tuple[None, None]:
    """Re-run the testbench with stimulus the LLM never saw (different seeds, longer runs)."""
    if not project.heldout_args:
        return None, None
    box.ws.add_heldout_data()
    ok = 0
    for args in project.heldout_args:
        if box.simulate(extra_args=list(args) + ["+novcd"], count=False).passed:
            ok += 1
    return ok, len(project.heldout_args)


def run_agent(
    project: Project,
    llm,
    run_dir: str | Path,
    journal: Journal | None = None,
    max_steps: int = 20,
    use_waveform: bool = True,
    save_to_journal: bool = True,
    log: Console | None = None,
) -> RunResult:
    log = log or Console()
    t0 = time.time()
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    ws = Workspace(project, run_dir)
    box = ToolBox(ws, journal)
    usage = Usage()
    mode = "agent" if use_waveform else "agent-nowave"
    res = RunResult(project=project.name, mode=mode, model=llm.model, run_dir=str(run_dir))
    ev = res.events

    # ---- reproduce the failure (harness, no LLM) ---------------------------------------------
    log(f"== {project.name}: reproducing the failure ==", "bold")
    first = box.simulate()
    res.initial_verdict = first.verdict
    log(_indent(first.summary(1200)), "dim")
    ev.append({"type": "initial_sim", "verdict": first.verdict, "output": first.summary()})
    if first.passed:
        res.stop_reason = "nothing_to_debug"
        res.status, res.verified, res.final_verdict = "already_passing", True, "PASS"
        res.wall_s = time.time() - t0
        log("simulation already passes; nothing to debug.", "green")
        return res

    # ---- memory: retrieve similar past bugs ---------------------------------------------------
    hits_text = ""
    if journal is not None:
        query = " ".join(first.fail_lines[:6]) + " " + project.name + " " + project.spec_text()[:600]
        hits = journal.index(query)
        res.journal_hits = [e.get("id", "?") for _, e in hits]
        if hits:
            hits_text = Journal.render_index(hits)
            log(f"== bug journal: {len(hits)} past lesson(s) put in front of the LLM ==", "magenta")
            log(_indent(hits_text), "dim")
        ev.append({"type": "journal_retrieval", "ids": res.journal_hits, "text": hits_text})

    spec = project.spec_text().strip()
    files = "\n".join(f"  {f}   ({ws.role(f)})"
                      for f in project.rtl + project.rtl_data + project.tb + project.data)
    first_msg = (
        f"Project: {project.name}\n\nFiles in the working copy:\n{files}\n\n"
        + (f"Design intent (from the designer):\n{spec}\n\n" if spec else "")
        + f"The harness ran the testbench (top module '{project.top}'). Result:\n{first.summary()}\n\n"
        + (f"The user's bug journal (verified lessons from earlier sessions, lexically most similar first; "
           f"most will be irrelevant). If one looks related, read it in full with search_journal('<id>'):\n"
           f"{hits_text}\n\n" if hits_text else "")
        + "Find the root cause, fix the RTL, verify with run_simulation, then call finish."
    )
    messages: list[dict] = [{"role": "user", "content": first_msg}]
    tools = tool_schemas(use_waveform=use_waveform, use_journal=journal is not None)

    # ---- the loop ----------------------------------------------------------------------------
    nudges = 0
    while res.steps < max_steps and box.finished is None:
        res.steps += 1
        resp = llm.chat(SYSTEM_PROMPT, messages, tools)
        usage.add(resp)
        messages.append({"role": "assistant", "content": resp.raw_content})
        calls = [b for b in resp.blocks if b.get("type") == "tool_use"]
        for b in resp.blocks:
            if b.get("type") == "text" and b.get("text", "").strip():
                log(f"\n[step {res.steps}] LLM:", "cyan")
                log(_indent(b["text"].strip(), 6, 12))
                ev.append({"type": "llm_text", "step": res.steps, "text": b["text"]})
        if not calls:
            if resp.stop_reason not in ("end_turn", "max_tokens", "stop_sequence"):
                res.stop_reason = f"llm_stop:{resp.stop_reason}"
                break
            nudges += 1
            if nudges > 2:
                res.stop_reason = "no_tool_call"
                break
            messages.append({"role": "user", "content":
                             "Continue with a tool call, or call finish to end the session."})
            continue
        results = []
        for c in calls:
            args = c.get("input") or {}
            shown = json.dumps({k: (v if len(str(v)) < 160 else str(v)[:160] + "...") for k, v in args.items()},
                               ensure_ascii=False)
            log(f"[step {res.steps}] tool: {c['name']} {shown if c['name'] != 'finish' else ''}", "yellow")
            out, is_err = box.dispatch(c["name"], args)
            log(_indent(out), "red" if is_err else "dim")
            ev.append({"type": "tool", "step": res.steps, "name": c["name"], "input": args,
                       "output": out, "is_error": is_err})
            block = {"type": "tool_result", "tool_use_id": c["id"], "content": out}
            if is_err:
                block["is_error"] = True
            results.append(block)
        messages.append({"role": "user", "content": results})
    if not res.stop_reason:
        res.stop_reason = "finish" if box.finished is not None else "max_steps"

    # ---- independent verification by the harness ---------------------------------------------
    res.finish = box.finished or {}
    res.status = res.finish.get("status", "no_finish")
    res.diff = ws.diff()
    res.edits = ws.edits
    final = box.simulate(count=False)
    res.final_verdict = final.verdict
    res.verified = final.passed and bool(res.diff)
    if res.verified:
        res.heldout_passed, res.heldout_total = heldout_check(box, project)
    res.sim_runs, res.probes = box.sim_runs, box.probes
    res.input_tokens, res.output_tokens = usage.input_tokens, usage.output_tokens
    res.cost_usd = usage.cost_usd(llm.model)
    res.wall_s = time.time() - t0

    log("\n== harness verification ==", "bold")
    log(f"  LLM claims: {res.status}   |   visible testbench: {final.verdict}", "green" if res.verified else "red")
    if res.heldout_total is not None:
        log(f"  held-out stimulus (never shown to the LLM): {res.heldout_passed}/{res.heldout_total} passed",
            "green" if res.heldout_ok else "red")

    # ---- memory: store only harness-verified lessons -----------------------------------------
    if journal is not None and save_to_journal and res.verified and res.heldout_ok is not False and res.finish:
        entry = journal.add({
            "project": project.name,
            "bug_class": res.finish.get("bug_class", ""),
            "symptom": res.finish.get("symptom", ""),
            "root_cause": res.finish.get("root_cause", ""),
            "fix_summary": res.finish.get("fix_summary", ""),
            "lesson": res.finish.get("lesson", ""),
            "files": ws.changed_files(),
            "verified": True,
            "heldout": res.heldout_ok,
            "model": llm.model,
        })
        res.journal_saved = entry["id"]
        log(f"  lesson stored in the bug journal as {entry['id']} ({journal.path})", "magenta")

    (run_dir / "patch.diff").write_text(res.diff)
    (run_dir / "result.json").write_text(json.dumps(res.to_json(), indent=2, ensure_ascii=False))
    from .report import write_report
    write_report(res, run_dir / "report.md")
    return res
