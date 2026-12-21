#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务 1：由两面直角墙生成一帧 2D 扫描（几何距离，尚未按量程过滤）。

用法：
    python code/task1_generate_scan.py
可选择：
    python code/task1_generate_scan.py --settings input/scan_settings.json \
        --walls input/walls.json --out results/scan.json
"""

import argparse
from collections import Counter

from laser_common import (
    INPUT_DIR,
    RESULTS_DIR,
    beam_angle_deg,
    format_value,
    load_json,
    save_json,
    select_wall,
    write_csv,
)


def generate_scan(settings, walls):
    """按任务书公式生成 scan 字典和逐束计算轨迹。"""
    num_beams = int(settings["num_beams"])
    if num_beams <= 0:
        raise ValueError("num_beams must be positive")
    ranges = []
    trace = []
    for beam_id in range(num_beams):
        angle = beam_angle_deg(settings, beam_id)
        distance, wall, front, left = select_wall(angle, walls)
        ranges.append(distance)
        trace.append(
            {
                "beam_id": beam_id,
                "angle_deg": angle,
                "front_candidate_m": front,
                "left_candidate_m": left,
                "selected_wall": wall,
                "range_m": distance,
            }
        )
    scan = {
        "frame_id": settings["frame_id"],
        "angle_min_deg": settings["angle_min_deg"],
        "angle_increment_deg": settings["angle_increment_deg"],
        "range_min_m": settings["range_min_m"],
        "range_max_m": settings["range_max_m"],
        "ranges_m": ranges,
    }
    return scan, trace


def write_trace(path, trace):
    rows = []
    for item in trace:
        rows.append(
            [
                item["beam_id"],
                "{0:.3f}".format(item["angle_deg"]),
                format_value(item["front_candidate_m"], 9),
                format_value(item["left_candidate_m"], 9),
                item["selected_wall"] if item["selected_wall"] else "none",
                format_value(item["range_m"], 9),
            ]
        )
    write_csv(
        path,
        [
            "beam_id",
            "angle_deg",
            "front_candidate_m",
            "left_candidate_m",
            "selected_wall",
            "range_m",
        ],
        rows,
    )


def main():
    parser = argparse.ArgumentParser(description="Generate Week4 raw laser scan")
    parser.add_argument("--settings", default=str(INPUT_DIR / "scan_settings.json"))
    parser.add_argument("--walls", default=str(INPUT_DIR / "walls.json"))
    parser.add_argument("--out", default=str(RESULTS_DIR / "scan.json"))
    parser.add_argument(
        "--trace", default=str(RESULTS_DIR / "scan_generation_trace.csv")
    )
    args = parser.parse_args()

    settings = load_json(args.settings)
    walls = load_json(args.walls)
    scan, trace = generate_scan(settings, walls)
    scan["ranges_m"] = [
        round(value, 12) if value is not None else None for value in scan["ranges_m"]
    ]
    save_json(args.out, scan)
    write_trace(args.trace, trace)

    wall_counts = Counter(item["selected_wall"] for item in trace if item["range_m"] is not None)
    inside = sum(
        1
        for value in scan["ranges_m"]
        if value is not None
        and scan["range_min_m"] <= value <= scan["range_max_m"]
    )
    print("[task1] wrote {0} ({1} beams)".format(args.out, len(scan["ranges_m"])))
    print(
        "[task1] frame={0} angle=[{1}, {2}] step={3} range=[{4}, {5}]".format(
            scan["frame_id"],
            scan["angle_min_deg"],
            scan["angle_min_deg"]
            + scan["angle_increment_deg"] * (len(scan["ranges_m"]) - 1),
            scan["angle_increment_deg"],
            scan["range_min_m"],
            scan["range_max_m"],
        )
    )
    print(
        "[task1] candidates: front={0} left={1} none={2}".format(
            wall_counts.get("front", 0),
            wall_counts.get("left", 0),
            count_none(trace),
        )
    )
    print(
        "[task1] inside raw range (before filtering): {0} / {1}".format(
            inside, len(scan["ranges_m"])
        )
    )
    print("[task1] trace -> {0}".format(args.trace))


def count_none(trace):
    return sum(1 for item in trace if item["range_m"] is None)


if __name__ == "__main__":
    main()
