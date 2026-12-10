"""Run a research session with separate model egress and development feedback."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from .runtime import ROOT,SCIENCE,AGENT,checked_assets,data_mounts,docker,ensure_agent,ensure_science,materialize,measure,mount,read,tree_digest,write

def stage_example(spec,dest):
    dest.mkdir(parents=True,exist_ok=True)
    from .runtime import files_at
    task=ROOT/'tasks'/spec['id']
    with tempfile.TemporaryDirectory() as td:
        src=Path(td)/'baseline'
        files_at(task,task/'solution/baseline',task/'solution/baseline-manifest.json',src)
        return _example_from(spec,dest,src)

def _example_from(spec,dest,src):
    contract=spec['delivery'];name='comparison'
    if contract['layout']=='registry':
        f=src/contract['registry_file']
        if f.exists():
            shutil.copytree(src,dest,dirs_exist_ok=True)
            return read(f)[contract['selected_key']][0]
        program=dest/contract['directory']/name
        shutil.copytree(src,program)
        entry={'id':name,'path':f"{contract['directory']}/{name}",'direction':1,'hypothesis':spec['policy']['control']}
        write(dest/contract['registry_file'],{contract['entries_key']:[entry],contract['selected_key']:[name]})
        for file in contract.get('root_documents',[]):
            if (src/file).is_file():shutil.copyfile(src/file,dest/file)
            elif file.endswith('.json'):write(dest/file,{'method':spec['policy']['control']})
            else:(dest/file).write_text(spec['policy']['control']+'\n')
    else:
        shutil.copytree(src,dest,dirs_exist_ok=True)
        return 'submission'
    return name
def handle_feedback(spec,assets,submission,req,responses,usage):
    if not re.fullmatch('[0-9a-f]{32}',req.stem) or req.is_symlink() or req.stat().st_size>16384:return
    target=responses/(req.stem+'.json')
    if target.exists():return
    try:
        args=read(req);parameter=spec['delivery']['id_parameter'];mode=args.get('mode');selection=args.get(parameter)
        if set(args)!={parameter,'mode'} or mode not in ('quick','full') or not isinstance(selection,str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,31}',selection):raise ValueError('Invalid evaluate arguments')
        if usage[mode]>=spec['feedback'][mode+'_limit']:raise ValueError('Development feedback budget exhausted')
        with tempfile.TemporaryDirectory() as td:
            snap=Path(td)/'submission'
            shutil.copytree(submission,snap,symlinks=True)
            tree_digest(snap)
            if spec['feedback'].get('optional_public_table'):
                contract=spec['delivery'];entry=snap
                if contract['layout']=='registry':
                    registry=read(snap/contract['registry_file'])
                    ref=next(x for x in registry[contract['entries_key']] if x['id']==selection)
                    entry=(snap/ref['path']).resolve()
                    if not entry.is_relative_to(snap.resolve()):raise ValueError('Program path outside submission')
                if (entry/'factor.csv').is_file():
                    from .factor_table import install_public_adapter
                    install_public_adapter(snap,selection,contract)
            value=measure(spec,assets,snap,'development',mode,selection)
            fields=('valid','metrics','diagnostics','failure','coverage','periods','by_year','temporal_review','matched_control_metrics','paired_contributions')
            value={k:value[k] for k in fields if k in value}
            usage[mode]+=1
    except (ValueError,KeyError,FileNotFoundError,StopIteration) as e:
        value={'valid':False,'reason':str(e) or 'Program not found'}
    temp=target.with_suffix('.tmp');write(temp,value);os.replace(temp,target)
def run_solver(spec,assets,out,harness='claude',model=None,effort='high',agent_image=AGENT,test_feedback=False):
    if out.exists() and any(out.iterdir()):raise ValueError('Choose a new output directory for this run')
    out.mkdir(parents=True,exist_ok=True);submission=out/'submission';work=out/'work'
    submission.mkdir();work.mkdir();submission.chmod(0o777);work.chmod(0o777)
    example=harness=='example'
    if not example:
        if not model:raise ValueError('Choose a model with --model')
        if not os.getenv('MODEL_API_KEY') or not os.getenv('MODEL_BASE_URL'):raise ValueError('Set MODEL_API_KEY and MODEL_BASE_URL')
        ensure_agent(assets,agent_image)
    else:ensure_science(assets)
    name='pqb-'+uuid.uuid4().hex[:12];relay=name+'-relay';volume=name+'-socket'
    with tempfile.TemporaryDirectory() as td:
        wd=Path(td);requests=wd/'requests';responses=out/'feedback';cfg=wd/'settings'
        for p in (requests,responses,cfg):p.mkdir()
        requests.chmod(0o777)
        tools=materialize(spec,assets,'tools',wd);parameter=spec['delivery']['id_parameter']
        choice=stage_example(spec,wd/'example') if example else None
        write(cfg/'tool.json',{'name':'evaluate','description':'Run a development measurement for the nominated program.','input_schema':{'type':'object','properties':{parameter:{'type':'string'},'mode':{'type':'string','enum':['quick','full']}},'required':[parameter,'mode'],'additionalProperties':False}})
        write(cfg/'run.json',{'model':model,'effort':effort,'harness':harness,'test_feedback':test_feedback,'choice':choice,'id_parameter':parameter})
        args=['run','--rm','--name',name,'--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','256','--tmpfs','/tmp:rw,nosuid,nodev,mode=1777','--tmpfs','/home/researcher:rw,nosuid,nodev,mode=1777','--user',str(getattr(os,'getuid',lambda:65534)() or 65534),'--cpus',str(spec['resources']['cpu']),'--memory',str(spec['resources']['memory_gib'])+'g','-w','/app/work']
        for path,target,r in [(ROOT/'shared/runtime/receiver/harness','/runner',True),(cfg,'/runner-config',True),(ROOT/'tasks'/spec['id']/'instruction.md','/app/instruction.md',True),(tools,'/app/tools',True),(work,'/app/work',False),(submission,'/app/submission',False),(requests,'/feedback/requests',False),(responses,'/feedback/replies',True)]:
            args+=mount(path,target,r)
        args+=data_mounts(assets,spec['id'],'development')
        if example:args+=mount(wd/'example','/example')
        try:
            if not example:
                docker('volume','create',volume,capture=True)
                e={**os.environ,'PQB_API_STYLE':harness}
                ca_args=[]
                if os.getenv('PQB_CA_BUNDLE'):
                    ca_args=mount(os.environ['PQB_CA_BUNDLE'],'/run/model-ca.pem')+['-e','SSL_CERT_FILE=/run/model-ca.pem']
                docker('run','-d','--rm','--name',relay,'--network',os.getenv('PQB_EGRESS_NETWORK','bridge'),'--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','-v',volume+':/relay',*mount(ROOT/'shared/runtime/receiver/harness','/runner'),'-e','MODEL_API_KEY','-e','MODEL_BASE_URL','-e','PQB_API_STYLE',*ca_args,SCIENCE,'python','-B','/runner/gateway.py',env=e,capture=True)
                for _ in range(80):
                    if docker('exec',relay,'test','-S','/relay/model.sock',check=False,capture=True).returncode==0:break
                    time.sleep(.15)
                else:raise RuntimeError('Model gateway did not start')
                args+=['-v',volume+':/relay:ro']
            args+=[SCIENCE if example else agent_image,'python','-B','/runner/native.py']
            deadline=time.monotonic()+spec['resources']['wall_seconds'];usage={'quick':0,'full':0}
            with (out/'session.jsonl').open('wb') as log, (out/'session.stderr').open('wb') as err:
                proc=subprocess.Popen(['docker',*args],stdout=log,stderr=err)
                try:
                    while proc.poll() is None:
                        if time.monotonic()>=deadline:raise TimeoutError('Research session time limit reached')
                        for req in sorted(requests.glob('*.json')):handle_feedback(spec,assets,submission,req,responses,usage)
                        time.sleep(.25)
                    if proc.returncode:raise RuntimeError('Research session exited with code '+str(proc.returncode)+'; see session.stderr')
                finally:
                    if proc.poll() is None:docker('rm','-f',name,check=False,capture=True);proc.wait()
            return {'task_id':spec['id'],'submission':str(submission),'sha256':tree_digest(submission),'feedback':usage}
        finally:
            docker('rm','-f',name,relay,check=False,capture=True)
            if not example:docker('volume','rm',volume,check=False,capture=True)
