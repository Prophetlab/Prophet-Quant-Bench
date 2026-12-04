# Monthly risk inputs

Each annual pair of market and mandate NPZ files in `/app/data` has a common session and listing axis. Use `panel.load([Path("/app/data")])` from `/app/tools` to align the years by stable, opaque Unicode listing code. A session is a US exchange trading date, including scheduled half days. The snapshot uses that session’s close. Membership intervals include the entry date and exclude the exit date. A flagged ambiguous historical membership interval is excluded. Price histories can predate index entry.

| Snapshot field | Dimensions | Definition |
|---|---|---|
| asof, dates | scalar, T | ISO local close dates. The last date is the decision. |
| codes | N | Stable listing IDs. Distinct share classes remain separate. |
| returns | T × N | Decimal simple total return between consecutive exchange closes, from the release’s corporate-action-adjusted close ratio. Historical prices are from a fixed vintage. A gap, missing previous traded close, or nonpositive current close or volume gives NaN. |
| amplitude | T × N | Traded high divided by low minus one, on valid positive high/low bars. |
| amount | T × N | Estimated trading value in USD, raw close times estimated contemporaneous share volume. |
| turnover | T × N | Estimated contemporaneous share volume divided by the same dated shares used for capitalization. NaN when the denominator is unavailable. |
| industry | N | Dated broad industry group from a matched regulatory filing. |
| benchmark_weights | N | Fraction of eligible study capitalization at the origin. Zero when the capitalization estimate is missing. |
| benchmark_daily_return | T | Daily return of the study basket at the preceding close’s weights. A missing leg contributes zero measured payoff. NaN until there is enough history to form the basket. |

A large split can expose mixed price bases. Quarantine a return if the larger of the split ratio and its inverse is at least 1.5, the absolute raw log close change is at most 0.10, and the reported log total return is within 0.10 of the log split ratio. This rule removed one observation in the 2013 warmup. It uses only the two closes and action effective that session.

Dates and codes are Unicode arrays, daily series in the shards use 32-bit floating point, membership is Boolean, and industry uses 16-bit integers. Normalized benchmark weights and the market return series use 64-bit floating point. For example, an amplitude of 0.025 means the high was 2.5% above the low, and a weight of 0.012 means 1.2% of the study basket.

The mandate shard carries `member` (effective membership), `industry`, `capitalization` (estimated USD), and `turnover`. Market shards carry `returns`, `amplitude` and `amount`. NaN marks missing measurements. Industry zero means unclassified. Only the snapshot fields in the table enter inference.

Industry follows the latest matched 10-K or 10-Q filing header, including amendments, starting with the exchange session after its acceptance date. The group expires after 460 calendar days. The two-digit SIC major group determines the bucket. In order from bucket 1 to 14, the inclusive upper bounds are 09, 14, 17, 29, 39, 47, 48, 49, 51, 59, 67, 79, 89 and 99. These distinguish agriculture, mining, construction, two manufacturing groups, transportation, communications, utilities, wholesale, retail, finance/real estate, two service groups and public administration.

The share estimate uses the latest identifiable, unsegmented common shares outstanding at the fiscal close or on the filing cover. Each value requires a dated filing-to-issuer match and a listing match. Conflicting counts for the same share date within a filing are excluded. The count becomes usable after the acceptance date and expires 460 calendar days after measurement. A subsequent split or split-like event suspends use until a fresh observation on the new share basis. Concurrently quoted listings linked to the same issuer receive no aggregate issuer share count. Coverage also depends on which filings report the relevant instant fact. Where a company has a single identified quoted class, reported common shares can include unlisted holdings. The resulting capitalization estimate, close times reported shares, weights a long-only research basket. This basket uses reported common equity, has partial coverage and differs from float-adjusted index holdings.

At each day’s close the research basket requires the same eligibility and 200-return history as at a monthly decision. The trailing market series rebalances at every close. For scoring, the monthly sector budgets equal the sums of the origin’s study weights and the origin exposures stay fixed through the next month. Estimated study weights and realized fixed-exposure payoffs are available under the same conventions to both portfolio estimators.

## Public coverage

Across the 60 scored origins, the covariance universe ranges from 455 to 483 listings. The study basket assigns positive weight to 252 to 283 names, with a maximum single-name weight of 12.0%. The dated baseline and diagonal comparisons are in `/app/tools/public_comparisons.json`.

The scoring origin is documented in `/app/tools/comparison-policy.json`. `metrics` is already paired; `matched_control_metrics` is therefore zero. `diagnostics.scoring` includes both fields, the native forecast and baseline observations, and the two weighted terms. Gross GMV Sharpe gain carries no weight.

The monthly `observed_names_by_session` counts align with `session_dates`. `missing_cells` counts absent returns; `zero_marked_cells` counts those same cells only in the fixed-exposure hedge and GMV calculations. An observed zero return and an observed total loss (return −1) are not missing. `logdet` and `quadratic` are the two daily per-observed-name contributions averaged over measurable days in the month. `post_exit_*` counts cells from the first session outside membership to the end of that holding month. The exit sensitivity omits those cells **as targets only**, with the original cohort, hedge positions and peer marks unchanged. It does not assert that a missing terminal consideration was paid at zero.
