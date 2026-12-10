"""Independent assessments for recorded or newly supplied submissions."""
import argparse,json,shutil,subprocess,sys,tempfile
from pathlib import Path
from lib.runtime import ROOT, read, files_at
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['capability','gain-consistency'])
    ap.add_argument('task',choices=read(ROOT/'collection.json')['tasks'])
    ap.add_argument('--submission',type=Path,required=True)
    ap.add_argument('--public-feedback',type=Path);ap.add_argument('--config',type=Path)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();key=args.task;task=ROOT/'tasks'/key
    from panel import prepare
    cmdroot=ROOT/'shared/runtime/independent'
    if args.action=='capability' and not args.config:ap.error('capability requires --config')
    with tempfile.TemporaryDirectory() as wd:
        wd=Path(wd);src=args.submission.resolve()
        feedback=args.public_feedback.resolve() if args.public_feedback else None
        if args.action=='capability':
            cmd=[sys.executable,str(cmdroot/'assess.py'),'--task',str(task/'instruction.md'),'--card',str(task/'scoring/independent/rubric.json'),'--submission',str(src),'--config',str(args.config.resolve()),'--output',str(args.output.resolve())]
            if feedback:cmd+=['--public-feedback',str(feedback)]
        else:
            from lib.runtime import ensure_science
            ensure_science(ROOT/'shared')
            prepared=wd/'task';prepare(key,prepared)
            cmd=[sys.executable,str(cmdroot/'gains.py'),'--task-dir',str(prepared),'--submission',str(src),'--output',str(args.output.resolve())]
        subprocess.run(cmd,check=True)
