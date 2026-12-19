# Combined README: clean-clone reproduction

Date 2026-10-14. Clone: `git clone ~/projects/analytics-cup-basketball ~/.cache/basketball-combined-check/clone` at HEAD `339fe9b` (committed files only; no `data/`, no `outputs/`, no `.venv/`).
The "Run it" block is from `candidates/combined/README.md` (the clone's root README is still the old draft; the block's commands are the ones run). Run with `TMPDIR=~/.cache/basketball-combined-check/tmp`, one process at a time.
Machine: 8 cores, Python 3.14.4 (system) for the main run; network reachable.

| Step (README command, run literally) | Result | Time |
|---|---|---|
| `python3 -m venv .venv` | ok (Python 3.14.4) | 12 s |
| `source .venv/bin/activate && pip install -e '.[dev]'` | ok: pandas 3.0.6, numpy 2.5.4, matplotlib 3.11.2, pytest 9.1.1 | 37 s |
| `python scripts/acquire_data.py` | ok: cloned `SkillCorner/opendata-basketball` at `4bbed2e`, downloaded and SHA-256 checked 10 of 10 tracking files ("downloaded"), 384 MB under `data/` (gitignored) | 33 s |
| `python scripts/build.py` | exit 0: stage 1 (outputs/, descriptive figures) then `recovery_outcome.py`, `action_quality.py`, `fig_combined.py` (which re-runs `closing_placebo.py`); the figure script's assert passed ("all six window changes equal the verified report values") | 487 s (8.1 min) |
| `pytest` | 22 passed | 96 s |

README says build.py takes "about 10 min": measured 8.1 min on this machine, so the claim holds (a slower machine would be nearer 10).

## Regenerated outputs versus committed
After `build.py`: `git status --short` printed nothing and `git diff --stat` printed nothing. The tracked outputs were all rewritten during the run (mtimes 13:35 to 13:39 on the day) and came out byte-identical: `reports/closing_placebo_output.txt`, `reports/recovery_outcome_output.txt`, `reports/action_quality_output.txt`, `reports/fig_combined_output.txt`, and the figures `figures/fig_combined_closing.png`, `figures/action_quality_forest.png`, `figures/action_quality_through_distance.png`, `figures/recovery_outcome_bootstrap.png`, `figures/recovery_outcome_quintiles.png`. None of these files contain timing lines. No file differs.
The gitignored `outputs/results_table.md` and `outputs/pressure_trajectory_categories.md` are byte-identical (`cmp`) to the copies in the main working tree. Two older figures committed under `figures/` (`fig1_same_release_different_history.png`, `fig2_onset_vs_release_jumpers.png`) are written by `build.py` to `outputs/`, not `figures/`, so the build does not touch them; the combined README does not use them.
Not exercised: the run did not check that the reports under `reports/*.md` (hand-written, not generated) agree with the regenerated `_output.txt`; the blind verification covers that.

## Oldest available Python
`python3.10` and `python3.11` do not exist on this machine. Interpreters present: system `/usr/bin/python3.14` (3.14.4) and a uv-managed `~/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12` (3.12.13). `pyproject.toml` declares `requires-python >= 3.10`; 3.10 and 3.11 were therefore NOT tested.
Oldest available (3.12.13): separate venv (`~/.cache/basketball-combined-check/venv312`), `pip install -e 'clone[dev]'` (pandas 3.0.6, numpy 2.5.4, matplotlib 3.11.2, pytest 9.1.1), then `pytest -q` in the clone with the acquired data present: 22 passed in 81 s.

## Notes
- The tests that need data ran with `data/` present (acquired in step 3); I did not check how many skip without it (none skipped here).
- `scripts/action_quality.py` and its helper `fresh_eyes/probes/aq_links.py` import from `fresh_eyes/probes`, which is part of the committed tree, so the clean clone runs without the earlier `~/projects/...` path hard-coding (the fix is in `0c862ea`).
- The clone, its `.venv`, the 3.12 venv and `data/` were deleted afterwards (`rm -rf ~/.cache/basketball-combined-check/clone ~/.cache/basketball-combined-check/venv312`).
