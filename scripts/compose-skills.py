#!/usr/bin/env python3
"""Copy or verify the skill trees from the pinned Git revision."""
import argparse
import json
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIN = ROOT / "scripts/skills-pin.json"


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("update", "check"))
    parser.add_argument("source", type=Path, help="checkout of the pinned skills repository")
    args = parser.parse_args()
    pin = json.loads(PIN.read_text())
    remote = subprocess.check_output(
        ["git", "-C", str(args.source), "remote", "get-url", "origin"], text=True
    ).strip()
    if remote != pin["repository"]:
        raise SystemExit(f"unexpected source repository: {remote}")
    revision = pin["revision"]
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "skills.tar"
        with archive.open("wb") as output:
            subprocess.run(["git", "-C", str(args.source), "archive", revision, "plugin/skills"],
                           stdout=output, check=True)
        with tarfile.open(archive) as source:
            if any(member.issym() or member.islnk() for member in source.getmembers()):
                raise SystemExit("refusing symlink in source")
            source.extractall(path=tmp, filter="data")
        trees = Path(tmp) / "plugin/skills"
        names = sorted(p.name for p in trees.iterdir())
        if names != sorted(pin["skills"]) or len(names) != len(set(names)):
            raise SystemExit("pinned skill list does not match source revision")
        dest = ROOT / "plugin/skills"
        allowed = set(pin.get("unrelated", []))
        if dest.is_symlink():
            raise SystemExit(f"refusing symlink: {dest}")
        dest.mkdir(parents=True, exist_ok=True)
        extras = {p.name for p in dest.iterdir()} - set(names) - allowed
        drift = sorted(extras)
        if args.action == "update":
            for name in sorted(extras):
                target = dest / name
                if target.is_symlink() or not target.is_dir():
                    raise SystemExit(f"refusing non-directory or symlink: {target}")
                shutil.rmtree(target)
            drift = []
        for name in names:
            src, target = trees / name, dest / name
            if args.action == "update":
                if target.is_symlink():
                    raise SystemExit(f"refusing symlink: {target}")
                if target.exists():
                    if any(p.is_symlink() for p in target.rglob("*")):
                        raise SystemExit(f"refusing symlink in {target}")
                    shutil.rmtree(target)
                shutil.copytree(src, target)
            else:
                def snapshot(path):
                    if not path.is_dir() or path.is_symlink():
                        return None
                    return {str(p.relative_to(path)): ("directory" if p.is_dir() else p.read_bytes(),
                                                        p.stat().st_mode & 0o111)
                            for p in path.rglob("*") if not p.is_symlink()}
                if snapshot(src) != snapshot(target) or any(p.is_symlink() for p in target.rglob("*")):
                    drift.append(name)
        if drift:
            raise SystemExit("skill drift: " + ", ".join(drift))
        print(f"{args.action}: {len(names)} skill trees at {revision}")


if __name__ == "__main__":
    run()
