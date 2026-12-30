"""Log-odds occupancy grid with an explicit unknown/known marker."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .grid_geometry import GridSpec


def probability_from_log_odds(log_odds: np.ndarray | float):
    """Convert log-odds to probability: p = 1 / (1 + exp(-l))."""
    return 1.0 / (1.0 + np.exp(-np.asarray(log_odds, dtype=np.float64)))


@dataclass(frozen=True)
class UpdateParams:
    initial_log_odds: float = 0.0
    log_odds_occupancy: float = 0.8
    log_odds_free: float = -0.4
    log_odds_min: float = -4.0
    log_odds_max: float = 4.0
    occupancy_threshold: float = 0.5

    @classmethod
    def from_dict(cls, data: dict) -> "UpdateParams":
        allowed = {f.name for f in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in allowed})

    def as_dict(self) -> dict:
        return asdict(self) | {
            "initial_probability": float(probability_from_log_odds(
                self.initial_log_odds)),
            "probability_at_log_min": float(probability_from_log_odds(
                self.log_odds_min)),
            "probability_at_log_max": float(probability_from_log_odds(
                self.log_odds_max)),
            "formula_probability": "p = 1 / (1 + exp(-log_odds))",
        }


class OccupancyGrid:
    """Evidence storage: log-odds values plus free/hit counts and known mask."""

    def __init__(self, spec: GridSpec, params: UpdateParams | None = None):
        self.spec = spec
        self.params = params or UpdateParams()
        shape = (spec.height, spec.width)
        self.log_odds = np.full(shape, self.params.initial_log_odds, dtype=np.float64)
        self.known = np.zeros(shape, dtype=bool)
        self.hit_count = np.zeros(shape, dtype=np.uint32)
        self.free_count = np.zeros(shape, dtype=np.uint32)
        self.ray_count = 0
        self.traversed_cells = 0
        self.free_updates = 0
        self.hit_updates = 0

    @property
    def probability(self) -> np.ndarray:
        return probability_from_log_odds(self.log_odds)

    @property
    def class_label(self) -> np.ndarray:
        """0 unknown, 1 known free, 2 known occupied."""
        labels = np.zeros(self.log_odds.shape, dtype=np.uint8)
        labels[self.known] = 1
        labels[self.known & (self.probability >= self.params.occupancy_threshold)] = 2
        return labels

    def _check_cell(self, row: int, col: int) -> None:
        if not self.spec.in_bounds(row, col):
            raise IndexError(
                f"cell ({row}, {col}) outside {self.spec.height}x{self.spec.width} grid")

    def update_cell(self, row: int, col: int, delta: float,
                    hit: bool = False, free: bool = False) -> dict:
        self._check_cell(row, col)
        before = float(self.log_odds[row, col])
        after = float(np.clip(before + delta, self.params.log_odds_min,
                              self.params.log_odds_max))
        self.log_odds[row, col] = after
        self.known[row, col] = True
        if hit:
            self.hit_count[row, col] += 1
        if free:
            self.free_count[row, col] += 1
        return {
            "row": int(row), "col": int(col),
            "log_odds_before": before, "log_odds_after": after,
            "probability_before": float(probability_from_log_odds(before)),
            "probability_after": float(probability_from_log_odds(after)),
        }

    def apply_ray(self, cells: list[tuple[int, int]],
                  record: bool = False) -> dict:
        """Apply one ray.

        The last cell is the hit and receives only occupancy evidence.  All
        earlier cells are free and receive only free evidence.  If start and
        end are the same cell the path has length one: it is a single hit and
        never a free update.  Bounds are checked for the whole path before any
        array element is mutated.
        """
        if not cells:
            raise ValueError("a ray must contain at least its start/hit cell")
        for row, col in cells:
            self._check_cell(row, col)
        if len(set(cells)) != len(cells):
            raise ValueError("a single ray must not visit a cell twice")

        log: list[dict] = []
        for row, col in cells[:-1]:
            info = self.update_cell(row, col, self.params.log_odds_free, free=True)
            self.free_updates += 1
            if record:
                log.append(info | {"step": len(log) + 1, "role": "free"})
        hit_row, hit_col = cells[-1]
        info = self.update_cell(hit_row, hit_col, self.params.log_odds_occupancy,
                                hit=True)
        self.hit_updates += 1
        if record:
            log.append(info | {"step": len(log) + 1, "role": "hit"})

        self.ray_count += 1
        self.traversed_cells += len(cells)
        return {
            "cells": len(cells), "free_cells": len(cells) - 1,
            "hit_row": int(hit_row), "hit_col": int(hit_col),
            "record": log,
        }

    def summary(self) -> dict:
        probabilities = self.probability
        known = self.known
        occupied = known & (probabilities >= self.params.occupancy_threshold)
        free = known & ~occupied
        unknown = ~known
        return {
            "rays": int(self.ray_count),
            "grid_cells": int(self.log_odds.size),
            "known_cells": int(known.sum()),
            "unknown_cells": int(unknown.sum()),
            "occupied_known_cells": int(occupied.sum()),
            "free_known_cells": int(free.sum()),
            "cells_with_hit_evidence": int((self.hit_count > 0).sum()),
            "cells_with_free_evidence": int((self.free_count > 0).sum()),
            "sum_of_ray_path_lengths": int(self.traversed_cells),
            "sum_of_free_updates": int(self.free_updates),
            "sum_of_hit_updates": int(self.hit_updates),
            "path_sum_minus_unique_known": int(self.traversed_cells - known.sum()),
            "mean_path_cells_per_ray": float(
                self.traversed_cells / self.ray_count) if self.ray_count else 0.0,
            "probabilities": {
                "known_min": float(probabilities[known].min()) if known.any() else None,
                "known_max": float(probabilities[known].max()) if known.any() else None,
                "unknown_all_exactly_half": bool(
                    np.all(probabilities[unknown] == 0.5)) if unknown.any() else True,
            },
            "unknown_marker": {
                "unknown_with_nonzero_log_odds": int(
                    np.count_nonzero(self.log_odds[unknown])),
                "unknown_with_hit_count": int(
                    np.count_nonzero(self.hit_count[unknown])),
                "unknown_with_free_count": int(
                    np.count_nonzero(self.free_count[unknown])),
                "known_with_zero_log_odds": int(
                    np.count_nonzero(known & (np.abs(self.log_odds) < 1e-12))),
            },
            "log_odds_limits": [self.params.log_odds_min,
                                 self.params.log_odds_max],
        }

    def save(self, directory: str | Path, extra: dict | None = None) -> None:
        out = Path(directory)
        out.mkdir(parents=True, exist_ok=True)
        np.save(out / "log_odds.npy", self.log_odds)
        np.save(out / "known.npy", self.known)
        np.save(out / "probability.npy", self.probability)
        np.save(out / "hit_count.npy", self.hit_count)
        np.save(out / "free_count.npy", self.free_count)
        np.save(out / "class_label.npy", self.class_label)
        metadata = {
            "format": "week5_occupancy_grid_v1",
            "frame_id": "base_link",
            "grid": self.spec.as_dict(),
            "update_params": self.params.as_dict(),
            "class_encoding": {"0": "unknown", "1": "known_free", "2": "known_occupied"},
            "array_order": "[row, col] = [y, x]; row 0 is the lowest y",
            "arrays": {
                "log_odds": "log_odds.npy (float64 evidence)",
                "known": "known.npy (bool observation marker)",
                "probability": "probability.npy (float64 p)",
                "hit_count": "hit_count.npy (uint32 occupancy-evidence count)",
                "free_count": "free_count.npy (uint32 free-evidence count)",
                "class_label": "class_label.npy (uint8 0/1/2)",
            },
            "statistics": self.summary(),
            "extra": extra or {},
        }
        (out / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

    @classmethod
    def load(cls, directory: str | Path) -> "OccupancyGrid":
        folder = Path(directory)
        metadata = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        grid = metadata["grid"]
        spec = GridSpec(grid["origin_x"], grid["origin_y"], grid["resolution"],
                        grid["width"], grid["height"])
        params = UpdateParams.from_dict(metadata["update_params"])
        obj = cls(spec, params)
        obj.log_odds = np.load(folder / "log_odds.npy", allow_pickle=False)
        obj.known = np.load(folder / "known.npy", allow_pickle=False)
        obj.hit_count = np.load(folder / "hit_count.npy", allow_pickle=False)
        obj.free_count = np.load(folder / "free_count.npy", allow_pickle=False)
        stats = metadata.get("statistics", {})
        obj.ray_count = int(stats.get("rays", 0))
        obj.traversed_cells = int(stats.get("sum_of_ray_path_lengths", 0))
        obj.free_updates = int(stats.get("sum_of_free_updates", 0))
        obj.hit_updates = int(stats.get("sum_of_hit_updates", 0))
        expected = (spec.height, spec.width)
        if obj.log_odds.shape != expected or obj.known.shape != expected:
            raise ValueError("loaded array shape does not match metadata grid")
        if obj.known.dtype != np.bool_:
            raise ValueError("known.npy must contain booleans")
        return obj
