import tomllib
import unittest

from auto_adapt import fragments
from gloss import PRESETS


class GlossTests(unittest.TestCase):
    def setUp(self):
        self.parts = {"B": {"kind":"body"}, "F":{"kind":"face"}, "C":{"kind":"skip"}}
        self.profile = dict(style="自訂", face_strength=42, custom=[31,22,3,74])

    def test_variants(self):
        cfg, mapping = (tomllib.loads(s) for s in fragments(self.parts, 150, True, self.profile))
        names = cfg["option"]["IceDewStyle"]["choices"]
        self.assertEqual(names, [*PRESETS, "自訂"])
        self.assertEqual(mapping["option"]["IceDewStyle"]["values"], dict(zip(names, range(8))))
        self.assertEqual(len(cfg["finish"]), 16)
        for i, name in enumerate(names):
            for kind, target, value in (("body","B",1.5), ("face","F",.42)):
                f = cfg["finish"][f"IceDewAuto_{kind}_{i}"]
                self.assertEqual(f["on"], [target])
                self.assertEqual(cfg["slider"][f["strength"]]["default"], value)
                self.assertEqual("IceDewFace is 開啟" in f["when"], kind == "face")
                self.assertIn("IceDewStyle is "+name, f["when"])
                self.assertEqual([round(f[k]*100) for k in ("mirror","crisp","darken","fresnel")],
                                 list(PRESETS.get(name,self.profile["custom"])))

    def test_no_face(self):
        del self.parts["F"]
        self.assertNotIn("IceDewFace", fragments(self.parts, profile=self.profile)[0])

    def test_invalid(self):
        for changes in (dict(style="x"), dict(face_strength=201), dict(custom=[1,2,3,-1])):
            with self.assertRaises(ValueError):
                fragments(self.parts, profile=self.profile | changes)
