from pathlib import Path
import unittest
from unittest.mock import patch
import gui


class PageSelection(unittest.TestCase):
    def test_page_actions(self):
        rows=[(Path(str(i)), "demo", f"item-{i}", "可還原") for i in range(22)]
        rows.extend([(Path("a"),"other","alpha","可分析"),(Path("b"),"other","beta","已有材質")])
        win=gui.tk.Tk()
        self.addCleanup(win.destroy)
        win.attributes("-alpha",0)
        app=gui.App(win,None)
        with patch("library_ui.discover",return_value=rows):
            app.library()
            win.update()
            b=app.browser
            b.mode.set("可還原")
            b.all_btn.invoke()
            self.assertEqual(len(b.checked),22)
            self.assertIn("22",b.undo_btn.cget("text"))
            b.search.set("item-21")
            b.clear_btn.invoke()
            self.assertEqual(len(b.checked),21)
            b.search.set("")
            b.mode.set("全部")
            b.all_btn.invoke()
            self.assertEqual(len(b.checked),23)
            b.mode.set("已有材質")
            self.assertTrue(b.all_btn.instate(["disabled"]))
            b.mode.set("已勾選")
            b.clear_btn.invoke()
            self.assertFalse(b.checked)

    def test_cancel_slow_load(self):
        from threading import Event
        gate=Event()
        win=gui.tk.Tk()
        self.addCleanup(win.destroy)
        self.addCleanup(gate.set)
        win.attributes("-alpha",0)
        app=gui.App(win,None)
        def slow(path):
            gate.wait(3)
            raise ValueError("obsolete")
        with patch("library_ui.discover",return_value=[]), patch("gui.inspect_mod",side_effect=slow):
            app.load(Path("old"))
            self.assertTrue(app.busy)
            app.library()
            self.assertFalse(app.busy)
            gate.set()
            app.editor()
            with patch("gui.inspect_mod",side_effect=ValueError("new failure")):
                app.load(Path("new"))
                win.after(400,win.quit)
                win.mainloop()
            self.assertFalse(app.busy)
            self.assertEqual(app.status.get(),"new failure")

    def test_watch_removed_and_returned(self):
        import tempfile
        import library_ui as lib
        import direct as d
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            mod=root/"demo"
            (mod/".overtone").mkdir(parents=True)
            (mod/d.MAIN).write_bytes(b"format=92")
            (mod/d.EXPORT).write_bytes(b"")
            win=gui.tk.Tk()
            self.addCleanup(win.destroy)
            win.attributes("-alpha",0)
            app=gui.App(win,None)
            app.browser=lib.Library(app,root)
            app.library()
            win.update()
            b=app.browser
            def scan():
                b.check_changes()
                win.after(450,win.quit)
                win.mainloop()
            scan()
            b.bulk()
            self.assertIn(mod,b.checked)
            saved=Path(tmp)/"away"
            mod.rename(saved)
            scan()
            self.assertFalse(b.rows)
            self.assertFalse(b.checked)
            saved.rename(mod)
            scan()
            self.assertEqual(b.visible,[mod])
            self.assertFalse(b.checked)
