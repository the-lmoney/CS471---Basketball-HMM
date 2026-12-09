# UC Davis | Air Force opponent scout

Training: 2024-11-05 to 2025-03-12; 32 usable games, 2,179 possessions. Held out: 2025-11-03 to 2026-03-12; 33 usable games, 2,340 possessions, 2,167 scored next-possession targets. Excluded source rows: 35 train / 60 test.

**Usual QUICK rate:** 32.91% in training; 34.79% among held-out targets. QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.

**Fitted tempo pattern:** QUICK emission 42.31% in hidden FAST and 23.25% in hidden CONTROLLED. State persistence to the next offensive possession: FAST 97.46%, CONTROLLED 97.87%. Chosen fit converged after 147 iterations. Hidden labels describe duration patterns, not observed coaching intent.

**Real forecast:** Game 6468717 (2025-11-03), period 1, target possession 7: after LONG, QUICK, LONG, hidden P(FAST) was 31.31%; observable P(next QUICK) was 29.34% (usual-rate baseline 32.91%). The prediction was not QUICK; the target lasted 13 seconds (not QUICK).

| Held-out measure | HMM | Training-rate baseline |
|---|---:|---:|
| Accuracy (higher is better) | 65.21% | 65.21% |
| Brier error (lower is better) | 0.2275 | 0.2272 |

HMM minus baseline: accuracy +0.00 percentage points; Brier +0.0003. Both classify QUICK at p ≥ 0.5.

**Confidence:** 95% game-bootstrap interval for HMM minus baseline Brier: [-0.0015, +0.0021]. It crosses zero: the measured difference is uncertain across games. HMM Brier across games ranged 0.1772–0.2720; sample SD 0.0246. The interval holds fitted models fixed and excludes training uncertainty; it is not a confidence interval for an individual possession.

**Practical takeaway:** The usual team QUICK rate was more dependable by held-out Brier score. Start scouting from that rate; use HMM changes only as a prompt for film review. Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.
