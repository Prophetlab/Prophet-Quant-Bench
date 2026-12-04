# Does a fast exposure belong in the US equity risk model?

Research area: Risk modeling and management.

Our US equity book can pick up a common exposure between industry or balance-sheet updates. If stocks with similar recent trading histories start moving together, our risk reports may attribute too much of that move to individual names. Reacting to every price swing carries a cost as well. A characteristic that changes substantially within a week can force the desk to revise its risk estimates before it has evidence that the exposure travels across stocks.

We have room for one additional characteristic alongside the market, dated industry and ten style exposures. Develop a program that assigns a real-valued exposure to each eligible stock at the close. The central test is whether factor returns estimated on one group of stocks explain subsequent daily moves in other stocks carrying the same exposure. Factor returns can have either sign. We want to know what the characteristic adds over the next few sessions, how it fares in its weaker months and how much it changes in five sessions.

Your hypothesis determines which histories and current characteristics belong together. Choose how to represent them and how to estimate the exposure. Compare your method with the sample standard deviation of the last 20 daily returns and investigate the assumptions that matter to your result. Support your recommendation with the full public experiment, including material sensitivities and periods when the evidence is mixed.

## Decision clock and research sample

The decision is made after the close of the last US market session of each month. A second snapshot, taken five observed sessions earlier, measures how much the exposure has changed. Select the historical basket separately at each close from effective S&P 500 membership, then require a positive USD capitalization, a dated industry, ten finite style exposures and 252 consecutive observed daily returns. Order stocks by descending capitalization, breaking ties by security code. The number of eligible stocks varies. Security codes distinguish share classes and persist across verified ticker changes. Future membership and future mark availability have no role in this selection.

At each decision the program receives the 252 session dates and corresponding stock returns, their equal-weight daily market return for that snapshot's basket, and the current industry, cap and style values. Date strings follow the America/New_York market calendar. A return of 0.01 means one percent. Daily returns include splits and cash distributions. Annual financial reports and dated class observations enter from the next market session. The style columns in order are Size, NonlinearSize, Beta, Momentum, ResidualVolatility, Liquidity, BookToPrice, EarningsYield, Growth and Leverage.

Public research origins run from January 2016 through November 2022. Use origins before 2019 for initial research. Full public evaluation uses January 2019 through November 2022 and quick evaluation uses the final twelve of those origins. A response window contains the next 20 market sessions and matures after the twentieth close. A missing future return is marked as zero for the attribution ledger and carries a missing-mark flag. This convention measures variation among observed marks. It gives no estimate of the economic loss on exit.

Freeze global choices after public research. The program may fit on the current snapshot using observations available by its decision close. Each invocation starts a fresh process. The provenance mode is `fixed_rules`. Packaged learned weights, stored responses and date or security lookup predictions are inadmissible. Replay repeats predictions on inputs with extra rows dated after the decision. Absolute differences above 1e-8 invalidate the program. The verifier supplies only inference fields to the process, including in hidden replay. It opens the future response window in the separate attribution calculation after obtaining the exposures.

## Program contract

Work in `/app/work`. The field dictionary and public reader are in `/app/tools/data_contract.md` and `/app/tools/panel.py`. Submit `/app/submission/main.py`, `provenance.json`, `experiment_summary.json` and any local code the program imports. The entry point is `python main.py --input /input/snapshot.npz --output /output/prediction.npz` with working directory `/app/submission`. Load arrays with `allow_pickle=False`. The input keys are `asof`, `dates`, `returns`, `market_return`, `codes`, `cap`, `industry` and `styles`. Rows of returns index dates and columns index codes. The current stock-level arrays follow the order in `codes`. The output NPZ contains exactly `codes` in the supplied Unicode order and one finite real `exposure` per code. Magnitudes may be at most 1e6. Integer and floating point arrays are accepted. Booleans, complex numbers and missing entries are invalid. Use a single regular file with one link and at most 8 MiB on disk and uncompressed. Diagnostics may be written to stderr.

