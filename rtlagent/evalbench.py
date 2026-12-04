"""Benchmark: agent vs. agent without waveform access vs. one-shot baseline."""
from __future__ import annotations

import json
import time
from pathlib import Path

from .agent import Console, run_agent
from .baseline import run_baseline
from .simulator import run_sim
from .workspace import Project, Workspace

MODES = ("agent", "agent-nowave", "baseline")


def find_projects(examples_dir: str | Path, only: list[str] | None = None) -> list[Project]:
    projects = []
    for cfg in sorted(Path(examples_dir).glob("*/project.json")):
        if only and not any(o in cfg.parent.name for o in only):
            continue
        projects.append(Project.load(cfg.parent))
    return projects


def selfcheck(examples_dir: str | Path, log: Console | None = None) -> bool:
    """No LLM involved: every buggy design must fail, every golden design must pass
    (visible and held-out stimulus). Guards against a broken benchmark."""
    import shutil
    import tempfile
    log = log or Console()
    all_ok = True
    for p in find_projects(examples_dir):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Workspace(p, tmp)
            buggy = run_sim(ws.dir, ws.sources, p.top, p.sim_args + ["+novcd"], p.timeout_s)
            golden_dir = p.root / "golden"
            for rel in p.rtl + p.rtl_data:
                g = golden_dir / Path(rel).name
                if g.exists():
                    shutil.copyfile(g, ws.dir / rel)
            ws.add_heldout_data()
            runs = [p.sim_args] + p.heldout_args
            golden = [run_sim(ws.dir, ws.sources, p.top, list(a) + ["+novcd"], p.timeout_s).passed for a in runs]
        ok = (buggy.verdict == "FAIL") and all(golden)
        all_ok &= ok
        log(f"  {p.name:22s} buggy: {buggy.verdict:5s}  golden: {sum(golden)}/{len(golden)} pass"
            f"   {'ok' if ok else 'BROKEN'}", "green" if ok else "red")
    return all_ok


def run_eval(examples_dir, llm, out_dir, modes=MODES, trials=1, only=None, max_steps=20,
             log: Console | None = None) -> dict:
    log = log or Console()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    quiet = Console(enabled=False)
    rows = []
    for p in find_projects(examples_dir, only):
        for mode in modes:
            for t in range(trials):
                run_dir = out_dir / f"{p.name}__{mode}__t{t}"
                t0 = time.time()
                try:
                    if mode == "baseline":
                        r = run_baseline(p, llm, run_dir, log=quiet)
                    else:
                        # the journal is switched off here so that cases cannot leak into each other
                        r = run_agent(p, llm, run_dir, journal=None, max_steps=max_steps,
                                      use_waveform=(mode == "agent"), log=quiet)
                    row = r.to_json()
                    row.pop("events", None)
                except Exception as exc:        # keep going; record the failure
                    row = {"project": p.name, "mode": mode, "error": f"{type(exc).__name__}: {exc}",
                           "verified": False, "heldout_ok": None, "wall_s": time.time() - t0}
                row["trial"] = t
                rows.append(row)
                held = row.get("heldout_ok")
                log(f"  {p.name:22s} {mode:13s} t{t}  visible={'PASS' if row.get('verified') else 'FAIL'}"
                    f"  heldout={'-' if held is None else ('PASS' if held else 'FAIL')}"
                    f"  turns={row.get('steps', '-')}  sims={row.get('sim_runs', '-')}"
                    f"  probes={row.get('probes', '-')}  {row.get('wall_s', 0):.0f}s"
                    + (f"  ERROR {row['error']}" if row.get("error") else ""),
                    "green" if row.get("verified") and held is not False else "red")
                (out_dir / "results.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False))
    summary = summarise(rows, modes)
    md = render_markdown(rows, summary, getattr(llm, "model", "?"), trials)
    (out_dir / "summary.md").write_text(md)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    log("\n" + md)
    return summary


def summarise(rows: list[dict], modes) -> dict:
    out = {}
    for mode in modes:
        rs = [r for r in rows if r["mode"] == mode]
        if not rs:
            continue
        n = len(rs)
        mean = lambda key: round(sum((r.get(key) or 0) for r in rs) / n, 2)
        costs = [r.get("cost_usd") for r in rs]
        out[mode] = {
            "runs": n,
            "visible_pass": sum(1 for r in rs if r.get("verified")),
            "heldout_pass": sum(1 for r in rs if r.get("verified") and r.get("heldout_ok")),
            "errors": sum(1 for r in rs if r.get("error")),
            "mean_llm_turns": mean("steps"),
            "mean_sim_runs": mean("sim_runs"),
            "mean_probes": mean("probes"),
            "mean_input_tokens": mean("input_tokens"),
            "mean_output_tokens": mean("output_tokens"),
            "mean_wall_s": mean("wall_s"),
            "total_cost_usd": None if any(c is None for c in costs) else round(sum(costs), 4),
        }
    return out


def render_markdown(rows, summary, model, trials) -> str:
    lines = [f"# Benchmark summary", "", f"Model: `{model}`, trials per case: {trials}. "
             "'visible' = the testbench the LLM saw; 'held-out' = same testbench with unseen seeds (10x longer) or unseen vector sets.", "",
             "| mode | runs | visible pass | held-out pass | LLM turns | sim runs | probes | tokens in/out | wall s | cost $ |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for mode, s in summary.items():
        lines.append(
            f"| {mode} | {s['runs']} | {s['visible_pass']}/{s['runs']} | {s['heldout_pass']}/{s['runs']} | "
            f"{s['mean_llm_turns']} | {s['mean_sim_runs']} | {s['mean_probes']} | "
            f"{s['mean_input_tokens']:.0f}/{s['mean_output_tokens']:.0f} | {s['mean_wall_s']} | "
            f"{s['total_cost_usd'] if s['total_cost_usd'] is not None else 'n/a'} |")
    lines += ["", "## Per case", "",
              "| case | mode | trial | visible | held-out | turns | sims | probes | stop | wall s |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        held = r.get("heldout_ok")
        lines.append(
            f"| {r['project']} | {r['mode']} | {r.get('trial', 0)} | {'PASS' if r.get('verified') else 'FAIL'} | "
            f"{'-' if held is None else ('PASS' if held else 'FAIL')} | {r.get('steps', '-')} | "
            f"{r.get('sim_runs', '-')} | {r.get('probes', '-')} | {r.get('stop_reason', r.get('error', ''))} | "
            f"{r.get('wall_s', 0):.0f} |")
    return "\n".join(lines) + "\n"
