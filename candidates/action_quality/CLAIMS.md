# CLAIMS: source of every number in README.md

Paths are relative to the repo root. "Scope" is `ACTION_QUALITY_SCOPE.md`; its "Result (verified)" section is lines 187-215. "Report" is `reports/action_quality.md`. "Output" is `reports/action_quality_output.txt`. "Verify" is `verify/action_quality_blind_numbers.md`.

Status key:
- **verified**: reproduced by the blind rebuild and listed as MATCH in Verify's comparison table (lines 79-108).
- **post hoc**: from the blind verifier's skeptic checks (Verify lines 116-147). Not pre-registered.
- **descriptive**: a count or unadjusted mean, taken from the run or the spec; no test attached.

No number in the README was computed for this file. Rounding is to the digits shown in the sources; the blind verifier's values differ from the run's by at most 0.01.

| README claim | Value as written | Source | Status |
|---|---|---|---|
| Marked-action bound, summary and Results | -4.1 to +1.7 points excluded; CI -4.14 to +1.65 | Scope 200, 211; Report 46-49; Output 55 | verified (Verify 31, 86) |
| Own drive "about 9 points lower" | -9.14 | Scope 201; Report 58; Output 65 | verified (Verify 41, 91) |
| Outcome scale | `shotQuality` 0 to 100 | Scope 11, 82 | descriptive |
| Sample | 10 games; 1,060 of 1,459 shots | Scope 198; Report 39; Output 5-9 | verified (Verify 14-21) |
| Dropped shots | no touch, missing fields, transition, second-chance | Scope 68-73 (sample steps 2-5); Output 5-9 | verified (Verify 14-21) |
| Label window | within 8 seconds (200 frames) before release | Scope 56 | descriptive (a spec definition) |
| Group sizes | PNR 370, OBS 86, HAND 50, DRV_KICK 61, DRV_SELF 201, ISO 56, POST 55, NONE 181, ACT 567 | Scope 198-199; Output 10-11 | verified (Verify 26, 82) |
| ACT "65% pick-and-roll" | 65% | Scope 99 (370 of 567 is 65.3%) | descriptive |
| NONE mix | 70 of 181 are catch-and-shoot threes | Scope 214; Verify 131-132 | descriptive (stated in the Result section; the count is in the skeptic section, not in the blind comparison) |
| Bootstrap | 10 games resampled, 2,000 draws | Scope 102; Report 4; Output 2 | descriptive (spec definition) |
| Multiple testing | 12 secondary tests, Benjamini-Hochberg, q = 0.05 | Scope 111; Report 51; Output 108-109 | verified (Verify 108) |
| Primary estimate | -1.24 (95% CI -4.14 to +1.65), not detected | Scope 200; Report 46; Output 55-57 | verified (Verify 31, 86). The verifier's unrounded value is -1.2346, shown as -1.23 there; the gap is 0.01 and its cause is not identified (Scope 190-192) |
| Primary MDE | 4.18 points | Scope 200; Report 46; Output 55 | verified (Verify 31) |
| Figure 1 band | ±4.2 points | `figures/action_quality_forest.png` legend; Output 55 (4.180) | descriptive (4.18 rounded as in the figure) |
| Pick-and-roll alone | -2.07 (-5.27 to +1.06) | Scope 202; Report 54; Output 61 | verified (Verify 37, 87; lower CI bound -5.26 there, 0.01 rounding) |
| Five variants range | -2.20 to +0.03, all CIs include zero | Scope 204; Report 71-76; Output 126, 129, 133, 137, 145 (R1 -2.20, R2 +0.03, R3 -2.04, R4 6 s -1.01, R5 -0.56) | verified (Verify 62-67, 102-107) |
| Own drive CI | -9.14 (-12.13 to -6.13) | Scope 201; Report 58; Output 65 | verified (Verify 41, 91) |
| Own drive adjusted p | 0.006 | Scope 201; Report 58; Output 114 | verified (Verify 41) |
| "Only one of 12 survives" | DRV_SELF only | Scope 201; Report 82, 100; Output 110-121 | verified (Verify 108) |
| POST | -8.53 to -0.14; adjusted p 0.156, not rejected | Scope 202; Report 60; Output 67, 116 | verified (Verify 43, 93) |
| Unadjusted means | 38.5 (own drive) vs 43.3 (NONE) | Report 42-43; Output 45-52 (38.53, 43.33); Verify 131 | descriptive |
| "1 of 201 own-drive shots is a three" | 1 of 201 | Output 27 (DRV_SELF three 1, two 200); Verify 131; Scope 26-27 (full-sample count of 222) | descriptive |
| Defender distance moves the primary | D = -0.03 (-0.49 to +0.45) | Scope 203 (S3 D -0.03); Report 62, 87; Output 74 | verified (Verify 49, 96) |
| Own drive plus defender distance | -8.83 (-11.53 to -6.02) | Output 82 (per-family fit written for Figure 2); Verify 125 | Output 82 is the run's, specified as the second figure (Scope 179-180). Reproduced by the blind verifier's skeptic script only, so not part of the blind comparison table; treat as post hoc for verification purposes |
| Table 1, layups only | -16.51 (-22.42 to -9.15) | Verify 126; Scope 205-206 | post hoc |
| Table 1, two-pointers only | -11.56 (-16.68 to -5.85) | Verify 127; Scope 205-206 | post hoc |
| Table 1 caption, leave-one-game-out | -10.30 to -8.03 | Verify 129-130; Scope 206 ("-10.3 to -8.0") | post hoc |
| Make/miss, marked actions | OR 0.89 (0.62 to 1.28) | Scope 203 (0.887 [0.62, 1.28]); Report 63; Output 89 (0.887 [0.623, 1.284]) | verified (Verify 50, 98) |
| Make/miss, own drive | OR 0.61 (0.31 to 1.06) | Scope 206 (0.605 [0.31, 1.06]); Verify 134 (0.605 [0.307, 1.063]) | post hoc |
| Single-family detectable effects | 3.9 to 6.0 points | Report 95; Output 61-67 (MDE 3.89 to 6.02) | verified (Verify 37-43) |
| Label ambiguity | 523 of 956 labelled shots (55%) qualify for two or more families | Scope 155-156 (counted on the full 1,459, not the 1,060) | descriptive |
| Location-only primary | -2.20 (-5.39 to +0.83) | Scope 204; Report 71; Output 126 | verified (Verify 62, 102) |
| Spec frozen before analysis code | pre-registration | Scope 3-5 | descriptive (a statement in the spec header) |
| Failure rule corrected after an early stop | one rule change, earlier output identical | Scope 194-195; Report 33-35 | descriptive |
| Blind rebuild | every compared quantity within tolerance, largest difference 0.01, seed and resample construction shared | Scope 188-193; Verify 110 | verified |
| Post hoc list in "How it was checked" | layups, two-pointers, leave-one-game-out, make/miss for own drives | Scope 205-206; Verify 116-134 | post hoc |

## Claims the sources do not support, left out of the README

- A shot-level (non-clustered) interval for the primary (-3.52 to +0.95, Verify 142) is post hoc and was cut for space; it is not in the README.
- The S3 share D / gamma is not reported, because the primary is not detected (Output 75).
