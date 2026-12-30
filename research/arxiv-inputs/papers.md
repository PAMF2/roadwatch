# Papers opened (arXiv, 2022 to 2026) and what to do with each

Written 2026-12-30. Search: arXiv API (`search.sh`, `search2.sh`, 42 queries, hits in `raw/hits.txt`); many strict
queries returned nothing. "Opened" = abstract fetched through the API and the HTML full text fetched from
`arxiv.org/html/ID` (`fetch.py`, copies in `raw/ID.abs.txt`, `raw/ID.html.txt`). I read the abstract and searched
the full text for method and result passages; I did **not** read any paper end to end. Where the HTML page did
not exist the entry says "abstract only". "Numbers" are the paper's own claims, copied, not checked.
Papers already in the scout's `techniques.md` (2412.10892, 2112.09792, 2406.15283, 2407.11477, 2604.20122,
2401.11235 ...) are not repeated. Verdict = can it run here today (CPU, 2 threads, 5-minute loops, 30 days).

## A. Traffic incidents and anomalies

1. **2402.18167** Decentralised Traffic Incident Detection via Network Lasso (2024). Read: abstract, data and
   results passages.
   - Method: classic one-class / SVM-type detectors per traffic region, coupled by a network-lasso penalty so that
     similar regions share parameters (instead of federated neural networks).
   - Data: PeMS District 3, 5-minute flow, speed, occupancy (the same kind of data as ours).
   - Numbers: results "filtered by 10% FAR"; local one-class SVM "fail to meet 10% FAR in most attempts"; the
     table values were not captured by my text extraction.
   - Verdict: runs on CPU, **not built**. A 10% false-alarm rate per step is about 29 alarms per station per
     day; nothing is shown in our region (1 per day to 1 per month).
2. **2408.00996** IncidentNet (2024). Read: abstract, dataset passages.
   - Method: TabNet on per-vehicle (microscopic) features from cameras at intersections; simulated incidents.
   - Numbers: detection rate 98%, false-alarm rate under 7%, 197 s mean time to detect, simulated urban grid.
   - Verdict: **no**. Needs travel times of re-identified vehicles; loops give none. Simulation only.
3. **2409.07839** FPMT, semi-supervised incident detection (2024). Abstract only (no HTML page).
   - Method: MixText-style semi-supervised training, GAN to balance classes, mix-up in hidden space.
   - Numbers: none in the abstract part I read.
   - Verdict: **no** today (GAN + network training without GPU); semi-supervision is the "next" agent's area.
4. **2403.01147** Hybrid GAN + Transformer incident detection (2024). Abstract only.
   - Method: GAN oversampling of incidents, Transformer classifier; four real datasets.
   - Verdict: **no** today; class imbalance is handled here by thresholds at a fixed false-alarm rate, not by
     oversampling.
5. **2510.00460** Robust Spatiotemporally Contiguous Anomaly Detection Using Tensor Decomposition (2025).
   Abstract only.
   - Method: unsupervised split of a space-time tensor into a low-rank normal part and an anomaly part that is
     forced to be contiguous in space and time; gives a statistical confidence for the anomaly.
   - Verdict: the full solver is batch (needs the whole day, not causal). **Built in a cheap causal form**
     (group R, `arx.lowrank_fit` / `arx.lowrank_online`): per station, slot median + 3 principal day shapes,
     today's coefficients fitted online, residual as input.
6. **2504.02245** Traffic Flow Data Completion and Anomaly Diagnosis via Sparse and Low-Rank Tensor
   Optimization, TSLTO (2025). Read: abstract, method summary, data and evaluation passages.
   - Method: Tucker low-rank tensor + sparse tensor (anomalies) + continuity terms, solved by a proximal method.
   - Data / numbers: Guangzhou speeds, 214 segments x 144 slots x 61 days; anomalies scored by precision,
     recall, F1 on space-time overlap, on **injected** anomalies (table values not captured).
   - Verdict: same as 5: batch, anomalies injected, no false-alarm budget. Its low-rank + sparse reading of
     "recurrent + non-recurrent" is what group R implements causally.
