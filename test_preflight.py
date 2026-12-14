import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from preflight import compare


class PreflightTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        control = b'format = 82\n[option.Sexy]\ndefault = "off"\n'
        original = control + b'[finish.OriginalOil]\nlike = "oil"\n'
        (self.root / "Original-Source.toml").write_bytes(original)
        (self.root / "O.toml").write_bytes(control)
        self.candidate = self.root / "candidate.toml"
        self.candidate.write_bytes(control + Path(__file__).with_name("e2.toml").read_bytes())
        (self.root / "R3.dds").write_bytes(b"synthetic")
        self.args = self.root, hashlib.sha256(original).hexdigest(), hashlib.sha256(control).hexdigest()
        self.enterContext(patch("preflight.R3", hashlib.sha256(b"synthetic").hexdigest()))

    def test_read_only(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        result = compare(*self.args)
        self.assertEqual(result["description_comparison"], "PASS")
        self.assertFalse(result["deployable"])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_extra_oil_or_modified_option(self):
        data = self.candidate.read_bytes()
        for changed in [data + b'[finish.Extra]\nlike="oil"\n',
                        data.replace(b'"off"', b'"on"')]:
            self.candidate.write_bytes(changed)
            with self.assertRaisesRegex(ValueError, "Candidate differs"):
                compare(*self.args)

    def test_baseline_drift(self):
        for name in ["Original-Source.toml", "O.toml", "R3.dds"]:
            path = self.root / name
            data = path.read_bytes()
            path.write_bytes(data + b" ")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                compare(*self.args)
            path.write_bytes(data)
