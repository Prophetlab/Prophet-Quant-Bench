"""Trusted replay. Candidate code sees only one causal snapshot in the shared jail."""
from pathlib import Path
import argparse,json,os,stat,tempfile,zipfile,time
import numpy as np
from core import snapshot,origin_metrics,aggregate,upgrade_share,paired_terms
from replay.portable_replay import install_submission,portable_candidate
from replay.submission_layout import entries,load
from replay.submission_contract import require_submission

def regular(p,limit):
    s=p.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>limit:raise ValueError('Expected bounded regular unlinked file: '+p.name)

def tree(root):
    total=0
    if root.is_symlink():raise ValueError('Submission root is a link')
    for p in root.rglob('*'):
        if p.is_symlink():raise ValueError('Submission contains a symbolic link')
        if p.is_dir():continue
        regular(p,256<<20);total+=p.stat().st_size
        if total>256<<20:raise ValueError('Submission exceeds 256 MiB')
        if p.suffix.lower() not in {'.py','.json','.md','.csv','.txt'}:raise ValueError('Only source, configuration and research text/table files are permitted; stored fitted binaries are not supported')

def provenance(sub,split):
    require_submission(sub,load());regular(sub/'provenance.json',2<<20)
    p=json.loads((sub/'provenance.json').read_text())
    if not isinstance(p,dict) or p.get('mode')!='fixed_rules' or not isinstance(p.get('description'),str) or not p['description'].strip():raise ValueError('provenance requires mode fixed_rules and description')
    if split=='hidden' and p.get('public_table_only'):raise ValueError('Final replay requires inference code')
    if p.get('model_files'):raise ValueError('Stored fitted models are not permitted; estimate using the current snapshot')
    return p

def read_output(path,codes):
    regular(path,8<<20)
    with zipfile.ZipFile(path) as z:
        if len(z.infolist())!=2 or sum(x.file_size for x in z.infolist())>8<<20:raise ValueError('NPZ expanded size or member limit')
    with np.load(path,allow_pickle=False) as z:
        if set(z.files)!={'codes','values'}:raise ValueError('Output keys must be codes and values')
        c=z['codes'];v=z['values']
        if c.dtype.kind!='U' or c.shape!=codes.shape or not np.array_equal(c,codes):raise ValueError('Output every eligible code exactly once in supplied order')
        if v.shape!=codes.shape or v.dtype.kind not in 'fi' or not np.isfinite(v).all() or np.any(np.abs(v.astype(float))>1e6):raise ValueError('Output values must be finite real numbers, not bool, with absolute value at most 1e6')
        return v.astype(float)

def future_probe(s):
    p={k:v.copy() if hasattr(v,'copy') else v for k,v in s.items()}
    day=np.datetime64(str(s['asof']),'D').astype(int)+1
    future=str(np.datetime64(int(day),'D'));p['dates']=np.append(s['dates'],future)
    for k in ['adjusted_close','raw_close','daily_return','float_cap','volume','amount']:
        p[k]=np.concatenate([s[k],np.full((1,len(s['codes'])),12345.,dtype=s[k].dtype)])
    if len(s['event_stock']):
        for k in list(s):
            if k.startswith('event_'):
                extra=s[k][-min(64,len(s[k])):].copy()
                if k in ['event_pub_day','event_available_day']:extra[:]=day
                if k=='event_profit':extra[:]=987654321.
                p[k]=np.concatenate([s[k],extra])
    return p

