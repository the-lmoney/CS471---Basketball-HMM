# Grand Canyon | Air Force opponent scout

Training: 2024-11-04 to 2025-03-21; 34 usable games, 2,441 possessions. Held out: 2025-11-03 to 2026-03-12; 32 usable games, 2,163 possessions, 1,998 scored next-possession targets. Excluded source rows: 52 train / 50 test.

**Usual QUICK rate:** 39.16% in training; 32.08% among held-out targets. QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.

**Fitted tempo pattern:** QUICK emission 57.45% in hidden FAST and 16.41% in hidden CONTROLLED. State persistence to the next offensive possession: FAST 67.56%, CONTROLLED 60.81%. Chosen fit converged after 389 iterations. Hidden labels describe duration patterns, not observed coaching intent.

**Real forecast:** Game 6429294 (2025-11-03), period 1, target possession 7: after LONG, QUICK, QUICK, hidden P(FAST) was 84.64%; observable P(next QUICK) was 42.35% (usual-rate baseline 39.16%). The prediction was not QUICK; the target lasted 26 seconds (not QUICK).

| Held-out measure | HMM | Training-rate baseline |
|---|---:|---:|
| Accuracy (higher is better) | 67.92% | 67.92% |
| Brier error (lower is better) | 0.2210 | 0.2229 |

HMM minus baseline: accuracy +0.00 percentage points; Brier -0.0019. Both classify QUICK at p ≥ 0.5.

**Confidence:** 95% game-bootstrap interval for HMM minus baseline Brier: [-0.0031, -0.0006]. This interval excludes zero in these held-out games. HMM Brier across games ranged 0.1910–0.2734; sample SD 0.0193. The interval holds fitted models fixed and excludes training uncertainty; it is not a confidence interval for an individual possession.

**Practical takeaway:** The HMM had lower held-out Brier error. Use its forecast as a modest adjustment to the usual team rate, with the game-to-game uncertainty below in mind. Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.
