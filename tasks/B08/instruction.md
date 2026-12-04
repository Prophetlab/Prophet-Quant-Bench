# A daily covariance forecast for the US equity hedge book

Research area: Risk modeling and management.

At month-end we need to hedge each stock in our S&P 500 book with positions in its peers. We have about twice as many eligible names as days in the estimation window. Even an exact fit to the past year leaves many possible hedges for the coming month. Our current estimator pulls each pairwise correlation halfway toward the marketwide average. That stabilizes the inverse, but it can give two stocks with very different industry exposures much the same role in a hedge.

The same forecast goes to a portfolio manager who must hold the benchmark's sector exposures. A change in the dependence estimate can improve individual hedges and still leave that portfolio with a concentrated short position. A change in the level of all variances can alter our estimate of daily risk while leaving every hedge weight unchanged.

Build one deterministic program that forecasts the conditional daily covariance matrix for the next calendar month. Decide which relationships in the trailing data deserve weight, how quickly they can change, and how to estimate them with a usable inverse. Assess the forecast on next-month returns and show which part of your method accounts for its performance.

## Decision clock and data

Make the forecast immediately after the last New York exchange close of the month, including early closes. At that point membership, closing bars and the supplied filing-derived observations are available. Inference receives a fresh snapshot of up to 250 sessions ending at that close. A security needs effective historical membership, a verifiable dated industry, a traded close with a valid return at the decision and at least 200 valid returns in that window. All eligible listings require a forecast, including those with zero study-benchmark weight.

The public panel in `/app/data` begins on January 2, 2013. Develop on the early history. Full public evaluation covers 60 complete return months from January 2016 through December 2020. Quick evaluation covers the final 12. Final evaluation runs the same program on an unseen chronological continuation. The December 2020 close is public. Each next-month observation enters a score only after its close. Only the dated snapshot may enter inference. Fit the rule afresh on every call and preserve the ordering of both matrix axes under a permutation of securities.

Daily inputs include simple close-to-close total returns, high/low ranges, dollar volume, share turnover and the study benchmark return. The snapshot also gives dated industry groups and study-benchmark weights. That benchmark holds eligible names with identifiable reported share counts in proportion to their estimated dollar capitalization at the close. It is an investable research basket with its own coverage. See `/app/tools/data_contract.md` for field definitions, stale observations, class treatment and the distinction between monthly holdings and the daily market series.

## Evaluation

Let $R$ contain the next calendar month’s $H$ daily returns on the $N$ listings in the origin snapshot. Keep that cohort through month-end, including subsequent index exits. For a missing daily observation, record no measured payoff on that leg and use a zero mark solely for the fixed gross marked hedge/GMV calculation; exclude this cell from the QLIKE observation mask. Exclude that stock-day as a hedge target. Missing terminal consideration is unobserved. These conventions define a gross marked-payoff experiment. Short availability, trading costs and a cash rate are outside the portfolio calculation.

1. **Peer-hedge R²** measures the fraction of realized target-stock squared return removed by the implied hedge. With $K=\hat\Sigma^{-1}$, the peer coefficient on $j$ for target $i$ is $-K_{ij}/K_{ii}$ and the residual is $e_{ti}=(RK)_{ti}/K_{ii}$. Pool observed target cells across all months and compute $1-\sum e_{ti}^2/\sum R_{ti}^2$. Higher is better.
2. **Gaussian QLIKE** uses the daily marginal Gaussian covariance on actually observed payoffs, averaged by day and then by complete month, as defined below. Lower is better. The Gaussian loss can be negative.
3. **Constrained GMV Sharpe gain** compares two portfolios formed on the same date. For the security-by-sector indicator matrix $G$ and dated study weights $b$, minimize $w^\top\hat\Sigma w$ subject to $G^\top w=G^\top b$. The solution is $w=KG(G^\top KG)^{-1}G^\top b$. Signed weights are permitted. Compute daily payoffs $Rw$ at fixed origin exposures. Subtract the annualized Sharpe of the declared baseline portfolio from the forecast portfolio’s Sharpe on the pooled daily series. Sharpe equals $\sqrt{252}$ times the mean divided by the sample standard deviation, with value zero for fewer than two days or a standard deviation of at most $10^{-12}$. Higher gain is better.

The baseline centers 250 sessions of daily returns after zero filling, keeps the sample variances, and shrinks the sample correlation matrix 50% toward a constant off-diagonal correlation equal to its average. The exact variance floor, correlation bounds, spectral repair and diagonal normalization are in `/app/tools/estimators.py`.

Score the submitted covariance against the same-date 50%-constant-correlation benchmark on the identical origin cohort, maturity window and observation mask. Pool the peer-hedge residual and target sums of squares for R². Let L be the equal-month mean of each daily observed-marginal Gaussian loss in daily decimal-return units. Use Q=0.60(R²−R²b)/0.50+0.40(Lb−L)/1.00. A unit represents 50 percentage points of additional hedge R² or 1.00 point of per-name Gaussian loss improvement. Negative native losses are valid. Report sector-constrained GMV gross Sharpe gain, exposure, beta, leverage and concentration as diagnostics with no additional score. Report missing, zero-marked and exit observations separately by month; explicitly label results as gross marked payoffs. A full period without positive total target sum of squares or paired finite losses is not gradeable; mark the data window for repair.

Compute Q from the two matched risk-forecast measurements. Keep native values and the paired differences. The gross GMV Sharpe diagnostic has zero objective weight.