7. **2303.12238** DG-Trans, incident impact prediction (2023). Read: abstract, data and results passages.
   - Method: graph transformer that finds the affected sub-graph and predicts duration and length of impact.
   - Data / numbers: PeMS loop speed and occupancy, 5 minutes, one month (Sept 2019), incidents of 30 min or
     more; about 10% better than STTN on duration.
   - Verdict: **no** (network, GPU, and it starts from a known incident). Taken from it: impact = a slow zone
     growing upstream of the place; turned into the shock-wave inputs (group S).
8. **2602.02528** Incident-Guided Spatiotemporal Traffic Forecasting, IGSTGNN (2026). Read: abstract, data and
   results passages.
   - Method: forecasting network with an incident-context module and a decaying incident-impact module.
   - Data / numbers: XTraffic 2023 mainline sensors (Alameda, Contra Costa, Orange); average MAE 5.65% lower
     than the second-best model on Alameda.
   - Verdict: **no**: needs the incident as an input, so it is not a detector; GPU.
9. **2502.01391** Learning Traffic Anomalies from Generative Models on Real-Time Observations (2025). Read:
   abstract, introduction.
   - Method: graph + LSTM GAN on a per-minute flow measure from 42 cameras (Gothenburg); anomaly = generator
     or discriminator disagreement.
   - Numbers: abstract says high precision and low false-positive rate; no figure captured.
   - Verdict: **no** today; forecasting-surprise scores are covered by the Chronos test of another agent.
10. **2505.02613** Lane-Wise Highway Anomaly Detection (2025). Read: abstract, dataset and results passages.
    - Method: three branches (rules, isolation-forest type model, deep model) on lane-wise count, occupancy,
      truck share from cameras.
    - Numbers: 73,139 normal and 341 anomalous lane samples; deep branch F1 0.84, 0.851 with rules, full system
      accuracy 0.9787.
    - Verdict: runs on CPU, **not built**: the base already tested lane spreads (no gain on its sealed test).
11. **2602.22019** Capacity drop accounting for microscopic vehicle interaction effects (2026). Read: abstract,
    introduction.
    - Method: analytical model of queue discharge flow below capacity (voids left by hesitant vehicles),
      validated on trajectories.
    - Verdict: not a detector. Used as the reason for the inputs "flow relative to capacity at the head of a
      queue" and "flow below the station's own flow-occupancy curve" (groups Q, S).

## B. Change points and false-alarm budgets

12. **2611.03230** Bagel: Fast Bayesian Online Changepoint Detection for Linear Models via Posterior Merging
    (2026). Read: abstract, merging and prior passages.
    - Method: exact run-length posterior for regression models (mean, slope, seasonal terms); cost kept
      constant by merging neighbouring change times rather than pruning.
    - Numbers: simulated data and Azure LLM traces; no figure captured.
    - Verdict: **built in the plain form** (`arx._bocpd`: Gaussian mean change, constant hazard, run length
      truncated at 36 steps, which makes merging unnecessary): inputs `H_bo_*`.
