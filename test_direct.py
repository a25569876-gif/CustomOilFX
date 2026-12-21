import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import tomllib
import direct as d


class DirectTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base=Path(temp.name)
        self.root=base/"mod"
        (self.root/".overtone").mkdir(parents=True)
        self.raw=[b"format=92\n",b'[mesh.main.component.2]\nruns=[{piece="Body"},{piece="Face"},{piece="Dress"}]']
        for k,v in zip((d.MAIN,d.EXPORT),self.raw):
            (self.root/k).write_bytes(v)
        self.tex=base/"mat"
        self.tex.write_bytes(b"sample")
        for key,value in [("direct.STORE",base/"store"),("direct.MATCAP",d.sha(b"sample")),
                          ("auto_adapt.MATCAP",d.sha(b"sample"))]:
            self.enterContext(patch(key,value))

    def apply(self):
        return d.install(self.root,self.tex,expected=self.raw,sync=True,strength=150)

    def original(self):
        self.assertFalse((self.root/d.DDS).exists())
        self.assertEqual([d.read(self.root/k) for k in (d.MAIN,d.EXPORT)],self.raw)

    def current(self):
        return [d.read(self.root/k) for k in (d.MAIN,d.EXPORT)]

    def test_memory_update_undo(self):
        import library_ui as lib
        d.remember(self.root,self.raw,{"Face":"review"})
        lib.operate(self.root,False,self.tex,100,False)
        self.assertEqual(d.remembered(self.root,self.current()),{"Face":"review"})
        self.assertNotIn("IceDewFace",self.current()[0].decode())
        profile=dict(style="自然柔光",face_strength=61,custom=[8,2,0,70])
        lib.operate(self.root,False,self.tex,130,True,profile,update=True)
        config=tomllib.loads(self.current()[0].decode())
        self.assertEqual(config["option"]["IceDewStyle"]["default"],"自然柔光")
        self.assertEqual(len(config["finish"]),8)
        d.remember(self.root,self.current(),{})
        d.update(self.root,self.tex,expected=self.current(),profile=profile)
        self.assertEqual(len(tomllib.loads(self.current()[0].decode())["finish"]),16)
        d.undo(self.root)
        self.original()
        self.assertEqual(d.remembered(self.root,self.raw),{})

    def test_memory_scope(self):
        d.remember(self.root,self.raw,{"Face":"exclude"})
        self.assertFalse(d.remembered(self.root,[self.raw[0]+b" ",self.raw[1]]))
        self.assertFalse(d.remembered(self.root.parent/"other",self.raw))

    def test_update_failed_commit(self):
        self.apply()
        old=self.current()
        replace=d.replace
        def fail(path,*args):
            if path.name=="active.json":
                raise OSError("failed commit")
            replace(path,*args)
        with patch("direct.replace",fail),self.assertRaises(OSError):
            d.update(self.root,self.tex,expected=old,profile=dict(style="自訂",face_strength=60,custom=[1,2,3,4]))
        self.assertEqual(old,self.current())
        d.undo(self.root)
        self.original()

    def test_clean_reimport(self):
        self.raw[0]+=b'id="0123456789abcdef1234"\n'
        (self.root/d.MAIN).write_bytes(self.raw[0])
        d.remember(self.root,self.raw,{"Face":"review"})
        old=self.apply()
        (self.root/d.DDS).unlink()
        (self.root/d.EXPORT).write_bytes(self.raw[1])
        self.raw[0]=self.raw[0].replace(b"01234567",b"11234567")
        (self.root/d.MAIN).write_bytes(self.raw[0]+b"extra=1\n")
        self.assertTrue(d.active_install(self.root))
        with self.assertRaises(ValueError):
            self.apply()
        (self.root/d.MAIN).write_bytes(self.raw[0])
        self.assertFalse(d.active_install(self.root))
        self.assertEqual(d.remembered(self.root,self.raw),{"Face":"review"})
        self.apply()
        self.assertTrue((old/"reimported.json").exists())
        d.undo(self.root)
        self.original()

    def test_reinstall_same_id(self):
        import library_ui as lib
        job=self.apply()
        saved=self.root.with_name("previous")
        self.root.rename(saved)
        (self.root/".overtone").mkdir(parents=True)
        for k,v in zip((d.MAIN,d.EXPORT),self.raw):
            (self.root/k).write_bytes(v)
        self.assertEqual(next(lib.discover(self.root))[-1],"可分析")
        self.assertTrue((job.parent/"active.json").exists())
        self.apply()
        self.assertTrue((job/"reimported.json").exists())
        d.undo(self.root)
        self.original()

    def test_cycle(self):
        job=self.apply()
        doc=tomllib.loads((self.root/d.MAIN).read_text(encoding="utf8"))
        self.assertEqual(set(doc["piece"]),{"Body","Face"})
        self.assertEqual(doc["slider"]["IceDewStrength"]["default"],1.5)
        self.assertEqual(doc["option"]["IceDewFace"]["default"],"開啟")
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(job,d.undo(self.root))
        self.original()
        self.apply()
        d.undo(self.root)
        self.original()

    def test_normalized_legacy_and_styles(self):
        for profile in (None, dict(style="自然柔光",face_strength=80,custom=[8,2,0,70])):
            job=d.install(self.root,self.tex,expected=self.raw,sync=True,profile=profile)
            main=(job/"description.candidate.toml").read_text("utf8")
            if profile:
                config=tomllib.loads(main)
                self.assertEqual(len(config["option"]["IceDewStyle"]["choices"]),8)
                self.assertEqual(len(config["finish"]),16)
            (self.root/d.MAIN).write_bytes(main.replace('default = "關閉"','').encode())
            (self.root/d.EXPORT).write_bytes(b"\n"+(self.root/d.EXPORT).read_bytes())
            d.undo(self.root)
            self.original()
            self.assertEqual(len(list(job.glob("before-undo-*"))),2)

    def test_unrelated_change_with_reformat(self):
        self.apply()
        path=self.root/d.EXPORT
        path.write_bytes(b"extra=1\n"+path.read_bytes())
        with self.assertRaises(ValueError):
            d.undo(self.root)

    def test_drift(self):
        self.apply()
        (self.root/d.MAIN).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            d.undo(self.root)
        self.assertEqual(d.read(self.root/d.MAIN),b"changed")

    def test_rollback(self):
        replace=d.replace
        def fail(path,data,expected):
            if path.name==d.MAIN:
                raise OSError("write failed")
            replace(path,data,expected)
        with patch.object(d,"replace",fail),self.assertRaises(OSError):
            self.apply()
        self.original()

    def test_collision(self):
        (self.root/d.DDS).write_bytes(b"existing")
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(d.read(self.root/d.DDS),b"existing")

    def test_import_backup_and_recover(self):
        original=self.root.parent/"original"
        (original/".overtone").mkdir(parents=True)
        for name in (d.MAIN,d.EXPORT):
            (original/name).write_bytes(d.read(self.root/name))
        def hashes():
            return {k:d.sha(d.read(self.root/k)) for k in d.NAMES}
        before=hashes()
        self.apply()
        current=hashes()
        with patch.object(d,"STORE",original.parent/"imported"):
            with self.assertRaises(ValueError):
                d.import_backup(self.root,original,before,before)
            d.import_backup(self.root,original,before,current)
            self.assertEqual(current,hashes())
            d.undo(self.root)
            self.original()

    def test_library(self):
        from library_ui import discover
        hidden=self.root.parent/".overtone"/"base"
        hidden.mkdir(parents=True)
        (hidden/d.MAIN).write_bytes(self.raw[0])
        def states():
            return [s for p,actor,title,s in discover(self.root.parent)]
        self.assertEqual(states(),["可分析"])
        self.apply()
        self.assertEqual(states(),["可還原"])
        (self.root/d.MAIN).write_bytes(b"format=91")
        self.assertEqual(states(),["需檢查"])

    def test_existing_oil(self):
        import auto_adapt
        self.raw[0]+=b"[option.Oil]\n[finish.Oil]\nlike='oil'\nwhere='skin'\nwhen = 'Oil is on'\nstrength=0.57\n"
        (self.root/d.MAIN).write_bytes(self.raw[0])
        self.apply()
        doc=tomllib.loads((self.root/d.MAIN).read_text(encoding="utf8"))
        self.assertEqual(doc["finish"]["Oil"]["when"],"Oil is on and IceDewAuto is 關閉")
        self.assertEqual(doc["finish"]["Oil"]["strength"],.57)
        self.assertFalse(auto_adapt.compatible_oil(doc))
        d.undo(self.root)
        self.original()
