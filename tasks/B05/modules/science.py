"""Incremental exposure attribution: all numerical rules, independent of replay."""
import hashlib
import math
import numpy as np

STYLES = ['Size','NonlinearSize','Beta','Momentum','ResidualVolatility',
          'Liquidity','BookToPrice','EarningsYield','Growth','Leverage']
METRICS = [{'key': 'short_gain', 'weight': 0.45, 'unit': 0.1, 'direction': 1}, {'key': 'dependence_gain', 'weight': 0.35, 'unit': 0.2, 'direction': 1}, {'key': 'lower_quartile_gain', 'weight': 0.15, 'unit': 0.1, 'direction': 1}, {'key': 'refresh_distance', 'weight': 0.05, 'unit': 1.0, 'direction': -1}]

def design(s):
    inds=np.unique(s['industry'])
    # A full set of industry dummies spans the market intercept.
    return np.column_stack([(s['industry'][:,None]==inds).astype(float),s['styles']])

def residualize(x,b,w):
    sw = np.sqrt(w)
    weighted_design = b * sw[:, None]
    coef = np.linalg.lstsq(weighted_design, sw * x, rcond=1e-10)[0]
    # Accumulate x - B@coef as one compensated dot product per stock. A
    # rounded fitted value can otherwise obscure a small absolute residual.
    multipliers = [1.0, *(-coef).tolist()]
    rows = np.column_stack((x, b)).tolist()
    residual = np.fromiter((math.sumprod(row, multipliers) for row in rows),
                           dtype=np.float64, count=len(x))
    # Project out coefficient error on its own scale before applying the
    # absolute RMS floor. Both solves use the same retained singular space.
    correction = np.linalg.lstsq(weighted_design, sw * residual, rcond=1e-10)[0]
    return residual - b @ correction

def exposure(s,x):
    b=design(s); w=np.sqrt(s['cap']);w/=w.sum()
    m=np.median(x); mad=np.median(np.abs(x-m))
    if mad>1e-12:x=np.clip(x,m-5*mad,m+5*mad)
    # The industry intercepts span a characteristic that is constant within every
    # industry. Handle that exact null before a large offset can amplify roundoff.
    if all(np.ptp(x[s['industry']==k]) == 0 for k in np.unique(s['industry'])):
        return np.zeros_like(x,dtype=float)
    x=residualize(x,b,w)
    norm=np.sqrt(np.sum(w*x*x))
    return x/norm if norm>1e-10 else np.zeros_like(x)

def folds(s):
    out=np.empty(len(s['codes']),int)
    for k in np.unique(s['industry']):
        ids=np.flatnonzero(s['industry']==k)
        ids=sorted(ids,key=lambda i:hashlib.sha256(str(s['codes'][i]).encode()).hexdigest())
        for j,i in enumerate(ids):out[i]=j%3
    return out

def crossfit(s,x,y):
    """Fit future daily factor returns on two folds, predict the third fold."""
    b=design(s);w=np.sqrt(s['cap']); w/=w.sum(); fold=folds(s)
    p0=np.zeros_like(y,dtype=float);p1=p0.copy()
    for k in range(3):
        train=fold!=k; test=~train; sw=np.sqrt(w[train])
        for z,p in [(b,p0),(np.column_stack([b,x]),p1)]:
            coef=np.linalg.lstsq(z[train]*sw[:,None],y[:,train].T*sw[:,None],rcond=1e-10)[0]
            p[:,test]=(z[test]@coef).T
    if not np.any(x):
        p1 = p0
    return y-p0,y-p1,w

def energy(e):
    # Uncentered cross-stock second moments, off-diagonal energy only.
    g=e@e.T
    return max(0.,float(np.sum(g*g)-np.sum(np.sum(e*e,axis=0)**2)))/(len(e)**2)

