"""Run the complete Week-5 pipeline from the Week5 directory.

This invokes each stage in a separate Python process, so the reload check is a
real fresh-process read-back as required by the brief.  All command output is
written to ``logs/run_all.log``.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(cmd: list[str], log_handle, env: dict[str, str]) -> None:
    print("$", " ".join(cmd))
    log_handle.write("\n$ " + " ".join(cmd) + "\n")
    proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    if proc.stdout:
        print(proc.stdout, end="")
        log_handle.write(proc.stdout)
    if proc.stderr:
        print(proc.stderr, end="", file=sys.stderr)
        log_handle.write("\n[stderr]\n" + proc.stderr)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(cmd)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-tests", action="store_true")
    args = parser.parse_args()

    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    points = ROOT.parent / "Week4" / "points_base.csv"
    if not points.exists():
        raise FileNotFoundError(
            f"{points} is missing; copy the Week-4 points_base.csv into ../Week4")

    with (logs / "run_all.log").open("w", encoding="utf-8") as log_handle:
        log_handle.write(f"run started {datetime.now().astimezone().isoformat()}\n")
        log_handle.write(f"working directory: {ROOT}\n")
        if not args.skip_tests:
            run([sys.executable, "-m", "unittest", "discover", "-s", "src/tests",
                 "-t", ".", "-v"], log_handle, env)
        run([sys.executable, "-m", "src.bag_inventory",
             "--bag", "../week5_laser.bag",
             "--out", "handoff/bag_inventory.json"], log_handle, env)
        run([sys.executable, "-m", "src.handoff_validation",
             "--bag", "../week5_laser.bag",
             "--out-dir", "handoff"], log_handle, env)
        for resolution, config in (("0p05", "config/res_0p05.json"),
                                   ("0p10", "config/res_0p10.json")):
            map_dir = f"results/res_{resolution}"
            run([sys.executable, "-m", "src.build_map", "--config", config],
                log_handle, env)
            run([sys.executable, "-m", "src.scoring",
                 "--map-dir", map_dir, "--points-csv", "../Week4/points_base.csv",
                 "--beam-id", "45", "--offsets-config", "config/scoring.json"],
                log_handle, env)
            run([sys.executable, "-m", "src.repeat_conflict",
                 "--map-dir", map_dir, "--repetitions", "20"], log_handle, env)
            run([sys.executable, "-m", "src.verify_reload",
                 "--map-dir", map_dir, "--points-csv", "../Week4/points_base.csv",
                 "--beam-id", "45"], log_handle, env)
        run([sys.executable, "-m", "src.compare_resolution",
             "--first", "results/res_0p05", "--second", "results/res_0p10",
             "--out-dir", "results"], log_handle, env)
        log_handle.write(f"\nrun finished {datetime.now().astimezone().isoformat()}\n")
    print("pipeline complete; see logs/run_all.log")


if __name__ == "__main__":
    main()

