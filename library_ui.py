"""角色庫選取和逐件備份。"""
from pathlib import Path
from queue import Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog,ttk
import tomllib
from PIL import Image, ImageTk, ImageOps
import direct as d
from auto_adapt import compatible_oil

import os
LIB=Path(os.getenv("ICEDEW_LIBRARY") or Path.home()/"Overtone Library"/"Wuthering Waves"/"character")
ICONS=Path(os.getenv("ICEDEW_ICONS") or Path.home()/".icedew"/"icons")
from design import BG,PANEL,GOLD,WHITE,MINT,MUTED,EDGE,FONT
def roots(base):
    if (base/"character").is_dir():
        base=base/"character"
    if not base.is_dir():
        return
    for folder,dirs,files in base.walk():
        dirs[:]=sorted(n for n in dirs if not n.startswith(".") and
                       not (folder/n).is_symlink() and not (folder/n).is_junction())
        if folder.is_relative_to(d.STORE) or "restored.json" in files or "active.json" in files or "manifest.json" in files and "original" in dirs:
            dirs.clear()
            continue
        if d.MAIN not in files:
            continue
        dirs.clear()
        yield folder


def discover(base):
    if (base/"character").is_dir():
        base=base/"character"
    for folder in roots(base):
        key=folder.relative_to(base).parts
        actor=key[0] if key else folder.name
        title=folder.name
        try:
            root,storage=d.checked(folder)
            doc=tomllib.loads((root/d.MAIN).read_text(encoding="utf-8-sig"))
            title=str(doc.get("name") or title)
            if d.active_install(root):
                d.recovery(root)
                status="可還原"
            elif doc.get("format") not in (91,92) or not (root/d.EXPORT).is_file():
                status="格式不支援"
            elif (doc.get("finish") and not compatible_oil(doc)) or doc.get("layer") or (root/d.DDS).exists():
                status="已有材質"
            else:
                status="可分析"
        except Exception as exc:
            status="需檢查"
            title+=f"（{exc}）"
        yield folder,actor,title,status


def operate(path,undo,tex,strength,sync,profile=None,mixed=False,update=False):
    if undo:
        return d.undo(path)
    raw=[(path/k).read_bytes() for k in (d.MAIN,d.EXPORT)]
    apply=d.update if update else d.install
    return apply(path,tex,expected=raw,strength=strength,sync=sync,profile=profile,mixed=mixed)


