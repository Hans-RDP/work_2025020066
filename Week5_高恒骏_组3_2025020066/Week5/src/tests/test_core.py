"""Unit tests for grid geometry, traversal and probabilistic updates."""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path

import numpy as np

from src.grid_geometry import GridSpec, grid_from_points, traverse_cells
from src.occupancy import OccupancyGrid, UpdateParams, probability_from_log_odds


class GridGeometryTests(unittest.TestCase):
    def setUp(self):
        self.spec = GridSpec(-1.0, -1.0, 0.05, 40, 40)

    def test_negative_coordinates_use_floor_not_truncation(self):
        self.assertEqual(self.spec.world_to_cell(-1.0, -1.0), (0, 0))
        self.assertEqual(self.spec.world_to_cell(-0.001, -0.001), (19, 19))
        self.assertEqual(self.spec.world_to_cell(-1.001, -1.001), (-1, -1))
        self.assertEqual(GridSpec(0, 0, 0.05, 10, 10).world_to_cell(
            -0.0001, -0.0001), (-1, -1))

    def test_edges_and_no_wrap(self):
        self.assertEqual(self.spec.world_to_cell(self.spec.x_max - 1e-9,
                                                  self.spec.y_max - 1e-9),
                         (39, 39))
        self.assertFalse(self.spec.in_bounds(*self.spec.world_to_cell(
            self.spec.x_max, self.spec.y_max)))
        self.assertFalse(self.spec.in_bounds(*self.spec.world_to_cell(
            -1.001, -1.001)))

    def test_center_roundtrip_is_within_half_a_cell(self):
        for x, y in [(-0.863, 0.441), (0.197, -0.733), (0.0, 0.0)]:
            row, col = self.spec.world_to_cell(x, y)
            cx, cy = self.spec.cell_center(row, col)
            self.assertLessEqual(abs(x - cx), self.spec.resolution / 2 + 1e-12)
            self.assertLessEqual(abs(y - cy), self.spec.resolution / 2 + 1e-12)

    def test_grid_from_points_has_margin(self):
        spec = grid_from_points([(-0.2, -0.4), (0.3, 0.1)], 0.05, 0.2)
        self.assertLessEqual(spec.origin_x, -0.4)
        self.assertLessEqual(spec.origin_y, -0.6)
        self.assertGreaterEqual(spec.x_max, 0.5)
        self.assertGreaterEqual(spec.y_max, 0.3)


class TraversalTests(unittest.TestCase):
    def test_horizontal_path_includes_both_endpoints(self):
        spec = GridSpec(0, 0, 0.1, 10, 10)
        cells = traverse_cells(spec, (0.05, 0.05), (0.95, 0.05))
        self.assertEqual(cells[0], (0, 0))
        self.assertEqual(cells[-1], (0, 9))
        self.assertEqual(len(cells), 10)
        self.assertEqual(len(cells), len(set(cells)))

    def test_diagonal_path_reaches_endpoint(self):
        spec = GridSpec(0, 0, 0.1, 10, 10)
        cells = traverse_cells(spec, (0.05, 0.05), (0.75, 0.55))
        self.assertEqual(cells[0], (0, 0))
        self.assertEqual(cells[-1], (5, 7))
        self.assertEqual(len(cells), len(set(cells)))

    def test_start_equals_end_is_one_cell(self):
        spec = GridSpec(0, 0, 0.05, 4, 4)
        self.assertEqual(traverse_cells(spec, (0.021, 0.021), (0.049, 0.049)),
                         [(0, 0)])

    def test_corner_crossing_has_no_duplicates(self):
        spec = GridSpec(0, 0, 0.1, 10, 10)
        cells = traverse_cells(spec, (0.05, 0.05), (0.25, 0.25))
        self.assertEqual(cells[0], (0, 0))
        self.assertEqual(cells[-1], (2, 2))
        self.assertEqual(len(cells), len(set(cells)))


class OccupancyTests(unittest.TestCase):
    def setUp(self):
        self.spec = GridSpec(0, 0, 0.05, 5, 5)
        self.grid = OccupancyGrid(self.spec, UpdateParams())

    def test_free_path_and_one_hit(self):
        cells = [(0, 0), (0, 1), (1, 1), (1, 2)]
        result = self.grid.apply_ray(cells, record=True)
        self.assertEqual(result["free_cells"], 3)
        self.assertEqual(int(self.grid.hit_count[1, 2]), 1)
        self.assertEqual(int(self.grid.free_count[1, 2]), 0)
        self.assertTrue(self.grid.known[1, 2])
        self.assertAlmostEqual(float(self.grid.log_odds[1, 2]), 0.8)

    def test_start_equals_end_counts_only_one_hit(self):
        self.grid.apply_ray([(0, 0)])
        self.assertEqual(int(self.grid.hit_count[0, 0]), 1)
        self.assertEqual(int(self.grid.free_count[0, 0]), 0)
        self.assertFalse(self.grid.known[1, 1])

    def test_known_cancelled_cell_differs_from_unknown(self):
        g = OccupancyGrid(GridSpec(0, 0, 0.05, 3, 3), UpdateParams())
        g.update_cell(1, 1, 0.8, hit=True)
        g.update_cell(1, 1, -0.4, free=True)
        g.update_cell(1, 1, -0.4, free=True)
        self.assertEqual(float(g.log_odds[1, 1]), 0.0)
        self.assertTrue(bool(g.known[1, 1]))
        self.assertEqual(float(g.probability[1, 1]), 0.5)
        self.assertFalse(bool(g.known[1, 2]))
        self.assertEqual(float(g.probability[1, 2]), 0.5)
        self.assertEqual(int(g.hit_count[1, 1]), 1)
        self.assertEqual(int(g.free_count[1, 1]), 2)

    def test_clamping(self):
        g = OccupancyGrid(GridSpec(0, 0, 0.05, 2, 2), UpdateParams())
        for _ in range(20):
            g.update_cell(0, 0, 0.8, hit=True)
        self.assertEqual(float(g.log_odds[0, 0]), 4.0)
        for _ in range(20):
            g.update_cell(0, 0, -0.4, free=True)
        self.assertAlmostEqual(float(g.log_odds[0, 0]), -4.0)
        self.assertAlmostEqual(float(probability_from_log_odds(-4.0)),
                               1 / (1 + np.exp(4)))

    def test_save_load_and_continue(self):
        self.grid.apply_ray([(0, 0), (0, 1), (1, 1)])
        tmp = Path("results") / "_unit_test_map"
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            self.grid.save(tmp)
            loaded = OccupancyGrid.load(tmp)
            np.testing.assert_array_equal(loaded.log_odds, self.grid.log_odds)
            np.testing.assert_array_equal(loaded.known, self.grid.known)
            before = float(loaded.log_odds[1, 1])
            loaded.update_cell(1, 1, loaded.params.log_odds_occupancy, hit=True)
            self.assertNotEqual(float(loaded.log_odds[1, 1]), before)
            self.assertTrue(bool(loaded.known[1, 1]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
