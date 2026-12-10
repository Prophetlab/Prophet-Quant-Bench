"""Score an original or new solution with the standalone Harbor verifier."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,sys
def read(p):return json.loads(p.read_text())
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--submission',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--review',type=Path)
    args=ap.parse_args();root=Path(__file__).resolve().parents[2];tests=root/'tests'
    spec=read(tests/'contract.json');source=args.submission.resolve();out=args.output.resolve()
    if source.is_symlink() or not source.is_dir() or any(p.is_symlink() for p in source.rglob('*')):raise ValueError('Unbound submission directory')
    if out.exists() and any(out.iterdir()):raise ValueError('Choose an empty output directory')
    out.mkdir(parents=True,exist_ok=True)
    tag='pqb-standalone-'+read(tests/'independent/gain-policy.json')['instruction_sha256'][:16]
    subprocess.run(['docker','build','--network=none','--pull=false','-t',tag,str(root/'environment')],check=True)
    cmd=['docker','run','--rm','--network','none','--security-opt','no-new-privileges','--pids-limit','192','--cpus',str(spec['resources']['replay_cpu']),'--memory',str(spec['resources']['replay_memory_gib'])+'g','-v',str(tests)+':/tests:ro','-v',str(source)+':/app/submission:ro','-v',str(out)+':/logs/verifier:rw',tag,'sh','/tests/test.sh']
    if args.review:(out/'review.json').write_bytes(args.review.read_bytes())
    first=subprocess.run(cmd)
    if first.returncode:
        if args.review or not (out/'measurement.json').is_file() or not os.environ.get('JUDGE_API_KEY'):first.check_returncode()
        import business_judge
        measurement=read(out/'measurement.json')
        conf=read(tests/'independent/business-policy.json')
        business_judge.INSTRUCTION=(root/'instruction.md').read_text()
        labels=[business_judge.judge(conf,source,m) for m in measurement.get('factors') or [measurement]]
        files={p.relative_to(source).as_posix():{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in sorted(source.rglob('*')) if p.is_file() and not any(i in ('.git','__pycache__') for i in p.relative_to(source).parts)}
        def dg(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
        (out/'review.json').write_text(json.dumps({'task_id':spec['id'],'submission_sha256':dg(files),'measurement_sha256':dg(measurement),'labels':labels}))
        subprocess.run(cmd,check=True)
    print((out/'verdicts.json').read_text())
if __name__=='__main__':main()
