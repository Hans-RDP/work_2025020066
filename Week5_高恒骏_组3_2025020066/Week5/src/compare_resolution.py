"""Compare the first 5 cm build with the 10 cm single-variable rebuild."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def summarize(map_dir: Path) -> dict:
    metadata = json.loads((map_dir / "metadata.json").read_text(encoding="utf-8"))
    scores = json.loads((map_dir / "score_summary.json").read_text(encoding="utf-8"))
    stats = metadata["statistics"]
    original = scores["original"]
    plus_one = next((row for row in scores["offsets"]
                     if row["dx_cells"] == 1 and row["dy_cells"] == 0), None)
    return {
        "map_dir": str(map_dir),
        "resolution_m": float(metadata["grid"]["resolution"]),
        "width_cells": int(metadata["grid"]["width"]),
        "height_cells": int(metadata["grid"]["height"]),
        "grid_cells": int(metadata["grid"]["cell_count"]),
        "origin_x_m": float(metadata["grid"]["origin_x"]),
        "origin_y_m": float(metadata["grid"]["origin_y"]),
        "known_cells": int(stats["known_cells"]),
        "unknown_cells": int(stats["unknown_cells"]),
        "query_beam_id": int(scores["beam_id"]),
        "query_path_cells": int(scores["query_path_cells"]),
        "free_cells_used": int(scores["free_cells_used"]),
        "hit_score_original": original["hit_occupancy_score"],
        "free_score_original": original["free_occupancy_score"],
        "hit_score_plus_1_col": plus_one["hit_occupancy_score"] if plus_one else None,
        "free_score_plus_1_col": plus_one["free_occupancy_score"] if plus_one else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", type=Path, required=True)
    parser.add_argument("--second", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    rows = [summarize(args.first), summarize(args.second)]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / "resolution_comparison.csv").open(
            "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    payload = {
        "comparison": rows,
        "single_variable": (
            "resolution changed from 5 cm to 10 cm with the same points table, "
            "update parameters, margin, query beam, and scoring offsets"),
        "note": "both result directories are retained; the first build is not overwritten",
    }
    (args.out_dir / "resolution_comparison.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for row in rows:
        print(f"{row['resolution_m']:.2f} m: "
              f"{row['width_cells']}x{row['height_cells']} grid, "
              f"path={row['query_path_cells']} cells, "
              f"hit={row['hit_score_original']:.4f}, "
              f"free={row['free_score_original']:.4f}")


if __name__ == "__main__":
    main()
