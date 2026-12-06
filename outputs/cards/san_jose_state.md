# San José State | Air Force opponent scout

Training: 2024-11-04 to 2025-03-19; 35 usable games, 2,337 possessions. Held out: 2025-11-03 to 2026-03-12; 33 usable games, 2,153 possessions, 1,995 scored next-possession targets. Excluded source rows: 42 train / 43 test.

**Usual QUICK rate:** 27.86% in training; 25.51% among held-out targets. QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.

**Fitted tempo pattern:** QUICK emission 38.65% in hidden FAST and 22.31% in hidden CONTROLLED. State persistence to the next offensive possession: FAST 97.29%, CONTROLLED 98.12%. Chosen fit converged after 206 iterations. Hidden labels describe duration patterns, not observed coaching intent.

**Real forecast:** Game 6464545 (2025-11-03), period 1, target possession 7: after LONG, NORMAL, LONG, hidden P(FAST) was 14.63%; observable P(next QUICK) was 24.90% (usual-rate baseline 27.86%). The prediction was not QUICK; the target lasted 18 seconds (not QUICK).

| Held-out measure | HMM | Training-rate baseline |
|---|---:|---:|
| Accuracy (higher is better) | 74.49% | 74.49% |
| Brier error (lower is better) | 0.1902 | 0.1906 |

HMM minus baseline: accuracy +0.00 percentage points; Brier -0.0004. Both classify QUICK at p ≥ 0.5.

**Confidence:** 95% game-bootstrap interval for HMM minus baseline Brier: [-0.0023, +0.0010]. It crosses zero: the measured difference is uncertain across games. HMM Brier across games ranged 0.1304–0.2780; sample SD 0.0315. The interval holds fitted models fixed and excludes training uncertainty; it is not a confidence interval for an individual possession.

**Practical takeaway:** The HMM had lower held-out Brier error. Use its forecast as a modest adjustment to the usual team rate, with the game-to-game uncertainty below in mind. Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.
