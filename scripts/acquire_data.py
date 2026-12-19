#!/usr/bin/env python3
"""Fetch the 10 ACB games this entry uses from SkillCorner's public opendata-basketball repo.

Clones the repo (regular files: game metadata, dynamic events) and downloads its Git LFS tracking
objects (the only large files) with a SHA-256 check against the LFS pointer, so a corrupt or partial
download is never silently accepted. Writes nothing outside `data/`, which is gitignored.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO_URL = "https://github.com/SkillCorner/opendata-basketball.git"
ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
SOURCE_DIR = DATA_DIR / "raw" / "source"
TRACKING_DIR = DATA_DIR / "raw" / "tracking"


def sha256_of(path: Path) -> str:
    """Chunked SHA-256 (hashlib.file_digest needs Python 3.11; this works on 3.10)."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(*args: str) -> str:
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE).stdout.strip()


def clone_if_missing() -> Path:
    if not SOURCE_DIR.exists():
        SOURCE_DIR.parent.mkdir(parents=True, exist_ok=True)
        run("git", "clone", "--depth", "1", REPO_URL, str(SOURCE_DIR))
    return SOURCE_DIR


def lfs_pointer(path: Path) -> tuple[str, int] | None:
    prefix = path.read_bytes()[:256].decode("ascii", errors="ignore")
    if not prefix.startswith("version https://git-lfs.github.com/spec/v1"):
        return None
    fields = dict(line.split(" ", 1) for line in prefix.splitlines() if " " in line)
    return fields["oid"].removeprefix("sha256:"), int(fields["size"])


def lfs_download_url(oid: str, size: int) -> str:
    request = urllib.request.Request(
        f"{REPO_URL}/info/lfs/objects/batch",
        data=json.dumps({"operation": "download", "transfers": ["basic"], "objects": [{"oid": oid, "size": size}]}).encode(),
        headers={"Accept": "application/vnd.git-lfs+json", "Content-Type": "application/vnd.git-lfs+json"},
        method="POST",
    )
    with urllib.request.urlopen(request) as response:
        return json.load(response)["objects"][0]["actions"]["download"]["href"]


def download_tracking(source: Path, target: Path) -> str:
    pointer = lfs_pointer(source)
    if pointer is None:
        raise ValueError(f"Expected an LFS pointer at {source}")
    oid, expected_size = pointer
    if target.exists() and target.stat().st_size == expected_size:
        if sha256_of(target) == oid:
            return "verified-existing"
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".partial")
    with urllib.request.urlopen(lfs_download_url(oid, expected_size)) as response, partial.open("wb") as out:
        shutil.copyfileobj(response, out)
    actual = sha256_of(partial)
    if actual != oid or partial.stat().st_size != expected_size:
        partial.unlink(missing_ok=True)
        raise RuntimeError(f"Checksum/size mismatch for {source.name}: expected {oid}/{expected_size}, got {actual}")
    partial.replace(target)
    return "downloaded"


def main() -> None:
    repo = clone_if_missing()
    commit = run("git", "-C", str(repo), "rev-parse", "HEAD")
    pointers = sorted((repo / "data" / "matches").glob("*/*tracking_data.jsonl.gz"))
    results = []
    for pointer in pointers:
        target = TRACKING_DIR / pointer.name
        status = download_tracking(pointer, target)
        results.append({"game": pointer.parent.name, "status": status})
    print(json.dumps({"source_commit": commit, "games": len(results), "tracking": results}, indent=2))


if __name__ == "__main__":
    main()
