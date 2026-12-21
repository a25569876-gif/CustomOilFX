"""冰露均光離線適配器，僅寫入新建的候選目錄。"""
import argparse
import hashlib
import json
import re
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

MATCAP = "ce132d36f6e9ff6efc6efb259524c31e53fc5df49af41ca1ae8a437883826585"
EXCLUDE = re.compile(
    "cloth|dress|shirt|skirt|pants|short|sleeve|sock|shoe|boot|lace|bra|bikini|"
    "one.?piece|swim|veil|glove|armor|armour|belt|strap|coat|jacket|fabric|suit|"
    "sandals|stocking|hair|eye|pupil|tail|acces|jewel|mask|hat|earring|cape|"
    "tacet mark|mechanicears|耳环|手环|后脑勺|裙|内衣|外套|泳裝|泳装|肚兜|披風|披风|"
    "denim|jeans|hoodie|tights|underwear|lingerie|corset|towel|scarf|leather|"
    "衣|服|裤|褲|裙|纱|紗|袖|鞋|飾|饰|帶|带|髮|发|眼|手套|襪|袜|甲|鏈|链|蕾丝|帽|花瓣|粒子|面罩", re.I)
BODY = re.compile(r"(?:body(?:[ ._-]*no[ ._-]*nipples)?|skin|torso|arms?|legs?)(?:[ ._-]*[0-9]+)?", re.I)
FACE = re.compile(r"(?:native )?face(?:[ ._-]*[0-9]+)?|臉部|脸部|面部", re.I)


def classify(doc, export, face_checks=None):
    # 同名部件必須保留網格和元件編號。
    rows = [(mesh, num, run["piece"])
            for mesh, data in export.get("mesh", {}).items()
            for num, comp in data.get("component", {}).items()
            for run in comp.get("runs", [])]
    if not rows:
        raise ValueError("缺少元件清冊")
    run_meshes = {mesh for mesh, _, _ in rows}
    counts = Counter(name for _, _, name in rows)
    sizes = Counter((mesh, num) for mesh, num, _ in rows)
    hints = defaultdict(set)
    for key, layer in doc.get("layer", {}).items():
        targets = layer.get("on", [])
        label = (key + " " + layer.get("material", "")).lower()
        for target in ([targets] if isinstance(targets, str) else targets):
            if "bodywetskin" in label or "bodyoil" in label:
                hints[target].add("body")
            if "faceradiance" in label:
                hints[target].add("face")
    textures = defaultdict(set)
    excluded = set()
    for label, option in doc.get("option", {}).items():
        for choice in option.values():
            if isinstance(choice, dict):
                if label.lower() in {"mask", "acc", "acchair", "accessories", "clothing", "hair"}:
                    excluded.update(x for x in choice.get("show", []) if not (label.lower()=="clothing" and x.lower()=="body naked"))
                for key, maps in choice.get("wear", {}).items():
                    if isinstance(maps, dict):
                        textures[key].add(maps.get("diffuse", ""))
    for rule in doc.get("rule", []):
        for key, maps in rule.get("wear", {}).items():
            if isinstance(maps, dict):
                textures[key].add(maps.get("diffuse", ""))
    for key, part in doc.get("part", {}).items():
        if "mesh" in part and "replaces" in part:
            ref = f"{part['mesh']} {part['replaces']}"
            textures[ref].add(part.get("diffuse", ""))
            textures[ref].update(textures[key])
    result = {}
    for mesh, num, name in rows:
        target = name if counts[name] == 1 else f"{mesh} {num}/{name}"
        if target in result or not name.strip():
            raise ValueError("部件名稱衝突或空白")
        maps = set(textures[target])
        direct = set(maps)
        maps.update(textures[f"{mesh} {num}"])
        maps.add(doc.get("piece", {}).get(target, {}).get("diffuse", ""))
        if len(export["mesh"]) == 1 or (mesh=="main" and run_meshes=={"main"}):
            maps.update(textures[num])
            maps.add(doc.get("part", {}).get(num, {}).get("diffuse", ""))
        files = [m.replace("\\", "/").split("/")[-1] for m in maps if m]
        votes = set(hints[target])
        if BODY.fullmatch(name) or re.search(r"素[体體](?:[._ ]new)?$", name, re.I):
            votes.add("body")
        if FACE.fullmatch(name):
            votes.add("face")
        for file in files:
            if sizes[mesh, num] > 1 and not any(m.endswith(file) for m in direct):
                continue
            if re.match(r"(face|脸部|臉部)[_. -]", file, re.I):
                votes.add("face")
            if re.match(r"(pifu|skin|bodyskin|皮肤|皮膚)[_. -]", file, re.I):
                votes.add("body")
        labels = [name, mesh, *files]
        # 服裝變數是顯示條件。仍需排除真正的衣物、配件與受保護目標。
        swap = re.fullmatch(r"[\w -]+\(body\d*,\s*cloth==[0-9|]+,\s*body swap\)",name,re.I)
        if swap:
            labels[0] = re.sub(r"cloth==[0-9|]+","",name,flags=re.I)
        if target in excluded or any(EXCLUDE.search(x) for x in labels):
            kind = "exclude"
            # 白髮切換可能連同臉部底色一起替換，只讓表情網格重新驗證。
            if (face_checks is not None and target not in excluded and not hints[target]
                    and re.fullmatch(r"Part [0-9.]+",name,re.I) and not EXCLUDE.search(mesh)
                    and any(re.fullmatch(r"Components-[0-9-]+ t=[0-9a-f]+\.dds",f,re.I) for f in files)
                    and all(not EXCLUDE.search(f) or re.fullmatch(r"WhiteHair_[0-9a-f]+\.dds",f,re.I)
                            for f in files)):
                face_checks.add(target)
        elif len(votes) != 1 or any(re.search("mix|merged|混合|合併|合并", x, re.I) for x in labels):
            kind = "review"
        else:
            kind = next(iter(votes))
        result[target] = dict(kind=kind, layer=sorted(hints[target]), diffuse=sorted(files))
    return result


