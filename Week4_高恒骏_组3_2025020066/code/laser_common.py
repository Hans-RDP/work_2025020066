#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Week4 公共函数：束号角度、两面墙候选距离、过滤分类、CSV/JSON 读写。

坐标约定（laser 系，俯视）：+x 向前，+y 向左；角度从 +x 转向 +y 为正。
第 i 束角度：theta_i = angle_min_deg + i * angle_increment_deg（i 从 0 开始）。
"""

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT_DIR = ROOT / "input"
RESULTS_DIR = ROOT / "results"
IMAGES_DIR = ROOT / "images"

PARALLEL_EPS = 1e-12


def load_json(path):
    with open(path, "r", encoding="utf-8") as stream:
        return json.load(stream)


def save_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def read_csv_dicts(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, header, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def beam_angle_deg(scan, beam_id):
    """按原束号还原角度；过滤后也绝不重新编号。"""
    return scan["angle_min_deg"] + beam_id * scan["angle_increment_deg"]


def wall_candidates(theta_deg, walls):
    """返回 (front_candidate, left_candidate, cos, sin)。

    cos <= eps 或 sin <= eps 时视为与该墙平行，候选为 None。
    """
    theta = math.radians(theta_deg)
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)
    front = walls["front_wall_x_m"] / cos_t if cos_t > PARALLEL_EPS else None
    left = walls["left_wall_y_m"] / sin_t if sin_t > PARALLEL_EPS else None
    return front, left, cos_t, sin_t


def select_wall(theta_deg, walls):
    """返回 (range_m, wall_name, front_candidate, left_candidate)。"""
    front, left, _, _ = wall_candidates(theta_deg, walls)
    choices = []
    if front is not None:
        choices.append((front, "front"))
    if left is not None:
        choices.append((left, "left"))
    if not choices:
        return None, None, front, left
    distance, wall = min(choices, key=lambda item: item[0])
    return distance, wall, front, left


def classify_range(value, range_min, range_max):
    """逐束判定；返回 None 表示保留，否则返回剔除原因。"""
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


def format_value(value, digits=9):
    """CSV 展示用：None -> null，非有限数 -> 原样字符串。"""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        if math.isfinite(value):
            return ("{0:." + str(digits) + "f}").format(value)
        return str(value)
    return str(value)
