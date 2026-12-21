"""冰露均光桌面配色及共用元件。"""
import tkinter as tk
from tkinter import ttk

BG="#101c29"
PANEL="#192c3b"
RAIL="#142434"
EDGE="#304758"
WHITE="#eff6fa"
MINT="#82dfdd"
GOLD="#f2c487"
MUTED="#aac1cf"
FONT="Microsoft JhengHei UI"


def theme(w):
    w.configure(bg=BG)
    w.option_add("*Font","{Microsoft JhengHei UI} 10")
    w.option_add("*TCombobox*Listbox.background",PANEL)
    w.option_add("*TCombobox*Listbox.foreground",WHITE)
    st=ttk.Style(w)
    st.theme_use("clam")
    st.configure(".",font=(FONT,10),background=BG,foreground=WHITE,
                 bordercolor=EDGE,lightcolor=EDGE,darkcolor=EDGE,focuscolor=MINT)
    st.configure("TButton",background=EDGE,relief="flat",padding=(10,7),borderwidth=0)
    st.map("TButton",background=[("active","#435f72")],foreground=[("disabled","#869cab")])
    st.configure("Go.TButton",background=MINT,foreground=BG,font=(FONT,10,"bold"))
    st.map("Go.TButton",background=[("disabled",PANEL),("active","#adfaf0")])
    st.configure("Link.TButton",background=BG,foreground=MINT)
    for k in ("TCheckbutton","TRadiobutton"):
        st.configure(k,indicatorbackground=EDGE,padding=4)
        st.map(k,background=[("active",PANEL)],indicatorbackground=[("selected",MINT)],foreground=[("active",MINT)])
    for k in ("TCombobox","TEntry"):
        st.configure(k,fieldbackground=PANEL,insertcolor=WHITE,padding=6,arrowcolor=MINT)
        st.map(k,fieldbackground=[("readonly",PANEL)],foreground=[("readonly",WHITE)],background=[("active",EDGE)])
    st.configure("Treeview",background=RAIL,fieldbackground=RAIL,rowheight=34,borderwidth=0)
    st.configure("Treeview.Heading",background=PANEL,foreground=MUTED,padding=7,relief="flat")
    st.map("Treeview.Heading",background=[("active",EDGE)])
    st.map("Treeview",background=[("selected","#285568")],foreground=[("selected",WHITE)])
    st.configure("Actors.Treeview",rowheight=52,font=(FONT,10,"bold"),padding=0)
    st.configure("Vertical.TScrollbar",background=EDGE,troughcolor=BG,arrowcolor=MUTED,borderwidth=0,arrowsize=12)
    st.map("Vertical.TScrollbar",background=[("active","#4a6878")])
    st.configure("Horizontal.TScale",background=MINT,troughcolor=EDGE,sliderlength=14)
    st.map("Horizontal.TScale",background=[("active",WHITE)])
    st.configure("Horizontal.TProgressbar",background=MINT,troughcolor=EDGE)


def brand(parent):
    c=tk.Canvas(parent,width=40,height=42,bg=BG,highlightthickness=0)
    c.pack(side="left")
    c.create_polygon(19,2,33,25,28,35,18,40,6,32,5,22,fill=MINT)
    c.create_polygon(19,2,20,26,6,32,5,22,fill="#4698ad")
    c.create_polygon(19,2,33,25,20,26,fill="#d2ffff")
    c.create_polygon(6,32,20,26,18,40,fill="#267689")
    tk.Label(parent,text="冰露均光",bg=BG,fg=WHITE,font=(FONT,16,"bold")).pack(side="left",padx=(6,28))


def strength(parent,var):
    ttk.Label(parent,text="光澤強度",foreground=MUTED).pack(side="left",padx=(12,5))
    bar=tk.Scale(parent,from_=0,to=200,length=132,orient="horizontal",background=MINT,activebackground=WHITE,troughcolor=EDGE,highlightthickness=0,showvalue=False,sliderlength=14,width=10,bd=0,sliderrelief="flat")
    bar.set(var.get())
    bar.configure(command=lambda v:var.set(round(float(v))))
    bar.pack(side="left",padx=5)
    value=ttk.Label(parent,text=f"{var.get()}%",foreground=MINT,width=5,font=("Segoe UI",11,"bold"))
    value.pack(side="left")
    def update(*_):
        value.configure(text=f"{var.get()}%")
        if round(bar.get())!=var.get():
            bar.set(var.get())
    key=var.trace_add("write",update)
    bar.bind("<Destroy>",lambda e:var.trace_remove("write",key))
