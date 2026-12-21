#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 Week4 报告用的 6 张等比例示意图（matplotlib）。"""

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Arc

from laser_common import (
    IMAGES_DIR,
    INPUT_DIR,
    RESULTS_DIR,
    beam_angle_deg,
    classify_range,
    load_json,
    read_csv_dicts,
    select_wall,
    wall_candidates,
)

plt.rcParams.update(
    {
        "font.sans-serif": [
            "Microsoft YaHei",
            "SimHei",
            "Noto Sans CJK SC",
            "WenQuanYi Zen Hei",
            "DejaVu Sans",
        ],
        "axes.unicode_minus": False,
        "figure.dpi": 150,
        "savefig.dpi": 180,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "grid.linewidth": 0.6,
        "axes.titlesize": 11,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.5,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
    }
)

FRONT_COLOR = "#1f77b4"
LEFT_COLOR = "#2ca02c"
BAD_COLOR = "#d62728"
WALL_COLOR = "#333333"


def save(fig, name):
    path = IMAGES_DIR / name
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("[diagrams] wrote {0}".format(path))


def draw_walls(ax, walls, front_y=(-4.6, 4.2), left_x=(-1.0, None), labels=True):
    a = walls["front_wall_x_m"]
    b = walls["left_wall_y_m"]
    if left_x[1] is None:
        left_x = (left_x[0], a)
    ax.plot([a, a], list(front_y), color=WALL_COLOR, lw=3.0, solid_capstyle="round", zorder=2)
    ax.plot(list(left_x), [b, b], color=WALL_COLOR, lw=3.0, solid_capstyle="round", zorder=2)
    if labels:
        ax.text(a - 0.08, front_y[1] + 0.18, "前墙 x = {0:.2f} m".format(a), ha="right", va="bottom", fontsize=9)
        ax.text(left_x[0] + 0.05, b + 0.16, "左墙 y = {0:.2f} m".format(b), ha="left", va="bottom", fontsize=9)


def draw_axes(ax, origin=(0.0, 0.0), length=0.55):
    ox, oy = origin
    ax.annotate("", xy=(ox + length, oy), xytext=(ox, oy), arrowprops=dict(arrowstyle="->", color="#111111", lw=1.4), zorder=6)
    ax.annotate("", xy=(ox, oy + length), xytext=(ox, oy), arrowprops=dict(arrowstyle="->", color="#111111", lw=1.4), zorder=6)
    ax.text(ox + length + 0.03, oy - 0.03, "+x", fontsize=9, va="center", ha="left")
    ax.text(ox - 0.02, oy + length + 0.03, "+y", fontsize=9, va="bottom", ha="center")


def wall_of_beam(angle, walls):
    return select_wall(angle, walls)[1]


def figure_scene(walls, scan):
    fig, ax = plt.subplots(figsize=(7.0, 8.8))
    draw_walls(ax, walls, front_y=(-4.7, 4.3), left_x=(-1.05, None))
    ax.scatter([0], [0], s=70, color="#111111", marker="o", zorder=7)
    ax.text(0.09, -0.28, "激光雷达原点 (0, 0)", fontsize=9)
    draw_axes(ax, length=0.6)

    # FOV 边界（只画一小段方向线，避免与前墙延长线混淆）
    for angle in (-70.0, 70.0):
        theta = math.radians(angle)
        ax.plot([0, 1.35 * math.cos(theta)], [0, 1.35 * math.sin(theta)], ls="--", lw=1.0, color="#777777", zorder=1)
        ax.text(1.48 * math.cos(theta), 1.48 * math.sin(theta), "{0:+.0f}°".format(angle), fontsize=8, color="#555555", ha="center", va="center")

    # 任务 2 的两束手算束
    for beam_id, color, text in ((45, FRONT_COLOR, "45 号束 20°"), (65, LEFT_COLOR, "65 号束 60°")):
        angle = beam_angle_deg(scan, beam_id)
        r, wall, _, _ = select_wall(angle, walls)
        x = r * math.cos(math.radians(angle))
        y = r * math.sin(math.radians(angle))
        ax.plot([0, x], [0, y], color=color, lw=1.5, ls="-", alpha=0.9, zorder=3)
        ax.scatter([x], [y], s=28, color=color, zorder=5)
        ax.text(x + 0.06, y + 0.05, text, color=color, fontsize=8.5, zorder=8)

    # 墙距标注
    a = walls["front_wall_x_m"]
    b = walls["left_wall_y_m"]
    ax.annotate("", xy=(a, -1.15), xytext=(0, -1.15), arrowprops=dict(arrowstyle="<->", color=BAD_COLOR, lw=1.3))
    ax.text(a / 2, -1.42, "a = {0:.2f} m".format(a), color=BAD_COLOR, ha="center", va="top", fontsize=9.5)
    ax.annotate("", xy=(-0.75, b), xytext=(-0.75, 0), arrowprops=dict(arrowstyle="<->", color=BAD_COLOR, lw=1.3))
    ax.text(-0.9, b / 2, "b = {0:.2f} m".format(b), color=BAD_COLOR, ha="right", va="center", rotation=90, fontsize=9.5)
    ax.axvline(a, color="#999999", lw=0.6, ls=":")
    ax.axhline(b, color="#999999", lw=0.6, ls=":")

    ax.set_xlim(-1.6, 2.85)
    ax.set_ylim(-5.2, 4.7)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("x / m（向前）")
    ax.set_ylabel("y / m（向左）")
    ax.set_title("图 1  两面直角墙尺寸图（laser 系俯视，+x 向前，+y 向左）")
    save(fig, "01_scene_dimensions.png")


