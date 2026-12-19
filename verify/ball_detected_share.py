#!/usr/bin/env python3
"""How often is the ball flagged as detected in the 10 tracked games? (descriptive, 2026-12-11)

SkillCorner's tracking_data.md documents a per-frame ball `isDetected` (float). The page and video say the ball is
predicted, never detected; this counts the flag over every 25th frame of each game to back that sentence.
Run: python -I verify/ball_detected_share.py  (writes reports/ball_detected_share_output.txt)"""
import glob
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
lines, tot, det = [], 0, 0
for f in sorted(glob.glob(str(ROOT / "data/raw/tracking/*_tracking_data.jsonl.gz"))):
    t = d = 0
    with gzip.open(f, "rt") as fh:
        for i, line in enumerate(fh):
            if i % 25:
                continue
            b = json.loads(line).get("ball")
            if isinstance(b, list):
                b = b[0] if b else None
            if b:
                t += 1
                d += bool(b.get("isDetected"))
    lines.append(f"{Path(f).name[:6]}: frames with a ball {t}, flagged detected {d}")
    tot += t
    det += d
assert tot > 0, "no tracking files found: run scripts/acquire_data.py first"
lines.append(f"ALL (every 25th frame): {tot} frames with a ball, {det} flagged detected ({det / tot:.4f})")
out = ROOT / "reports" / "ball_detected_share_output.txt"
out.write_text("\n".join(lines) + "\n")
print(out.read_text(), end="")
