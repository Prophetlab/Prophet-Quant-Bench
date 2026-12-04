"""Reuse the public history prefix without republishing it in the private shard."""
import numpy as np

DAILY=('adjusted_close','raw_close','daily_return','float_cap','volume','amount')


def stitch(public, suffix):
    dates=public['dates']
    start=dates.searchsorted(str(suffix['prefix_start']))
    if not (dates[start]==suffix['prefix_start'] and dates[-1]<suffix['dates'][0]):
        raise ValueError('Invalid continuation boundary')
    historical=np.arange(start,len(dates))
    output=dict(suffix)
    del output['prefix_start']
    output['dates']=np.concatenate([dates[historical],suffix['dates']])
    output['month_index']=suffix['month_index']+len(historical)
    stock=np.searchsorted(suffix['codes'],public['codes'])
    broker=np.searchsorted(suffix['brokers'].astype(int),public['brokers'].astype(int))
    assert np.array_equal(suffix['codes'][stock],public['codes'])
    for name in DAILY:
        values=np.full((len(historical),len(suffix['codes'])),np.nan,dtype=public[name].dtype)
        values[:,stock]=public[name][historical]
        output[name]=np.concatenate([values,suffix[name]])
    mask=public['event_available_day']>=dates[start].astype('datetime64[D]').astype(int)
    for name in suffix:
        if name.startswith('event_'):
            values=public[name][mask]
            if name=='event_stock':
                values=stock[values].astype(values.dtype)
            elif name=='event_broker':
                mapped=broker[values]
                assert np.array_equal(public['brokers'][values],suffix['brokers'][mapped])
                values=mapped.astype(values.dtype)
            output[name]=np.concatenate([values,suffix[name]])
    return output
