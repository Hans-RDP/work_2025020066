"""Repeated-hit and opposite-evidence test on an independent map copy.

Run from the Week5 directory::

    python -m src.repeat_conflict --map-dir results/res_0p05
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .occupancy import OccupancyGrid, probability_from_log_odds


def run(map_dir: Path, repetitions: int = 20) -> dict:
    original = OccupancyGrid.load(map_dir)
    grid = OccupancyGrid.load(map_dir)  # independent in-memory copy
    info = json.loads((map_dir / "metadata.json").read_text(encoding="utf-8"))
    query = info["extra"]["query_ray"]
    row, col = query["hit_row"], query["hit_col"]
    if not grid.known[row, col]:
        raise ValueError("target cell is not known in the source map")

    records = [{
        "sequence": 0, "stage": "start", "step": 0, "row": row, "col": col,
        "log_odds": float(grid.log_odds[row, col]),
        "probability": float(grid.probability[row, col]),
        "known": bool(grid.known[row, col]),
        "hit_count": int(grid.hit_count[row, col]),
        "free_count": int(grid.free_count[row, col]),
        "saturated": False,
    }]

    for step in range(1, repetitions + 1):
        grid.update_cell(row, col, grid.params.log_odds_occupancy, hit=True)
        value = float(grid.log_odds[row, col])
        records.append({
            "sequence": len(records), "stage": "repeated_hit", "step": step,
            "row": row, "col": col,
            "log_odds": value, "probability": float(grid.probability[row, col]),
            "known": bool(grid.known[row, col]),
            "hit_count": int(grid.hit_count[row, col]),
            "free_count": int(grid.free_count[row, col]),
            "saturated": value >= grid.params.log_odds_max - 1e-12,
        })
    for step in range(1, repetitions + 1):
        grid.update_cell(row, col, grid.params.log_odds_free, free=True)
        value = float(grid.log_odds[row, col])
        records.append({
            "sequence": len(records), "stage": "opposite_free", "step": step,
            "row": row, "col": col,
            "log_odds": value, "probability": float(grid.probability[row, col]),
            "known": bool(grid.known[row, col]),
            "hit_count": int(grid.hit_count[row, col]),
            "free_count": int(grid.free_count[row, col]),
            "saturated": value <= grid.params.log_odds_min + 1e-12,
        })

    def first_saturation(stage: str):
        for row_rec in records:
            if row_rec["stage"] == stage and row_rec["saturated"]:
                return row_rec["step"]
        return None

    summary = {
        "target": {"row": row, "col": col,
                   "description": "queried beam hit cell"},
        "initial": records[0],
        "repetitions_per_stage": repetitions,
        "log_odds_occupancy_increment": grid.params.log_odds_occupancy,
        "log_odds_free_increment": grid.params.log_odds_free,
        "log_odds_limits": [grid.params.log_odds_min, grid.params.log_odds_max],
        "hit_saturation_step": first_saturation("repeated_hit"),
        "opposite_saturation_step": first_saturation("opposite_free"),
        "final": records[-1],
        "unchanged_source_map_loaded_again": {
            "log_odds_equal": bool(
                original.log_odds[row, col] == OccupancyGrid.load(map_dir).log_odds[row, col]),
        },
        "records": records,
    }
    (map_dir / "repeat_conflict.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (map_dir / "repeat_conflict.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0].keys()),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)

    hit_rows = [r for r in records if r["stage"] == "repeated_hit"]
    free_rows = [r for r in records if r["stage"] == "opposite_free"]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot([0] + [r["sequence"] for r in hit_rows],
            [records[0]["probability"]] + [r["probability"] for r in hit_rows],
            marker="o", markersize=3, color="#d62728", label="repeated hit")
    ax.plot([hit_rows[-1]["sequence"]] + [r["sequence"] for r in free_rows],
            [hit_rows[-1]["probability"]] + [r["probability"] for r in free_rows],
            marker="o", markersize=3, color="#1f77b4", label="opposite free evidence")
    ax.axvline(repetitions, color="#777777", linestyle=":", linewidth=0.9)
    ax.axhline(float(probability_from_log_odds(grid.params.log_odds_max)),
               color="#d62728", linestyle="--", linewidth=0.8,
               label=f"clamp {grid.params.log_odds_max:g}")
    ax.axhline(float(probability_from_log_odds(grid.params.log_odds_min)),
               color="#1f77b4", linestyle="--", linewidth=0.8,
               label=f"clamp {grid.params.log_odds_min:g}")
    ax.set_xlabel("continuous update number (dotted line = evidence switch)")
    ax.set_ylabel("occupancy probability")
    ax.set_ylim(-0.02, 1.02)
    ax.set_title("Repeated hits then opposite evidence on one cell")
    ax.legend(fontsize=7)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(map_dir / "fig_repeat_conflict.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    print(f"target cell ({row},{col}), initial p={records[0]['probability']:.6f}")
    print(f"hit saturation at step {summary['hit_saturation_step']}, "
          f"opposite saturation at step {summary['opposite_saturation_step']}, "
          f"final p={records[-1]['probability']:.6f}")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map-dir", type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=20)
    args = parser.parse_args()
    run(args.map_dir, args.repetitions)


if __name__ == "__main__":
    main()
