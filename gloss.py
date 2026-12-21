import tkinter as tk
from tkinter import ttk

PRESETS = {
    "冰露均光": (8, 2, 0, 70),
    "自然柔光": (4, 1, 0, 35),
    "絲綢柔光": (12, 8, 2, 56),
    "水潤肌膚": (20, 20, 1, 68),
    "濕身效果": (32, 38, 6, 80),
    "極致油光": (55, 60, 8, 92),
    "珍珠光澤": (16, 5, 0, 100),
}
BASE = "冰露均光"


def variants_for(profile):
    values = profile["custom"]
    face = profile["face_strength"]
    if (type(face) is not int or not 0 <= face <= 200 or
            not isinstance(values, list) or len(values) != 4 or
            any(type(v) is not int or not 0 <= v <= 100 for v in values)):
        raise ValueError("光澤參數超出範圍")
    choices = dict(PRESETS, 自訂=tuple(values))
    if profile["style"] not in choices:
        raise ValueError("未知光澤預設")
    return choices


class Gloss:
    def __init__(self, app):
        self.app = app
        self.style = tk.StringVar(value=BASE)
        self.label = tk.StringVar(value="光澤 · " + BASE)
        self.face = tk.IntVar(value=100)
        self.active = tk.BooleanVar(value=True)
        self.params = [tk.IntVar(value=v) for v in PRESETS[BASE]]
        self.custom = list(PRESETS[BASE])
        self.window = self.pending = None
        for var in (app.strength, self.face, self.active):
            var.trace_add("write", self.refresh)

    def refresh(self, *_):
        if self.pending is None:
            self.pending = self.app.win.after(32, self.redraw)

    def redraw(self):
        self.pending = None
        self.app.studio.draw()

    def reset(self):
        self.custom = list(PRESETS[BASE])
        self.face.set(100)
        self.style.set(BASE)
        self.choose()

    def options(self):
        return dict(style=self.style.get(), face_strength=self.face.get(), custom=self.custom.copy())

    def choose(self, *_):
        style = self.style.get()
        for var, value in zip(self.params, PRESETS.get(style, self.custom)):
            var.set(value)
        self.label.set("光澤 · " + style)
        self.refresh()

    def adjust(self, *_):
        self.custom = [v.get() for v in self.params]
        self.style.set("自訂")
        self.label.set("光澤 · 自訂")
        self.refresh()

    def preview(self, name):
        a = self.app
        kind = a.edits.get(name, a.parts.get(name, {}).get("kind"))
        amount = {"body": a.strength.get(), "face": self.face.get()}.get(kind, 0)
        return (amount/100 if self.active.get() else 0, *(v.get()/100 for v in self.params))

    def open(self):
        if self.window and self.window.winfo_exists():
            self.window.lift()
            return
        w = self.window = tk.Toplevel(self.app.win)
        w.title("冰露均光 · 光澤設定")
        w.transient(self.app.win)
        w.geometry(f"+{max(0,self.app.win.winfo_rootx()+15)}+{max(0,self.app.win.winfo_rooty()+65)}")
        panel = ttk.Frame(w, padding=18)
        panel.pack(fill="both", expand=True)
        menu = ttk.Combobox(panel, textvariable=self.style, values=[*PRESETS, "自訂"], state="readonly")
        menu.pack(fill="x", pady=6)
        menu.bind("<<ComboboxSelected>>", self.choose)
        for i,(label,var) in enumerate(zip(("身體強度","臉部強度","反射","銳度","壓暗","邊緣光"),
                                           (self.app.strength,self.face,*self.params))):
            if i == 2:
                ttk.Separator(panel).pack(fill="x", pady=8)
            row = ttk.Frame(panel)
            row.pack(fill="x", pady=4)
            ttk.Label(row,text=label,width=10).pack(side="left")
            tk.Scale(row, variable=var, from_=0, to=200 if i<2 else 100, length=185,
                     orient="horizontal", bg="#112332", fg="#84dede", troughcolor="#304958",
                     highlightthickness=0, bd=0, command=self.adjust if i>=2 else None).pack(side="left")
            ttk.Label(row,text="%").pack(side="left")
        ttk.Checkbutton(panel,text="模擬選取部件光澤",variable=self.active).pack(anchor="w", pady=8)
        ttk.Label(panel,text="選取身體或臉部，在實體或貼圖模式預覽。\n調整下方四項會更新自訂，關窗保留本次設定。").pack(anchor="w")
        ttk.Button(panel,text="完成",command=w.destroy).pack(fill="x",pady=(14,0))
