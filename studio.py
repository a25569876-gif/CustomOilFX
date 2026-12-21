"""唯讀網格檢視與 UV 取樣。"""
import tkinter as tk
import tomllib
from functools import lru_cache


@lru_cache(maxsize=6)
def surface_texture(path, stamp):
    with Image.open(path) as src:
        if src.width*src.height>8192**2:
            raise ValueError("貼圖超過 8192 × 8192 像素")
        rgb=src.convert("RGB")
        rgb.thumbnail((1536,1536))
        return rgb


@lru_cache(maxsize=64)
def thumbnail(path, stamp):
    return surface_texture(path,stamp).resize((260,260))

from tkinter import ttk
import numpy as np
from PIL import Image, ImageTk, ImageDraw, ImageFilter


def local(root, path):
    file = (root / path).resolve()
    if not file.is_relative_to(root.resolve()) or file.stat().st_size > 256*1024**2:
        raise ValueError("檔案超出預覽範圍")
    return file


def diffuse_path(root, mesh, file):
    from pathlib import Path
    folder=Path(mesh)
    if folder.name==mesh and mesh not in (".",".."):
        path=folder/"Textures"/file
        if (root/path).is_file():
            return local(root,path)
    return local(root,"Textures/"+file)


def buffer(root, data, key, formats, dtype, width):
    b = data["buffers"][key]
    if b["format"].removeprefix("DXGI_FORMAT_") not in formats:
        raise ValueError("不支援的格式 " + b["format"])
    a = np.fromfile(local(root, b["file"]), dtype)
    if key == "index":
        return a
    stride, rem = divmod(b["stride"], a.itemsize)
    if rem or stride < width:
        raise ValueError("資料間距錯誤")
    return a.reshape(-1, stride)[:, :width].astype("f4")


def sample(image, uv):
    if not np.isfinite(uv).all() or uv.min() < -.001 or uv.max() > 1.001:
        raise ValueError("UV 超出單張範圍，請人工確認")
    mask = Image.new("L", image.size)
    draw = ImageDraw.Draw(mask)
    for tri in (uv * (image.width-1)).astype(int).reshape(-1, 6).tolist():
        draw.polygon(tri, fill=255)
    pixels = np.asarray(image)[np.asarray(mask)>0].astype(int)
    r,g,b = pixels.T
    ratio = ((r>95)&(g>45)&(b>30)&(r>g+7)&(g>=b-6)&(r>b+13)&(r-b<125)).mean()
    return mask, len(r), float(ratio)


def analyse(image, uv):
    mask, count, ratio = sample(image, uv)
    hint = "取樣不足" if count<100 else "疑似皮膚，請核對模型" if ratio>.82 else "混合材質，請核對" if ratio>.2 else "膚色較少"
    rim = np.asarray(mask.filter(ImageFilter.MaxFilter(5))) > np.asarray(mask)
    result = Image.composite(image, image.point(lambda x:x*.45), mask)
    result.paste("#ffc578", (0,0,*image.size), Image.fromarray(rim))
    return result, f"膚色相近像素 {ratio:.0%}　{hint}"


