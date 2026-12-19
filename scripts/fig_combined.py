#!/usr/bin/env python3
"""Figure 1 of the combined entry: mean nearest-defender distance over the 2 s before release, per family, with the
final window and the placebo window shaded.

Run from the repo root:  .venv/bin/python -I scripts/fig_combined.py
Writes figures/fig_combined_closing.png and reports/fig_combined_output.txt.

The sample, window arithmetic and distance traces are the ones in scripts/closing_placebo.py (imported, not copied).
Importing it re-runs that verified analysis, which rewrites reports/closing_placebo_output.txt with identical content.
The window changes read off the plotted mean curves are asserted against the verified report values; the script stops
if any differs.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

FAMS = ["catch-and-shoot", "dribble-created"]
FINAL = (38, 50)  # frame indices of the final window (0.48 s ending at release)
EARLIER = (0, 12)  # frame indices of the placebo window (0.48 s ending 1.52 s before release)

# Verified values (CLOSING_PLACEBO_SCOPE.md "Result (verified)", feet). Reported to 2 decimals; one of them (-1.29) is
# rounded from a 3-decimal -1.285, so the comparison tolerance is 0.006 rather than 0.005.
VERIFIED = {
    ("catch-and-shoot", "final"): 3.51,
    ("dribble-created", "final"): 0.93,
    ("catch-and-shoot", "earlier"): -1.29,
    ("dribble-created", "earlier"): 0.74,
    ("catch-and-shoot", "D"): 4.80,
    ("dribble-created", "D"): 0.19,
}
TOLERANCE = 0.006


def window_changes(mean_traces: dict[str, np.ndarray]) -> dict[tuple[str, str], float]:
    """Fall in mean distance over each window (positive = defender closing), and their difference D."""
    out = {}
    for fam, tr in mean_traces.items():
        final = float(tr[FINAL[0]] - tr[FINAL[1]])
        earlier = float(tr[EARLIER[0]] - tr[EARLIER[1]])
        out[(fam, "final")], out[(fam, "earlier")], out[(fam, "D")] = final, earlier, final - earlier
    return out


def assert_matches_verified(changes: dict[tuple[str, str], float], verified=VERIFIED, tol: float = TOLERANCE) -> None:
    """Raise AssertionError naming every plotted window change that differs from the verified report value."""
    bad = [f"{k}: plotted {changes.get(k)} vs verified {v}" for k, v in verified.items()
           if k not in changes or not abs(changes[k] - v) <= tol]
    assert not bad, "figure disagrees with the verified closing_placebo report: " + "; ".join(bad)


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    import closing_placebo as cp  # noqa: E402  (runs the verified analysis; shares its sample and traces)

    s, D = cp.s, cp.D  # D: one row of 51 distances per shot in the 684-shot sample, aligned with s
    traces, counts = {}, {}
    for fam in FAMS:
        m = s.family.eq(fam).to_numpy()
        traces[fam] = np.nanmean(D[m], axis=0)
        counts[fam] = int(m.sum())
        assert not np.isnan(D[m][:, [0, 12, 38, 50]]).any()  # the four window indices are complete by construction
        assert np.isclose(s[s.family == fam].D.mean(), window_changes({fam: traces[fam]})[(fam, "D")])
    changes = window_changes(traces)
    assert_matches_verified(changes)

    lines = ["fig_combined: mean nearest-defender distance by frame (index 50 = release); window changes in feet"]
    for fam in FAMS:
        lines.append(f"{fam}: n={counts[fam]} final={changes[(fam, 'final')]:+.4f} earlier={changes[(fam, 'earlier')]:+.4f} "
                     f"D={changes[(fam, 'D')]:+.4f}")
        lines.append("  mean distance at indices 0,12,38,50: " + ", ".join(f"{traces[fam][i]:.3f}" for i in (0, 12, 38, 50)))
    lines.append("ASSERT passed: all six window changes equal the verified report values to 2 decimals (tolerance 0.006)")
    (ROOT / "reports" / "fig_combined_output.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    t = (np.arange(51) - 50) / 25.0
    colour = {"catch-and-shoot": "#1b6ca8", "dribble-created": "#c4561b"}
    fig, ax = plt.subplots(figsize=(8, 4.4), constrained_layout=True)
    ax.axvspan(t[EARLIER[0]], t[EARLIER[1]], color="#9aa0a6", alpha=0.22, lw=0)
    ax.axvspan(t[FINAL[0]], t[FINAL[1]], color="#e0a526", alpha=0.25, lw=0)
    for fam in FAMS:
        ax.plot(t, traces[fam], color=colour[fam], lw=2, label=f"{fam} (n={counts[fam]})")
        ax.plot(t[[0, 12, 38, 50]], traces[fam][[0, 12, 38, 50]], "o", color=colour[fam], ms=5, mec="white", mew=1)
        for key, x in (("earlier", (t[EARLIER[0]] + t[EARLIER[1]]) / 2), ("final", (t[FINAL[0]] + t[FINAL[1]]) / 2)):
            i = int(round(x * 25 + 50))
            ax.annotate(f"{changes[(fam, key)]:+.1f} ft", (x, traces[fam][i]), xytext=(0, 9), textcoords="offset points",
                        ha="center", fontsize=9, color="#222")
    ymax = max(tr.max() for tr in traces.values())
    ax.text((t[EARLIER[0]] + t[EARLIER[1]]) / 2, ymax * 1.02, "earlier window\n(placebo)", ha="center", va="bottom", fontsize=8.5, color="#444")
    ax.text((t[FINAL[0]] + t[FINAL[1]]) / 2, ymax * 1.02, "final window", ha="center", va="bottom", fontsize=8.5, color="#444")
    ax.set(xlim=(-2.02, 0.02), ylim=(0, ymax * 1.2), xlabel="seconds before release", ylabel="mean nearest-defender distance (ft)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#ddd", lw=0.6)
    leg = ax.legend(loc="lower left", frameon=False, fontsize=9, title="window labels: change in distance (+ = defender closing)",
                    alignment="left")
    leg.get_title().set_fontsize(8.5)
    fig.savefig(ROOT / "figures" / "fig_combined_closing.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    main()
