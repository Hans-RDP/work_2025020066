"""Read a saved grid back in a fresh process and verify it can keep updating.

Run from the Week5 directory::

    python -m src.verify_reload --map-dir results/res_0p05 \
        --points-csv ../Week4/points_base.csv --beam-id 45
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .build_map import load_points
from .grid_geometry import traverse_cells
from .occupancy import OccupancyGrid, probability_from_log_odds


def verify(map_dir: Path, points_csv: Path, beam_id: int) -> dict:
    metadata = json.loads((map_dir / "metadata.json").read_text(encoding="utf-8"))
    grid = OccupancyGrid.load(map_dir)
    saved_probability = np.load(map_dir / "probability.npy", allow_pickle=False)
    saved_class = np.load(map_dir / "class_label.npy", allow_pickle=False)
    probability = grid.probability
    spec = grid.spec

    stats = metadata["statistics"]
    beams = [row for row in load_points(points_csv) if row["beam_id"] == beam_id]
    if len(beams) != 1:
        raise ValueError(f"beam {beam_id} not found exactly once")
    beam = beams[0]
    cells = traverse_cells(spec,
                           (beam["origin_x_m"], beam["origin_y_m"]),
                           (beam["hit_x_m"], beam["hit_y_m"]))
    origin_cell = cells[0]
    hit_cell = cells[-1]
    origin_center = spec.cell_center(*origin_cell)
    hit_center = spec.cell_center(*hit_cell)
    known = grid.known
    occupied = known & (probability >= grid.params.occupancy_threshold)

    checks = {
        "grid_shape_matches_metadata": (
            grid.log_odds.shape == (spec.height, spec.width)
            and grid.known.shape == (spec.height, spec.width)),
        "probability_shape_matches": saved_probability.shape == grid.log_odds.shape,
        "class_shape_matches": saved_class.shape == grid.log_odds.shape,
        "saved_probability_matches_recomputed": bool(
            np.allclose(saved_probability, probability, rtol=0, atol=1e-12)),
        "saved_class_matches_recomputed": bool(
            np.array_equal(saved_class, grid.class_label)),
        "known_count_matches_metadata": int(known.sum()) == int(stats["known_cells"]),
        "unknown_count_matches_metadata": int((~known).sum()) == int(stats["unknown_cells"]),
        "all_unknown_probability_is_half": bool(
            np.all(probability[~known] == 0.5)),
        "all_unknown_log_odds_zero": bool(
            np.all(grid.log_odds[~known] == 0.0)),
        "all_unknown_markers_zero": bool(
            np.all(grid.hit_count[~known] == 0)
            and np.all(grid.free_count[~known] == 0)),
        "known_probabilities_within_clamp": bool(
            probability[known].min() >= float(probability_from_log_odds(
                grid.params.log_odds_min)) - 1e-12
            and probability[known].max() <= float(probability_from_log_odds(
                grid.params.log_odds_max)) + 1e-12),
        "query_start_cell_in_bounds": spec.in_bounds(*origin_cell),
        "query_hit_cell_in_bounds": spec.in_bounds(*hit_cell),
        "query_endpoint_is_known": bool(grid.known[hit_cell]),
        "query_center_errors_within_half_cell": (
            abs(beam["origin_x_m"] - origin_center[0]) <= spec.resolution / 2 + 1e-9
            and abs(beam["origin_y_m"] - origin_center[1]) <= spec.resolution / 2 + 1e-9
            and abs(beam["hit_x_m"] - hit_center[0]) <= spec.resolution / 2 + 1e-9
            and abs(beam["hit_y_m"] - hit_center[1]) <= spec.resolution / 2 + 1e-9),
        "metadata_origin_matches_grid": (
            float(metadata["grid"]["origin_x"]) == spec.origin_x
            and float(metadata["grid"]["origin_y"]) == spec.origin_y
            and float(metadata["grid"]["resolution"]) == spec.resolution),
    }

    # A separate in-memory copy starts at the reloaded values; applying a new
    # hit must change the cell and remain within the stored limits.
    continuation = OccupancyGrid.load(map_dir)
    before = float(continuation.log_odds[hit_cell])
    before_p = float(continuation.probability[hit_cell])
    continuation.update_cell(hit_cell[0], hit_cell[1],
                             continuation.params.log_odds_occupancy, hit=True)
    after = float(continuation.log_odds[hit_cell])
    after_p = float(continuation.probability[hit_cell])
    continuation_ok = (
        after != before
        and continuation.params.log_odds_min <= after <= continuation.params.log_odds_max
        and bool(continuation.known[hit_cell])
    )
    checks["continued_update_changes_cell"] = bool(after != before)
    checks["continued_update_stays_in_clamp"] = bool(
        continuation.params.log_odds_min <= after <= continuation.params.log_odds_max)
    checks["continued_update_keeps_known"] = bool(continuation.known[hit_cell])
    checks["continued_update_ok"] = bool(continuation_ok)

    result = {
        "map_dir": str(map_dir),
        "loaded_in_fresh_process": True,
        "geometry": spec.as_dict(),
        "beam_id": beam_id,
        "query": {
            "path_cells": len(cells),
            "origin_cell": {"row": origin_cell[0], "col": origin_cell[1]},
            "hit_cell": {"row": hit_cell[0], "col": hit_cell[1]},
            "origin_center_m": list(origin_center),
            "hit_center_m": list(hit_center),
            "origin_center_error_m": [
                abs(beam["origin_x_m"] - origin_center[0]),
                abs(beam["origin_y_m"] - origin_center[1]),
            ],
            "hit_center_error_m": [
                abs(beam["hit_x_m"] - hit_center[0]),
                abs(beam["hit_y_m"] - hit_center[1]),
            ],
        },
        "known_range": {
            "known_cells": int(known.sum()),
            "unknown_cells": int((~known).sum()),
            "known_probability_min": float(probability[known].min()),
            "known_probability_max": float(probability[known].max()),
            "occupied_threshold": grid.params.occupancy_threshold,
            "occupied_cells": int(occupied.sum()),
            "free_cells": int((known & ~occupied).sum()),
        },
        "probability": {
            "unknown_all_half": bool(np.all(probability[~known] == 0.5)),
            "log_odds_limits": [grid.params.log_odds_min, grid.params.log_odds_max],
        },
        "continuation_update": {
            "cell": {"row": hit_cell[0], "col": hit_cell[1]},
            "log_odds_before": before,
            "log_odds_after": after,
            "probability_before": before_p,
            "probability_after": after_p,
            "note": "in-memory copy only; the saved map is not modified",
        },
        "checks": checks,
        "all_checks_passed": all(checks.values()),
    }
    (map_dir / "reload_check.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"reload {map_dir}: {sum(checks.values())}/{len(checks)} checks passed; "
          f"beam {beam_id} path={len(cells)}")
    if not result["all_checks_passed"]:
        raise SystemExit("reload verification failed: " + ", ".join(
            key for key, value in checks.items() if not value))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map-dir", type=Path, required=True)
    parser.add_argument("--points-csv", type=Path, required=True)
    parser.add_argument("--beam-id", type=int, required=True)
    args = parser.parse_args()
    verify(args.map_dir, args.points_csv, args.beam_id)


if __name__ == "__main__":
    main()