def fragments(parts, strength=100, sync=False, profile=None):
    if type(strength) is not int or not 0 <= strength <= 200:
        raise ValueError("強度須介於 0 至 200")
    groups = {k: [n for n, r in parts.items() if r["kind"] == k] for k in ("body", "face")}
    if not groups["body"]:
        raise ValueError("缺少可信身體部件")
    config = """[option.IceDewAuto]
choices = ["關閉", "冰露均光"]
default = "關閉"

[slider.IceDewStrength]
range = [0.0, 2.0]
default = 1.0
"""
    config = config.replace("default = 1.0", f"default = {strength / 100}")
    mapping = """[option.IceDewAuto]
variable = "IceDewAuto"
values = { "關閉" = 0, "冰露均光" = 1 }
"""
    if groups["face"]:
        config += '\n[option.IceDewFace]\nchoices = ["關閉", "開啟"]\ndefault = "關閉"\n'
        mapping += '\n[option.IceDewFace]\nvariable = "IceDewFace"\nvalues = { "關閉" = 0, "開啟" = 1 }\n'
    if sync and groups["face"]:
        config = config.rsplit('default = "關閉"', 1)[0] + 'default = "開啟"\n'
    variants = [("", (8, 2, 0, 70))]
    if profile is not None:
        from gloss import variants_for
        variants = variants_for(profile)
        choices = json.dumps(list(variants), ensure_ascii=False)
        default = profile["style"]
        config += f'\n[option.IceDewStyle]\nchoices = {choices}\ndefault = "{default}"\n'
        values = ", ".join(f'"{name}" = {i}' for i,name in enumerate(variants))
        mapping += '\n[option.IceDewStyle]\nvariable = "IceDewStyle"\nvalues = { ' + values + ' }\n'
        if groups["face"]:
            config += '\n[slider.IceDewFaceStrength]\nrange = [0.0, 2.0]\ndefault = ' + str(profile["face_strength"]/100) + '\n'
        variants = list(variants.items())
    for i,(style,(mirror,crisp,darken,fresnel)) in enumerate(variants):
        for kind, targets in groups.items():
            if not targets:
                continue
            cond = "IceDewAuto is 冰露均光"
            if kind == "face":
                cond += " and IceDewFace is 開啟"
            slider = "IceDewStrength"
            suffix = ""
            if style:
                suffix = f"_{i}"
                cond += f" and IceDewStyle is {style}"
                if kind == "face":
                    slider = "IceDewFaceStrength"
            config += f"""
[finish.IceDewAuto_{kind}{suffix}]
like = "oil"
where = "skin"
on = {json.dumps(targets, ensure_ascii=False)}
strength = "{slider}"
when = "{cond}"
shine = "IceDewAuto.dds"
crisp = {crisp/100}
mirror = {mirror/100}
darken = {darken/100}
blend = "screen"
fresnel = {fresnel/100}
"""
    tomllib.loads(config)
    tomllib.loads(mapping)
    return config, mapping


