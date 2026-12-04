"""Public snapshot contract and exactly specified numerical diagnostics."""
import numpy as np
from scipy.stats import rankdata

def snapshot(panel,q):
    t=int(panel['month_index'][q]);day=np.datetime64(panel['months'][q],'D').astype(int)
    # Restrict identities as well as observations to the causal prefix.
    present=np.isfinite(panel['adjusted_close'][t]);idx=np.flatnonzero(present)
    remap=np.full(len(present),-1,dtype='i4');remap[idx]=np.arange(len(idx))
    e=(panel['event_available_day']<=day)&(panel['event_available_day']>day-730)&present[panel['event_stock']]
    out={'asof':panel['months'][q],'codes':panel['codes'][idx],
         'eligible':panel['eligible'][q,idx],'dates':panel['dates'][max(0,t-252):t+1],
         'industry':panel['industry'][q,idx],'momentum63':panel['momentum63'][q,idx]}
    for k in ['adjusted_close','raw_close','daily_return','float_cap','volume','amount']:
        out[k]=panel[k][max(0,t-252):t+1,idx]
    for k in panel:
        if k.startswith('event_'):out[k]=panel[k][e]
    out['event_stock']=remap[out['event_stock']]
    _,out['event_broker']=np.unique(out['event_broker'],return_inverse=True)
    out['event_broker']=out['event_broker'].astype('i4')
    return out

def winsor(x):
    lo,hi=np.quantile(x,[.01,.99]);return np.clip(x,lo,hi)

def standard(x):
    x=np.asarray(x,dtype=float);s=x.std()
    return (x-x.mean())/s if s>1e-12 else np.zeros_like(x)

def design(cap,mom,industry):
    cap=np.asarray(cap,dtype=float);mom=np.asarray(mom,dtype=float)
    groups=np.unique(industry)
    return np.column_stack([np.ones(len(cap)),standard(winsor(np.log(cap))),standard(winsor(mom)),*(industry==g for g in groups[1:])])

def corr(x,y):
    x=np.asarray(x,float)-np.mean(x);y=np.asarray(y,float)-np.mean(y)
    norm=np.linalg.norm(x)*np.linalg.norm(y)
    return float(np.dot(x,y)/norm) if norm>1e-12 else 0.

def origin_metrics(values,label,cap,mom,industry,codes):
    values=np.asarray(values,float);x=winsor(values)
    centered=x-x.mean()
    amplitude=np.max(np.abs(centered))
    normalized=centered/amplitude if amplitude>0 else np.zeros_like(centered)
    X=design(cap,mom,industry)
    res=normalized-X@np.linalg.lstsq(X,normalized,rcond=None)[0]
    constant=np.std(res)<=1e-10
    r=np.full(len(x),(len(x)+1)/2) if constant else rankdata(np.round(res,12),method='average')
    ymask=np.isfinite(label);y=label[ymask];r=r[ymask]
    bucket=np.minimum(9,np.floor(10*(r-1)/len(x))).astype(int)
    means=[float(np.mean(y[bucket==g])) if np.any(bucket==g) else None for g in range(10)]
    if constant or len(y)<30:ic=spread=mono=0.
    else:
        ic=corr(r,rankdata(y,method='average'))
        spread=means[-1]-means[0] if means[-1] is not None and means[0] is not None else 0.
        keep=np.array([a is not None for a in means]);mono=corr(rankdata(np.arange(10)[keep]),rankdata(np.array(means,dtype=float)[keep])) if keep.sum()>=3 else 0.
    raw=corr(rankdata(values[ymask]),rankdata(y)) if len(y)>=30 else 0.
    return {'ic':ic,'spread':spread,'monotonicity':mono,'raw_ic':raw,'group_returns':means,
            'n':len(x),'labeled':int(ymask.sum()),'top_codes':codes[ymask][bucket==9].tolist(),
            'bottom_codes':codes[ymask][bucket==0].tolist(),
            'residual_momentum_correlation':corr(res,mom),'residual_logcap_correlation':corr(res,np.log(np.asarray(cap,dtype=float))),
            'constant_residual':bool(constant)}

