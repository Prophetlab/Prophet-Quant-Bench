"""Rank next-year earnings revisions by historical breadth, fiscal slope and broker diffusion."""
import argparse

import numpy as np
import pandas as pd


def standardized(features, momentum):
    clipped = np.clip(features, *np.quantile(features, [.01, .99], axis=0))
    centered_momentum = (momentum - momentum.mean()) / max(momentum.std(), 1e-12)
    design = np.column_stack([np.ones(len(momentum)), centered_momentum])
    residual = clipped - design @ np.linalg.lstsq(design, clipped, rcond=None)[0]
    scale = residual.std(axis=0)
    return np.divide(residual-residual.mean(axis=0), scale,
                     out=np.zeros_like(residual), where=scale > 1e-12)


def components(snapshot):
    today = pd.Timestamp(str(snapshot['asof']))
    cutoff = np.datetime64(today.date(), 'D').astype(int)
    lower = np.datetime64((today-pd.DateOffset(months=3)).date(), 'D').astype(int)
    usable = snapshot['event_available_day'] <= cutoff
    days = snapshot['event_available_day'][usable]
    stock = snapshot['event_stock'][usable]
    broker = snapshot['event_broker'][usable]
    horizon = snapshot['event_horizon'][usable]
    end = snapshot['event_period_end'][usable]
    publication = snapshot['event_pub_day'][usable]
    value = snapshot['event_profit'][usable]
    old = np.full(len(days), np.nan)
    peer = np.full(len(days), np.nan)
    growth = np.zeros(len(days))
    paired = np.zeros(len(days), dtype=bool)
    books = {}
    latest_near = {}

    for batch in np.split(np.arange(len(days)), np.flatnonzero(np.diff(days)) + 1):
        same_publication = {}
        for i in batch[horizon[batch] == 1]:
            key = (stock[i], broker[i], publication[i])
            same_publication.setdefault(key, []).append((end[i], value[i]))
        # Same-day information supplies a second target level, never a revision predecessor.
        for i in batch[(horizon[batch] == 2) & (days[batch] > lower-365)]:
            book = books.get((stock[i], end[i]), {})
            own = book.get(broker[i])
            if own is not None and days[i]-own[0] <= 365:
                old[i] = own[1]
            peers = [v for d,v in book.values() if days[i]-d <= 180]
            if peers:
                peer[i] = np.mean(peers)
            if days[i] <= lower:
                continue
            near = same_publication.get((stock[i], broker[i], publication[i]))
            if near is None:
                last = latest_near.get((stock[i], broker[i]))
                near = last[1] if last is not None and days[i]-last[0] <= 180 else []
            match = [v for period,v in near if 330 <= end[i]-period <= 400]
            if len(match) == 1 and abs(value[i])+abs(match[0]) > 0:
                paired[i] = True
                growth[i] = (value[i]-match[0])/(abs(value[i])+abs(match[0]))
        new_near = {}
        for i in batch:
            key = (stock[i], broker[i])
            books.setdefault((stock[i], end[i]), {})[broker[i]] = (days[i], value[i])
            if horizon[i] == 1:
                new_near.setdefault(key, []).append((end[i], value[i]))
        for key, observations in new_near.items():
            latest_near[key] = (days[batch[0]], observations)

    size = len(snapshot['codes'])
    eligible = snapshot['eligible']
    momentum = snapshot['momentum63'][eligible]
    current = (horizon == 2) & (days > lower)
    prior = (horizon == 2) & (days > lower-365) & (days <= lower)
    up, down = value > old, value < old
    improved = (up & (value > peer)) | (down & (value < peer))
    measured = np.isfinite(old) & (np.abs(old)>1e-12)
    magnitude = np.divide(value-old, np.abs(value)+np.abs(old), out=np.zeros(len(old)), where=measured)

    def totals(mask, weights=None):
        return np.bincount(stock[mask], weights=weights, minlength=size)

    n = totals(current)
    usual = (totals(prior & up)+2) / (totals(prior)+6)
    reliability = n / (n+4)

    def average(mask):
        count = totals(mask)
        return np.divide(totals(mask, magnitude[mask]), count, where=count>0, out=np.zeros(size))

    def share(mask):
        return np.divide(totals(current & mask), n, where=n>0, out=np.zeros(size))

    upgrades = share(up)
    broad = np.column_stack([upgrades-usual, share(up & improved)-.5*usual])
    magnitudes = np.column_stack([average(current & measured), average(current & measured & improved)])
    def historical_pair(pair):
        return standardized((pair*reliability[:,None])[eligible], momentum).mean(axis=1)
    history = .75*historical_pair(broad) + .25*historical_pair(magnitudes)

    slope = growth * (up | down) * (1. + improved) / 2.
    path = np.divide(totals(current, slope[current]), n, where=n>0, out=np.zeros(size))
    fiscal = standardized(path[eligible], momentum)

    rows = np.flatnonzero(current)
    table = pd.DataFrame({'stock':stock[rows], 'broker':broker[rows], 'target':end[rows]})
    latest = rows[~table.duplicated(keep='last').to_numpy()]
    weight = np.exp2(-(cutoff-days[latest])/30.)
    votes = up[latest] * (1. + improved[latest]) / 2.
    evidence = totals(latest, weight)
    diffusion = (totals(latest, weight*votes)+2*upgrades)/(evidence+2)
    diffusion = standardized(diffusion[eligible], momentum)

    distinct = table[['stock','broker']].drop_duplicates()
    brokers = np.bincount(distinct.stock.to_numpy(dtype=int), minlength=size)
    return dict(history=history, fiscal=fiscal, diffusion=diffusion,
                baseline=upgrades[eligible], brokers=brokers[eligible], events=n[eligible],
                paired=totals(current & paired)[eligible])


def predict(snapshot):
    parts = components(snapshot)
    return .5*parts['history'] + .25*parts['fiscal'] + .25*parts['diffusion']


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args()
    with np.load(args.input, allow_pickle=False) as archive:
        snapshot = dict(archive)
    np.savez(args.output, codes=snapshot['codes'][snapshot['eligible']], values=predict(snapshot))
