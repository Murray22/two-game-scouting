"""PROBE 01: stream each tracking file once and cache compact numpy arrays (frame-level + player-long).
Reads data/raw/tracking/*.jsonl.gz only. Writes npz to ~/.cache/basketball-fresh-eyes/npz (not committed)."""
import gzip, json, sys, os, numpy as np
from pathlib import Path
RAW = Path.home()/"projects/analytics-cup-basketball/data/raw/tracking"
OUT = Path.home()/".cache/basketball-fresh-eyes/npz"
def parse(gid):
    fr = []; pl = []
    extra_keys = set()
    with gzip.open(RAW/f"{gid}_tracking_data.jsonl.gz", "rt") as f:
        for line in f:
            d = json.loads(line)
            extra_keys |= set(d) - {"frameIdx","wallClock","gameClock","gameClockStopped","period","homePlayers","awayPlayers","ball","shotClock"}
            b = d["ball"]
            if b:
                bx, by, bz = b["xyz"]; bs = b.get("speed", np.nan); bd = b.get("isDetected", np.nan); be = b.get("predError", np.nan)
            else:
                bx = by = bz = bs = bd = be = np.nan
            sc = d["shotClock"]
            fr.append((d["frameIdx"], d["wallClock"], d["gameClock"], float("nan") if sc is None else sc,
                       int(d["gameClockStopped"]), d["period"], len(d["homePlayers"]), len(d["awayPlayers"]),
                       bx, by, bz, bs, bd, be))
            for team, key in ((0, "homePlayers"), (1, "awayPlayers")):
                for p in d[key]:
                    x, y, z = p["xyz"]
                    pl.append((d["frameIdx"], team, p["playerId"], x, y, z, p["speed"], p["isDetected"], p["predError"], int(p["jersey"]) if str(p["jersey"]).lstrip("-").isdigit() else -1))
    fr = np.array(fr, dtype=np.float64); pl = np.array(pl, dtype=np.float64)
    np.savez_compressed(OUT/f"{gid}.npz", fr=fr, pl=pl)
    return gid, fr.shape, pl.shape, extra_keys
if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for g in sys.argv[1:]:
        print(parse(g), flush=True)
