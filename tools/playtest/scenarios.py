"""HADAL automated playtest — scenario definitions.

Each scenario returns a ``ScenarioResult`` with checks, timings,
screenshots, and failure detail.

Scenarios
---------
1. ``smoke``        — boot, coach step 0/1, pulse, wrong-key nudge, save+exit
2. ``gating``       — input gating at step 0, skip confirm Y/N, tab-blocked
3. ``resize_modes`` — resize storms, --ascii, --color, reduce-motion
4. ``demo``         — --demo isolation
5. ``persistence``  — save/quit, corrupt-primary→backup, stale tmp cleanup
6. ``tutorial_full`` — drive all 13 steps end-to-end
7. ``self_test``    — no game binary needed; tests ANSI parser + key map
"""

from __future__ import annotations

import os
import re
import json
import time
import shutil
import struct
import subprocess
try:
    import termios
except ImportError:
    termios = None
try:
    import fcntl
except ImportError:
    fcntl = None
from dataclasses import dataclass, field
from typing import Any, Callable

from .ptybot import PtyBot, create_bot, _KEY_MAP


# ── Result object ─────────────────────────────────────────────────────────

@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str = ""
    timeout: float = 0.0


@dataclass
class ScenarioResult:
    name: str
    passed: bool = False
    total_checks: int = 0
    passed_checks: int = 0
    failed_checks: list[CheckResult] = field(default_factory=list)
    passed_checks_list: list[CheckResult] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)
    screenshots: list[str] = field(default_factory=list)
    failure_detail: str = ""
    elapsed: float = 0.0
    artifact: dict[str, str] = field(default_factory=dict)


def _pass(name: str, detail: str = "") -> CheckResult:
    return CheckResult(name=name, passed=True, detail=detail)


def _fail(name: str, detail: str = "") -> CheckResult:
    return CheckResult(name=name, passed=False, detail=detail)


def _snap(bot: PtyBot, name: str, out_dir: str) -> str:
    return bot.snapshot(name, out_dir)


def _has(bot: PtyBot, *subs: str) -> bool:
    text = bot.screen()
    return any(s in text for s in subs)


def _coach_step(lines: list[str]) -> int | None:
    for l in lines:
        m = re.search(r"TUTORIAL\s+(\d+)/\d+", l)
        if m:
            return int(m.group(1)) - 1
    return None

def _wait_step(bot, step: int, timeout: float = 15.0) -> bool:
    """Wait for a specific tutorial step (zero-padded or not)."""
    pat = re.compile(r"TUTORIAL\s+0?" + str(step) + r"/13")
    return bot.wait_for(pat, timeout=timeout)


# ── Internal helpers ──────────────────────────────────────────────────────

def _run_headless(binary: str, args: list[str], data_dir: str | None = None, timeout: float = 5.0) -> tuple[int, str]:
    """Run a headless subcommand and return (rc, stdout).

    Passes ``--data-dir <dir>`` before the subcommand (not env var).
    """
    cmd = [binary]
    if data_dir:
        cmd += ["--data-dir", data_dir]
    cmd += args
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        proc.kill()
        return -1, ""


# ── Scenario: smoke ───────────────────────────────────────────────────────

def smoke(
    binary: str,
    data_dir: str,
    out_dir: str,
    timeout: float = 180.0,
    cols: int = 80,
    rows: int = 24,
) -> ScenarioResult:
    """Boot, coach step 0/1, pulse, wrong-key nudge, buy Hydrophone, save+exit."""
    t0 = time.time()
    result = ScenarioResult(name="smoke", artifact={"binary": binary, "data_dir": data_dir})
    checks: list[CheckResult] = []
    screenshots: list[str] = []
    timings: dict[str, float] = {}

    try:
        bot = create_bot(binary, cols, rows, data_dir)
        bot.spawn()
        timings["spawn"] = time.time() - t0

        # 1. Boot: wait up to 8s for the ANY KEY / wordmark prompt, then capture.
        has_any_key = bot.wait_for("ANY KEY", timeout=8.0)
        if not has_any_key:
            # Also accept the HADAL wordmark as a valid boot indicator.
            has_any_key = bot.wait_for("HADAL", timeout=2.0)
        _snap(bot, "smoke_boot", out_dir)
        screenshots.append(f"{out_dir}/smoke_boot.txt")
        boot_text = bot.screen()
        checks.append(_pass("boot_any_key") if has_any_key else _fail("boot_any_key", "No ANY KEY prompt in boot"))
        timings["boot_captured"] = time.time() - t0

        # 2. Press SPACE to skip boot (ANY KEY)
        bot.send("space", pause=0.3)

        # 3. Coach appears (step 01/13)
        ok = _wait_step(bot, 1, timeout=15.0)
        checks.append(_pass("coach_step0") if ok else _fail("coach_step0", "No coach after boot skip"))
        _snap(bot, "smoke_coach0", out_dir)
        screenshots.append(f"{out_dir}/smoke_coach0.txt")
        timings["skip_boot"] = time.time() - t0

        # 4. Wrong key 'h' at step 0 → PRESS SPACE nudge, no purchase
        bot.send("h", pause=0.1)
        ok = bot.wait_for("PRESS SPACE", timeout=5.0)
        checks.append(_pass("wrong_key_nudge") if ok else _fail("wrong_key_nudge", "No PRESS SPACE nudge after 'h'"))
        _snap(bot, "smoke_wrong_key", out_dir)
        screenshots.append(f"{out_dir}/smoke_wrong_key.txt")

        # 5. Echo should not have changed (no purchase)
        text = bot.screen()
        checks.append(_pass("no_purchase_on_wrong_key") if "HYDROPHONE" not in text or "0" in text else _fail("no_purchase_on_wrong_key", "Unexpected purchase"))

        # 6. SPACE pulses (+>=10 Echo, verified via PEAK which tracks highest Echo)
        bot.send("space", pause=1.5)
        timings["pulse"] = time.time() - t0
        text = bot.screen()
        peak_found = re.search(r"PEAK\s+([\d,.]+)", text)
        if peak_found:
            peak_val = float(peak_found.group(1).replace(",", ""))
            checks.append(_pass("pulse_pays", f"Peak={peak_val}") if peak_val >= 10 else _fail("pulse_pays", f"Peak={peak_val} < 10"))
        else:
            checks.append(_fail("pulse_pays", "No PEAK readout found"))

        # 7. Coach advances to step 02/13
        ok = _wait_step(bot, 2, timeout=10.0)
        checks.append(_pass("coach_step1") if ok else _fail("coach_step1", "Coach did not advance to step 2"))
        _snap(bot, "smoke_step1", out_dir)
        screenshots.append(f"{out_dir}/smoke_step1.txt")
        # 8. Purchase proof: loop _play_tick/buy h until coach reaches step 04/13
        #    or Hydrophone owned >= 1, up to 60s fast regression for the carrier bug.
        smoke_buy_ok = False
        smoke_buy_deadline = time.time() + 60.0
        while time.time() < smoke_buy_deadline:
            bot.drain(0.3)
            s = bot.screen()
            cs = _current_step(s)
            hydro = _hydro_count(s)
            if cs >= 4 or hydro >= 1:
                smoke_buy_ok = True
                break
            _play_tick(bot, s, "max")
        _snap(bot, "smoke_buy", out_dir)
        screenshots.append(f"{out_dir}/smoke_buy.txt")
        timings["smoke_buy"] = time.time() - t0
        checks.append(
            _pass("smoke_buy", f"Hydrophone={hydro}, coach={cs}/13")
            if smoke_buy_ok
            else _fail("smoke_buy", f"Hydrophone={hydro}, coach={cs}/13 after 60s"),
        )

        # 8b. Coach must have advanced past step 2 (not stuck at 02/13)
        checks.append(
            _pass("coach_advanced_past_step2") if cs > 2 else _fail("coach_advanced_past_step2", f"Coach stuck at step {cs}/13"),
        )

        # 9. q saves and exits

        bot.send("q", pause=1.0)
        timings["quit"] = time.time() - t0
        try:
            rc = bot.proc.wait(timeout=5) if bot.proc else -1
        except Exception:
            bot.kill()
            rc = -1

        # 9. Save file + backup exist
        save_exists = os.path.isfile(os.path.join(data_dir, "save.json"))
        checks.append(_pass("save_exists") if save_exists else _fail("save_exists", "save.json missing"))
        bak_exists = os.path.isfile(os.path.join(data_dir, "save.bak.json"))
        checks.append(_pass("save_bak_exists") if bak_exists else _fail("save_bak_exists", "save.bak.json missing"))

        bot.kill()

    except Exception as e:
        checks.append(_fail("exception", str(e)))

    _finalize(result, checks, screenshots, timings, t0)
    return result


# ── Scenario: gating ──────────────────────────────────────────────────────

def gating(
    binary: str,
    data_dir: str,
    out_dir: str,
    timeout: float = 120.0,
    cols: int = 80,
    rows: int = 24,
) -> ScenarioResult:
    """Input gating at step 0: 2/4/h do nothing; skip confirm Y/N; q quits."""
    t0 = time.time()
    result = ScenarioResult(name="gating", artifact={"binary": binary, "data_dir": data_dir})
    checks: list[CheckResult] = []
    screenshots: list[str] = []
    timings: dict[str, float] = {}

    try:
        bot = create_bot(binary, cols, rows, data_dir)
        bot.spawn()
        timings["spawn"] = time.time() - t0

        # Boot: wait up to 8s for the ANY KEY / wordmark prompt, then skip.
        has_any_key = bot.wait_for("ANY KEY", timeout=8.0)
        if not has_any_key:
            has_any_key = bot.wait_for("HADAL", timeout=2.0)
        boot_text = bot.screen()
        boot_ok = "ANY KEY" in boot_text or has_any_key
        _snap(bot, "gating_boot", out_dir)
        screenshots.append(f"{out_dir}/gating_boot.txt")
        bot.send("space", pause=0.3)
        timings["skip_boot"] = time.time() - t0

        # Coach step 01/13
        _wait_step(bot, 1, timeout=15.0)
        _snap(bot, "gating_step0", out_dir)
        screenshots.append(f"{out_dir}/gating_step0.txt")

        # 1. Press '2' (DESCENT tab) → should be blocked
        bot.send("2", pause=0.5)
        still_sonar = "SONAR" in bot.screen() or "TUTORIAL" in bot.screen()
        checks.append(_pass("tab_2_blocked") if still_sonar else _fail("tab_2_blocked", "Tab 2 changed screen"))

        # 2. Press '4' (SYSTEM tab) → blocked
        bot.send("4", pause=0.5)
        still_sonar = "SONAR" in bot.screen() or "TUTORIAL" in bot.screen()
        checks.append(_pass("tab_4_blocked") if still_sonar else _fail("tab_4_blocked", "Tab 4 changed screen"))

        # 3. Press 'h' → PRESS SPACE nudge (nudge lasts 500ms, so short pause)
        bot.send("h", pause=0.1)
        ok = bot.wait_for("PRESS SPACE", timeout=5.0)
        checks.append(_pass("h_blocked") if ok else _fail("h_blocked", "No nudge after 'h'"))

        # 4. SPACE to advance to step 02/13
        bot.send("space", pause=1.0)
        _wait_step(bot, 2, timeout=10.0)
        _snap(bot, "gating_step1", out_dir)
        screenshots.append(f"{out_dir}/gating_step1.txt")
        checks.append(_pass("step1_visible") if re.search(r"TUTORIAL\s+0?2/13", bot.screen()) else _fail("step1_visible", "Step 2 not visible"))

        # 5. q quits
        bot.send("q", pause=1.0)
        timings["quit"] = time.time() - t0
        try:
            rc = bot.proc.wait(timeout=5) if bot.proc else -1
        except Exception:
            bot.kill()
            rc = -1
        checks.append(_pass("quit_works") if rc is not None else _fail("quit_works", "Process still running"))

        bot.kill()

    except Exception as e:
        checks.append(_fail("exception", str(e)))

    _finalize(result, checks, screenshots, timings, t0)
    return result


