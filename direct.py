"""單一模組直接套用與可復原的檔案替換。"""
import re
import hashlib
import json
import tomllib
from pathlib import Path
from uuid import uuid4

from auto_adapt import prepare, MATCAP
from isolated import BASE, MAIN, DDS

STORE = BASE.parent / "IceDew-Direct"
EXPORT = ".overtone/export.toml"
NAMES = (DDS, EXPORT, MAIN)


def sha(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def checked(root):
    root = Path(root).absolute()
    if root.resolve()!=root or STORE.resolve()!=STORE.absolute() or STORE.is_relative_to(root):
        raise ValueError("請選擇一般模組目錄，不能使用連結或備份根目錄")
    for name in (*NAMES,".overtone"):
        p=root/name
        if p.is_symlink() or p.is_junction() or p.resolve()!=p:
            raise ValueError("目標包含連結，已停止")
    return root, STORE/sha(str(root).casefold().encode())


def read(path):
    return path.read_bytes() if path.exists() else None


def replace(path,data,expected):
    tmp=path.with_name(uuid4().hex+".tmp")
    try:
        if data is not None:
            with tmp.open("xb") as stream:
                stream.write(data)
        if sha(read(path))!=expected:
            raise ValueError(f"{path.name} 已變動，停止覆寫")
        if data is None:
            path.unlink()
        elif expected is None:
            tmp.rename(path)
        else:
            tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def declare_pieces(data, report):
    doc=tomllib.loads(data.decode("utf-8-sig"))
    for name,part in report["parts"].items():
        if part["kind"] in ("body","face") and name not in doc.get("part",{}) and name not in doc.get("piece",{}):
            data+=f"\n[piece.{json.dumps(name,ensure_ascii=False)}]\n".encode()
    return data


def compatible_rewrite(job, key, installed_hash, data):
    if key == DDS or not data:
        return False
    try:
        filename = "description.candidate.toml" if key == MAIN else "export.candidate.toml"
        expected = (job/filename).read_bytes()
        candidate = expected
        if key == MAIN and sha(expected) != installed_hash:
            expected = declare_pieces(expected, json.loads((job/"report.json").read_bytes()))
        if sha(expected) != installed_hash:
            return False
        original, current = [tomllib.loads(buf.decode("utf-8-sig")) for buf in (expected,data)]
        if key == MAIN:
            if candidate != expected:
                existing = tomllib.loads(candidate.decode("utf-8-sig")).get("piece",{})
                for name in original["piece"].keys() - existing.keys():
                    if name not in current.get("piece",{}) and original["piece"][name] == {}:
                        del original["piece"][name]
                if not original["piece"] and "piece" not in current:
                    del original["piece"]
            for section, names in (("option", ("IceDewAuto","IceDewFace","IceDewStyle")),
                                   ("slider", ("IceDewStrength","IceDewFaceStrength"))):
                for name in names:
                    a = original.get(section,{}).get(name)
                    b = current.get(section,{}).get(name)
                    if isinstance(a,dict) and isinstance(b,dict):
                        a.pop("default",None)
                        b.pop("default",None)
        return json.dumps(original,sort_keys=True)==json.dumps(current,sort_keys=True)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return False



def reimported(root):
    """只認定原始設定逐位元相同、僅頂層匯入 ID 更新的乾淨副本。"""
    root,folder=checked(root)
    marker=folder/"active.json"
    if not marker.is_file() or (root/DDS).exists():
        return None
    state=json.loads(marker.read_bytes())
    if Path(state["source"])!=root or not uuid_valid(state["id"]):
        return None
    job=folder/state["id"]
    original=(job/MAIN).read_bytes()
    export=(job/"export.toml").read_bytes()
    if (state["before"]!={MAIN:sha(original),EXPORT:sha(export),DDS:None}
            or read(root/EXPORT)!=export):
        return None
    current=(root/MAIN).read_bytes()
    if current==original:
        return job
    old=tomllib.loads(original.decode("utf-8-sig")).get("id")
    new=tomllib.loads(current.decode("utf-8-sig")).get("id")
    if (not isinstance(old,str) or not isinstance(new,str) or old==new
            or not all(re.fullmatch("[0-9a-f]{20}",v) for v in (old,new))
            or original.count(old.encode())!=1 or original.replace(old.encode(),new.encode())!=current):
        return None
    return job


def active_install(root):
    return (checked(root)[1]/"active.json").is_file() and reimported(root) is None


def recovery(root):
    root,folder=checked(root)
    marker=folder/"active.json"
    if not marker.is_file():
        raise ValueError("此模組沒有由直接套用建立的備份")
    state=json.loads(marker.read_text(encoding="utf8"))
    if Path(state["source"])!=root or not uuid_valid(state["id"]):
        raise ValueError("備份來源不符")
    job=folder/state["id"]
    before={DDS:None,MAIN:(job/MAIN).read_bytes(),EXPORT:(job/"export.toml").read_bytes()}
    data={k:read(root/k) for k in NAMES}
    current={k:sha(data[k]) for k in NAMES}
    for k in NAMES:
        if sha(before[k])!=state["before"][k]:
            raise ValueError(f"{k} 備份驗證失敗，保留現況")
        if (current[k] not in (state["before"][k],state["after"][k])
                and not compatible_rewrite(job,k,state["after"][k],data[k])):
            raise ValueError(f"{k} 或備份已變動，保留現況")
    return root,marker,job,state,before,current


def undo(root):
    root,marker,job,state,before,current=recovery(root)
    for k in (MAIN,EXPORT):
        if current[k] not in (state["before"][k],state["after"][k]):
            snapshot=job/("before-undo-"+current[k]+"-"+Path(k).name)
            if not snapshot.exists():
                with snapshot.open("xb") as stream:
                    stream.write((root/k).read_bytes())
            if sha(read(snapshot))!=current[k]:
                raise ValueError("還原前快照驗證失敗")
    for k in reversed(NAMES):
        if current[k]!=state["before"][k]:
            replace(root/k,before[k],current[k])
    if any(sha(read(root/k))!=state["before"][k] for k in NAMES):
        raise ValueError("還原驗證失敗，備份已保留")
    marker.rename(job/"restored.json")
    return job


def uuid_valid(value):
    return len(value)==32 and all(c in "0123456789abcdef" for c in value)


def install(root,tex,*,expected,**options):
    root,folder=checked(root)
    marker=folder/"active.json"
    stale=reimported(root)
    if marker.exists() and not stale:
        raise ValueError("已套用，請使用更新油光")
    job=folder/uuid4().hex
    options.setdefault("edits", remembered(root,expected))
    report=prepare(root,job,tex,expected=expected,**options)
    if report["issues"]:
        raise ValueError("、".join(report["issues"]))
    before={DDS:None,MAIN:expected[0],EXPORT:expected[1]}
    after={DDS:(job/DDS).read_bytes(),MAIN:(job/"description.candidate.toml").read_bytes(),
           EXPORT:(job/"export.candidate.toml").read_bytes()}
    if sha(after[DDS])!=MATCAP:
        raise ValueError("光澤貼圖驗證失敗")
    # 未宣告的網格名稱會使原生 finish 被忽略。
    after[MAIN]=declare_pieces(after[MAIN],report)
    tomllib.loads(after[MAIN].decode("utf-8-sig"))
    for k in NAMES:
        if read(root/k)!=before[k]:
            raise ValueError(f"{k} 已變動，請重選模組")
        if before[k] is not None:
            p=job/Path(k).name
            p.write_bytes(before[k])
            if p.read_bytes()!=before[k]:
                raise ValueError("備份驗證失敗")
    state=dict(source=str(root),id=job.name,before={k:sha(before[k]) for k in NAMES},
               after={k:sha(after[k]) for k in NAMES})
    if stale:
        if reimported(root)!=stale or [read(root/k) for k in (MAIN,EXPORT)]!=expected:
            raise ValueError("重新匯入的模組已變動")
        remember(root,expected,options.get("edits") or {})
        marker.rename(stale/"reimported.json")
    with marker.open("x",encoding="utf8") as stream:
        json.dump(state,stream,ensure_ascii=False)
    try:
        for k in NAMES:
            replace(root/k,after[k],state["before"][k])
        if any(read(root/k)!=after[k] for k in NAMES):
            raise ValueError("套用核對失敗")
    except Exception:
        undo(root)
        raise
    return job

def import_backup(root, original, expected, installed):
    """登錄已驗證的舊備份，不寫入模組。"""
    root,folder=checked(root)
    if (folder/"active.json").exists():
        raise ValueError("已有備份紀錄")
    before={DDS:None, MAIN:(original/MAIN).read_bytes(), EXPORT:(original/EXPORT).read_bytes()}
    if {k:sha(v) for k,v in before.items()}!=expected or installed[DDS]!=MATCAP:
        raise ValueError("原件驗證失敗")
    if {k:sha(read(root/k)) for k in NAMES}!=installed:
        raise ValueError("目前版本不符")
    job=folder/uuid4().hex
    job.mkdir(parents=True)
    for k in (MAIN,EXPORT):
        p=job/Path(k).name
        p.write_bytes(before[k])
        if sha(read(p))!=expected[k]:
            raise ValueError("備份複製失敗")
    state=dict(source=str(root),id=job.name,before=expected,after=installed)
    with (folder/"active.json").open("x",encoding="utf8") as stream:
        json.dump(state,stream,ensure_ascii=False)
    return recovery(root)[2]


def memory_path(root, raw):
    root,folder=checked(root)
    if active_install(root):
        before=recovery(root)[4]
        raw=[before[MAIN],before[EXPORT]]
    key=sha("".join(sha(b) for b in raw).encode())
    return folder/("labels-"+key+".json")


def remembered(root, raw):
    path=memory_path(root,raw)
    if not path.exists():
        stale=reimported(root)
        if stale:
            prior=memory_path(root,[(stale/MAIN).read_bytes(),(stale/"export.toml").read_bytes()])
            if prior.exists():
                path=prior
    if not path.exists():
        if active_install(root):
            report=recovery(root)[2]/"report.json"
            if report.exists():
                rows=json.loads(report.read_bytes())["parts"]
                return {k:v["kind"] for k,v in rows.items() if "original" in v}
        return {}
    labels=json.loads(path.read_bytes())
    if not isinstance(labels,dict) or any(v not in ("body","face","exclude","review") for v in labels.values()):
        raise ValueError("分類記憶內容無效")
    return labels


def remember(root,raw,edits):
    if [read(root/k) for k in (MAIN,EXPORT)]!=raw:
        raise ValueError("模組已變動，請重新載入")
    path=memory_path(root,raw)
    path.parent.mkdir(parents=True,exist_ok=True)
    replace(path,json.dumps(edits,ensure_ascii=False).encode(),sha(read(path)))


def update(root,tex,*,expected,edits=None,**options):
    root,marker,previous,state,before,current=recovery(root)
    old_marker=marker.read_bytes()
    if json.loads(old_marker)!=state or current[DDS]!=MATCAP:
        raise ValueError("備份紀錄或貼圖不符，請先還原")
    old={k:read(root/k) for k in NAMES}
    if [old[MAIN],old[EXPORT]]!=expected or any(sha(old[k])!=current[k] for k in NAMES):
        raise ValueError("來源已變動，請重新分析")
    original=[before[MAIN],before[EXPORT]]
    if edits is None:
        edits=remembered(root,expected)
    last=previous/"report.json"
    if last.exists():
        prior=json.loads(last.read_bytes())
        if prior.get("mixed") or any(v.get("evidence","").startswith("延伸判斷") for v in prior["parts"].values()):
            options["mixed"]=True
    job=marker.parent/uuid4().hex
    report=prepare(root,job,tex,original=original,expected=original,edits=edits,**options)
    if report["issues"]:
        raise ValueError("、".join(report["issues"]))
    after={MAIN:declare_pieces((job/"description.candidate.toml").read_bytes(),report),
           EXPORT:(job/"export.candidate.toml").read_bytes(),DDS:old[DDS]}
    for k in (MAIN,EXPORT):
        tomllib.loads(after[k].decode("utf-8-sig"))
        backup=job/Path(k).name
        backup.write_bytes(before[k])
        snapshot=job/("previous-"+Path(k).name)
        snapshot.write_bytes(old[k])
        if backup.read_bytes()!=before[k] or snapshot.read_bytes()!=old[k]:
            raise ValueError("更新備份驗證失敗")
    (job/"previous.json").write_bytes(old_marker)
    new=dict(state,id=job.name,after={k:sha(v) for k,v in after.items()})
    changed=[]
    try:
        for k in (EXPORT,MAIN):
            if old[k]!=after[k]:
                replace(root/k,after[k],current[k])
                changed.append(k)
        if any(read(root/k)!=after[k] for k in NAMES):
            raise ValueError("更新核對失敗")
        replace(marker,json.dumps(new).encode(),sha(old_marker))
    except Exception:
        for k in reversed(changed):
            replace(root/k,old[k],new["after"][k])
        raise
    return job


def status_stamp(root):
    """唯讀監看模組與對應備份索引，不讀取大型材質內容。"""
    folder=STORE/sha(str(root.absolute()).casefold().encode())
    result=[]
    for path in (root,root/MAIN,root/EXPORT,root/DDS,folder/"active.json"):
        try:
            stat=path.stat()
            result.append((stat.st_ino,stat.st_size,stat.st_mtime_ns))
        except FileNotFoundError:
            result.append(None)
    return tuple(result)
