"""Build one probabilistically-updated grid map from a Week-4 points table.

Run from the Week5 directory::

    python -m src.build_map --config config/res_0p05.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

from .grid_geometry import GridSpec, grid_from_points, traverse_cells
from .occupancy import OccupancyGrid, UpdateParams, probability_from_log_odds


def load_points(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {"beam_id", "origin_x_m", "origin_y_m", "hit_x_m", "hit_y_m"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(f"{path} must contain columns {sorted(required)}")
        rows = []
        seen = set()
        for raw in reader:
            beam = int(raw["beam_id"])
            if beam in seen:
                raise ValueError(f"duplicate beam_id {beam} in {path}")
            seen.add(beam)
            rows.append({
                "beam_id": beam,
                "origin_x_m": float(raw["origin_x_m"]),
                "origin_y_m": float(raw["origin_y_m"]),
                "hit_x_m": float(raw["hit_x_m"]),
                "hit_y_m": float(raw["hit_y_m"]),
            })
    if not rows:
        raise ValueError(f"{path} has no beam rows")
    return rows


def installation_check(path: Path, rows: list[dict]) -> dict:
    """Read the Week-4 installation record and cross-check the table's origin.

    ``points_base.csv`` is already expressed in base_link, so the yaw is not
    applied a second time.  The record is used to verify the frame names and
    that the common ray origin equals the recorded laser translation.
    """
    install = json.loads(path.read_text(encoding="utf-8-sig"))
    translation = install.get("translation_m", {})
    tx = float(translation.get("x", float("nan")))
    ty = float(translation.get("y", float("nan")))
    origins = {(row["origin_x_m"], row["origin_y_m"]) for row in rows}
    worst = max(
        (max(abs(x - tx), abs(y - ty)) for x, y in origins),
        default=float("inf"),
    )
    return {
        "file": str(path),
        "base_frame_id": install.get("base_frame_id"),
        "laser_frame_id": install.get("laser_frame_id"),
        "translation_m": translation,
        "yaw_deg": install.get("yaw_deg"),
        "convention": install.get("convention"),
        "unique_origins": sorted(origins),
        "max_origin_to_translation_m": worst,
        "base_frame_is_base_link": install.get("base_frame_id") == "base_link",
        "all_origins_match_translation": worst <= 1e-9,
        "note": (
            "points_base.csv already includes this base_link transform; yaw is "
            "recorded but deliberately not applied again"),
    }


def boundary_checks(spec: GridSpec, rows: list[dict]) -> dict:
    """Test floor conversion, all four edges, and no-wrap behavior."""
    eps = max(spec.resolution * 1e-9, 1e-12)
    origin_cell = spec.world_to_cell(spec.origin_x, spec.origin_y)
    just_inside = spec.world_to_cell(spec.x_max - eps, spec.y_max - eps)
    outside_negative = spec.world_to_cell(spec.origin_x - eps, spec.origin_y - eps)
    outside_upper = spec.world_to_cell(spec.x_max, spec.y_max)

    max_err_x = 0.0
    max_err_y = 0.0
    for row in rows:
        for x, y in ((row["origin_x_m"], row["origin_y_m"]),
                     (row["hit_x_m"], row["hit_y_m"])):
            r, c = spec.world_to_cell(x, y)
            if not spec.in_bounds(r, c):
                raise AssertionError(f"input point ({x},{y}) outside final grid")
            cx, cy = spec.cell_center(r, c)
            max_err_x = max(max_err_x, abs(x - cx))
            max_err_y = max(max_err_y, abs(y - cy))

    # A wrapped index would be (height-1, width-1) or similar; verify the
    # helper refuses both negative and upper-exclusive positions.
    no_wrap = {
        "negative_cell_in_bounds": spec.in_bounds(*outside_negative),
        "upper_cell_in_bounds": spec.in_bounds(*outside_upper),
        "negative_index_not_wrapped": not spec.in_bounds(
            outside_negative[0], outside_negative[1]),
        "upper_index_not_wrapped": not spec.in_bounds(
            outside_upper[0], outside_upper[1]),
    }
    return {
        "resolution_m": spec.resolution,
        "origin_cell": {"row": origin_cell[0], "col": origin_cell[1]},
        "just_inside_upper_edge": {"row": just_inside[0], "col": just_inside[1]},
        "outside_negative": {"row": outside_negative[0], "col": outside_negative[1]},
        "outside_upper_exclusive": {"row": outside_upper[0], "col": outside_upper[1]},
        "checks": {
            "origin_maps_to_0_0": origin_cell == (0, 0),
            "upper_right_inside_maps_to_last_cell": just_inside == (
                spec.height - 1, spec.width - 1),
            "upper_right_edge_is_outside": not spec.in_bounds(*outside_upper),
            "negative_side_is_outside": not spec.in_bounds(*outside_negative),
            "all_input_centres_within_half_cell": (
                max_err_x <= spec.resolution / 2 + 1e-9
                and max_err_y <= spec.resolution / 2 + 1e-9),
            **no_wrap,
        },
        "max_abs_center_error_m": {"x": max_err_x, "y": max_err_y},
        "half_cell_m": spec.resolution / 2,
    }


def same_cell_check(params: UpdateParams) -> dict:
    """Synthetic start==end ray: exactly one hit, no free count."""
    spec = GridSpec(0.0, 0.0, 0.05, 4, 4)
    # Both points are in cell row=0, col=0.
    start = (0.021, 0.021)
    end = (0.049, 0.049)
    cells = traverse_cells(spec, start, end)
    grid = OccupancyGrid(spec, params)
    result = grid.apply_ray(cells, record=True)
    hit = cells[-1]
    return {
        "start_m": list(start),
        "end_m": list(end),
        "start_cell": {"row": cells[0][0], "col": cells[0][1]},
        "end_cell": {"row": hit[0], "col": hit[1]},
        "path_cells": len(cells),
        "start_equals_end_cell": cells[0] == cells[-1],
        "hit_count_at_end": int(grid.hit_count[hit]),
        "free_count_at_end": int(grid.free_count[hit]),
        "known_at_end": bool(grid.known[hit]),
        "single_hit_only": (
            len(cells) == 1 and int(grid.hit_count[hit]) == 1
            and int(grid.free_count[hit]) == 0
        ),
        "record": result["record"],
    }


def unknown_vs_cancelled_check(params: UpdateParams) -> dict:
    """A known cell with zero log-odds must remain distinguishable from unknown."""
    spec = GridSpec(0.0, 0.0, 0.05, 3, 3)
    grid = OccupancyGrid(spec, params)
    target = (1, 1)
    untouched = (1, 2)
    grid.update_cell(*target, params.log_odds_occupancy, hit=True)
    grid.update_cell(*target, params.log_odds_free, free=True)
    grid.update_cell(*target, params.log_odds_free, free=True)
    p = grid.probability
    return {
        "target_cell": {"row": target[0], "col": target[1]},
        "untouched_cell": {"row": untouched[0], "col": untouched[1]},
        "target_log_odds": float(grid.log_odds[target]),
        "target_probability": float(p[target]),
        "target_known": bool(grid.known[target]),
        "target_hit_count": int(grid.hit_count[target]),
        "target_free_count": int(grid.free_count[target]),
        "untouched_log_odds": float(grid.log_odds[untouched]),
        "untouched_probability": float(p[untouched]),
        "untouched_known": bool(grid.known[untouched]),
        "check": (
            bool(grid.known[target]) and not bool(grid.known[untouched])
            and abs(float(grid.log_odds[target])) < 1e-12
            and abs(float(p[target]) - 0.5) < 1e-12
            and abs(float(p[untouched]) - 0.5) < 1e-12
        ),
    }


def plot_map(grid: OccupancyGrid, query_cells: list[tuple[int, int]],
             title: str, out_path: Path) -> None:
    spec = grid.spec
    labels = grid.class_label
    cmap = ListedColormap(["#bdbdbd", "#f7f7f7", "#202020"])
    fig, ax = plt.subplots(figsize=(8.2, 8.2))
    ax.imshow(labels, origin="lower", interpolation="nearest", cmap=cmap,
              vmin=-0.5, vmax=2.5, extent=(spec.origin_x, spec.x_max,
                                           spec.origin_y, spec.y_max))
    xs = [spec.cell_center(r, c)[0] for r, c in query_cells]
    ys = [spec.cell_center(r, c)[1] for r, c in query_cells]
    ax.plot(xs, ys, color="#e6550d", linewidth=1.1, alpha=0.95,
            label="queried beam path")
    ax.scatter([xs[-1]], [ys[-1]], s=28, color="#d62728", edgecolor="white",
               linewidth=0.6, zorder=5, label="hit endpoint")
    ax.set_xlim(spec.origin_x, spec.x_max)
    ax.set_ylim(spec.origin_y, spec.y_max)
    ax.set_aspect("equal")
    ax.set_xlabel("x in base_link (m)  -> array column")
    ax.set_ylabel("y in base_link (m)  -> array row")
    ax.set_title(title, fontsize=10)
    legend = [
        Patch(facecolor="#bdbdbd", label="unknown"),
        Patch(facecolor="#f7f7f7", edgecolor="#999999", label="known free"),
        Patch(facecolor="#202020", label="known occupied"),
    ]
    handles, _ = ax.get_legend_handles_labels()
    ax.legend(handles=legend + handles, loc="upper right", fontsize=7,
              framealpha=0.9)
    fig.tight_layout()
    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_ray_profile(ray_record: list[dict], out_path: Path) -> None:
    steps = [row["step"] for row in ray_record]
    before = [row["probability_before"] for row in ray_record]
    after = [row["probability_after"] for row in ray_record]
    roles = [row["role"] for row in ray_record]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.plot(steps, before, color="#999999", linewidth=0.9, label="before")
    ax.plot(steps, after, color="#1f77b4", linewidth=1.1, label="after")
    if steps and roles[-1] == "hit":
        ax.scatter([steps[-1]], [after[-1]], s=45, color="#d62728", zorder=5,
                   label="hit endpoint (last cell)")
    ax.set_xlabel("step along queried beam (start -> hit)")
    ax.set_ylabel("occupancy probability")
    ax.set_ylim(-0.02, 1.02)
    ax.set_title("Per-cell update record for one beam", fontsize=10)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def build(config_path: Path) -> dict:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    points_path = Path(config["points_csv"])
    rows = load_points(points_path)
    install_path = Path(config["installation_json"])
    installation = installation_check(install_path, rows)
    spec = grid_from_points(
        [(row["origin_x_m"], row["origin_y_m"]) for row in rows] +
        [(row["hit_x_m"], row["hit_y_m"]) for row in rows],
        float(config["resolution"]), float(config.get("margin_m", 1.0)))
    params = UpdateParams.from_dict(config.get("update", {}))
    grid = OccupancyGrid(spec, params)
    query_id = int(config["query_beam_id"])

    boundaries = boundary_checks(spec, rows)
    same_cell = same_cell_check(params)
    cancellation = unknown_vs_cancelled_check(params)

    table: list[dict] = []
    query = None
    query_record: list[dict] = []
    query_cells: list[tuple[int, int]] = []
    for beam in rows:
        start = (beam["origin_x_m"], beam["origin_y_m"])
        end = (beam["hit_x_m"], beam["hit_y_m"])
        cells = traverse_cells(spec, start, end)
        is_query = beam["beam_id"] == query_id
        result = grid.apply_ray(cells, record=is_query)
        origin_row, origin_col = cells[0]
        hit_row, hit_col = cells[-1]
        ox, oy = start
        hx, hy = end
        ocx, ocy = spec.cell_center(origin_row, origin_col)
        hcx, hcy = spec.cell_center(hit_row, hit_col)
        table.append({
            "beam_id": beam["beam_id"],
            "origin_x_m": ox, "origin_y_m": oy,
            "hit_x_m": hx, "hit_y_m": hy,
            "origin_row": origin_row, "origin_col": origin_col,
            "hit_row": hit_row, "hit_col": hit_col,
            "origin_center_x_m": ocx, "origin_center_y_m": ocy,
            "hit_center_x_m": hcx, "hit_center_y_m": hcy,
            "origin_err_x_m": abs(ox - ocx), "origin_err_y_m": abs(oy - ocy),
            "hit_err_x_m": abs(hx - hcx), "hit_err_y_m": abs(hy - hcy),
            "path_cells": len(cells),
        })
        if is_query:
            query = {
                "beam_id": beam["beam_id"],
                "origin_x_m": ox, "origin_y_m": oy,
                "hit_x_m": hx, "hit_y_m": hy,
                "origin_row": origin_row, "origin_col": origin_col,
                "hit_row": hit_row, "hit_col": hit_col,
                "origin_center_x_m": ocx, "origin_center_y_m": ocy,
                "hit_center_x_m": hcx, "hit_center_y_m": hcy,
                "origin_err_x_m": abs(ox - ocx),
                "origin_err_y_m": abs(oy - ocy),
                "hit_err_x_m": abs(hx - hcx),
                "hit_err_y_m": abs(hy - hcy),
                "path_cells": len(cells),
                "negative_hit_axes": {
                    "x": hx < 0, "y": hy < 0,
                    "x_still_inside": spec.origin_x <= hx < spec.x_max,
                    "y_still_inside": spec.origin_y <= hy < spec.y_max,
                },
                "start_equals_end_cell": cells[0] == cells[-1],
            }
            query_record = result["record"]
            query_cells = cells

    if query is None:
        raise ValueError(f"query beam_id {query_id} is absent from the points table")

    out_dir = Path(config["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    with (out_dir / "start_end_cells.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0].keys()),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)

    with (out_dir / "ray_record.csv").open("w", newline="", encoding="utf-8") as handle:
        fieldnames = ["step", "role", "row", "col", "center_x_m", "center_y_m",
                      "log_odds_before", "log_odds_after", "probability_before",
                      "probability_after"]
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for item in query_record:
            cx, cy = spec.cell_center(item["row"], item["col"])
            writer.writerow(item | {"center_x_m": cx, "center_y_m": cy})

    figures = {}
    if config.get("make_figures", True):
        map_path = out_dir / "fig_map.png"
        ray_path = out_dir / "fig_ray_profile.png"
        plot_map(grid, query_cells,
                 f"Week5 occupancy grid, {spec.resolution:g} m/cell, "
                 f"frame=base_link", map_path)
        plot_ray_profile(query_record, ray_path)
        figures = {"map": map_path.name, "ray_profile": ray_path.name}

    extra = {
        "points_csv": str(points_path),
        "points_sha256": hashlib.sha256(points_path.read_bytes()).hexdigest(),
        "installation_json": str(install_path),
        "installation_sha256": hashlib.sha256(install_path.read_bytes()).hexdigest(),
        "installation_check": installation,
        "beam_count": len(rows),
        "query_beam_id": query_id,
        "query_ray": query,
        "query_figure_pair": figures,
        "boundary_checks": boundaries,
        "same_cell_check": same_cell,
        "unknown_vs_cancelled_check": cancellation,
        "margin_m": float(config.get("margin_m", 1.0)),
        "resolution_m": spec.resolution,
        "note": "Single-scan local map in base_link; odometry is not applied.",
    }
    grid.save(out_dir, extra=extra)
    (out_dir / "query_ray.json").write_text(
        json.dumps({"query": query,
                    "path_cells": [{"row": r, "col": c} for r, c in query_cells],
                    "record": query_record},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "checks.json").write_text(
        json.dumps({"installation_check": installation,
                    "boundary_checks": boundaries, "same_cell_check": same_cell,
                    "unknown_vs_cancelled_check": cancellation},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "build_summary.json").write_text(
        json.dumps({"resolution": spec.resolution,
                    "grid": spec.as_dict(),
                    "statistics": grid.summary(),
                    "query_beam_id": query_id,
                    "path_cells": len(query_cells)},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"resolution {spec.resolution:g}: {spec.width}x{spec.height} cells, "
          f"origin=({spec.origin_x:.3f},{spec.origin_y:.3f})")
    print(f"rays={len(rows)}, path sum={grid.traversed_cells}, "
          f"known={grid.summary()['known_cells']}, "
          f"unknown={grid.summary()['unknown_cells']}")
    print(f"query beam {query_id}: path={len(query_cells)} cells, "
          f"hit cell=({query['hit_row']},{query['hit_col']})")
    print(f"wrote {out_dir}")
    return {"grid": spec.as_dict(), "statistics": grid.summary()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    build(parser.parse_args().config)


if __name__ == "__main__":
    main()
