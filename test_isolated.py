import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from isolated import inventory, swap


class CopyTests(unittest.TestCase):
    def test_cycle_and_drift(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ("original","test"):
                (root/name).mkdir()
                (root/name/"config").write_text(name)
            active=inventory(root/"test")
            clean=inventory(root/"original")
            swap(root,"original","previous",active,clean)
            self.assertEqual(inventory(root/"test"),clean)
            swap(root,"previous","original",clean,active)
            self.assertEqual(inventory(root/"test"),active)
            file=root/"test"/"config"
            file.write_text("changed")
            with self.assertRaises(ValueError):
                swap(root,"original","previous",active,clean)
            self.assertEqual(file.read_text(),"changed")
