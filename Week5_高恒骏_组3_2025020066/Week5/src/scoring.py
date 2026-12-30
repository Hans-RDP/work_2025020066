"""Score a real beam against the stored map and offset copies of it.

Primary conventions
-------------------
* The endpoint is scored with ``p`` (higher means more occupied).
* Observed free cells along the beam are scored with ``1 - p`` (higher means
  more free).  Only cells already known-free in the final map are used.
* Unknown cells contribute the neutral value 0.5 to either score.
* Out-of-bounds cells are not scored; their counts are reported and they are
  excluded from the free-cell mean.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .build_map import load_points
from .grid_geometry import GridSpec, traverse_cells
from .occupancy import OccupancyGrid


def shifted(cell: tuple[int, int], dx: int, dy: int) -> tuple[int, int]:
    return cell[0] + dy, cell[1] + dx


def resolve_offset(value, spec: GridSpec) -> int:
    if isinstance(value, str):
        if value == "width":
            return spec.width
        if value == "height":
            return spec.height
        raise ValueError(f"unknown offset token {value!r}")
    return int(value)


def state_and_occupancy(grid: OccupancyGrid, cell: tuple[int, int],
                        probability: np.ndarray) -> tuple[str, float | None]:
    if not grid.spec.in_bounds(*cell):
        return "out_of_bounds", None
    if not grid.known[cell]:
        return "unknown", 0.5
    return "known", float(probability[cell])


def score_one(grid: OccupancyGrid, hit_cell: tuple[int, int],
              free_cells: list[tuple[int, int]], dx: int, dy: int) -> dict:
    probability = grid.probability
    shifted_hit = shifted(hit_cell, dx, dy)
    hit_state, hit_score = state_and_occupancy(grid, shifted_hit, probability)

    free_known = free_unknown = free_oob = 0
    free_scores_known: list[float] = []
    free_scores_neutral: list[float] = []
    for cell in free_cells:
        target = shifted(cell, dx, dy)
        state, occupancy = state_and_occupancy(grid, target, probability)
        if state == "out_of_bounds":
            free_oob += 1
            continue
        assert occupancy is not None
        if state == "unknown":
            free_unknown += 1
        else:
            free_known += 1
            free_scores_known.append(1.0 - occupancy)
        free_scores_neutral.append(1.0 - occupancy)
    free_score = float(np.mean(free_scores_neutral)) if free_scores_neutral else None
    free_score_known = (float(np.mean(free_scores_known))
                        if free_scores_known else None)
    return {
        "hit_state": hit_state,
        "hit_probability": None if hit_state == "out_of_bounds" else (
            0.5 if hit_state == "unknown" else hit_score),
        "hit_occupancy_score": hit_score,
        "free_cells_total": len(free_cells),
        "free_known": free_known,
        "free_unknown": free_unknown,
        "free_oob": free_oob,
        "free_occupancy_score": free_score,
        "free_occupancy_score_known_only": free_score_known,
    }


def score_map(map_dir: Path, points_csv: Path, beam_id: int,
              offsets: list[dict], out_dir: Path | None = None) -> dict:
    grid = OccupancyGrid.load(map_dir)
    out_dir = out_dir or map_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    probability = grid.probability
    rows = load_points(points_csv)
    target = [r for r in rows if r["beam_id"] == beam_id]
    if len(target) != 1:
        raise ValueError(f"beam {beam_id} not found exactly once")
    beam = target[0]
    cells = traverse_cells(grid.spec,
                           (beam["origin_x_m"], beam["origin_y_m"]),
                           (beam["hit_x_m"], beam["hit_y_m"]))
    hit_cell = cells[-1]
    free_cells = [cell for cell in cells[:-1]
                  if grid.known[cell]
                  and probability[cell] < grid.params.occupancy_threshold]
    if not free_cells:
        raise ValueError("query beam has no observed free cells in the final map")

    table = []
    detail = []
    for offset in offsets:
        dx = resolve_offset(offset["dx_cells"], grid.spec)
        dy = resolve_offset(offset["dy_cells"], grid.spec)
        result = score_one(grid, hit_cell, free_cells, dx, dy)
        label = offset.get("label", f"dx{dx:+d}_dy{dy:+d}")
        table.append({
            "label": label, "dx_cells": dx, "dy_cells": dy,
            "dx_m": dx * grid.spec.resolution,
            "dy_m": dy * grid.spec.resolution,
            **result,
        })
        # Detailed per-cell rows for auditing the offset evaluation.
        for role, source_cells in (("hit", [hit_cell]), ("free", free_cells)):
            for cell in source_cells:
                target_cell = shifted(cell, dx, dy)
                state, occupancy = state_and_occupancy(grid, target_cell, probability)
                detail.append({
                    "offset": label, "dx_cells": dx, "dy_cells": dy,
                    "role": role, "source_row": cell[0], "source_col": cell[1],
                    "target_row": target_cell[0], "target_col": target_cell[1],
                    "state": state,
                    "probability": None if occupancy is None else occupancy,
                    "score": None if occupancy is None else (
                        1.0 - occupancy if role == "free" else occupancy),
                })

    with (out_dir / "scores.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0].keys()),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    with (out_dir / "score_details.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(detail[0].keys()),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(detail)

    original = next(row for row in table if row["dx_cells"] == 0
                    and row["dy_cells"] == 0)
    summary = {
        "map_dir": str(map_dir),
        "points_csv": str(points_csv),
        "beam_id": beam_id,
        "resolution_m": grid.spec.resolution,
        "grid": grid.spec.as_dict(),
        "query_path_cells": len(cells),
        "free_cells_used": len(free_cells),
        "definitions": {
            "hit_occupancy_score": "p at the shifted endpoint; unknown=0.5; oob=null",
            "free_occupancy_score": (
                "mean(1-p) over known-free path cells shifted by the offset; "
                "unknown contributes 0.5; oob cells are excluded"),
            "free_occupancy_score_known_only": (
                "same mean but only known cells in the shifted position"),
            "free_cells_used": (
                "path cells before the endpoint that are known and p<0.5 in "
                "the final map"),
        },
        "original": original,
        "offsets": table,
        "self_check_note": (
            "The queried beam is part of the mapping observations; this is a "
            "reproducibility/consistency self-check, not an independent "
            "localization-accuracy experiment."),
    }
    (out_dir / "score_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Bar chart, with out-of-bounds rows as annotations rather than bars.
    valid = [row for row in table if row["hit_occupancy_score"] is not None]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    labels = [row["label"] for row in valid]
    axes[0].bar(labels, [row["hit_occupancy_score"] for row in valid],
                color="#1f77b4")
    axes[0].set_ylim(0, 1)
    axes[0].set_ylabel("occupancy score at hit cell")
    axes[1].bar(labels, [row["free_occupancy_score"] or 0.0 for row in valid],
                color="#2ca02c")
    axes[1].set_ylim(0, 1)
    axes[1].set_ylabel("mean free-occupancy score")
    for ax in axes:
        ax.tick_params(axis="x", rotation=30, labelsize=7)
        ax.grid(axis="y", alpha=0.2)
    fig.suptitle("Single-beam self-check at one-cell offsets", fontsize=11)
    fig.tight_layout()
    fig.savefig(out_dir / "fig_scores.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"beam {beam_id}: path={len(cells)} cells, free={len(free_cells)}")
    for row in table:
        print(f"  {row['label']:>12}: hit={row['hit_state']} "
              f"hit_score={row['hit_occupancy_score']} "
              f"free_score={row['free_occupancy_score']} "
              f"unknown={row['free_unknown']} oob={row['free_oob']}")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map-dir", type=Path, required=True)
    parser.add_argument("--points-csv", type=Path, required=True)
    parser.add_argument("--beam-id", type=int, required=True)
    parser.add_argument("--offsets-config", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    offsets = json.loads(args.offsets_config.read_text(encoding="utf-8"))["offsets"]
    score_map(args.map_dir, args.points_csv, args.beam_id, offsets, args.output_dir)


if __name__ == "__main__":
    main()
