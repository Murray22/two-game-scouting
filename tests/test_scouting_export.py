"""Tests for scripts/scouting_export.py: the export stops when the post hoc prior differs, the team-choice parse reads the
study's own lines, and the zones file carries the fitted court geometry."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import scouting_export as X  # noqa: E402

CHOICE = """Breogan (1322): tracked games [1, 2]; rostered players 14; cells with tracked n >= m_T: 25
Zaragoza (1331): tracked games [1, 2]; rostered players 14; cells with tracked n >= m_T: 30
Dreamland (1328): tracked games [3, 4]; rostered players 16; cells with tracked n >= m_T: 34
winner: Dreamland
"""


def test_team_choice_reads_the_winner_and_counts():
    c = X.parse_team_choice(CHOICE)
    assert c["featured"] == 1328
    assert {t["id"]: t["cells"] for t in c["teams"]} == {1322: 25, 1331: 30, 1328: 34}


def test_team_choice_stops_on_a_missing_line():
    with pytest.raises(X.ExportStop):
        X.parse_team_choice(CHOICE.replace("winner: Dreamland\n", ""))
    with pytest.raises(X.ExportStop):
        X.parse_team_choice(CHOICE.replace("winner: Dreamland", "winner: Nobody"))


def test_posthoc_prior_must_match_t6():
    m_doc = {"L": {"T6": 0.09636030374443572}, "m": {"T6": 7.396062399873776}}
    post = X.parse_posthoc_t6("T6d: L = 0.0964; players in pool 94, in the m fit 83; V_between = 0.010371; raw m = 7.396; m_T used = 7.396\n")
    X.check_t6_direct_prior(post, m_doc)  # equal: no stop
    with pytest.raises(X.ExportStop):
        X.check_t6_direct_prior({"L": 0.0964, "m": 7.5}, m_doc)
    with pytest.raises(X.ExportStop):
        X.check_t6_direct_prior({"L": 0.1, "m": 7.396}, m_doc)


def test_zones_file_draws_the_fitted_geometry():
    import zone_geometry as Z
    z = X.build_zones(derivation={"leave_one_out_agreement": {"x": 1, "n": 1}})
    assert z["path"] == Z.divider_path() and z["agreement"] == Z.AGREEMENT
    assert z["geometry"]["FAR_R"] == Z.FAR_R
    regions = {l["region"] for l in z["labels"]}
    assert "far" in regions and "backcourt" not in regions

def test_outcome_codes_are_parsed_from_the_dictionary_row():
    row = ("| `outcomes` | list[string] | Outcome by the ballhandler. List of items from:<br>- PASS: Pass<br>- FGX: Missed field goal"
           "<br>- FOUL: Foul<br>- FOUL: Any foul<br>- TMO: Timeout | No |")
    assert X.parse_outcome_codes("intro\n" + row + "\n") == {"PASS": "Pass", "FGX": "Missed field goal", "FOUL": "Foul", "TMO": "Timeout"}
    with pytest.raises(X.ExportStop):
        X.parse_outcome_codes("| `other` | list | nothing |")


def test_chance_codes_are_parsed_from_the_chances_rows():
    text = ("| `startType` | string | Event that starts the chance. One of<br>        - DEFOB: Defensive Out of Bounds<br>        - FGM: Field Goal Made | Yes |\n"
            "| `outcome` | string | Event that ends the chance. One of<br>        - FGM3: Made 3 pointer<br>        - Out of Bounds<br>        - EPD: End of period | Yes |\n")
    got = X.parse_chance_codes(text)
    assert got["startType"] == {"DEFOB": "Defensive Out of Bounds", "FGM": "Field Goal Made"}
    assert got["outcome"] == {"FGM3": "Made 3 pointer", "EPD": "End of period"}      # an item without a code ("Out of Bounds") is not a code
    for missing in ("| `outcome` | string | - A: a | Yes |", "| `startType` | string | - A: a | Yes |"):
        with pytest.raises(X.ExportStop):
            X.parse_chance_codes(missing)


def test_evidence_export_stops_without_the_file_or_without_its_gate(tmp_path):
    import json
    import scouting as S
    src, out = tmp_path / "src", tmp_path / "out"
    src.mkdir()
    with pytest.raises(X.ExportStop):                                   # nothing written yet
        X.export_evidence(out, src)
    for t in sorted(S.TEAMS):
        (src / f"evidence_{t}.json").write_text(json.dumps({"meta": {"team_id": t}, "gates": {"reproduces_scouting": {"numbers_rebuilt": 5}}}))
    assert X.export_evidence(out, src)["files"] == 3
    assert (out / "evidence_1328.json").read_bytes() == (src / "evidence_1328.json").read_bytes()
    (src / "evidence_1328.json").write_text(json.dumps({"meta": {"team_id": 1328}, "gates": {}}))      # written without its reproduction gate
    with pytest.raises(X.ExportStop):
        X.export_evidence(out, src)


# ---- m intervals (post hoc, card verdict tooltip): the export must refuse a missing, inconsistent or stale interval
_M_DOC = {"m": {f"T{i}": v for i, v in zip(range(1, 7), [4.187, 39.150, 33.626, 31.385, 3.645, 7.396])}}
_GOOD = "\n".join([
    "T1 Three-point share of attempts: m 4.2, 95% interval [3.0, 6.5] (x)",
    "T2 Drives to the left: m 39.1, 95% interval [23.1, 109.7] (x)",
    "T3 Drive ends in a kick-out: m 33.6, 95% interval [20.1, 100.0] (x)",
    "T4 Drive ends in a shot at the rim: m 31.4, 95% interval [17.5, 100.2] (x)",
    "T5 Drive comes off a pick: m 3.6, 95% interval [2.6, 6.3] (x)",
    "T6 Pick-and-roll handler rate (per possession): m 7.4, 95% interval [5.5, 9.8] (x)",
])


def test_m_intervals_parse_the_real_format():
    got = X.parse_m_intervals(_GOOD, _M_DOC)
    assert got["T2"] == {"m": 39.1, "lo": 23.1, "hi": 109.7}
    assert set(got) >= {f"T{i}" for i in range(1, 7)}


@pytest.mark.parametrize("bad", [
    _GOOD.replace("T6 Pick", "X6 Pick"),                       # a tendency missing
    _GOOD.replace("[23.1, 109.7]", "[40.0, 109.7]"),           # interval does not hold its m
    _GOOD.replace("m 39.1, 95%", "m 35.0, 95%"),               # m from another fit
])
def test_m_intervals_stop_on_bad_input(bad):
    with pytest.raises(X.ExportStop):
        X.parse_m_intervals(bad, _M_DOC)
