"""
runner.py — run external tools / slow functions with a live spinner

• Output is streamed line-by-line, so partial results survive a timeout.
• Ctrl+C cancels the running tool only (not the whole app) and keeps
  whatever was collected so far.
• The child runs in its own session so Ctrl+C never leaves orphans or
  garbles the terminal.
"""

import os
import re
import signal
import subprocess
import threading
import time
from dataclasses import dataclass, field

from rich.console import Console
from rich.live import Live
from rich.text import Text

console = Console()

FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


@dataclass
class ToolResult:
    cmd: list
    returncode: int | None = None
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    cancelled: bool = False
    elapsed: float = 0.0
    lines: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out and not self.cancelled

    @property
    def partial(self) -> bool:
        return self.timed_out or self.cancelled


def _kill(proc: subprocess.Popen):
    """Terminate the child's whole process group, escalating to SIGKILL."""
    try:
        pgid = os.getpgid(proc.pid)
    except (ProcessLookupError, OSError):
        return
    for sig, wait in ((signal.SIGTERM, 3), (signal.SIGKILL, 2)):
        try:
            os.killpg(pgid, sig)
        except (ProcessLookupError, OSError):
            return
        try:
            proc.wait(timeout=wait)
            return
        except subprocess.TimeoutExpired:
            continue


def _status(label: str, i: int, start: float, timeout: int, hits: int | None, last: str) -> Text:
    elapsed = int(time.monotonic() - start)
    t = Text.assemble(
        (f"  {FRAMES[i % len(FRAMES)]} ", "cyan"),
        (label, "dim"),
        (f"  {elapsed}s/{timeout}s", "dim"),
    )
    if hits is not None:
        t.append(f"  · {hits} found", "green")
    if last:
        t.append(f"\n    {last[:90]}", "dim italic")
    return t


def run_tool(
    cmd: list,
    timeout: int,
    label: str,
    cwd: str | None = None,
    env: dict | None = None,
    hit_pattern: str | None = None,
) -> ToolResult:
    """
    Run a subprocess with a live spinner. Never raises TimeoutExpired —
    check result.timed_out / result.cancelled instead.
    Raises FileNotFoundError if the binary does not exist.
    """
    full_env = {**os.environ, "PYTHONUNBUFFERED": "1", "NO_COLOR": "1", **(env or {})}
    res = ToolResult(cmd=cmd)
    out_lines: list[str] = []
    err_lines: list[str] = []
    hit_re = re.compile(hit_pattern) if hit_pattern else None
    hits = [0]
    last = [""]

    proc = subprocess.Popen(
        cmd, cwd=cwd, env=full_env,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, bufsize=1, errors="replace",
        start_new_session=True,
    )

    def _reader(stream, sink, track):
        for line in iter(stream.readline, ""):
            sink.append(line)
            if track:
                clean = line.strip()
                if clean:
                    last[0] = clean
                if hit_re and hit_re.search(line):
                    hits[0] += 1
        stream.close()

    readers = [
        threading.Thread(target=_reader, args=(proc.stdout, out_lines, True), daemon=True),
        threading.Thread(target=_reader, args=(proc.stderr, err_lines, False), daemon=True),
    ]
    for r in readers:
        r.start()

    start = time.monotonic()
    i = 0
    try:
        with Live(console=console, refresh_per_second=10, transient=True) as live:
            while proc.poll() is None:
                if time.monotonic() - start > timeout:
                    res.timed_out = True
                    _kill(proc)
                    break
                live.update(_status(label, i, start, timeout,
                                    hits[0] if hit_re else None, last[0]))
                time.sleep(0.1)
                i += 1
    except KeyboardInterrupt:
        res.cancelled = True
        _kill(proc)

    for r in readers:
        r.join(timeout=2)

    res.returncode = proc.returncode
    res.stdout = "".join(out_lines)
    res.stderr = "".join(err_lines)
    res.lines = out_lines
    res.elapsed = time.monotonic() - start

    if res.timed_out:
        console.print(f"  [yellow]⚠ Timed out after {timeout}s — keeping partial results[/yellow]")
    elif res.cancelled:
        console.print("  [yellow]⚠ Cancelled — keeping partial results[/yellow]")
    return res


def run_fn(fn, label: str, *args, **kwargs):
    """
    Run a Python callable in a worker thread with a spinner.
    Ctrl+C abandons the wait and returns None. Exceptions are re-raised.
    """
    box = {"result": None, "error": None}

    def _target():
        try:
            box["result"] = fn(*args, **kwargs)
        except BaseException as e:  # noqa: BLE001 — re-raised below
            box["error"] = e

    t = threading.Thread(target=_target, daemon=True)
    t.start()
    start = time.monotonic()
    i = 0
    try:
        with Live(console=console, refresh_per_second=10, transient=True) as live:
            while t.is_alive():
                elapsed = int(time.monotonic() - start)
                live.update(Text.assemble(
                    (f"  {FRAMES[i % len(FRAMES)]} ", "cyan"), (label, "dim"), (f"  {elapsed}s", "dim"),
                ))
                t.join(0.1)
                i += 1
    except KeyboardInterrupt:
        console.print("  [yellow]⚠ Cancelled[/yellow]")
        return None

    if box["error"]:
        raise box["error"]
    return box["result"]


def explain_failure(tool: str, res: ToolResult):
    """Print the tail of stderr when a tool exits non-zero, so failures aren't silent."""
    if res.returncode in (0, None) or res.partial:
        return
    tail = (res.stderr or res.stdout).strip().splitlines()[-6:]
    console.print(f"  [red]{tool} exited with code {res.returncode}[/red]")
    for line in tail:
        console.print(f"    [dim]{line[:140]}[/dim]")
    joined = "\n".join(tail)
    m = re.search(r"No module named '([^']+)'", joined)
    if m:
        console.print(f"  [yellow]Missing Python module '{m.group(1)}' — try: python osint-dossier.py --update[/yellow]")
