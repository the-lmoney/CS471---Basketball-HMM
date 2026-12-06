# Nevada | Air Force opponent scout

Training: 2024-11-04 to 2025-03-13; 33 usable games, 2,126 possessions. Held out: 2025-11-04 to 2026-03-25; 37 usable games, 2,474 possessions, 2,297 scored next-possession targets. Excluded source rows: 49 train / 56 test.

**Usual QUICK rate:** 29.26% in training; 33.04% among held-out targets. QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.

**Fitted tempo pattern:** QUICK emission 39.29% in hidden FAST and 24.47% in hidden CONTROLLED. State persistence to the next offensive possession: FAST 90.29%, CONTROLLED 97.36%. Chosen fit converged after 686 iterations. Hidden labels describe duration patterns, not observed coaching intent.

**Real forecast:** Game 6465387 (2025-11-04), period 1, target possession 7: after NORMAL, NORMAL, NORMAL, hidden P(FAST) was 54.97%; observable P(next QUICK) was 32.01% (usual-rate baseline 29.26%). The prediction was not QUICK; the target lasted 26 seconds (not QUICK).

| Held-out measure | HMM | Training-rate baseline |
|---|---:|---:|
| Accuracy (higher is better) | 66.96% | 66.96% |
| Brier error (lower is better) | 0.2230 | 0.2227 |

HMM minus baseline: accuracy +0.00 percentage points; Brier +0.0004. Both classify QUICK at p ≥ 0.5.

**Confidence:** 95% game-bootstrap interval for HMM minus baseline Brier: [-0.0008, +0.0014]. It crosses zero: the measured difference is uncertain across games. HMM Brier across games ranged 0.1705–0.2775; sample SD 0.0284. The interval holds fitted models fixed and excludes training uncertainty; it is not a confidence interval for an individual possession.

**Practical takeaway:** The usual team QUICK rate was more dependable by held-out Brier score. Start scouting from that rate; use HMM changes only as a prompt for film review. Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.
