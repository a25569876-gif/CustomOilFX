import unittest
import tomllib
from auto_adapt import fragments


class GuiOptions(unittest.TestCase):
    def test_defaults(self):
        parts = {"Body":{"kind":"body"}, "Face":{"kind":"face"}}
        cfg = tomllib.loads(fragments(parts, 135, True)[0])
        self.assertEqual(cfg["slider"]["IceDewStrength"]["default"], 1.35)
        self.assertEqual(cfg["option"]["IceDewFace"]["default"], "開啟")
        self.assertEqual(cfg["option"]["IceDewAuto"]["default"], "關閉")

    def test_bounds(self):
        with self.assertRaises(ValueError):
            fragments({"Body":{"kind":"body"}}, 201)