def period(s,x,old,oldx,y):
    y=np.asarray(y,dtype=float)
    x=exposure(s,x);ox=exposure(old,oldx)
    e0,e1,w=crossfit(s,x,y)
    mse0=(e0*e0)@w;mse1=(e1*e1)@w
    gains={str(h):float(1-mse1[:h].sum()/max(mse0[:h].sum(),1e-16)) for h in [1,5,20]}
    sig=np.maximum(np.std(s['returns'][-63:].astype(float),axis=0,ddof=1),.005)
    a=e0/sig*np.sqrt(w);b=e1/sig*np.sqrt(w)
    d0=energy(a);d1=energy(b)
    dep=(1-d1/d0) if d0>1e-16 else None
    _,i,j=np.intersect1d(s['codes'],old['codes'],return_indices=True)
    u=x[i];v=ox[j]; nu=np.linalg.norm(u);nv=np.linalg.norm(v)
    cos=float(u@v/(nu*nv)) if min(nu,nv)>1e-12 else (1. if max(nu,nv)<=1e-12 else 0.)
    refresh=float(1-min(1.,abs(cos)))
    stress=np.argsort(mse0)[-5:]
    from scipy.stats import rankdata
    ranks=rankdata(x);future=np.prod(1+y,axis=0)-1
    ic=float(np.corrcoef(ranks,rankdata(future))[0,1]) if np.std(ranks)>1e-12 else 0.
    ordered=np.argsort(x,kind='stable');deciles=[float(np.mean(future[z])) for z in np.array_split(ordered,10)]
    z=np.column_stack([design(s),x]);sw=np.sqrt(w)
    fitted=np.linalg.lstsq(z*sw[:,None],y.T*sw[:,None],rcond=1e-10)[0]
    er=y.T-z@fitted;rank=np.linalg.matrix_rank(z)
    variance=np.sum(w[:,None]*er*er,axis=0)/max(1,len(x)-rank)
    se=np.sqrt(np.maximum(0,np.linalg.pinv(z.T@(w[:,None]*z),rcond=1e-10)[-1,-1]*variance))
    tstat=np.divide(fitted[-1],se,out=np.zeros(20),where=se>1e-15)
    return dict(date=str(s['asof']),short_gain=gains['5'],dependence_gain=dep,
        refresh_distance=refresh,horizon_gain=gains,
        stress_gain=float(1-mse1[stress].sum()/max(mse0[stress].sum(),1e-16)),
        baseline_mse=float(mse0.mean()),augmented_mse=float(mse1.mean()),
        dependence_energy_before=d0,dependence_energy_after=d1,
        exposure_cosine=cos,common_stock_count=len(i),
        weighted_orthogonality=float(np.max(np.abs(design(s).T@(w*x)))),
        exposure_rms=float(np.sqrt(w@(x*x))),max_abs_exposure=float(np.max(np.abs(x))),
        rank_ic_20=ic,decile_returns_20=deciles,
        factor_return_daily_mean=float(fitted[-1].mean()),factor_return_daily_std=float(fitted[-1].std(ddof=1)),
        mean_abs_t=float(np.mean(np.abs(tstat))),abs_t_above_two=float(np.mean(np.abs(tstat)>2)))

def aggregate(rows):
    def calc(r):
        return dict(short_gain=float(np.mean([v['short_gain'] for v in r])),
            dependence_gain=float(np.mean([v['dependence_gain'] for v in r if v['dependence_gain'] is not None])) if any(v['dependence_gain'] is not None for v in r) else None,
            lower_quartile_gain=float(np.quantile([v['short_gain'] for v in r],.25,method='linear')),
            refresh_distance=float(np.mean([v['refresh_distance'] for v in r])))
    m=calc(rows)
    return m,dict(periods=rows,by_year={y:calc([r for r in rows if r['date'][:4]==y]) for y in sorted({r['date'][:4] for r in rows})},
        positive_gain_fraction=float(np.mean([r['short_gain']>0 for r in rows])),
        mean_stress_gain=float(np.mean([r['stress_gain'] for r in rows])),
        horizon_gain={str(h):float(np.mean([r['horizon_gain'][str(h)] for r in rows])) for h in [1,5,20]})

def raw(m):return sum(v['weight']*v['direction']*m[v['key']]/v['unit'] for v in METRICS)
