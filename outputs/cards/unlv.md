# UNLV | Air Force opponent scout

Training: 2024-11-04 to 2025-03-13; 33 usable games, 2,146 possessions. Held out: 2025-11-04 to 2026-03-22; 35 usable games, 2,466 possessions, 2,307 scored next-possession targets. Excluded source rows: 40 train / 45 test.

**Usual QUICK rate:** 30.52% in training; 35.28% among held-out targets. QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.

**Fitted tempo pattern:** QUICK emission 36.74% in hidden FAST and 11.94% in hidden CONTROLLED. State persistence to the next offensive possession: FAST 94.69%, CONTROLLED 80.56%. Chosen fit converged after 693 iterations. Hidden labels describe duration patterns, not observed coaching intent.

**Real forecast:** Game 6459434 (2025-11-04), period 1, target possession 8: after NORMAL, LONG, QUICK, hidden P(FAST) was 80.52%; observable P(next QUICK) was 31.79% (usual-rate baseline 30.52%). The prediction was not QUICK; the target lasted 1 seconds (QUICK).

| Held-out measure | HMM | Training-rate baseline |
|---|---:|---:|
| Accuracy (higher is better) | 64.72% | 64.72% |
| Brier error (lower is better) | 0.2297 | 0.2306 |

HMM minus baseline: accuracy +0.00 percentage points; Brier -0.0010. Both classify QUICK at p ≥ 0.5.

**Confidence:** 95% game-bootstrap interval for HMM minus baseline Brier: [-0.0024, +0.0003]. It crosses zero: the measured difference is uncertain across games. HMM Brier across games ranged 0.1655–0.2912; sample SD 0.0270. The interval holds fitted models fixed and excludes training uncertainty; it is not a confidence interval for an individual possession.

**Practical takeaway:** The HMM had lower held-out Brier error. Use its forecast as a modest adjustment to the usual team rate, with the game-to-game uncertainty below in mind. Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.