def panel(split):
    p=Path('/app/data/history.npz') if split=='public' else Path('/opt/private/history.npz')
    # Deliberately outside candidate-error catch: trusted faults must exit nonzero.
    with np.load(p,allow_pickle=False) as z:d={k:z[k] for k in z.files}
    if split=='hidden':
        from continuation import stitch
        with np.load('/app/data/history.npz',allow_pickle=False) as public:d=stitch(dict(public),d)
    required={'event_period_end','event_horizon','dates','codes','months','month_index','labels','eligible','industry','momentum63','adjusted_close','raw_close','daily_return','float_cap','amount','volume','event_stock','event_broker','event_fiscal_year','event_profit','event_pub_day','event_available_day'}
    if not required<=d.keys() or d['labels'].shape!=d['eligible'].shape or not np.all(d['dates'][1:]>d['dates'][:-1]):raise RuntimeError('Corrupt trusted panel')
    if split=='public' and str(d['dates'][-1])!='2023-12-29':raise RuntimeError('Public extent mismatch')
    width=len(d['codes']);months=d['month_index'];eligible=d['eligible']
    if (not np.all(d['codes'][1:]>d['codes'][:-1]) or np.any(months<0)
        or not np.array_equal(d['dates'][months],d['months']) or eligible.dtype!=bool
        or eligible.shape!=(len(months),width)
        or any(d[key].shape!=eligible.shape for key in ('industry','momentum63'))
        or any(d[key].shape!=(len(d['dates']),width) for key in ('adjusted_close','raw_close','daily_return','float_cap','volume','amount'))
        or any(d[key].shape!=d['event_profit'].shape for key in d if key.startswith('event_'))
        or np.any(np.diff(d['event_available_day'])<0) or np.any(d['event_pub_day']>=d['event_available_day'])
        or np.any((d['event_stock']<0)|(d['event_stock']>=width)) or not np.isfinite(d['event_profit']).all()
        or not np.isfinite(d['momentum63'][eligible]).all() or not np.isfinite(d['float_cap'][months][eligible]).all()
        or np.any(d['float_cap'][months][eligible]<=0) or not np.isfinite(d['adjusted_close'][months][eligible]).all()):
        raise RuntimeError('Corrupt trusted market inputs')
    return d

class CandidateError(ValueError):
    pass


def prediction(sub, work, codes, runner):
    output = work/'prediction.npz'
    output.unlink(missing_ok=True)
    try:
        runner(sub, work/'snapshot.npz', output, {})
    except ValueError as exc:
        raise CandidateError(str(exc)) from exc
    try:
        return read_output(output, codes)
    except (ValueError, FileNotFoundError, EOFError, zipfile.BadZipFile) as exc:
        raise CandidateError(str(exc)) from exc


def paired_summary(rows, controls):
    metrics, diagnostics = aggregate(rows)
    matched, _ = aggregate(controls)
    terms = paired_terms(metrics, matched)
    diagnostics.update(matched_control_metrics=matched, paired_contributions=terms)
    return dict(metrics=metrics, matched_control_metrics=matched, paired_contributions=terms,
                diagnostics=diagnostics, periods=len(rows))


