"""Grid geometry, coordinate conversion, and grid ray traversal.

Coordinate convention
---------------------
* ``x`` runs to the right and maps to array **column**.
* ``y`` runs up and maps to array **row**.
* Row 0 is the lowest-y row; images are displayed with ``origin='lower'``.
* The stored lower-left corner is the map origin; the upper/right edge is
  exclusive, as in ``nav_msgs/OccupancyGrid``.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class GridSpec:
    origin_x: float
    origin_y: float
    resolution: float
    width: int
    height: int

    @property
    def x_max(self) -> float:
        return self.origin_x + self.width * self.resolution

    @property
    def y_max(self) -> float:
        return self.origin_y + self.height * self.resolution

    def world_to_cell(self, x: float, y: float) -> tuple[int, int]:
        """Return ``(row, col)`` using floor, never truncation toward zero."""
        col = math.floor((x - self.origin_x) / self.resolution)
        row = math.floor((y - self.origin_y) / self.resolution)
        return row, col

    def in_bounds(self, row: int, col: int) -> bool:
        return 0 <= row < self.height and 0 <= col < self.width

    def cell_center(self, row: int, col: int) -> tuple[float, float]:
        return (self.origin_x + (col + 0.5) * self.resolution,
                self.origin_y + (row + 0.5) * self.resolution)

    def contains_world(self, x: float, y: float) -> bool:
        return (self.origin_x <= x < self.x_max
                and self.origin_y <= y < self.y_max)

    def as_dict(self) -> dict:
        return asdict(self) | {
            "x_max": self.x_max,
            "y_max": self.y_max,
            "cell_count": self.width * self.height,
            "x_axis": "col",
            "y_axis": "row",
        }


def grid_from_points(points: list[tuple[float, float]], resolution: float,
                     margin_m: float) -> GridSpec:
    """Fit a grid around all points, rounding the origin down to a cell edge."""
    if not points:
        raise ValueError("cannot build a grid from an empty point set")
    if resolution <= 0:
        raise ValueError("resolution must be positive")
    if margin_m < 0:
        raise ValueError("margin must be non-negative")
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    origin_x = math.floor((min_x - margin_m) / resolution) * resolution
    origin_y = math.floor((min_y - margin_m) / resolution) * resolution
    width = max(1, math.ceil((max_x + margin_m - origin_x) / resolution))
    height = max(1, math.ceil((max_y + margin_m - origin_y) / resolution))
    # Guard against floating-point edge cases where the nominal right/top edge
    # coincides with the maximum input coordinate after ceil().
    if origin_x + width * resolution <= max_x:
        width += 1
    if origin_y + height * resolution <= max_y:
        height += 1
    return GridSpec(origin_x, origin_y, resolution, width, height)


def world_to_cell_checked(spec: GridSpec, x: float, y: float) -> tuple[int, int]:
    row, col = spec.world_to_cell(x, y)
    if not spec.in_bounds(row, col):
        raise IndexError(
            f"point ({x:.6f}, {y:.6f}) -> ({row}, {col}) is outside "
            f"{spec.height}x{spec.width} grid; do not index the array")
    return row, col


def traverse_cells(spec: GridSpec, start_xy: tuple[float, float],
                   end_xy: tuple[float, float]) -> list[tuple[int, int]]:
    """Visit every grid cell crossed by a line segment, start and end included.

    This is the Amanatides-Woo grid traversal in continuous grid coordinates.
    It includes the start cell and the hit cell exactly once.  When the segment
    reaches a horizontal and vertical boundary at exactly the same parameter,
    the line merely touches the shared corner, so the traversal steps
    diagonally and does not insert either side cell.
    """
    x0, y0 = start_xy
    x1, y1 = end_xy
    start = world_to_cell_checked(spec, x0, y0)
    end = world_to_cell_checked(spec, x1, y1)
    if start == end:
        return [start]

    gx0 = (x0 - spec.origin_x) / spec.resolution
    gy0 = (y0 - spec.origin_y) / spec.resolution
    gx1 = (x1 - spec.origin_x) / spec.resolution
    gy1 = (y1 - spec.origin_y) / spec.resolution
    dx, dy = gx1 - gx0, gy1 - gy0

    row, col = start
    step_col = 1 if dx > 0 else (-1 if dx < 0 else 0)
    step_row = 1 if dy > 0 else (-1 if dy < 0 else 0)

    if dx > 0:
        t_max_x = (col + 1 - gx0) / dx
        t_delta_x = 1.0 / dx
    elif dx < 0:
        t_max_x = (col - gx0) / dx
        t_delta_x = -1.0 / dx
    else:
        t_max_x = math.inf
        t_delta_x = math.inf

    if dy > 0:
        t_max_y = (row + 1 - gy0) / dy
        t_delta_y = 1.0 / dy
    elif dy < 0:
        t_max_y = (row - gy0) / dy
        t_delta_y = -1.0 / dy
    else:
        t_max_y = math.inf
        t_delta_y = math.inf

    path = [start]
    # In a valid Manhattan path this bound is exact; it prevents an infinite
    # loop from a numerical corner case from corrupting a map.
    guard = abs(end[0] - start[0]) + abs(end[1] - start[1]) + 2
    while (row, col) != end:
        if len(path) > guard + spec.width + spec.height:
            raise RuntimeError("ray traversal failed to reach endpoint")
        if abs(t_max_x - t_max_y) <= 1e-12 and math.isfinite(t_max_x):
            row += step_row
            col += step_col
            t_max_x += t_delta_x
            t_max_y += t_delta_y
        elif t_max_x < t_max_y:
            col += step_col
            t_max_x += t_delta_x
        else:
            row += step_row
            t_max_y += t_delta_y
        if not spec.in_bounds(row, col):
            raise IndexError("ray traversal left the map; check grid margins")
        if path[-1] != (row, col):
            path.append((row, col))
    return path
