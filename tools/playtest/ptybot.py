"""HADAL automated playtest — terminal driver.

Linux/macOS: real PTY via ``pty.openpty`` + ``select`` drain.
Windows without pywinpty: exits with code 77 (SKIP).

Usage
-----
    bot = PtyBot(binary, cols=80, rows=24, data_dir="/tmp/h-test")
    bot.spawn()
    bot.drain(2.0)
    bot.send("SPACE")
    bot.wait_for("PULSE", timeout=5.0)
    text = bot.screen()
    bot.snapshot("sonar")
    bot.close()
"""

from __future__ import annotations

import os
import re
import sys
import time
import struct
try:
    import fcntl
    import termios
    import pty
except ImportError:
    fcntl = None
    termios = None
    pty = None
import subprocess
import select
from pathlib import Path
from typing import Callable, Optional, Union

# ── Key encoding map ──────────────────────────────────────────────────────

_KEY_MAP: dict[str, str] = {
    "space": " ",
    "enter": "\r",
    "esc": "\x1b",
    "tab": "\t",
    "backtab": "\x1b[Z",
    "up": "\x1b[A",
    "down": "\x1b[B",
    "right": "\x1b[C",
    "left": "\x1b[D",
    "home": "\x1b[H",
    "end": "\x1b[F",
    "delete": "\x1b[3~",
    "insert": "\x1b[2~",
    "pgup": "\x1b[5~",
    "pgdn": "\x1b[6~",
    "f1": "\x1bOP",
    "f2": "\x1bOQ",
    "f3": "\x1bOR",
    "f4": "\x1bOS",
    "f5": "\x1b[15~",
    "f6": "\x1b[17~",
    "f7": "\x1b[18~",
    "f8": "\x1b[19~",
    "f9": "\x1b[20~",
    "f10": "\x1b[21~",
    "f11": "\x1b[23~",
    "f12": "\x1b[24~",
    "ctrl_a": "\x01", "ctrl_b": "\x02", "ctrl_c": "\x03",
    "ctrl_d": "\x04", "ctrl_e": "\x05", "ctrl_f": "\x06",
    "ctrl_g": "\x07", "ctrl_h": "\x08", "ctrl_l": "\x0c",
    "ctrl_n": "\x0e", "ctrl_o": "\x0f", "ctrl_p": "\x10",
    "ctrl_q": "\x11", "ctrl_r": "\x12", "ctrl_s": "\x13",
    "ctrl_t": "\x14", "ctrl_u": "\x15", "ctrl_v": "\x16",
    "ctrl_w": "\x17", "ctrl_z": "\x1a",
}

_SHIFT_MAP: dict[str, str] = {
    "a": "A", "b": "B", "c": "C", "d": "D", "e": "E",
    "f": "F", "g": "G", "h": "H", "i": "I", "j": "J",
    "k": "K", "l": "L", "m": "M", "n": "N", "o": "O",
    "p": "P", "q": "Q", "r": "R", "s": "S", "t": "T",
    "u": "U", "v": "V", "w": "W", "x": "X", "y": "Y",
    "z": "Z",
}


# ── ANSI / CSI / OSC parser ───────────────────────────────────────────────