class Library:
    def __init__(self,app,base=LIB):
        from design import strength
        self.app=app
        self.base=base
        self.checked=set()
        self.images={}
        self.cards={}
        self.busy=False
        self.log=[]
        self.rows=[]
        self.actor=""
        self.win=w=ttk.Frame(app.win,padding=(18,4,18,12))
        self.search=tk.StringVar(w)
        self.mode=tk.StringVar(w,"全部")
        self.count=tk.StringVar(w)
        self.summary=tk.StringVar(w)
        self.status=tk.StringVar(w)
        self.heading=tk.StringVar(w)
        foot=ttk.Frame(w)
        foot.pack(side="bottom",fill="x",pady=(12,0))
        self.progress=ttk.Progressbar(foot,mode="determinate")
        self.footer_row=row=ttk.Frame(foot)
        row.pack(fill="x",pady=(10,6))
        ttk.Label(row,textvariable=self.count,foreground=MINT,font=(FONT,11,"bold")).pack(side="left")
        strength(row,app.strength)
        ttk.Checkbutton(row,text="臉部預設開啟",variable=app.sync).pack(side="left",padx=8)
        self.mixed=tk.BooleanVar()
        ttk.Checkbutton(row,text="延伸辨識（可能含衣物）",variable=self.mixed).pack(side="left")
        self.apply_btn=self.button(row,"套用勾選",lambda:self.run(False),True,"right")
        self.update_btn=self.button(row,"更新勾選",lambda:self.run(False,True),False,"right")
        self.undo_btn=self.button(row,"還原勾選",lambda:self.run(True),False,"right")
        self.button(row,"處理紀錄",self.show_log,False,"right")
        ttk.Label(foot,textvariable=self.status,foreground=MUTED,anchor="w").pack(fill="x")
        rail=ttk.Frame(w)
        rail.pack(side="left",fill="y",padx=(0,20))
        ttk.Label(rail,textvariable=self.summary,foreground=MUTED).pack(anchor="w",pady=(8,12))
        ttk.Button(rail,text="更換角色庫",command=self.pick).pack(side="bottom",fill="x",pady=(8,0))
        self.actors=ttk.Treeview(rail,show="tree",style="Actors.Treeview",selectmode="browse")
        self.actors.column("#0",width=204,stretch=False)
        scroll=ttk.Scrollbar(rail,command=self.actors.yview)
        scroll.pack(side="right",fill="y")
        self.actors.configure(yscrollcommand=scroll.set)
        self.actors.pack(fill="y",expand=True)
        self.actors.bind("<<TreeviewSelect>>",self.choose_actor)
        body=ttk.Frame(w)
        body.pack(fill="both",expand=True)
        top=ttk.Frame(body)
        top.pack(fill="x",pady=(0,8))
        ttk.Label(top,textvariable=self.heading,font=(FONT,15,"bold"),width=19,anchor="w").pack(side="left")
        self.button(top,"重新掃描",self.refresh,False,"right")
        self.entry=ttk.Entry(top,textvariable=self.search,width=20)
        self.entry.pack(side="right",padx=(8,5))
        ttk.Label(top,text="搜尋",foreground=MUTED).pack(side="right")
        bar=ttk.Frame(body)
        bar.pack(fill="x",pady=(0,8))
        self.tabs={}
        for mode in ("全部","可分析","可還原","已有材質","已勾選"):
            tab=ttk.Button(bar,text=mode,width=len(mode)+2,command=lambda m=mode:self.mode.set(m))
            tab.pack(side="left",padx=(0,3))
            self.tabs[mode]=tab
        self.clear_btn=self.button(bar,"清除此頁",lambda:self.bulk(False),False,"right")
        self.all_btn=self.button(bar,"全選此頁",self.bulk,False,"right")
        self.canvas=c=tk.Canvas(body,bg=BG,highlightthickness=0)
        sb=ttk.Scrollbar(body,command=c.yview)
        sb.pack(side="right",fill="y")
        c.configure(yscrollcommand=sb.set,yscrollincrement=30)
        c.pack(fill="both",expand=True)
        self.grid=tk.Frame(c,bg=BG)
        self.slot=c.create_window(0,0,anchor="nw",window=self.grid)
        self.grid.bind("<Configure>",lambda e:c.configure(scrollregion=c.bbox("all")))
        c.bind("<Configure>",lambda e:c.itemconfigure(self.slot,width=e.width))
        self.empty=ttk.Label(self.grid,text="沒有符合的模組，請切換角色或清除搜尋。",foreground=MUTED)
        self.search.trace_add("write",self.filter)
        self.mode.trace_add("write",self.filter)
        app.win.bind("<Control-f>",self.focus_search)
        for key in ("<Control-a>", "<Control-A>"):
            app.win.bind(key,self.select_page,add="+")
        self.generation=0
        self.scanning=False
        self.refresh()
        app.win.bind("<FocusIn>",self.focus_refresh,add="+")
        self.tick_timer=self.win.after(3000,self.tick)

        self.poll_timer=None
        self.win.bind("<Destroy>",self.stop_watch,add="+")

    def stop_watch(self,event):
        if event.widget is self.win:
            self.win.after_cancel(self.tick_timer)
            if self.poll_timer:
                self.win.after_cancel(self.poll_timer)

    def focus_refresh(self,event):
        if event.widget is self.app.win:
            self.check_changes()

    def tick(self):
        self.tick_timer=self.win.after(3000,self.tick)
        self.check_changes()

    def check_changes(self):
        if self.scanning or self.busy or self.app.busy or not self.win.winfo_ismapped():
            return
        self.scanning=True
        base,version,prior=self.base,self.generation,self.stamps
        queue=Queue()

        def worker():
            try:
                stamps={p:d.status_stamp(p) for p in roots(base)}
                rows=list(discover(base)) if stamps!=prior else None
                queue.put((stamps,rows))
            except Exception as exc:
                queue.put(exc)

        def finish():
            if queue.empty():
                self.poll_timer=self.win.after(100,finish)
                return
            self.scanning=False
            value=queue.get()
            if version!=self.generation or self.app.busy or self.busy or not self.win.winfo_ismapped():
                return
            if isinstance(value,Exception):
                self.status.set(f"自動掃描稍後重試：{value}")
                return
            stamps,rows=value
            if rows is not None:
                self.refresh(rows,stamps)
                self.status.set("模組庫已自動同步，異動項目請重新勾選。")

        Thread(target=worker,daemon=True).start()
        finish()

    def select_page(self,event):
        if self.win.winfo_ismapped() and event.widget.winfo_class() not in ("Entry","TEntry","TCombobox","Text"):
            self.bulk()
            return "break"

    def focus_search(self,event):
        if self.win.winfo_ismapped():
            self.entry.focus_set()
            self.entry.selection_range(0,"end")
            return "break"

    def button(self,parent,label,command,accent=False,side="left"):
        b=ttk.Button(parent,text=label,command=command,style="Go.TButton" if accent else "TButton")
        b.pack(side=side,padx=3)
        return b

    def pick(self):
        if not self.busy and (p:=filedialog.askdirectory(parent=self.app.win,initialdir=self.base)):
            self.base=Path(p)
            self.checked.clear()
            self.actor=""
            self.refresh()
            self.search.set("")
            self.mode.set("全部")

    def choose_actor(self,event):
        pick=self.actors.selection()
        if not pick:
            return
        actor=self.keys[int(pick[0])]
        if actor!=self.actor:
            self.actor=actor
            self.filter(True)

    def wheel(self,e):
        self.canvas.yview_scroll(-int(e.delta/120)*3,"units")
        return "break"

    def refresh(self,rows=None,stamps=None):
        if self.busy:
            return
        for card,_,_ in self.cards.values():
            card.destroy()
        self.cards.clear()
        self.generation+=1
        self.rows=list(discover(self.base)) if rows is None else rows
        current=stamps if stamps is not None else {p:d.status_stamp(p) for p,_,_,_ in self.rows}
        old=getattr(self,"stamps",{})
        self.checked.difference_update([p for p in self.checked if old.get(p)!=current.get(p)])
        self.stamps=current
        self.checked.intersection_update(p for p,_,_,s in self.rows if s in ("可還原","可分析"))
        self.keys=[""]+sorted({r[1] for r in self.rows})
        if self.actor not in self.keys:
            self.actor=""
        self.summary.set(f"角色 {len(self.keys)-1}     模組 {len(self.rows)}")
        self.actors.delete(*self.actors.get_children())
        for i,actor in enumerate(self.keys):
            if actor and actor not in self.images:
                try:
                    with Image.open(ICONS/(actor+".webp")) as im:
                        self.images[actor]=ImageTk.PhotoImage(ImageOps.fit(im.convert("RGBA"),(43,43)),master=self.win)
                except OSError:
                    pass
            count=sum(1 for row in self.rows if row[1]==actor)
            name=f"  {actor.capitalize()}   {count}" if actor else "   全部角色"
            self.actors.insert("","end",iid=str(i),text=name,image=self.images.get(actor,""))
        sel=str(self.keys.index(self.actor))
        self.actors.selection_set(sel)
        self.actors.see(sel)
        self.status.set("勾選服裝後只處理目前篩選內的項目。批次套用採自動分類，待審部件不會加入。" if self.rows else "找不到模組，請更換角色庫。")
        for p,actor,title,state in self.rows:
            f=tk.Frame(self.grid,bg=PANEL)
            mark=tk.Button(f,font=("Segoe UI Symbol",15),width=3,relief="flat",bd=0,
                           activebackground=EDGE,activeforeground=WHITE,cursor="hand2",
                           command=lambda k=p:self.toggle(k))
            mark.pack(side="left",fill="y")
            portrait=tk.Label(f,image=self.images.get(actor,""),bg=PANEL,fg=WHITE)
            portrait.pack(side="left",padx=(4,12),pady=8)
            link=tk.Button(f,text="檢視  ›",relief="flat",bd=0,fg=MINT,bg=PANEL,
                           activebackground=EDGE,activeforeground=WHITE,padx=14,pady=10,
                           cursor="hand2",command=lambda k=p:self.inspect(k))
            link.pack(side="right",padx=6)
            tint=MINT if state=="可還原" else GOLD if state=="已有材質" else MUTED
            tag=tk.Label(f,text=state,bg=PANEL,fg=tint,width=10,anchor="w")
            tag.pack(side="right",padx=8)
            name=tk.Label(f,text=title,bg=PANEL,fg=WHITE,anchor="w",font=(FONT,11,"bold"))
            name.pack(fill="x",pady=(9,0))
            sub=tk.Label(f,text=actor.capitalize() if title.casefold() in p.name.casefold() else actor.capitalize()+"    "+p.name,bg=PANEL,fg=MUTED,anchor="w",font=(FONT,9))
            sub.pack(fill="x",pady=(0,9))
            for obj in (f,portrait,name,sub,tag):
                obj.bind("<Button-1>",lambda e,k=p:self.toggle(k))
                obj.configure(cursor="hand2")
            for obj in (f,*f.winfo_children()):
                obj.bind("<MouseWheel>",self.wheel)
                obj.bind("<Enter>",lambda e,k=p:self.hover(k))
            self.cards[p]=(f,mark,state)
        self.canvas.bind("<MouseWheel>",self.wheel)
        self.filter()

    def hover(self,p):
        if not self.busy and not self.log:
            self.status.set(str(p))

    def inspect(self,p):
        if not self.busy and not self.app.busy:
            self.app.editor()
            self.app.load(p)

    def filter(self,*_):
        q=self.search.get().casefold().strip()
        mode=self.mode.get()
        self.visible=[]
        self.empty.pack_forget()
        for m,tab in self.tabs.items():
            tab.configure(style="Go.TButton" if m==mode else "Link.TButton")
        for p,actor,title,state in self.rows:
            frame,mark,_state=self.cards[p]
            frame.pack_forget()
            selected=p in self.checked
            color="#204454" if selected else PANEL
            frame.configure(bg=color)
            for child in frame.winfo_children():
                child.configure(bg=color)
            mark.configure(fg=MINT if selected else MUTED,text="☑" if selected else "☐" if state in ("可分析","可還原") else "–")
            if self.actor and actor!=self.actor:
                continue
            if q not in (actor+title+p.name).casefold() or mode not in ("全部",state) and not (mode=="已勾選" and selected):
                continue
            self.visible.append(p)
            frame.pack(fill="x",pady=(0,4))
        if not self.visible:
            self.empty.pack(pady=40)
        self.heading.set((self.actor.capitalize() or "全部模組")+f"   {len(self.visible)}")
        hits=self.checked.intersection(self.visible)
        eligible=self.eligible()
        label={"可分析":"全選可分析","可還原":"全選可還原"}.get(mode,"全選此頁")
        self.all_btn.configure(text=label if eligible or not self.visible else "無可選項",
                               state="normal" if eligible-hits and not self.busy else "disabled")
        self.clear_btn.configure(state="normal" if hits and not self.busy else "disabled")
        self.count.set(f"已選 {len(hits)} 件")
        for btn,state in ((self.apply_btn,"可分析"),(self.undo_btn,"可還原")):
            n=sum(self.cards[k][2]==state for k in hits)
            btn.configure(text=("套用勾選" if state=="可分析" else "還原勾選")+(f" ({n})" if n else ""),state="normal" if n and not self.busy else "disabled")
        self.update_btn.configure(text=f"更新勾選 ({n})" if n else "更新勾選",state="normal" if n and not self.busy else "disabled")
        if _:
            self.canvas.yview_moveto(0)


    def toggle(self,p):
        if self.busy:
            return
        if self.cards[p][2] not in ("可分析","可還原"):
            self.status.set("無法安全套用或還原。按「檢視」查看部件。")
            return
        self.checked.symmetric_difference_update({p})
        self.filter()

    def eligible(self):
        return {p for p in self.visible if self.cards[p][2] in ("可分析","可還原")}

    def bulk(self,select=True):
        if self.busy:
            return
        if select:
            self.checked.update(self.eligible())
        else:
            self.checked.difference_update(self.visible)
        self.filter()

    def show_log(self):
        w=tk.Toplevel(self.win)
        w.title("處理紀錄")
        t=tk.Text(w,bg=BG,fg=WHITE,padx=18,pady=14,width=88,height=20,wrap="word")
        t.pack(fill="both",expand=True)
        t.insert("end","\n".join(self.log) or "尚無操作")
        t.configure(state="disabled")

    def run(self,undo,update=False):
        if self.busy or self.app.busy:
            return
        state="可還原" if undo or update else "可分析"
        jobs=[p for p in self.visible if p in self.checked and self.cards[p][2]==state]
        if not jobs:
            self.status.set(f"請勾選畫面中標示「{state}」的模組。")
            return
        opts=(self.app.tex,self.app.strength.get(),self.app.sync.get(),self.app.gloss.options(),self.mixed.get())
        expected_stamps=self.stamps.copy()
        self.app.busy=self.busy=True
        self.filter()
        self.progress.pack(fill="x",before=self.footer_row)
        self.progress.configure(maximum=len(jobs),value=0)
        q=Queue()
        ok=[]
        action="還原" if undo else "更新" if update else "套用"
        def worker():
            for i,p in enumerate(jobs,1):
                q.put((p,f"{action}中 {i}/{len(jobs)}　{p.name}",None))
                try:
                    if d.status_stamp(p)!=expected_stamps.get(p):
                        raise ValueError("模組已變動，請重新勾選")
                    job=operate(p,undo,*opts,update=update)
                    q.put((p,f"{p.name}　{action}成功　{job}",True))
                except Exception as exc:
                    q.put((p,f"{p.name}　未完成　{exc}",False))
            q.put(None)
        def poll():
            while not q.empty():
                event=q.get()
                if event is None:
                    self.app.busy=self.busy=False
                    self.checked.difference_update(ok)
                    self.refresh()
                    self.progress.pack_forget()
                    self.status.set(f"{action}完成 {len(ok)}/{len(jobs)}　按「處理紀錄」查看各項結果。")
                    if self.app.source in ok:
                        self.app.load(self.app.source)
                    return
                p,msg,result=event
                self.status.set(msg)
                if result is not None:
                    self.log.append(msg)
                    self.progress.step()
                if result:
                    ok.append(p)
            self.win.after(80,poll)
        Thread(target=worker,daemon=True).start()
        poll()
