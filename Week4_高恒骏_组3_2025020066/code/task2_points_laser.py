#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务 2：重读原始 scan.json，按原束号还原角度并计算全部有效雷达点。

输出：
    results/points_laser.csv          beam_id,angle_deg,range_m,x_laser_m,y_laser_m
    results/laser_points_checks.json  墙面偏差统计与两束手算记录
"""

import math

from laser_common import (
    INPUT_DIR,
    RESULTS_DIR,
    beam_angle_deg,
    classify_range,
    load_json,
    save_json,
    select_wall,
    wall_candidates,
    write_csv,
)

TOLERANCE_M = 0.001
MANUAL_BEAM_IDS = (45, 65)  # 45 -> 前墙, 65 -> 左墙
WALL_CN = {"front": "前墙", "left": "左墙", "none": "无交点"}


def main():
    scan = load_json(RESULTS_DIR / "scan.json")
    walls = load_json(INPUT_DIR / "walls.json")
    range_min = scan["range_min_m"]
    range_max = scan["range_max_m"]
    rows = []
    counts = {"front": 0, "left": 0, "none": 0}
    max_error = {"front": 0.0, "left": 0.0}
    valid_ids = []

    for beam_id, value in enumerate(scan["ranges_m"]):
        if classify_range(value, range_min, range_max) is not None:
            continue
        angle = beam_angle_deg(scan, beam_id)
        theta = math.radians(angle)
        x = value * math.cos(theta)
        y = value * math.sin(theta)
        _, wall, _, _ = select_wall(angle, walls)
        counts[wall] = counts.get(wall, 0) + 1
        if wall == "front":
            error = abs(x - walls["front_wall_x_m"])
            max_error["front"] = max(max_error["front"], error)
        elif wall == "left":
            error = abs(y - walls["left_wall_y_m"])
            max_error["left"] = max(max_error["left"], error)
        rows.append(
            [
                beam_id,
                "{0:.3f}".format(angle),
                "{0:.9f}".format(value),
                "{0:.9f}".format(x),
                "{0:.9f}".format(y),
            ]
        )
        valid_ids.append(beam_id)

    write_csv(
        RESULTS_DIR / "points_laser.csv",
        ["beam_id", "angle_deg", "range_m", "x_laser_m", "y_laser_m"],
        rows,
    )

    manual = []
    for beam_id in MANUAL_BEAM_IDS:
        angle = beam_angle_deg(scan, beam_id)
        front, left, cos_t, sin_t = wall_candidates(angle, walls)
        distance, wall, _, _ = select_wall(angle, walls)
        x = distance * cos_t
        y = distance * sin_t
        if wall == "front":
            offset = x - walls["front_wall_x_m"]
        elif wall == "left":
            offset = y - walls["left_wall_y_m"]
        else:
            offset = None
        hand_calc = (
            "θ = {amin} + {bid} × {inc} = {angle:.3f}°；"
            "前墙候选 a/cosθ = {a:.1f}/cos{angle:.3f}° = {front:.6f} m；"
            "左墙候选 b/sinθ = {b:.1f}/sin{angle:.3f}° = {left:.6f} m；"
            "取较小者 → {wallcn} r = {r:.6f} m；"
            "x = r·cosθ = {x:.6f} m，y = r·sinθ = {y:.6f} m；"
            "墙面偏差 = {offset:.9f} m"
        ).format(
            amin=scan["angle_min_deg"],
            bid=beam_id,
            inc=scan["angle_increment_deg"],
            angle=angle,
            a=walls["front_wall_x_m"],
            b=walls["left_wall_y_m"],
            front=front if front is not None else float("nan"),
            left=left if left is not None else float("nan"),
            wallcn=WALL_CN[wall],
            r=distance,
            x=x,
            y=y,
            offset=offset,
        )
        manual.append(
            {
                "beam_id": beam_id,
                "angle_deg": angle,
                "cos_theta": cos_t,
                "sin_theta": sin_t,
                "front_candidate_m": front,
                "left_candidate_m": left,
                "selected_wall": wall,
                "range_m": distance,
                "x_laser_m": x,
                "y_laser_m": y,
                "wall_offset_m": offset,
                "hand_calc": hand_calc,
            }
        )

    summary = {
        "input_scan": "results/scan.json",
        "field_order": ["beam_id", "angle_deg", "range_m", "x_laser_m", "y_laser_m"],
        "angle_rule": "angle_deg = angle_min_deg + beam_id * angle_increment_deg (original beam_id)",
        "row_count": len(rows),
        "valid_beam_ids": valid_ids,
        "wall_counts": counts,
        "tolerance_m": TOLERANCE_M,
        "max_wall_abs_error_m": max_error,
        "all_wall_errors_within_tolerance": all(
            value <= TOLERANCE_M for value in max_error.values()
        ),
        "manual_checks": manual,
    }
    save_json(RESULTS_DIR / "laser_points_checks.json", summary)

    print("[task2] wrote points_laser.csv with {0} rows".format(len(rows)))
    print(
        "[task2] wall counts: front={0}, left={1}".format(
            counts["front"], counts["left"]
        )
    )
    print(
        "[task2] max |wall offset|: front={0:.9f} m, left={1:.9f} m (tolerance {2} m)".format(
            max_error["front"], max_error["left"], TOLERANCE_M
        )
    )
    for item in manual:
        print(
            "[task2] manual beam {0}: angle={1:.3f}°, r={2:.6f} m, ({3:.6f}, {4:.6f}), offset={5:.9f} m".format(
                item["beam_id"],
                item["angle_deg"],
                item["range_m"],
                item["x_laser_m"],
                item["y_laser_m"],
                item["wall_offset_m"],
            )
        )


if __name__ == "__main__":
    main()
