"""Single-task Harbor verifier. Research submissions execute in the task's numerical replay sandbox."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from paired_score import grade

def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
def checksum(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def identity(src):
    files={}
    for p in sorted(src.rglob('*')):
        if any(n in ('__pycache__','.git') for n in p.relative_to(src).parts):continue
        if p.is_symlink():raise ValueError('Linked submission file')
        if p.is_file():files[p.relative_to(src).as_posix()]={'bytes':p.stat().st_size,'sha256':checksum(p)}
    return hashlib.sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def main():
    folder=Path(__file__).resolve().parent
    spec=read(folder/'contract.json');source=Path('/app/submission');out=Path('/logs/verifier');out.mkdir(parents=True,exist_ok=True)
    for row in read(folder/'evaluation-data.json'):
        data=folder/'inputs'/row['sha256']
        if data.stat().st_size!=row['bytes'] or checksum(data)!=row['sha256']:raise ValueError('Evaluation data verification failed')
        mount=Path(row['mount']);mount.parent.mkdir(parents=True,exist_ok=True)
        if not mount.exists():mount.symlink_to(data)
        elif checksum(mount)!=row['sha256']:raise ValueError('Conflicting evaluation mount')
    review=read(folder/'reviews.json')
    key=identity(source)
    if not source.is_dir() or not any(source.iterdir()):
        measurement={'valid':False,'failure':{'reason':'Submission directory is empty'}}
    else:
        shutil.copytree(folder/'engine',Path('/opt/task'),dirs_exist_ok=True)
        env={**os.environ,'PYTHONPATH':'/opt/task:/app/tools','QF_SUBMISSION_CONTRACT':'/run/submission-contract.json','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
        write('/run/submission-contract.json',spec['delivery'])
        target=out/'measurement.json'
        subprocess.run([*spec['evaluation']['command'],'--split','hidden','--mode','full','--submission',str(source),'--output',str(target)],env=env,check=True,timeout=spec['evaluation']['total_timeout_seconds'])
        measurement=read(target)
    write(out/'measurement.json',measurement)
    if measurement.get('valid'):
        items=measurement.get('factors') or [measurement]
        if key in review:labels=review[key]
        else:
            supplied=out/'review.json'
            if not supplied.is_file():raise RuntimeError('A review for this new submission is required. Use the task score.sh with JUDGE_API_URL, JUDGE_API_KEY and JUDGE_MODEL, or supply --review.')
            saved=read(supplied)
            signature=hashlib.sha256(json.dumps(measurement,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
            if saved.get('task_id')!=spec['id'] or saved.get('submission_sha256')!=key or saved.get('measurement_sha256')!=signature:
                raise ValueError('Review does not match the submitted program and its measurements')
            labels=saved['labels']
        if len(items)!=len(labels):raise ValueError('Review count differs from measured outputs')
        for row,label in zip(items,labels):
            row['eligible']=bool(row.get('eligible',True) and label['eligible']);row['consistency_severity']=label['consistency_severity']
    result=grade(spec['policy'],measurement,spec['control']);raw=result['value']
    baseline=spec['executable_baseline_raw']
    excess=raw-baseline if result['valid'] else 0.
    score=max(0.,min(1.,excess))
    write(out/'verdicts.json',{'raw':raw,'baseline_raw':baseline,'excess_raw':excess,'score':score,'valid':result['valid'],'quantitative':result.get('quantitative'),'net_judge_deduction':result.get('net_judge_deduction'),'terms':result.get('terms',[])})
    (out/'reward.txt').write_text(str(score)+'\n')
if __name__=='__main__':main()
