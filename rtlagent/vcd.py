"""Minimal dependency-free VCD reader and waveform query.

The point of this module is to let the LLM *ask questions about the waveform*
(which signals, which time window) instead of receiving a multi-megabyte dump.
"""
from __future__ import annotations

import bisect
import fnmatch
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Signal:
    name: str            # full hierarchical name, e.g. tb.dut.count
    width: int
    times: list[int] = field(default_factory=list)
    values: list[str] = field(default_factory=list)   # binary strings / 'x' / real text

    def value_at(self, t: int) -> str:
        """Value holding at time t (after all changes scheduled at t)."""
        i = bisect.bisect_right(self.times, t) - 1
        return self.values[i] if i >= 0 else "x"

    def value_before(self, t: int) -> str:
        """Value holding just before time t (what a flop clocked at t samples)."""
        i = bisect.bisect_left(self.times, t) - 1
        return self.values[i] if i >= 0 else "x"


class VCD:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self.timescale = ""
        self.signals: dict[str, Signal] = {}
        self.end_time = 0
        self._parse()

    # ------------------------------------------------------------------ parsing
    def _parse(self) -> None:
        tokens = Path(self.path).read_text(errors="replace").split()
        by_id: dict[str, list[Signal]] = {}
        scope: list[str] = []
        i, n = 0, len(tokens)
        # header
        while i < n:
            tok = tokens[i]
            if tok == "$scope":
                scope.append(tokens[i + 2])
                i += 4
            elif tok == "$upscope":
                scope.pop()
                i += 2
            elif tok == "$var":
                j = tokens.index("$end", i)
                width, code, ref = int(tokens[i + 2]), tokens[i + 3], tokens[i + 4]
                name = ".".join(scope + [ref])
                if name not in self.signals:
                    sig = Signal(name, width)
                    self.signals[name] = sig
                    by_id.setdefault(code, []).append(sig)
                i = j + 1
            elif tok == "$timescale":
                j = tokens.index("$end", i)
                self.timescale = "".join(tokens[i + 1:j])
                i = j + 1
            elif tok == "$enddefinitions":
                i += 2
                break
            elif tok.startswith("$"):
                i = tokens.index("$end", i) + 1
            else:
                i += 1
        # value changes
        now = 0
        while i < n:
            tok = tokens[i]
            c = tok[0]
            if c == "#":
                now = int(tok[1:])
                self.end_time = max(self.end_time, now)
                i += 1
            elif c in "bBrR":
                val, code = tok[1:].lower(), tokens[i + 1]
                for sig in by_id.get(code, ()):
                    sig.times.append(now)
                    sig.values.append(val)
                i += 2
            elif c in "01xXzZ":
                for sig in by_id.get(tok[1:], ()):
                    sig.times.append(now)
                    sig.values.append(c.lower())
                i += 1
            elif tok == "$comment":
                i = tokens.index("$end", i) + 1
            else:                       # $dumpvars, $end, $dumpall ...
                i += 1

    # ------------------------------------------------------------------ queries
    def find(self, pattern: str) -> list[str]:
        """Names matching a glob pattern, a full name, or a hierarchical suffix."""
        if pattern in self.signals:
            return [pattern]
        names = [s for s in self.signals if fnmatch.fnmatch(s, pattern)]
        if not names:
            names = [s for s in self.signals if s.endswith("." + pattern) or fnmatch.fnmatch(s, "*" + pattern + "*")]
        return sorted(names)

    def list_signals(self, pattern: str = "*", limit: int = 200) -> str:
        names = self.find(pattern)
        lines = [f"{n}  [{self.signals[n].width} bit]" for n in names[:limit]]
        extra = f"\n... {len(names) - limit} more (narrow the pattern)" if len(names) > limit else ""
        return (f"{len(names)} signal(s), timescale {self.timescale}, end time {self.end_time}\n"
                + "\n".join(lines) + extra)

    def probe(
        self,
        signals: list[str],
        t_start: int = 0,
        t_end: int | None = None,
        sample_on: str | None = None,
        radix: str = "hex",
        max_rows: int = 40,
    ) -> str:
        """Table of signal values over a time window.

        sample_on=None  -> one row per time at which any selected signal changes.
        sample_on=<clk> -> one row per rising edge of <clk>; values are those holding
                           just BEFORE the edge, i.e. what the flip-flops sample.
        """
        t_end = self.end_time if t_end is None else t_end
        chosen: list[Signal] = []
        missing: list[str] = []
        for pat in signals:
            hits = self.find(pat)
            if len(hits) == 1 or (hits and pat in self.signals):
                chosen.append(self.signals[hits[0]])
            elif len(hits) > 1:
                return (f"ERROR: '{pat}' is ambiguous: {', '.join(hits[:8])}"
                        f"{' ...' if len(hits) > 8 else ''}. Use the full hierarchical name.")
            else:
                missing.append(pat)
        if missing:
            return f"ERROR: no such signal(s): {', '.join(missing)}. Call list_signals to see what exists."
        if not chosen:
            return "ERROR: no signals selected."

        if sample_on:
            hits = self.find(sample_on)
            if len(hits) != 1:
                return f"ERROR: sample_on='{sample_on}' matched {len(hits)} signals; give one clock name."
            clk = self.signals[hits[0]]
            times = [t for t, v, in zip(clk.times, clk.values) if v == "1" and t_start <= t <= t_end]
            getter = lambda s, t: s.value_before(t)
            note = f"rows = rising edges of {clk.name}; values are those sampled at that edge"
        else:
            tset: set[int] = {t_start}
            for s in chosen:
                lo = bisect.bisect_left(s.times, t_start)
                hi = bisect.bisect_right(s.times, t_end)
                tset.update(s.times[lo:hi])
            times = sorted(tset)
            getter = lambda s, t: s.value_at(t)
            note = "rows = times at which any selected signal changes"

        total = len(times)
        truncated = total > max_rows
        times = times[:max_rows]
        short = [_short(s.name, [c.name for c in chosen]) for s in chosen]
        rows = [["time"] + short]
        for t in times:
            rows.append([str(t)] + [_fmt(getter(s, t), s.width, radix) for s in chosen])
        widths = [max(len(r[c]) for r in rows) for c in range(len(rows[0]))]
        table = "\n".join("  ".join(cell.rjust(w) for cell, w in zip(r, widths)) for r in rows)
        tail = ""
        if truncated:
            tail = (f"\n... {total - max_rows} more row(s) not shown; "
                    f"continue with t_start={times[-1] + 1} or narrow the window.")
        return f"({note}; radix={radix}; timescale {self.timescale})\n{table}{tail}"


def _short(name: str, all_names: list[str]) -> str:
    """Shortest unambiguous hierarchical suffix of `name` among the selected signals."""
    parts = name.split(".")
    for k in range(1, len(parts) + 1):
        cand = ".".join(parts[-k:])
        if sum(1 for n in all_names if n == cand or n.endswith("." + cand)) == 1:
            return cand
    return name


def _fmt(val: str, width: int, radix: str) -> str:
    if width == 1 or val in ("x", "z"):
        return val
    if any(ch in val for ch in "xz"):
        return "b" + val
    try:
        num = int(val, 2)
    except ValueError:
        return val                      # real-valued signal
    if radix == "bin":
        return "b" + val.zfill(width)
    if radix == "dec":
        return str(num)
    if radix == "sdec":
        return str(num - (1 << width) if num >> (width - 1) else num)
    return "h" + format(num, "x").zfill((width + 3) // 4)