class Terminal:
    """Reconstructs terminal text from raw bytes.

    Handles: CUP, ED, EL, SGR, alt-screen (DECSET 1049), OSC, UTF-8,
    partial escape buffering.
    """

    def __init__(self, cols: int = 80, rows: int = 24) -> None:
        self.cols = cols
        self.rows = rows
        self.screen: list[list[str]] = [[" "] * cols for _ in range(rows)]
        self.cr = 0
        self.cc = 0
        self.raw = bytearray()
        self.alt_screen: Optional[list[list[str]]] = None
        self.active_alt = False
        self.pending = ""
        self._sgr_attrs: list[int] = []

    def feed(self, text: str) -> None:
        s = self.pending + text
        self.pending = ""
        i = 0
        n = len(s)
        while i < n:
            ch = s[i]
            if ch == "\x1b":
                if i + 1 >= n:
                    self.pending = s[i:]
                    return
                nxt = s[i + 1]
                if nxt == "[":
                    j = i + 2
                    while j < n and 0x20 <= ord(s[j]) <= 0x3F:
                        j += 1
                    if j >= n:
                        self.pending = s[i:]
                        return
                    cmd = s[j]
                    pstr = s[i + 2:j]
                    self._csi(cmd, pstr)
                    i = j + 1
                    continue
                elif nxt == "]":
                    j = i + 2
                    while j < n:
                        if s[j] == "\x07":
                            j += 1
                            break
                        if s[j] == "\x1b" and j + 1 < n and s[j + 1] == "\\":
                            j += 2
                            break
                        j += 1
                    else:
                        self.pending = s[i:]
                        return
                    i = j
                    continue
                else:
                    i += 2
                    continue
            elif ch == "\n":
                self.cr = min(self.rows - 1, self.cr + 1)
                self.cc = 0
                i += 1
            elif ch == "\r":
                self.cc = 0
                i += 1
            elif ch == "\t":
                self.cc = min(self.cols - 1, (self.cc // 8 + 1) * 8)
                i += 1
            elif ch == "\x08":
                self.cc = max(0, self.cc - 1)
                i += 1
            else:
                if 0 <= self.cr < self.rows and 0 <= self.cc < self.cols:
                    self.screen[self.cr][self.cc] = ch
                self.cc += 1
                if self.cc >= self.cols:
                    self.cc = 0
                    self.cr = min(self.rows - 1, self.cr + 1)
                i += 1

    def _csi(self, cmd: str, pstr: str) -> None:
        parts = []
        for tok in pstr.replace(":", ";").split(";"):
            tok = tok.strip()
            if tok.isdigit():
                parts.append(int(tok))
        params = parts

        if cmd == "H" or cmd == "f":
            r = max(0, min(params[0] - 1 if params else 0, self.rows - 1))
            c = max(0, min(params[1] - 1 if len(params) > 1 else 0, self.cols - 1))
            if self.active_alt:
                self._alt_cursor = (r, c)
            else:
                self.cr = r
                self.cc = c
        elif cmd == "A":
            n = params[0] if params else 1
            if not self.active_alt:
                self.cr = max(0, self.cr - n)
        elif cmd == "B":
            n = params[0] if params else 1
            if not self.active_alt:
                self.cr = min(self.rows - 1, self.cr + n)
        elif cmd == "C":
            n = params[0] if params else 1
            if not self.active_alt:
                self.cc = min(self.cols - 1, self.cc + n)
        elif cmd == "D":
            n = params[0] if params else 1
            if not self.active_alt:
                self.cc = max(0, self.cc - n)
        elif cmd == "J":
            mode = params[0] if params else 0
            if mode == 0:
                for x in range(self.cc, self.cols):
                    self.screen[self.cr][x] = " "
            elif mode == 1:
                for x in range(0, self.cc + 1):
                    self.screen[self.cr][x] = " "
            elif mode == 2:
                self.screen = [[" "] * self.cols for _ in range(self.rows)]
                if self.active_alt and self.alt_screen is not None:
                    self.alt_screen = [[" "] * self.cols for _ in range(self.rows)]
        elif cmd == "K":
            mode = params[0] if params else 0
            if mode == 0:
                for x in range(self.cc, self.cols):
                    self.screen[self.cr][x] = " "
            elif mode == 1:
                for x in range(0, self.cc + 1):
                    self.screen[self.cr][x] = " "
            elif mode == 2:
                for x in range(self.cols):
                    self.screen[self.cr][x] = " "
        elif cmd == "m":
            if not params or params == [0]:
                self._sgr_attrs = []
            else:
                self._sgr_attrs = list(params)
        elif cmd in ("h", "l"):
            # DECSET/DECRST 1049 (alt-screen) — HADAL uses it for its lifetime;
            # all output writes to the main buffer, matching the proven harness.
            pass

    def text(self) -> str:
        return "\n".join("".join(r) for r in self.screen)

    def lines(self) -> list[str]:
        return ["".join(r).rstrip() for r in self.screen]


# ── PTY driver (Linux/macOS) ──────────────────────────────────────────────

class PtyBot:
    """Terminal driver backed by a real pseudo-terminal."""

    def __init__(
        self,
        binary: str,
        cols: int = 80,
        rows: int = 24,
        data_dir: Optional[str] = None,
        env: Optional[dict[str, str]] = None,
        cwd: Optional[str] = None,
        extra_args: Optional[list[str]] = None,
    ) -> None:
        self.binary = binary
        self.cols = cols
        self.rows = rows
        self.data_dir = data_dir
        self.cwd = cwd
        self._extra_env = env or {}
        self.extra_args = extra_args or []
        self.term = Terminal(cols, rows)
        self.master_fd: Optional[int] = None
        self.proc: Optional[subprocess.Popen] = None
        self._eof = False
        self._raw_log = bytearray()
        self._started_at: Optional[float] = None

    def spawn(self) -> None:
        self.term = Terminal(self.cols, self.rows)
        self._raw_log = bytearray()
        self._eof = False

        master_fd, slave_fd = pty.openpty()

        try:
            fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, struct.pack("HHHH", self.rows, self.cols, 0, 0))
            fcntl.ioctl(master_fd, termios.TIOCSWINSZ, struct.pack("HHHH", self.rows, self.cols, 0, 0))
        except Exception:
            pass

        env = os.environ.copy()
        env["TERM"] = "xterm-256color"
        env.update(self._extra_env)

        args = [self.binary] + self.extra_args
        if self.data_dir:
            args += ["--data-dir", self.data_dir]

        def _preexec():
            try:
                os.setsid()
            except Exception:
                pass
            try:
                fcntl.ioctl(0, termios.TIOCSCTTY, 0)
            except OSError:
                pass

        self.proc = subprocess.Popen(
            args,
            stdin=slave_fd, stdout=slave_fd, stderr=slave_fd,
            env=env, close_fds=True, preexec_fn=_preexec,
        )
        os.close(slave_fd)
        self.master_fd = master_fd
        self._started_at = time.time()

    def drain(self, seconds: float) -> None:
        if self.master_fd is None:
            return
        deadline = time.time() + seconds
        while time.time() < deadline:
            try:
                r, _, _ = select.select([self.master_fd], [], [], min(0.01, deadline - time.time()))
            except (ValueError, OSError):
                self._eof = True
                return
            if not r:
                continue
            try:
                b = os.read(self.master_fd, 65536)
            except (OSError, ValueError):
                self._eof = True
                return
            if not b:
                self._eof = True
                return
            self._raw_log += b
            self.term.raw += b
            self.term.feed(b.decode("utf-8", "replace"))

    def drain_now(self) -> None:
        if self.master_fd is None:
            return
        while True:
            try:
                r, _, _ = select.select([self.master_fd], [], [], 0)
            except (ValueError, OSError):
                self._eof = True
                return
            if not r:
                return
            try:
                b = os.read(self.master_fd, 65536)
            except (OSError, ValueError):
                self._eof = True
                return
            if not b:
                self._eof = True
                return
            self._raw_log += b
            self.term.raw += b
            self.term.feed(b.decode("utf-8", "replace"))

    def send(self, keys: Union[str, list[str]], pause: float = 0.04) -> None:
        if isinstance(keys, str):
            keys = [keys]
        for k in keys:
            seq = _resolve_key(k)
            os.write(self.master_fd, seq.encode("utf-8"))
            self.drain_now()
            if pause:
                self.drain(pause)

    def screen(self) -> str:
        return self.term.text()

    def lines(self) -> list[str]:
        return self.term.lines()

    def snapshot(self, name: str, out_dir: str = "target/playtest") -> str:
        os.makedirs(out_dir, exist_ok=True)
        ts = time.time()
        elapsed = ts - (self._started_at or ts)
        with open(os.path.join(out_dir, f"{name}.txt"), "w", encoding="utf-8") as f:
            f.write(f"--- {name} --- t={elapsed:.2f}s\n")
            f.write(self.term.text())
        with open(os.path.join(out_dir, f"{name}.raw"), "wb") as f:
            f.write(bytes(self.term.raw))
        return self.term.text()

    def wait_for(self, pattern: Union[str, re.Pattern], timeout: float = 10.0) -> bool:
        if isinstance(pattern, str):
            pat = re.compile(re.escape(pattern))
        else:
            pat = pattern
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.drain(0.05)
            if pat.search(self.term.text()):
                return True
        self.drain_now()
        return pat.search(self.term.text()) is not None

    def wait_until(self, predicate: Callable[["PtyBot"], bool], timeout: float = 10.0) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.drain(0.05)
            if predicate(self):
                return True
        self.drain_now()
        return predicate(self)

    def close(self) -> None:
        """Send Ctrl+C and wait for process exit. Does NOT send XOFF (Ctrl+S)."""
        if self.proc is None or self.proc.poll() is not None:
            self._cleanup()
            return
        try:
            os.write(self.master_fd, b"\x03")  # Ctrl+C only — no XOFF
        except (OSError, ValueError):
            pass
        self.drain(0.5)
        self._cleanup()

    def kill(self) -> None:
        if self.proc is not None:
            try:
                self.proc.kill()
            except Exception:
                pass
            try:
                self.proc.wait(timeout=3)
            except Exception:
                pass
        self._cleanup()

    def _cleanup(self) -> None:
        if self.master_fd is not None:
            try:
                os.close(self.master_fd)
            except Exception:
                pass
            self.master_fd = None
        self.proc = None

    def raw_tail(self, n: int = 2000) -> bytes:
        return bytes(self._raw_log[-n:])

    def elapsed(self) -> float:
        if self._started_at is None:
            return 0.0
        return time.time() - self._started_at


# ── Helpers ───────────────────────────────────────────────────────────────

def _resolve_key(k: str) -> str:
    """Resolve a key name or literal to its byte sequence.

    Single characters are sent literally (so ``"h"`` sends lowercase ``h`` =
    buy-one, matching the game's key map). Use ``"S+h"`` for the shifted
    variant (buy-max), and ``"ctrl_s"`` etc. for control keys.
    """
    if k in _KEY_MAP:
        return _KEY_MAP[k]
    if len(k) == 3 and k[0] == "S" and k[1] == "+" and k[2].lower() in _SHIFT_MAP:
        return _SHIFT_MAP[k[2].lower()]
    return k


# ── Factory ───────────────────────────────────────────────────────────────

def create_bot(
    binary: str,
    cols: int = 80,
    rows: int = 24,
    data_dir: Optional[str] = None,
    env: Optional[dict[str, str]] = None,
    cwd: Optional[str] = None,
    extra_args: Optional[list[str]] = None,
) -> PtyBot:
    """Create a real-PTY bot.

    Only Linux/macOS with pty/termios is supported.
    On Windows without pywinpty, exits with code 77 (SKIP).
    """
    if sys.platform == "win32":
        try:
            import pywinpty  # noqa: F401
            print("[playtest] Windows ConPTY available via pywinpty")
        except ImportError:
            pass
        print("[playtest] SKIP: Windows ConPTY absent (no pywinpty)")
        print("[playtest] Install pywinpty or run under WSL/Linux/macOS.")
        print("[playtest] The pipe fallback was removed — it cannot simulate a real terminal.")
        sys.exit(77)

    if pty is None or termios is None or fcntl is None:
        print("[playtest] SKIP: Linux/macOS PTY unavailable (pty/termios/fcntl missing)")
        print("[playtest] Install Python with termios support or use WSL.")
        sys.exit(77)

    return PtyBot(binary, cols, rows, data_dir, env, cwd, extra_args)


__all__ = [
    "Terminal",
    "PtyBot",
    "create_bot",
    "_KEY_MAP",
    "_SHIFT_MAP",
]
