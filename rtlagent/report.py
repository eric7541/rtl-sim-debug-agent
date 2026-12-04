"""Human-readable debugging report for one run (Markdown)."""
from __future__ import annotations

from pathlib import Path


def _clip(text: str, limit: int = 1200) -> str:
    text = str(text)
    return text if len(text) <= limit else text[:limit] + f"\n... [{len(text) - limit} chars omitted]"


def write_report(res, path: str | Path) -> None:
    f = res.finish or {}
    held = "n/a" if res.heldout_total is None else f"{res.heldout_passed}/{res.heldout_total} passed"
    cost = "n/a" if res.cost_usd is None else f"${res.cost_usd:.4f} (estimate from list prices)"
    lines = [
        f"# Debug report: {res.project}",
        "",
        f"- Mode: `{res.mode}`  |  Model: `{res.model}`",
        f"- LLM's own claim: **{res.status}**",
        f"- Harness, visible testbench: **{res.initial_verdict} -> {res.final_verdict}**"
        f"  ({'verified fix' if res.verified else 'NOT verified'})",
        f"- Harness, held-out stimulus: **{held}**",
        f"- LLM turns: {res.steps}  |  simulations: {res.sim_runs}  |  waveform probes: {res.probes}"
        f"  |  edits: {res.edits}",
        f"- Tokens: {res.input_tokens} in / {res.output_tokens} out  |  cost: {cost}"
        f"  |  wall time: {res.wall_s:.1f}s",
        f"- Stop reason: {res.stop_reason}",
        "",
        "> Root cause, fix summary and lesson below are written by the LLM. Only the verdict lines above",
        "> come from the simulator. Review the patch before applying it.",
        "",
    ]
    if f:
        for key, title in (("symptom", "Symptom"), ("root_cause", "Root cause"), ("fix_summary", "Fix"),
                           ("bug_class", "Bug class"), ("lesson", "Lesson"), ("confidence", "Confidence")):
            if f.get(key):
                lines += [f"## {title}", "", str(f[key]), ""]
    lines += ["## Patch", "", "```diff", res.diff.rstrip() or "(no changes)", "```", ""]
    if res.journal_hits or res.journal_saved:
        lines += ["## Bug journal", "",
                  f"- Retrieved at start: {', '.join(res.journal_hits) or 'none'}",
                  f"- Stored after verification: {res.journal_saved or 'nothing'}", ""]
    lines += ["## Trace", ""]
    for e in res.events:
        if e["type"] == "initial_sim":
            lines += ["### Initial simulation", "", "```", _clip(e["output"], 1500), "```", ""]
        elif e["type"] == "journal_retrieval" and e.get("text"):
            lines += ["### Retrieved journal entries", "", "```", _clip(e["text"], 1500), "```", ""]
        elif e["type"] == "llm_text":
            lines += [f"**[step {e['step']}] LLM:** {_clip(e['text'].strip(), 900)}", ""]
        elif e["type"] == "tool":
            args = {k: _clip(v, 300) for k, v in (e.get("input") or {}).items()}
            lines += [f"**[step {e['step']}] tool `{e['name']}`** `{args}`", "", "```",
                      _clip(e["output"], 1500), "```", ""]
    Path(path).write_text("\n".join(lines))
