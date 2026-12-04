"""Create a causal research snapshot; no candidate execution or private scoring."""
from pathlib import Path
import argparse
import numpy as np
from core import snapshot

p=argparse.ArgumentParser();p.add_argument('--asof',required=True);p.add_argument('--output',required=True);a=p.parse_args()
with np.load('/app/data/history.npz',allow_pickle=False) as z:d={k:z[k] for k in z.files}
q=np.flatnonzero(d['months']==a.asof)
if len(q)!=1:raise ValueError('Choose an observed public month-end')
Path(a.output).parent.mkdir(parents=True,exist_ok=True);np.savez(a.output,**snapshot(d,int(q[0])))
