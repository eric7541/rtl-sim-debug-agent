"""Thin wrapper around Icarus Verilog (iverilog + vvp).

The harness, not the LLM, decides whether a simulation passed: the verdict is
derived from the simulator output with regular expressions.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PASS_RE = r"TEST PASSED|ALL TESTS PASSED"
DEFAULT_FAIL_RE = r"TEST FAILED|\[FAIL\]|\bFATAL\b|\bERROR\b|Assertion.*failed"


class SimulatorNotFound(RuntimeError):
    pass


def find_tool(name: str) -> str:
    """Locate iverilog / vvp. IVERILOG and VVP environment variables override PATH."""
    env = os.environ.get(name.upper())
    if env and Path(env).exists():
        return env
    path = shutil.which(name)
    if not path:
        raise SimulatorNotFound(
            f"'{name}' not found. Install Icarus Verilog (apt install iverilog / "
            f"brew install icarus-verilog / conda install -c conda-forge iverilog) "
            f"or set the {name.upper()} environment variable."
        )
    return path


@dataclass
class SimResult:
    verdict: str                 # PASS | FAIL | COMPILE_ERROR | TIMEOUT | NO_VERDICT
    compile_log: str = ""
    output: str = ""
    wall_s: float = 0.0
    vcd_path: str | None = None
    fail_lines: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.verdict == "PASS"

    def summary(self, max_chars: int = 3500) -> str:
        """Compact text for the LLM: verdict, compiler messages, first failures, tail."""
        parts = [f"VERDICT: {self.verdict}  (wall {self.wall_s:.2f}s)"]
        if self.compile_log.strip():
            parts.append("--- compiler messages ---\n" + _clip(self.compile_log.strip(), 1500))
        if self.output.strip():
            parts.append("--- simulation output ---\n" + _clip(self.output.strip(), max_chars))
        return "\n".join(parts)


def _clip(text: str, limit: int) -> str:
    """Keep the head and the tail of a long text (first failures + final verdict)."""
    if len(text) <= limit:
        return text
    head = text[: int(limit * 0.65)]
    tail = text[-int(limit * 0.30):]
    return f"{head}\n... [{len(text) - len(head) - len(tail)} chars omitted] ...\n{tail}"


def run_sim(
    workdir: str | Path,
    sources: list[str],
    top: str = "tb",
    plusargs: list[str] | None = None,
    timeout_s: int = 60,
    pass_re: str = DEFAULT_PASS_RE,
    fail_re: str = DEFAULT_FAIL_RE,
    out_name: str = "sim.vvp",
) -> SimResult:
    """Compile `sources` (paths relative to workdir) and run the simulation."""
    workdir = Path(workdir)
    iverilog, vvp = find_tool("iverilog"), find_tool("vvp")
    t0 = time.time()
    vcd = workdir / "dump.vcd"
    if vcd.exists():
        vcd.unlink()

    cmd = [iverilog, "-g2012", "-Wall", "-Wno-timescale", "-o", out_name, "-s", top, *sources]
    try:
        comp = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return SimResult("TIMEOUT", compile_log="compiler timed out", wall_s=time.time() - t0)
    compile_log = (comp.stdout + comp.stderr).strip()
    if comp.returncode != 0:
        return SimResult("COMPILE_ERROR", compile_log=compile_log, wall_s=time.time() - t0)

    try:
        run = subprocess.run(
            [vvp, "-n", out_name, *(plusargs or [])],
            cwd=workdir, capture_output=True, text=True, timeout=timeout_s,
        )
        output = run.stdout + run.stderr
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or b"").decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        output += f"\n[harness] simulation killed after {timeout_s}s (possible hang / deadlock)"
        timed_out = True

    # iverilog prints an informational line when the VCD is opened; it is not a failure.
    lines = [ln for ln in output.splitlines() if not ln.startswith("VCD info:")]
    output = "\n".join(lines)
    fail_lines = [ln for ln in lines if re.search(fail_re, ln)]
    if timed_out:
        verdict = "TIMEOUT"
    elif fail_lines:
        verdict = "FAIL"
    elif re.search(pass_re, output):
        verdict = "PASS"
    else:
        verdict = "NO_VERDICT"
    return SimResult(
        verdict, compile_log=compile_log, output=output, wall_s=time.time() - t0,
        vcd_path=str(vcd) if vcd.exists() else None, fail_lines=fail_lines,
    )
