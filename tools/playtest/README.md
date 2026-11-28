# HADAL Automated Playtest Suite

Reusable bot-driven playtest framework for HADAL's TUI.

## Quick start

```bash
# Linux/macOS (real PTY)
python3 tools/playtest/run.py --binary ./hadal --scenario smoke --json

# WSL (run from Windows, target WSL binary)
python3 tools/playtest/run.py --binary /mnt/c/path/to/hadal --scenario all --json

# Linux/macOS (required — real PTY)
python3 tools/playtest/run.py --binary ./hadal --scenario smoke --json

# WSL (run from Windows host, target WSL binary)
python3 tools/playtest/run.py --binary /home/user/hadal-v0.2.2-x86_64-unknown-linux-musl/hadal --scenario all --json

## Runtime expectations

| Scenario | Timeout | What it tests |
|---|---|---|
| `self_test` | 30 s | ANSI parser, key encoding, failure detection (no game binary needed) |
| `smoke` | 3 min | Boot → coach step 0/1 → pulse → wrong-key nudge → save+exit |
| `gating` | 2 min | Input gating at step 0: tab keys blocked, wrong keys nudge, q quits |
| `resize_modes` | 3 min | Resize storms, `--ascii`, `--color 16`/`none`, reduce-motion |
| `demo` | 1 min | `--demo` isolation: no data dir, no coach, tabs 1-4 render |
| `persistence` | 2 min | Save/quit, corrupt-primary→backup, stale `.tmp` cleanup, headless cmds |
| `tutorial_full` | 40 min | Drive all 13 tutorial steps end-to-end; step-transition checks target the *next* step (e.g. descent waits for 09/13) and assert state changes, so they fail if a key is ignored. Not yet proven end-to-end. |

## Platform support

### Linux/macOS (required)
Real PTY via ``pty.openpty`` + ``select`` drain. Terminal size is honored via ``TIOCSWINSZ``.
This is the only supported mode; resize and reduce-motion tests require a real PTY.

### WSL
Run the Python driver on Windows, pointing at a Linux binary in WSL.
```bash
python3 tools/playtest/run.py --binary /home/user/hadal-v0.2.2-x86_64-unknown-linux-musl/hadal --scenario all
```

### Windows (not supported)
The pipe fallback was removed — it cannot simulate a real terminal and produced
invalid evidence (e.g. ``[Errno 22] Invalid argument`` on Windows).
To run on Windows, use WSL and point ``--binary`` at the Linux binary.

### Skip condition
If ``pty``/``termios``/``fcntl`` are unavailable (Linux/macOS),
the driver exits with code **77** and a clear message.

## How to add a scenario

1. Add a function `my_scenario(binary, data_dir, out_dir, timeout, cols, rows)` → `ScenarioResult`
2. Register it in `SCENARIOS` dict in `scenarios.py`
3. Add to `default_timeouts` in `run.py`
4. Document in this README

Each scenario creates a fresh `--data-dir`, kills orphans, and cleans up on completion.

## CI caveat

`tutorial_full` is **on-demand / nightly**, not the default gate. It takes 20-40 minutes
and depends on the full tutorial progression. The default gate runs `smoke`, `gating`,
`resize_modes`, `demo`, and `persistence` only.

## Evidence layout

Per-scenario artifacts go to `target/playtest/`:

```
target/playtest/
├── results.json          # machine-readable results
├── smoke_boot.txt        # screenshot text
├── smoke_boot.raw        # raw ANSI bytes
├── smoke_coach0.txt
├── smoke_wrong_key.txt
├── smoke_step1.txt
├── gating_step0.txt
├── resize_60x20.txt
├── resize_restored.txt
├── resize_140x40.txt
├── demo_boot.txt
├── demo_tab1.txt
├── demo_tab2.txt
├── demo_tab3.txt
├── demo_tab4.txt
├── persist_save.txt
├── tut_boot.txt
├── tut_step0_done.txt
├── ... (per-step screenshots)
└── tut_welcome.txt
```

## Known limitations

- Windows: the pipe fallback was removed; only Linux/macOS (real PTY) is supported
- Mouse event simulation is not implemented (click gating is tested via key-only scenarios)
- `tutorial_full` requires the game to actually run for 20-40 minutes; no acceleration/faking
- The suite uses the published v0.2.2 Linux-musl binary for evidence; local builds are fine for iteration
