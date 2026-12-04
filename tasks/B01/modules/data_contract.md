# Monthly market and forecast arrays

Load `/app/data/history.npz` with `numpy.load(..., allow_pickle=False)`. The public daily panel runs from 2019-01-02 to 2023-12-29. Dates are US exchange sessions. The fiscal target and the time the forecast became available are separate coordinates.

|Field|Shape and units|
|---|---|
|dates, codes, months|Ordered Unicode ISO session dates (D), security identifiers (N), and decision dates (M). Do not infer economic attributes from the identifiers.|
|month_index|M indices into dates.|
|raw_close, adjusted_close|D × N. Nominal USD per share; marked USD per share on the historical split scale, respectively. Only the latter carries a missing close forward. Newly observed names can have short histories.|
|daily_return|D × N. Consecutive observed split-adjusted closing price ratio minus one; missing if either observation is missing. No cash dividends.|
|volume, amount|D × N. Estimated contemporaneous traded shares and dollar value.|
|float_cap|D × N. USD market capitalization of the share class. The field name is retained for interface compatibility; not free float or an index weight.|
|industry, momentum63, eligible|M × N. Two-digit SIC (-1 or negative means unknown), split-adjusted 63-session price change as a fraction, decision-close eligibility mask. Controls are measured before ranks.|
|labels|M × N. Forward open-to-open gross price returns, only when mature within the public history. Not part of a prediction snapshot.|
|brokers|Public registry of opaque broker categories. Event broker indices address this array in the full panel. No learned broker-specific parameters are transported.|
|event_stock, event_broker|E integer indices. Each row is one retained dated estimate. Snapshot indices refer to its local codes and its recoded broker categories.|
|event_pub_day, event_available_day|E integer calendar days since 1970-01-01: original announcement and assigned first usable US session.|
|event_period_end, event_fiscal_year, event_horizon|E integer calendar days since 1970 for exact target end, calendar year of that end, and annual fiscal horizon (1/2/3) at publication. A target can move between horizons as the fiscal calendar rolls.|
|event_profit|E finite float. Diluted USD EPS on the same historical share scale as adjusted_close, not company earnings. Signed losses are valid.|

Price and EPS share scales multiply raw values by the cumulative effective share multiplier. For a 2:1 split, a quote of 4 before the split and 2 afterward represent the same forecast if nothing else changed. Use the basis effective on the forecast publication date, not the target end. The EPS and market arrays share that scale so their ratio is meaningful for the same class. A missing predecessor is not a zero estimate.

Forecast rows are ordered by availability, then original publication chronology. Exact duplicate observations of a broker value with the same keys and clocks are collapsed. Conflicting values tied at the latest relevant clock are quarantined conservatively at the broker/class/period/availability-day level. Within-day storage order is not a claim about what an earlier report could know.

All 303,564 public rows have USD reporting currency and blank observation currency under the archive convention. Requiring an explicit USD observation currency instead leaves no public forecast rows and no eligible stocks; the resulting IC is undefined, not zero. Currency status is a source restriction, not an input to forecast ranking.

`make_snapshot.py --asof YYYY-MM-DD --output PATH` delivers scalar `asof`, `codes`, the eligible mask, industry and momentum vectors, up to 253 daily rows, and the available events in (asof minus 730 calendar days, asof]. It excludes labels and remaps event indices. For example, write `np.savez(path,codes=z['codes'][z['eligible']],values=signal)` with one finite real score for every eligible name in order. Treat any added post-decision rows as unavailable.
