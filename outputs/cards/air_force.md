# Air Force | Air Force self-scout

Training: 2024-11-04 to 2025-03-12; 32 usable games, 2,053 possessions. Held out: 2025-11-03 to 2026-03-11; 32 usable games, 2,129 possessions, 1,987 scored next-possession targets. Excluded source rows: 44 train / 46 test.

**Usual QUICK rate:** 23.53% in training; 26.42% among held-out targets. QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.

**Fitted tempo pattern:** QUICK emission 39.88% in hidden FAST and 16.42% in hidden CONTROLLED. State persistence to the next offensive possession: FAST 59.13%, CONTROLLED 82.85%. Chosen fit converged after 93 iterations. Hidden labels describe duration patterns, not observed coaching intent.

**Real forecast:** Game 6458736 (2025-11-03), period 1, target possession 7: after LONG, QUICK, QUICK, hidden P(FAST) was 59.54%; observable P(next QUICK) was 26.30% (usual-rate baseline 23.53%). The prediction was not QUICK; the target lasted 21 seconds (not QUICK).

| Held-out measure | HMM | Training-rate baseline |
|---|---:|---:|
| Accuracy (higher is better) | 73.58% | 73.58% |
| Brier error (lower is better) | 0.1942 | 0.1952 |

HMM minus baseline: accuracy +0.00 percentage points; Brier -0.0010. Both classify QUICK at p ≥ 0.5.

**Confidence:** 95% game-bootstrap interval for HMM minus baseline Brier: [-0.0017, -0.0004]. This interval excludes zero in these held-out games. HMM Brier across games ranged 0.1277–0.2775; sample SD 0.0396. The interval holds fitted models fixed and excludes training uncertainty; it is not a confidence interval for an individual possession.

**Practical takeaway:** The HMM had lower held-out Brier error. Use its forecast as a modest adjustment to the usual team rate, with the game-to-game uncertainty below in mind. Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.
