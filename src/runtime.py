"""Docker execution, task inputs and content-addressed replay data."""
from pathlib import Path
from contextlib import contextmanager
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import uuid

ROOT=Path(__file__).resolve().parents[1]
SCIENCE='prophetquant/science:v1'
AGENT='prophetquant/agent:v1'

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
def checksum(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def task(key):
    if key not in read(ROOT/'tasks/index.json'):raise ValueError('Unknown task ID: '+key)
    return read(ROOT/'tasks'/key/'task.json')
def docker(*args,check=True,capture=False,**kwargs):
    return subprocess.run(['docker',*map(str,args)],check=check,capture_output=capture,**kwargs)
def mount(path,target,read_only=True):
    path=Path(path).resolve(strict=True)
    if ',' in str(path) or ',' in target:raise ValueError('Docker mount paths may not contain commas')
    return ['--mount','type=bind,source='+str(path)+',target='+target+(',readonly' if read_only else '')]
def object_path(assets,sha):
    if len(sha)!=64 or any(c not in '0123456789abcdef' for c in sha):raise ValueError('Invalid data digest')
    return assets/'objects'/sha[:2]/sha
def checked_assets(location):
    if not location:raise ValueError('Set PQB_ASSETS or pass --assets pointing to the extracted replay assets')
    assets=Path(location).resolve(strict=True)
    manifest=assets/'manifest.json'
    if checksum(manifest)!=read(ROOT/'release.json')['assets_manifest_sha256']:
        raise ValueError('Select the replay assets matching this repository release')
    if read(manifest)['format']!='prophetquant-assets-v1':raise ValueError('Unexpected asset manifest')
    return assets
def ensure_science(assets):
    if docker('image','inspect',SCIENCE,check=False,capture=True).returncode==0:return
    base=(ROOT/'environment/base-image.txt').read_text().strip()
    if docker('image','inspect',base,check=False,capture=True).returncode:
        docker('load','-i',assets/'runtime/python-base.tar.gz')
    docker('image','inspect',base,capture=True);docker('tag',base,'prophetquant/python:3.12.14')
    with tempfile.TemporaryDirectory() as td:
        ctx=Path(td);shutil.copy2(ROOT/'environment/Dockerfile',ctx/'Dockerfile')
        shutil.copy2(ROOT/'environment/requirements.lock',ctx/'requirements.lock')
        shutil.copytree(assets/'runtime/wheels',ctx/'wheels')
        docker('build','--network=none','-t',SCIENCE,ctx)
def ensure_agent(assets,image):
    ensure_science(assets)
    if docker('image','inspect',image,check=False,capture=True).returncode==0:return
    if image!=AGENT:raise ValueError('Requested agent image is unavailable')
    from .cli_packages import build
    build(image)
def data_mounts(assets,key,stage):
    layout=read(assets/'tasks'/(key+'.json'))
    entries=list(layout['development'])
    if stage=='evaluation':entries+=layout['evaluation']
    flags=[]
    for item in entries:
        path=object_path(assets,item['sha256'])
        if path.stat().st_size!=item['bytes'] or checksum(path)!=item['sha256']:
            raise ValueError('Data verification failed for '+item['mount'])
        flags+=mount(path,item['mount'])
    return flags
def materialize(spec,assets,role,workspace):
    dest=Path(workspace)/role;dest.mkdir(parents=True,exist_ok=True)
    for name,ref in spec['modules'][role].items():
        target=(dest/name).resolve()
        if not target.is_relative_to(dest.resolve()):raise ValueError('Invalid module location')
        if 'file' in ref:source=ROOT/'tasks'/spec['id']/ref['file']
        else:
            source=object_path(assets,ref['asset'])
            if checksum(source)!=ref['asset']:raise ValueError('Task resource checksum mismatch')
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    return dest
def tree_digest(source):
    from stat import S_ISREG,S_ISDIR
    source=Path(source)
    if source.is_symlink() or not source.is_dir():raise ValueError('Expected a submission directory')
    files={}
    for p in sorted(source.rglob('*')):
        rel=p.relative_to(source)
        if any(x in ('.git','__pycache__') for x in rel.parts):continue
        st=p.lstat()
        if p.is_symlink() or not (S_ISDIR(st.st_mode) or S_ISREG(st.st_mode) and st.st_nlink==1):raise ValueError('Unexpected linked file: '+str(rel))
        if p.is_file():files[rel.as_posix()]={'sha256':checksum(p),'bytes':st.st_size}
    return hashlib.sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def measure(spec,assets,submission,stage,mode='full',choice=None):
    ensure_science(assets)
    name='pqb-score-'+uuid.uuid4().hex[:12]
    with tempfile.TemporaryDirectory() as td:
        wd=Path(td);output=wd/'out';output.mkdir()
        tools=materialize(spec,assets,'tools',wd)
        role='dev-eval' if stage=='development' and 'dev-eval' in spec['modules'] else 'eval'
        engine=materialize(spec,assets,role,wd)
        contract=wd/'submission-contract.json';write(contract,spec['delivery'])
        flags=mount(engine,'/opt/task')+mount(tools,'/app/tools')+mount(submission,'/app/submission')+mount(output,'/out',False)
        flags+=mount(contract,'/run/submission-contract.json')+data_mounts(assets,spec['id'],stage)
        args=[*spec['evaluation']['command'],'--split','public' if stage=='development' else 'hidden','--mode',mode,'--submission','/app/submission','--output','/out/result.json']
        for name in spec.get('sandbox_modules',()):
            flags+=mount(engine/name,'/opt/replay-sandbox/'+name)
        if choice:args+=['--factor-id',choice]
        try:
            docker('run','--rm','--name',name,'--network','none','--security-opt','no-new-privileges','--pids-limit','192','--cpus',spec['resources']['replay_cpu'],'--memory',str(spec['resources']['replay_memory_gib'])+'g','-e','QF_SUBMISSION_CONTRACT=/run/submission-contract.json','-e','PYTHONPATH=/opt/task:/app/tools',*flags,SCIENCE,*args,timeout=spec['evaluation']['total_timeout_seconds']+30)
        finally:docker('rm','-f',name,check=False,capture=True)
        result=read(output/'result.json')
        if type(result.get('valid')) is not bool:raise ValueError('The evaluator returned an incomplete measurement')
        return result
