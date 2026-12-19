"""Largest tracked drive counts per player over the 10 tracked games (descriptive, 2026-12-11; backs the README's
"nobody gets that in two games (the most is 27)"). Uses the study's own loaders. Run: python -I scripts/max_tracked_drives.py"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import two_game_recovery as g  # noqa: E402

t, roster, games, amap = g.load_games()
tr = g.tracked_counts(t, amap)
lines = []
for k in ("T2", "T3", "T4", "T5"):
    d = tr[k]
    lines.append(f"{k} ({g.LABELS[k] if hasattr(g, 'LABELS') else k}): players {len(d)}, max tracked n {int(d.tn.max())}")
out = ROOT / "reports" / "max_tracked_drives_output.txt"
out.write_text("\n".join(lines) + "\n")
print(out.read_text(), end="")
