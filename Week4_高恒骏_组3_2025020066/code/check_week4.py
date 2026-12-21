#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Week4 独立自检：不调用生成脚本的核心函数，而是重新计算并逐项对照交付文件。

用法：python code/check_week4.py
结果同时写入 results/check_week4_report.txt；失败时退出码为 1。
"""

import math
import re
from pathlib import Path

from laser_common import (
    IMAGES_DIR,
    INPUT_DIR,
    RESULTS_DIR,
    ROOT,
    load_json,
    read_csv_dicts,
    write_text,
)

TOL = 1e-9
WALL_TOL = 0.001
EXPECTED_IMAGES = [
    "01_scene_dimensions.png",
    "02_raw_scan.png",
    "03_anomaly_filter.png",
    "04_points_laser.png",
    "05_frames_install.png",
    "06_base_rays.png",
]
RAW_VALID_IDS = list(range(5, 71))
ANOMALY_VALID_IDS = [
    beam_id
    for beam_id in range(5, 71)
    if beam_id not in {5, 10, 20, 30, 35, 45, 50, 55, 60}
]


class Checks:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.lines = []
        self.failures = []

    def section(self, title):
        line = "\n== {0} ==".format(title)
        print(line)
        self.lines.append(line)

    def check(self, condition, message):
        if condition:
            self.passed += 1
            line = "[PASS] {0}".format(message)
        else:
            self.failed += 1
            self.failures.append(message)
            line = "[FAIL] {0}".format(message)
        print(line)
        self.lines.append(line)
        return bool(condition)

    def skip(self, message):
        self.skipped += 1
        line = "[SKIP] {0}".format(message)
        print(line)
        self.lines.append(line)

    def close(self, path):
        summary = (
            "\nSUMMARY: passed={0}, failed={1}, skipped={2}\n".format(
                self.passed, self.failed, self.skipped
            )
            + (
                "ALL CHECKS PASSED\n"
                if self.failed == 0
                else "FAILED: " + "; ".join(self.failures) + "\n"
            )
        )
        print(summary)
        self.lines.append(summary)
        write_text(path, "".join(self.lines) + summary)


def local_candidates(angle_deg, walls):
    theta = math.radians(angle_deg)
    c = math.cos(theta)
    s = math.sin(theta)
    front = walls["front_wall_x_m"] / c if c > 1e-12 else None
    left = walls["left_wall_y_m"] / s if s > 1e-12 else None
    return front, left


def local_wall(angle_deg, walls):
    front, left = local_candidates(angle_deg, walls)
    choices = []
    if front is not None:
        choices.append((front, "front"))
    if left is not None:
        choices.append((left, "left"))
    if not choices:
        return None, None
    distance, wall = min(choices, key=lambda item: item[0])
    return distance, wall


def local_classify(value, range_min, range_max):
    if value is None:
        return "missing"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "invalid_type"
    if not math.isfinite(value):
        return "not_finite"
    if value < range_min:
        return "below_min"
    if value > range_max:
        return "above_max"
    return None


def expected_scan(settings, walls):
    values = []
    for beam_id in range(settings["num_beams"]):
        angle = settings["angle_min_deg"] + beam_id * settings["angle_increment_deg"]
        distance, _ = local_wall(angle, walls)
        values.append(distance)
    return values


def close(a, b, tol=1e-9):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def ids_of(rows):
    return [int(row["beam_id"]) for row in rows]


def main():
    checks = Checks()
    checks.lines.append("Week4 self-check report\n")

    # ------------------------------------------------------------ files
    checks.section("1. Required files")
    input_files = [
        INPUT_DIR / "walls.json",
        INPUT_DIR / "scan_settings.json",
        INPUT_DIR / "scan_settings_v0.json",
        INPUT_DIR / "install.json",
        INPUT_DIR / "anomaly_plan.csv",
    ]
    result_files = [
        RESULTS_DIR / "scan.json",
        RESULTS_DIR / "scan_anomaly.json",
        RESULTS_DIR / "scan_generation_trace.csv",
        RESULTS_DIR / "anomaly_injections_applied.csv",
        RESULTS_DIR / "filter_records_raw.csv",
        RESULTS_DIR / "filter_records_anomaly.csv",
        RESULTS_DIR / "valid_beam_ids_raw.txt",
        RESULTS_DIR / "valid_beam_ids_anomaly.txt",
        RESULTS_DIR / "rejected_beams_raw.csv",
        RESULTS_DIR / "rejected_beams_anomaly.csv",
        RESULTS_DIR / "filter_summary.json",
        RESULTS_DIR / "points_laser.csv",
        RESULTS_DIR / "laser_points_checks.json",
        RESULTS_DIR / "points_base.csv",
        RESULTS_DIR / "base_checks.json",
        RESULTS_DIR / "adjustment_retest.json",
    ]
    for path in input_files + result_files:
        checks.check(path.exists(), "exists: {0}".format(path.relative_to(ROOT)))
    for name in EXPECTED_IMAGES:
        path = IMAGES_DIR / name
        checks.check(path.exists() and path.stat().st_size > 5000, "figure exists: images/{0}".format(name))

    # ------------------------------------------------------------ scan
    checks.section("2. Raw scan (task 1)")
    walls = load_json(INPUT_DIR / "walls.json")
    settings = load_json(INPUT_DIR / "scan_settings.json")
    scan = load_json(RESULTS_DIR / "scan.json")
    required_order = [
        "frame_id",
        "angle_min_deg",
        "angle_increment_deg",
        "range_min_m",
        "range_max_m",
        "ranges_m",
    ]
    checks.check(list(scan.keys()) == required_order, "scan.json has exactly the six required fields in order")
    checks.check(scan["frame_id"] == "laser", "frame_id is laser")
    checks.check(scan["angle_min_deg"] == settings["angle_min_deg"], "angle_min_deg matches settings")
    checks.check(scan["angle_increment_deg"] == settings["angle_increment_deg"], "angle_increment_deg matches settings")
    checks.check(scan["range_min_m"] == settings["range_min_m"], "range_min_m matches settings")
    checks.check(scan["range_max_m"] == settings["range_max_m"], "range_max_m matches settings")
    checks.check(len(scan["ranges_m"]) == settings["num_beams"] == 71, "scan has 71 beams")
    expected = expected_scan(settings, walls)
    checks.check(
        all(close(actual, wanted, 1e-9) for actual, wanted in zip(scan["ranges_m"], expected)),
        "all 71 ranges equal independent recomputation (tolerance 1e-9 m)",
    )
    checks.check(sum(1 for value in scan["ranges_m"] if value is None) == 0, "raw scan has no no-intersection beams")
    # 平行判定与端点
    checks.check(local_candidates(90.0, walls)[0] is None, "theta=+90 deg skips the front wall (parallel)")
    checks.check(local_candidates(0.0, walls)[1] is None, "theta=0 deg skips the left wall (parallel)")
    checks.check(local_candidates(-90.0, walls) == (None, None), "theta=-90 deg has no wall candidate")
    checks.check(scan["ranges_m"][5] == 4.0, "beam 5 (-60 deg) sits exactly on range_max=4.0 m")
    checks.check(4.0 <= scan["range_max_m"] and scan["ranges_m"][5] <= scan["range_max_m"], "upper endpoint is accepted by inclusive rule")
    checks.check(2.0 <= scan["range_max_m"], "theta=0 hits the front wall at r=2.0 m")

    # ------------------------------------------------------------ anomaly
    checks.section("3. Anomaly copy (task 1)")
    anomaly = load_json(RESULTS_DIR / "scan_anomaly.json")
    plan = read_csv_dicts(INPUT_DIR / "anomaly_plan.csv")
    expected_anomaly = list(scan["ranges_m"])
    for entry in plan:
        beam_id = int(entry["beam_id"])
        raw = (entry.get("new_value") or "").strip()
        expected_anomaly[beam_id] = None if raw == "" else float(raw)
    checks.check(anomaly["ranges_m"] == expected_anomaly, "anomaly copy applies exactly the 11 planned edits")
    checks.check(len(plan) == 11, "anomaly plan has 11 edits")
    checks.check(anomaly["ranges_m"][25] == 0.2, "beam 25 is a lower-endpoint probe (0.2 m)")
    checks.check(anomaly["ranges_m"][65] == 4.0, "beam 65 is an upper-endpoint probe (4.0 m)")
    checks.check(anomaly["ranges_m"][5] is None and anomaly["ranges_m"][45] is None and anomaly["ranges_m"][55] is None, "beams 5/45/55 are null (missing)")
    applied = read_csv_dicts(RESULTS_DIR / "anomaly_injections_applied.csv")
    checks.check(len(applied) == 11, "applied injection log has 11 rows")
    checks.check(
        ids_of(applied) == [int(entry["beam_id"]) for entry in plan],
        "injection log preserves the plan's beam ids and order",
    )

    # ------------------------------------------------------------ filtering
    checks.section("4. Filtering and beam ids (task 1)")
    summary = load_json(RESULTS_DIR / "filter_summary.json")
    rmin = scan["range_min_m"]
    rmax = scan["range_max_m"]
    raw_expected_valid = [
        i for i, value in enumerate(scan["ranges_m"]) if local_classify(value, rmin, rmax) is None
    ]
    anomaly_expected_valid = [
        i for i, value in enumerate(anomaly["ranges_m"]) if local_classify(value, rmin, rmax) is None
    ]
    raw_expected_rejected = [
        i for i in range(len(scan["ranges_m"])) if i not in set(raw_expected_valid)
    ]
    anomaly_expected_rejected = [
        i for i in range(len(anomaly["ranges_m"])) if i not in set(anomaly_expected_valid)
    ]
    checks.check(raw_expected_valid == RAW_VALID_IDS, "raw valid ids are exactly 5..70")
    checks.check(anomaly_expected_valid == ANOMALY_VALID_IDS, "anomaly valid ids equal the expected 57-set")
    checks.check(summary["raw"]["valid_count"] == 66, "raw filter keeps 66 beams")
    checks.check(summary["raw"]["rejected_count"] == 5, "raw filter rejects 5 beams")
    checks.check(summary["raw"]["rejected_by_reason"] == {"above_max": 5}, "raw rejects are all above_max")
    checks.check(summary["anomaly"]["valid_count"] == 57, "anomaly filter keeps 57 beams")
    checks.check(summary["anomaly"]["rejected_count"] == 14, "anomaly filter rejects 14 beams")
    checks.check(
        summary["anomaly"]["rejected_by_reason"] == {"above_max": 8, "below_min": 3, "missing": 3},
        "anomaly rejection reasons: above_max 8, below_min 3, missing 3",
    )
    checks.check(summary["raw"]["valid_beam_ids"] == RAW_VALID_IDS, "raw summary lists original valid beam ids")
    checks.check(summary["anomaly"]["valid_beam_ids"] == ANOMALY_VALID_IDS, "anomaly summary lists original valid beam ids")
    checks.check(summary["anomaly"]["rejected_beam_ids"] == sorted(anomaly_expected_rejected), "anomaly rejected ids are complete and sorted")

    for tag, valid_ids, rejected_ids in (
        ("raw", raw_expected_valid, raw_expected_rejected),
        ("anomaly", anomaly_expected_valid, anomaly_expected_rejected),
    ):
        valid_txt = [
            int(line.strip())
            for line in (RESULTS_DIR / "valid_beam_ids_{0}.txt".format(tag)).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        checks.check(valid_txt == valid_ids, "{0} valid id file has the original ids".format(tag))
        records = read_csv_dicts(RESULTS_DIR / "filter_records_{0}.csv".format(tag))
        checks.check(len(records) == 71, "{0} filter trace has all 71 beams".format(tag))
        checks.check(ids_of(records) == list(range(71)), "{0} filter trace keeps beam ids 0..70 in order".format(tag))
        checks.check(
            all(local_classify(ranges_value, rmin, rmax) == (None if row["kept"] == "yes" else row["reason"])
                for ranges_value, row in zip((scan if tag == "raw" else anomaly)["ranges_m"], records)),
            "{0} filter trace decisions match independent classification".format(tag),
        )
        rejected = read_csv_dicts(RESULTS_DIR / "rejected_beams_{0}.csv".format(tag))
        checks.check(ids_of(rejected) == rejected_ids, "{0} rejected table lists exactly the rejected beams".format(tag))
        checks.check(
            all(row["kept"] == ("yes" if int(row["beam_id"]) in set(valid_ids) else "no") for row in records),
            "{0} kept flags agree with id sets".format(tag),
        )
    checks.check(
        anomaly["ranges_m"][25] == 0.2 and 25 in ANOMALY_VALID_IDS and anomaly["ranges_m"][65] == 4.0 and 65 in ANOMALY_VALID_IDS,
        "lower and upper endpoint probes are both kept",
    )

    # ------------------------------------------------------------ points
    checks.section("5. Laser points (task 2)")
    points = read_csv_dicts(RESULTS_DIR / "points_laser.csv")
    point_header = ["beam_id", "angle_deg", "range_m", "x_laser_m", "y_laser_m"]
    with open(RESULTS_DIR / "points_laser.csv", "r", encoding="utf-8-sig", newline="") as stream:
        header_line = stream.readline().strip().lstrip("\ufeff")
    checks.check(header_line == ",".join(point_header), "points_laser.csv header matches the required order")
    checks.check(len(points) == 66, "points_laser.csv has 66 data rows")
    checks.check(ids_of(points) == RAW_VALID_IDS, "points_laser.csv keeps original valid beam ids (no renumbering)")
    checks.check(
        all(
            close(float(row["angle_deg"]), scan["angle_min_deg"] + int(row["beam_id"]) * scan["angle_increment_deg"], 1e-9)
            for row in points
        ),
        "every point angle is reconstructed from its original beam_id",
    )
    max_formula_error = 0.0
    wall_counts = {"front": 0, "left": 0, "none": 0}
    max_wall_error = {"front": 0.0, "left": 0.0}
    for row in points:
        beam_id = int(row["beam_id"])
        angle = scan["angle_min_deg"] + beam_id * scan["angle_increment_deg"]
        range_m = scan["ranges_m"][beam_id]
        theta = math.radians(angle)
        x = range_m * math.cos(theta)
        y = range_m * math.sin(theta)
        max_formula_error = max(
            max_formula_error,
            abs(float(row["x_laser_m"]) - x),
            abs(float(row["y_laser_m"]) - y),
        )
        _, wall = local_wall(angle, walls)
        wall_counts[wall] += 1
        if wall == "front":
            max_wall_error["front"] = max(max_wall_error["front"], abs(x - walls["front_wall_x_m"]))
        elif wall == "left":
            max_wall_error["left"] = max(max_wall_error["left"], abs(y - walls["left_wall_y_m"]))
    checks.check(max_formula_error <= 1e-6, "all point coordinates match r*cos(theta), r*sin(theta) within 1e-6 m")
    checks.check(wall_counts == {"front": 59, "left": 7, "none": 0}, "point wall counts: front 59, left 7")
    checks.check(wall_counts["front"] >= 2 and wall_counts["left"] >= 2, "each wall has at least two independent valid points")
    checks.check(
        max_wall_error["front"] <= WALL_TOL and max_wall_error["left"] <= WALL_TOL,
        "all points lie within {0} m of their walls".format(WALL_TOL),
    )
    checks.check(
        max_wall_error["front"] < 1e-6 and max_wall_error["left"] < 1e-6,
        "wall deviations are at CSV rounding level (< 1e-6 m)",
    )
    laser_checks = load_json(RESULTS_DIR / "laser_points_checks.json")
    checks.check(laser_checks["row_count"] == 66, "laser checks record 66 rows")
    checks.check(laser_checks["tolerance_m"] == WALL_TOL, "laser checks tolerance is 0.001 m")
    checks.check(len(laser_checks["manual_checks"]) == 2, "two manual-check beams are recorded")
    checks.check(
        [item["beam_id"] for item in laser_checks["manual_checks"]] == [45, 65],
        "manual-check beams are 45 and 65",
    )
    for item in laser_checks["manual_checks"]:
        beam_id = item["beam_id"]
        angle = scan["angle_min_deg"] + beam_id * scan["angle_increment_deg"]
        front, left = local_candidates(angle, walls)
        distance, wall = local_wall(angle, walls)
        theta = math.radians(angle)
        x = distance * math.cos(theta)
        y = distance * math.sin(theta)
        checks.check(
            item["selected_wall"] == wall and close(item["range_m"], distance, 1e-9),
            "manual beam {0} selects the same wall and range".format(beam_id),
        )
        checks.check(
            close(item["x_laser_m"], x, 1e-9) and close(item["y_laser_m"], y, 1e-9),
            "manual beam {0} coordinates match recomputation".format(beam_id),
        )
        offset = x - walls["front_wall_x_m"] if wall == "front" else y - walls["left_wall_y_m"]
        checks.check(
            abs(offset) <= WALL_TOL,
            "manual beam {0} wall offset {1:.9f} m <= 0.001 m".format(beam_id, abs(offset)),
        )
        checks.check(
            close(item["front_candidate_m"], front, 1e-9) and close(item["left_candidate_m"], left, 1e-9),
            "manual beam {0} candidate distances match".format(beam_id),
        )

    # ------------------------------------------------------------ base
    checks.section("6. Base-link rays (task 3)")
    install = load_json(INPUT_DIR / "install.json")
    tx = float(install["translation_m"]["x"])
    ty = float(install["translation_m"]["y"])
    yaw_deg = float(install["yaw_deg"])
    yaw = math.radians(yaw_deg)
    cos_y = math.cos(yaw)
    sin_y = math.sin(yaw)
    base = read_csv_dicts(RESULTS_DIR / "points_base.csv")
    with open(RESULTS_DIR / "points_base.csv", "r", encoding="utf-8-sig", newline="") as stream:
        base_header = stream.readline().strip().lstrip("\ufeff")
    checks.check(base_header == "beam_id,origin_x_m,origin_y_m,hit_x_m,hit_y_m", "points_base.csv header matches the required order")
    checks.check(len(base) == len(points) == 66, "points_base.csv and points_laser.csv both have 66 rows")
    checks.check(ids_of(base) == ids_of(points), "points_base.csv and points_laser.csv have identical beam ids")
    checks.check(yaw_deg != 0.0, "installation yaw is non-zero")
    checks.check(
        all(abs(float(row["origin_x_m"]) - tx) <= 1e-9 and abs(float(row["origin_y_m"]) - ty) <= 1e-9 for row in base),
        "every ray origin equals the installation translation",
    )
    max_forward_error = 0.0
    max_roundtrip_error = 0.0
    laser_by_id = {int(row["beam_id"]): row for row in points}
    for row in base:
        original = laser_by_id[int(row["beam_id"])]
        x = float(original["x_laser_m"])
        y = float(original["y_laser_m"])
        hit_x = tx + cos_y * x - sin_y * y
        hit_y = ty + sin_y * x + cos_y * y
        max_forward_error = max(
            max_forward_error,
            abs(float(row["hit_x_m"]) - hit_x),
            abs(float(row["hit_y_m"]) - hit_y),
        )
        rdx = float(row["hit_x_m"]) - float(row["origin_x_m"])
        rdy = float(row["hit_y_m"]) - float(row["origin_y_m"])
        rback_x = cos_y * rdx + sin_y * rdy
        rback_y = -sin_y * rdx + cos_y * rdy
        max_roundtrip_error = max(
            max_roundtrip_error,
            math.hypot(rback_x - x, rback_y - y),
        )
    checks.check(max_forward_error <= 1e-6, "all base hit points match t + R(yaw)*p_laser within 1e-6 m")
    chosen = base[ids_of(base).index(65)]
    dx = float(chosen["hit_x_m"]) - float(chosen["origin_x_m"])
    dy = float(chosen["hit_y_m"]) - float(chosen["origin_y_m"])
    back_x = cos_y * dx + sin_y * dy
    back_y = -sin_y * dx + cos_y * dy
    original = laser_by_id[65]
    inverse_error = math.hypot(back_x - float(original["x_laser_m"]), back_y - float(original["y_laser_m"]))
    checks.check(inverse_error <= WALL_TOL, "beam 65 inverse transform error {0:.3e} m <= 0.001 m".format(inverse_error))
    base_checks = load_json(RESULTS_DIR / "base_checks.json")
    checks.check(base_checks["row_counts_equal"] and base_checks["beam_ids_equal"], "base checks confirm row counts and ids")
    checks.check(base_checks["all_checks_pass"], "base_checks.json reports all_checks_pass")
    checks.check(
        close(base_checks["inverse_check"]["euclidean_error_m"], inverse_error, 1e-9),
        "base_checks.json inverse error equals independent recomputation",
    )
    checks.check(
        close(base_checks["max_roundtrip_error_m"], max_roundtrip_error, 1e-9)
        and max_roundtrip_error <= WALL_TOL,
        "max round-trip error {0:.3e} m matches independent recomputation and is within 0.001 m".format(max_roundtrip_error),
    )

    # ------------------------------------------------------------ endpoints & retest
    checks.section("7. Filter endpoints and adjustment retest")
    checks.check(local_classify(0.2, 0.2, 4.0) is None, "0.2 m is accepted (lower endpoint inclusive)")
    checks.check(local_classify(4.0, 0.2, 4.0) is None, "4.0 m is accepted (upper endpoint inclusive)")
    checks.check(local_classify(0.199999, 0.2, 4.0) == "below_min", "below 0.2 m is rejected")
    checks.check(local_classify(4.000001, 0.2, 4.0) == "above_max", "above 4.0 m is rejected")
    checks.check(local_classify(None, 0.2, 4.0) == "missing", "null is rejected as missing")
    checks.check(local_classify(float("nan"), 0.2, 4.0) == "not_finite", "NaN is rejected as not_finite")
    checks.check(local_classify(float("inf"), 0.2, 4.0) == "not_finite", "Inf is rejected as not_finite")
    checks.check(local_classify(True, 0.2, 4.0) == "invalid_type", "boolean is rejected as invalid_type")
    checks.check(local_classify("4.0", 0.2, 4.0) == "invalid_type", "string is rejected as invalid_type")

    retest = load_json(RESULTS_DIR / "adjustment_retest.json")
    checks.check(retest["before"]["total_beams"] == 31, "retest before: 31 beams")
    checks.check(retest["before"]["valid_count"] == 31 and retest["before"]["front_valid_count"] == 31, "retest before: 31 valid, all front wall")
    checks.check(retest["before"]["left_valid_count"] == 0 and not retest["before"]["coverage_pass"], "retest before: left wall has 0 points and coverage fails")
    checks.check(retest["after"]["total_beams"] == 71, "retest after: 71 beams")
    checks.check(retest["after"]["valid_count"] == 66 and retest["after"]["front_valid_count"] == 59, "retest after: 66 valid, 59 front wall")
    checks.check(retest["after"]["left_valid_count"] == 7 and retest["after"]["coverage_pass"], "retest after: 7 left-wall points and coverage passes")
    checks.check(retest["after"]["rejected_by_reason"] == {"above_max": 5}, "retest after: 5 above_max rejects")
    checks.check(retest["after"]["valid_beam_ids"] == RAW_VALID_IDS, "retest after valid ids match final raw scan")

    # ------------------------------------------------------------ report refs
    checks.section("8. Final report references")
    final_md = ROOT / "team_高恒骏_week4_final.md"
    if final_md.exists():
        text = final_md.read_text(encoding="utf-8")
        image_links = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text)
        checks.check(len(image_links) >= 6, "final report references at least six figures")
        missing = [
            link
            for link in image_links
            if not (ROOT / link.strip().split()[0]).exists()
        ]
        checks.check(not missing, "all figure paths in final report resolve: {0}".format(missing if missing else "ok"))
        checks.check("adjustment_retest.json" in text or "复测" in text, "final report records the adjustment/retest")
        checks.check("points_base.csv" in text and "points_laser.csv" in text, "final report names both point tables")
        draft_md = ROOT / "team_高恒骏_week4_draft.md"
        checks.check(draft_md.exists(), "draft report exists")
        for suffix in (".docx", ".pdf"):
            doc = ROOT / ("team_高恒骏_week4_final" + suffix)
            if doc.exists():
                checks.check(doc.stat().st_size > 20000, "final report {0} exists and is non-trivial".format(suffix))
            else:
                checks.skip("final report {0} not generated yet".format(suffix))
    else:
        checks.skip("final report not written yet")
        checks.skip("draft/final docx/pdf checks not run")

    checks.close(RESULTS_DIR / "check_week4_report.txt")
    if checks.failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
