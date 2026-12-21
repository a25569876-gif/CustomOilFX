"""冰露均光 Windows 桌面工具。"""
import argparse
import direct
import csv
import os
import tkinter as tk
from datetime import datetime
from pathlib import Path
from threading import Thread
from queue import Queue
from tkinter import ttk, filedialog

from auto_adapt import compatible_oil, inspect_mod, prepare
from scan_mods import scan
from isolated import apply_copy, undo_copy, location

KINDS = {"body":"身體", "face":"臉部", "exclude":"排除", "skip":"略過", "review":"待審"}
from design import BG, MINT as TEAL, MUTED, GOLD, theme, brand, strength


class App:
    def __init__(self, win, texture=None, dest=None):
        self.win = win
        win.title("冰露均光  ·  CustomOilFX")
        win.geometry(f"{min(1360,win.winfo_screenwidth()-40)}x{min(850,win.winfo_screenheight()-90)}")
        win.minsize(1020, 650)
        theme(win)
        self.tex = Path(texture) if texture else None
        self.dest = Path(dest) if dest else Path.home()/"Documents"/"IceDew"
        self.source = self.result = None
        self.parts, self.edits = {}, {}
        self.loading = None
        self.busy = False
        self.search = tk.StringVar()
        self.filter = tk.StringVar(value="全部")
        self.strength = tk.IntVar(value=100)
        self.sync = tk.BooleanVar()
        from gloss import Gloss
        self.gloss = Gloss(self)
        self.title = tk.StringVar(value="選擇模組資料夾，或將資料夾拖到桌面捷徑")
        self.info = tk.StringVar(value="支援原生格式 91、92   ·   來源唯讀")
        self.status = tk.StringVar(value="請選擇包含 overtone.mod.toml 的資料夾。")
        self.paths = tk.StringVar()
        self.update_paths()
        top = tk.Frame(win,bg=BG)
        top.pack(fill="x",padx=20,pady=(10,8))
        brand(top)
        self.nav={}
        for title,command in (("模組庫",self.library),("材質檢視台",self.editor)):
            item=ttk.Button(top,text=title,command=command,style="Link.TButton")
            item.pack(side="left",padx=3)
            self.nav[title]=item
        self.nav["材質檢視台"].configure(style="Go.TButton")
        ttk.Button(top,text="開啟模組資料夾",command=self.pick_folder).pack(side="right")
        ttk.Button(top,textvariable=self.gloss.label,command=self.gloss.open).pack(side="right")
        ttk.Button(top,text="工具與輸出",command=self.tools).pack(side="right",padx=8)
        self.main=main=ttk.Frame(win,padding=(20,0,20,10))
        main.pack(fill="both",expand=True)

        def row():
            frame = ttk.Frame(main)
            frame.pack(fill="x", pady=4)
            return frame

        def button(parent, text, cmd, primary=False):
            item = ttk.Button(parent,text=text,command=cmd,style="Go.TButton" if primary else "TButton")
            item.pack(side="left",padx=(0,6))
            return item

        line=row()
        self.open_btn=ttk.Button(line,text="開啟結果",command=lambda:os.startfile(self.result))
        self.open_btn.pack(side="right")
        self.open_btn.state(["disabled"])
        ttk.Button(line,text="重設調整",command=self.restore).pack(side="right",padx=8)
        ttk.Label(line,textvariable=self.title,font=("Microsoft JhengHei UI",14,"bold")).pack(side="left")
        line = row()
        ttk.Label(line,textvariable=self.info,foreground=TEAL).pack(side="left")
        ttk.Combobox(line,textvariable=self.filter,values=["全部",*KINDS.values()],width=6,
                     state="readonly").pack(side="right")
        ttk.Entry(line,textvariable=self.search,width=18).pack(side="right",padx=6)
        ttk.Label(line,text="搜尋").pack(side="right")
        frame = ttk.Frame(main)
        frame.pack(fill="both", expand=True,pady=5)
        workspace=frame
        self.tree = ttk.Treeview(frame,columns=("name","kind","hint","files"),show="headings",height=6)
        for key, label, width in zip(self.tree["columns"],["部件名稱","分類","判斷依據","貼圖檔名"],[265,95,110,355]):
            self.tree.heading(key,text=label)
            self.tree.column(key,width=width,minwidth=65,stretch=key in ("name","files"))
        self.tree.configure(displaycolumns=("name","kind","hint"))
        self.tree.column("name",width=162,stretch=True)
        self.tree.column("kind",width=72)
        self.tree.column("hint",width=138)
        for col in ("name","kind","hint"):
            self.tree.heading(col,anchor="w")
        from studio import Studio
        self.studio=Studio(frame,self)
        bar = ttk.Scrollbar(frame,command=self.tree.yview)
        bar.pack(side="right",fill="y")
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.pack(side="left",fill="y")
        self.tree.tag_configure("review",foreground=GOLD)
        self.tree.tag_configure("exclude",foreground=MUTED)
        self.tree.tag_configure("edited",background="#164449")
        self.tree.tag_configure("body",foreground=TEAL)
        self.tree.tag_configure("face",foreground="#cbb9ff")
        self.search.trace_add("write",self.render)
        self.filter.trace_add("write",self.render)
        line = row()
        button(line,"全選",self.select_all)
        self.tree.bind("<Control-a>",self.select_all)
        self.tree.bind("<Control-A>",self.select_all)
        for kind in ("body","face","exclude"):
            button(line,KINDS[kind],lambda k=kind:self.edit(k))
        button(line,"還原分類",lambda:self.edit(None))
        ttk.Label(line,text="Ctrl+A 全選篩選結果，略過鎖定項目。").pack(side="left")
        line = row()
        strength(line,self.strength)
        ttk.Checkbutton(line,text="生成時預設開啟臉部光澤",variable=self.sync).pack(side="left",padx=15)
        self.save_btn = ttk.Button(line,text="生成設定與報告",style="Go.TButton",command=self.save)
        self.install_btn=ttk.Button(line,text="直接套用",style="Go.TButton",command=lambda:self.direct(False))
        self.install_btn.pack(side="right")
        self.updating=False
        ttk.Button(line,text="還原模組",command=lambda:self.direct(True)).pack(side="right",padx=8)
        self.save_btn.pack(side="right")
        self.save_btn.state(["disabled"])
        self.candidate=None
        self.copy_label=tk.StringVar(value="生成後可套用，或選擇已有的候選資料夾")
        ttk.Label(row(),textvariable=self.status,wraplength=960,foreground=MUTED).pack(anchor="w")
        workspace.pack_propagate(False)
        workspace.configure(height=180)
        self.source_stamp=None
        self.watch_path=None
        self.watch_timer=win.after(3000,self.watch_source)
        win.bind("<Destroy>",lambda e: win.after_cancel(self.watch_timer) if e.widget is win else None,add="+")

    def watch_source(self):
        self.watch_timer=self.win.after(3000,self.watch_source)
        if self.busy or not self.watch_path or not self.main.winfo_ismapped():
            return
        try:
            stamp=direct.status_stamp(self.watch_path)
        except OSError:
            return
        if stamp==self.source_stamp:
            return
        self.source_stamp=stamp
        if all(stamp[:3]):
            self.load(self.watch_path)
        else:
            self.status.set("模組已移除或正在匯入，等待檔案完整後重新載入。")
            self.install_btn.state(["disabled"])
            self.save_btn.state(["disabled"])

    def tools(self):
        if self.busy:
            return
        if hasattr(self,"drawer") and self.drawer.winfo_exists():
            self.drawer.lift()
            return
        self.drawer=w=tk.Toplevel(self.win,bg=BG)
        w.title("冰露均光  /  工具與輸出")
        w.transient(self.win)
        def section(title):
            ttk.Label(w,text=title,font=("Microsoft JhengHei UI",13,"bold")).pack(anchor="w",padx=20,pady=(18,10))
            f=ttk.Frame(w)
            f.pack(fill="x",padx=20)
            return f
        def button(line,title,cmd,primary=False):
            ttk.Button(line,text=title,command=cmd,style="Go.TButton" if primary else "TButton").pack(side="left",padx=(0,6))
        line=section("貼圖與輸出")
        button(line,"選擇 DDS",self.pick_tex)
        button(line,"輸出位置",self.pick_dest)
        button(line,"批次掃描角色庫",self.batch)
        ttk.Label(w,textvariable=self.paths,wraplength=480,foreground=MUTED).pack(anchor="w",padx=20,pady=8)
        line=section("隔離測試副本")
        button(line,"選擇候選",self.choose_candidate)
        button(line,"套用到測試副本",lambda:self.copy_action(False),True)
        button(line,"還原測試副本",lambda:self.copy_action(True))
        button(line,"開啟副本",self.open_copy)
        ttk.Label(w,textvariable=self.copy_label,foreground=TEAL).pack(anchor="w",padx=20,pady=10)
        ttk.Label(w,textvariable=self.status,wraplength=480).pack(anchor="w",padx=20,pady=(0,18))

    def pick_folder(self):
        if not self.busy and (path:=filedialog.askdirectory(title="選擇模組資料夾")):
            self.editor()
            self.load(Path(path))

    def editor(self):
        if self.busy:
            return
        if hasattr(self,"browser"):
            self.browser.win.pack_forget()
        self.main.pack(fill="both",expand=True)
        self.nav["模組庫"].configure(style="Link.TButton")
        self.nav["材質檢視台"].configure(style="Go.TButton")

    def library(self):
        if self.loading is not None:
            self.loading = None
            self.busy = False
            self.title.set("已取消載入")
            self.status.set("請重新選擇模組。")
        if self.busy:
            return
        from library_ui import Library
        self.main.pack_forget()
        if not hasattr(self,"browser"):
            self.browser=Library(self)
        else:
            self.browser.refresh()
        self.browser.win.pack(fill="both",expand=True)
        self.nav["模組庫"].configure(style="Go.TButton")
        self.nav["材質檢視台"].configure(style="Link.TButton")

    def direct(self,restore):
        import direct
        if self.busy:
            return
        if not self.source:
            self.status.set("請先選擇要修改的模組。")
            return
        try:
            if direct.status_stamp(self.source)!=self.source_stamp or not all(self.source_stamp[:3]):
                self.status.set("模組已變動，請等待自動重新載入。")
                return
        except OSError as exc:
            self.status.set(str(exc))
            return
        root,tex=self.source,self.tex
        apply=direct.update if self.updating else direct.install
        opts=dict(strength=self.strength.get(),sync=self.sync.get(),profile=self.gloss.options(),
                  edits=dict(self.edits),expected=self.raw)
        self.busy=True
        self.status.set(("正在還原 " if restore else "正在備份並套用至 ")+str(root))
        queue=Queue()
        def worker():
            try:
                queue.put(direct.undo(root) if restore else apply(root,tex,**opts))
            except Exception as exc:
                queue.put(exc)
        def finish():
            if queue.empty():
                self.win.after(80,finish)
                return
            self.busy=False
            value=queue.get()
            if isinstance(value,Exception):
                self.status.set(f"未完成。{value}")
                return
            self.result=value
            self.open_btn.state(["!disabled"])
            self.load(root, ("已還原原始檔案。" if restore else
                             "已套用。開啟 Ice dew auto，再用 Ice dew style 八選一。")+"按「開啟結果」查看備份。")
        Thread(target=worker,daemon=True).start()
        finish()

    def choose_candidate(self):
        if self.busy:
            return
        path=filedialog.askdirectory(initialdir=self.dest,title="選擇含 report.json 的候選資料夾")
        if path:
            self.set_candidate(Path(path))

    def set_candidate(self,path):
        self.candidate=path
        self.copy_label.set(path.name if path else "請生成或選擇候選資料夾")

    def open_copy(self):
        try:
            if not self.candidate or not location(self.candidate).is_dir():
                self.status.set("請先套用到測試副本。")
                return
            os.startfile(location(self.candidate))
        except Exception as exc:
            self.status.set(str(exc))

    def copy_action(self,undo):
        if self.busy:
            return
        source,result=self.source,self.candidate
        if not result or (not undo and not source):
            self.status.set("請先選擇候選。套用時也需選擇對應的來源模組。")
            return
        self.busy=True
        self.status.set("正在驗證隔離副本，請稍候…")
        queue=Queue()
        def worker():
            try:
                queue.put(undo_copy(result) if undo else apply_copy(source,result))
            except Exception as exc:
                queue.put(exc)
        def finish():
            if queue.empty():
                self.win.after(80,finish)
                return
            self.busy=False
            value=queue.get()
            if isinstance(value,Exception):
                self.status.set(f"未完成。{value}")
            else:
                self.status.set("測試副本已還原，舊版保留於 previous。" if undo else
                                "已套用至 test。選項對照另存，尚未匯入遊戲。按「開啟副本」查看。")
        Thread(target=worker,daemon=True).start()
        finish()

    def update_paths(self):
        self.paths.set(f"貼圖   {self.tex.name if self.tex else '未指定（僅預覽）'}      /      輸出   {self.dest}")

    def pick_dest(self):
        if not self.busy and (s:=filedialog.askdirectory(title="選擇輸出位置，會自動建立新目錄")):
            self.dest = Path(s)
            self.update_paths()

    def pick_tex(self):
        if not self.busy and (s:=filedialog.askopenfilename(filetypes=[("均光貼圖","*.dds")])):
            self.tex = Path(s)
            self.update_paths()

    def pick(self):
        if not self.busy and (s:=filedialog.askdirectory(title="選擇模組")):
            self.load(Path(s))

    def load(self, path, notice=""):
        if self.busy:
            return
        self.busy = True
        self.source, self.parts, self.edits = None, {}, {}
        self.set_candidate(None)
        self.save_btn.state(["disabled"])
        self.render()
        self.title.set("正在載入 " + path.name)
        self.watch_path=path
        try:
            self.source_stamp=direct.status_stamp(path)
        except OSError:
            self.source_stamp=None
        self.loading = queue = Queue()

        def worker():
            try:
                queue.put(inspect_mod(path))
            except Exception as exc:
                queue.put(exc)

        def poll(ticks=0):
            if self.loading is not queue:
                return
            if queue.empty():
                self.status.set(f"背景分析網格與貼圖中 · {ticks//10} 秒　按「模組庫」可取消顯示。")
                self.win.after(100, poll, ticks+1)
                return
            self.loading = None
            self.busy = False
            result = queue.get()
            if isinstance(result, Exception):
                self.title.set("讀取失敗")
                self.status.set(notice + str(result))
                return
            self.show_loaded(path, *result)
            if notice:
                self.status.set(notice)

        Thread(target=worker,daemon=True).start()
        poll()

    def show_loaded(self, path, raw, doc, parts):
        self.source, self.raw, self.parts, self.edits = path, raw, parts, {}
        self.updating=False
        warning=""
        try:
            self.updating=direct.active_install(path)
            saved=direct.remembered(path,raw)
            self.edits={n:k for n,k in saved.items() if n in parts and parts[n]["kind"]!="exclude"}
        except (OSError,ValueError,KeyError) as exc:
            warning=f"分類記憶未載入：{exc}。"
        self.install_btn.state(["!disabled"])
        self.install_btn.configure(text="更新油光" if self.updating else "直接套用")
        self.tree.selection_remove(*self.tree.selection())
        self.studio.mesh=None
        self.title.set(f"{path.name}    ·    格式 {doc['format']}")
        self.sync.set(False)
        pending=sum(self.edits.get(n,v["kind"])=="review" for n,v in parts.items())
        self.filter.set("待審" if pending else "全部")
        self.search.set("")
        self.save_btn.state(["!disabled"])
        self.status.set("冰露開啟時暫停原版 Oil，關閉後由原開關控制。" if compatible_oil(doc) else "來源已有光澤或圖層，只輸出預覽與報告。" if doc.get("layer") or doc.get("finish")
                        else "待審部件不會套用。" if any(v["kind"]=="body" for v in parts.values()) else "未找到身體部件，僅輸出報告。")

        if self.updating:
            self.status.set("按「更新油光」套用目前設定，保留最初備份。")
        self.status.set(warning+f"已記住 {len(self.edits)} 件。"+self.status.get())
        bodies=[str(i) for i,v in enumerate(parts) if self.edits.get(v,parts[v]["kind"])=="body"]
        if pending:
            self.next_review()
            self.status.set(f"{pending} 件待審。待審與略過均不套用。"+self.status.get())
        elif bodies:
            self.tree.selection_set(bodies[0])
            self.tree.focus(bodies[0])
            self.tree.see(bodies[0])
            self.status.set(f"已自動納入 {len(bodies)} 個身體部件，定位到第一個。可手動排除誤判。"+self.status.get())

    def next_review(self):
        ids=self.tree.get_children()
        if ids:
            self.tree.selection_set(ids[0])
            self.tree.focus(ids[0])
            self.tree.see(ids[0])

    def render(self,*_):
        old=self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        counts = dict.fromkeys(KINDS,0)
        for i,(name,data) in enumerate(self.parts.items()):
            kind = self.edits.get(name,data["kind"])
            counts[kind] += 1
            files = "  ·  ".join(data["diffuse"])
            if self.filter.get() not in ("全部",KINDS[kind]) or self.search.get().lower() not in (name+files).lower():
                continue
            label = KINDS[kind] + (" *" if name in self.edits else "")
            self.tree.insert("","end",iid=str(i),values=(name,label,("手動指定" if name in self.edits else data.get("evidence") or " / ".join(data["layer"]) or {"review":"證據不足","exclude":"排除規則"}.get(kind,"名稱辨識")),files),
                             tags=(kind,"edited" if name in self.edits else ""))
        keep=[i for i in old if self.tree.exists(i)]
        if keep:
            self.tree.selection_set(keep)
            self.tree.see(keep[0])
        else:
            self.studio.select()
        self.info.set(f"共 {len(self.parts)} 件   " + "  ".join(f"{KINDS[k]} {v}" for k,v in counts.items()))

    def select_all(self,event=None):
        kinds=list(self.parts.values())
        ids=[i for i in self.tree.get_children() if kinds[int(i)]["kind"]!="exclude"]
        self.tree.selection_set(ids)
        self.tree.focus_set()
        self.status.set(f"已選取 {len(ids)} 個可編輯部件。標記會套用到所有選取項目。")
        return "break"

    def edit(self, kind):
        if self.busy:
            return
        names = list(self.parts)
        chosen = [names[int(i)] for i in self.tree.selection()]
        if not chosen or any(self.parts[n]["kind"]=="exclude" for n in chosen):
            self.status.set("請選取可編輯的列。自動排除項目不可改為皮膚。")
            return
        previous=dict(self.edits)
        for name in chosen:
            if kind is None:
                self.edits.pop(name,None)
            else:
                self.edits[name]=kind
        try:
            direct.remember(self.source,self.raw,self.edits)
        except (OSError,ValueError,KeyError) as exc:
            self.edits=previous
            self.status.set(f"未儲存分類：{exc}")
            return
        self.status.set(f"已記住 {len(self.edits)} 件手動分類。「還原分類」可移除記憶。")
        self.render()
        if self.filter.get()=="待審":
            if self.tree.get_children():
                self.next_review()
            elif not self.search.get():
                self.filter.set("全部")
        self.status.set("已更新分類。星號表示手動標記，原始檔案未變動。")

    def restore(self):
        if self.busy or not self.source:
            self.status.set("請先選擇模組。")
            return
        try:
            out=self.dest / datetime.now().strftime("Original-%Y%m%d-%H%M%S-%f")
            if out.resolve().is_relative_to(self.source.resolve()):
                raise ValueError("請選擇模組外的輸出位置")
            out.mkdir(parents=True,exist_ok=False)
            for file,data in zip(("description.original.toml","export.original.toml"),self.raw):
                with (out/file).open("xb") as f:
                    f.write(data)
                if (out/file).read_bytes()!=data:
                    raise ValueError("副本內容不符")
            direct.remember(self.source,self.raw,{})
            self.edits.clear()
            self.gloss.reset()
            self.strength.set(100)
            self.sync.set(False)
            self.render()
            self.result=out
            self.open_btn.state(["!disabled"])
            self.status.set("已重設分類、強度與同步，另存兩份原始設定。舊候選保留。按「開啟結果」查看。")
        except Exception as exc:
            self.status.set(str(exc))

    def save(self):
        if self.busy or not self.source:
            return
        opts = dict(strength=self.strength.get(),sync=self.sync.get(),profile=self.gloss.options(),edits=dict(self.edits),expected=self.raw)
        self.run(self.source,lambda root,out,tex:prepare(root,out,tex,**opts))

    def batch(self):
        if not self.busy and (s:=filedialog.askdirectory(title="批次掃描，使用目前光澤設定")):
            opts=dict(strength=self.strength.get(),sync=self.sync.get(),profile=self.gloss.options())
            self.run(Path(s),lambda root,out,tex:scan(root,out,tex,**opts))

    def run(self, root, action):
        self.set_candidate(None)
        self.busy = True
        self.save_btn.state(["disabled"])
        self.open_btn.state(["disabled"])
        self.status.set("正在分析並寫入獨立目錄…")
        out = self.dest / datetime.now().strftime("IceDew-%Y%m%d-%H%M%S-%f")
        queue = Queue()
        def worker():
            try:
                queue.put(action(root,out,self.tex))
            except Exception as exc:
                queue.put(exc)
        def finish():
            if queue.empty():
                self.win.after(80,finish)
                return
            self.busy = False
            if self.source:
                self.save_btn.state(["!disabled"])
            report = queue.get()
            if isinstance(report,Exception):
                self.status.set(f"未完成，請檢查來源與輸出位置。{report}")
                return
            self.result = out
            self.open_btn.state(["!disabled"])
            if report is None:
                with (out/"summary.csv").open(encoding="utf-8-sig") as stream:
                    states = [r["狀態"] for r in csv.DictReader(stream)]
                text = f"批次共 {len(states)} 件，候選 {states.count('candidate')}、待審 {states.count('review')}、錯誤 {states.count('blocked')}。"
            elif report["issues"]:
                text = "僅供審核。"+"、".join(report["issues"])+"。"
            else:
                self.set_candidate(out)
                text = "候選設定已生成，尚未安裝。"
            self.status.set(text+"請按「開啟結果」查看。")
        Thread(target=worker,daemon=True).start()
        finish()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--texture")
    parser.add_argument("--dest")
    parser.add_argument("source",nargs="?")
    args = parser.parse_args()
    win = tk.Tk()
    app = App(win,args.texture,args.dest)
    if args.source:
        app.load(Path(args.source))
    else:
        app.library()
    win.protocol("WM_DELETE_WINDOW",lambda: win.bell() if app.busy and app.loading is None else win.destroy())
    win.mainloop()
