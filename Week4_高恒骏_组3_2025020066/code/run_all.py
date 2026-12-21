#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键重跑 Week4：生成数据 -> 画图 -> 自检，并把输出写入 run_log.txt。"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE_DIR = ROOT / "code"

SCRIPTS = [
    "task1_generate_scan.py",
    "task1_make_anomaly.py",
    "task1_filter_scan.py",
    "task2_points_laser.py",
    "task3_base_transform.py",
    "retest_adjustment.py",
    "make_diagrams.py",
    "check_week4.py",
]


def main():
    lines = ["Week4 full run log\n", "Command: python code/run_all.py\n\n"]
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    failed = False
    for script in SCRIPTS:
        command = [sys.executable, str(CODE_DIR / script)]
        lines.append("$ python code/{0}\n".format(script))
        print("$ python code/{0}".format(script))
        process = subprocess.run(
            command,
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if process.stdout:
            lines.append(process.stdout)
            print(process.stdout, end="")
        if process.stderr:
            lines.append("[stderr]\n" + process.stderr)
            print(process.stderr, end="")
        lines.append("\n[exit {0}]\n\n".format(process.returncode))
        if process.returncode != 0:
            failed = True
            break
    result_text = "".join(lines)
    result_text += "RESULT: {0}\n".format("FAILED" if failed else "ALL SCRIPTS SUCCEEDED")
    (ROOT / "run_log.txt").write_text(result_text, encoding="utf-8", newline="\n")
    print("RESULT: {0}".format("FAILED" if failed else "ALL SCRIPTS SUCCEEDED"))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
