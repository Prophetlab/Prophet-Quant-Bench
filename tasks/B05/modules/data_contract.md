# US equity observation dictionary

Run public research in `/app/work`. Add `/app/tools` to the Python import path and open the public panel as follows.

```python
from panel import Panel

panel = Panel(['/app/data'])
current, earlier, days, returns, observed = panel.origin(panel.origins[-1])
```

Each annual return shard stores trading dates and anonymous, stable, share-class security codes. The reader aligns columns by code across years. For years supplied with a shared market file, the companion return shard applies the audited corrections and missing marks. Use the resulting return field. The annual style shards contain one row per eligible security and snapshot date. Month-end and five-session-earlier eligibility are independent.

| Inference field | Shape | Definition |
|---|---|---|
| asof | scalar Unicode | US decision session, ISO calendar date, after its close |
| dates | 252 Unicode | Ordered exchange sessions through asof |
| codes | N Unicode | Eligible share classes in descending current capitalization, ties by code |
| returns | 252 × N float64 | Split- and cash-distribution-inclusive daily fractional close-to-close returns, observed on consecutive sessions |
| market_return | 252 float64 | Equal-weight return on each historical date of the basket known at this decision |
| cap | N float64 | Estimated common equity capitalization in USD |
| industry | N integer | Industry group at this close |
| styles | N × 10 float64 | Current standardized exposures in the order below |

The source is a frozen historical price release. Return increments use the ratio of successive distribution-adjusted closes. A split alone leaves shareholder wealth unchanged. Returns with a missing preceding session, flagged anomalies and invalid price marks are missing. Historical selection needs a full finite window. A future missing mark remains in the 20-session ledger at zero with its flag set to false. This also applies when a listing disappears. Economic delisting proceeds are unknown. For public research, `days`, `returns` and `observed` after the two snapshots contain the ordered future session dates, their 20 × N marks and their 20 × N availability flags. A full public response becomes usable after its final close.

## Eligibility and accounting clock

Begin with effective historical index membership, USD equities and valid priced histories at the observation close. Exclude unresolved membership intervals. Use the latest quarterly class observation dated strictly before the decision, matching security, issuer and listing date. Exclude ambiguous, duplicate issuer or security mappings within that observation. Historical identity and annual statement coverage vary across the basket.

Use the latest fiscal year ending within 550 calendar days, with its original annual filing accepted before the decision day. Among duplicate filings for a fiscal period use the earliest acceptance. Financial flows are consolidated full-year USD amounts and balance sheet stocks refer to the same year end. Preferred numerator tags take precedence over broader earnings/revenue tags. A conflicting value within a tag and filing is missing. Growth comparisons require adjacent fiscal year ends 330–400 days apart with both reports available. Use the dated filing's two-digit SIC industry. Pool groups with fewer than six eligible names into a common group at each close.

Estimate cap using the current raw close times the annual filing's common shares outstanding, advanced for splits effective since the statement date. A positive observed class count must agree within 25% after bringing both counts to the same share basis. Where the outstanding share fact is missing, use the separately observed class count if it agrees within 25% with the filed basic weighted-average shares on that basis. Weighted-average shares serve as a cross-check. Require an identifiable single issuer line and retain observed missingness. These estimates describe the covered stocks' capitalization. Official index portfolio weights are unavailable.

## Style definitions

Every raw descriptor is clipped about the median at five scaled MADs (scale 1.4826) when MAD is positive above numerical tolerance. Subtract its capitalization-weighted mean and divide by the equal-weight population standard deviation of the clipped descriptor across eligible stocks. Orthogonalizations include an intercept and use square-root capitalization as regression weight. Style preparation uses each decision basket and data dated through that close.

| Column | Descriptor |
|---|---|
| Size | Log USD capitalization |
| NonlinearSize | Cube of standardized Size, residualized against Size and standardized again |
| Beta | OLS slope over 252 sessions on the daily equal-weight return of then-current members with observed marks |
| Momentum | Cumulative log return over the 252-session history omitting the latest 21 sessions |
| ResidualVolatility | 252-session sample standard deviation of returns after subtracting Beta times the daily market return. Standardize, residualize against standardized Beta, then standardize again |
| Liquidity | Natural logarithm of the ratio of median daily dollar trading volume over 63 sessions to current cap. At least 50 positive daily volume observations are required |
| BookToPrice | Latest annual parent shareholders' equity divided by cap |
| EarningsYield | Latest annual net income available to common shareholders divided by cap, using net income or reported profit when the narrower fact is missing |
| Growth | Annual sales change divided by the average absolute sales level of two adjacent years with positive sales. Where unavailable, apply the same growth measure to assets |
| Leverage | Annual liabilities divided by assets. Use the consolidated identity of assets less equity including noncontrolling interests when liabilities are missing |

For example, `current['returns'][-1,0] = 0.01` denotes a one-percent return for the first stock on the decision session. Its submitted exposure is an additional real-valued risk characteristic. Every origin carries equal weight in the evaluation, irrespective of basket size.