def figure_raw_scan(walls, scan):
    fig, ax = plt.subplots(figsize=(6.4, 9.8))
    draw_walls(ax, walls, front_y=(-6.0, 4.2), left_x=(-1.0, None))
    ax.scatter([0], [0], s=65, color="#111111", zorder=7)
    ax.text(0.06, -0.30, "激光雷达 (0, 0)", fontsize=9)
    draw_axes(ax, length=0.5)

    counts = {"front": 0, "left": 0}
    rejected = 0
    for beam_id, value in enumerate(scan["ranges_m"]):
        if value is None:
            continue
        angle = beam_angle_deg(scan, beam_id)
        theta = math.radians(angle)
        x = value * math.cos(theta)
        y = value * math.sin(theta)
        reason = classify_range(value, scan["range_min_m"], scan["range_max_m"])
        if reason is None:
            _, wall, _, _ = select_wall(angle, walls)
            color = FRONT_COLOR if wall == "front" else LEFT_COLOR
            counts[wall] += 1
            ax.plot([0, x], [0, y], color=color, lw=0.75, alpha=0.55, zorder=2)
            ax.scatter([x], [y], s=10, color=color, zorder=4)
        else:
            rejected += 1
            ax.plot([0, x], [0, y], color=BAD_COLOR, lw=1.3, ls="--", alpha=0.9, zorder=3)
            ax.scatter([x], [y], s=34, color=BAD_COLOR, marker="x", zorder=5)

    # 上量程端点
    angle = beam_angle_deg(scan, 5)
    r = 4.0
    ax.scatter([r * math.cos(math.radians(angle))], [r * math.sin(math.radians(angle))], s=60, facecolors="none", edgecolors="#ff7f0e", linewidths=1.6, zorder=6)
    ax.annotate("5 号束 r = 4.00 m\n（上端点有效）", xy=(1.97, -3.46), xytext=(0.45, -4.9), fontsize=8, color="#b45309", arrowprops=dict(arrowstyle="->", color="#b45309", lw=0.9))

    handles = [
        Line2D([0], [0], color=FRONT_COLOR, lw=1.5, label="有效 · 前墙 {0} 束".format(counts["front"])),
        Line2D([0], [0], color=LEFT_COLOR, lw=1.5, label="有效 · 左墙 {0} 束".format(counts["left"])),
        Line2D([0], [0], color=BAD_COLOR, lw=1.4, ls="--", label="超量程剔除 {0} 束".format(rejected)),
    ]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.02, 0.98), frameon=True)
    ax.set_xlim(-0.65, 2.55)
    ax.set_ylim(-6.2, 4.35)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("x / m（向前）")
    ax.set_ylabel("y / m（向左）")
    ax.set_title("图 2  原始扫描：71 束中 66 束在 [0.2, 4.0] m 内")
    save(fig, "02_raw_scan.png")


