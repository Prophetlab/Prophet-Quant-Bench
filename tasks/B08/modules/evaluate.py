"""Run fixed-rule monthly forecasts through the trusted snapshot replay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile

import numpy as np
sys.path.insert(0,"/app/tools")
from panel import load, permuted, schedule
from protocol import bundle, check_agreement, output_covariance
from science import measured_windows, replay
from runtime.portable_replay import install_submission, portable_candidate
from runtime.submission_layout import load as delivery_contract


class CandidateFailure(ValueError):
    pass


def candidate_call(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except (ValueError,TypeError,KeyError,RecursionError,OverflowError,np.linalg.LinAlgError,
            zipfile.BadZipFile,EOFError) as exc:
        raise CandidateFailure(str(exc)) from exc


def evaluate(root, split, mode, program_id=None, *, public=Path("/app/data"),
             private=Path("/opt/private"), manifest_path=Path("/opt/task/panel-contract.json")):
    roots=[public]
    first="2016-01-01"
    if split=="hidden":
        if not sorted(private.glob("market-*.npz")):
            raise FileNotFoundError("Missing private evaluation shards")
        roots.append(private)
        first=sorted(private.glob("market-*.npz"))[0].stem.split("-")[-1]+"-01-01"
    manifest=json.loads(manifest_path.read_text())
    for role,folder in zip(('public','hidden'),roots):
        entries = manifest[role]
        expected = {Path(entry['target']) for entry in entries}
        if not entries or expected != set(folder.glob('*.npz')):
            raise RuntimeError('Research shard set differs from the trusted manifest')
        for entry in entries:
            path=Path(entry['target'])
            with path.open('rb') as stream:
                if path.stat().st_size!=entry['bytes'] or hashlib.file_digest(stream,'sha256').hexdigest()!=entry['sha256']:
                    raise RuntimeError('Research shard differs from the trusted manifest')
    a=load(roots)
    omitted=[]
    pairs=schedule(a,first,mode,omitted)
    windows=measured_windows(a,pairs)
    contract=delivery_contract()
    if (contract['layout']!='single_program' or contract['program_files']!=['main.py','provenance.json'] or
            contract['root_documents']!=['experiment_summary.json']):
        raise RuntimeError('Unexpected trusted delivery contract')
    try:
        candidate_call(bundle,root,program_id)
        candidate_call(install_submission,root)
        with tempfile.TemporaryDirectory() as tmp:
            ip,op=Path(tmp)/"snapshot.npz",Path(tmp)/"forecast.npz"
            def predict(s):
                np.savez(ip,**s)
                op.unlink(missing_ok=True)
                try:
                    candidate_call(portable_candidate,root,ip,op,tmp)
                except FileNotFoundError as exc:
                    if exc.filename and Path(exc.filename).name=='prediction.npz':
                        raise CandidateFailure('Missing forecast') from exc
                    raise
                return candidate_call(output_covariance,op,s)
            s=windows[0][0]
            c=predict(s)
            repeated=predict(s)
            candidate_call(check_agreement,c,repeated)
            p=np.random.default_rng(49103).permutation(len(c))
            other=predict(permuted(s,p))
            undo=np.argsort(p)
            restored=other[np.ix_(undo,undo)]
            rho=candidate_call(check_agreement,c,restored,permutation=True)
            out=replay(a,pairs,predict,windows=windows)
            out['coverage']['omitted_partial_months']=omitted
            out["temporal_review"]=dict(mode="strict_replay",identical_repeat=np.array_equal(c,repeated),
                repeat_within_tolerance=True,permutation_correlation=rho)
            if split=="hidden":
                out["factors"]=[dict(id="submission",valid=True,metrics=out["metrics"],
                                     matched_control_metrics=out["matched_control_metrics"])]
            return out
    except CandidateFailure as exc:
        return {"valid":False,"failure":{"kind":"candidate","reason":str(exc)[-1400:]}}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--split",choices=["public","hidden"],required=True)
    p.add_argument("--mode",choices=["quick","full"],required=True)
    p.add_argument("--submission",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--factor-id")
    args=p.parse_args()
    os.environ.setdefault("QF_SUBMISSION_CONTRACT","/opt/task/delivery.json")
    result=evaluate(args.submission,args.split,args.mode,args.factor_id)
    args.output.write_text(json.dumps(result,allow_nan=False))
