#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务 3：把激光点与每束起点换到 base_link，并做一次反算核对。

正变换（laser -> base）：p_base = R_z(yaw) * p_laser + t
    每束起点固定为激光原点在 base 下的安装平移 t。
逆变换（base -> laser）：p_laser = R_z(-yaw) * (p_base - t)
"""

import math

from laser_common import (
    INPUT_DIR,
    RESULTS_DIR,
    load_json,
    read_csv_dicts,
    save_json,
    write_csv,
)

TOLERANCE_M = 0.001
INVERSE_CHECK_BEAM = 65  # 左墙 60° 那束，与任务 2 手算束一致


def main():
    laser_rows = read_csv_dicts(RESULTS_DIR / "points_laser.csv")
    install = load_json(INPUT_DIR / "install.json")
    translation = install["translation_m"]
    tx = float(translation["x"])
    ty = float(translation["y"])
    yaw_deg = float(install["yaw_deg"])
    yaw = math.radians(yaw_deg)
    cos_y = math.cos(yaw)
    sin_y = math.sin(yaw)

    base_rows = []
    for row in laser_rows:
        x = float(row["x_laser_m"])
        y = float(row["y_laser_m"])
        hit_x = tx + cos_y * x - sin_y * y
        hit_y = ty + sin_y * x + cos_y * y
        base_rows.append(
            [
                int(row["beam_id"]),
                "{0:.9f}".format(tx),
                "{0:.9f}".format(ty),
                "{0:.9f}".format(hit_x),
                "{0:.9f}".format(hit_y),
            ]
        )

    write_csv(
        RESULTS_DIR / "points_base.csv",
        ["beam_id", "origin_x_m", "origin_y_m", "hit_x_m", "hit_y_m"],
        base_rows,
    )

    # 重新读回 CSV，按实际交付的舍入结果做反算核对
    base_stored = read_csv_dicts(RESULTS_DIR / "points_base.csv")
    laser_ids = [int(row["beam_id"]) for row in laser_rows]
    base_ids = [int(row["beam_id"]) for row in base_stored]
    rows_equal = len(base_stored) == len(laser_rows)
    ids_equal = laser_ids == base_ids

    laser_by_id = {int(row["beam_id"]): row for row in laser_rows}
    max_roundtrip = 0.0
    for row in base_stored:
        beam_id = int(row["beam_id"])
        ox = float(row["origin_x_m"])
        oy = float(row["origin_y_m"])
        hx = float(row["hit_x_m"])
        hy = float(row["hit_y_m"])
        dx = hx - ox
        dy = hy - oy
        back_x = cos_y * dx + sin_y * dy
        back_y = -sin_y * dx + cos_y * dy
        original = laser_by_id[beam_id]
        error = math.hypot(
            back_x - float(original["x_laser_m"]),
            back_y - float(original["y_laser_m"]),
        )
        max_roundtrip = max(max_roundtrip, error)

    chosen = next(row for row in base_stored if int(row["beam_id"]) == INVERSE_CHECK_BEAM)
    ox = float(chosen["origin_x_m"])
    oy = float(chosen["origin_y_m"])
    hx = float(chosen["hit_x_m"])
    hy = float(chosen["hit_y_m"])
    dx = hx - ox
    dy = hy - oy
    back_x = cos_y * dx + sin_y * dy
    back_y = -sin_y * dx + cos_y * dy
    original = laser_by_id[INVERSE_CHECK_BEAM]
    original_x = float(original["x_laser_m"])
    original_y = float(original["y_laser_m"])
    error_x = back_x - original_x
    error_y = back_y - original_y
    error_norm = math.hypot(error_x, error_y)
    origins_constant = all(
        abs(float(row["origin_x_m"]) - tx) <= 1e-12
        and abs(float(row["origin_y_m"]) - ty) <= 1e-12
        for row in base_stored
    )

    checks = {
        "input_points": "results/points_laser.csv",
        "output_points": "results/points_base.csv",
        "install": install,
        "yaw_rad": yaw,
        "header_order": [
            "beam_id",
            "origin_x_m",
            "origin_y_m",
            "hit_x_m",
            "hit_y_m",
        ],
        "rows_laser": len(laser_rows),
        "rows_base": len(base_stored),
        "row_counts_equal": rows_equal,
        "beam_ids_equal": ids_equal,
        "all_origins_equal_install_translation": origins_constant,
        "inverse_check": {
            "beam_id": INVERSE_CHECK_BEAM,
            "laser_point_m": [original_x, original_y],
            "base_ray": {
                "origin_m": [ox, oy],
                "hit_m": [hx, hy],
            },
            "hit_minus_translation_m": [dx, dy],
            "after_rotate_minus_yaw_m": [back_x, back_y],
            "abs_error_x_m": abs(error_x),
            "abs_error_y_m": abs(error_y),
            "euclidean_error_m": error_norm,
            "tolerance_m": TOLERANCE_M,
            "pass": error_norm <= TOLERANCE_M,
        },
        "max_roundtrip_error_m": max_roundtrip,
        "max_roundtrip_within_tolerance": max_roundtrip <= TOLERANCE_M,
        "all_checks_pass": bool(
            rows_equal
            and ids_equal
            and origins_constant
            and error_norm <= TOLERANCE_M
            and max_roundtrip <= TOLERANCE_M
        ),
    }
    save_json(RESULTS_DIR / "base_checks.json", checks)

    print(
        "[task3] wrote points_base.csv with {0} rows; rows_equal={1}, ids_equal={2}".format(
            len(base_stored), rows_equal, ids_equal
        )
    )
    print(
        "[task3] install: t=({0:.2f}, {1:.2f}) m, yaw={2:.3f}° ({3:.9f} rad)".format(
            tx, ty, yaw_deg, yaw
        )
    )
    print(
        "[task3] inverse beam {0}: base hit=({1:.6f}, {2:.6f}) -> laser=({3:.9f}, {4:.9f}), error={5:.3e} m".format(
            INVERSE_CHECK_BEAM, hx, hy, back_x, back_y, error_norm
        )
    )
    print(
        "[task3] max round-trip error over all {0} beams = {1:.3e} m".format(
            len(base_stored), max_roundtrip
        )
    )


if __name__ == "__main__":
    main()
