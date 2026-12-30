"""Inventory the group's Week-6 hand-off bag without ROS.

Run from the Week5 directory::

    python -m src.bag_inventory --bag ../week5_laser.bag --out handoff/bag_inventory.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .bag_reader import read_bag

CST = timezone(timedelta(hours=8))


def iso(stamp: float | None) -> str | None:
    if stamp is None:
        return None
    return datetime.fromtimestamp(stamp, tz=CST).isoformat()


def normalize_frame(frame: str) -> str:
    return frame.lstrip("/") or frame


def inventory_bag(bag: Path) -> dict:
    topic_counts: Counter[str] = Counter()
    topic_stamps: dict[str, list[float]] = defaultdict(list)
    topic_frames: dict[str, set[str]] = defaultdict(set)
    odom_child_frames: set[str] = set()
    tf_pairs: dict[str, Counter] = defaultdict(Counter)
    tf_pair_stamps: dict[str, list[float]] = defaultdict(list)
    tf_static: dict[str, list[dict]] = defaultdict(list)
    scan_stamps: list[float] = []
    scan_valid_counts: list[int] = []
    first_base_laser: float | None = None

    for topic, _msg_type, _bag_time, msg in read_bag(
            bag, wanted_topics={"/scan", "/odom", "/tf", "/tf_static"}):
        topic_counts[topic] += 1
        if topic == "/scan":
            scan_stamps.append(msg["header"]["stamp"])
            topic_stamps[topic].append(msg["header"]["stamp"])
            topic_frames[topic].add(msg["header"]["frame_id"])
            scan_valid_counts.append(sum(
                1 for r in msg["ranges"]
                if r == r and abs(r) != float("inf")
                and msg["range_min"] <= r <= msg["range_max"]))
        elif topic == "/odom":
            topic_stamps[topic].append(msg["header"]["stamp"])
            topic_frames[topic].add(msg["header"]["frame_id"])
            odom_child_frames.add(msg["child_frame_id"])
        elif topic == "/tf":
            for tr in msg["transforms"]:
                parent = normalize_frame(tr["header"]["frame_id"])
                child = normalize_frame(tr["child_frame_id"])
                topic_frames[topic].update([parent, child])
                stamp = tr["header"]["stamp"]
                topic_stamps[topic].append(stamp)
                tf_pairs[topic][f"{parent} -> {child}"] += 1
                tf_pair_stamps[f"{parent} -> {child}"].append(stamp)
                if parent == "base_link" and child == "laser_frame":
                    first_base_laser = stamp if first_base_laser is None else min(
                        first_base_laser, stamp)
        elif topic == "/tf_static":
            for tr in msg["transforms"]:
                parent = normalize_frame(tr["header"]["frame_id"])
                child = normalize_frame(tr["child_frame_id"])
                topic_frames[topic].update([parent, child])
                topic_stamps[topic].append(tr["header"]["stamp"])
                tf_static[f"{parent} -> {child}"].append(tr)

    first_scan = min(scan_stamps) if scan_stamps else None
    first_tf = min(topic_stamps.get("/tf", [float("inf")]))
    first_odom = min(topic_stamps.get("/odom", [float("inf")]))
    return {
        "bag_file": bag.name,
        "bag_size_bytes": bag.stat().st_size,
        "bag_sha256": hashlib.sha256(bag.read_bytes()).hexdigest(),
        "time_zone": "UTC+08:00",
        "topic_counts": dict(sorted(topic_counts.items())),
        "topic_frames": {k: sorted(v) for k, v in sorted(topic_frames.items())},
        "odom_child_frames": sorted(odom_child_frames),
        "topic_time_coverage": {
            topic: {"first_stamp": min(stamps), "last_stamp": max(stamps),
                    "first_time": iso(min(stamps)), "last_time": iso(max(stamps))}
            for topic, stamps in sorted(topic_stamps.items())
        },
        "scan_frame_count": len(scan_stamps),
        "scan_valid_beams_per_frame": {
            "min": min(scan_valid_counts) if scan_valid_counts else None,
            "max": max(scan_valid_counts) if scan_valid_counts else None,
            "mean": (sum(scan_valid_counts) / len(scan_valid_counts)
                     if scan_valid_counts else None),
            "total": sum(scan_valid_counts),
        },
        "tf_pairs": {k: dict(v) for k, v in sorted(tf_pairs.items())},
        "tf_pair_time_coverage": {
            pair: {"first_stamp": min(stamps), "last_stamp": max(stamps),
                   "count": len(stamps)}
            for pair, stamps in sorted(tf_pair_stamps.items())
        },
        "tf_static": {
            pair: [{
                "stamp": tr["header"]["stamp"],
                "time": iso(tr["header"]["stamp"]),
                "frame_id": tr["header"]["frame_id"],
                "child_frame_id": tr["child_frame_id"],
                "translation_m": dict(zip(("x", "y", "z"), tr["translation"])),
                "quaternion_xyzw": dict(zip(("x", "y", "z", "w"), tr["rotation"])),
            } for tr in transforms]
            for pair, transforms in sorted(tf_static.items())
        },
        "coverage_notes": {
            "first_scan_stamp": first_scan,
            "first_scan_time": iso(first_scan),
            "first_tf_stamp": first_tf,
            "first_odom_stamp": first_odom,
            "first_base_link_to_laser_frame_stamp": first_base_laser,
            "first_scan_before_first_tf_ms": (
                (first_tf - first_scan) * 1000
                if first_scan is not None and first_tf != float("inf") else None),
            "first_scan_before_first_odom_ms": (
                (first_odom - first_scan) * 1000
                if first_scan is not None and first_odom != float("inf") else None),
        },
        "collector_and_site": "not required for the course-provided unified bag",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bag", type=Path, default=Path("../week5_laser.bag"))
    parser.add_argument("--out", type=Path,
                        default=Path("handoff/bag_inventory.json"))
    args = parser.parse_args()
    data = inventory_bag(args.bag)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    print(f"wrote {args.out}: {data['topic_counts']}")
    print("first scan before first /tf (ms):",
          data["coverage_notes"]["first_scan_before_first_tf_ms"])


if __name__ == "__main__":
    main()
