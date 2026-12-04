import argparse,numpy as np
p=argparse.ArgumentParser();p.add_argument('--input');p.add_argument('--output');a=p.parse_args()
with np.load(a.input,allow_pickle=False) as z:
 c=z['codes'][z['eligible']]
np.savez(a.output,codes=c,values=np.zeros(len(c),dtype=float))
