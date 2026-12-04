"""Annual research shards and month-end information sets."""
from pathlib import Path
import logging
import numpy as np
from xnys_sessions import SESSIONS_BY_MONTH


def load(roots):
    parts = []
    for root in roots:
        for market in sorted(Path(root).glob("market-*.npz")):
            mandate = market.with_name(market.name.replace("market-", "mandate-"))
            with np.load(market, allow_pickle=False) as m, np.load(mandate, allow_pickle=False) as u:
                if not all(np.array_equal(m[k],u[k]) for k in ("dates","codes")):
                    raise RuntimeError("Market and mandate axes differ")
                parts.append({**dict(m), **dict(u)})
    if not parts:
        raise FileNotFoundError("Missing yearly research shards")
    codes = np.unique(np.concatenate([p["codes"] for p in parts]))
    dates = np.concatenate([p["dates"] for p in parts])
    if not np.all(dates[1:] > dates[:-1]):
        raise RuntimeError("Date shards overlap or are out of order")
    a = dict(dates=dates,codes=codes)
    for key in parts[0].keys()-{"codes","dates"}:
        dtype = parts[0][key].dtype
        a[key] = np.full((len(dates),len(codes)), np.nan if dtype.kind=="f" else 0, dtype)
    offset = 0
    for part in parts:
        end = offset + len(part["dates"])
        ix = np.searchsorted(codes,part["codes"])
        for k in a.keys()-{"codes","dates"}:
            a[k][offset:end,ix] = part[k]
        offset = end
    observed = np.isfinite(a["returns"])
    count = observed.cumsum(axis=0, dtype=np.int32)
    count[250:] -= count[:-250].copy()
    eligible = a["member"] & observed & (a["industry"]>0) & (count>=200)
    cap = np.where(eligible & (a["capitalization"]>0),a["capitalization"],0.).astype(float)
    denom = np.array([row[row>0].sum() for row in cap])[:,None]
    weight = np.divide(cap, denom, out=np.zeros_like(cap),where=denom>0)
    proxy = np.full(len(dates),np.nan)
    for session,weights in enumerate(weight[:-1],1):
        held = weights>0
        proxy[session] = (weights[held] * np.nan_to_num(a['returns'][session,held])).sum()
    proxy[1:][denom[:-1,0]==0] = np.nan
    a.update(eligible=eligible,weight=weight,benchmark_daily_return=proxy)
    return a


def schedule(a, start, mode="full", omitted=None):
    """Each origin ends exactly at the next month-end, including nonconsecutive selections."""
    dates = np.asarray(a["dates"], dtype="datetime64[D]")
    if dates.ndim != 1 or np.isnat(dates).any():
        raise ValueError("Market dates must be a one-dimensional dated session axis")
    if not len(dates):
        return []
    frozen = np.array([month + "-" + day for month, days in SESSIONS_BY_MONTH.items()
                       for day in days.split()], dtype="datetime64[D]")
    left = int(np.searchsorted(frozen, dates[0]))
    right = int(np.searchsorted(frozen, dates[-1], side="right"))
    if not np.array_equal(dates, frozen[left:right]):
        raise ValueError("Unknown, missing, duplicate, or out-of-order XNYS session")
    month = dates.astype("datetime64[M]")
    last_month = str(month[-1])
    if str(dates[-1]) != last_month + "-" + SESSIONS_BY_MONTH[last_month].split()[-1]:
        missing = frozen[(frozen > dates[-1]) & (frozen.astype('datetime64[M]') == month[-1])]
        previous = dates[month < month[-1]]
        record = dict(holding_month=last_month, origin=str(previous[-1]) if len(previous) else None,
                      missing_sessions=missing.astype(str).tolist())
        logging.warning("Omitting incomplete final holding month: %s", record)
        if omitted is not None:
            omitted.append(record)
        dates = previous
        month = dates.astype('datetime64[M]')
        if not len(dates):
            return []
    ends = np.r_[np.flatnonzero(month[1:] != month[:-1]), len(month)-1]
    pairs = []
    for t, e in zip(ends[:-1], ends[1:]):
        if dates[t+1] < np.datetime64(start, 'D'):
            continue
        origin_month = str(month[t])
        if month[t] == month[0] and str(dates[0]) != origin_month + "-" + SESSIONS_BY_MONTH[origin_month].split()[0]:
            raise ValueError("Scored origin month is truncated: " + origin_month)
        if month[e] != month[t] + np.timedelta64(1,'M'):
            raise ValueError("Outcome must be the next full calendar month")
        pairs.append((int(t), int(e)))
    return pairs[-12:] if mode=="quick" else pairs


def snapshot(a,t):
    ix = np.flatnonzero(a["eligible"][t])
    if len(ix)<200 or abs(a["weight"][t,ix].sum()-1)>1e-8:
        raise RuntimeError("Insufficient eligible security or benchmark coverage")
    history = slice(max(0,t-249),t+1)
    s = {k:a[k][history,ix] for k in ("returns","amplitude","amount","turnover")}
    s.update(asof=np.array(a["dates"][t]),dates=a["dates"][history], codes=a["codes"][ix],
             industry=a["industry"][t,ix], benchmark_weights=a["weight"][t,ix],
             benchmark_daily_return=a["benchmark_daily_return"][history])
    return s,ix


def permuted(s,perm):
    out = s.copy()
    for k in ("codes","industry","benchmark_weights"):
        out[k] = s[k][perm]
    for k in ("returns","amplitude","amount","turnover"):
        out[k] = s[k][:,perm]
    return out
