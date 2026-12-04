"""A disposable working copy of the design.

The agent never touches the user's files. All edits happen in a per-run copy;
the result is a unified diff that the user can review and apply.
"""
from __future__ import annotations

import difflib
import glob
import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Project:
    name: str
    root: Path
    rtl: list[str]                       # paths relative to root (editable by the agent)
    tb: list[str]                        # paths relative to root (read-only for the agent)
    rtl_data: list[str] = field(default_factory=list)      # design data, e.g. LUT .mem files (editable)
    data: list[str] = field(default_factory=list)          # test data, e.g. golden vectors (read-only)
    heldout_data: list[str] = field(default_factory=list)  # copied in only for the held-out check
    top: str = "tb"
    spec: str | None = None              # optional design-intent document
    sim_args: list[str] = field(default_factory=list)
    heldout_args: list[list[str]] = field(default_factory=list)
    timeout_s: int = 60

    @staticmethod
    def load(path: str | Path) -> "Project":
        """Load <dir>/project.json (or a json file given directly)."""
        path = Path(path)
        cfg_path = path / "project.json" if path.is_dir() else path
        if not cfg_path.exists():
            raise FileNotFoundError(f"{cfg_path} not found (expected a project.json)")
        cfg = json.loads(cfg_path.read_text())
        root = cfg_path.parent.resolve()

        def expand(patterns: list[str]) -> list[str]:
            out: list[str] = []
            for pat in patterns:
                hits = sorted(glob.glob(str(root / pat)))
                if not hits:
                    raise FileNotFoundError(f"no file matches '{pat}' under {root}")
                out += [str(Path(h).resolve().relative_to(root)) for h in hits]
            return out

        return Project(
            name=cfg.get("name", root.name), root=root,
            rtl=expand(cfg["rtl"]), tb=expand(cfg["tb"]), top=cfg.get("top", "tb"),
            rtl_data=expand(cfg.get("rtl_data", [])), data=expand(cfg.get("data", [])),
            heldout_data=expand(cfg.get("heldout_data", [])),
            spec=cfg.get("spec"), sim_args=cfg.get("sim_args", []),
            heldout_args=cfg.get("heldout_args", []), timeout_s=cfg.get("timeout_s", 60),
        )

    @staticmethod
    def adhoc(rtl: list[str], tb: list[str], top: str = "tb", spec: str | None = None,
              sim_args: list[str] | None = None) -> "Project":
        """Build a project from explicit file lists (no project.json needed)."""
        files = [Path(f).resolve() for f in rtl + tb]
        for f in files:
            if not f.exists():
                raise FileNotFoundError(f)
        root = Path(*_common_parts([f.parent for f in files]))
        rel = lambda f: str(Path(f).resolve().relative_to(root))
        return Project(
            name=root.name, root=root, rtl=[rel(f) for f in rtl], tb=[rel(f) for f in tb], top=top,
            spec=str(Path(spec).resolve()) if spec else None, sim_args=sim_args or [],
        )

    def spec_text(self) -> str:
        if not self.spec:
            return ""
        p = Path(self.spec)
        p = p if p.is_absolute() else self.root / p
        return p.read_text() if p.exists() else ""


def _common_parts(dirs: list[Path]) -> tuple[str, ...]:
    parts = list(dirs[0].parts)
    for d in dirs[1:]:
        k = 0
        while k < min(len(parts), len(d.parts)) and parts[k] == d.parts[k]:
            k += 1
        parts = parts[:k]
    return tuple(parts)


class EditError(Exception):
    pass


