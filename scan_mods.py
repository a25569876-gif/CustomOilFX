"""批次掃描原生角色庫，逐一產生隔離結果。"""
import argparse
import csv
from pathlib import Path

from auto_adapt import prepare


def scan(root, out, matcap=None, **options):
    root, out = root.resolve(), out.resolve()
    if out.is_relative_to(root):
        raise ValueError("請指定庫外新目錄")
    files = sorted(p for p in root.rglob("overtone.mod.toml")
                   if ".overtone" not in p.relative_to(root).as_posix().lower().split("/"))
    if not files:
        raise ValueError("找不到原生模組")
    out.mkdir(parents=True, exist_ok=False)
    with (out / "summary.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        kinds = ["body", "face", "exclude", "review", "skip"]
        writer.writerow(["模組", "狀態", *kinds, "備註"])
        for i, path in enumerate(files, 1):
            folder = f"{i:03d}-{path.parent.name}"
            try:
                if not path.resolve().is_relative_to(root):
                    raise ValueError("連結指向庫外")
                report = prepare(path.parent, out / folder, matcap, **options)
                counts = [sum(t["kind"] == k for t in report["parts"].values()) for k in kinds]
                writer.writerow([folder, report["status"], *counts, "、".join(report["issues"])])
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                writer.writerow([folder, "blocked", *([""]*len(kinds)), "錯誤 " + str(exc)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--matcap", type=Path)
    args = parser.parse_args()
    scan(args.root, args.out, args.matcap)
    print(args.out / "summary.csv")
