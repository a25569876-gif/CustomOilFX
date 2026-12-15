import tempfile
import tomllib
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import minimum_filter

from body_mask import envelope
from highlight import luminance, measure
from verify_e2 import check_mask, validate


class FragmentTests(unittest.TestCase):
    def test_envelope_reference(self):
        rng = np.random.default_rng(86)
        for size in (2, 5, 8, 16, 32):
            for cap in (1, 0.25, 0.125):
                for trial in range(10):
                    with self.subTest(size=size, cap=cap, trial=trial):
                        grid = rng.random((size, size))
                        grid[0, 0] = 0
                        expected = grid.copy()
                        for _ in range(int(1 / cap)):
                            low = minimum_filter(expected, size=3, mode="wrap")
                            expected = np.minimum(expected, low + cap)
                        np.testing.assert_array_equal(envelope(grid.tolist(), cap), expected)

    def test_fragment(self):
        text = Path(__file__).with_name("e2.toml").read_text()
        validate(tomllib.loads(text))
        for key, replacement in [('default = "Original"', 'default = "G35"'),
                                 ("Sexy is off", "Missing is on"),
                                 ('"R3.dds"', '"../R3.dds"'), ('"Body/*"', '"*"'),
                                 ("0.85", "0.35"), ("mirror = 0.0", "mirror = true"),
                                 ("OilStudy is W0", "OilStudy is Oil0")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(tomllib.loads(text.replace(key, replacement, 1)))

    def test_mask(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "R3.dds"
            path.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "digest"):
                check_mask(directory)
            path.with_suffix(".other").hardlink_to(path)
            with self.assertRaisesRegex(ValueError, "isolated"):
                check_mask(directory)

    def test_mask_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "R3.dds"
            target = path.with_suffix(".other")
            target.write_bytes(b"wrong")
            try:
                path.symlink_to(target)
            except OSError as exc:
                if getattr(exc, "winerror", None) != 1314:
                    raise
                self.skipTest("Windows 未授予建立符號連結的權限")
            with self.assertRaisesRegex(ValueError, "Linked"):
                check_mask(directory)


class HighlightTests(unittest.TestCase):
    def setUp(self):
        y, x = np.indices((64, 64))
        radius = np.hypot(x - 32, y - 32)
        self.regions = np.select([radius < 10, radius < 20, radius > 26], [1, 2, 3])
        self.base = 110 + x // 4
        self.signal = self.base + np.rint(30 * np.exp(-radius**2 / 18))

    def test_png(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.png"
            Image.fromarray(self.signal.astype("uint8")).convert("RGB").save(path)
            result = measure(self.base, luminance(path), self.base + 1, self.regions)
            self.assertEqual(result["result"], "SIGNAL")

    def test_false_positives(self):
        spike = self.base.copy()
        spike[32, 32] = 250
        for sample in [self.base, self.base - 15, self.base + 12, spike,
                       self.base + 20 * (self.regions == 1),
                       self.signal + 8 * (self.regions == 3),
                       np.where(self.regions == 1, 255, self.signal),
                       self.base - 15 * (self.regions == 2)]:
            result = measure(self.base, sample, self.base, self.regions)
            self.assertEqual(result["result"], "REJECT", result)

    def test_drift(self):
        result = measure(self.base, self.signal, self.base + 6, self.regions)
        self.assertEqual(result["result"], "BLOCKED")

    def test_missing_control(self):
        with self.assertRaises(ValueError):
            measure(self.base, self.signal, self.base, self.regions % 3)

    def test_five_bright_pixels_below_p99(self):
        self.assertEqual(np.count_nonzero(self.regions == 3), 1975)
        sample = self.signal.copy()
        sample[0, :5] += 30
        report = measure(self.base, sample, self.base, self.regions)
        self.assertEqual(report["outside_p99"], 0)
        self.assertEqual(report["outside_pixels"], 5)
        self.assertEqual(report["outside_largest"], 5)
        self.assertEqual(report["outside_max"], 30)
        self.assertEqual(report["result"], "REJECT")

    def test_sparse_leaks(self):
        for count, change in [(1, 6), (5, 4), (5, -4)]:
            with self.subTest(count=count, change=change):
                sample = self.signal.copy()
                sample[0, :2 * count:2] += change
                report = measure(self.base, sample, self.base, self.regions)
                self.assertEqual(report["outside_largest"], 1)
                self.assertEqual(report["result"], "REJECT")

    def test_thin_seams(self):
        for step in (0, 1):
            for change in (-4, 4):
                sample = self.signal.copy()
                indices = np.arange(3)
                sample[indices, indices * step] += change
                report = measure(self.base, sample, self.base, self.regions)
                self.assertEqual(report["outside_largest"], 3)
                self.assertEqual(report["result"], "REJECT")

    def test_tolerated_noise_and_ignored_pixels(self):
        sample = self.signal.copy()
        sample[self.regions == 0] += 30
        sample[0, :8:2] += 5
        sample[1, :5] += 3
        report = measure(self.base, sample, self.base, self.regions)
        self.assertEqual(report["outside_pixels"], 4)
        self.assertEqual(report["result"], "SIGNAL")

    def test_sparse_off_seam(self):
        after = self.base.copy()
        after[0, :3] += 4
        report = measure(self.base, self.signal, after, self.regions)
        self.assertEqual(report["off_drift_p99"], 0)
        self.assertTrue(report["outside_off"]["exceeded"])
        self.assertEqual(report["result"], "BLOCKED")

    def test_rgb_roundoff_at_limit(self):
        sample = self.signal.copy()
        sample[self.regions == 3] += 3 + 3e-14
        report = measure(self.base, sample, self.base, self.regions)
        self.assertEqual(report["outside_pixels"], 0)
        self.assertEqual(report["result"], "SIGNAL")
