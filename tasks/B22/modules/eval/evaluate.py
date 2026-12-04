import argparse
import json
from pathlib import Path
import numpy as np
import market
import historical
from types import SimpleNamespace
from isolated import CallbackBudget,JAIL,install_submission,policy_session
from shared.bundle_contract import validate


def replay(t,mode):
    budget=CallbackBudget()
    records={k:[] for k in ['candidate','baseline','forecast_only','schedule_only']}
    twap=SimpleNamespace(forecast=historical.forecast,allocate=lambda s,q:np.full(len(q),1/q.shape[1]))
    records['twap']=[]
    for episode in market.episodes(t,mode):
        r,_=episode.run(historical)
        records['baseline'].extend(r)
        rr,_=episode.run(twap)
        records['twap'].extend(rr)
        paths=['candidate'] if mode=='quick' else ['candidate','forecast_only','schedule_only']
        for path in paths:
            with policy_session(budget) as policy:
                r,_=episode.run(policy,path)
            records[path].extend(r)
    values={k:market.metrics(v) for k,v in records.items() if v}
    stress={}
    if mode=='full':
        for label,settings in [('latency_60s',{'delay':60}),('participation_2_5pct',{'participation':.025})]:
            observed=[];matched=[]
            for episode in market.episodes(t,'quick',**settings):
                with policy_session(budget) as policy:
                    rr,_=episode.run(policy)
                observed.extend(rr)
                rr,_=episode.run(historical)
                matched.extend(rr)
            stress[label]={'candidate':market.metrics(observed),'baseline':market.metrics(matched),'parents':len(matched)}
    scored=market.compare(values['candidate'],values['baseline'])
    groups=market.diagnostics(records['candidate'])
    periods={}
    for d in sorted({r['date'] for r in records['candidate']}):
        observed,anchor=[market.metrics([r for r in records[k] if r['date']==d]) for k in ('candidate','baseline')]
        periods[d]={'observed':observed,'baseline':anchor}
    if not all(np.isfinite(v) for v in scored.values()):raise ValueError('Nonfinite metric from numerical output')
    return dict(valid=True,metrics=scored,periods=periods,coverage={'parents':len(records['candidate']),'sides':2},
                diagnostics={'raw':values,'stress':stress,'groups':groups,'baseline_groups':market.diagnostics(records['baseline'])},
                factors=[dict(id='submission',valid=True,metrics=scored)])
def evaluate(source,path,mode):
    t=market.load(path)   # Input and schema errors are infrastructure errors.
    required={'orders','names','days','volume','live_bid','bid','ask','daily_volume','minute_volume','minute_move'}
    if not required<=t.keys() or not len(t['orders']):raise RuntimeError('Incomplete registered market tape')
    if any(not (JAIL/name).is_file() for name in ('worker.py','policy_output.py','usr/local/bin/python')):
        raise RuntimeError('Replay runtime is incomplete')
    try:
        validate(source,1,1)
        p=json.loads((source/'provenance.json').read_text())
        if not isinstance(p,dict) or p.get('mode')!='fixed_rules' or p.get('model_files')!=[]:raise ValueError('Expected fixed_rules provenance and empty model_files')
        if not isinstance(json.loads((source/'experiment_summary.json').read_text()),dict):raise ValueError('Expected a JSON experiment record')
    except (ValueError,FileNotFoundError) as exc:
        return {'valid':False,'failure':{'kind':'candidate_submission','reason':str(exc)[:1500]}}
    try:
        install_submission(source)
        return replay(t,mode)
    except (ValueError,OverflowError) as exc:
        return {'valid':False,'failure':{'kind':'candidate_submission','reason':str(exc)[:1500]}}
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--split',choices=['public','hidden'],required=True)
    parser.add_argument('--mode',choices=['quick','full'],required=True)
    parser.add_argument('--submission',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--factor-id',choices=['submission'])
    args=parser.parse_args()
    tape='/app/data/market.npz' if args.split=='public' else '/opt/private/market.npz'
    result=evaluate(args.submission,tape,args.mode)
    args.output.write_text(json.dumps(result,allow_nan=False))
if __name__=='__main__':main()