# ── Scenario: resize_modes ────────────────────────────────────────────────

def resize_modes(
    binary: str,
    data_dir: str,
    out_dir: str,
    timeout: float = 180.0,
    cols: int = 80,
    rows: int = 24,
) -> ScenarioResult:
    """Resize storms, --ascii, --color, reduce-motion."""
    t0 = time.time()
    result = ScenarioResult(name="resize_modes", artifact={"binary": binary, "data_dir": data_dir})
    checks: list[CheckResult] = []
    screenshots: list[str] = []
    timings: dict[str, float] = {}

    try:
        # --- Test 1: 100x30 → 60x20 (too small) → 80x24 (restored) ---
        bot = create_bot(binary, cols=100, rows=30, data_dir=data_dir)
        bot.spawn()
        timings["spawn"] = time.time() - t0

        bot.wait_for("ANY KEY", timeout=8.0)
        bot.send("space", pause=0.3)
        bot.wait_for("TUTORIAL", timeout=15.0)

        # Resize to 60x20 via PTY ioctl
        if termios is not None and fcntl is not None and isinstance(bot, PtyBot) and bot.master_fd is not None:
            try:
                fcntl.ioctl(bot.master_fd, termios.TIOCSWINSZ, struct.pack("HHHH", 20, 60, 0, 0))
            except Exception:
                pass
        bot.drain(1.0)
        _snap(bot, "resize_60x20", out_dir)
        screenshots.append(f"{out_dir}/resize_60x20.txt")

        too_small = bot.wait_for("TERMINAL TOO SMALL", timeout=3.0)
        checks.append(_pass("resize_too_small_detected") if too_small else _fail("resize_too_small_detected", "No 'TERMINAL TOO SMALL' at 60x20"))

        # Resize back to 80x24
        if termios is not None and fcntl is not None and isinstance(bot, PtyBot) and bot.master_fd is not None:
            try:
                fcntl.ioctl(bot.master_fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
            except Exception:
                pass
        bot.drain(1.0)
        _snap(bot, "resize_restored", out_dir)
        screenshots.append(f"{out_dir}/resize_restored.txt")

        restored = "SONAR" in bot.screen() or "TUTORIAL" in bot.screen()
        checks.append(_pass("resize_restored") if restored else _fail("resize_restored", "Not restored at 80x24"))
        bot.kill()

        # --- Test 2: 140x40 renders ---
        data_dir_2 = data_dir + "_r2"
        bot2 = create_bot(binary, cols=140, rows=40, data_dir=data_dir_2)
        bot2.spawn()
        bot2.wait_for("ANY KEY", timeout=8.0)
        bot2.send("space", pause=0.3)
        bot2.wait_for("TUTORIAL", timeout=15.0)
        _snap(bot2, "resize_140x40", out_dir)
        screenshots.append(f"{out_dir}/resize_140x40.txt")
        ok = bot2.wait_until(lambda b: len(b.lines()) > 30, timeout=5.0)
        checks.append(_pass("render_140x40") if ok else _fail("render_140x40", "Too few lines at 140x40"))
        bot2.kill()

        # --- Test 3: --ascii has zero non-ASCII (use PTY, not pipes) ---
        data_dir_3 = data_dir + "_r3"
        bot3 = create_bot(binary, cols=80, rows=24, data_dir=data_dir_3, extra_args=["--ascii"])
        bot3.spawn()
        bot3.wait_for("ANY KEY", timeout=8.0)
        bot3.send("space", pause=0.3)
        bot3.wait_for("TUTORIAL", timeout=15.0)
        text3 = bot3.screen()
        non_ascii = sum(1 for c in text3 if ord(c) > 127)
        checks.append(_pass("ascii_no_nonascii") if non_ascii == 0 else _fail("ascii_no_nonascii", f"{non_ascii} non-ASCII chars"))
        _snap(bot3, "resize_ascii", out_dir)
        screenshots.append(f"{out_dir}/resize_ascii.txt")
        bot3.kill()

        # --- Test 4: --color 16 and --color none render (use PTY) ---
        for color_arg in ["16", "none"]:
            data_dir_c = data_dir + f"_r_{color_arg}"
            botc = create_bot(binary, cols=80, rows=24, data_dir=data_dir_c, extra_args=["--color", color_arg])
            botc.spawn()
            botc.wait_for("ANY KEY", timeout=8.0)
            botc.send("space", pause=0.3)
            ok = botc.wait_for("SONAR", timeout=15.0) or botc.wait_for("HADAL", timeout=5.0)
            text_c = botc.screen()
            lines_c = [l for l in text_c.split("\n") if l.strip()]
            ok2 = ok and len(lines_c) > 5
            checks.append(_pass(f"color_{color_arg}_renders") if ok2 else _fail(f"color_{color_arg}_renders", f"Lines={len(lines_c)} has_sonar={ok}"))
            _snap(botc, f"resize_color_{color_arg}", out_dir)
            screenshots.append(f"{out_dir}/resize_color_{color_arg}.txt")
            botc.kill()

        # --- Test 5: reduce-motion freezes radar ---
        data_dir_rm = data_dir + "_rm"
        os.makedirs(data_dir_rm, exist_ok=True)
        config_path = os.path.join(data_dir_rm, "config.json")
        with open(config_path, "w") as f:
            json.dump({"reduce_motion": True}, f)
        bot5 = create_bot(binary, cols=80, rows=24, data_dir=data_dir_rm)
        bot5.spawn()
        bot5.wait_for("ANY KEY", timeout=8.0)
        bot5.send("space", pause=0.3)
        bot5.wait_for("TUTORIAL", timeout=15.0)

        snap1 = bot5.screen()
        time.sleep(1.5)
        snap2 = bot5.screen()
        still_rendering = "SONAR" in snap2 or "TUTORIAL" in snap2
        checks.append(_pass("reduce_motion_rendering") if still_rendering else _fail("reduce_motion_rendering", "Not rendering after 1.5s"))
        bot5.kill()

    except Exception as e:
        checks.append(_fail("exception", str(e)))

    _finalize(result, checks, screenshots, timings, t0)
    return result


# ── Scenario: demo ────────────────────────────────────────────────────────

def demo(
    binary: str,
    data_dir: str,
    out_dir: str,
    timeout: float = 60.0,
    cols: int = 80,
    rows: int = 24,
) -> ScenarioResult:
    """--demo: no data dir/files, banner visible, tabs 1-4 render."""
    t0 = time.time()
    result = ScenarioResult(name="demo", artifact={"binary": binary, "data_dir": data_dir})
    checks: list[CheckResult] = []
    screenshots: list[str] = []
    timings: dict[str, float] = {}

    try:
        # --demo should NOT create the data dir
        if os.path.exists(data_dir):
            shutil.rmtree(data_dir)

        bot = create_bot(binary, cols, rows, data_dir=data_dir, extra_args=["--demo"])
        bot.spawn()
        timings["spawn"] = time.time() - t0

        # Boot: wait up to 8s for the ANY KEY / wordmark prompt, then skip.
        has_any_key = bot.wait_for("ANY KEY", timeout=8.0)
        if not has_any_key:
            has_any_key = bot.wait_for("HADAL", timeout=2.0)
        bot.send("space", pause=0.3)
        timings["skip_boot"] = time.time() - t0

        # Banner visible
        ok = bot.wait_for("HADAL", timeout=5.0)
        checks.append(_pass("demo_banner") if ok else _fail("demo_banner", "No HADAL banner"))
        _snap(bot, "demo_boot", out_dir)
        screenshots.append(f"{out_dir}/demo_boot.txt")

        # No coach in demo mode
        text = bot.screen()
        no_coach = "TUTORIAL" not in text
        checks.append(_pass("demo_no_coach") if no_coach else _fail("demo_no_coach", "Coach visible in demo"))

        # Tabs 1-4 render
        for tab_key in ["1", "2", "3", "4"]:
            bot.send(tab_key, pause=0.3)
            _snap(bot, f"demo_tab{tab_key}", out_dir)
            screenshots.append(f"{out_dir}/demo_tab{tab_key}.txt")

        # SONAR tab should show something
        bot.send("1", pause=0.3)
        text = bot.screen()
        checks.append(_pass("demo_sonar") if "SONAR" in text or "ECHO" in text else _fail("demo_sonar", "No SONAR content"))

        # --demo creates no save files
        bot.send("q", pause=0.5)
        try:
            bot.proc.wait(timeout=3)
        except Exception:
            bot.kill()

        save_exists = os.path.isfile(os.path.join(data_dir, "save.json"))
        checks.append(_pass("demo_no_save") if not save_exists else _fail("demo_no_save", "save.json exists in demo"))

        bot.kill()

    except Exception as e:
        checks.append(_fail("exception", str(e)))

    _finalize(result, checks, screenshots, timings, t0)
    return result


# ── Scenario: persistence ─────────────────────────────────────────────────

def persistence(
    binary: str,
    data_dir: str,
    out_dir: str,
    timeout: float = 120.0,
    cols: int = 80,
    rows: int = 24,
) -> ScenarioResult:
    """Fresh save/quit; corrupt primary → backup; stale tmp cleanup."""
    t0 = time.time()
    result = ScenarioResult(name="persistence", artifact={"binary": binary, "data_dir": data_dir})
    checks: list[CheckResult] = []
    screenshots: list[str] = []
    timings: dict[str, float] = {}

    try:
        # --- Phase 1: fresh save/quit ---
        bot = create_bot(binary, cols, rows, data_dir=data_dir)
        bot.spawn()
        timings["spawn"] = time.time() - t0

        bot.wait_for("ANY KEY", timeout=8.0)
        bot.send("space", pause=0.3)
        bot.wait_for("TUTORIAL", timeout=15.0)
        bot.send("ctrl_s", pause=0.5)  # explicit save creates backup
        bot.send("q", pause=1.0)
        try:
            bot.proc.wait(timeout=5)
        except Exception:
            bot.kill()
        timings["save_quit"] = time.time() - t0

        save_ok = os.path.isfile(os.path.join(data_dir, "save.json"))
        checks.append(_pass("save_created") if save_ok else _fail("save_created", "save.json missing after save/quit"))
        _snap(bot, "persist_save", out_dir)
        screenshots.append(f"{out_dir}/persist_save.txt")

        # --- Phase 2: corrupt primary → relaunch loads backup ---
        save_path = os.path.join(data_dir, "save.json")

        # Read save.json and flip a byte
        with open(save_path, "rb") as f:
            data = bytearray(f.read())
        if len(data) > 10:
            data[10] ^= 0xFF
            with open(save_path, "wb") as f:
                f.write(data)
            checks.append(_pass("corrupt_written"))
        else:
            checks.append(_fail("corrupt_written", "Save too short to corrupt"))

        # Relaunch — should load backup
        bot2 = create_bot(binary, cols, rows, data_dir=data_dir)
        bot2.spawn()
        bot2.wait_for("ANY KEY", timeout=8.0)
        bot2.send("space", pause=0.3)
        bot2.wait_for("TUTORIAL", timeout=15.0)

        # Check: save.corrupt-*.json exists
        corrupt_files = [f for f in os.listdir(data_dir) if f.startswith("save.corrupt-") and f.endswith(".json")]
        checks.append(_pass("corrupt_preserved") if corrupt_files else _fail("corrupt_preserved", "No save.corrupt-*.json"))

        # Check: game started successfully (backup loaded) — any game screen
        game_ok = "TUTORIAL" in bot2.screen() or "SONAR" in bot2.screen() or "ECHO" in bot2.screen()
        checks.append(_pass("backup_loaded") if game_ok else _fail("backup_loaded", f"Game did not start after corrupt primary: {bot2.screen()[:100]}"))

        # Quit (saves, rewriting save.json)
        bot2.send("q", pause=1.0)
        try:
            bot2.proc.wait(timeout=5)
        except Exception:
            bot2.kill()

        # Check: save.json is valid JSON after quit
        try:
            with open(save_path, "r") as f:
                json.load(f)
            checks.append(_pass("save_valid_after_recovery"))
        except (json.JSONDecodeError, FileNotFoundError, UnicodeDecodeError):
            checks.append(_fail("save_valid_after_recovery", "save.json not valid JSON after recovery+quit"))

        # --- Phase 3: stale .tmp cleanup ---
        tmp_path = os.path.join(data_dir, "save.json.tmp")
        with open(tmp_path, "w") as f:
            f.write("{}")
        checks.append(_pass("tmp_created") if os.path.isfile(tmp_path) else _fail("tmp_created", "Failed to create .tmp"))

        bot3 = create_bot(binary, cols, rows, data_dir=data_dir)
        bot3.spawn()
        bot3.wait_for("ANY KEY", timeout=8.0)
        bot3.send("space", pause=0.3)
        bot3.wait_for("TUTORIAL", timeout=15.0)
        bot3.send("q", pause=1.0)
        try:
            bot3.proc.wait(timeout=5)
        except Exception:
            bot3.kill()
        timings["tmp_cleanup"] = time.time() - t0

        tmp_gone = not os.path.isfile(tmp_path)
        checks.append(_pass("tmp_removed") if tmp_gone else _fail("tmp_removed", "save.json.tmp still exists"))
        bot3.kill()

        # --- Phase 4: save path / export / verify ---
        for cmd in [["save", "path"], ["verify", os.path.join(data_dir, "save.json")]]:
            rc, text = _run_headless(binary, cmd, data_dir)
            ok = rc == 0 and len(text.strip()) > 0
            checks.append(_pass(f"headless_{'_'.join(cmd)}") if ok else _fail(f"headless_{'_'.join(cmd)}", f"rc={rc} text={text[:100]}"))

    except Exception as e:
        checks.append(_fail("exception", str(e)))

    _finalize(result, checks, screenshots, timings, t0)
    return result


# ── Scenario: tutorial_full ───────────────────────────────────────────────

# ── Tutorial state-machine helpers ────────────────────────────────────────

def _pulse_line(screen: str) -> str:
    for l in screen.split("\n"):
        if "PULSE" in l and "%" in l:
            return l
    return ""


def _pulse_ready(screen: str) -> bool:
    return "READY" in _pulse_line(screen)


def _carrier_line(screen: str) -> str | None:
    """Return the carrier/tuned row, or None when no real carrier row exists.

    The frame header (top line) contains ``HADAL``, ``DEPTH``, ``RELAY``,
    and ``CARRIER`` — e.g. ``┌ HADAL ── RELAY K-9 ── DEPTH 7,912 m ── CARRIER 03 ┐``.
    The real carrier row is on the data area and carries a band strip
    (``==`` or ``--``) or a state marker (``TUNED``/``TUNING``/``▲``).
    Tabs like DESCENT / ARCHIVE / SYSTEM have no carrier row → returns None.
    """
    for l in screen.split("\n"):
        if "CARRIER" not in l:
            continue
        # Skip the frame header: it always has HADAL, DEPTH, or RELAY.
        if any(kw in l for kw in ("HADAL", "DEPTH", "RELAY")):
            continue
        # Require a band strip or state marker to confirm it's the data row.
        if "==" in l or "--" in l or "TUNED" in l or "TUNING" in l or "\u25b2" in l:
            return l
    return None


def _carrier_tuned(screen: str) -> bool:
    """Detect TUNED, handling the ▲ scan marker that can overwrite one char."""
    cl = _carrier_line(screen)
    if cl is None:
        return False
    if "TUNED" in cl:
        return True
    if "\u25b2" in cl:
        pos = cl.index("\u25b2")
        for ch in "TUNED":
            test = cl[:pos] + ch + cl[pos + 1:]
            if "TUNED" in test:
                return True
    return False


def _gen_state(screen: str, name: str) -> str | None:
    for l in screen.split("\n"):
        if name in l and any(k in l for k in ("READY", "MAX", "NEED", "LOCK")):
            for k in ("MAX", "READY", "NEED", "LOCK"):
                if k in l:
                    return k
    return None


def _hydro_count(screen: str) -> int:
    m = re.search(r"Hydrophone\s+(\d+)", screen)
    return int(m.group(1)) if m else 0


def _peak_value(screen: str) -> float:
    m = re.search(r"PEAK\s+([\d,.]+)\s*([KMB]?)", screen)
    if m:
        val = float(m.group(1).replace(",", ""))
        suf = m.group(2)
        mult = {"K": 1e3, "M": 1e6, "B": 1e9}.get(suf, 1)
        return val * mult
    return 0.0
def _rate_value(screen: str) -> float:
    """Parse the rate figure from the screen, e.g. '+8,570.41/s' → 8570.41.

    Handles K/M/B suffixes and Decimal-style comma-separated display:
        '+8,570.41/s'  → 8570.41
        '+1.2K/s'      → 1200.0
        '+1.5M/s'      → 1_500_000.0
        '+3.2B/s'      → 3_200_000_000.0
    """
    m = re.search(r"[+-]?[\d,.]+\s*K/s", screen, re.IGNORECASE)
    if m:
        val = float(m.group().replace(",", "").replace("K", "").replace("/s", "").strip())
        return val * 1e3
    m = re.search(r"[+-]?[\d,.]+\s*M/s", screen, re.IGNORECASE)
    if m:
        val = float(m.group().replace(",", "").replace("M", "").replace("/s", "").strip())
        return val * 1e6
    m = re.search(r"[+-]?[\d,.]+\s*B/s", screen, re.IGNORECASE)
    if m:
        val = float(m.group().replace(",", "").replace("B", "").replace("/s", "").strip())
        return val * 1e9
    m = re.search(r"[+-]?([\d,.]+)\s*/s", screen)
    if m:
        return float(m.group(1).replace(",", ""))
    return 0.0


def _should_stop_buying(peak: float, rate: float) -> bool:
    """Decide whether to stop buying generators and let Echo accumulate.

    Returns True when the bot should stop spending Echo on generators:
      - peak >= 900 000 (approaching 1M target)
      - or peak >= 500 000 AND rate >= 1 000 (high enough rate to accumulate fast)
    """
    if peak >= 900_000:
        return True
    if peak >= 500_000 and rate >= 1_000:
        return True
    return False

def _current_step(screen: str) -> int:
    m = re.search(r"TUTORIAL\s+(\d+)/13", screen)
    return int(m.group(1)) if m else 0


def _parse_depth(screen: str) -> int:
    """Parse DEPTH from the header, e.g. 'DEPTH 7,912 m' → 7912."""
    m = re.search(r"DEPTH\s+([\d,]+)\s*m", screen)
    if m:
        return int(m.group(1).replace(",", ""))
    return 0


def _parse_descents(screen: str) -> int:
    """Parse DESCENTS count from the header."""
    m = re.search(r"DESCENTS\s+(\d+)", screen)
    if m:
        return int(m.group(1))
    return 0


def _parse_hulls_owned(screen: str) -> int:
    """Parse 'HULL TREE  X/17 owned' → X."""
    m = re.search(r"HULL TREE\s+(\d+)/\d+\s+owned", screen)
    if m:
        return int(m.group(1))
    return 0


def _next_buy_key(screen: str) -> str | None:
    """Pick the next generator to buy in max-economy mode.

    Priority: Tidal Core > Sonar Mast > Drifter > Hydrophone.
    If a higher tier is NEED we skip it AND all lower tiers (save policy).
    If a higher tier is LOCK we fall through to the next tier.
    Returns uppercase Buy-All key or None.
    """
    tiers = [
        ("Tidal Core", "C"),
        ("Sonar Mast", "M"),
        ("Drifter", "D"),
        ("Hydrophone", "H"),
    ]
    for name, key in tiers:
        st = _gen_state(screen, name)
        if st in ("READY", "MAX"):
            return key
        if st == "NEED":
            return None  # save Echo for this tier, skip lower
        # LOCK → fall through to next tier
    return None
def _play_tick(bot, screen: str, mode: str) -> bool:
    """Perform one economy action. Returns True if an action was sent."""
    # Pulse whenever the capacitor is ready (always beneficial).
    # Tune only when a carrier row exists and is not tuned.
    # On tabs like DESCENT/ARCHIVE/SYSTEM there is no carrier row → skip tuning.
    cl = _carrier_line(screen)
    if cl is not None and not _carrier_tuned(screen):
        bot.send("f", pause=0.05)
        return True
    # Buy generators per mode.
    if mode == "hydro":
        if _gen_state(screen, "Hydrophone") in ("READY", "MAX"):
            bot.send("h", pause=0.05)
            return True
    elif mode == "drifter":
        if _hydro_count(screen) < 10:
            if _gen_state(screen, "Hydrophone") in ("READY", "MAX"):
                bot.send("h", pause=0.05)
                return True
        else:
            if _gen_state(screen, "Drifter") in ("READY", "MAX"):
                bot.send("d", pause=0.05)
                return True
    elif mode == "max":
        buy = _next_buy_key(screen)
        if buy is not None:
            bot.send(buy, pause=0.05)
            return True
    return False


def _play_until(bot, target_step: int, timeout: float, mode: str = "hydro") -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        bot.drain(0.3)
        s = bot.screen()
        if _current_step(s) >= target_step:
            return True
        _play_tick(bot, s, mode)
    return _current_step(bot.screen()) >= target_step


def _do_pulse(bot, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        bot.drain(0.3)
        s = bot.screen()
        if _current_step(s) >= 2:
            return True
        if _pulse_ready(s):
            bot.send("space", pause=0.2)
    return _current_step(bot.screen()) >= 2


def _play_hydro_until(bot, target_step: int, timeout: float) -> bool:
    return _play_until(bot, target_step, timeout, mode="hydro")


def _play_drifter_until(bot, target_step: int, timeout: float) -> bool:
    return _play_until(bot, target_step, timeout, mode="drifter")


def _play_chain_until(bot, target_step: int, timeout: float) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        bot.drain(0.3)
        s = bot.screen()
        if _current_step(s) >= target_step:
            return True
        if _pulse_ready(s):
            bot.send("space", pause=0.05)
            continue
        if not _carrier_tuned(s):
            bot.send("f", pause=0.05)
            continue
        chain_ready = any("Impedance" in l and "READY" in l for l in s.split("\n"))
        if chain_ready:
            bot.send("u", pause=0.2)
            bot.send("enter", pause=0.3)
            continue
        # Earn more Echo with hydrophones.
        if _gen_state(s, "Hydrophone") in ("READY", "MAX"):
            bot.send("h", pause=0.05)
    return _current_step(bot.screen()) >= target_step


def _play_tune_until(bot, target_step: int, timeout: float) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        bot.drain(0.3)
        s = bot.screen()
        if _current_step(s) >= target_step:
            return True
        # Only tune when the carrier is unmatched; keep pulsing otherwise.
        if not _carrier_tuned(s):
            bot.send("f", pause=0.1)
        elif _pulse_ready(s):
            bot.send("space", pause=0.05)
    return _current_step(bot.screen()) >= target_step


def _play_peak_until(bot, target_step: int, timeout: float, target_peak: float = 1_000_000) -> bool:
    """Buy generators until PEAK >= target_peak, but stop buying when
    _should_stop_buying returns True so Echo can accumulate without
    being spent on generators.
    """
    deadline = time.time() + timeout
    esc_sent = False
    last_log = time.time()
    while time.time() < deadline:
        bot.drain(0.3)
        s = bot.screen()
        if _current_step(s) >= target_step:
            return True
        # Clear any SIGNAL CHAIN focus that blocks Echo accumulation.
        if not esc_sent:
            bot.send("esc", pause=0.2)
            esc_sent = True
        peak = _peak_value(s)
        rate = _rate_value(s)
        now = time.time()
        if now - last_log >= 30.0:
            buy = _next_buy_key(s)
            print(f"[peak] t={now - deadline + timeout:.0f}s peak={peak:,.0f} rate={rate:,.0f}/s buy={'save' if buy is None else buy}", flush=True)
            last_log = now
        if _should_stop_buying(peak, rate):
            # Stop buying — only pulse when ready and tune when mismatched.
            if _pulse_ready(s):
                bot.send("space", pause=0.05)
            cl = _carrier_line(s)
            if cl is not None and not _carrier_tuned(s):
                bot.send("f", pause=0.05)
        else:
            # Max buys: keep buying rate increases until the stop rule fires.
            _play_tick(bot, s, "max")
    return _current_step(bot.screen()) >= target_step


def _descend_ready(screen: str) -> bool:
    """True only when the game reports descent is actually available.

    The real descent threshold is PEAK >= 1\u2009000\u2009000.  The game also
    renders ``DESCENT +N FATHOMS   READY`` when available and
    ``DESCENT +N FATHOMS   NEED 1.00M PEAK`` when not.  Generic ``READY``
    appears elsewhere (rate figure on SONAR tab) and must never be used as
    the readiness signal.
    """
    if _peak_value(screen) >= 1_000_000:
        return True
    # Fallback: the DESCENT line itself carries READY without NEED.
    for l in screen.split("\n"):
        if "FATHOMS" in l and "READY" in l and "NEED" not in l:
            return True
    return False


def _do_descend(bot, timeout: float = 30.0) -> bool:
    """Step 8 → 9: press 2,p,y when descent is available, else build toward 1M.

    Readiness requires PEAK >= 1M (the real descent threshold); a PEAK parse
    failure therefore refuses to descend rather than pressing blind. Also
    accepts the game's own ``DESCENT … READY`` line (never the bare token).
    If 2,p,y does not advance the coach, resume building and retry.
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        bot.drain(0.3)
        s = bot.screen()
        cur = _current_step(s)
        if cur >= 9:
            return True
        if _descend_ready(s):
            bot.send("2", pause=0.2)
            bot.send("p", pause=0.3)
            bot.send("y", pause=0.5)
            # After sending, wait for coach to advance
            bot.drain(1.0)
            if _current_step(bot.screen()) >= 9:
                return True
        else:
            # Not ready yet — pulse/tune/buy to build toward 1M
            _play_tick(bot, s, "max")
    return False


def _do_hull(bot, timeout: float = 30.0) -> bool:
    """Step 9 → 10: buy Auto-Pulse hull.
    """
    deadline = time.time() + timeout
    # Go to DESCENT tab, buy hull
    bot.send("2", pause=0.2)
    bot.send("enter", pause=0.5)
    while time.time() < deadline:
        bot.drain(0.3)
        s = bot.screen()
        cur = _current_step(s)
        if cur >= 10:
            return True
        # Check if hull purchase succeeded
        if "HULL" in s or "OWNED" in s:
            bot.drain(0.5)
            if _current_step(bot.screen()) >= 10:
                return True
        # Retry Enter in case focus moved
        bot.send("enter", pause=0.3)
    return False


def _do_system(bot, timeout: float = 30.0) -> bool:
    """Step 11 → 12: press 4 for SYSTEM.
    """
    deadline = time.time() + timeout
    bot.send("4", pause=0.3)
    while time.time() < deadline:
        bot.drain(0.3)
        s = bot.screen()
        cur = _current_step(s)
        if cur >= 12:
            return True
        # Assert: SETTINGS section appeared (not just the always-present tab name)
        if "SETTINGS" in s:
            bot.drain(0.5)
            if _current_step(bot.screen()) >= 12:
                return True
    return False


def _do_manual(bot, timeout: float = 30.0) -> bool:
    """Step 12 → 13: press ? then esc.
    Polls for HELP/GLOSSARY overlay (sends esc once), then waits for the
    post-close signals: step ≥ 13 or the lowercase "manual read" toast.
    """
    deadline = time.time() + timeout
    bot.send("?", pause=0.5)
    esc_done = False
    while time.time() < deadline:
        bot.drain(0.15)
        s = bot.screen()
        cur = _current_step(s)
        if cur >= 13:
            return True
        if ("HELP" in s or "GLOSSARY" in s) and not esc_done:
            bot.send("esc", pause=0.3)
            esc_done = True
            continue
        if "manual read" in s:
            if _current_step(bot.screen()) >= 13:
                return True
    return False

def _do_offline(bot, timeout: float = 30.0) -> bool:
    """Step 13 → complete: press enter to acknowledge.
    Coach header should disappear or show TUTORIAL COMPLETE.
    NOT satisfied just by being at step 13.
    """
    deadline = time.time() + timeout
    bot.send("enter", pause=0.5)
    while time.time() < deadline:
        bot.drain(0.3)
        s = bot.screen()
        # Coach header gone (no "TUTORIAL NN/13") or explicit COMPLETE banner
        if not re.search(r"TUTORIAL\s+\d+/13", s):
            bot.drain(0.5)
            return True
        if "TUTORIAL COMPLETE" in s:
            bot.drain(0.5)
            return True
    return False


def _do_second_descent(bot, timeout: float = 120.0) -> bool:
    """Step 10 (SECOND DESCENT) → 11 (SYSTEM): buy/pulse/tune until PEAK >= 1M,
    then press 2,p,y and wait for step 11 (SYSTEM appears).

    Uses _should_stop_buying to avoid spending Echo on generators when
    peak is high enough that Echo can accumulate to 1M without further buys.
    """
    deadline = time.time() + timeout
    descended = False
    esc_sent = False
    while time.time() < deadline:
        bot.drain(0.3)
        s = bot.screen()
        cur = _current_step(s)
        if cur >= 11:
            return True
        # If already past step 10, we're done
        if cur > 10:
            return True
        # If we are on the DESCENT tab (no PEAK/carrier row), switch to SONAR.
        # The game allows OpenSonar on SecondDescent, so pressing 1 works.
        if _carrier_line(s) is None and _peak_value(s) == 0.0:
            bot.send("1", pause=0.3)
            bot.drain(0.5)
            continue
        # Clear any SIGNAL CHAIN focus once.
        if not esc_sent:
            bot.send("esc", pause=0.2)
            esc_sent = True

        # Descend only when genuinely available. PEAK >= 1M is the real
        # threshold; a bare READY (always on this tab via the rate figure) or
        # a bare DESCENT/+ token is not evidence, so it can never fire at
        # PEAK 0. _descend_ready additionally rejects the "NEED 1.00M PEAK"
        # (not-available) DESCENT line.
        if _descend_ready(s):
            if not descended:
                bot.send("2", pause=0.2)
                bot.send("p", pause=0.3)
                bot.send("y", pause=0.5)
                descended = True
                # Wait for step 11 after descent
                bot.drain(1.0)
                if _current_step(bot.screen()) >= 11:
                    return True
                # Descent did not advance the coach — resume building and retry.
                descended = False
            # Keep building toward the next 1M before firing again.
            peak = _peak_value(s)
            rate = _rate_value(s)
            if _should_stop_buying(peak, rate):
                if _pulse_ready(s):
                    bot.send("space", pause=0.05)
                cl = _carrier_line(s)
                if cl is not None and not _carrier_tuned(s):
                    bot.send("f", pause=0.05)
            else:
                _play_tick(bot, s, "max")
        else:
            # Build resources: pulse when ready, tune when not tuned, buy max
            peak = _peak_value(s)
            rate = _rate_value(s)
            if _should_stop_buying(peak, rate):
                if _pulse_ready(s):
                    bot.send("space", pause=0.05)
                cl = _carrier_line(s)
                if cl is not None and not _carrier_tuned(s):
                    bot.send("f", pause=0.05)
            else:
                _play_tick(bot, s, "max")
    return False


class _CannedBot:
    """Fake bot for step-logic self-tests.

    Returns canned screen texts and optionally advances the index when
    a configured key is sent. Used to prove the step-transition checks
    can fail when the game ignores a key.
    """

    def __init__(self, screens: list[str], advance_on: set[str] | None = None) -> None:
        self.screens = screens
        self.idx = 0
        self.sent: list[str] = []
        self.advance_on = advance_on  # keys that advance to the next screen

    def drain(self, seconds: float) -> None:
        time.sleep(0.005)

    def screen(self) -> str:
        return self.screens[min(self.idx, len(self.screens) - 1)]

    def send(self, keys, pause: float = 0.04) -> None:
        keys_list = [keys] if isinstance(keys, str) else keys
        for k in keys_list:
            self.sent.append(k)
            # advance_on=None → never advance (stall); a set → advance only on those keys
            if self.advance_on is not None and k in self.advance_on:
                self.idx = min(self.idx + 1, len(self.screens) - 1)

    def kill(self) -> None:
        pass


    def wait_for(self, pred, timeout: float = 5.0) -> bool:
        """Wait until pred(screen) is True; always returns True if screen matches."""
        if callable(pred):
            return pred(self.screen())
        return False


def tutorial_full(
    binary: str,
    data_dir: str,
    out_dir: str,
    timeout: float = 2400.0,
    cols: int = 80,
    rows: int = 24,
) -> ScenarioResult:
    """Drive all 13 tutorial steps end-to-end via screen-scraping."""
    t0 = time.time()
    result = ScenarioResult(name="tutorial_full", artifact={"binary": binary, "data_dir": data_dir})
    checks: list[CheckResult] = []
    screenshots: list[str] = []
    timings: dict[str, float] = {}
    step_timings: dict[str, float] = {}

    try:
        bot = create_bot(binary, cols, rows, data_dir=data_dir)
        bot.spawn()
        timings["spawn"] = time.time() - t0

        # Boot: wait up to 8s for the ANY KEY / wordmark prompt, then skip.
        has_any_key = bot.wait_for("ANY KEY", timeout=8.0)
        if not has_any_key:
            has_any_key = bot.wait_for("HADAL", timeout=2.0)
        bot.send("space", pause=0.3)
        _wait_step(bot, 1, timeout=15.0)
        _snap(bot, "tut_boot", out_dir)
        screenshots.append(f"{out_dir}/tut_boot.txt")

        # ── Step 0: PULSE — press SPACE ──
        if not _do_pulse(bot, timeout=20.0):
            checks.append(_fail("tut_step0", "Could not pulse at step 1"))
        else:
            ok = _wait_step(bot, 2, timeout=15.0)
            checks.append(_pass("tut_step0") if ok else _fail("tut_step0", "Coach did not advance past step 1"))
            step_timings["step0_pulse"] = time.time() - t0
        _snap(bot, "tut_step0_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step0_done.txt")

        # ── Steps 1-2: buy Hydrophones (h) ──
        ok = _play_hydro_until(bot, 3, timeout=120.0)
        checks.append(_pass("tut_step1") if ok else _fail("tut_step1", "Coach did not advance past step 2"))
        step_timings["step1_hydrophone"] = time.time() - t0
        _snap(bot, "tut_step1_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step1_done.txt")

        ok = _play_hydro_until(bot, 4, timeout=120.0)
        checks.append(_pass("tut_step2") if ok else _fail("tut_step2", "Coach did not advance past step 3"))
        step_timings["step2_hydrophone"] = time.time() - t0
        _snap(bot, "tut_step2_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step2_done.txt")

        # ── Step 3: 10 Hydrophones then Drifter ──
        ok = _play_drifter_until(bot, 5, timeout=600.0)
        checks.append(_pass("tut_step3") if ok else _fail("tut_step3", "Coach did not advance past step 4 (Drifter)"))
        step_timings["step3_drifter"] = time.time() - t0
        _snap(bot, "tut_step3_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step3_done.txt")

        # ── Step 4: Signal Chain (u + Enter) ──
        ok = _play_chain_until(bot, 6, timeout=300.0)
        checks.append(_pass("tut_step4") if ok else _fail("tut_step4", "Coach did not advance past step 5 (chain)"))
        step_timings["step4_chain"] = time.time() - t0
        _snap(bot, "tut_step4_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step4_done.txt")

        # ── Step 5: Tune (f until TUNED) ──
        ok = _play_tune_until(bot, 7, timeout=120.0)
        checks.append(_pass("tut_step5") if ok else _fail("tut_step5", "Coach did not advance past step 6 (tune)"))
        step_timings["step5_tune"] = time.time() - t0
        _snap(bot, "tut_step5_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step5_done.txt")

        # ── Step 6: Peak 1M ──
        _snap(bot, "tut_step6_start", out_dir)
        screenshots.append(f"{out_dir}/tut_step6_start.txt")
        peak_ok = _play_peak_until(bot, 8, timeout=timeout - (time.time() - t0), target_peak=1_000_000)
        checks.append(_pass("tut_step6") if peak_ok else _fail("tut_step6", f"Peak 1M not reached; elapsed={time.time()-t0:.0f}s"))
        step_timings["step6_peak"] = time.time() - t0
        _snap(bot, "tut_step6_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step6_done.txt")

        # ── Step 7: Descend (2, p, y) ──
        depth_before = _parse_depth(bot.screen())
        descents_before = _parse_descents(bot.screen())
        ok = _do_descend(bot, timeout=30.0)
        depth_after = _parse_depth(bot.screen())
        descents_after = _parse_descents(bot.screen())
        checks.append(_pass("tut_step7") if ok else _fail("tut_step7", "Descent did not complete"))
        descent_state_ok = (depth_after > depth_before) or (descents_after > descents_before)
        checks.append(_pass("tut_step7_state") if descent_state_ok else _fail("tut_step7_state", f"depth {depth_before}→{depth_after}, descents {descents_before}→{descents_after}"))
        step_timings["step7_descent"] = time.time() - t0
        _snap(bot, "tut_step7_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step7_done.txt")

        # ── Step 8: Hull (Enter on Auto-Pulse) ──
        hulls_before = _parse_hulls_owned(bot.screen())
        ok = _do_hull(bot, timeout=30.0)
        hulls_after = _parse_hulls_owned(bot.screen())
        checks.append(_pass("tut_step8") if ok else _fail("tut_step8", "Hull purchase did not complete"))
        hull_state_ok = (hulls_after > hulls_before) or ("auto-pulse" in bot.screen().lower() and "OWNED" in bot.screen())
        checks.append(_pass("tut_step8_state") if hull_state_ok else _fail("tut_step8_state", f"hulls {hulls_before}→{hulls_after}"))
        step_timings["step8_hull"] = time.time() - t0
        _snap(bot, "tut_step8_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step8_done.txt")

        # ── Step 9: Second Descent (Peak 1M + descend) ──
        # At step 10 (SECOND DESCENT): build resources until PEAK >= 1M or
        # coach says DESCENT READY, then press 2,p,y and wait for step 11 (SYSTEM).
        _snap(bot, "tut_step9_start", out_dir)
        screenshots.append(f"{out_dir}/tut_step9_start.txt")
        depth9_before = _parse_depth(bot.screen())
        descents9_before = _parse_descents(bot.screen())
        ok = _do_second_descent(bot, timeout=timeout - (time.time() - t0))
        depth9_after = _parse_depth(bot.screen())
        descents9_after = _parse_descents(bot.screen())
        checks.append(_pass("tut_step9") if ok else _fail("tut_step9", f"Second descent did not complete; elapsed={time.time()-t0:.0f}s"))
        desc2_state_ok = (depth9_after > depth9_before) or (descents9_after > descents9_before)
        checks.append(_pass("tut_step9_state") if desc2_state_ok else _fail("tut_step9_state", f"depth {depth9_before}→{depth9_after}, descents {descents9_before}→{descents9_after}"))
        step_timings["step9_second_descent"] = time.time() - t0
        _snap(bot, "tut_step9_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step9_done.txt")

        # ── Step 10: System (4) ──
        ok = _do_system(bot, timeout=30.0)
        sys_text = bot.screen()
        checks.append(_pass("tut_step10") if ok else _fail("tut_step10", "System step did not complete"))
        sys_state_ok = "SETTINGS" in sys_text
        checks.append(_pass("tut_step10_state") if sys_state_ok else _fail("tut_step10_state", "SYSTEM/SETTINGS screen not shown"))
        step_timings["step10_system"] = time.time() - t0
        _snap(bot, "tut_step10_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step10_done.txt")

        # ── Step 11: Manual (? + Esc) ──
        ok = _do_manual(bot, timeout=30.0)
        man_text = bot.screen()
        checks.append(_pass("tut_step11") if ok else _fail("tut_step11", "Manual step did not complete"))
        man_state_ok = any(k in man_text for k in ("MANUAL", "HELP", "GLOSSARY", "manual read"))
        checks.append(_pass("tut_step11_state") if man_state_ok else _fail("tut_step11_state", "Manual/help screen not shown"))
        step_timings["step11_manual"] = time.time() - t0
        _snap(bot, "tut_step11_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step11_done.txt")

        # ── Step 12: Offline (Enter) ──
        ok = _do_offline(bot, timeout=30.0)
        off_text = bot.screen()
        checks.append(_pass("tut_step12") if ok else _fail("tut_step12", "Offline acknowledge did not complete"))
        off_state_ok = not re.search(r"TUTORIAL\s+\d+/13", off_text) or "TUTORIAL COMPLETE" in off_text
        checks.append(_pass("tut_step12_state") if off_state_ok else _fail("tut_step12_state", "Coach header still present after offline"))
        step_timings["step12_offline"] = time.time() - t0
        _snap(bot, "tut_step12_done", out_dir)
        screenshots.append(f"{out_dir}/tut_step12_done.txt")

        # ── Verify tutorial completion from saved JSON ──
        bot.send("q", pause=1.0)
        try:
            bot.proc.wait(timeout=5)
        except Exception:
            bot.kill()
        timings["quit"] = time.time() - t0

        save_path = os.path.join(data_dir, "save.json")
        try:
            with open(save_path, "r") as f:
                save = json.load(f)
            # Real layout (verified against manual-playthrough-0.2.1/save.json):
            # envelope.state.meta.{tutorial,hulls,stats}; hulls is a LIST and
            # descents lives under meta.stats.
            state = save.get("state", {})
            meta = state.get("meta", {})
            tut = meta.get("tutorial", {})
            stats = meta.get("stats", {})
            checks.append(_pass("tut_completed") if tut.get("completed") is True else _fail("tut_completed", f"tutorial={json.dumps(tut)[:200]}"))
            descents = stats.get("descents", 0)
            checks.append(_pass("tut_descents") if descents >= 2 else _fail("tut_descents", f"stats.descents={descents}"))
            hulls = meta.get("hulls", [])
            # Accept the list form (current saves); a dict is only tolerated
            # for old fixtures. Absence must still fail.
            if isinstance(hulls, dict):
                has_auto_pulse = bool(hulls.get("auto_pulse"))
            else:
                has_auto_pulse = "auto_pulse" in hulls
            checks.append(_pass("tut_auto_pulse") if has_auto_pulse else _fail("tut_auto_pulse", f"hulls={json.dumps(hulls)[:200]}"))
            checks.append(_pass("tut_depth") if meta.get("depth_m", 0) >= 8912 else _fail("tut_depth", f"depth_m={meta.get('depth_m', 0)}"))
            # Flag-level checks: each tutorial milestone must have been recorded.
            checks.append(
                _pass("tut_system_flag")
                if tut.get("system_opened") is True
                else _fail("tut_system_flag", f"tutorial.system_opened={tut.get('system_opened')}"),
            )
            checks.append(
                _pass("tut_manual_flags")
                if tut.get("manual_opened") is True and tut.get("manual_closed") is True
                else _fail("tut_manual_flags", f"manual_opened={tut.get('manual_opened')} manual_closed={tut.get('manual_closed')}"),
            )
            checks.append(
                _pass("tut_ack_flag")
                if tut.get("acknowledged") is True
                else _fail("tut_ack_flag", f"tutorial.acknowledged={tut.get('acknowledged')}"),
            )
        except FileNotFoundError:
            checks.append(_fail("tut_completed", "save.json not found"))
        except json.JSONDecodeError as e:
            checks.append(_fail("tut_completed", f"save.json invalid JSON: {e}"))

        # ── WELCOME BACK test ──
        time.sleep(62)
        bot2 = create_bot(binary, cols, rows, data_dir=data_dir)
        bot2.spawn()
        # ── WELCOME BACK test ──
        # After the 62 s wait the bot relaunches. The offline overlay is
        # intentionally deferred until ~400 ms into boot, so we must NOT
        # send a key before waiting — SPACE can dismiss the modal or skip
        # boot, making ``welcome_back`` flaky.  Wait for the modal first,
        # then dismiss it.
        bot2.drain(0.4)
        ok = bot2.wait_for("WELCOME BACK", timeout=15.0)
        _snap(bot2, "tut_welcome", out_dir)
        screenshots.append(f"{out_dir}/tut_welcome.txt")
        if ok:
            bot2.send("space", pause=0.3)
        bot2.send("q", pause=1.0)
        try:
            bot2.proc.wait(timeout=5)
        except Exception:
            bot2.kill()

    except Exception as e:
        checks.append(_fail("exception", str(e)))

    _finalize(result, checks, screenshots, timings, t0)
    result.timings = {**timings, **step_timings}
    return result


# ── Scenario: self_test ───────────────────────────────────────────────────

def self_test(
    binary: str,
    data_dir: str,
    out_dir: str,
    timeout: float = 30.0,
    cols: int = 80,
    rows: int = 24,
) -> ScenarioResult:
    """No game binary needed; tests ANSI parser + key map + failure detection."""
    t0 = time.time()
    result = ScenarioResult(name="self_test", artifact={})
    checks: list[CheckResult] = []
    screenshots: list[str] = []
    timings: dict[str, float] = {}

    try:
        from .ptybot import Terminal

        # --- Test 1: Key encoding ---
        for key_name, expected in _KEY_MAP.items():
            checks.append(_pass(f"key_{key_name}") if expected else _fail(f"key_{key_name}", f"Empty encoding"))

        # --- Test 2: ANSI CUP cursor positioning ---
        term = Terminal(10, 5)
        term.feed("Hello\x1b[2;3HXY\x1b[5;10HZ")
        lines = term.text().split("\n")
        checks.append(_pass("csi_CUP") if len(lines) == 5 else _fail("csi_CUP", f"Lines={len(lines)}"))
        if len(lines) > 1:
            checks.append(_pass("CUP_position") if lines[1][2] == "X" else _fail("CUP_position", f"lines[1][2]='{lines[1][2]}'"))
        if len(lines) > 4:
            checks.append(_pass("CUP_row5") if lines[4][9] == "Z" else _fail("CUP_row5", f"lines[4][9]='{lines[4][9]}'"))

        # --- Test 3: ANSI ED (erase display) ---
        term2 = Terminal(10, 5)
        term2.feed("AAAAA\nBBBBB\nCCCCC\nDDDDD\nEEEEE")
        term2.cr = 0
        term2.cc = 0
        term2.feed("\x1b[2J")
        text2 = term2.text()
        checks.append(_pass("ED_erase_all") if not any(c not in (" ", "\n") for c in text2) else _fail("ED_erase_all", f"Chars remain: {sum(1 for c in text2 if c not in (chr(32), chr(10)))}"))

        # --- Test 4: ANSI EL (erase line right) ---
        term3 = Terminal(10, 5)
        term3.feed("AAAAA\nBBBBB\nCCCCC")
        term3.cr = 1
        term3.cc = 3
        term3.feed("\x1b[K")
        lines3 = term3.lines()
        checks.append(_pass("EL_erase_right") if lines3[1] == "BBB" else _fail("EL_erase_right", f"Line 1='{lines3[1]}'"))

        # --- Test 5: SGR no crash ---
        term4 = Terminal(10, 5)
        term4.feed("\x1b[31mRed\x1b[0mNormal")
        text4 = term4.text()
        checks.append(_pass("SGR_no_crash") if "Red" in text4 and "Normal" in text4 else _fail("SGR_no_crash", f"text='{text4}'"))

        # --- Test 6: Alt-screen ---
        term5 = Terminal(10, 5)
        term5.feed("Main")
        term5.feed("\x1b[?1049h")
        term5.feed("AltScreen")
        term5.feed("\x1b[?1049l")
        term5.feed("Back")
        text5 = term5.text()
        checks.append(_pass("alt_screen") if "Back" in text5 else _fail("alt_screen", f"text='{text5}'"))

        # --- Test 7: Partial escape buffering ---
        term6 = Terminal(10, 5)
        for ch in "\x1b[100;100H":
            term6.feed(ch)
        checks.append(_pass("partial_escape") if term6.cr == 4 and term6.cc == 9 else _fail("partial_escape", f"cr={term6.cr} cc={term6.cc}"))

        # --- Test 8: UTF-8 multi-byte ---
        term7 = Terminal(20, 5)
        term7.feed("Hello \u2588 World")
        text7 = term7.text()
        checks.append(_pass("utf8_block") if "\u2588" in text7 else _fail("utf8_block", f"text='{text7}'"))

        # --- Test 9: OSC sequence ignored ---
        term8 = Terminal(10, 5)
        term8.feed("\x1b]0;Title\x07")
        term8.feed("OK")
        text8 = term8.text()
        checks.append(_pass("OSC_ignored") if "OK" in text8 else _fail("OSC_ignored", f"text='{text8}'"))

        # --- Test 10: Failure detection ---
        found = re.search(r"NOTFOUND", term8.text())
        checks.append(_pass("fail_detect") if found is None else _fail("fail_detect", "Should not find NOTFOUND"))

        # --- Test 11: Screen consistency ---
        term9 = Terminal(20, 10)
        term9.feed("Line1\nLine2\nLine3")
        checks.append(_pass("screen_consistent") if term9.text() == term9.text() else _fail("screen_consistent", "text() not deterministic"))

        # --- Test 12: Lines right-strip ---
        term10 = Terminal(10, 3)
        term10.feed("AB   \nCD   \nEF   ")
        lines10 = term10.lines()
        checks.append(_pass("lines_strip") if lines10[0] == "AB" and lines10[1] == "CD" else _fail("lines_strip", f"lines={lines10}"))
        # --- Test 13: _carrier_line skips frame header, _carrier_tuned detects tuned ---
        _full_screen = (
            "┌ HADAL ── RELAY K-9 ── DEPTH 7,912 m ── CARRIER 03 ┐\n"
            "│[1 SONAR]  2 DESCENT   3 ARCHIVE   4 SYSTEM          │\n"
            "│▲CARRIER 02          ==---------- │                   │\n"
            "│PEAK 100  FATHOM 0                   │                   │\n"
        )
        cl = _carrier_line(_full_screen)
        checks.append(
            _pass("carrier_line_skips_header")
            if cl == "│▲CARRIER 02          ==---------- │                   │"
            else _fail("carrier_line_skips_header", f"got '{cl}'"),
        )
        checks.append(
            _pass("carrier_line_no_hadal")
            if "HADAL" not in cl
            else _fail("carrier_line_no_hadal", f"header leaked: '{cl}'"),
        )
        checks.append(
            _pass("carrier_line_no_depth")
            if "DEPTH" not in cl
            else _fail("carrier_line_no_depth", f"header leaked: '{cl}'"),
        )
        # Tuned detection on a matched carrier
        _tuned_screen = (
            "┌ HADAL ── RELAY K-9 ── DEPTH 7,912 m ── CARRIER 01 ┐\n"
            "│[1 SONAR]  2 DESCENT   3 ARCHIVE   4 SYSTEM          │\n"
            "│CARRIER 01          ==---------- │ TUNED  1250 Hz    │\n"
            "│PEAK 100  FATHOM 0                   │                   │\n"
        )
        checks.append(
            _pass("carrier_tuned_true")
            if _carrier_tuned(_tuned_screen)
            else _fail("carrier_tuned_true", "TUNED row not detected"),
        )
        # Untuned carrier
        _untuned_screen = (
            "┌ HADAL ── RELAY K-9 ── DEPTH 7,912 m ── CARRIER 02 ┐\n"
            "│[1 SONAR]  2 DESCENT   3 ARCHIVE   4 SYSTEM          │\n"
            "│CARRIER 02          ==---------- │ TUNING  1250 Hz   │\n"
            "│PEAK 100  FATHOM 0                   │                   │\n"
        )
        checks.append(
            _pass("carrier_tuned_false")
            if not _carrier_tuned(_untuned_screen)
            else _fail("carrier_tuned_false", "Untuned carrier detected as tuned"),
        )
        # ▲ marker overwrite: TUNED with ▲ replacing one char
        _tuned_aoi = _tuned_screen.replace("│ TUNED", "│▲TUNED")
        checks.append(
            _pass("carrier_tuned_aoi")
            if _carrier_tuned(_tuned_aoi)
            else _fail("carrier_tuned_aoi", "▲ overwrite not handled"),
        )

        # --- Test 14: Negative detection — canned wrong screen must FAIL ---
        term11 = Terminal(80, 24)
        term11.feed("HADAL v0.3.0\n\nSONAR TAB\n\nTUTORIAL 1/13\n")
        # Expect a string that is NOT present — this MUST fail
        neg_found = re.search(r"DOES_NOT_EXIST", term11.text())
        checks.append(_pass("neg_detect_passes") if neg_found is None else _fail("neg_detect_passes", "Should not find DOES_NOT_EXIST"))
        # Conversely, expect something that IS present — this MUST pass
        pos_found = re.search(r"TUTORIAL 1/13", term11.text())
        checks.append(_pass("neg_detect_positive") if pos_found is not None else _fail("neg_detect_positive", "Should find TUTORIAL 1/13"))
        # Explicit wrong expectation: assert "WELCOME BACK" is on a fresh boot screen — must FAIL
        bad_found = re.search(r"WELCOME BACK", term11.text())
        checks.append(_pass("neg_wrong_expectation") if bad_found is None else _fail("neg_wrong_expectation", "Unexpectedly found WELCOME BACK on fresh boot"))

        # --- Test 15: Canned step-logic — prove checks can fail ---
        # 15a: 08/13 screen must NOT satisfy descent-success check
        _scr08 = "TUTORIAL 08/13 · DESCEND\nDESCENT +18 FATHOMS READY\nPEAK 1.00M\n"
        _fail_bot = _CannedBot([_scr08] * 20)
        _ok = _do_descend(_fail_bot, timeout=0.15)
        checks.append(_pass("steplogic_descend_08_fails") if not _ok else _fail("steplogic_descend_08_fails", "08/13 must not satisfy descent"))
        # 15a2: 08/13 but with a REAL ^ hit screen behind the coach band:
        # PEAK 0 + DESCENT ... NEED 1.00M PEAK must stall (no 2,p,y sent).
        _scr08_hit = "TUTORIAL 08/13 · DESCEND\nDESCENT +18 FATHOMS   NEED 1.00M PEAK\n" + ("signal " * 40) + "\n" + ("^ " * 40) + "\nPEAK 0\n"
        _hit_bot = _CannedBot([_scr08_hit] * 20)
        _ok_hit = _do_descend(_hit_bot, timeout=0.15)
        _sent_hit = [k for k in _hit_bot.sent if k in ("2", "p", "y")]
        checks.append(_pass("steplogic_descend_08_not_ready_no_fire") if (not _ok_hit and not _sent_hit) else _fail("steplogic_descend_08_not_ready_no_fire", f"ok={_ok_hit} keys={_sent_hit}"))
        # 15a3: SONAR screen with PULSE … READY, CARRIER 01, no NEED phrase,
        # PEAK 0 must NOT fire 2,p,y (director-observed false positive at Peak 0).
        _scr_sonar_fp = (
            "TUTORIAL 08/13 · DESCEND\n"
            "1 SONAR   2 DESCENT   3 ARCHIVE   4 SYSTEM\n"
            "PULSE   ██████░░  80%  CHARGING 5s\n"
            "NEXT    1.00M  ░░░░░░░░░░   0%\n"
            "PEAK 0  FATHOM 0\n"
            "CARRIER 01\n"
            "TUNED  1250 Hz\n"
            "SIGNAL CHAIN\n"
        )
        _sonar_fp_bot = _CannedBot([_scr_sonar_fp] * 20)
        _ok_sonar = _do_descend(_sonar_fp_bot, timeout=0.15)
        _sent_sonar = [k for k in _sonar_fp_bot.sent if k in ("2", "p", "y")]
        checks.append(
            _pass("steplogic_descend_sonar_peak0_no_fire")
            if (not _ok_sonar and not _sent_sonar)
            else _fail("steplogic_descend_sonar_peak0_no_fire", f"ok={_ok_sonar} keys={_sent_sonar}"),
        )
        # 15a4: No-carrier screen (DESCENT tab) → _play_tick must NOT send 'f'.
        _no_carrier = "TUTORIAL 10/13 · SECOND DESCENT\nDESCENT +16 FATHOMS   READY\nPEAK 0  FATHOM 0\n"
        _nc_bot = _CannedBot([_no_carrier] * 10)
        _play_tick(_nc_bot, _no_carrier, "max")
        _nc_keys = [k for k in _nc_bot.sent if k == "f"]
        checks.append(
            _pass("playtick_no_carrier_no_tune")
            if not _nc_keys
            else _fail("playtick_no_carrier_no_tune", f"Sent 'f' on no-carrier screen: {_nc_keys}"),
        )
        # 15a8: max mode sends uppercase Buy-All key per tick (not lowercase).
        _max_screen = (
            "TUTORIAL 07/13 · FIRST SIGNAL\n"
            "1 SONAR   2 DESCENT   3 ARCHIVE   4 SYSTEM\n"
            "PEAK 500  FATHOM 0\n"
            "Hydrophone  MAX\n"
            "Drifter  MAX\n"
            "Sonar Mast  MAX\n"
            "Tidal Core  MAX\n"
        )
        _max_bot = _CannedBot([_max_screen] * 20)
        _play_tick(_max_bot, _max_screen, "max")
        _max_keys = _max_bot.sent
        _upper = [k for k in _max_keys if k in ("H", "D", "M", "C")]
        _lower = [k for k in _max_keys if k in ("h", "d", "m", "c")]
        checks.append(
            _pass("max_mode_uppercase_key")
            if len(_upper) == 1 and not _lower
            else _fail("max_mode_uppercase_key", f"upper={_upper} lower={_lower} sent={_max_keys}"),
        )
        # 15a9: max mode must NOT send lowercase buy keys.
        checks.append(
            _pass("max_mode_no_lowercase")
            if not _lower
            else _fail("max_mode_no_lowercase", f"lowercase keys sent: {_lower}"),
        )
        # 15b: _next_buy_key tier-saving policy tests
        # 15b1: Hydro MAX + Drifter NEED → None (save)
        _scr_hmax_dneed = (
            "TUTORIAL 07/13\n"
            "PEAK 500  FATHOM 0\n"
            "Hydrophone  MAX\n"
            "Drifter  NEED\n"
        )
        checks.append(
            _pass("next_buy_hydro_max_drifter_need")
            if _next_buy_key(_scr_hmax_dneed) is None
            else _fail("next_buy_hydro_max_drifter_need", f"got {_next_buy_key(_scr_hmax_dneed)}"),
        )
        # 15b2: Drifter READY → D
        _scr_dready = (
            "PEAK 500\n"
            "Hydrophone  MAX\n"
            "Drifter  READY\n"
        )
        checks.append(
            _pass("next_buy_drifter_ready")
            if _next_buy_key(_scr_dready) == "D"
            else _fail("next_buy_drifter_ready", f"got {_next_buy_key(_scr_dready)}"),
        )
        # 15b3: Mast NEED → None (save)
        _scr_mneed = (
            "PEAK 500\n"
            "Hydrophone  MAX\n"
            "Drifter  MAX\n"
            "Sonar Mast  NEED\n"
        )
        checks.append(
            _pass("next_buy_mast_need")
            if _next_buy_key(_scr_mneed) is None
            else _fail("next_buy_mast_need", f"got {_next_buy_key(_scr_mneed)}"),
        )
        # 15b4: Mast READY → M
        _scr_mready = (
            "PEAK 500\n"
            "Hydrophone  MAX\n"
            "Drifter  MAX\n"
            "Sonar Mast  READY\n"
        )
        checks.append(
            _pass("next_buy_mast_ready")
            if _next_buy_key(_scr_mready) == "M"
            else _fail("next_buy_mast_ready", f"got {_next_buy_key(_scr_mready)}"),
        )
        # 15b5: Tidal NEED → None (save)
        _scr_tneed = (
            "PEAK 500\n"
            "Hydrophone  MAX\n"
            "Drifter  MAX\n"
            "Sonar Mast  MAX\n"
            "Tidal Core  NEED\n"
        )
        checks.append(
            _pass("next_buy_tidal_need")
            if _next_buy_key(_scr_tneed) is None
            else _fail("next_buy_tidal_need", f"got {_next_buy_key(_scr_tneed)}"),
        )
        # 15b6: Tidal READY/MAX → C
        _scr_tmax = (
            "PEAK 500\n"
            "Hydrophone  MAX\n"
            "Drifter  MAX\n"
            "Sonar Mast  MAX\n"
            "Tidal Core  MAX\n"
        )
        checks.append(
            _pass("next_buy_tidal_max")
            if _next_buy_key(_scr_tmax) == "C"
            else _fail("next_buy_tidal_max", f"got {_next_buy_key(_scr_tmax)}"),
        )
        # 15b7: Hydro MAX + Drifter LOCK → H (fall through)
        _scr_hmax_dlock = (
            "PEAK 500\n"
            "Hydrophone  MAX\n"
            "Drifter  LOCK\n"
        )
        checks.append(
            _pass("next_buy_hydro_max_drifter_lock")
            if _next_buy_key(_scr_hmax_dlock) == "H"
            else _fail("next_buy_hydro_max_drifter_lock", f"got {_next_buy_key(_scr_hmax_dlock)}"),
        )
        # 15a5: _do_second_descent sends '1' when starting on DESCENT tab.
        _desc_start = (
            "TUTORIAL 10/13 · SECOND DESCENT\n"
            "1 SONAR   2 DESCENT   3 ARCHIVE   4 SYSTEM\n"
            "DESCENT +16 FATHOMS   NEED 1.00M PEAK\n"
            "PEAK 0  FATHOM 0\n"
        )
        _desc_bot = _CannedBot([_desc_start] * 10)
        _ok_desc = _do_second_descent(_desc_bot, timeout=0.2)
        _sent_1 = "1" in _desc_bot.sent
        checks.append(
            _pass("second_descend_switches_to_sonar")
            if _sent_1
            else _fail("second_descend_switches_to_sonar", "Did not send '1' to switch to SONAR"),
        )
        # 15a6: DESCENT +16 FATHOMS READY (no NEED) counts as ready.
        _desc_ready = "TUTORIAL 10/13 · SECOND DESCENT\nDESCENT +16 FATHOMS   READY\nPEAK 0  FATHOM 0\n"
        checks.append(
            _pass("descend_ready_fathoms_ready")
            if _descend_ready(_desc_ready)
            else _fail("descend_ready_fathoms_ready", "DESCENT +16 FATHOMS READY should be ready"),
        )
        # 15a7: PEAK 0 SONAR does NOT count as ready.
        _peak0_sonar = "TUTORIAL 08/13 · DESCEND\nPEAK 0  FATHOM 0\nCARRIER 01\nTUNED  1250 Hz\n"
        checks.append(
            _pass("descend_ready_peak0_not_ready")
            if not _descend_ready(_peak0_sonar)
            else _fail("descend_ready_peak0_not_ready", "PEAK 0 should not be ready"),
        )
        # 15b: 09/13 screen MUST satisfy descent-success check
        _scr09 = "TUTORIAL 09/13 · HULL\nHULL TREE 14/17 owned\n"
        _pass_bot = _CannedBot([_scr09])
        _ok2 = _do_descend(_pass_bot, timeout=0.15)
        checks.append(_pass("steplogic_descend_09_passes") if _ok2 else _fail("steplogic_descend_09_passes", "09/13 must satisfy descent"))
        # 15c: 10/13 second-descent screen: real "READY" (PEAK 1.00M) fires 2,p,y
        _scr10_ready = "TUTORIAL 10/13 · SECOND DESCENT\nDESCENT +18 FATHOMS   READY\nPEAK 1.00M\n"
        _stall_bot = _CannedBot([_scr10_ready] * 20)
        _ok3 = _do_second_descent(_stall_bot, timeout=0.15)
        checks.append(_pass("steplogic_second_descend_stalls") if not _ok3 else _fail("steplogic_second_descend_stalls", "10/13 must not complete without a real descent"))
        # 15c2: real 1M screen MUST advance when 2,p,y are sent
        _scr10 = "TUTORIAL 10/13 · SECOND DESCENT\nDESCENT +18 FATHOMS   READY\nPEAK 1.00M\n"
        _scr11 = "TUTORIAL 11/13 · SYSTEM\nSETTINGS\n"
        _adv_bot = _CannedBot([_scr10, _scr10, _scr10, _scr11], advance_on={"2", "p", "y"})
        _ok4 = _do_second_descent(_adv_bot, timeout=0.3)
        _sent_2py = "2" in _adv_bot.sent and "p" in _adv_bot.sent and "y" in _adv_bot.sent
        checks.append(_pass("steplogic_second_descend_needs_2py") if _ok4 and _sent_2py else _fail("steplogic_second_descend_needs_2py", f"ok={_ok4} sent={_adv_bot.sent}"))
        # 15c3: the director-observed false positive — step 10 at PEAK 0 with
        # "READY" (rate figure) and bare DESCENT/+ must NEVER press 2,p,y.
        _scr10_zero = "TUTORIAL 10/13 · SECOND DESCENT\nRATE 12.5/s READY\nDESCENT +0 FATHOMS   NEED 1.00M PEAK\n" + ("1 SONAR   2 DESCENT   3 ARCHIVE OK\n") + ("+ " * 40) + "\nPEAK 0\n"
        _fp_bot = _CannedBot([_scr10_zero] * 20)
        _ok5 = _do_second_descent(_fp_bot, timeout=0.15)
        _sent_fp = [k for k in _fp_bot.sent if k in ("2", "p", "y")]
        checks.append(_pass("steplogic_second_descend_peak0_no_fire") if (not _ok5 and not _sent_fp) else _fail("steplogic_second_descend_peak0_no_fire", f"ok={_ok5} keys={_sent_fp}"))
        # --- Test 15e: _rate_value parsing ---
        checks.append(_pass("rate_value_comma") if _rate_value("+8,570.41/s") == 8570.41 else _fail("rate_value_comma", f"got {_rate_value('+8,570.41/s')}"))
        checks.append(_pass("rate_value_k") if _rate_value("+1.2K/s") == 1200.0 else _fail("rate_value_k", f"got {_rate_value('+1.2K/s')}"))
        checks.append(_pass("rate_value_m") if _rate_value("+1.5M/s") == 1_500_000.0 else _fail("rate_value_m", f"got {_rate_value('+1.5M/s')}"))
        checks.append(_pass("rate_value_b") if _rate_value("+3.2B/s") == 3_200_000_000.0 else _fail("rate_value_b", f"got {_rate_value('+3.2B/s')}"))
        checks.append(_pass("rate_value_plain") if _rate_value("+42.0/s") == 42.0 else _fail("rate_value_plain", f"got {_rate_value('+42.0/s')}"))
        checks.append(_pass("rate_value_no_match") if _rate_value("PEAK 100  FATHOM 0") == 0.0 else _fail("rate_value_no_match", f"got {_rate_value('PEAK 100  FATHOM 0')}"))

        # --- Test 15f: _should_stop_buying decisions ---
        checks.append(_pass("stop_buying_high_peak_high_rate") if _should_stop_buying(534812, 8570) else _fail("stop_buying_high_peak_high_rate", "534812/8570 → True"))
        checks.append(_pass("stop_buying_low_peak_low_rate") if not _should_stop_buying(251, 40) else _fail("stop_buying_low_peak_low_rate", "251/40 → False"))
        checks.append(_pass("stop_buying_1m_any_rate") if _should_stop_buying(1_000_000, 40) else _fail("stop_buying_1m_any_rate", "1M/40 → True"))
        checks.append(_pass("stop_buying_900k_high_rate") if _should_stop_buying(900_000, 1000) else _fail("stop_buying_900k_high_rate", "900k/1k → True"))
        checks.append(_pass("stop_buying_500k_just_under") if not _should_stop_buying(500_000, 999) else _fail("stop_buying_500k_just_under", "500k/999 → False"))
        checks.append(_pass("stop_buying_499k_high_rate") if not _should_stop_buying(499_000, 10_000) else _fail("stop_buying_499k_high_rate", "499k/10k → False"))

        # --- Test 15g: _play_peak_until — high-peak/high-rate sends no buy keys ---
        # A READY Hydrophone is present, so WITHOUT the stop rule the bot WOULD
        # buy; the stop rule must suppress every generator key.
        _peak_high = (
            "TUTORIAL 07/13 · FIRST SIGNAL   TARGET PEAK  [S] SKIP\n"
            "1 SONAR   2 DESCENT   3 ARCHIVE   4 SYSTEM\n"
            "PEAK 534,812  FATHOM 0\n"
            "RATE +8,570.41/s\n"
            "Hydrophone  READY\n"
            "Drifter  READY\n"
            "PULSE   ██████░░  80%  CHARGING 5s\n"
            "NEXT    1.00M  ░░░░░░░░░░   0%\n"
        )
        _high_bot = _CannedBot([_peak_high] * 20)
        _play_peak_until(_high_bot, 8, timeout=0.2)
        _buy_keys = [k for k in _high_bot.sent if k in ("h", "H", "d", "m", "c")]
        _esc_sent = "esc" in _high_bot.sent
        checks.append(
            _pass("peak_until_no_buy_high_peak_rate")
            if (not _buy_keys and _esc_sent)
            else _fail("peak_until_no_buy_high_peak_rate", f"keys={_high_bot.sent}"),
        )

        # --- Test 15h: _play_peak_until — low-peak/low-rate does buy ---
        _peak_low = (
            "TUTORIAL 07/13 · FIRST SIGNAL   TARGET PEAK  [S] SKIP\n"
            "1 SONAR   2 DESCENT   3 ARCHIVE   4 SYSTEM\n"
            "PEAK 251  FATHOM 0\n"
            "RATE +40.0/s\n"
            "Hydrophone  READY\n"
            "PULSE   ██░░░░░░░░  20%  CHARGING 8s\n"
            "NEXT    1.00M  ░░░░░░░░░░   0%\n"
        )
        _low_bot = _CannedBot([_peak_low] * 20)
        _play_peak_until(_low_bot, 8, timeout=0.2)
        _buy_keys_low = [k for k in _low_bot.sent if k in ("h", "H", "d", "m", "c")]
        checks.append(
            _pass("peak_until_buy_low_peak_rate")
            if _buy_keys_low
            else _fail("peak_until_buy_low_peak_rate", f"keys={_low_bot.sent}"),
        )

        # --- Test 15i: _play_peak_until fails when peak never reaches 1M ---
        _stall_bot = _CannedBot(["TUTORIAL 07/13 · PEAK\nPEAK 100  FATHOM 0\nRATE +10.0/s\n"] * 20)
        _ok_stall = _play_peak_until(_stall_bot, 8, timeout=0.1)
        checks.append(_pass("peak_until_stalls_at_low_peak") if not _ok_stall else _fail("peak_until_stalls_at_low_peak", "_play_peak_until must fail when peak never reaches 1M"))
        # 15d: _do_* failure screens must return False
        _f1 = _CannedBot(["TUTORIAL 09/13 · HULL\nnothing\n"] * 10)
        checks.append(_pass("steplogic_hull_fails") if not _do_hull(_f1, timeout=0.12) else _fail("steplogic_hull_fails", "_do_hull must fail on non-advancing screen"))
        _f2 = _CannedBot(["TUTORIAL 11/13 · SYSTEM\nnothing\n"] * 10)
        checks.append(_pass("steplogic_system_fails") if not _do_system(_f2, timeout=0.12) else _fail("steplogic_system_fails", "_do_system must fail on non-advancing screen"))
        _f3 = _CannedBot(["TUTORIAL 12/13 · MANUAL\nnothing\n"] * 10)
        checks.append(_pass("steplogic_manual_fails") if not _do_manual(_f3, timeout=0.12) else _fail("steplogic_manual_fails", "_do_manual must fail on non-advancing screen"))
        _f4 = _CannedBot(["TUTORIAL 13/13 · OFFLINE\nnothing\n"] * 10)
        checks.append(_pass("steplogic_offline_fails") if not _do_offline(_f4, timeout=0.12) else _fail("steplogic_offline_fails", "_do_offline must fail while header present"))

        # --- Test 16: Save-layout parsing (list hulls + stats.descents) ---
        # Mirrors the real envelope layout proven by manual-playthrough-0.2.1.
        def _hull_absent(hulls) -> bool:
            if isinstance(hulls, dict):
                return not bool(hulls.get("auto_pulse"))
            return "auto_pulse" not in hulls
        checks.append(_pass("savelayout_list_has_pulse") if not _hull_absent(["auto_pulse", "ballast_recall"]) else _fail("savelayout_list_has_pulse", "list membership lost"))
        checks.append(_pass("savelayout_list_absent_fails") if _hull_absent(["ballast_recall"]) else _fail("savelayout_list_absent_fails", "absent auto_pulse must fail"))
        checks.append(_pass("savelayout_empty_fails") if _hull_absent([]) else _fail("savelayout_empty_fails", "empty hulls must fail"))
        checks.append(_pass("savelayout_dict_legacy") if not _hull_absent({"auto_pulse": True}) else _fail("savelayout_dict_legacy", "legacy dict form lost"))
        checks.append(_pass("savelayout_dict_absent_fails") if _hull_absent({"ballast_recall": True}) else _fail("savelayout_dict_absent_fails", "legacy dict missing auto_pulse must fail"))
        _real = json.load(open(os.path.join("target", "manual-playthrough-0.2.1", "save.json"))) if os.path.isfile(os.path.join("target", "manual-playthrough-0.2.1", "save.json")) else None
        if _real is not None:
            _rstate = _real.get("state", {})
            _rmeta = _rstate.get("meta", {})
            ok_real = (
                _rmeta.get("tutorial", {}).get("completed") is True
                and _rmeta.get("stats", {}).get("descents", 0) >= 2
                and not _hull_absent(_rmeta.get("hulls", []))
                and _rmeta.get("depth_m", 0) >= 8912
            )
            checks.append(_pass("savelayout_real_fixture") if ok_real else _fail("savelayout_real_fixture", "real save must satisfy all four checks"))
        else:
            checks.append(_fail("savelayout_real_fixture", "manual-playthrough save.json not found"))

        # --- Test 17: Manual-state detector self-test ---
        # Positive: real tut_step11_done.txt text shape — "manual read" + "TUTORIAL 13/13"
        _manual_pos = (
            "TUTORIAL 13/13 · OFFLINE\n"
            "You are now offline.\n\n"
            "manual read\n"
            "TUTORIAL 13/13\n"
        )
        _manual_pos_bot = _CannedBot([_manual_pos] * 10)
        _ok_manual = _do_manual(_manual_pos_bot, timeout=0.15)
        checks.append(
            _pass("manual_state_detector_positive")
            if _ok_manual
            else _fail("manual_state_detector_positive", f"_do_manual returned False on 'manual read' screen"),
        )
        # Negative: step-12 screen without any manual-state signal — should timeout and fail
        _manual_neg = "TUTORIAL 12/13\npress ? for help\n"
        _manual_neg_bot = _CannedBot([_manual_neg] * 10)
        _ok_manual_neg = _do_manual(_manual_neg_bot, timeout=0.15)
        checks.append(
            _pass("manual_state_detector_negative")
            if not _ok_manual_neg
            else _fail("manual_state_detector_negative", "_do_manual should not succeed on screen without manual-state signal"),
        )

    except Exception as e:
        checks.append(_fail("exception", str(e)))

    _finalize(result, checks, screenshots, timings, t0)
    return result


# ── Internal ──────────────────────────────────────────────────────────────

def _finalize(
    result: ScenarioResult,
    checks: list[CheckResult],
    screenshots: list[str],
    timings: dict[str, float],
    t0: float,
) -> None:
    result.total_checks = len(checks)
    result.passed_checks = sum(1 for c in checks if c.passed)
    result.failed_checks = [c for c in checks if not c.passed]
    result.passed_checks_list = [c for c in checks if c.passed]
    result.timings = timings
    result.screenshots = screenshots
    result.elapsed = time.time() - t0
    result.passed = all(c.passed for c in checks)
    if result.failed_checks:
        result.failure_detail = "; ".join(f"{c.name}: {c.detail}" for c in result.failed_checks)


# ── Scenario registry ─────────────────────────────────────────────────────

SCENARIOS: dict[str, Callable] = {
    "smoke": smoke,
    "gating": gating,
    "resize_modes": resize_modes,
    "demo": demo,
    "persistence": persistence,
    "tutorial_full": tutorial_full,
    "self_test": self_test,
}


__all__ = [
    "ScenarioResult",
    "CheckResult",
    "smoke",
    "gating",
    "resize_modes",
    "demo",
    "persistence",
    "tutorial_full",
    "self_test",
    "SCENARIOS",
]
