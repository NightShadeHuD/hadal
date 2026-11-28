#!/usr/bin/env python3
"""HADAL automated playtest — CLI runner.

Usage
-----
    python -m tools.playtest.run --binary hadal --scenario smoke
    python -m tools.playtest.run --binary hadal --scenario all
    python -m tools.playtest.run --binary hadal --scenario smoke,gating --json

Options
-------
    --binary PATH         Path to HADAL binary (required, except self_test)
    --scenario NAME       Scenario: smoke|gating|resize_modes|demo|
                          persistence|tutorial_full|self_test|all (default: all)
    --data-root DIR       Root for per-scenario data dirs (default: platform-specific)
    --out DIR             Output directory for screenshots/results (default: target/playtest)
    --timeout SECS        Per-scenario timeout override (0 = scenario default)
    --cols COLS           Terminal width (default: 80)
    --rows ROWS           Terminal height (default: 24)
    --json                Write results.json
    --keep                Keep data dirs on success (default: clean up)
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from playtest.scenarios import SCENARIOS, ScenarioResult, CheckResult
from playtest.ptybot import create_bot


def clean_data_dir(data_dir: str) -> None:
    if os.path.isdir(data_dir):
        shutil.rmtree(data_dir)


def make_data_dir(data_root: str, scenario_name: str) -> str:
    d = os.path.join(data_root, scenario_name)
    clean_data_dir(d)
    os.makedirs(d, exist_ok=True)
    return d


def run_scenario(
    name: str,
    binary: str,
    data_dir: str,
    out_dir: str,
    timeout: float,
    cols: int,
    rows: int,
) -> ScenarioResult:
    scenario_fn = SCENARIOS.get(name)
    if scenario_fn is None:
        print(f"[playtest] ERROR: unknown scenario '{name}'")
        print(f"[playtest] Available: {', '.join(SCENARIOS.keys())}")
        sys.exit(1)

    print(f"\n{'='*60}")
    print(f"[playtest] Running: {name}")
    print(f"[playtest] Binary: {binary}")
    print(f"[playtest] Data:   {data_dir}")
    print(f"[playtest] Timeout: {timeout}s")
    print(f"{'='*60}")

    t0 = time.time()
    result = scenario_fn(
        binary=binary,
        data_dir=data_dir,
        out_dir=out_dir,
        timeout=timeout,
        cols=cols,
        rows=rows,
    )
    result.elapsed = time.time() - t0

    status = "PASS" if result.passed else "FAIL"
    print(f"\n[{status}] {name}: {result.passed_checks}/{result.total_checks} checks passed ({result.elapsed:.1f}s)")

    for c in result.passed_checks_list:
        detail = f" — {c.detail}" if c.detail else ""
        print(f"  [✓] {c.name}{detail}")

    for c in result.failed_checks:
        detail = f" — {c.detail}" if c.detail else ""
        print(f"  [✗] {c.name}{detail}")

    if result.timings:
        print(f"\n  Timings:")
        for k, v in result.timings.items():
            print(f"    {k}: {v:.2f}s")

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="HADAL automated playtest runner")
    parser.add_argument("--binary", default=None, help="Path to HADAL binary")
    parser.add_argument(
        "--scenario",
        default="all",
        help="Scenario: smoke|gating|resize_modes|demo|persistence|tutorial_full|self_test|all",
    )
    parser.add_argument("--data-root", default=None, help="Root for per-scenario data dirs")
    parser.add_argument("--out", default="target/playtest", help="Output directory")
    parser.add_argument("--timeout", type=float, default=0, help="Per-scenario timeout override (0 = scenario default)")
    parser.add_argument("--cols", type=int, default=80, help="Terminal width (cols)")
    parser.add_argument("--rows", type=int, default=24, help="Terminal height (rows)")
    parser.add_argument("--json", action="store_true", help="Write results.json")
    parser.add_argument("--keep", action="store_true", help="Keep data dirs on success")

    args = parser.parse_args()

    # Resolve the output dir to an absolute path so `--out target/playtest`
    # is honored deterministically from any CWD (including WSL on /mnt/c/...).
    args.out = os.path.abspath(args.out)

    # Platform-aware default data root
    if args.data_root is None:
        if sys.platform == "win32":
            args.data_root = os.path.join(os.environ.get("TEMP", "C:\\temp"), "hadal-playtest")
        else:
            args.data_root = "/tmp/hadal-playtest"

    if args.scenario != "self_test" and not args.binary:
        print("[playtest] ERROR: --binary is required (except for self_test)")
        sys.exit(1)
    if args.binary and not os.path.isfile(args.binary):
        print(f"[playtest] ERROR: binary not found: {args.binary}")
        sys.exit(1)

    try:
        proc = subprocess.Popen(
            [args.binary, "--version"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        out, _ = proc.communicate(timeout=5)
        version = out.decode("utf-8", "replace").strip()
    except Exception:
        version = "unknown"

    if args.scenario == "all":
        scenarios = list(SCENARIOS.keys())
    else:
        scenarios = [s.strip() for s in args.scenario.split(",")]

    for s in scenarios:
        if s not in SCENARIOS:
            print(f"[playtest] ERROR: unknown scenario '{s}'")
            print(f"[playtest] Available: {', '.join(SCENARIOS.keys())}")
            sys.exit(1)

    os.makedirs(args.out, exist_ok=True)

    default_timeouts = {
        "smoke": 180.0,
        "gating": 120.0,
        "resize_modes": 180.0,
        "demo": 60.0,
        "persistence": 120.0,
        "tutorial_full": 2400.0,
        "self_test": 30.0,
    }

    results: list[ScenarioResult] = []
    overall_start = time.time()

    for name in scenarios:
        data_dir = make_data_dir(args.data_root, name)
        timeout = args.timeout if args.timeout else default_timeouts.get(name, 300.0)
        try:
            result = run_scenario(name, args.binary, data_dir, args.out, timeout, args.cols, args.rows)
        except Exception as e:
            result = ScenarioResult(name=name, passed=False, failure_detail=str(e))
            result.total_checks = 0
            result.failed_checks = [CheckResult(name="exception", passed=False, detail=str(e))]
            print(f"\n[FAIL] {name}: exception — {e}")
        results.append(result)

        if not args.keep:
            clean_data_dir(data_dir)

    print(f"\n{'='*60}")
    print(f"[playtest] SUMMARY")
    print(f"{'='*60}")
    print(f"{'Scenario':<20} {'Status':<8} {'Checks':<12} {'Time':>8}")
    print(f"{'-'*20} {'-'*8} {'-'*12} {'-'*8}")

    for r in results:
        status = "PASS" if r.passed else "FAIL"
        checks = f"{r.passed_checks}/{r.total_checks}"
        print(f"{r.name:<20} {status:<8} {checks:<12} {r.elapsed:>7.1f}s")

    total_passed = sum(1 for r in results if r.passed)
    total = len(results)
    print(f"\n{total_passed}/{total} scenarios passed ({(time.time()-overall_start):.1f}s total)")

    if args.json:
        results_data = {
            "binary": args.binary,
            "version": version,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "scenarios": [],
        }
        for r in results:
            rdata = {
                "name": r.name,
                "passed": r.passed,
                "total_checks": r.total_checks,
                "passed_checks": r.passed_checks,
                "failed_checks": [
                    {"name": c.name, "detail": c.detail}
                    for c in r.failed_checks
                ],
                "timings": r.timings,
                "screenshots": r.screenshots,
                "failure_detail": r.failure_detail,
                "elapsed": r.elapsed,
            }
            results_data["scenarios"].append(rdata)

        results_path = os.path.join(args.out, "results.json")
        with open(results_path, "w") as f:
            json.dump(results_data, f, indent=2)
        print(f"\nResults written to: {results_path}")

    any_failed = any(not r.passed for r in results)
    sys.exit(1 if any_failed else 0)


if __name__ == "__main__":
    main()
