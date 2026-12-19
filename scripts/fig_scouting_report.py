#!/usr/bin/env python3
"""README exhibit 1 of the scouting entry: the court report for Dreamland Gran Canaria with one card number opened, so
the figure shows the report and the plays behind a number together. The player is the featured team's player with the
most tracked drives (Isaiah Wong); the number is his "Drives to the left" (blended on the card), with its plays drawn on
the court and listed beside it.

Run from the repo root, after scripts/scouting_export.py and `npm install` in explorer/:
    .venv/bin/python -I scripts/fig_scouting_report.py            # runs `npm run shots` (vite build + Playwright), then copies
    .venv/bin/python -I scripts/fig_scouting_report.py --reuse    # copies the screenshot `npm run shots` already took
Writes figures/fig_scouting_report.png, a copy of explorer/checks/shots/evidence/1_drives_left_plays_1440x900.png (1440x900).
The player and the number are chosen by explorer/checks/screenshots.mjs's fixed rules (most tracked drives; metric T2), not by hand.
Until 2026-12-05 the figure was the shots-and-season-zones view (checks/shots/layers/1_shots_and_season_zones.png); set SHOT
back to that path to restore it.
Stops (exit 1) if the screenshot is missing or is not a 1440x900 PNG.
"""
from __future__ import annotations

import argparse
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPLORER = ROOT / "explorer"
SHOT = EXPLORER / "checks" / "shots" / "evidence" / "1_drives_left_plays_1440x900.png"
OUT = ROOT / "figures" / "fig_scouting_report.png"
SIZE = (1440, 900)


def png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise ValueError(f"{path} is not a PNG")
    return struct.unpack(">II", head[16:24])


def copy_shot(src: Path = SHOT, out: Path = OUT, size: tuple[int, int] = SIZE) -> None:
    if not src.exists():
        raise FileNotFoundError(f"{src} not found: run `npm run shots` in explorer/ (or drop --reuse)")
    got = png_size(src)
    if got != size:
        raise ValueError(f"{src} is {got[0]}x{got[1]}, expected {size[0]}x{size[1]}")
    out.parent.mkdir(exist_ok=True)
    shutil.copyfile(src, out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--reuse", action="store_true", help="copy the existing screenshot; do not run npm run shots")
    args = ap.parse_args(argv)
    if not args.reuse:
        run = subprocess.run(["npm", "run", "shots"], cwd=EXPLORER)
        if run.returncode != 0:
            print("STOP: npm run shots failed", file=sys.stderr)
            return 1
    try:
        copy_shot()
    except (FileNotFoundError, ValueError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {OUT.relative_to(ROOT)} from {SHOT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