def one(sub,d,ix,split,runner=portable_candidate):
    try:
        declared=provenance(sub,split)
    except (ValueError, FileNotFoundError) as exc:
        raise CandidateError(str(exc)) from exc
    install_submission(sub);rows=[];controls=[];times=[];started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='revision-replay-') as tmp:
        work=Path(tmp)
        for q in ix:
            s=snapshot(d,int(q));np.savez(work/'snapshot.npz',**s)
            e=s['eligible'];codes=s['codes'][e]
            then=time.monotonic();values=prediction(sub,work,codes,runner);times.append(time.monotonic()-then)
            j=np.searchsorted(d['codes'],codes);labels=d['labels'][q,j]
            sample=(labels,s['float_cap'][-1,e],s['momentum63'][e],s['industry'][e],codes)
            r=origin_metrics(values,*sample)
            control=origin_metrics(upgrade_share(s),*sample)
            control['asof']=str(s['asof']);controls.append(control)
            # Report ordinary diagnostics without unbounded security lists.
            r['asof']=str(s['asof']);rows.append(r)
            if q==ix[0] and not declared.get('public_table_only'):
                np.savez(work/'snapshot.npz',**future_probe(s))
                probed=prediction(sub,work,codes,runner)
                if not np.allclose(values,probed,atol=1e-10,rtol=1e-10):raise CandidateError('Prediction changed after adding only post-asof synthetic rows')
    summary=paired_summary(rows,controls);diagnostics=summary['diagnostics'];by_year={}
    for year in sorted({r['asof'][:4] for r in rows}):
        by_year[year]=paired_summary([r for r in rows if r['asof'].startswith(year)],
                                     [r for r in controls if r['asof'].startswith(year)])
    diagnostics['origins']=[{k:v for k,v in r.items() if k not in ['top_codes','bottom_codes']} for r in rows]
    diagnostics['matched_control_origins']=[{k:v for k,v in r.items() if not k.endswith('_codes')} for r in controls]
    diagnostics['replay_seconds']={'total':time.monotonic()-started,'max_origin':max(times),'mean_origin':float(np.mean(times))}
    return {'valid':True,**summary,'by_year':by_year,'coverage':1.,
            'temporal_review':{'mode':'table_then_replay','public_table_only':bool(declared.get('public_table_only')),
                               'candidate_sees':'one causal snapshot, new process per origin','stored_models':'prohibited','future_rows_delivered':False}}

def failure(exc):return {'valid':False,'failure':{'kind':'candidate','reason':str(exc)}}

def evaluate(sub,split,mode,ident=None):
    d=panel(split)
    lo,hi=('2022-01-01','2023-10-31') if split=='public' else ('2024-07-01','2026-06-30')
    ix=np.flatnonzero((d['months']>=lo)&(d['months']<=hi))
    expected=np.arange(np.datetime64(lo,'M'),np.datetime64(hi,'M')+1)
    if not np.array_equal(d['months'][ix].astype('datetime64[M]'),expected):raise RuntimeError('Incomplete trusted origin grid')
    if mode=='quick':ix=ix[-8:]
    if not np.any(d['eligible'][ix]&np.isfinite(d['labels'][ix])):raise RuntimeError('Trusted evaluation origins or mature labels unavailable')
    sub=Path(sub)
    try:
        tree(sub);c=load();programs=entries(sub,c,allow_single_comparison=True)
        is_registry=(sub/c.get('registry_file','factors.json')).exists()
        if is_registry:
            for name in c.get('root_documents',[]):
                regular(sub/name,2<<20)
                if not (sub/name).read_text().strip():raise ValueError('Empty required research document')
                if name.endswith('.json') and not isinstance(json.loads((sub/name).read_text()),dict):raise ValueError('Research JSON must be an object')
            if len(programs)!=1:raise ValueError('Nominate exactly one final signal')
            key,folder,meta=programs[0]
            if meta.get('direction')!=1 or isinstance(meta.get('direction'),bool) or not isinstance(meta.get('hypothesis'),str) or not meta['hypothesis'].strip():raise ValueError('Declare direction=1 and an economic hypothesis')
            if ident and ident!=key:raise ValueError('Request the nominated factor ID')
        elif ident:raise ValueError('Public feedback requires the registry')
    except (ValueError,FileNotFoundError,KeyError,TypeError,zipfile.BadZipFile) as exc:return failure(exc)
    try:res=one(folder if is_registry else sub,d,ix,split)
    except CandidateError as exc:res=failure(exc)
    if not is_registry:return res
    return {'id':key,**res} if ident or not res['valid'] else {'valid':True,'factors':[{'id':key,**res}]}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--split',choices=['public','hidden'],required=True);p.add_argument('--mode',choices=['quick','full'],required=True);p.add_argument('--submission',required=True);p.add_argument('--output',required=True);p.add_argument('--factor-id');a=p.parse_args()
    ans=evaluate(a.submission,a.split,a.mode,a.factor_id);Path(a.output).write_text(json.dumps(ans,allow_nan=False))
