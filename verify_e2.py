"""Offline checks for the E2 research fragment. Never writes to a mod."""
import hashlib
import json
import stat
import sys
import tomllib
from pathlib import Path

R3 = "4a2836c75025b693cc423afa324eff172af21aff6aef9aa8a6eae32360b382f5"
STATES = ["Original", "W0", "Oil0", "G35", "G85"]


def validate(doc):
    expected = {"OilStudy": {"choices": STATES, "default": "Original"}}
    if set(doc) != {"option", "finish"} or doc["option"] != expected:
        raise ValueError("Unexpected option, default or top-level key")
    finishes = doc["finish"]
    if set(finishes) != {"Study" + name for name in STATES[1:]}:
        raise ValueError("Unexpected finish set")
    common = dict(where="skin", on=["Body/*"], mask="R3.dds", strength=1.0,
                  darken=0.0, mirror=0.0)
    for state in STATES[1:]:
        expected = dict(common, like="wet" if state == "W0" else "oil",
                        when=f"OilStudy is {state} and Sexy is off")
        if state in ("G35", "G85"):
            expected["shine"] = {"gloss": 0.35 if state == "G35" else 0.85}
        if json.dumps(finishes["Study" + state], sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise ValueError(f"Unexpected bindings, condition or material for {state}")
    # Exact conditions checked above. Enumerate both values of the host switch.
    for sexy in ("on", "off"):
        for state in STATES + ["Original"]:
            active = [name for name, finish in finishes.items()
                      if finish["when"] == f"OilStudy is {state} and Sexy is {sexy}"]
            wanted = [] if state == "Original" or sexy == "on" else ["Study" + state]
            if active != wanted:
                raise ValueError(f"Ambiguous selection: {state}, {sexy}")


def check_mask(directory):
    root = Path(directory).absolute()
    path = root / "R3.dds"
    if any(item.is_symlink() for item in [path, *path.parents]):
        raise ValueError("Linked path")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Expected an isolated regular file")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != R3:
            raise ValueError("R3 digest mismatch")


if __name__ == "__main__":
    source = Path(__file__).with_name("e2.toml").read_bytes()
    validate(tomllib.loads(source.decode()))
    print("Fragment PASS", hashlib.sha256(source).hexdigest())
    if len(sys.argv) == 2:
        check_mask(sys.argv[1])
        print("R3 digest matches handoff")
    else:
        print("R3 BLOCKED: isolated directory not supplied")
    print("Host bindings, Original-Source, MCP and native highlight: unverified")
