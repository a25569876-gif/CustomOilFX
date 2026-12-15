"""使用原創數值與固定亂數種子，無需遊戲或外部套件。"""
import json
import random
import unittest
from pathlib import Path

from body_mask import envelope, sample_grid


class GridTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "tests/fixtures/body_synthetic.json"
        self.doc = json.loads(path.read_text(encoding="utf-8"))
        self.runs = self.doc["mesh"]["main"]["component"]["0"]["runs"]

    def test_overlap(self):
        grid = sample_grid(self.doc)
        self.assertEqual(grid[0][0], 0)
        self.assertEqual(sum(map(sum, grid)), 2)
        self.assertEqual(envelope(grid)[2][2], 0.25)

    def test_unknown_piece(self):
        self.runs[0]["piece"] = "unknown"
        self.assertFalse(any(map(any, sample_grid(self.doc))))

    def test_bad_run(self):
        for at in ([2, 3], [3, 1], [3, 6], [3, -3], [3.0, 3]):
            self.runs[1]["at"] = at
            with self.subTest(at=at), self.assertRaises(ValueError):
                sample_grid(self.doc)

    def test_bounds(self):
        self.doc["uv0_cells"][0] = [0, 8]
        with self.assertRaises(ValueError):
            sample_grid(self.doc)

    def test_unknown_schema(self):
        for name in ("v82", "unknown"):
            with self.assertRaises(ValueError):
                sample_grid(dict(self.doc, schema=name))

    def test_seam_and_plateau(self):
        grid = [[1] * 9 for _ in range(9)]
        grid[0][0] = 0
        out = envelope(grid)
        self.assertEqual((out[-1][-1], out[4][4], out[0][0]), (0.25, 1, 0))
        self.assertEqual(grid[-1][-1], 1)
        self.assertEqual(envelope(out), out)

    def test_reference(self):
        rng = random.Random(86)
        for n in (2, 5, 8):
            grid = [[rng.randrange(17) / 16 for _ in range(n)] for _ in range(n)]
            for cap in (1, 0.25, 0.125):
                out = envelope(grid, cap)
                for y in range(n):
                    for x in range(n):
                        expected = min(
                            grid[j][i] + cap * max(min(abs(x-i), n-abs(x-i)),
                                                   min(abs(y-j), n-abs(y-j)))
                            for j in range(n) for i in range(n))
                        self.assertEqual(out[y][x], expected)

    def test_invalid_weights(self):
        for grid in ([], [[1, 0]], [[float("nan")]], [[-1]], [[1.1]]):
            with self.assertRaises(ValueError):
                envelope(grid)
        for cap in (0, -1, float("nan"), 2):
            with self.assertRaises(ValueError):
                envelope([[1]], cap)