13. **2607.15423** Sequential Control of False Positives in Online Change Point Detection (2026). Read:
    abstract, introduction.
    - Method: defines the sequential family-wise error rate = probability of at least one false alarm inside a
      moving window; thresholds calibrated by simulation under no change; Bonferroni is too conservative
      because tests of neighbouring steps are dependent.
    - Verdict: this **is** our budget ("1 false alarm per station per week"). We have real no-change data, so
      the calibration is empirical (the base's `Ev.choose`). Its point that the threshold must be calibrated on
      the alarm process, not per step, is why the drift test (T) calibrates on alarm starts.
14. **2310.18611** Sequential Kalman filter for fast online changepoint detection (2023). Read: abstract,
    contributions.
    - Method: change-point posterior for temporally correlated series by stitching Kalman filters, linear cost.
    - Verdict: runs on CPU; **not built** (time). The CUSUM with a frozen EWMA baseline (`arx._cusum`) is the
      cheap stand-in for "correlated baseline + change".
15. **2402.10291** KCUSUM (2024). Read: abstract, algorithm passages.
    - Method: CUSUM on a kernel two-sample (MMD) statistic against reference samples; no distribution needed.
    - Verdict: CPU, but cost grows with the reference sample per step and station; **not built**. The classic
      CUSUM and a two-window mean-shift statistic were built (group H).
16. **2309.16171** Distributionally Robust Quickest Change Detection using Wasserstein Uncertainty Sets (2023).
    Read: abstract, method passages.
    - Method: CUSUM on the likelihood ratio against the least favourable post-change distribution inside a
      Wasserstein ball around a few labelled post-change samples.
    - Verdict: CPU; **not built**. Our labelled post-change samples are noisy (62% of collisions show a sign);
      the booster on CUSUM inputs is the learned version.
17. **2208.04651** Sensitivity of principal components to system changes in the presence of non-stationarity
    (2022). Read: abstract, introduction.
    - Method: simulation study; when the system has several normal states, knowing the state makes change
      detection on every principal component more sensitive.
    - Verdict: supports estimating "which kind of day is today" online (the day-level coefficient of group R)
      and ranking scores within a traffic state (transform T).

## C. Top-heavy losses and noisy labels

18. **2203.00176** When AUC meets DRO: Optimizing Partial AUC (2022). Read: abstract, formulation passages.
    - Method: for each positive, the loss over negatives is a distributionally robust mean: CVaR (only the
      top-ranked negatives count: exact partial AUC) or KL (soft weights exp(loss / lambda)).
    - Verdict: CPU as a boosting objective if a library with custom losses is present (candidate L).
19. **2203.01505** Large-scale Optimization of Partial AUC in a Range of False Positive Rates (2022). Read:
    abstract, introduction, conclusion.
    - Method: partial AUC between two false-positive rates as a difference-of-convex program, approximate
      gradient method with sampled positives and negatives.
    - Verdict: same family as 18; one of the two is enough.
20. **2502.11570** tapAUC, approximated partial AUC loss for trustworthy anomaly detection (2025). Read:
    abstract.
    - Numbers: true-positive rate 92.52% at false-positive rate 20.43%, mean of 6 datasets.
    - Verdict: **no**: it optimises the opposite corner (no missed anomaly, many false alarms).
21. **2402.04398** Learning under Temporal Label Noise (2024). Read: abstract, introduction, assumptions.
    - Method: label noise rate is a function of time; the function is estimated with the classifier and used in
      a forward-corrected loss.
    - Verdict: CPU in principle (noise as a function of minutes from the recorded crash time). **Not built**:
      onset and multiple-instance labels are another agent's task.
22. **2501.11959** Noise-Resilient Point-wise Anomaly Detection Using Weak Segment Labels, NRdetector (2025).
    Read: abstract, method summary.
    - Method: confidence-based sample selection, segment-level loss with smoothness, then point-level detection.
    - Verdict: neural, and the idea (window label, point unknown) is the multiple-instance test of another
      agent. **Not built.**

## What was built from these (see `results.md`)

| group | from | function in `arx.py` |
|---|---|---|
| Q fundamental diagram, capacity drop | 11, classic traffic flow theory | `station_constants`, `group_Q` |
| H change point (CUSUM, two-window, Bayesian online) | 12, 14, 15, 16 | `group_H` |
| S shock wave / head of queue | 7, classic shock-wave theory | `group_S` |
| R recurrent part removed (recurrence share, low-rank day model online) | 5, 6, 17 | `group_R_recur`, `lowrank_fit`, `lowrank_online` |
| T threshold drift (state-conditional rank, budget tracker) | 13, 17 | `state_rank`, `budget_tracker` |
| L top-heavy loss | 18, 19 | see `results.md` |