def figure_anomaly_filter(scan, anomaly, applied):
    fig, ax = plt.subplots(figsize=(8.6, 5.8))
    rmin = anomaly["range_min_m"]
    rmax = anomaly["range_max_m"]
    ax.axhspan(rmin, rmax, color="#2ca02c", alpha=0.09, zorder=0)
    ax.axhline(rmin, color="#2ca02c", lw=1.1, ls="--")
    ax.axhline(rmax, color="#2ca02c", lw=1.1, ls="--")
    ax.text(1.0, rmin - 0.55, "下端点 0.20 m（有效）", color="#1b7a1b", fontsize=8.5)
    ax.text(34.0, rmax + 0.16, "上端点 4.00 m（有效）", color="#1b7a1b", fontsize=8.5)

    null_y = 12.6
    valid_x, valid_y = [], []
    bad = {"above_max": ([], []), "below_min": ([], []), "missing": ([], [])}
    for beam_id, value in enumerate(anomaly["ranges_m"]):
        reason = classify_range(value, rmin, rmax)
        if reason is None:
            valid_x.append(beam_id)
            valid_y.append(value)
        elif reason in bad:
            bad[reason][0].append(beam_id)
            bad[reason][1].append(null_y if reason == "missing" else value)

    ax.scatter(valid_x, valid_y, s=30, color="#1f77b4", label="保留 {0} 束".format(len(valid_x)), zorder=4)
    ax.scatter(bad["above_max"][0], bad["above_max"][1], s=42, marker="^", color=BAD_COLOR, label="above_max {0} 束".format(len(bad["above_max"][0])), zorder=5)
    ax.scatter(bad["below_min"][0], bad["below_min"][1], s=42, marker="s", color="#ff7f0e", label="below_min {0} 束".format(len(bad["below_min"][0])), zorder=5)
    ax.scatter(bad["missing"][0], bad["missing"][1], s=48, marker="x", color="#6a3d9a", label="missing(null) {0} 束".format(len(bad["missing"][0])), zorder=5)

    probes = [int(row["beam_id"]) for row in applied if "boundary" in row.get("kind", "")]
    probe_values = [anomaly["ranges_m"][beam_id] for beam_id in probes]
    ax.scatter(probes, probe_values, s=150, facecolors="none", edgecolors="#111111", linewidths=1.4, label="端点探针（保留）", zorder=6)
    for beam_id, value in zip(probes, probe_values):
        ax.annotate("{0} 号束 {1:.2f} m\n保留".format(beam_id, value), xy=(beam_id, value), xytext=(beam_id - 10, value + 2.1 if value < 2 else value + 0.35), fontsize=7.5, arrowprops=dict(arrowstyle="->", lw=0.8))

    # 原始 5 束超量程 ids 0..4 也标注
    ax.annotate("0–4 号束：原始几何距离\n> 4 m，同样剔除", xy=(2, 5.0), xytext=(13, 7.4), fontsize=8, arrowprops=dict(arrowstyle="->", lw=0.8))
    ax.set_xlim(-2, 72)
    ax.set_ylim(-1.2, 13.8)
    ax.set_xlabel("原束号 beam_id（过滤后不重新编号）")
    ax.set_ylabel("测距 r / m（缺测画在 {0:.1f} 处）".format(null_y))
    ax.set_title("图 3  异常副本逐束过滤：保留 57 束，剔除 14 束")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.20), ncol=3, frameon=False)
    save(fig, "03_anomaly_filter.png")


def figure_points_laser(walls, scan, points, checks):
    fig, ax = plt.subplots(figsize=(5.6, 7.7))
    draw_walls(ax, walls, front_y=(-4.0, 4.2), left_x=(-1.0, None))
    ax.scatter([0], [0], s=65, color="#111111", zorder=7)
    ax.text(0.06, -0.30, "激光雷达 (0, 0)", fontsize=9)
    draw_axes(ax, length=0.5)

    front_x, front_y, left_x, left_y = [], [], [], []
    for row in points:
        beam_id = int(row["beam_id"])
        x = float(row["x_laser_m"])
        y = float(row["y_laser_m"])
        wall = wall_of_beam(beam_angle_deg(scan, beam_id), walls)
        if wall == "front":
            front_x.append(x)
            front_y.append(y)
        else:
            left_x.append(x)
            left_y.append(y)
    ax.scatter(front_x, front_y, s=17, color=FRONT_COLOR, label="前墙点 {0} 个".format(len(front_x)), zorder=4)
    ax.scatter(left_x, left_y, s=22, color=LEFT_COLOR, label="左墙点 {0} 个".format(len(left_x)), zorder=5)

    for item in checks["manual_checks"]:
        color = FRONT_COLOR if item["selected_wall"] == "front" else LEFT_COLOR
        x = item["x_laser_m"]
        y = item["y_laser_m"]
        ax.plot([0, x], [0, y], color=color, lw=1.6, ls="--", zorder=3)
        ax.scatter([x], [y], s=85, marker="*", color=color, edgecolor="#111111", linewidths=0.5, zorder=8)
        dx = 0.10 if item["beam_id"] == 45 else -0.10
        dy = 0.10 if item["beam_id"] == 45 else 0.22
        ha = "left" if item["beam_id"] == 45 else "right"
        ax.text(x + dx, y + dy, "{0} 号束\n({1:.3f}, {2:.3f})".format(item["beam_id"], x, y), fontsize=8, color=color, ha=ha, va="bottom", zorder=9)

    ax.set_xlim(-0.65, 2.55)
    ax.set_ylim(-4.1, 4.35)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("x / m（向前）")
    ax.set_ylabel("y / m（向左）")
    ax.set_title("图 4  任务 2：等比例墙面图与 66 个有效雷达点")
    ax.legend(loc="lower left", frameon=True)
    save(fig, "04_points_laser.png")


