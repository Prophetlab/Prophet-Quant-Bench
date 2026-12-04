import numpy as np

def forecast(s):
    return s['curve_quantiles'].copy()

def allocate(s, q):
    # Median revisions tilt the historical mean-share clock.
    weight=s['mean_volume']*(q[:,:,1]+1)/(s['curve_quantiles'][:,:,1]+1)
    total=weight.sum(axis=1)
    return np.divide(weight[:,0],total,out=np.full(len(total),1/weight.shape[1]),where=total>0)
