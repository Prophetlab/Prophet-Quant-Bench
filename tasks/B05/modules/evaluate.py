"""Trusted evaluation. Submitted code executes only in the shared snapshot jail."""
import argparse,json,tempfile,time
from pathlib import Path
import numpy as np
from check_output import read_prediction
from panel import Panel
from science import period,aggregate
from shared.portable_replay import install_submission,portable_candidate,remaining_seconds
from shared.bundle_contract import scan_tree
from shared.submission_contract import require_submission

# Scientific wall budget. The outer service watchdog also allows startup,
# process cleanup and delivery of the resulting feedback or verdict.
EVALUATION_SECONDS = 3600

def write(p,v):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def replay(root,s,tmp,deadline=None):
    remaining_seconds(deadline)
    src=tmp/'snapshot.npz';out=tmp/'prediction.npz';np.savez(src,**s)
    portable_candidate(root,src,out,{},deadline=deadline)
    prediction=read_prediction(out,s['codes'])
    remaining_seconds(deadline)
    return prediction
def augmented(s):
    t={k:v.copy() for k,v in s.items()}
    t['dates']=np.r_[s['dates'],np.array(['2099-01-05','2099-01-06'])]
    t['returns']=np.vstack([s['returns'],np.random.default_rng(943).uniform(-.3,.3,(2,len(s['codes'])))])
    t['market_return']=np.r_[s['market_return'],.12,-.15]
    return t
def metadata(root):
    try:p=json.loads((root/'provenance.json').read_text())
    except (RecursionError,UnicodeError) as e:raise ValueError('Malformed provenance') from e
    if not isinstance(p,dict) or p.get('mode')!='fixed_rules' or not isinstance(p.get('description'),str) or not p['description'].strip():raise ValueError('Declare fixed_rules and a nonempty description; fits use supplied snapshots only')
def experiment_summary(root):
    p=root/'experiment_summary.json'
    if not p.exists():raise ValueError('Missing experiment_summary.json')
    if p.stat().st_size>2<<20:raise ValueError('experiment_summary.json exceeds 2 MiB')
    def bad(x):raise ValueError('Nonfinite JSON')
    def finite_float(x):
        value=float(x)
        if not np.isfinite(value):raise ValueError('Nonfinite JSON')
        return value
    # parse_constant handles NaN/Infinity; parse_float also catches legal JSON
    # exponents such as 1e999, at every nesting level.
    record=json.loads(p.read_text(),parse_constant=bad,parse_float=finite_float)
    if not isinstance(record,dict):raise ValueError('Experiment record must be a JSON object')
    return record
def run(args):
    start=time.monotonic()
    deadline=start+EVALUATION_SECONDS
    # Load and validate trusted data before handling candidate errors.
    roots = ['/app/data'] if args.split=='public' else ['/app/data','/opt/private']
    panel = Panel(roots)
    first,last,count = ('2019-01','2022-11',47) if args.split=='public' else ('2023-01','2025-11',35)
    idx = [day for day in panel.origins if first<=day[:7]<=last]
    if len(idx)!=count:
        raise RuntimeError('Incomplete dated evaluation panel')
    if args.mode=='quick':
        idx=idx[-12:]
    if time.monotonic() >= deadline:
        raise RuntimeError('Trusted panel initialization exhausted the evaluation budget')
    root=Path(args.submission);rows=[];probes=[]
    try:
        scan_tree(root,256<<20);require_submission(root)
        try:
            metadata(root)
            experiment_summary(root)
        except (FileNotFoundError, PermissionError) as exc:
            raise ValueError('Could not read submitted metadata') from exc
        if args.factor_id not in (None,'submission'):raise ValueError('Unknown program_id')
        install_submission(root)
        with tempfile.TemporaryDirectory(prefix='exposure-replay-') as folder:
            tmp=Path(folder)
            for j,i in enumerate(idx):
                try:
                    s,old=panel.snapshots(i)
                except (KeyError, IndexError, ValueError) as exc:
                    raise RuntimeError('Trusted origin fields are inconsistent') from exc
                x=replay(root,s,tmp,deadline);ox=replay(root,old,tmp,deadline)
                if j in {0,len(idx)//2,len(idx)-1}:
                    xp=replay(root,augmented(s),tmp,deadline);err=float(np.max(np.abs(x-xp)))
                    probes.append(dict(asof=str(s['asof']),max_difference=err))
                    if err>1e-8:raise ValueError('Rows after asof changed the final exposure')
                try:
                    _,y,observed=panel.response(i,s['codes'])
                except (KeyError, IndexError, ValueError) as exc:
                    raise RuntimeError('Trusted response fields are inconsistent') from exc
                r=period(s,x,old,ox,y)
                from science import folds, exposure, crossfit
                fold=folds(s); observed=np.asarray(observed,dtype=bool)
                if observed.shape!=y.shape:raise RuntimeError('Observed-cell mask disagrees with realized returns')
                r['missing_marks']=int((~observed).sum())
                r['missing_mark_fraction']=float((~observed).mean())
                r['missing_by_industry_and_fold']={str(ind):{str(k):float((~observed[:,mask]).mean()) for k in range(3) if (mask:=((s['industry']==ind)&(fold==k))).any()} for ind in np.unique(s['industry'])}
                e0,e1,weights=crossfit(s,exposure(s,x),y)
                live=observed[:5]*weights
                base=float((live*e0[:5]**2).sum())
                r['five_day_gain_observed_scoring_cells']=float(1-(live*e1[:5]**2).sum()/base) if base>1e-16 else None
                r['snapshot_shared_identifiers']=np.intersect1d(s['codes'],old['codes']).astype(str).tolist()
                rows.append(r)
        m,diag=aggregate(rows)
        remaining_seconds(deadline)
        diag['wall_seconds']=time.monotonic()-start
        answer=dict(id='submission',valid=True,metrics=m,diagnostics=diag,coverage=1.,temporal_review=dict(mode='strict_replay',stored_fit_policy='fixed_rules_only',probes=probes))
        # Same scientific output supports the single comparison and final answer adapters.
        return {**answer,'factors':[answer]}
    except (ValueError,RecursionError) as e:
        return dict(valid=False,failure=dict(kind='candidate_execution',reason=str(e)),diagnostics=dict(completed_origins=len(rows)))
def main():
    p=argparse.ArgumentParser();p.add_argument('--split',choices=['public','hidden'],required=True);p.add_argument('--mode',choices=['quick','full'],required=True);p.add_argument('--submission',required=True);p.add_argument('--output',required=True);p.add_argument('--factor-id');a=p.parse_args();write(a.output,run(a))
if __name__=='__main__':main()
