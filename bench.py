#!/usr/bin/env python3
"""ProphetQuantBench local entry point (Linux containers, Python 3.11+ host)."""
import argparse
import json
import os
import tempfile
from pathlib import Path
from src.runtime import ROOT,checked_assets,checksum,measure,read,task,write
from src.solver import run_solver,AGENT
from src.adjudication import score_submission
def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('list')
    verify=sub.add_parser('verify');verify.add_argument('--assets',default=os.getenv('PQB_ASSETS'))
    for command in ('solve','score'):
        p=sub.add_parser(command);p.add_argument('task');p.add_argument('--assets',default=os.getenv('PQB_ASSETS'));p.add_argument('--output',type=Path,required=True)
        if command=='solve':
            p.add_argument('--harness',choices=['claude','codex','example'],default='claude')
            p.add_argument('--model');p.add_argument('--effort',default='high');p.add_argument('--agent-image',default=AGENT)
            p.add_argument('--test-feedback',action='store_true',help='Exercise the development tool in example mode')
        else:
            p.add_argument('--submission',type=Path,required=True)
            p.add_argument('--review',type=Path,help='Reuse a submission- and task-bound review JSON')
    a=parser.parse_args()
    if a.action=='list':
        for k,v in read(ROOT/'tasks/index.json').items():print(k,v)
        return
    assets=checked_assets(a.assets)
    parent=Path(os.environ.get('PQB_TMPDIR',str(assets.parent))).resolve()
    parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.pqb-run-',dir=parent) as scratch:
        old=tempfile.tempdir
        try:
            tempfile.tempdir=scratch
            execute(a,assets)
        finally:tempfile.tempdir=old

def execute(a,assets):
    if a.action=='verify':
        for rel,expected in read(ROOT/'release.json')['files'].items():
            if checksum(ROOT/rel)!=expected:raise ValueError('Repository file checksum mismatch: '+rel)
        m=read(assets/'manifest.json')
        if m['tasks']!=list(read(ROOT/'tasks/index.json')):raise ValueError('Task roster differs')
        for key in m['tasks']:
            if checksum(assets/'tasks'/(key+'.json'))!=m['layouts'][key]:raise ValueError('Changed data map: '+key)
        from src.runtime import object_path
        for h,size in m['objects'].items():
            f=object_path(assets,h)
            if f.stat().st_size!=size or checksum(f)!=h:raise ValueError('Asset mismatch: '+h)
        for rel,file in m.get('runtime',{}).items():
            path=(assets/rel).resolve()
            if not path.is_relative_to(assets) or path.stat().st_size!=file['bytes'] or checksum(path)!=file['sha256']:
                raise ValueError('Runtime checksum mismatch: '+rel)
        print(f"Verified {len(m['tasks'])} tasks and {len(m['objects'])} data objects.");return
    spec=task(a.task)
    if a.action=='solve':
        info=run_solver(spec,assets,a.output,a.harness,a.model,a.effort,a.agent_image,a.test_feedback)
        write(a.output/'run.json',info);print(json.dumps(info));return
    a.output.mkdir(parents=True,exist_ok=True)
    result=measure(spec,assets,a.submission,'evaluation')
    write(a.output/'measurement.json',result)
    if a.review and a.review.resolve().is_relative_to(a.submission.resolve()):raise ValueError('Select an evaluator-owned receipt outside the submission')
    review=read(a.review) if a.review else None
    verdict,record=score_submission(spec,a.submission,result,review)
    if record:write(a.output/'review.json',record)
    write(a.output/'verdict.json',verdict);print(json.dumps(verdict,allow_nan=False))
if __name__=='__main__':main()
