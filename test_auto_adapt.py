import hashlib
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

import auto_adapt as adapter


def mesh(*names):
    return {"component": {"2": {"runs": [{"piece": n} for n in names]}}}


class AutoAdapt(unittest.TestCase):
    def test_veto(self):
        names = ["Body", "Shirt", "素体.衣服", "BodySuit", "BodyMixed", "面纱", "Part 99"]
        doc = {"layer": {"BodyOil": {"on": names[:-1]}}}
        parts = adapter.classify(doc, {"mesh": {"main": mesh(*names)}})
        self.assertEqual([p["kind"] for p in parts.values()],
                         ["body", "exclude", "exclude", "exclude", "review", "exclude", "review"])
        self.assertEqual(tomllib.loads(adapter.fragments(parts)[0])["finish"]["IceDewAuto_body"]["on"], ["Body"])

    def test_paths_and_conflicts(self):
        doc = {"option": {"color": {"0": {"wear": {"2": {"diffuse": r"Textures\face_a.dds"}}}}}}
        for name, kind in [("Part 2","face"), ("Body","review"), ("Veil","exclude")]:
            parts = adapter.classify(doc, {"mesh": {"main": mesh(name)}})
            self.assertEqual(parts[name]["kind"], kind)
        parts = adapter.classify(doc, {"mesh": {"main": mesh("Part 2", "Veil")}})
        self.assertEqual(parts["Part 2"]["kind"], "review")

    def test_duplicate_names(self):
        data = {"mesh": {"A": mesh("Body"), "B": mesh("Body")}}
        self.assertEqual(list(adapter.classify({}, data)), ["A 2/Body", "B 2/Body"])
        with self.assertRaises(ValueError):
            adapter.classify({}, {"mesh": {"A": mesh("Body", "Body")}})

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "source"
        self.out = self.root.parent / "output"
        (self.root / ".overtone").mkdir(parents=True)
        self.doc = self.root / "overtone.mod.toml"
        self.doc.write_text("format = 91\n")
        self.export = self.root / ".overtone/export.toml"
        self.export.write_text('[mesh.main.component.2]\nruns=[{piece="Body"},{piece="Face"},{piece="Dress"}]')
        self.tex = self.root.parent / "sample"
        self.tex.write_bytes(b"synthetic")
        patcher = patch.object(adapter, "MATCAP", hashlib.sha256(b"synthetic").hexdigest())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_candidate(self):
        before = [f.read_bytes() for f in [self.doc, self.export]]
        self.assertEqual(adapter.prepare(self.root, self.out, self.tex)["status"], "candidate")
        self.assertEqual(before, [f.read_bytes() for f in [self.doc, self.export]])
        cfg, exp = [tomllib.loads((self.out / (n + ".candidate.toml")).read_text(encoding="utf8"))
                    for n in ["description", "export"]]
        for k, v in cfg["option"].items():
            self.assertEqual(exp["option"][k]["values"][v["default"]], 0)
        self.assertEqual([v["on"] for v in cfg["finish"].values()], [["Body"], ["Face"]])
        self.assertIn("IceDewFace is 開啟", cfg["finish"]["IceDewAuto_face"]["when"])
        with self.assertRaises(FileExistsError):
            adapter.prepare(self.root, self.out, self.tex)

    def test_review(self):
        self.doc.write_text("format=91\n[finish.old]\n")
        self.assertEqual(adapter.prepare(self.root, self.out, self.tex)["status"], "review")
        self.assertFalse(list(self.out.glob("*.toml")))

    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            adapter.prepare(self.root, self.root / "nested")
        self.tex.write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            adapter.prepare(self.root, self.out, self.tex)
        self.assertFalse(self.out.exists())

    def test_unknown(self):
        self.export.write_text('[mesh.main.component.2]\nruns=[{piece="Part 9"}]')
        self.assertEqual(adapter.prepare(self.root, self.out)["status"], "review")
        self.assertFalse((self.out / "finish.preview.txt").exists())

    def test_batch(self):
        import scan_mods
        import csv
        bad = self.root / "bad"
        bad.mkdir()
        backup = self.root / ".overtone/base"
        backup.mkdir()
        (backup / "overtone.mod.toml").write_text("invalid")
        (bad / "overtone.mod.toml").write_text("invalid")
        scan_mods.scan(self.root, self.out, self.tex)
        with (self.out / "summary.csv").open(encoding="utf-8-sig") as stream:
            self.assertEqual(sorted(r["狀態"] for r in csv.DictReader(stream)), ["blocked", "candidate"])

    def test_92_rules(self):
        self.doc.write_text("""format=92
[part."field 2"]
mesh="field"
replaces=2
diffuse="/Textures/skin_D.dds"
[option.mask]
on.show=["Face"]
[[rule]]
wear."field 2"={diffuse="/Textures/shirt_D.dds"}
""")
        self.export.write_text("""[mesh.field.component.2]
runs=[{piece="Body"}]
[mesh.menu.component.2]
runs=[{piece="Body"},{piece="Face"}]
""")
        r = adapter.prepare(self.root, self.out, self.tex)
        self.assertEqual(r["status"], "candidate")
        self.assertEqual(r["parts"]["field 2/Body"]["kind"], "exclude")
        self.assertEqual(r["parts"]["Face"]["kind"], "exclude")
        self.assertEqual(r["parts"]["menu 2/Body"]["kind"], "body")
        self.assertEqual(tomllib.loads((self.out / "description.candidate.toml").read_text(encoding="utf8"))["format"], 92)

    def test_unsupported_version(self):
        self.doc.write_text("format=93")
        with self.assertRaisesRegex(ValueError, "93"):
            adapter.prepare(self.root, self.out)
