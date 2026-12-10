import numpy as np

def forecast(s):
    # Partially pool the observed pace with the historical level. The
    # persistence of a volume shock diminishes over the remaining session.
    slot=int(s['slot'][0])
    hist=s['history_volume']
    prior=hist[:,:,:slot].sum(axis=2)
    scale=np.maximum(1,np.median(prior,axis=1))
    seen=s['today_volume'][:,:slot].sum(axis=1)
    log_ratio=np.log((seen+.35*scale+1)/(np.median(prior,axis=1)+.35*scale+1))
    lead=np.arange(s['mean_volume'].shape[1])
    elasticity=.62*np.exp(-lead/14)
    elasticity[lead>=26-slot]*=.3
    multiplier=np.exp(np.clip(log_ratio,-2,2)[:,None]*elasticity)
    return s['curve_quantiles']*multiplier[:,:,None]

def allocate(s,q):
    # Estimate capacity under a downside volume scenario. Compare costly
    # displayed liquidity now with future slices, allowing for inventory risk.
    room=np.maximum(1,np.minimum(.05*(.35*q[:,:,0]+.65*q[:,:,1]),s['depth_profile']))
    costs=s['spread_profile'].copy()
    live=s['spread_bp']
    costs[:,0]=np.where(live>=0,.75*live+.25*costs[:,0],costs[:,0])
    depth=s['depth']
    room[:,0]=np.where(depth>0,.5*room[:,0]+.5*np.minimum(room[:,0]*2,depth),room[:,0])
    typical=np.maximum(1,np.median(costs,axis=1))
    liquidity=room/(1+costs/typical[:,None])
    carry=np.cumsum(s['risk_mass'],axis=1)-s['risk_mass']
    carry/=np.maximum(1e-14,s['risk_mass'].sum(axis=1)[:,None])
    weights=liquidity*np.exp(-2.4*carry)
    normal=weights[:,0]/weights.sum(axis=1)
    reserve=1-.75*room[:,1:].sum(axis=1)/np.maximum(1,s['remaining'])
    plan=np.maximum(1.7*normal,reserve)
    return np.clip(plan,0,1)
