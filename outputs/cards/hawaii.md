# Hawaiʻi | Air Force opponent scout

Training: 2024-11-09 to 2025-03-08; 31 usable games, 2,038 possessions. Held out: 2025-11-04 to 2026-03-19; 33 usable games, 2,337 possessions, 2,175 scored next-possession targets. Excluded source rows: 50 train / 54 test.

**Usual QUICK rate:** 26.69% in training; 32.41% among held-out targets. QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.

**Fitted tempo pattern:** QUICK emission 33.25% in hidden FAST and 20.76% in hidden CONTROLLED. State persistence to the next offensive possession: FAST 99.96%, CONTROLLED 98.57%. Chosen fit converged after 298 iterations. Hidden labels describe duration patterns, not observed coaching intent.

**Real forecast:** Game 6464124 (2025-11-04), period 1, target possession 7: after NORMAL, NORMAL, QUICK, hidden P(FAST) was 61.10%; observable P(next QUICK) was 28.46% (usual-rate baseline 26.69%). The prediction was not QUICK; the target lasted 32 seconds (not QUICK).

| Held-out measure | HMM | Training-rate baseline |
|---|---:|---:|
| Accuracy (higher is better) | 67.59% | 67.59% |
| Brier error (lower is better) | 0.2215 | 0.2223 |

HMM minus baseline: accuracy +0.00 percentage points; Brier -0.0009. Both classify QUICK at p ≥ 0.5.

**Confidence:** 95% game-bootstrap interval for HMM minus baseline Brier: [-0.0020, +0.0001]. It crosses zero: the measured difference is uncertain across games. HMM Brier across games ranged 0.1622–0.2631; sample SD 0.0244. The interval holds fitted models fixed and excludes training uncertainty; it is not a confidence interval for an individual possession.

**Practical takeaway:** The HMM had lower held-out Brier error. Use its forecast as a modest adjustment to the usual team rate, with the game-to-game uncertainty below in mind. Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.
