"""Revision magnitude, breadth, prior-consensus innovation and momentum residuals."""
import argparse
import numpy as np
import pandas as pd
from scipy.stats import rankdata

def records(z,earliest=None):
    s=z['event_stock'];b=z['event_broker'];fy=z['event_period_end'];v=z['event_profit'];d=z['event_available_day'];p=z['event_pub_day']
    old=np.full(len(s),np.nan);cons=np.full(len(s),np.nan)
    state={};start=0
    while start<len(s):
        end=int(np.searchsorted(d,d[start],side='right'));today=int(d[start])
        for i in range(start,end):
            if earliest is not None and today<=earliest:continue
            book=state.get((int(s[i]),int(fy[i])),{})
            own=book.get(int(b[i]))
            if own is not None and today-own[0]<=365:old[i]=own[1]
            pool=[x[1] for x in book.values() if today-x[0]<=180]
            if pool:cons[i]=np.mean(pool)
        for i in range(start,end):state.setdefault((int(s[i]),int(fy[i])),{})[int(b[i])]=(today,float(v[i]))
        start=end
    delta=np.full(len(s),np.nan)
    valid=np.isfinite(old)&(np.abs(old)>1e-12)
    delta[valid]=(v[valid]-old[valid])/np.abs(old[valid])
    innov=np.isfinite(cons)&np.isfinite(old)&(((v>old)&(v>cons))|((v<old)&(v<cons)))
    nextyear=z['event_horizon']==2
    return old,cons,delta,innov,nextyear

def factors(z,window=None):
    n=len(z['codes']);day=np.datetime64(str(z['asof']),'D').astype(int)
    lower=np.datetime64((pd.Timestamp(str(z['asof']))-pd.DateOffset(months=3)).date(),'D').astype(int) if window is None else day-window
    old,cons,delta,innov,nextyear=records(z,earliest=lower)
    valid=(z['event_available_day']>lower)&(z['event_available_day']<=day)&nextyear
    stock=z['event_stock'];up=np.isfinite(old)&(z['event_profit']>old)
    count=np.bincount(stock[valid],minlength=n)
    ans=np.zeros((n,4))
    for col,mask in [(0,valid&np.isfinite(delta)),(2,valid&np.isfinite(delta)&innov)]:
        num=np.bincount(stock[mask],weights=delta[mask],minlength=n);den=np.bincount(stock[mask],minlength=n)
        ans[:,col]=np.divide(num,den,out=np.zeros(n),where=den>0)
    for col,mask in [(1,valid&up),(3,valid&up&innov)]:
        ans[:,col]=np.divide(np.bincount(stock[mask],minlength=n),count,out=np.zeros(n),where=count>0)
    return ans

def predict(z,kind='reference',window=None):
    a=factors(z,window);e=z['eligible'];out=np.zeros(len(e));m=z['momentum63'][e].astype(float)
    if kind=='baseline':out=a[:,1]
    elif kind=='raw_magnitude':out=a[:,0]
    elif kind=='unadjusted':out=a.mean(axis=1)
    else:
        m=(m-m.mean())/max(m.std(),1e-12);X=np.column_stack([np.ones(len(m)),m]);parts=[]
        for j in range(4):
            x=a[e,j];lo,hi=np.quantile(x,[.01,.99]);x=np.clip(x,lo,hi)
            res=x-X@np.linalg.lstsq(X,x,rcond=None)[0]
            parts.append((res-res.mean())/max(res.std(),1e-12))
        out[e]=np.mean(parts,axis=0)
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('--input');p.add_argument('--output');a=p.parse_args()
    with np.load(a.input,allow_pickle=False) as q:z={k:q[k] for k in q.files}
    keep=z['event_available_day']<=np.datetime64(str(z['asof']),'D').astype(int)
    for k in list(z):
        if k.startswith('event_'):z[k]=z[k][keep]
    values=predict(z);e=z['eligible'];np.savez(a.output,codes=z['codes'][e],values=values[e])

if __name__=='__main__':main()