def aggregate(rows):
    a=np.array([r['ic'] for r in rows]);b=np.array([r['spread'] for r in rows]);s=a.std(ddof=1) if len(a)>1 else 0.
    m={'neutralized_rank_ic':float(a.mean()),'rank_icir':float(np.sqrt(12)*a.mean()/s) if s>1e-12 else 0.,
       'decile_spread':float(b.mean()),'group_monotonicity':float(np.mean([r['monotonicity'] for r in rows]))}
    tops=[set(r['top_codes']) for r in rows]
    turnover=[1.-len(x&y)/max(len(x),len(y),1) for x,y in zip(tops[:-1],tops[1:])]
    # Moving-block bootstrap of origins, not individual securities.
    rng=np.random.default_rng(317);boot=[];n=len(a)
    for _ in range(500):
        starts=rng.integers(0,n,size=(n+2)//3);ix=np.concatenate([(np.arange(3)+i)%n for i in starts])[:n]
        boot.append(a[ix].mean())
    d={'ic_sample_std':float(s),'ic_positive_fraction':float(np.mean(a>0)),
       'ic_block3_interval90':np.quantile(boot,[.05,.95]).tolist(),
       'mean_raw_ic':float(np.mean([r['raw_ic'] for r in rows])),
       'spread_downside_rms':float(np.sqrt(np.mean(np.minimum(b,0)**2))),
       'spread_positive_fraction':float(np.mean(b>0)),
       'top_membership_turnover':float(np.mean(turnover)) if turnover else 0.,
       'mean_labeled_fraction':float(np.mean([r['labeled']/r['n'] for r in rows])),
       'mean_group_returns':[float(np.mean(v)) if (v:=[r['group_returns'][g] for r in rows if r['group_returns'][g] is not None]) else None for g in range(10)],
       'payoff_interpretation':'Gross forecast attribution; no executable portfolio or transaction-cost claim.'}
    return m,d

def upgrade_share(snap):
    from pandas import DateOffset, Timestamp
    asof = Timestamp(str(snap['asof']))
    today = np.datetime64(asof.date(), 'D').astype(int)
    lower = np.datetime64((asof - DateOffset(months=3)).date(), 'D').astype(int)
    available = snap['event_available_day']
    within = np.flatnonzero((available > lower - 365) & (available <= today))
    width = len(snap['codes'])
    if not len(within):
        return np.zeros(width)[snap['eligible']]
    keys = [snap['event_' + key][within] for key in ('stock', 'broker', 'period_end')]
    ordered = within[np.lexsort((within, snap['event_pub_day'][within], available[within], *reversed(keys)))]
    stock, broker, period = (snap['event_' + key][ordered] for key in ('stock', 'broker', 'period_end'))
    days = available[ordered]
    new_book = np.r_[True, (stock[1:] != stock[:-1]) | (broker[1:] != broker[:-1]) | (period[1:] != period[:-1])]
    first = np.maximum.accumulate(np.where(new_book | np.r_[True, days[1:] != days[:-1]], np.arange(len(days)), 0))
    prior = np.maximum(0, first - 1)
    comparable = ~new_book[first] & (days - days[prior] <= 365)
    current = (days > lower) & (snap['event_horizon'][ordered] == 2)
    levels = snap['event_profit'][ordered]
    count = np.bincount(stock[current], minlength=width)
    upgrades = np.bincount(stock[current & comparable & (levels > levels[prior])], minlength=width)
    return np.divide(upgrades, count, out=np.zeros(width), where=count > 0)[snap['eligible']]


def paired_terms(metrics, matched_control_metrics):
    return {key: weight * (metrics[key] - matched_control_metrics[key]) / unit
            for key, weight, unit in [('neutralized_rank_ic', .65, .05), ('decile_spread', .25, .02),
                                      ('group_monotonicity', .10, .50)]}


def composite(metrics, matched_control_metrics):
    from math import fsum
    return fsum(paired_terms(metrics, matched_control_metrics).values())