class Workspace:
    """Working copy of a project inside a run directory."""

    def __init__(self, project: Project, run_dir: str | Path):
        self.project = project
        self.dir = Path(run_dir) / "work"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.originals: dict[str, str] = {}
        for rel in project.rtl + project.tb + project.rtl_data + project.data:
            dst = self.dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(project.root / rel, dst)
            self.originals[rel] = dst.read_text()
        self.edits = 0

    @property
    def sources(self) -> list[str]:
        """Files handed to the compiler (data files are loaded by the design at run time)."""
        return self.project.rtl + self.project.tb

    @property
    def editable(self) -> list[str]:
        return self.project.rtl + self.project.rtl_data

    def role(self, rel: str) -> str:
        p = self.project
        if rel in p.rtl:
            return "RTL, editable"
        if rel in p.rtl_data:
            return "design data, editable"
        if rel in p.data:
            return "test data, read-only"
        return "testbench, read-only"

    def add_heldout_data(self) -> None:
        """Bring in data the LLM must not see before it has finished (held-out vectors)."""
        for rel in self.project.heldout_data:
            dst = self.dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.project.root / rel, dst)

    def _resolve(self, rel: str) -> str:
        rel = rel.strip().lstrip("./")
        if rel in self.originals:
            return rel
        hits = [f for f in self.originals if f.endswith("/" + rel) or Path(f).name == rel]
        if len(hits) == 1:
            return hits[0]
        raise EditError(f"unknown file '{rel}'. Files: {', '.join(self.originals)}")

    def read(self, rel: str, start: int | None = None, end: int | None = None) -> str:
        rel = self._resolve(rel)
        lines = (self.dir / rel).read_text().splitlines()
        lo = max(1, start or 1)
        hi = min(len(lines), end or len(lines))
        body = "\n".join(f"{i:4d}  {lines[i - 1]}" for i in range(lo, hi + 1))
        if end is None and hi - lo + 1 > 400:          # long data files: page through them
            hi = lo + 399
            body = "\n".join(f"{i:4d}  {lines[i - 1]}" for i in range(lo, hi + 1))
            body += f"\n... (showing 400 lines; pass start_line/end_line for other parts)"
        return f"{rel} ({self.role(rel)}; lines {lo}-{hi} of {len(lines)})\n{body}"

    def raw(self, rel: str) -> str:
        return (self.dir / self._resolve(rel)).read_text()

    def edit(self, rel: str, old_text: str, new_text: str) -> str:
        rel = self._resolve(rel)
        if rel not in self.editable:
            raise EditError(
                f"{rel} is part of the testbench / test data and is read-only. If you believe the testbench "
                f"or the spec is wrong, call finish with status='testbench_suspect' and explain."
            )
        path = self.dir / rel
        text = path.read_text()
        count = text.count(old_text)
        if count == 0:
            # tolerate differences in trailing whitespace / indentation of the quoted block
            fixed = _fuzzy_replace(text, old_text, new_text)
            if fixed is None:
                raise EditError("old_text not found in the file. Re-read the file and quote it exactly.")
            path.write_text(fixed)
        elif count > 1:
            raise EditError(f"old_text occurs {count} times; include more surrounding lines to make it unique.")
        else:
            path.write_text(text.replace(old_text, new_text, 1))
        self.edits += 1
        return f"edited {rel} ({len(old_text.splitlines())} line(s) -> {len(new_text.splitlines())} line(s))"

    def diff(self) -> str:
        chunks = []
        for rel, orig in self.originals.items():
            cur = (self.dir / rel).read_text()
            if cur != orig:
                chunks += difflib.unified_diff(
                    orig.splitlines(keepends=True), cur.splitlines(keepends=True),
                    fromfile=f"a/{rel}", tofile=f"b/{rel}")
        return "".join(chunks)

    def changed_files(self) -> list[str]:
        return [rel for rel, orig in self.originals.items() if (self.dir / rel).read_text() != orig]

    def apply_back(self) -> list[str]:
        """Copy modified RTL back into the user's project (keeps a .orig backup)."""
        done = []
        for rel in self.changed_files():
            dst = self.project.root / rel
            shutil.copyfile(dst, str(dst) + ".orig")
            shutil.copyfile(self.dir / rel, dst)
            done.append(rel)
        return done


def _fuzzy_replace(text: str, old: str, new: str) -> str | None:
    """Match `old` ignoring leading/trailing whitespace on each line; must be unique."""
    lines = text.splitlines(keepends=True)
    want = [ln.strip() for ln in old.strip("\n").splitlines()]
    if not want:
        return None
    hits = [i for i in range(len(lines) - len(want) + 1)
            if [ln.strip() for ln in lines[i:i + len(want)]] == want]
    if len(hits) != 1:
        return None
    i = hits[0]
    replacement = new if new.endswith("\n") or not new else new + "\n"
    return "".join(lines[:i]) + replacement + "".join(lines[i + len(want):])
