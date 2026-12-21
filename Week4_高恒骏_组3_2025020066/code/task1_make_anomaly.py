#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务 1：在原始扫描副本中注入缺测、越界和端点探针。

输入：results/scan.json、input/anomaly_plan.csv
输出：results/scan_anomaly.json、results/anomaly_injections_applied.csv

注意：只修改 ranges_m 中被点名的束，不删除数组元素、不改束号。
"""

import argparse

from laser_common import (
    INPUT_DIR,
    RESULTS_DIR,
    beam_angle_deg,
    format_value,
    load_json,
    read_csv_dicts,
    save_json,
    write_csv,
)


def main():
    parser = argparse.ArgumentParser(description="Create the corrupted scan copy")
    parser.add_argument("--scan", default=str(RESULTS_DIR / "scan.json"))
    parser.add_argument("--plan", default=str(INPUT_DIR / "anomaly_plan.csv"))
    parser.add_argument("--out", default=str(RESULTS_DIR / "scan_anomaly.json"))
    parser.add_argument(
        "--applied", default=str(RESULTS_DIR / "anomaly_injections_applied.csv")
    )
    args = parser.parse_args()

    scan = load_json(args.scan)
    plan = read_csv_dicts(args.plan)
    ranges = list(scan["ranges_m"])
    applied_rows = []
    seen = set()

    for entry in plan:
        beam_id = int(entry["beam_id"])
        if beam_id < 0 or beam_id >= len(ranges):
            raise ValueError("beam_id out of range: {0}".format(beam_id))
        if beam_id in seen:
            raise ValueError("duplicate beam_id in plan: {0}".format(beam_id))
        seen.add(beam_id)
        old_value = ranges[beam_id]
        raw_new = (entry.get("new_value") or "").strip()
        new_value = None if raw_new == "" else float(raw_new)
        ranges[beam_id] = new_value
        applied_rows.append(
            [
                beam_id,
                "{0:.3f}".format(beam_angle_deg(scan, beam_id)),
                format_value(old_value, 9),
                format_value(new_value, 9),
                entry.get("kind", ""),
                entry.get("note", ""),
            ]
        )

    anomaly = dict(scan)
    anomaly["ranges_m"] = ranges
    save_json(args.out, anomaly)
    write_csv(
        args.applied,
        [
            "beam_id",
            "angle_deg",
            "original_range_m",
            "new_range_m",
            "kind",
            "note",
        ],
        applied_rows,
    )
    changed = sum(1 for row in applied_rows if row[2] != row[3])
    print("[task1-anomaly] wrote {0} ({1} injected, {2} total beams)".format(
        args.out, changed, len(ranges)
    ))
    print("[task1-anomaly] applied log -> {0}".format(args.applied))


if __name__ == "__main__":
    main()
