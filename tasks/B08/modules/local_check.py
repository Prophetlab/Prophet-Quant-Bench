"""Measure saved public forecasts against the dated comparisons."""
import argparse
import json
from pathlib import Path
from panel import load,schedule
from protocol import output_covariance
from science import replay

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--data",type=Path,default=Path("/app/data"),help="Public shard directory")
    p.add_argument("--predictions",type=Path,required=True)
    p.add_argument("--mode",choices=["quick","full"],default="quick")
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    a=load([args.data])
    def forecast(s):
        return output_covariance(args.predictions/(str(s["asof"])+".npz"),s)
    omitted=[]
    result=replay(a,schedule(a,"2016-01-01",args.mode,omitted),forecast)
    result['coverage']['omitted_partial_months']=omitted
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps(result["diagnostics"]["scoring"]))
