#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务 1：逐束过滤原始扫描与异常副本，记录有效束号和剔除原因。

规则：有限且 range_min <= r <= range_max 的值保留（两端点都有效）。
      None -> missing；NaN/Inf -> not_finite；非数值 -> invalid_type；
      r < range_min -> below_min；r > range_max -> above_max。
全程使用原 beam_id 计算角度，绝不按剩余束重新编号。
"""

from collections import Counter

from laser_common import (
    RESULTS_DIR,
    ROOT,
    beam_angle_deg,
    classify_range,
    format_value,
    load_json,
    save_json,
    write_csv,
    write_text,
)


def filter_one(tag, scan_path, range_min, range_max, outdir):
    scan = load_json(scan_path)
    ranges = scan["ranges_m"]
    records = []
    rejected = []
    valid_ids = []
    reasons = Counter()
    for beam_id, value in enumerate(ranges):
        angle = beam_angle_deg(scan, beam_id)
        reason = classify_range(value, range_min, range_max)
        kept = reason is None
        records.append(
            [
                beam_id,
                "{0:.3f}".format(angle),
                format_value(value, 9),
                "yes" if kept else "no",
                "ok" if kept else reason,
            ]
        )
        if kept:
            valid_ids.append(beam_id)
        else:
            reasons[reason] += 1
            rejected.append(
                [
                    beam_id,
                    "{0:.3f}".format(angle),
                    format_value(value, 9),
                    reason,
                ]
            )

    write_csv(
        outdir / "filter_records_{0}.csv".format(tag),
        ["beam_id", "angle_deg", "range_m", "kept", "reason"],
        records,
    )
    write_csv(
        outdir / "rejected_beams_{0}.csv".format(tag),
        ["beam_id", "angle_deg", "range_m", "reason"],
        rejected,
    )
    write_text(
        outdir / "valid_beam_ids_{0}.txt".format(tag),
        "".join("{0}\n".format(beam_id) for beam_id in valid_ids),
    )
    try:
        relative_scan = scan_path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        relative_scan = str(scan_path)
    return {
        "tag": tag,
        "input_scan": relative_scan,
        "total_beams": len(ranges),
        "valid_count": len(valid_ids),
        "rejected_count": len(rejected),
        "valid_beam_ids": valid_ids,
        "rejected_beam_ids": [row[0] for row in rejected],
        "rejected_by_reason": dict(sorted(reasons.items())),
        "range_min_m": range_min,
        "range_max_m": range_max,
    }


def main():
    outdir = RESULTS_DIR
    raw_path = outdir / "scan.json"
    anomaly_path = outdir / "scan_anomaly.json"
    raw_scan = load_json(raw_path)
    range_min = raw_scan["range_min_m"]
    range_max = raw_scan["range_max_m"]

    summary = {
        "rule": "keep finite r with range_min <= r <= range_max; both endpoints inclusive; beam_id never renumbered",
        "raw": filter_one("raw", raw_path, range_min, range_max, outdir),
        "anomaly": filter_one("anomaly", anomaly_path, range_min, range_max, outdir),
    }
    save_json(outdir / "filter_summary.json", summary)

    for tag in ("raw", "anomaly"):
        item = summary[tag]
        print(
            "[task1-filter] {0}: valid {1}, rejected {2} {3}".format(
                tag, item["valid_count"], item["rejected_count"], item["rejected_by_reason"]
            )
        )
        print(
            "[task1-filter] {0}: valid ids {1}".format(
                tag, compact_ids(item["valid_beam_ids"])
            )
        )


def compact_ids(ids):
    if not ids:
        return "(none)"
    return ",".join(str(i) for i in ids)


if __name__ == "__main__":
    main()
