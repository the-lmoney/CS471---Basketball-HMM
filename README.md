# Air Force Opponent Tempo Intelligence Agent

CS471 core checkpoint: a fixed HMM estimates FAST/CONTROLLED opponent tempo and predicts the next QUICK possession. Categories: QUICK 1–12 seconds, NORMAL 13–22, LONG 23–60. Examples are synthetic; team names are display-only. The **MODEL-IMPLIED DEMO REFERENCE** is 0.35: forecasts at least 0.45 are HIGH QUICK-RISK, at most 0.25 are LOW QUICK-RISK, otherwise NEAR BASELINE.

## Setup and execute

Use Python **3.10+** and Git. No extra packages or data are needed. This private repository requires GitHub access. For a new checkout:

```bash
git clone https://github.com/the-lmoney/CS471---Basketball-HMM.git
cd CS471---Basketball-HMM
```

From the project folder, run (use `python3` if that is your Python command):

```bash
python -m tempo_scout demo --team "UC Davis" --sequence QUICK,NORMAL,LONG,QUICK
python -m tempo_scout demo --team "Nevada" --sequence QUICK,QUICK,QUICK
python -m tempo_scout demo --team "Wyoming" --sequence LONG,LONG,LONG
python -m unittest discover -s tests -v
```

Verified: **30 tests passed, 0 failed**. First QUICK gives FAST = 6/7 and next QUICK = 16/35, checking conditioning and forecasting; QUICK,NORMAL gives FAST = 5/7, checking transition timing. Final next-QUICK forecasts: UC Davis **0.424662**, Nevada **0.485195**, Wyoming **0.214805**. Edit `tempo_scout/hmm.py` for the model, `scouting.py` for alerts, `__main__.py` for the CLI, and `tests/test_hmm.py` for checks.

## Limitations

This is a historical duration experiment, not a validated forecast for the 2026–27 roster. The frozen SportsDataverse assets provide 291 distinct training games (2024-11-04 through 2025-03-23) and 289 held-out games (2025-11-03 through 2026-04-02), with 31–35 training and 31–37 held-out games per school. Both cohort offenses share a game's split. The cleaned data contain 22,193 training and 22,835 held-out possessions; only 21,213 held-out next-possession targets are scored because each contiguous segment needs an initial context possession. These are available-source coverage counts, not independent proof that every scheduled game was captured. No coverage gaps were filled with synthetic data.

Cleaning excluded 961 source possessions: 767 zero-duration, 41 over 60 seconds, and 153 ambiguous durations. The independent clock reconstruction of all 45,989 cohort possession records found those 153 discrepancies at halftime/overtime openings, where source elapsed time carried seconds from the preceding period. Missing and duplicate possession-row counts were zero in these assets; duplicate same-clock play events are not additional possessions. Examples preserve offensive rebounds within the same possession and free throws at the same clock. Validation used the published event-level play-by-play and original event descriptions; direct NCAA pages could not be independently accessed. Invalid rows of either offense and numbering gaps break episodes. These conservative exclusions can remove real unusual possessions and alter the duration distribution.

All ten selected fits and all 30 seeded restarts reached the training convergence tolerance; selected fits took 93–693 iterations. Three restarts and convergence do not guarantee a global optimum or identifiable tactical states. QUICK-emission separation was 0.125–0.410, above the declared 0.10 weak-separation flag, but FAST simply names the latent state with greater QUICK emission. It is not ground-truth coaching intent. Two stationary categorical states omit opponent strength, lineup, score, shot clock, foul context, fatigue and roster changes. Held-out target QUICK prevalence differed from each team's training rate by as much as -7.08 percentage points (Grand Canyon) and +5.72 points (Hawaiʻi).

On identical held-out targets, pooled HMM Brier error was 0.216056 versus 0.217126 for the training-rate baseline; accuracy was 68.2695% versus 68.2506%. HMM Brier was lower for eight schools, while Nevada and UC Davis favored the baseline. Accuracy tied for nine schools. At the required 0.5 classification cutoff the HMM identified only 6 of 6,735 QUICK targets, so the majority-class accuracy must not be read as effective QUICK detection. Across 289 game clusters the HMM won Brier on 160 games and lost on 129. The 1,000-replicate paired game-bootstrap 95% interval for HMM-minus-baseline Brier was [-0.001680, -0.000484]; seven of ten team intervals crossed zero. These intervals hold fitted parameters fixed, omit training uncertainty, and are not confidence intervals for individual possessions or guarantees for another season.

For one identifiable miss, Grand Canyon game 6429294 on 2025-11-03, period 1, the model had observed one LONG possession and assigned 0.367332 to the next QUICK outcome. Target possession 3 lasted 12 seconds. Neither intended tempo nor the occurrence of a press is labeled in these inputs, so pressure effectiveness remains a question for film review rather than a causal conclusion. Hidden P(FAST) and observable P(next QUICK) must be interpreted separately. The synthetic demo's fixed 0.35 reference and alert cutoffs apply only to that demo.

## Document work here

**the-lmoney (HMM/CLI):** HMM: Defined FAST/CONTROLLED states and QUICK/NORMAL/LONG observations using the approved fixed probabilities; validated dimensions, ranges, and probability sums.
Filtering: Updated state beliefs after each observation, normalized them, and applied transitions only between observations.
Forecasting: Applied one additional transition, then combined QUICK emission probabilities to predict the next possession. 

**SeniAkinola (verification/docs):** Alerts: Compared forecasts against the model-implied 0.35 reference: HIGH at ≥0.45, LOW at ≤0.25, otherwise NEAR BASELINE.
CLI: Added team/sequence arguments, readable probability tables, synthetic-data labels, final interpretations, and clear input errors.

**Challenges:** The main challenges were updating the model’s probabilities in the correct order, checking our calculations against independently calculated answers, handling invalid inputs without crashing, and making sure rounding did not cause incorrect alerts near the cutoff values.

 **Remaining checkpoint work and next responsibilities:** To complete our final project, we still need to move beyond the basic Hidden Markov Model (HMM) demonstration and implement it using real basketball data. This includes collecting and cleaning historical possession data for all ten Mountain West teams, training the HMM to recognize different offensive tempos, and testing how accurately it predicts the next possession. We also need to compare our predictions against each team's average pace using Brier scores to measure accuracy. Finally, we plan to create clear scouting reports that show each team's tempo patterns, predictions, and useful insights for Air Force coaches.

## AI assistance

Both Lucas and Seni collabored on this project for both design and implementation. We heavily leveraged Codex as well to assist us throughout the project. We would explain the conceptuals of what we needed and Codex would build out the implementation of our ideas. We also leveraged Codex for assistance with the ReadMe file, unit testing, and more.
