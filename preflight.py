"""Read-only E2 comparison of isolated source, control and candidate descriptions."""
import argparse
import hashlib
import json
import stat
import tomllib
from pathlib import Path

from verify_e2 import R3, validate


def read_verified(path, expected):
    for part in reversed([path, *path.parents]):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Linked path")
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Expected isolated regular file")
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if expected is not None and digest != expected.lower():
        raise ValueError(f"{path.name} digest mismatch")
    return data, digest


def compare(root, original_sha, control_sha):
    root = Path(root).absolute()
    if ".." in root.parts:
        raise ValueError("Parent traversal")
    hashes = {}
    docs = {}
    for name, expected in [("Original-Source.toml", original_sha),
                           ("O.toml", control_sha), ("candidate.toml", None)]:
        raw, hashes[name] = read_verified(root / name, expected)
        docs[name] = tomllib.loads(raw.decode("utf-8-sig"))
    _, hashes["R3.dds"] = read_verified(root / "R3.dds", R3)
    source = docs["Original-Source.toml"]
    control = docs["O.toml"]
    if source.get("format") != 82 or control.get("format") != 82:
        raise ValueError("Check host format against E1")
    if not any(f.get("like") == "oil" for f in source.get("finish", {}).values()):
        raise ValueError("Original Oil missing")
    if control.get("finish") or "OilStudy" in control.get("option", {}):
        raise ValueError("Control contains a finish or conflicting option")
    sexy = source.get("option", {}).get("Sexy")
    if not isinstance(sexy, dict) or control.get("option", {}).get("Sexy") != sexy:
        raise ValueError("Missing or changed Sexy option")
    fragment = Path(__file__).with_name("e2.toml").read_bytes()
    hashes["e2.toml"] = hashlib.sha256(fragment).hexdigest()
    study = tomllib.loads(fragment.decode())
    validate(study)
    control["option"].update(study["option"])
    control["finish"] = study["finish"]
    # TOML booleans and integers compare equal in Python. Preserve their types.
    if json.dumps(control, sort_keys=True) != json.dumps(docs["candidate.toml"], sort_keys=True):
        raise ValueError("Candidate differs from O plus E2 fragment")
    return {"description_comparison": "PASS", "sha256": hashes, "deployable": False,
            "pending": ["Body/* and UV", "dependencies", "MCP", "runtime", "restoration"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("original_sha")
    parser.add_argument("control_sha")
    args = parser.parse_args()
    try:
        print(json.dumps(compare(args.directory, args.original_sha, args.control_sha), indent=2))
    except (ValueError, OSError, AttributeError, TypeError, KeyError) as error:
        parser.exit(2, f"BLOCKED: {error}\n")