def transform_point(x, y, tx, ty, yaw):
    c = math.cos(yaw)
    s = math.sin(yaw)
    return tx + c * x - s * y, ty + s * x + c * y


def figure_base_rays(walls, scan, points_base, install):
    tx = float(install["translation_m"]["x"])
    ty = float(install["translation_m"]["y"])
    yaw_deg = float(install["yaw_deg"])
    yaw = math.radians(yaw_deg)
    fig, ax = plt.subplots(figsize=(7.4, 8.8))

    a = walls["front_wall_x_m"]
    b = walls["left_wall_y_m"]
    segments = [((a, -4.2), (a, 4.0)), ((0.8, b), (a, b))]
    for p0, p1 in segments:
        q0 = transform_point(p0[0], p0[1], tx, ty, yaw)
        q1 = transform_point(p1[0], p1[1], tx, ty, yaw)
        ax.plot([q0[0], q1[0]], [q0[1], q1[1]], color=WALL_COLOR, lw=2.8, zorder=2)

    for row in points_base:
        beam_id = int(row["beam_id"])
        ox = float(row["origin_x_m"])
        oy = float(row["origin_y_m"])
        hx = float(row["hit_x_m"])
        hy = float(row["hit_y_m"])
        wall = wall_of_beam(beam_angle_deg(scan, beam_id), walls)
        color = FRONT_COLOR if wall == "front" else LEFT_COLOR
        ax.plot([ox, hx], [oy, hy], color=color, lw=0.75, alpha=0.5, zorder=3)
        ax.scatter([hx], [hy], s=11, color=color, zorder=5)

    ax.scatter([0], [0], s=90, color="#111111", marker="*", zorder=9)
    ax.text(-0.08, -0.28, "base_link 原点", ha="right", fontsize=8.5, bbox=dict(facecolor="white", alpha=0.75, edgecolor="none", pad=1.0))
    draw_axes(ax, origin=(0.0, 0.0), length=0.55)
    ax.scatter([tx], [ty], s=65, color=BAD_COLOR, zorder=9)
    ax.text(tx + 0.06, ty - 0.24, "雷达安装位置 t=({0:.2f}, {1:.2f})".format(tx, ty), fontsize=8.5, color=BAD_COLOR, bbox=dict(facecolor="white", alpha=0.75, edgecolor="none", pad=1.0))
    ax.annotate("", xy=(tx, ty), xytext=(0, 0), arrowprops=dict(arrowstyle="->", color=BAD_COLOR, lw=1.2, ls="--"), zorder=8)

    laser_dx = math.cos(yaw)
    laser_dy = math.sin(yaw)
    ax.plot([tx, tx + 0.65 * laser_dx], [ty, ty + 0.65 * laser_dy], color=BAD_COLOR, lw=1.4, ls=":")
    ax.text(tx + 0.72 * laser_dx, ty + 0.72 * laser_dy, "laser +x\n(yaw={0:+.0f}°)".format(yaw_deg), color=BAD_COLOR, fontsize=8)
    ax.text(0.95, 1.05, "p_base = R_z({0:.0f}°)·p_laser + t".format(yaw_deg), fontsize=9.5, bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#cccccc", alpha=0.95))

    handles = [
        Line2D([0], [0], color=FRONT_COLOR, lw=1.5, label="前墙射线"),
        Line2D([0], [0], color=LEFT_COLOR, lw=1.5, label="左墙射线"),
    ]
    ax.legend(handles=handles, loc="lower right", frameon=True)
    ax.set_xlim(-0.65, 3.9)
    ax.set_ylim(-4.4, 4.9)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("x_base / m")
    ax.set_ylabel("y_base / m")
    ax.set_title("图 6  任务 3：base_link 下的射线与命中点")
    save(fig, "06_base_rays.png")


def figure_frames(install):
    tx = float(install["translation_m"]["x"])
    ty = float(install["translation_m"]["y"])
    yaw_deg = float(install["yaw_deg"])
    yaw = math.radians(yaw_deg)
    fig, ax = plt.subplots(figsize=(7.0, 5.2))
    ax.scatter([0], [0], s=75, color="#111111", zorder=7)
    ax.text(-0.05, -0.13, "base_link", ha="right", va="top", fontsize=9.5)
    draw_axes(ax, origin=(0.0, 0.0), length=1.0)

    ax.scatter([tx], [ty], s=65, color=BAD_COLOR, zorder=7)
    ax.text(tx + 0.07, ty - 0.14, "laser 原点", fontsize=9.5, color=BAD_COLOR, va="top", bbox=dict(facecolor="white", alpha=0.75, edgecolor="none", pad=1.0))
    laser_len = 0.62
    lx = tx + laser_len * math.cos(yaw)
    ly = ty + laser_len * math.sin(yaw)
    yx = tx + laser_len * math.cos(yaw + math.pi / 2)
    yy = ty + laser_len * math.sin(yaw + math.pi / 2)
    ax.annotate("", xy=(lx, ly), xytext=(tx, ty), arrowprops=dict(arrowstyle="->", color=BAD_COLOR, lw=1.5), zorder=6)
    ax.annotate("", xy=(yx, yy), xytext=(tx, ty), arrowprops=dict(arrowstyle="->", color=BAD_COLOR, lw=1.5), zorder=6)
    ax.text(lx + 0.05, ly - 0.03, "+x_laser", color=BAD_COLOR, fontsize=9)
    ax.text(yx + 0.05, yy - 0.02, "+y_laser", color=BAD_COLOR, fontsize=9, va="center")

    ax.annotate("", xy=(tx, ty), xytext=(0, 0), arrowprops=dict(arrowstyle="->", color="#555555", lw=1.2, ls="--"))
    ax.text(tx / 2 - 0.02, ty / 2 + 0.12, "t = ({0:.2f}, {1:.2f}) m".format(tx, ty), ha="center", fontsize=9, color="#333333")
    ax.plot([tx, tx + 0.7], [ty, ty], color="#777777", lw=0.9, ls=":")
    arc = Arc((tx, ty), 0.9, 0.9, angle=0, theta1=0, theta2=yaw_deg, color="#555555", lw=1.2)
    ax.add_patch(arc)
    ax.text(tx + 0.30, ty + 0.24, "yaw = {0:+.0f}°".format(yaw_deg), fontsize=9, color="#333333")
    ax.text(0.25, 1.35, "p_base = R_z({0:.0f}°)·p_laser + t".format(yaw_deg), fontsize=10.5, bbox=dict(boxstyle="round,pad=0.4", facecolor="#f8f8f8", edgecolor="#cccccc"))
    ax.text(0.25, 1.15, "laser 的 +x 相对 base 的 +x 逆时针转 {0:.0f}°".format(yaw_deg), fontsize=9, color="#444444")

    ax.set_xlim(-0.2, 1.65)
    ax.set_ylim(-0.26, 1.65)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("x_base / m")
    ax.set_ylabel("y_base / m")
    ax.set_title("图 5  雷达安装关系：base_link → laser")
    save(fig, "05_frames_install.png")


def main():
    walls = load_json(INPUT_DIR / "walls.json")
    install = load_json(INPUT_DIR / "install.json")
    scan = load_json(RESULTS_DIR / "scan.json")
    anomaly = load_json(RESULTS_DIR / "scan_anomaly.json")
    points = read_csv_dicts(RESULTS_DIR / "points_laser.csv")
    points_base = read_csv_dicts(RESULTS_DIR / "points_base.csv")
    applied = read_csv_dicts(RESULTS_DIR / "anomaly_injections_applied.csv")
    checks = load_json(RESULTS_DIR / "laser_points_checks.json")

    figure_scene(walls, scan)
    figure_raw_scan(walls, scan)
    figure_anomaly_filter(scan, anomaly, applied)
    figure_points_laser(walls, scan, points, checks)
    figure_base_rays(walls, scan, points_base, install)
    figure_frames(install)


if __name__ == "__main__":
    main()
