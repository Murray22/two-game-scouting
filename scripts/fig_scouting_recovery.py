#!/usr/bin/env python3
"""README exhibit 2 of the scouting entry: how far a player's tracked number (one or two games) misses a player's other games, per tendency, and
how many tracked actions it takes before his own number counts as much as the league average.

Run from the repo root, after scripts/two_game_recovery.py and scripts/two_game_recovery.py --posthoc:
    .venv/bin/python -I scripts/fig_scouting_recovery.py [--check-only]
Writes figures/fig_scouting_recovery.png and reports/fig_scouting_recovery_output.txt.

Every plotted number is parsed from reports/two_game_recovery_output.txt (registered run) and
reports/two_game_recovery_posthoc_output.txt (post hoc T6 on direct picks), and must equal, digit for digit, the values
written below (the ones the README and the video cite). If any differs or is missing, the script stops with exit code 1
and draws nothing. tests/test_fig_scouting_recovery.py proves the stop fires.

The figure shows root mean squared error (the square root of the reported MSE, and of its CI bounds; a percentile CI
survives a monotone transform) in percentage points, so the seven rows share one axis. m_T is the study's prior
strength: the tracked n at which the raw number's weight n / (n + m_T) reaches one half.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ROOT / "reports" / "two_game_recovery_output.txt"
POSTHOC = ROOT / "reports" / "two_game_recovery_posthoc_output.txt"
OUT_PNG = ROOT / "figures" / "fig_scouting_recovery.png"
OUT_TXT = ROOT / "reports" / "fig_scouting_recovery_output.txt"

# Rows top to bottom. T6d is the post hoc direct-picks T6 (spec-flaw note, TWO_GAME_RECOVERY_SCOPE.md).
ROWS = ["T1", "T2", "T3", "T4", "T5", "T6", "T6d"]
LABELS = {
    "T1": "Three-point share of shots",
    "T2": "Drives to the left",
    "T3": "Drive ends in a kick-out",
    "T4": "Drive ends in a shot at the rim",
    "T5": "Drive comes off a pick",
    "T6": "Pick-and-roll handler rate\n(registered: counts all picks)",
    "T6d": "Pick-and-roll handler rate\n(direct picks, post hoc)",
}
UNITS = {"T1": "shots", "T2": "drives", "T3": "drives", "T4": "drives", "T5": "drives", "T6": "possessions",
         "T6d": "possessions"}

# The cited values, exactly as printed in the two output files.
EXPECTED = {
    "MSE": {  # metric: {estimate: (value, lo, hi)}, plus kept pairs
        "T1": {"R": ("0.04525", "0.03285", "0.05912"), "L": ("0.05048", "0.04203", "0.05927"), "S": ("0.02342", "0.01937", "0.02805")},
        "T2": {"R": ("0.12061", "0.09728", "0.14644"), "L": ("0.01009", "0.00747", "0.01309"), "S": ("0.00984", "0.00726", "0.01277")},
        "T3": {"R": ("0.07862", "0.05542", "0.10499"), "L": ("0.00806", "0.00584", "0.01090"), "S": ("0.00782", "0.00549", "0.01060")},
        "T4": {"R": ("0.09883", "0.07573", "0.12489"), "L": ("0.01008", "0.00749", "0.01310"), "S": ("0.00952", "0.00661", "0.01297")},
        "T5": {"R": ("0.07587", "0.05142", "0.10253"), "L": ("0.06032", "0.04740", "0.07374"), "S": ("0.03843", "0.02928", "0.04846")},
        "T6": {"R": ("0.02598", "0.01783", "0.03598"), "L": ("0.01226", "0.00956", "0.01544"), "S": ("0.01596", "0.01128", "0.02114")},
        "T6d": {"R": ("0.00535", "0.00267", "0.00972"), "L": ("0.01317", "0.01036", "0.01661"), "S": ("0.00354", "0.00231", "0.00517")},
    },
    "kept": {"T1": "180", "T2": "112", "T3": "112", "T4": "112", "T5": "112", "T6": "198", "T6d": "201"},
    "m": {"T1": "4.187", "T2": "39.150", "T3": "33.626", "T4": "31.385", "T5": "3.645", "T6": "7.396", "T6d": "7.396"},
    "D_primary": ("-0.006847", "-0.008743", "-0.003905", "0.003472"),
    "D_posthoc": ("-0.007766", "-0.009363", "-0.005056", "0.003083"),
}

NUM = r"(-?\d+\.\d+)"
CI = rf"{NUM} \[{NUM}, {NUM}\]"
S1_LINE = re.compile(rf"^(T\dd?): (?:kept (\d+); )?MSE R {CI}; L {CI}; S {CI}; S beats R on")
M_LINE = re.compile(rf"^(T\dd?): L = {NUM}; .*; m_T used = {NUM}$")
KEPT_LINE = re.compile(r"^(T\dd?): kept (\d+); MSE R")
D_LINE = re.compile(rf"^D = {NUM}; 95% percentile CI \[{NUM}, {NUM}\]; bootstrap SE {NUM}; MDE(?: \(2\.8 x SE\) =)? {NUM}$")


class FigureMismatch(ValueError):
    """The output files do not carry the values this figure (and the README) cite."""


def parse(primary_text: str, posthoc_text: str) -> dict:
    got: dict = {"MSE": {}, "kept": {}, "m": {}}
    section = None
    for line in primary_text.splitlines():
        if line.startswith("== "):
            section = line
        if section and section.startswith("== PRIMARY"):
            k = KEPT_LINE.match(line)
            if k:
                got["kept"][k.group(1)] = k.group(2)
            d = D_LINE.match(line)
            if d:
                got["D_primary"] = (d.group(1), d.group(2), d.group(3), d.group(5))
        if section and section.startswith("== SECONDARY 1"):
            s = S1_LINE.match(line)
            if s:
                v = s.groups()[2:]
                got["MSE"][s.group(1)] = {"R": tuple(v[0:3]), "L": tuple(v[3:6]), "S": tuple(v[6:9])}
        if section and section.startswith("== LEAGUE AVERAGE"):
            m = M_LINE.match(line)
            if m:
                got["m"][m.group(1)] = m.group(3)
    section = None
    for line in posthoc_text.splitlines():
        if line.startswith("== "):
            section = line
        if section and section.startswith("== POST HOC L_T"):
            m = M_LINE.match(line)
            if m and m.group(1) == "T6d":
                got["m"]["T6d"] = m.group(3)
        if section and section.startswith("== POST HOC D, T1-T5 + T6-direct"):
            s = S1_LINE.match(line)
            if s and s.group(1) == "T6d":
                v = s.groups()[2:]
                got["kept"]["T6d"] = s.group(2)
                got["MSE"]["T6d"] = {"R": tuple(v[0:3]), "L": tuple(v[3:6]), "S": tuple(v[6:9])}
            d = D_LINE.match(line)
            if d:
                got["D_posthoc"] = (d.group(1), d.group(2), d.group(3), d.group(5))
    return got


def check(primary_text: str, posthoc_text: str, expected: dict = EXPECTED) -> dict:
    """Parse both output files and raise FigureMismatch naming every cited value that differs or is missing."""
    got = parse(primary_text, posthoc_text)
    bad = []
    for key in ("D_primary", "D_posthoc"):
        if got.get(key) != expected[key]:
            bad.append(f"{key}: output {got.get(key)} vs cited {expected[key]}")
    for key in ("kept", "m"):
        for t in ROWS:
            if got[key].get(t) != expected[key][t]:
                bad.append(f"{key} {t}: output {got[key].get(t)} vs cited {expected[key][t]}")
    for t in ROWS:
        for est in "RLS":
            g = got["MSE"].get(t, {}).get(est)
            if g != expected["MSE"][t][est]:
                bad.append(f"MSE {t} {est}: output {g} vs cited {expected['MSE'][t][est]}")
    if bad:
        raise FigureMismatch("figure values differ from the study's output files: " + "; ".join(bad))
    return got


def derived(got: dict) -> list[str]:
    """The numbers the README quotes that are arithmetic on the cited values, with the arithmetic shown."""
    lines = ["fig_scouting_recovery output (every value below is arithmetic on reports/two_game_recovery_output.txt and",
             "reports/two_game_recovery_posthoc_output.txt; T6d is POST HOC)", "",
             "Typical miss = 100 x sqrt(MSE), percentage points (T6/T6d: picks per 100 possessions); [95% CI] from the CI bounds",
             "Blended as % of the better baseline = MSE(S) / min(MSE(R), MSE(L))", ""]
    for t in ROWS:
        mse = {e: tuple(float(v) for v in got["MSE"][t][e]) for e in "RLS"}
        pts = {e: tuple(100 * math.sqrt(v) for v in mse[e]) for e in "RLS"}
        best = min(mse["R"][0], mse["L"][0])
        lines.append(
            f"{t}: typical miss raw {pts['R'][0]:.1f} [{pts['R'][1]:.1f}, {pts['R'][2]:.1f}], league {pts['L'][0]:.1f} "
            f"[{pts['L'][1]:.1f}, {pts['L'][2]:.1f}], blended {pts['S'][0]:.1f} [{pts['S'][1]:.1f}, {pts['S'][2]:.1f}]; "
            f"blended MSE = {100 * mse['S'][0] / best:.1f}% of the better baseline "
            f"({'raw' if mse['R'][0] < mse['L'][0] else 'league'}); m_T {float(got['m'][t]):.1f} {UNITS[t]}; kept {got['kept'][t]}")
    return lines


def draw(got: dict, out: Path = OUT_PNG) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colours = {"R": "#d55e00", "L": "#0072b2", "S": "#009e73"}
    names = {"R": "Raw tracked rate (one or two games)", "L": "League average", "S": "Blended (the study's shrunk estimate)"}
    offset = {"R": 0.24, "L": 0.0, "S": -0.24}
    ink, muted, grid = "#1f2a44", "#5b6476", "#e3e5ea"
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": muted, "axes.labelcolor": ink, "xtick.color": muted,
                         "ytick.color": ink, "text.color": ink})

    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11.5, 5.4), gridspec_kw={"width_ratios": [2.2, 1]}, sharey=True)
    ys = {t: len(ROWS) - 1 - i for i, t in enumerate(ROWS)}
    for t in ROWS:
        y = ys[t]
        for e in "RLS":
            v, lo, hi = (100 * math.sqrt(float(s)) for s in got["MSE"][t][e])
            ax.plot([lo, hi], [y + offset[e]] * 2, color=colours[e], lw=2, solid_capstyle="round")
            ax.plot(v, y + offset[e], "o", ms=7, color=colours[e], mec="white", mew=1.5,
                    label=names[e] if t == "T1" else None)
        m = float(got["m"][t])
        bx.barh(y, m, height=0.5, color=colours["S"] if t != "T6" else "#8fbfae", edgecolor="white", lw=2)
        bx.text(m + 0.8, y, f"{m:.1f} {UNITS[t]}", va="center", fontsize=9.5, color=ink)
    for a in (ax, bx):
        a.axhline(0.5, color=muted, lw=0.8, ls=(0, (3, 3)))
        a.spines[["top", "right"]].set_visible(False)
        a.grid(axis="x", color=grid, lw=0.8)
        a.set_axisbelow(True)
    ax.set_yticks([ys[t] for t in ROWS])
    ax.set_yticklabels([LABELS[t] for t in ROWS])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 40)
    ax.set_xlabel("Typical miss against his other season games\n(percentage points; handler rate: picks per 100 possessions)")
    ax.set_title("How far each estimate misses (95% player-bootstrap intervals)", loc="left", fontsize=10.5)
    bx.set_xlim(0, 50)
    bx.set_xlabel("Tracked actions before his own number\ncounts as much as the league average")
    bx.set_title("Blend strength m", loc="left", fontsize=10.5)
    ax.text(39.5, 0.62, "below the line: post hoc", ha="right", va="bottom", fontsize=8.5, color=muted)
    fig.legend(loc="upper left", bbox_to_anchor=(0.01, 0.995), ncol=3, frameon=False, fontsize=9.5, handletextpad=0.3)
    dp = got["D_primary"]
    fig.text(0.01, 0.012, f"Registered primary (six tendencies, 826 player-tendency pairs): the blended estimate beats the better of raw and "
             f"league, D = {float(dp[0]):.4f}\n(95% CI {float(dp[1]):.4f} to {float(dp[2]):.4f}). "
             "Source: reports/two_game_recovery_output.txt and _posthoc_output.txt.", fontsize=8.5, color=muted)
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=150, facecolor="white")
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check-only", action="store_true", help="verify the cited values against the output files; draw nothing")
    args = ap.parse_args(argv)
    try:
        got = check(PRIMARY.read_text(), POSTHOC.read_text())
    except (FigureMismatch, FileNotFoundError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 1
    lines = derived(got)
    print("\n".join(lines))
    if args.check_only:
        return 0
    draw(got)
    OUT_TXT.write_text("\n".join(lines) + "\n")
    print(f"\nwrote {OUT_PNG.relative_to(ROOT)} and {OUT_TXT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
