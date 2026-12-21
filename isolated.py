"""隔離測試副本。只複製受保護的來源資料，選項對照留在模組外。"""
import hashlib
import json
import shutil
import tomllib
from pathlib import Path
from uuid import uuid4

from auto_adapt import compatible_oil, description_base, MATCAP, fragments, inspect_mod

import os
BASE = Path(os.getenv("ICEDEW_HOME") or Path.home()/".icedew")/"IceDew-Tests"
MAIN = "overtone.mod.toml"
DDS = "IceDewAuto.dds"


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(folder):
    if folder.is_symlink() or folder.is_junction() or not folder.is_dir():
        raise ValueError("副本目錄無效")
    files = {}
    for path in folder.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError("不支援連結或接合點")
        if path.is_file():
            files[path.relative_to(folder).as_posix()] = digest(path)
    return files


def verify(source, result):
    raw, doc, parts = inspect_mod(source)
    report = json.loads((result/"report.json").read_text(encoding="utf8"))
    if (report["status"] != "candidate" or report["issues"] or
            report["sha256"] != [hashlib.sha256(b).hexdigest() for b in raw] or
            parts.keys() != report["parts"].keys() or doc.get("layer") or (doc.get("finish") and not compatible_oil(doc))):
        raise ValueError("候選與模組不符，請重新生成")
    for name, data in parts.items():
        kind = report["parts"][name]["kind"]
        if kind not in ("body","face","review","exclude","skip") or (data["kind"]=="exclude" and kind!="exclude"):
            raise ValueError("分類不符")
        data["kind"] = kind
    main = (result/"description.candidate.toml").read_bytes()
    export = (result/"export.candidate.toml").read_bytes()
    config = tomllib.loads(main.decode("utf-8-sig"))
    strength = round(config["slider"]["IceDewStrength"]["default"]*100)
    sync = config["option"].get("IceDewFace",{}).get("default")=="開啟"
    extra, mapping = fragments(parts,strength,sync,report.get("profile"))
    if not 0<=strength<=200 or main!=description_base(raw[0],doc)+b"\n"+extra.encode() or export!=raw[1]+b"\n"+mapping.encode():
        raise ValueError("候選內容已變動")
    if (source/DDS).exists() or digest(result/DDS)!=MATCAP:
        raise ValueError("均光貼圖衝突或驗證失敗")
    return main, export


def location(result):
    if BASE.resolve()!=BASE.absolute():
        raise ValueError("隔離位置含連結")
    return BASE/hashlib.sha256(str(result.resolve()).casefold().encode()).hexdigest()[:20]


def apply_copy(source, result):
    source, result = source.resolve(), result.resolve()
    dest = location(result)
    if dest.is_relative_to(source) or source.is_relative_to(BASE) or dest.is_relative_to(result):
        raise ValueError("來源與隔離區重疊")
    if dest.exists() and (dest.resolve()!=dest or not (dest/"previous").is_dir()):
        raise ValueError("已套用此候選，請按開啟副本查看")
    main, export = verify(source,result)
    original = inventory(source)
    report = json.loads((result/"report.json").read_text(encoding="utf8"))
    if [original[MAIN], original[".overtone/export.toml"]]!=report["sha256"]:
        raise ValueError("來源已變動")
    if dest.exists():
        state=json.loads((dest/"manifest.json").read_text(encoding="utf8"))
        if (state["original"]!=original or state["applied"][MAIN]!=hashlib.sha256(main).hexdigest()
                or (dest/"export.candidate.toml").read_bytes()!=export):
            raise ValueError("來源或候選已變更，請重新生成")
        return swap(dest,"previous","original",original,state["applied"])
    temp = BASE/uuid4().hex
    temp.mkdir(parents=True,exist_ok=False)
    backup, active = temp/"original", temp/"test"
    shutil.copytree(source,backup,symlinks=True)
    if inventory(backup)!=original:
        raise ValueError("備份驗證失敗")
    shutil.copytree(backup,active,symlinks=True)
    (active/MAIN).write_bytes(main)
    shutil.copyfile(result/DDS,active/DDS)
    (temp/"export.candidate.toml").write_bytes(export)
    applied = dict(original)
    applied.update({MAIN:hashlib.sha256(main).hexdigest(),DDS:MATCAP})
    if inventory(active)!=applied:
        raise ValueError("測試副本驗證失敗")
    state=dict(source=str(source),candidate=str(result),original=original,applied=applied)
    (temp/"manifest.json").write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding="utf8")
    temp.rename(dest)
    return dest


def undo_copy(result):
    dest = location(result)
    if dest.resolve()!=dest:
        raise ValueError("副本位置含連結")
    active, backup, archive = dest/"test",dest/"original",dest/"previous"
    if archive.exists():
        raise ValueError("此副本已還原")
    if not (dest/"manifest.json").is_file():
        raise ValueError("此候選尚未建立測試副本")
    state=json.loads((dest/"manifest.json").read_text(encoding="utf8"))
    return swap(dest,"original","previous",state["applied"],state["original"])


def swap(dest, incoming, outgoing, current, expected):
    active, backup, archive = dest/"test",dest/incoming,dest/outgoing
    if archive.exists() or inventory(active)!=current or inventory(backup)!=expected:
        raise ValueError("副本或備份已變動，保留現況")
    active.rename(archive)
    try:
        backup.rename(active)
    except OSError:
        archive.rename(active)
        raise
    return dest
