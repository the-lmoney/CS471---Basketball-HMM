# New Mexico | Air Force opponent scout

Training: 2024-11-04 to 2025-03-23; 35 usable games, 2,520 possessions. Held out: 2025-11-05 to 2026-04-02; 37 usable games, 2,567 possessions, 2,387 scored next-possession targets. Excluded source rows: 51 train / 56 test.

**Usual QUICK rate:** 41.94% in training; 38.79% among held-out targets. QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.

**Fitted tempo pattern:** QUICK emission 56.49% in hidden FAST and 32.87% in hidden CONTROLLED. State persistence to the next offensive possession: FAST 88.37%, CONTROLLED 91.42%. Chosen fit converged after 258 iterations. Hidden labels describe duration patterns, not observed coaching intent.

**Real forecast:** Game 6476646 (2025-11-05), period 1, target possession 8: after LONG, LONG, NORMAL, hidden P(FAST) was 11.27%; observable P(next QUICK) was 37.02% (usual-rate baseline 41.94%). The prediction was not QUICK; the target lasted 4 seconds (QUICK).

| Held-out measure | HMM | Training-rate baseline |
|---|---:|---:|
| Accuracy (higher is better) | 61.37% | 61.21% |
| Brier error (lower is better) | 0.2372 | 0.2384 |

HMM minus baseline: accuracy +0.17 percentage points; Brier -0.0012. Both classify QUICK at p ≥ 0.5.

**Confidence:** 95% game-bootstrap interval for HMM minus baseline Brier: [-0.0025, +0.0000]. It crosses zero: the measured difference is uncertain across games. HMM Brier across games ranged 0.2111–0.2599; sample SD 0.0108. The interval holds fitted models fixed and excludes training uncertainty; it is not a confidence interval for an individual possession.

**Practical takeaway:** The HMM had lower held-out Brier error. Use its forecast as a modest adjustment to the usual team rate, with the game-to-game uncertainty below in mind. Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.
