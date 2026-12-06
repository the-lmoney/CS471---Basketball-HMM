# Wyoming | Air Force opponent scout

Training: 2024-11-04 to 2025-03-12; 32 usable games, 2,096 possessions. Held out: 2025-11-03 to 2026-03-17; 32 usable games, 2,136 possessions, 1,981 scored next-possession targets. Excluded source rows: 35 train / 50 test.

**Usual QUICK rate:** 23.66% in training; 29.18% among held-out targets. QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.

**Fitted tempo pattern:** QUICK emission 49.02% in hidden FAST and 16.14% in hidden CONTROLLED. State persistence to the next offensive possession: FAST 94.86%, CONTROLLED 98.19%. Chosen fit converged after 173 iterations. Hidden labels describe duration patterns, not observed coaching intent.

**Real forecast:** Game 6480401 (2025-11-03), period 1, target possession 7: after NORMAL, NORMAL, NORMAL, hidden P(FAST) was 29.59%; observable P(next QUICK) was 25.79% (usual-rate baseline 23.66%). The prediction was not QUICK; the target lasted 5 seconds (QUICK).

| Held-out measure | HMM | Training-rate baseline |
|---|---:|---:|
| Accuracy (higher is better) | 70.82% | 70.82% |
| Brier error (lower is better) | 0.2064 | 0.2097 |

HMM minus baseline: accuracy +0.00 percentage points; Brier -0.0033. Both classify QUICK at p ≥ 0.5.

**Confidence:** 95% game-bootstrap interval for HMM minus baseline Brier: [-0.0081, +0.0009]. It crosses zero: the measured difference is uncertain across games. HMM Brier across games ranged 0.1216–0.2739; sample SD 0.0386. The interval holds fitted models fixed and excludes training uncertainty; it is not a confidence interval for an individual possession.

**Practical takeaway:** The HMM had lower held-out Brier error. Use its forecast as a modest adjustment to the usual team rate, with the game-to-game uncertainty below in mind. Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.