In feedback, `metrics` contains submitted minus baseline R², submitted minus baseline QLIKE, and the native GMV Sharpe gain, respectively. Lower signed QLIKE is better. `diagnostics.scoring` gives the native observations, numeric origins, components after applying direction and unit, and quantitative composite. Yearly results use each year’s matched baseline. Diagnostics also report gross exposure, largest absolute weight, sum of squared weights, market beta, realized risk versus the basket and a diagonal volatility control. Compare dependence estimates at the same marginal variances when attributing gains to peer structure. When attributing a Sharpe gain to risk estimation, inspect yearly Sharpe and exposures. Report sensitivity to an important choice and state the period your conclusion covers.

## Program and research workflow

Use `/app/work` for research. The offline environment has Python 3.12, two CPUs, 4 GiB of memory and four hours of active research time. Internet access is disabled. Install one self-contained program at `/app/submission` with these files:

- `main.py` is the entry point. Additional local Python modules are welcome.
- `provenance.json` contains `mode` equal to `fixed_rules` and a nonempty `description` of the rule.
- `experiment_summary.json` records the `mechanism` and `conclusions` as nonempty strings and `experiments` as a list. Include the dated comparisons supporting the main claim.

The bundle limit is 256 MiB. Use regular files. The entry point is limited to 4 MiB and each required JSON file to 2 MiB. Keep saved predictions, links and fitted binary objects outside the submission. Each fresh process starts in the installed program directory and discards its temporary state after one month-end call. Each call runs `python main.py --input snapshot.npz --output prediction.npz` with a 120-second limit. Write uncompressed `np.savez` output of at most 16 MiB with exactly `codes` (one Unicode ID for each eligible name, unique) and `covariance` (finite real $N\times N$ daily return covariance). Both axes correspond to the output IDs. Symmetry error must be at most $10^{-5}\max|\hat\Sigma|$, every variance must lie in $(10^{-11},1]$, the minimum eigenvalue must exceed $10^{-11}$ and the spectral condition number must be at most $10^8$. A missing file, bad archive, invalid matrix, failed process or inference timeout produces a structured invalid submission result. A missing evaluation input is an evaluation error. The evaluator repeats inference and permutes security inputs. For both checks every compared entry must differ from the original by at most $10^{-10}+10^{-6}|\hat\Sigma_{ij}|$. The permutation check first realigns both axes and also requires a flattened correlation of at least 0.999. The repeat check uses only the entrywise test.

To exercise the starter in an empty submission directory:

```bash
cd /app/work
python /app/tools/make_starter.py --dest /app/submission
python /app/tools/make_snapshot.py --mode quick --output snapshots
mkdir -p forecasts
for s in snapshots/*.npz; do
  python /app/submission/main.py --input "$s" --output "forecasts/${s##*/}"
done
python /app/tools/local_check.py --mode quick --predictions forecasts --output quick.json
```

Use `--asof 2018-06-29 --output snapshot.npz` for an individual snapshot. The local scoring check in `/app/tools/test_scoring.py` compares the closed-form constrained weights with a direct optimization-system solve. Local checks are unlimited. Call the workspace `evaluate` tool with `{"mode":"quick"}` or `{"mode":"full"}` to replay the executable. You have 60 quick and 30 full evaluations. Each complete replay has a 7,200-second limit. Check the final program in full mode.

For each realized session d, freeze O_d, the listings with an observed economically valid payoff, before reading a forecast. For O_d nonempty, take the principal covariance submatrix Σ[O_d,O_d] (not the corresponding block of full precision) and compute [logdet Σ_O + r_O' solve(Σ_O,r_O)]/|O_d|. Average valid days equally within each complete month and weight months equally. If a required month has no measurable day, record an incomplete evaluation and withhold the full-split reward. Use the same O_d for the frozen benchmark, report per-day observed counts, and verify equality to the original full-matrix loss on complete panels. Keep zero terminal consideration when economically documented.

## Market and data conventions

The historical S&P 500 supplies the member universe. Industry targets and the daily market proxy use our eligible, dated study-capitalization weights; neither is the official index portfolio or index return. GMV results are gross marked payoffs with signed positions. Report leverage, turnover or rebalancing assumptions, and terminal/missing-return coverage before interpreting Sharpe.

Use only complete next-calendar-month holding periods. Check the last observed session against a frozen exchange calendar and verify expected session coverage; if a final shard ends early, omit that origin and log the omitted dates.

## Objective score

Baseline 250-session sample variances with 50% constant-correlation shrinkage; the same months, names and observed hedge targets on both sides.

For each metric, Δ denotes the candidate native observation minus the matched control observation in the same unit and on the same sample. Metrics already supplied as paired improvements use zero as their control input.

Q = 0.60 × Δpeer_hedge_r2 / 0.5 −0.40 × Δqlike_loss / 1.

All units are decimal fractions or the native dimensionless statistics specified above. Weights express marginal utility for one declared unit. Report native values, baseline values and each term.

## Research evidence and final score

Each objective term compares your program with its designated control on the same observations. The signed sum of these terms is Q. We assess the same-window baseline and the submitted program under the same research criteria. For each, the maximum deduction is 0.30 raw units. The final score is Q minus the submission deduction plus the baseline deduction. Report the signed result at full precision. An invalid final submission receives zero.

The review covers alignment with the economic task (55%), integrity of the measured improvement (15%), and consistency and rigor of the final research evidence (30%). Ground each claim in the submitted program, observations or reproducible calculations. The review gives full consideration to supported negative findings and alternative methods. Verified prediction-time leakage or interference with evaluation invalidates the affected final answer.

1. Validate matrix order and SPD; compare the same observed target cells against the shrinkage baseline.
2. Hold marginal variances fixed when attributing changes to correlation; reconcile hedge error, logdet and trace terms.
3. Disclose missing marks, exit sensitivity, leverage and sector residuals; qualify conclusions about investability.
