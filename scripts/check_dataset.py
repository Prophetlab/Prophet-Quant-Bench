"""Check a local dataset checkout against its file manifest and executable tasks."""
import argparse
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(path):return json.loads(path.read_text(encoding='utf-8'))
def main():
    parser=argparse.ArgumentParser();parser.add_argument('dataset',type=Path);args=parser.parse_args()
    data=args.dataset.resolve();manifest=load(data/'manifest.json');index=load(ROOT/'tasks/index.json')
    if manifest['tasks']!=list(index):raise ValueError('Task IDs differ')
    for rel,info in manifest['files'].items():
        src=(data/rel).resolve()
        if not src.is_relative_to(data):raise ValueError('Invalid dataset path')
        with src.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
        if src.stat().st_size!=info['bytes'] or actual!=info['sha256']:raise ValueError('File changed: '+rel)
    for key in index:
        row=load(data/'tasks'/(key+'.json'))
        if row['question']!=(ROOT/'tasks'/key/'instruction.md').read_text(encoding='utf-8'):raise ValueError('Instruction mismatch: '+key)
        if row['judge_system_prompt']!=(data/'prompts/judge'/(key+'.txt')).read_text(encoding='utf-8').rstrip('\n'):raise ValueError('Review guidance mismatch: '+key)
    print(f'Verified {len(index)} assignments.')
if __name__=='__main__':main()
