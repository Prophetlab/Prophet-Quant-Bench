"""Prepare verified Linux/amd64 native CLI binaries in a transient Docker context."""
import base64
import hashlib
import os
import shutil
import tarfile
import tempfile
import urllib.request
from pathlib import Path
from .runtime import ROOT,docker,read,checksum

def build(image):
    lock=read(ROOT/'shared/runtime/agent.lock.json')
    cache=os.getenv('PQB_CLI_ARCHIVES')
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp);ctx=root/'build';bins=ctx/'binaries';bins.mkdir(parents=True)
        for item in lock:
            archive=Path(cache)/item['url'].rsplit('/',1)[1] if cache else root/item['url'].rsplit('/',1)[1]
            if not cache:
                with urllib.request.urlopen(item['url'],timeout=120) as src,archive.open('wb') as dst:shutil.copyfileobj(src,dst,1<<20)
            with archive.open('rb') as f:integrity='sha512-'+base64.b64encode(hashlib.file_digest(f,'sha512').digest()).decode()
            if integrity!=item['integrity']:raise ValueError('CLI package checksum mismatch')
            with tarfile.open(archive,'r:gz') as tf:
                for name,meta in item['binaries'].items():
                    member=tf.getmember(meta['member'])
                    if not member.isfile():raise ValueError('CLI binary is not a regular file')
                    dest=bins/name
                    with tf.extractfile(member) as src,dest.open('wb') as out:shutil.copyfileobj(src,out,1<<20)
                    if checksum(dest)!=meta['sha256']:raise ValueError('CLI binary checksum mismatch')
                    dest.chmod(0o755)
        shutil.copyfile(ROOT/'shared/runtime/agent.Dockerfile',ctx/'Dockerfile')
        docker('build','--network=none','-t',image,ctx)