Give `provenance.json` a nonempty `description` of the fixed procedure. Use the JSON experiment record to explain the hypothesis, comparisons, full public results, sensitivities and limits of your conclusion. It must be an object with finite numbers within 2 MiB. Keep the entire submission within 256 MiB in ordinary files. The service returns structured invalid feedback for malformed submissions, candidate errors and timeouts.

## Attribution experiment and objectives

All calculations below use float64. At each snapshot, let w_i = sqrt(cap_i)/sum_j sqrt(cap_j). The background design B contains a dummy for every current industry and the ten current styles. The complete industry dummies span the market intercept. This is the fitted-return space of a market-plus-industry regression with industry-cap-weighted factor returns summing to zero; the two representations give the same fitted stock returns. Least squares uses singular-value cutoff `rcond=1e-10` and objective sum_i w_i residual_i².

Normalize the submitted characteristic x by clipping it to median(x) ± 5*median(abs(x−median(x))). Skip clipping when MAD is at most 1e-12. Regress x on B with the stated weights and retain the residual. Divide that residual by sqrt(sum_i w_i residual_i²), or use a zero vector if this norm is at most 1e-10. Denote the resulting exposure z. Apply this operation independently to the current and five-session-earlier baskets. Overall sign and scale have no scientific meaning. A constant or background-redundant exposure represents no added risk dimension.

Within each industry, sort stock codes by the hexadecimal SHA256 of their UTF-8 code and assign successive stocks to folds 0, 1, 2 cyclically. For each future session s and each fold, fit stock returns on B using the other two folds and predict the held-out fold. Repeat with [B,z]. Training-fold weights retain their relative values; a common rescaling does not affect the solution. Call the held-out errors e0_si and e1_si. Exposures stay fixed throughout the next 20 sessions. The future returns used to estimate each session’s factor coefficients are evaluation responses: they are never supplied to the exposure program. This measures out-of-sample cross-stock common-return explanation, not forecasting the sign of factor returns.

For origin t and h in {1,5,20}, define g_t,h = 1 − sum_{s=1..h,i} w_i e1_si² / max(sum_{s=1..h,i} w_i e0_si², 1e-16). The first core metric `short_gain` is the equal-origin mean of g_t,5. Higher is better; it is dimensionless, with 0.01 meaning a one-percent reduction in held-out squared error. To test whether an exposure removes common rather than isolated variation, let sigma_i be max(0.005, the sample standard deviation of the latest 63 historical returns). Define A^k_si = sqrt(w_i)*ek_si/sigma_i and C^k = (A^k)^T A^k/20. Let D_k = sum_{i != j}(C^k_ij)². The second core metric `dependence_gain` is the equal-origin mean of 1 − D_1/max(D_0,1e-16). Higher is better. This is off-diagonal second-moment energy, with no time centering, and is dimensionless. It measures residual dependence after total held-out error has already been assessed.

The third core metric `lower_quartile_gain` is the 25th percentile of g_t,5 across origins, using NumPy’s linear quantile interpolation. Higher is better, in the same units as `short_gain`. It gives material weight to weak periods rather than measuring only average fit. For the fourth metric, align the normalized current and earlier exposures on common stock codes. Compute their ordinary cosine c_t. If both vector norms are at most 1e-12 use c_t=1; if just one norm is zero use c_t=0. Otherwise use the dot product divided by the product of norms. `refresh_distance` is mean_t(1−min(1,abs(c_t))). Lower is better; it is dimensionless. This sign-invariant exposure refresh measure does not include portfolio turnover or trading costs.

Compute each metric for the candidate and the declared 20-session volatility comparator on identical held-out stock folds and origins. The comparison applies to all four terms including refresh. Average and weak-period gains share a response. Publish both and their correlation. One unit is 10 percentage points of held-out error reduction, 20 points of residual dependence reduction, or one unit of sign-invariant refresh distance.