def inspect_mod(root, mixed=False, *, original=None):
    raw = original if original is not None else [(root / n).read_bytes() for n in ("overtone.mod.toml", ".overtone/export.toml")]
    doc, export = [tomllib.loads(data.decode("utf-8-sig")) for data in raw]
    if doc.get("format") not in (91, 92):
        raise ValueError(f"來源 format {doc.get('format')}，支援 91、92")
    face_checks = set()
    parts = classify(doc, export, face_checks)
    if any(m.get("buffers") for m in export["mesh"].values()):
        from studio import infer_bodies, infer_faces, audit
        infer_bodies(root, export, parts)
        for name in face_checks:
            parts[name]["kind"] = "review"
        infer_faces(root, export, parts)
        for name in face_checks:
            if parts[name]["kind"] != "face":
                parts[name]["kind"] = "exclude"
            else:
                parts[name]["evidence"] = "白髮替換貼圖，表情與臉部網格相符"
        audit(root, export, parts)
        from studio import fallback_bodies
        fallback_bodies(root, export, parts, mixed)
        from studio import match_body_sizes
        match_body_sizes(root, doc, export, parts)
    return raw, doc, parts


def compatible_oil(doc):
    finishes=doc.get("finish",{})
    return (not doc.get("layer") and set(finishes)=={"Oil"} and
            doc.get("option",{}).get("Oil")=={} and
            finishes["Oil"].get("like")=="oil" and
            finishes["Oil"].get("where")=="skin" and
            finishes["Oil"].get("when")=="Oil is on")


def description_base(data,doc):
    if not compatible_oil(doc):
        return data
    old=b"when = 'Oil is on'"
    new="when = 'Oil is on and IceDewAuto is 關閉'".encode()
    if data.count(old)!=1:
        raise ValueError("無法唯一定位原版 Oil 條件")
    result=data.replace(old,new)
    parsed=tomllib.loads(result.decode("utf-8-sig"))
    if parsed["finish"]["Oil"]["when"]!="Oil is on and IceDewAuto is 關閉":
        raise ValueError("原版 Oil 條件未更新")
    return result


def prepare(root, out, matcap=None, *, strength=100, sync=False, edits=None, expected=None, profile=None, mixed=False, original=None):
    root, out = root.resolve(), out.resolve()
    if out.is_relative_to(root):
        raise ValueError("輸出須在模組外")
    raw, doc, parts = inspect_mod(root, mixed, original=original)
    if expected is not None and raw != expected:
        raise ValueError("來源已變動，請重新分析")
    for name, kind in (edits or {}).items():
        if kind not in ("body", "face", "exclude", "review") or parts[name]["kind"] == "exclude":
            raise ValueError("禁止覆寫排除部件")
        parts[name]["original"] = parts[name]["kind"]
        parts[name]["kind"] = kind
    issues = []
    if (doc.get("finish") or doc.get("layer")) and not compatible_oil(doc):
        issues.append("已有光澤或圖層，須先核對互斥")
    if any("icedew" in data.decode("utf8").lower() for data in raw):
        issues.append("既有冰露設定")
    if original is None and (root / "IceDewAuto.dds").exists():
        issues.append("貼圖名稱已占用")
    if not any(r["kind"] == "body" for r in parts.values()):
        issues.append("無可信身體部件")
    texture = matcap.read_bytes() if matcap else None
    if texture is None:
        issues.append("未提供均光貼圖")
    elif hashlib.sha256(texture).hexdigest() != MATCAP:
        raise ValueError("均光貼圖 SHA-256 不符")
    report = dict(mixed=mixed, profile=profile, format=doc["format"], status="review" if issues else "candidate", issues=issues, parts=parts,
                  sha256=[hashlib.sha256(data).hexdigest() for data in raw])
    output = {"report.json": json.dumps(report, ensure_ascii=False, indent=2).encode()}
    if any(r["kind"] == "body" for r in parts.values()):
        config, mapping = fragments(parts, strength, sync, profile)
        output["finish.preview.txt"] = config.encode()
    if not issues:
        for data, extra, name in zip((description_base(raw[0],doc),raw[1]), (config, mapping), ("description.candidate.toml", "export.candidate.toml")):
            merged = data + b"\n" + extra.encode()
            tomllib.loads(merged.decode("utf-8-sig"))
            output[name] = merged
        output["IceDewAuto.dds"] = texture
    out.mkdir(parents=True, exist_ok=False)
    for name, data in output.items():
        (out / name).write_bytes(data)
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--matcap", type=Path)
    args = cli.parse_args()
    try:
        report = prepare(args.root, args.out, args.matcap)
    except FileExistsError:
        cli.error("輸出目錄已存在，請指定新的目錄")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        cli.error(str(exc))
    print(report["status"], Counter(r["kind"] for r in report["parts"].values()), report["issues"])
