#!/usr/bin/env python3
"""Prepare an independent Harbor directory or replay one recorded submission."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[3]
ASSETS=ROOT/'shared'
from lib.runtime import ensure_science, ensure_agent, object_path, checksum, materialize, read, write, SCIENCE
from lib.solver import run_solver

from lib.runtime import copy_file,files_at

def prepare(key,dest):
    task=ROOT/'tasks'/key;spec=read(task/'task.json')
    if dest.exists() and any(dest.iterdir()):raise ValueError('Choose an empty directory for the standalone task')
    dest.mkdir(parents=True,exist_ok=True)
    for n in ('instruction.md','task.toml'):copy_file(task/n,dest/n)
    for n in ('environment','solution','tests'):
        (dest/n).mkdir(exist_ok=True)
    env=dest/'environment';tests=dest/'tests'
    copy_file(ASSETS/'runtime/harbor/Dockerfile',env/'Dockerfile')
    copy_file(ASSETS/'runtime/harbor/solve.sh',dest/'solution/solve.sh')
    files_at(task,task/'solution/reference',task/'solution/reference-manifest.json',dest/'solution/reference')
    write(env/'submission-contract.json',spec['delivery'])
    with tempfile.TemporaryDirectory(dir=dest) as temp:
        temp=Path(temp)
        tools=materialize(spec,ASSETS,'tools',temp);shutil.copytree(tools,env/'fs/app/tools',dirs_exist_ok=True)
        dev=materialize(spec,ASSETS,'dev-eval' if 'dev-eval' in spec['modules'] else 'eval',temp)
        shutil.copytree(dev,env/'fs/opt/task',dirs_exist_ok=True)
        evaluator=materialize(spec,ASSETS,'eval',temp)
        shutil.copytree(evaluator,tests/'engine',dirs_exist_ok=True)
        for n in spec.get('sandbox_modules',()):copy_file(evaluator/n,env/'fs/opt/replay-sandbox'/n)
    for n in ('test.sh','grade.py'):copy_file(ASSETS/'runtime/harbor'/n,tests/n)
    copy_file(ASSETS/'runtime/receiver/lib/paired_score.py',tests/'paired_score.py')
    for n in ('reviews.json','contract.json'):copy_file(task/'scoring'/n,tests/n)
    layout=read(task/'data.json')
    for stage,entries in layout.items():
        for row in entries:
            obj=object_path(ASSETS,row['sha256'])
            if obj.stat().st_size!=row['bytes'] or checksum(obj)!=row['sha256']:raise ValueError('Input checksum mismatch: '+row['mount'])
            target=PurePosixPath(row['mount'])
            if not target.is_absolute() or '..' in target.parts:raise ValueError('Invalid dataset mount')
            out=env/'fs'/target.relative_to('/') if stage=='development' else tests/'inputs'/row['sha256']
            copy_file(obj,out)
    write(tests/'evaluation-data.json',layout['evaluation'])
    for p in (tests/'test.sh',dest/'solution/solve.sh'):p.chmod(0o755)
    files_at(task,task/'solution/baseline',task/'solution/baseline-manifest.json',dest/'solution/baseline')
    shutil.copytree(ASSETS/'runtime/independent',tests/'independent',dirs_exist_ok=True)
    for n in ('rubric.json','gain-policy.json','business-policy.json'):
        copy_file(task/'scoring/independent'/n,tests/'independent'/n)
    return spec

def docker(args,**kw):return subprocess.run(['docker',*map(str,args)],**kw)
def tag(key):
    return 'prophetquant/v05-'+key.lower()+':'+read(ROOT/'collection.json')['tasks'][key]['build_id']
def build(key):
    ensure_science(ASSETS)
    image=tag(key)
    if docker(['image','inspect',image],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
        with tempfile.TemporaryDirectory() as wd:
            task=Path(wd)/'task';prepare(key,task)
            docker(['build','--network=none','--pull=false','-t',image,task/'environment'],check=True)
    return image

def score(a):
    key=a.task;task=ROOT/'tasks'/key;spec=read(task/'task.json')
    image=build(key);out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):raise ValueError('Choose an empty score output directory')
    with tempfile.TemporaryDirectory() as wd:
        wd=Path(wd);prepared=wd/'task';prepare(key,prepared);sub=wd/'submission'
        if a.submission:
            if not a.submission.is_dir():raise ValueError('Supply a submission directory')
            if any(p.is_symlink() for p in a.submission.rglob('*')):raise ValueError('Linked submission file')
            if (a.submission.parent/'final-submission-manifest.json').is_file():
                files_at(task,a.submission,a.submission.parent/'final-submission-manifest.json',sub)
            else:shutil.copytree(a.submission,sub)
        elif a.baseline:files_at(task,task/'solution/baseline',task/'solution/baseline-manifest.json',sub)
        else:sub=prepared/'solution/reference'
        if a.review:copy_file(a.review,out/'review.json')
        cmd=['run','--rm','--network','none','--security-opt','no-new-privileges','--cpus',spec['resources']['replay_cpu'],'--memory',str(spec['resources']['replay_memory_gib'])+'g','--pids-limit','192','-v',str(prepared/'tests')+':/tests:ro','-v',str(sub)+':/app/submission:ro','-v',str(out)+':/logs/verifier:rw',image,'sh','/tests/test.sh']
        first=docker(cmd)
        if first.returncode:
            if a.review or not (out/'measurement.json').exists() or not os.environ.get('JUDGE_API_KEY'):first.check_returncode()
            from lib.adjudication import judge
            from lib.runtime import tree_digest
            result=read(out/'measurement.json');items=result.get('factors') or [result]
            answers=[judge(spec,sub,item) for item in items]
            sig=hashlib.sha256(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
            write(out/'review.json',{'task_id':key,'submission_sha256':tree_digest(sub),'measurement_sha256':sig,'labels':answers})
            docker(cmd,check=True)
        print((out/'verdicts.json').read_text().strip())

def dispatch(a):
    if a.action=='prepare':
        dest=a.output.resolve()
        prepare(a.task,dest)
        for n in ('offline_base.py','Dockerfile','requirements.lock','base-image.txt','python-base.tar.gz'):
            copy_file(ASSETS/'runtime'/n,dest/'offline'/n)
        shutil.copytree(ASSETS/'runtime/wheels',dest/'offline/wheels')
        if not a.files_only:
            ensure_science(ASSETS)
        print(dest)
    elif a.action=='grade':
        score(a)
    else:
        spec=read(ROOT/'tasks'/a.task/'task.json')
        print(json.dumps(run_solver(spec,ASSETS,a.output.resolve(),a.harness,a.model,a.effort,test_feedback=a.test_feedback)))
