"""Write public month-end snapshots."""
import argparse
from pathlib import Path
import numpy as np
from panel import load,schedule,snapshot

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--data",type=Path,default=Path("/app/data"),help="Public shard directory")
    p.add_argument("--output",type=Path,required=True)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--asof")
    g.add_argument("--mode",choices=["quick","full"])
    a=p.parse_args()
    panel=load([a.data])
    if a.asof:
        origins=[t for t,_ in schedule(panel,"2014-01-01") if panel["dates"][t]==a.asof]
        if len(origins)!=1:raise SystemExit("Choose a complete month-end from December 2013 onward")
        a.output.parent.mkdir(parents=True,exist_ok=True)
        np.savez(a.output,**snapshot(panel,origins[0])[0])
    else:
        a.output.mkdir(parents=True,exist_ok=True)
        for t,_ in schedule(panel,"2016-01-01",a.mode):
            np.savez(a.output/(panel["dates"][t]+".npz"),**snapshot(panel,t)[0])
