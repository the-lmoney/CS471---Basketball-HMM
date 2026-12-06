# UTEP | Air Force opponent scout

Training: 2024-11-04 to 2025-03-12; 33 usable games, 2,257 possessions. Held out: 2025-11-03 to 2026-03-07; 31 usable games, 2,070 possessions, 1,919 scored next-possession targets. Excluded source rows: 60 train / 43 test.

**Usual QUICK rate:** 33.50% in training; 27.31% among held-out targets. QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.

**Fitted tempo pattern:** QUICK emission 46.71% in hidden FAST and 25.25% in hidden CONTROLLED. State persistence to the next offensive possession: FAST 94.59%, CONTROLLED 94.73%. Chosen fit converged after 278 iterations. Hidden labels describe duration patterns, not observed coaching intent.

**Real forecast:** Game 6476320 (2025-11-03), period 1, target possession 7: after NORMAL, NORMAL, LONG, hidden P(FAST) was 15.57%; observable P(next QUICK) was 29.36% (usual-rate baseline 33.50%). The prediction was not QUICK; the target lasted 2 seconds (QUICK).

| Held-out measure | HMM | Training-rate baseline |
|---|---:|---:|
| Accuracy (higher is better) | 72.69% | 72.69% |
| Brier error (lower is better) | 0.2003 | 0.2023 |

HMM minus baseline: accuracy +0.00 percentage points; Brier -0.0021. Both classify QUICK at p ≥ 0.5.

**Confidence:** 95% game-bootstrap interval for HMM minus baseline Brier: [-0.0042, -0.0002]. This interval excludes zero in these held-out games. HMM Brier across games ranged 0.1189–0.2495; sample SD 0.0266. The interval holds fitted models fixed and excludes training uncertainty; it is not a confidence interval for an individual possession.

**Practical takeaway:** The HMM had lower held-out Brier error. Use its forecast as a modest adjustment to the usual team rate, with the game-to-game uncertainty below in mind. Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.
