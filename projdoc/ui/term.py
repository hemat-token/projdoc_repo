"""Tampilan terminal: banner, runbook per tahap (Step), progress bar, spinner (Term)."""
from __future__ import annotations

import atexit
import os
import shutil
import sys
import textwrap
import threading
import time

from ..i18n import t
from ..utils import fmt_dur, fmt_num


class Step:
    """Satu tahap runbook. Dipakai lewat `with ui.step("Judul", total=N) as st:`."""

    def __init__(self, ui, label, total=0):
        self.ui = ui
        self.label = label
        self.total = total
        self.done = 0
        self.detail = ""
        self.result = ""
        self.idx = 0
        self.t0 = 0.0
        self.last_pct = 0

    def update(self, done=None, total=None, detail=None):
        if done is not None:
            self.done = done
        if total is not None:
            self.total = total
        if detail is not None:
            self.detail = detail
        self.ui._tick(self)

    def note(self, text):
        self.result = text

    def __enter__(self):
        self.ui._begin(self)
        return self

    def __exit__(self, et, ev, tb):
        self.ui._end(self, ok=et is None)
        return False


class Term:
    def __init__(self, total_steps, quiet=False, plain=False):
        self.out = sys.stderr
        self.total = total_steps
        self.quiet = quiet
        self.t0 = time.monotonic()
        self.idx = 0
        self._cur = None
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        tty = bool(getattr(self.out, "isatty", lambda: False)())
        self.anim = tty and not plain and os.environ.get("TERM") != "dumb"
        self.color = self.anim and "NO_COLOR" not in os.environ
        if self.anim and os.name == "nt":
            os.system("")  # aktifkan kode ANSI di konsol Windows 10+
        enc = (getattr(self.out, "encoding", None) or "").lower()
        if "utf" not in enc:
            try:
                self.out.reconfigure(encoding="utf-8", errors="replace")
                enc = "utf-8"
            except Exception:
                pass
        if "utf" in enc:
            self.frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
            self.g = dict(ok="✔", fail="✘", full="█", empty="░", sep="─", dot="·", cut="…", warn="!")
        else:
            self.frames = "|/-\\"
            self.g = dict(ok="+", fail="x", full="#", empty="-", sep="-", dot=".", cut="...", warn="!")
        atexit.register(self.close)

    # -- util ---------------------------------------------------------------- #
    def _c(self, text, code):
        return f"\033[{code}m{text}\033[0m" if (self.color and code) else text

    def _w(self, s):
        with self._lock:
            self.out.write(s)
            self.out.flush()

    def _width(self):
        return max(shutil.get_terminal_size((100, 24)).columns - 1, 50)

    def close(self):
        if self.anim:
            self._w("\033[?25h")

    # -- blok statis --------------------------------------------------------- #
    def banner(self, version, rows):
        if self.quiet:
            return
        s = self.g["sep"]
        w = min(self._width(), 64)
        self._w("\n  " + self._c(f"projdoc v{version}", "1;36")
                + self._c("  " + s + "  " + t("cli.tagline"), "2") + "\n")
        self._w("  " + self._c(s * (w - 2), "2") + "\n")
        for k, v in rows:
            self._w("  " + self._c(k.ljust(8), "2") + ": " + v + "\n")
        self._w("\n")

    def warn(self, msg):
        if self.quiet:
            return
        self._w(("\r\033[K" if self.anim else "") + "  " + self._c(self.g["warn"] + " " + msg, "33") + "\n")

    def summary(self, rows, warnings=(), hint=None, examples=(), help_rows=()):
        if self.quiet:
            return
        s = self.g["sep"]
        w = min(self._width(), 64)
        self._w("\n  " + self._c(s * (w - 2), "2") + "\n")
        self._w("  " + self._c(self.g["ok"] + t("ui.done") + fmt_dur(time.monotonic() - self.t0), "1;32") + "\n\n")
        for k, v in rows:
            self._w("    " + self._c(k.ljust(12), "2") + ": " + v + "\n")
        for wmsg in warnings:
            self._w("\n  " + self._c(self.g["warn"] + " " + wmsg, "33"))
        if warnings:
            self._w("\n")
        if hint:
            self._w("\n  " + self._c(t("ui.next"), "2") + "\n    " + hint + "\n")
        if examples:
            self._w("\n  " + self._c(t("ui.examples"), "1") + "\n")
            for cmd, desc in examples:
                self._w("    " + self._c(cmd, "36") + "\n")
                self._w("      " + self._c(desc, "2") + "\n")
        if help_rows:
            self._w("\n  " + self._c(t("ui.options"), "1") + "\n")
            col = min(max(len(a) for a, _ in help_rows), 30) + 2
            room = max(w + 8 - 4 - col, 24)
            for flag, desc in help_rows:
                lines = textwrap.wrap(desc, room) or [""]
                self._w("    " + self._c(flag.ljust(col), "36") + lines[0] + "\n")
                for extra in lines[1:]:
                    self._w("    " + " " * col + extra + "\n")
        self._w("\n")

    # -- runbook ------------------------------------------------------------- #
    def step(self, label, total=0):
        return Step(self, label, total)

    def _begin(self, st):
        self.idx += 1
        st.idx = self.idx
        st.t0 = time.monotonic()
        self._cur = st
        if self.quiet:
            return
        if self.anim:
            self._w("\033[?25l")
            self._draw(0)
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        else:
            self._w(f"  [{st.idx}/{self.total}] {st.label} ...\n")

    def _loop(self):
        frame = 0
        while not self._stop.wait(0.09):
            frame += 1
            self._draw(frame)

    def _tick(self, st):
        # Mode non-terminal: catat progres tiap 25% supaya log tidak terlihat "diam".
        if self.quiet or self.anim or not st.total:
            return
        pct = int(st.done * 100 / st.total) // 25 * 25
        if 0 < pct < 100 and pct > st.last_pct:
            st.last_pct = pct
            self._w(f"        {pct}%  ({fmt_num(st.done)}/{fmt_num(st.total)})\n")

    def _draw(self, frame):
        st = self._cur
        if st is None:
            return
        w = self._width()
        now = time.monotonic() - st.t0
        head = f"  [{st.idx}/{self.total}] "
        spin = self.frames[frame % len(self.frames)]
        pieces = [(head, "2"), (spin + " ", "36"), (st.label, "1")]
        used = len(head) + 2 + len(st.label)
        if st.total:
            frac = min(max(st.done / st.total, 0.0), 1.0)
            n = 18 if w >= 90 else 10
            fill = int(frac * n)
            bar = self.g["full"] * fill + self.g["empty"] * (n - fill)
            stat = f" {int(frac * 100):3d}%  {fmt_num(st.done)}/{fmt_num(st.total)}"
            pieces += [("  ", ""), (bar, "32"), (stat, "")]
            used += 2 + n + len(stat)
            if w >= 80 and st.done and frac < 1 and now > 1.5:
                e = f"  ETA {fmt_dur(now / frac * (1 - frac))}"
                pieces.append((e, "2"))
                used += len(e)
        tail = "  " + fmt_dur(now)
        room = w - used - len(tail) - 2
        if st.detail and room > 8:
            d = st.detail if len(st.detail) <= room else self.g["cut"] + st.detail[-(room - len(self.g["cut"])):]
            pieces.append(("  " + d, "2"))
            used += 2 + len(d)
        pad = max(w - used - len(tail), 0)
        line = "".join(self._c(t, c) for t, c in pieces) + " " * pad + self._c(tail, "2")
        self._w("\r" + line + "\033[K")

    def _end(self, st, ok):
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
            self._thread = None
        self._cur = None
        if self.quiet:
            return
        dur = fmt_dur(time.monotonic() - st.t0)
        head = f"  [{st.idx}/{self.total}] "
        label = st.label.ljust(24)
        note = st.result if ok else "gagal"
        mark = self._c(self.g["ok"], "32") if ok else self._c(self.g["fail"], "31")
        width = min(self._width(), 88)
        pad = max(width - len(head) - 2 - len(label) - 2 - len(note) - len(dur), 2)
        line = (self._c(head, "2") + mark + " " + self._c(label, "1" if ok else "1;31") + "  "
                + self._c(note, "" if ok else "31") + " " * pad + self._c(dur, "2"))
        self._w(("\r\033[K" if self.anim else "") + line + "\n" + ("\033[?25h" if self.anim else ""))
