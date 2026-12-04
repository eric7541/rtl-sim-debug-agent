"""Command line interface:  python -m rtlagent <command> ..."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import __version__
from .agent import Console, run_agent
from .baseline import run_baseline
from .evalbench import MODES, run_eval, selfcheck
from .journal import DEFAULT_PATH, Journal
from .llm import DEFAULT_MODEL, AnthropicLLM
from .simulator import SimulatorNotFound, run_sim
from .workspace import Project, Workspace


def _project(args) -> Project:
    if args.project:
        return Project.load(args.project)
    if not (args.rtl and args.tb):
        sys.exit("give a project directory (with project.json) or both --rtl and --tb")
    return Project.adhoc(args.rtl, args.tb, top=args.top, spec=args.spec, sim_args=args.plusarg or [])


def _add_project_args(p):
    p.add_argument("project", nargs="?", help="directory containing project.json")
    p.add_argument("--rtl", nargs="+", help="RTL files (editable by the agent)")
    p.add_argument("--tb", nargs="+", help="testbench files (read-only)")
    p.add_argument("--top", default="tb", help="top module of the testbench (default: tb)")
    p.add_argument("--spec", help="optional design-intent text/markdown file")
    p.add_argument("--plusarg", action="append", help="simulator plusarg, e.g. --plusarg +seed=3")


def _run_dir(base: str, name: str, mode: str) -> Path:
    return Path(base) / f"{time.strftime('%Y%m%d_%H%M%S')}_{name}_{mode}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rtlagent", description="LLM agent that debugs failing RTL simulations.")
    ap.add_argument("--version", action="version", version=__version__)
    ap.add_argument("--no-color", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("debug", help="closed-loop debugging session (the main command)")
    _add_project_args(d)
    d.add_argument("--model", default=DEFAULT_MODEL)
    d.add_argument("--max-steps", type=int, default=20, help="maximum LLM turns (default 20)")
    d.add_argument("--no-waveform", action="store_true", help="ablation: hide the waveform tools")
    d.add_argument("--journal", default=str(DEFAULT_PATH), help="bug journal file")
    d.add_argument("--no-journal", action="store_true")
    d.add_argument("--apply", action="store_true", help="after a verified fix, offer to patch the real files")
    d.add_argument("--runs", default="runs", help="directory for run artefacts")

    b = sub.add_parser("baseline", help="one-shot fix without tools (chatbot-style reference)")
    _add_project_args(b)
    b.add_argument("--model", default=DEFAULT_MODEL)
    b.add_argument("--runs", default="runs")

    s = sub.add_parser("sim", help="just compile and run the testbench (no LLM)")
    _add_project_args(s)

    e = sub.add_parser("eval", help="run the benchmark over a directory of example projects")
    e.add_argument("examples", nargs="?", default="examples")
    e.add_argument("--model", default=DEFAULT_MODEL)
    e.add_argument("--modes", default=",".join(MODES), help=f"comma list of {MODES}")
    e.add_argument("--trials", type=int, default=1)
    e.add_argument("--only", nargs="*", help="substring filter on case names")
    e.add_argument("--max-steps", type=int, default=20)
    e.add_argument("--out", default=None, help="output directory (default results/eval_<time>)")

    c = sub.add_parser("selfcheck", help="verify the benchmark itself: buggy fails, golden passes (no LLM)")
    c.add_argument("examples", nargs="?", default="examples")

    j = sub.add_parser("journal", help="inspect the bug journal")
    j.add_argument("action", choices=["list", "search", "path"])
    j.add_argument("query", nargs="?", default="")
    j.add_argument("--journal", default=str(DEFAULT_PATH))

    args = ap.parse_args(argv)
    log = Console(color=not args.no_color and sys.stdout.isatty())

    try:
        if args.cmd == "selfcheck":
            return 0 if selfcheck(args.examples, log) else 1

        if args.cmd == "journal":
            jr = Journal(args.journal)
            if args.action == "path":
                print(jr.path)
            elif args.action == "list":
                for en in jr.entries():
                    print(f"[{en.get('id')}] {en.get('ts')}  {en.get('project')}  class={en.get('bug_class')}\n"
                          f"    lesson: {en.get('lesson')}")
                print(f"{len(jr.entries())} entr(y/ies) in {jr.path}")
            else:
                print(Journal.render(jr.search(args.query)))
            return 0

        if args.cmd == "sim":
            p = _project(args)
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                ws = Workspace(p, tmp)
                r = run_sim(ws.dir, ws.sources, p.top, p.sim_args, p.timeout_s)
            print(r.summary(6000))
            return 0 if r.passed else 1

        if args.cmd == "eval":
            llm = AnthropicLLM(args.model)
            modes = [m.strip() for m in args.modes.split(",") if m.strip()]
            bad = [m for m in modes if m not in MODES]
            if bad:
                sys.exit(f"unknown mode(s) {bad}; choose from {MODES}")
            out = args.out or f"results/eval_{time.strftime('%Y%m%d_%H%M%S')}"
            log(f"== benchmark: model={llm.model} modes={modes} trials={args.trials} -> {out} ==", "bold")
            run_eval(args.examples, llm, out, modes, args.trials, args.only, args.max_steps, log)
            log(f"\nartefacts written to {out}/ (summary.md, results.json, one folder per run)", "bold")
            return 0

        p = _project(args)
        llm = AnthropicLLM(args.model)
        if args.cmd == "baseline":
            r = run_baseline(p, llm, _run_dir(args.runs, p.name, "baseline"), log)
        else:
            journal = None if args.no_journal else Journal(args.journal)
            r = run_agent(p, llm, _run_dir(args.runs, p.name, "agent"), journal,
                          max_steps=args.max_steps, use_waveform=not args.no_waveform, log=log)
        log("\n== summary ==", "bold")
        cost = "" if r.cost_usd is None else f", est. cost ${r.cost_usd:.3f}"
        log(f"  {r.steps} LLM turn(s), {r.sim_runs} simulation(s), {r.probes} waveform probe(s), "
            f"{r.input_tokens}+{r.output_tokens} tokens{cost}, {r.wall_s:.0f}s")
        if r.diff:
            log("  patch:", "bold")
            print(r.diff)
        log(f"  report: {r.run_dir}/report.md", "bold")
        if args.cmd == "debug" and args.apply and r.verified and r.heldout_ok is not False:
            ans = input("Apply this patch to your project files? [y/N] ").strip().lower()
            if ans == "y":
                ws = Workspace.__new__(Workspace)          # re-open the existing working copy
                ws.project, ws.dir = p, Path(r.run_dir) / "work"
                ws.originals = {rel: (p.root / rel).read_text() for rel in p.rtl + p.rtl_data + p.tb}
                done = ws.apply_back()
                log(f"  patched: {', '.join(done)} (backups saved as *.orig)", "green")
        return 0 if r.verified else 2
    except SimulatorNotFound as exc:
        sys.exit(str(exc))
    except FileNotFoundError as exc:
        sys.exit(f"file not found: {exc}")
    except KeyboardInterrupt:
        sys.exit("\ninterrupted")


if __name__ == "__main__":
    raise SystemExit(main())
