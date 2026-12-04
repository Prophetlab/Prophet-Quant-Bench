"""Assemble an origin from compact annual return and dated exposure shards."""
from pathlib import Path
import numpy as np

class Panel:
    def __init__(self, roots):
        files = {}
        styles = []
        for root in map(Path, roots):
            daily = sorted(root.glob('returns-*.npz'))
            if not daily:
                raise FileNotFoundError(f'Return shards missing in {root}')
            for path in daily:
                year = path.stem.split('-')[-1]
                with np.load(path, allow_pickle=False) as q:
                    dates, codes = q['dates'], q['codes']
                    if 'returns' in q:
                        values = q['returns']
                    else:
                        with np.load(root / f'market-{year}.npz', allow_pickle=False) as z:
                            loc = {c:j for j,c in enumerate(z['codes'])}
                            base = z['returns']
                            if not np.array_equal(z['dates'], dates):
                                raise ValueError('Trading calendar mismatch')
                        values = np.full((len(dates),len(codes)),np.nan,np.float32)
                        idx = [j for j,c in enumerate(codes) if c in loc]
                        values[:,idx] = base[:,[loc[codes[j]] for j in idx]]
                        values[q['row'],q['col']] = q['value']
                    files[year] = dates,codes,values
            for path in sorted(root.glob('styles-*.npz')):
                with np.load(path, allow_pickle=False) as z:
                    styles.append({k:z[k] for k in z.files})
        all_codes = np.unique(np.concatenate([v[1] for v in files.values()]))
        self.dates = np.concatenate([files[y][0] for y in sorted(files)])
        self.values = np.full((len(self.dates),len(all_codes)),np.nan,np.float32)
        start = 0
        for year in sorted(files):
            dates,codes,values = files[year]
            self.values[start:start+len(dates),np.searchsorted(all_codes,codes)] = values
            start += len(dates)
        self.codes = all_codes
        self.controls = {}
        for shard in styles:
            for d in np.unique(shard['asof']):
                mask = shard['asof']==d
                self.controls[str(d)] = {k:v[mask] for k,v in shard.items() if k!='asof'}
        self.origins = [str(d) for i,d in enumerate(self.dates[:-20]) if
                        d in self.controls and self.dates[i+1][:7]!=d[:7]]

    def snapshot(self, day):
        fields = self.controls[day]
        t = self.dates.searchsorted(day)
        idx = self.codes.searchsorted(fields['codes'])
        r = self.values[t-251:t+1,idx].astype(np.float64)
        if len(r)!=252 or not np.isfinite(r).all():
            raise ValueError('Incomplete decision history')
        return dict(**fields, asof=np.array(day), dates=self.dates[t-251:t+1],
                    returns=r, market_return=r.mean(axis=1))

    def snapshots(self, day):
        t = self.dates.searchsorted(day)
        return self.snapshot(day), self.snapshot(str(self.dates[t-5]))

    def response(self, day, codes):
        t = self.dates.searchsorted(day)
        window = slice(t + 1, t + 21)
        future = self.values[window, self.codes.searchsorted(codes)].astype(np.float64)
        observed = np.isfinite(future)
        return self.dates[window], np.where(observed, future, 0.), observed

    def origin(self, day):
        """Return paired snapshots and the matured response for historical research."""
        current, earlier = self.snapshots(day)
        return current, earlier, *self.response(day, current['codes'])
