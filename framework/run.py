#!/usr/bin/env python3
"""One entry point for version 2 quantitative research collections."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
RUNTIME=ROOT/'shared/runtime'
sys.path[:0]=[str(RUNTIME/'receiver'),str(RUNTIME)]
def read(p):
    return json.loads(p.read_text(encoding='utf-8'))

def main():
    if len(sys.argv)>1 and sys.argv[1] in ('capability','gain-consistency'):
        sys.path.insert(0,str(RUNTIME/'independent'))
        from collection_entry import main as assess
        return assess()
    index=read(ROOT/'collection.json')
    if index['format']!='prophetquant-collection/v2':
        raise ValueError('Unsupported collection format')
    ap=argparse.ArgumentParser(description='Inspect, prepare, solve or score one research task.')
    actions=ap.add_subparsers(dest='action',required=True)
    actions.add_parser('list');actions.add_parser('verify')
    for name in ('prepare','solve','grade'):
        p=actions.add_parser(name)
        p.add_argument('task',choices=index['tasks'])
        p.add_argument('--output',type=Path,required=True)
        if name=='prepare':
            p.add_argument('--files-only',action='store_true',help='Assemble a standalone task without starting Docker')
        elif name=='grade':
            g=p.add_mutually_exclusive_group()
            g.add_argument('--submission',type=Path);g.add_argument('--reference',action='store_true');g.add_argument('--baseline',action='store_true')
            p.add_argument('--review',type=Path)
        else:
            p.add_argument('--harness',default='example');p.add_argument('--model');p.add_argument('--effort',default='high');p.add_argument('--test-feedback',action='store_true')
    a=ap.parse_args()
    if a.action=='list':
        for k,v in index['tasks'].items():print(k,v['title'])
        return
    if a.action=='verify':
        manifest=read(ROOT/'FILES.json')
        for n,h in manifest.items():
            path=(ROOT/n).resolve(strict=True)
            if not path.is_relative_to(ROOT):raise ValueError('Invalid file location')
            with path.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=h:raise ValueError('Checksum mismatch: '+n)
        print('Verified',len(manifest),'files.');return
    backend=index['tasks'][a.task]['backend']
    if backend=='panel':
        from panel import dispatch
    elif backend=='image':
        from image_task import dispatch
    else:raise ValueError('Unsupported task execution backend')
    dispatch(a)
if __name__=='__main__':main()
