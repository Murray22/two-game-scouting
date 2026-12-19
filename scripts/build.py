#!/usr/bin/env python3
"""Reproduce every number and figure the README cites, from the acquired public data.

Run after `scripts/acquire_data.py`. Stage 1 writes `outputs/` (results table, pressure-category table, descriptive
figures) and prints headline numbers. Stage 2 runs the pre-registered analyses in order: `recovery_outcome.py`,
`action_quality.py`, then `fig_combined.py`, which imports and re-runs `closing_placebo.py` (so that script's report
output is regenerated there, not run separately). Stage 2 rewrites `reports/*_output.txt` and `figures/`; on the
published data those files come out unchanged, so `git status` stays clean.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from basketball_shot_trace.config import OUTPUTS_DIR, SOURCE_DIR, TRACKING_DIR  # noqa: E402
from basketball_shot_trace.dataset import build_jumper_dataset  # noqa: E402

EVIDENCE_SCRIPTS = ["recovery_outcome.py", "action_quality.py", "fig_combined.py"]
CASE_SHOT_IDS = ["shot-114099-4-126", "shot-114243-2-41"]


def wilson(k: int, n: int) -> str:
    if not n:
        return "NA"
    z = 1.96
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / den
    return f"{100 * p:.1f}% ({100 * (centre - half):.1f}-{100 * (centre + half):.1f}%)"


def pressure_category(onset_open: bool, release_open: bool) -> str:
    if onset_open and release_open:
        return "open at onset, uncontested at release"
    if onset_open and not release_open:
        return "open at onset, contested at release"
    if not onset_open and not release_open:
        return "close at onset, contested at release"
    return "close at onset, uncontested at release"


def make_results_table(jumpers: pd.DataFrame) -> str:
    lines = ["# Results table", "", "One row per jump shot. Distances are feet. Shares give 95% Wilson intervals.", ""]
    header = "| family / lead | n | median onset | median release | median R | R p25 to p75 | R >= 2 ft | share of open-at-onset shots labelled contested |"
    lines += [header, "|---|---:|---:|---:|---:|---|---|---|"]
    for family in ["catch-and-shoot", "dribble-created"]:
        g = jumpers[jumpers.family.eq(family)]
        for label, col in [("0.4 s", "d_m04"), ("0.5 s", "d_m05"), ("0.8 s", "d_m08")]:
            r = g[col] - g.d_rel
            open_at_onset = g[g[col] >= 6]
            open_contested = open_at_onset[open_at_onset.contested.eq(True)]
            lines.append(
                f"| {family}, {label} | {len(g)} | {g[col].median():.1f} | {g.d_rel.median():.1f} | {r.median():.1f} | "
                f"{r.quantile(.25):.1f} to {r.quantile(.75):.1f} | {wilson(int((r >= 2).sum()), len(g))} | "
                f"{wilson(len(open_contested), len(open_at_onset))} |"
            )
    return "\n".join(lines) + "\n"


def make_pressure_category_table(jumpers: pd.DataFrame) -> tuple[str, pd.DataFrame]:
    g = jumpers.dropna(subset=["d_m05", "contested"]).copy()
    g["pressure_category"] = [pressure_category(onset >= 6.0, not bool(contested)) for onset, contested in zip(g.d_m05, g.contested)]
    order = [
        "open at onset, uncontested at release",
        "open at onset, contested at release",
        "close at onset, contested at release",
        "close at onset, uncontested at release",
    ]
    lines = [
        "# Pressure-trajectory categories",
        "",
        "Four-way label crossing onset openness (>=6 ft at the 0.5 s onset lead) with the provider's",
        "own release-frame `contested` boolean.",
        "",
        "| category | n | share | median R (ft) |",
        "|---|---:|---:|---:|",
    ]
    total = len(g)
    for category in order:
        subset = g[g.pressure_category.eq(category)]
        n = len(subset)
        median_r = (subset.d_m05 - subset.d_rel).median() if n else float("nan")
        lines.append(f"| {category} | {n} | {wilson(n, total)} | {median_r:.2f} |")
    lines += ["", f"n discarded for missing onset or contested label: {len(jumpers) - total}"]
    return "\n".join(lines) + "\n", g


def figure_1_case_pair(jumpers: pd.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), constrained_layout=True)
    for column, shot_id in enumerate(CASE_SHOT_IDS):
        row = jumpers[jumpers.shotId.eq(shot_id)].iloc[0]
        t = np.linspace(-2, 0, len(row.distance_trace))
        axes[0, column].plot(t, row.distance_trace, color="#264653")
        axes[0, column].axvline(-0.5, color="#111", ls=":")
        axes[0, column].set(title=f"{shot_id}: nearest-defender distance", ylabel="feet")
        axes[1, column].plot(t, row.height_trace, color="#e76f51")
        axes[1, column].axvline(-0.5, color="#111", ls=":")
        axes[1, column].set(xlabel="seconds before release", ylabel="ball height (ft)")
    fig.suptitle("Same release distance, different history", fontsize=13)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def figure_2_population(jumpers: pd.DataFrame, path: Path) -> int:
    fig = plt.figure(figsize=(8, 7), constrained_layout=True)
    grid = fig.add_gridspec(4, 4)
    ax, top, right = fig.add_subplot(grid[1:, :3]), fig.add_subplot(grid[0, :3]), fig.add_subplot(grid[1:, 3])
    colours = {"open": "#4c78a8", "light": "#72b7b2", "average": "#f58518", "plus": "#e45756", "blocked": "#7f3c8d"}
    plotted = 0
    labelled: set[str] = set()
    for family, marker in [("catch-and-shoot", "o"), ("dribble-created", "^"), ("other", "s")]:
        g = jumpers[jumpers.family.eq(family)]
        for closeout, face in [(True, None), (False, "none")]:
            for contest, colour in colours.items():
                x = g[g.has_closeout.eq(closeout) & g.contestLevel.eq(contest)]
                plotted += len(x)
                label = contest if len(x) and contest not in labelled else "_nolegend_"
                labelled.add(contest)
                ax.scatter(x.d_m05, x.d_rel, marker=marker, s=19, facecolors=face or colour, edgecolors=colour, alpha=0.65, linewidths=0.8, label=label)
    assert plotted == len(jumpers), f"plotted={plotted} len(jumpers)={len(jumpers)}"
    ax.plot([0, 22], [0, 22], color="#777", lw=0.8)
    ax.set(xlabel="distance 0.5 s before release (ft)", ylabel="distance at release (ft)", xlim=(0, 22), ylim=(0, 22), title="Onset versus release distance")
    ax.legend(fontsize=5, ncol=1, loc="upper left")
    below = int(((jumpers.d_m05 - jumpers.d_rel) >= 2).sum())
    contested = int(((jumpers.d_m05 >= 6) & jumpers.contested.eq(True)).sum())
    ax.text(0.98, 0.05, f"{below} close >=2 ft\n{contested} open at onset, contested", transform=ax.transAxes, ha="right", va="bottom", fontsize=8, bbox=dict(fc="white", ec="#aaa", alpha=0.9))
    top.hist(jumpers.d_m05, bins=18, color="#4c78a8")
    top.axis("off")
    right.hist(jumpers.d_rel, bins=18, orientation="horizontal", color="#4c78a8")
    right.axis("off")
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return plotted


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    jumpers = build_jumper_dataset(SOURCE_DIR, TRACKING_DIR)

    results_table = make_results_table(jumpers)
    (OUTPUTS_DIR / "results_table.md").write_text(results_table)

    pressure_table, categorized = make_pressure_category_table(jumpers)
    (OUTPUTS_DIR / "pressure_trajectory_categories.md").write_text(pressure_table)

    figure_1_case_pair(jumpers, OUTPUTS_DIR / "fig1_same_release_different_history.png")
    plotted = figure_2_population(jumpers, OUTPUTS_DIR / "fig2_onset_vs_release_jumpers.png")

    catch = jumpers[jumpers.family.eq("catch-and-shoot")]
    dribble = jumpers[jumpers.family.eq("dribble-created")]
    print("HEADLINE NUMBERS")
    print(f"jumpers total: {len(jumpers)} (catch-and-shoot {len(catch)}, dribble-created {len(dribble)}, other {len(jumpers) - len(catch) - len(dribble)})")
    print(f"catch-and-shoot: median onset {catch.d_m05.median():.1f} ft, median release {catch.d_rel.median():.1f} ft, median recovery {catch.R05.median():.1f} ft, share R>=2ft {catch.R05.ge(2).mean():.1%}")
    print(f"dribble-created: median onset {dribble.d_m05.median():.1f} ft, median release {dribble.d_rel.median():.1f} ft, median recovery {dribble.R05.median():.1f} ft, share R>=2ft {dribble.R05.ge(2).mean():.1%}")
    print(f"onset-release correlation (all jumpers): {jumpers[['d_m05', 'd_rel']].corr().iloc[0, 1]:.2f}")
    order = ["open at onset, uncontested at release", "open at onset, contested at release", "close at onset, contested at release", "close at onset, uncontested at release"]
    counts = categorized.pressure_category.value_counts()
    print("pressure categories:", {c: int(counts.get(c, 0)) for c in order}, f"discarded={len(jumpers) - len(categorized)}")
    for family in ("catch-and-shoot", "dribble-created"):
        g = jumpers[jumpers.family.eq(family)]
        eligible = g[g.d_m05.ge(6)]
        share = eligible.contested.eq(True).mean()
        print(f"{family}: contested among open-at-onset: {int(eligible.contested.eq(True).sum())}/{len(eligible)} ({share:.1%})")
    print(f"figure 2 plotted: {plotted} of {len(jumpers)}")


def run_evidence_scripts() -> None:
    for name in EVIDENCE_SCRIPTS:
        print(f"\n== running scripts/{name} ==", flush=True)
        subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / name)], check=True, cwd=ROOT)


if __name__ == "__main__":
    main()
    run_evidence_scripts()