class Studio:
    def __init__(self, parent, app):
        self.app = app
        self.angle = self.zoom = 1
        self.points = None
        self.mesh = None
        side = ttk.Frame(parent, padding=(12,0,0,0))
        side.pack(side="right",fill="y")
        self.name = tk.StringVar(value="選一個部件查看材質")
        ttk.Label(side,textvariable=self.name,font=("Microsoft JhengHei UI",11,"bold"),width=30).pack(anchor="w")
        self.combo = ttk.Combobox(side,state="readonly",width=32)
        self.combo.pack(fill="x",pady=7)
        self.combo.bind("<<ComboboxSelected>>",self.texture)
        self.tile = tk.Canvas(side,width=260,height=260,bg="#192c3b",highlightthickness=0)
        self.tile.bind("<Configure>",self.resize_tile)
        self.image=None
        self.flip = tk.BooleanVar()
        ttk.Checkbutton(side,text="翻轉 UV 的 V 軸",variable=self.flip,command=self.texture).pack(anchor="w")
        self.note = tk.StringVar()
        ttk.Label(side,textvariable=self.note,wraplength=260,foreground="#82dfdd").pack(anchor="w")
        self.tile.pack(fill="x",pady=12)
        self.mode=tk.StringVar(value="貼圖")
        self.solo=tk.BooleanVar()
        self.renderer=None
        self.albedo=None
        panel=ttk.Frame(parent)
        panel.pack(side="right",fill="both",expand=True,padx=(10,0))
        tools=ttk.Frame(panel)
        tools.pack(fill="x",pady=(0,6))
        for label in ("貼圖","實體","點雲"):
            ttk.Radiobutton(tools,text=label,value=label,variable=self.mode,command=self.reset).pack(side="left")
        ttk.Checkbutton(tools,text="只看選取",variable=self.solo,command=self.reset).pack(side="right")
        self.view = tk.Canvas(panel,width=285,height=180,bg="#153348",highlightthickness=0)
        self.view.pack(fill="both",expand=True)
        self.view.bind("<Configure>",self.draw)
        self.view.bind("<Button-1>",lambda e:setattr(self,"last",e.x))
        self.view.bind("<B1-Motion>",self.rotate)
        self.view.bind("<MouseWheel>",self.scale)
        self.view.bind("<Double-1>",self.reset)
        app.tree.bind("<<TreeviewSelect>>",self.select)

    def reset(self,*_):
        self.angle,self.zoom=0,1
        self.draw()

    def rotate(self,e):
        self.angle += (e.x-self.last)*.012
        self.last=e.x
        self.draw()

    def scale(self,e):
        self.zoom=min(8,max(.5,self.zoom*1.2**(e.delta/120)))
        self.draw()

    def draw(self,*_):
        c=self.view
        c.delete("all")
        w,h=c.winfo_width(),c.winfo_height()
        if w<10 or h<50:
            return
        if self.points is not None:
            p=self.points
            if self.mode.get()!="點雲":
                try:
                    if self.renderer is None:
                        from mesh_view import Renderer
                        self.renderer=Renderer()
                    self.renderer.load(self.mesh,p,self.index,self.uv)
                    surface=self.renderer.render(w,h-30,self.angle,self.zoom,
                        p[self.ids] if self.solo.get() else None,self.runs,
                        self.albedo if self.mode.get()=="貼圖" else None,self.flip.get(),self.app.gloss.preview(self.name.get()))
                    self.photo=ImageTk.PhotoImage(surface)
                    c.create_image(0,0,image=self.photo,anchor="nw")
                    c.create_text(w/2,h-15,text="拖曳旋轉　滾輪縮放　雙擊重設",fill="white")
                    return
                except Exception as exc:
                    self.mode.set("點雲")
                    self.app.status.set(f"實體預覽失敗，改用點雲。{exc}")
            if self.solo.get():
                part=p[self.ids]
                p=(p-(part.max(0)+part.min(0))/2)/max(np.ptp(part,axis=0).max(),.001)
            size=min(w,h-40)*.88*self.zoom
            x=(w/2+size*(p[:,0]*np.cos(self.angle)+p[:,1]*np.sin(self.angle))).astype(int)
            y=(h/2-12-size*p[:,2]).astype(int)
            img=np.full((h,w,3),[21,51,72],dtype="uint8")
            for ids,color in ((self.ids if self.solo.get() else np.arange(len(x)),[109,143,163]),(self.ids,[112,238,226])):
                i=ids[(x[ids]>=0)&(x[ids]<w-1)&(y[ids]>=0)&(y[ids]<h-1)]
                img[y[i],x[i]]=color
                img[y[i]+1,x[i]]=color
                img[y[i],x[i]+1]=color
            self.photo=ImageTk.PhotoImage(Image.fromarray(img))
            c.create_image(0,0,image=self.photo,anchor="nw")
            c.create_text(w/2,h-17,text="拖曳旋轉　滾輪縮放　雙擊重設",fill="white")
        else:
            c.create_text(w/2,h/2,text="選取單一部件以查看 3D 模型",fill="#abdfec")

    def select(self,*_):
        a=self.app
        self.points=None
        self.image=None
        self.tile.delete("all")
        self.combo.set("")
        self.combo["values"]=()
        self.note.set("")
        self.name.set("請選取單一部件")
        self.draw()
        if len(a.tree.selection())!=1:
            return
        i=int(a.tree.selection()[0])
        name=list(a.parts)[i]
        self.name.set(name)
        try:
            meshes=tomllib.loads(a.raw[1].decode("utf-8-sig"))["mesh"]
            key,run=[(k,r) for k,m in meshes.items() for comp in m["component"].values()
                     for r in comp.get("runs",[])][i]
            m=meshes[key]
            if self.mesh!=(a.source,key,id(a.raw)):
                pos=buffer(a.source,m,"position",["R32G32B32_FLOAT"],"<f4",3)
                idx=buffer(a.source,m,"index",["R32_UINT"],"<u4",1)
                if not np.isfinite(pos).all() or not np.ptp(pos,axis=0).max():
                    raise ValueError("座標無效")
                self.pos=(pos-(pos.min(0)+pos.max(0))/2)/np.ptp(pos,axis=0).max()
                self.index=idx
                try:
                    self.uv=buffer(a.source,m,"texcoord",["R16G16_FLOAT"],"<f2",2)
                    if len(self.uv)!=len(pos) or not np.isfinite(self.uv).all():
                        raise ValueError()
                except (KeyError,OSError,ValueError):
                    self.uv=np.zeros((len(pos),2),dtype="f4")
                if self.renderer is not None:
                    self.renderer.key=None
                self.mesh=(a.source,key,id(a.raw))
                self.angle,self.zoom=0,1
            start,count=run["at"]
            if start<0 or count<=0 or count%3 or start+count>len(self.index):
                raise ValueError("索引範圍無效")
            self.indices=self.index[start:start+count]
            if self.indices.max()>=len(self.pos):
                raise ValueError("頂點不存在")
            self.ids=np.unique(self.indices)
            self.albedo=None
            self.groups=[]
            part_data=list(a.parts.values())
            for j,(mk,r) in enumerate((mk,r) for mk,mm in meshes.items()
                    for comp in mm["component"].values() for r in comp.get("runs",[])):
                if mk==key:
                    first,total=r["at"]
                    if first>=0 and total>0 and total%3==0 and first+total<=len(self.index):
                        self.groups.append((first,total,j==i,part_data[j]["diffuse"]))
            self.groups.sort(key=lambda row:row[2])
            self.runs=[(f,n,sel,False) for f,n,sel,_ in self.groups]
            self.points=self.pos
            self.data=m
            files=a.parts[name]["diffuse"]
            if not files:
                self.note.set("選取部件未綁定底色貼圖，以青色顯示")
                for _,_,_,other in self.groups:
                    if other:
                        try:
                            src=diffuse_path(a.source,key,other[0])
                            self.albedo=surface_texture(src,src.stat().st_mtime_ns)
                            self.runs=[(f,n,sel,other[0] in fs) for f,n,sel,fs in self.groups]
                            break
                        except (OSError,ValueError,NotImplementedError):
                            continue
                self.draw()
                return
            self.combo["values"]=files
            self.combo.current(0)
            self.texture()
        except Exception as exc:
            self.note.set(f"無法預覽　{exc}")

    def texture(self,*_):
        self.image=None
        self.tile.delete("all")
        if not self.combo.get():
            return
        root=self.app.source
        try:
            self.albedo=None
            path=diffuse_path(root,self.mesh[1],self.combo.get())
            image=thumbnail(path,path.stat().st_mtime_ns)
            try:
                uv=buffer(root,self.data,"texcoord",["R16G16_FLOAT"],"<f2",2)[self.indices]
                if self.flip.get():
                    uv[:,1]=1-uv[:,1]
                self.albedo=surface_texture(path,path.stat().st_mtime_ns)
                self.runs=[(f,n,sel,self.combo.get() in files) for f,n,sel,files in self.groups]
                image,note=analyse(image,uv)
                self.note.set(note)
            except Exception as exc:
                self.note.set(f"僅顯示貼圖　{exc}")
            self.image=image
            self.resize_tile()
        except Exception as exc:
            self.note.set(f"DDS 無法讀取　{exc}")

        self.draw()

    def resize_tile(self,*_):
        if self.image is not None:
            w,h=self.tile.winfo_width(),self.tile.winfo_height()
            size=min(w,h,260)
            self.thumb=ImageTk.PhotoImage(self.image.resize((size,size)))
            self.tile.delete("all")
            self.tile.create_image(w//2,h//2,image=self.thumb)

def infer_bodies(root, export, parts):
    """只補判匿名全身網格，保留已排除及混合標記。"""
    import re
    items = iter(parts.items())
    for mesh_name,mesh in export["mesh"].items():
        rows = [(next(items), run) for comp in mesh["component"].values()
                for run in comp.get("runs", [])]
        if not any(data["kind"]=="review" and data["diffuse"] for (_,data),_ in rows):
            continue
        try:
            pos = buffer(root,mesh,"position",["R32G32B32_FLOAT"],"<f4",3)
            uv = buffer(root,mesh,"texcoord",["R16G16_FLOAT"],"<f2",2)
            idx = buffer(root,mesh,"index",["R32_UINT"],"<u4",1)
            span = np.ptp(pos,axis=0)
            if not np.isfinite(pos).all() or span[2] <= max(span[:2]):
                continue
        except (ValueError, KeyError, OSError, TypeError, IndexError):
            continue
        for (name,data),run in rows:
            if data["kind"]!="review" or data["layer"] or not data["diffuse"]:
                continue
            if not re.fullmatch(r"(?:part[ ._-]*)?\d+[a-z]?(?:[._ -](?:small|large|\d+))*",run["piece"],re.I):
                continue
            try:
                start,n = run["at"]
                if start<0 or n<6000 or n%3 or start+n>len(idx):
                    continue
                ids = idx[start:start+n]
                size = np.ptp(pos[ids],axis=0)
                if size[2]<.82*span[2] or size[0]<.72*span[0] or size[0]<.32*size[2]:
                    continue
                scores=[]
                for file in data["diffuse"]:
                    path=diffuse_path(root,mesh_name,file)
                    _,count,ratio=sample(thumbnail(path,path.stat().st_mtime_ns),uv[ids])
                    if count<1500:
                        break
                    scores.append(ratio)
                if len(scores)==len(data["diffuse"]) and min(scores)>=.25:
                    data.update(kind="body", evidence="全身網格＋底色取樣",
                                skin_percent=round(min(scores)*100,1))
            except (ValueError, KeyError, OSError, TypeError, IndexError, NotImplementedError, Image.DecompressionBombError):
                continue

def infer_faces(root, export, parts):
    """以表情網格作為參照，只傳遞到位置和拓撲相符的匿名部件。"""
    items = iter(parts.values())
    candidates = []
    for mesh in export["mesh"].values():
        rows = [(next(items), run) for comp in mesh["component"].values()
                for run in comp.get("runs", [])]
        if not rows:
            continue
        keys = str(mesh.get("shapekeys", {}).get("names", [])).lower()
        facial = "pupil" in keys and any(k in keys for k in ("stare","blink","mouth","brow"))
        try:
            pos = buffer(root,mesh,"position",["R32G32B32_FLOAT"],"<f4",3)
            idx = buffer(root,mesh,"index",["R32_UINT"],"<u4",1)
        except (ValueError, KeyError, OSError, TypeError, IndexError):
            continue
        for data,run in rows:
            if data["kind"] != "review" or data["layer"] or not run["piece"].lower().startswith(("part ","icedewface")):
                continue
            try:
                start,n = run["at"]
                if start<0 or n<3000 or n%3 or start+n>len(idx):
                    continue
                xyz=pos[idx[start:start+n]]
                w,d,h=np.ptp(xyz,axis=0)
                mid=(xyz.min(0)+xyz.max(0))/2
                if not (h>0 and (len(rows)==1 or h<.30*max(np.ptp(pos[:,2]),pos[:,2].max())) and .75*h<w<1.3*h and .28*h<d<.95*h and abs(mid[0])<.12*w):
                    continue
                if pos[:,2].max()-xyz[:,2].max() > 1.5*h:
                    continue
                signature=np.percentile(xyz,[0,25,50,75,100],axis=0)
                candidates.append((data,n,signature,h,facial and ([start,n] in mesh["shapekeys"].get("moves",[]) or (start==0 and not mesh["shapekeys"].get("moves")))))
            except (ValueError,KeyError,TypeError,IndexError):
                continue
    for data,n,sig,h,anchor in candidates:
        if any(ref and count==n and np.max(np.abs(sig-other))<.05*h
               for _,count,other,_,ref in candidates):
            data.update(kind="face", evidence="瞳孔表情與頭部網格比對")

def audit(root, export, parts):
    """不確定的部件不參與生成。略過仍可人工改判。"""
    import re
    items=iter(parts.values())
    for key,mesh in export["mesh"].items():
        rows=[(next(items),run) for c in mesh["component"].values() for run in c.get("runs",[])]
        if not rows:
            continue
        try:
            pos=buffer(root,mesh,"position",["R32G32B32_FLOAT"],"<f4",3)
            idx=buffer(root,mesh,"index",["R32_UINT"],"<u4",1)
            height=float(np.ptp(pos[:,2]))
            if height<=0 or not np.isfinite(pos).all():
                continue
        except (ValueError,KeyError,OSError,IndexError,TypeError):
            continue
        uv=None
        for data,run in rows:
            kind=data["kind"]
            if kind=="exclude" or data["layer"] or data.get("evidence"):
                continue
            name=run["piece"].lower()
            if re.search("mix|merged|混合|合併|合并",name):
                continue
            try:
                start,n=run["at"]
                if start<0 or n<=0 or n%3 or start+n>len(idx):
                    continue
                ids=idx[start:start+n]
                xyz=pos[ids]
                w,d,h=np.ptp(xyz,axis=0)
                if n<1500 and kind=="review" and max(w,d,h)<height*.23:
                    data.update(kind="skip",evidence="小型附件")
                    continue
                if not data["diffuse"]:
                    data["evidence"]="無底色貼圖"
                    continue
                if uv is None:
                    uv=buffer(root,mesh,"texcoord",["R16G16_FLOAT"],"<f2",2)
                scores=[]
                for file in data["diffuse"]:
                    path=diffuse_path(root,key,file)
                    _,count,ratio=sample(thumbnail(path,path.stat().st_mtime_ns),uv[ids])
                    if count<180:
                        break
                    scores.append(ratio)
                if len(scores)!=len(data["diffuse"]):
                    data["evidence"]="取樣不足"
                    continue
                lo,hi=min(scores),max(scores)
                data["skin_percent"]=round(lo*100,1)
                if kind=="body" and hi<.20:
                    data.update(kind="review",evidence="名稱與底色衝突")
                elif kind=="review" and hi<.08:
                    data.update(kind="skip",evidence="膚色占比低")
                elif kind=="review" and name.endswith(" body") and n>=9000 and h>.55*height and lo>=.65 and xyz[:,0].min()<0<xyz[:,0].max():
                    data.update(kind="body",evidence="身體名稱、範圍與底色")
                elif kind=="review" and name in ("upper","lower") and h>.42*height and n>9000 and lo>=.30 and xyz[:,0].min()<0<xyz[:,0].max():
                    data.update(kind="body",evidence="軀幹範圍與底色")
                elif kind=="review" and lo>.82 and n>9000 and h>.35*height and w>.14*height and re.fullmatch(r"part [0-9.]+",name):
                    data.update(kind="body",evidence="大範圍膚色")
                elif kind=="review":
                    data["evidence"]="混合或不明材質"
            except (ValueError,KeyError,OSError,TypeError,IndexError,NotImplementedError,Image.DecompressionBombError):
                data["evidence"]="缺少可用取樣"

def fallback_bodies(root, export, parts, mixed=False):
    """僅在完全沒有身體時，從大範圍對稱網格補判。"""
    import re
    if any(v["kind"] == "body" for v in parts.values()):
        return
    items = iter(parts.values())
    for mesh in export["mesh"].values():
        rows = [(next(items), run) for c in mesh["component"].values() for run in c.get("runs", [])]
        if not rows:
            continue
        try:
            pos = buffer(root, mesh, "position", ["R32G32B32_FLOAT"], "<f4", 3)
            idx = buffer(root, mesh, "index", ["R32_UINT"], "<u4", 1)
            height = float(np.ptp(pos[:,2]))
            if not np.isfinite(pos).all() or height <= 0:
                continue
        except (ValueError, KeyError, OSError, TypeError, IndexError):
            continue
        for data, run in rows:
            if data["kind"] != "review" or data["layer"]:
                continue
            name = run["piece"].lower()
            named = re.fullmatch(r"(?:[0-9 ]*)?(?:素[体體](?:-体型修正|\.裸腿|\.曲线|\.手|\.腿)?|大胸 素体\.(?:曲线|手|腿)|临时身体-改脚(?:-手)?|_body_barelegs|zbody|body naked|手臂)[.0-9]*",name)
            if not named and not re.fullmatch(r"part [0-9.]+|[0-9]*@[0-9]+|nd|[0-9]+_j \(lbare, leg==1\)",name):
                continue
            start,n = run.get("at", (0,0))
            if start<0 or n<24000 or n%3 or start+n>len(idx):
                continue
            ids = idx[start:start+n]
            if ids.max() >= len(pos):
                continue
            xyz = pos[ids]
            w,d,h = np.ptp(xyz,axis=0)/height
            x = abs(float(xyz[:,0].max()+xyz[:,0].min()))/height
            floor = (xyz[:,2].min()-pos[:,2].min())/height
            skin = data.get("skin_percent")
            if x>.09 or d>.30 or not .13<w<.55:
                continue
            full = h>=.75 and .34<w<.53 and floor<.16 and n>=60000
            strong = skin is not None and skin>=85
            if named and (h>.55 or w>.35) and (skin is None or strong):
                reason = "身體別名與網格範圍"
            elif full and (strong or (skin is not None and skin>=60 and "@" in name)):
                reason = "全身比例與膚色取樣"
            elif strong and ((h>.55 and floor<.1) or (w>.38 and h>.27 and floor>.35)):
                reason = "分段網格與高膚色占比"
            elif mixed and (skin is None or skin>=20 or named) and (full or (n>=40000 and floor<.08 and h>.6 and w>.18)
                            or (n>=65000 and w>.39 and .32<h<.6 and floor>.3)):
                reason = "延伸判斷：混合或缺圖網格，僅使用原生皮膚遮罩"
            else:
                continue
            data.update(kind="body",evidence=reason)


def match_body_sizes(root, doc, export, parts):
    """依 Body 選項與完整三角形 UV 核對尺寸，不依列表順序猜測。"""
    import re
    body = doc.get("option", {}).get("body", {})
    groups = [set(v["show"]) for v in body.values()
              if isinstance(v, dict) and isinstance(v.get("show"), list)]
    if len(groups) < 2:
        return
    for mesh in export["mesh"].values():
        for comp in mesh["component"].values():
            runs = {run["piece"]:run for run in comp.get("runs", [])}
            for name,run in runs.items():
                if not re.search(r"\(body\d*,\s*cloth==[0-9|]+,\s*body swap\)$",name,re.I):
                    continue
                target = parts.get(name)
                if not target or target["kind"]!="review" or target["layer"]:
                    continue
                own = [g for g in groups if name in g]
                if len(own)!=1:
                    continue
                try:
                    idx = buffer(root,mesh,"index",["R32_UINT"],"<u4",1)
                    uv = buffer(root,mesh,"texcoord",["R16G16_FLOAT"],"<f2",2)
                    start,count = run["at"]
                    if count<9000 or count%3 or start<0 or start+count>len(idx):
                        continue
                    ref = uv[idx[start:start+count]]
                    if not np.isfinite(ref).all() or np.ptp(ref,axis=0).min()<.01:
                        continue
                    matches=[]
                    for other,alt in runs.items():
                        data=parts.get(other)
                        if not data or data["kind"] not in ("review","body") or data["layer"]:
                            continue
                        if other in own[0] or not any(other in g for g in groups):
                            continue
                        if data.get("skin_percent",0)<90 or data["diffuse"]!=target["diffuse"]:
                            continue
                        i,n=alt["at"]
                        if i>=0 and n==count and np.array_equal(ref,uv[idx[i:i+n]]):
                            matches.append(data)
                    if len(matches)==1:
                        for data in (target,matches[0]):
                            data.update(kind="body",evidence="Body 尺寸配對、UV 與膚色相符")
                except (OSError,KeyError,IndexError,ValueError,TypeError):
                    continue
