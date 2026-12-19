"""The scouting recovery figure must stop when the study's output files stop carrying the numbers it cites."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("fig_scouting_recovery", ROOT / "scripts" / "fig_scouting_recovery.py")
fig = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fig)

PRIMARY = (ROOT / "reports" / "two_game_recovery_output.txt").read_text()
POSTHOC = (ROOT / "reports" / "two_game_recovery_posthoc_output.txt").read_text()


def test_committed_outputs_match_the_cited_values():
    got = fig.check(PRIMARY, POSTHOC)
    assert got["D_primary"] == ("-0.006847", "-0.008743", "-0.003905", "0.003472")
    assert got["MSE"]["T6d"]["S"] == ("0.00354", "0.00231", "0.00517")


def test_derived_ratios_match_the_blind_skeptic_check():
    # verify/two_game_recovery_blind_numbers.md, skeptic check 1: T1 51.8%, T2 97.5%, T3 97.0%, T4 94.4%, T5 63.7%, T6 130.2%
    text = "\n".join(fig.derived(fig.check(PRIMARY, POSTHOC)))
    for t, pct in [("T1", "51.8"), ("T2", "97.5"), ("T3", "97.0"), ("T4", "94.4"), ("T5", "63.7"), ("T6", "130.2")]:
        assert f"{t}: " in text and f"blended MSE = {pct}% of the better baseline" in text.split(f"\n{t}: ")[1].split("\n")[0]


@pytest.mark.parametrize("old,new", [
    ("S 0.02342 [0.01937, 0.02805]", "S 0.02343 [0.01937, 0.02805]"),   # one MSE digit in secondary 1
    ("D = -0.006847;", "D = -0.006848;"),                               # the primary D
    ("m_T used = 39.150", "m_T used = 39.151"),                         # one prior strength
])
def test_changed_primary_value_stops(old, new):
    assert old in PRIMARY
    with pytest.raises(fig.FigureMismatch):
        fig.check(PRIMARY.replace(old, new, 1), POSTHOC)


def test_changed_posthoc_value_stops():
    old = "S 0.00354 [0.00231, 0.00517]"
    assert old in POSTHOC
    with pytest.raises(fig.FigureMismatch):
        fig.check(PRIMARY, POSTHOC.replace(old, "S 0.00355 [0.00231, 0.00517]", 1))


def test_missing_line_stops():
    dropped = "\n".join(line for line in PRIMARY.splitlines() if not line.startswith("T4: MSE R"))
    with pytest.raises(fig.FigureMismatch, match="MSE T4"):
        fig.check(dropped, POSTHOC)


def test_main_exits_nonzero_on_mismatch(tmp_path, monkeypatch):
    bad = tmp_path / "primary.txt"
    bad.write_text(PRIMARY.replace("D = -0.006847;", "D = -0.006000;", 1))
    monkeypatch.setattr(fig, "PRIMARY", bad)
    monkeypatch.setattr(fig, "OUT_PNG", tmp_path / "never.png")
    assert fig.main([]) == 1
    assert not (tmp_path / "never.png").exists()


# ---- exhibit 1 (scripts/fig_scouting_report.py): the screenshot copy stops on a missing or wrong-size image
spec_r = importlib.util.spec_from_file_location("fig_scouting_report", ROOT / "scripts" / "fig_scouting_report.py")
rep = importlib.util.module_from_spec(spec_r)
spec_r.loader.exec_module(rep)


def _png(path: Path, w: int, h: int) -> Path:
    import struct
    import zlib
    raw = b"".join(b"\x00" + b"\x00\x00\x00" * w for _ in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))  # noqa: E731
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    return path


def test_report_copy_accepts_right_size(tmp_path):
    rep.copy_shot(_png(tmp_path / "s.png", 4, 3), tmp_path / "out.png", size=(4, 3))
    assert (tmp_path / "out.png").exists()


def test_report_copy_stops_on_wrong_size(tmp_path):
    with pytest.raises(ValueError, match="expected 1440x900"):
        rep.copy_shot(_png(tmp_path / "s.png", 4, 3), tmp_path / "out.png")
    assert not (tmp_path / "out.png").exists()


def test_report_copy_stops_when_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        rep.copy_shot(tmp_path / "nope.png", tmp_path / "out.png")