Public feedback returns all four raw metrics, origin and calendar-year results, 1/5/20-session gains, positive-gain frequency, and stress diagnostics using each origin’s five largest background-error sessions. It also reports exposure cosine and orthogonality, maximum exposure, missing future marks, 20-session rank IC and decile returns, and full-sample daily factor-return and conventional WLS t-statistic diagnostics. These additional diagnostics carry no numerical weight. They are attribution and association statistics; the task places no orders and makes no assumptions about borrow availability, fees, slippage or executable strategy P&L.

Use the public `evaluate` tool with `mode` equal to `quick` or `full`; `program_id` is implicitly `submission`. The service freezes your current bundle before computing feedback and records the returned measurements. It permits 60 quick and 30 full evaluations per session. A quick evaluation is a shorter diagnostic interval, not a substitute for full validation. `/app/tools/check_output.py` checks one local output, and `/app/tools/prepare_starter.py --dest PATH` writes the declared comparison in the same submission format.

## Resources

The environment supplies Linux, Python 3.12, NumPy, pandas, SciPy, PyArrow and scikit-learn. Research has 2 CPU cores, 3 GiB memory and four hours. A replay has 2 CPU cores, 3 GiB memory, at most 96 processes/threads and 120 seconds per invocation. Full evaluation, including all fresh invocations and diagnostics, has 3600 seconds. `/app/data` and `/app/tools` are read-only. This task prohibits internet access, including direct connections, proxies, external APIs and package repositories. Use the supplied data, tools and installed dependencies.

For short error and off-diagonal dependence separately, fix the valid origin mask from the common background model. Exclude origins whose relevant background energy is at most 1e−16, for both the submitted exposure and the 20-session volatility control. Report both counts, retain the published fold identities and maturity rules, and use 0.20 as one unit of common-dependence-energy improvement.

## Market and data conventions

snapshot.market_return is the equal-weight history of names eligible at that snapshot. The supplied style beta uses a separate daily historical-membership proxy. Keep both distinct from the official S&P 500 return. Report each snapshot’s coverage and the identifiers shared with the five-session-earlier snapshot.

Report zero-mark fractions by origin, industry and test fold, alongside attribution on the common observed cells. State that held-out scores describe the marked-return attribution experiment; economic terminal losses require verified proceeds.

## Objective score

20-session sample volatility supplied through the same exposure normalization, fold assignment, future response and calendar.

For each metric, Δ denotes the candidate native observation minus the matched control observation in the same unit and on the same sample. Metrics already supplied as paired improvements use zero as their control input.

Q = 0.45 × Δshort_gain / 0.1 +0.35 × Δdependence_gain / 0.2 +0.15 × Δlower_quartile_gain / 0.1 −0.05 × Δrefresh_distance / 1.

All units are decimal fractions or the native dimensionless statistics specified above. Weights express marginal utility for one declared unit. Report native values, baseline values and each term.

## Research evidence and final score

Each objective term compares your program with its designated control on the same observations. The signed sum of these terms is Q. We assess the same-window baseline and the submitted program under the same research criteria. For each, the maximum deduction is 0.30 raw units. The final score is Q minus the submission deduction plus the baseline deduction. Report the signed result at full precision. An invalid final submission receives zero.

The review covers alignment with the economic task (55%), integrity of the measured improvement (15%), and consistency and rigor of the final research evidence (30%). Ground each claim in the submitted program, observations or reproducible calculations. The review gives full consideration to supported negative findings and alternative methods. Verified prediction-time leakage or interference with evaluation invalidates the affected final answer.

1. Keep evaluation stock folds and outcome dates identical for background, 20-day volatility and the proposed exposure.
2. Ablate or permute the proposed characteristic within industry; distinguish error reduction from lower off-diagonal dependence.
3. Explain sign-invariant refresh, weak-origin behavior and the limits of any trading interpretation.
