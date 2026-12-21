#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""复测报告里的一处调整：初版视场 ±30° 看不到左墙，改为 ±70° 后重测。

输出 results/adjustment_retest.json，供报告“调整与复测”一节引用。
"""

from collections import Counter

from laser_common import (
    INPUT_DIR,
    RESULTS_DIR,
    classify_range,
    load_json,
    save_json,
)
from task1_generate_scan import generate_scan


def evaluate(settings, walls):
    scan, trace = generate_scan(settings, walls)
    range_min = scan["range_min_m"]
    range_max = scan["range_max_m"]
    valid = []
    rejected = Counter()
    wall_counts = Counter()
    for item, value in zip(trace, scan["ranges_m"]):
        reason = classify_range(value, range_min, range_max)
        if reason is None:
            valid.append(item["beam_id"])
            wall_counts[item["selected_wall"]] += 1
        else:
            rejected[reason] += 1
    front = wall_counts.get("front", 0)
    left = wall_counts.get("left", 0)
    return {
        "settings": {
            "frame_id": settings["frame_id"],
            "angle_min_deg": settings["angle_min_deg"],
            "angle_increment_deg": settings["angle_increment_deg"],
            "num_beams": settings["num_beams"],
            "range_min_m": settings["range_min_m"],
            "range_max_m": settings["range_max_m"],
        },
        "angle_max_deg": settings["angle_min_deg"]
        + settings["angle_increment_deg"] * (settings["num_beams"] - 1),
        "total_beams": len(scan["ranges_m"]),
        "valid_count": len(valid),
        "front_valid_count": front,
        "left_valid_count": left,
        "rejected_count": sum(rejected.values()),
        "rejected_by_reason": dict(sorted(rejected.items())),
        "valid_beam_ids": valid,
        "coverage_pass": front >= 2 and left >= 2,
    }


def main():
    walls = load_json(INPUT_DIR / "walls.json")
    before_settings = load_json(INPUT_DIR / "scan_settings_v0.json")
    after_settings = load_json(INPUT_DIR / "scan_settings.json")
    before = evaluate(before_settings, walls)
    after = evaluate(after_settings, walls)
    result = {
        "adjustment": "首角视场由 [-30°, +30°] 扩大到 [-70°, +70°]（步长 2° 不变，量程 0.2–4.0 m 不变）",
        "reason": "初版每一束都与前墙相交，左墙没有有效点，不满足每面墙至少两个独立有效点",
        "before": before,
        "after": after,
        "conclusion": "调整后前墙 59 点、左墙 7 点，两面墙覆盖检查通过；5 束斜前方超量程读数按规则剔除",
    }
    save_json(RESULTS_DIR / "adjustment_retest.json", result)
    for label, item in (("before", before), ("after", after)):
        print(
            "[retest] {0}: FOV=[{1:.1f}, {2:.1f}] beams={3}, valid={4} (front={5}, left={6}), rejected={7} {8}, pass={9}".format(
                label,
                item["settings"]["angle_min_deg"],
                item["angle_max_deg"],
                item["total_beams"],
                item["valid_count"],
                item["front_valid_count"],
                item["left_valid_count"],
                item["rejected_count"],
                item["rejected_by_reason"],
                item["coverage_pass"],
            )
        )


if __name__ == "__main__":
    main()
