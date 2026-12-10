"""Measure one final submission and the executable baseline on both complete windows."""
import argparse,json,math,shutil,subprocess,tempfile
from pathlib import Path
from statistics import mean
def index(path):return json.loads(Path(path).read_text(encoding='utf8'))
def compute(rows,metrics):
    if not rows or any(not v.get('valid') or v.get('eligible') is False for v in rows):return None
    origins=set();values=[]
    for row in rows:
        ctrl=row.get('matched_control_metrics')
        origins.add('matched' if ctrl is not None else 'levels')
        total=0.
        for m in metrics:
            k=m['key'];v=row['metrics'][k]
            if ctrl is not None:
                v-=ctrl[k]
                if m.get('transform')=='relative_to_control':
                    if ctrl[k]<=1e-12:raise ValueError('Invalid control scale')
                    v/=ctrl[k]
                if m.get('penalty_excess_only'):v=max(0.,v)
            elif m.get('transform') or m.get('penalty_excess_only'):raise ValueError('Missing matched control')
            total+=v*m['direction']*m['weight']/m['unit']
        if not math.isfinite(total):raise ValueError('Non-finite measurement')
        values.append(total)
    if len(origins)!=1:raise ValueError('Mixed metric origins')
    return origins.pop(),mean(values)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--task-dir',type=Path,required=True);ap.add_argument('--submission',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();pkg=a.task_dir.resolve();src=a.submission.resolve()
    c=index(pkg/'tests/contract.json');policy=index(pkg/'tests/independent/gain-policy.json')
    if not src.is_dir() or any(p.is_symlink() for p in src.rglob('*')):raise ValueError('Provide a regular submission directory')
    tag='pqb-independent-'+policy['instruction_sha256'][:16]
    subprocess.run(['docker','build','--pull=false','--network=none','-t',tag,str(pkg/'environment')],check=True)
    windows={}
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        for split in ('public','hidden'):
            for role,folder in [('baseline',pkg/'solution/baseline'),('model',src)]:
                layout=c['delivery']; ids=[None]
                reg=folder/layout.get('registry_file','factors.json')
                if layout.get('layout')=='registry' and reg.is_file():
                    ids=index(reg)[layout['selected_key']]
                    if not ids or len(set(ids))!=len(ids):raise ValueError('Invalid nomination registry')
                noms=ids if split=='public' else [None]; vals=[]
                for it,nom in enumerate(noms):
                    out=tmp/(role+split+str(it));out.mkdir()
                    mounts=['-v',str(folder)+':/app/submission:ro','-v',str(out)+':/out:rw']
                    if split=='hidden':
                        mounts+=['-v',str(pkg/'tests/engine')+':/opt/task:ro']
                        for row in index(pkg/'tests/evaluation-data.json'):
                            mounts+=['-v',str(pkg/'tests/inputs'/row['sha256'])+':'+row['mount']+':ro']
                    cmd=['docker','run','--rm','--network','none','--security-opt','no-new-privileges','--pids-limit','192','--cpus',str(policy['cpu']),'--memory',str(policy['memory_gib'])+'g',*mounts,tag,*c['evaluation']['command'],'--split',split,'--mode','full','--submission','/app/submission','--output','/out/result.json']
                    if nom:cmd+=['--factor-id',nom]
                    subprocess.run(cmd,check=True,timeout=c['evaluation']['total_timeout_seconds']+60)
                    r=index(out/'result.json')
                    if not r.get('valid'):vals=[];break
                    factors=r.get('factors') or [r]
                    if ids!=[None] and split=='hidden' and [f.get('id') for f in factors]!=ids:raise ValueError('Final nominees do not match')
                    if nom and any(f.get('id',nom)!=nom for f in factors):raise ValueError('Public nomination mismatch')
                    vals.extend(factors)
                windows[role+'-'+split]=compute(vals,c['policy']['metrics'])
    result={'tau':policy['tau'],'p':None,'q':None,'score':None,'status':'unavailable'}
    if all(windows.values()):
        deltas=[]
        for split in ['public','hidden']:
            ma,m=windows['model-'+split];ba,b=windows['baseline-'+split]
            if ma!=ba:raise ValueError('Model and baseline metric origins differ')
            deltas.append(m-b)
        p,q=deltas;tau=policy['tau'];result.update(p=p,q=q)
        if max(abs(p),abs(q))<tau:result.update(status='near_zero')
        elif min(p,q)<=0:result.update(status='both_nonpositive' if max(p,q)<=0 else 'public_only' if p>0 else 'hidden_only',score=0.)
        else:
            r=min(p,q)/max(p,q);result.update(status='positive_pair',score=200*r/(1+r))
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result))
if __name__=='__main__':main()
