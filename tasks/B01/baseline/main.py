import argparse,numpy as np
from revision_state import predict
p=argparse.ArgumentParser();p.add_argument('--input');p.add_argument('--output');a=p.parse_args()
with np.load(a.input,allow_pickle=False) as q:z={k:q[k] for k in q.files}
keep=z['event_available_day']<=np.datetime64(str(z['asof']),'D').astype(int)
for k in list(z):
 if k.startswith('event_'):z[k]=z[k][keep]
e=z['eligible'];v=predict(z,kind='baseline');np.savez(a.output,codes=z['codes'][e],values=v[e])
