"""Assemble three executable Harbor research tasks from this repository and its HF snapshot."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_name(text):
    path = PurePosixPath(text)
    if not path.parts or path.is_absolute() or "\\" in text or ":" in text or ".." in path.parts:
        raise ValueError("Invalid relative release path")
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", required=True, type=Path, help="Local HF dataset snapshot")
    ap.add_argument("--output", required=True, type=Path, help="New collection directory")
    args = ap.parse_args()
    dataset = args.dataset.resolve(strict=True)
    dest = args.output.resolve()
    if dest.exists():
        ap.error("Choose a new output directory")
    release = json.loads((ROOT / "framework/distribution.json").read_text())
    mapping = dataset / checked_name(release["map"])
    archive = dataset / checked_name(release["archive"])
    if checksum(mapping) != release["map_sha256"] or checksum(archive) != release["assets_sha256"]:
        raise ValueError("Dataset snapshot and framework release differ")
    files = json.loads(mapping.read_text())["files"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch, zipfile.ZipFile(archive) as assets:
        stage = Path(scratch) / "collection"
        stage.mkdir()
        hashes = {}
        for name, rec in sorted(files.items()):
            target = stage / checked_name(name)
            origin = checked_name(rec["path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            if rec["source"] == "assets":
                member = assets.getinfo("prophetquantbench-replay-assets/" + origin.as_posix())
                if member.file_size != rec["bytes"]:
                    raise ValueError("Unexpected replay asset size")
                stream = assets.open(member)
            else:
                parent = {"github": ROOT, "dataset": dataset}[rec["source"]]
                path = (parent / origin).resolve(strict=True)
                if not path.is_relative_to(parent) or path.stat().st_size != rec["bytes"]:
                    raise ValueError("Invalid framework or dataset file")
                stream = path.open("rb")
            with stream, target.open("xb") as out:
                shutil.copyfileobj(stream, out)
            if checksum(target) != rec["sha256"]:
                raise ValueError("Checksum mismatch for " + name)
            if name.endswith(".sh"):
                target.chmod(0o755)
            hashes[name] = rec["sha256"]
        (stage / "FILES.json").write_text(json.dumps(hashes, indent=2) + "\n")
        os.rename(stage, dest)
    print(f"Assembled {len(release['tasks'])} research tasks in {dest}")


if __name__ == "__main__":
    main()
