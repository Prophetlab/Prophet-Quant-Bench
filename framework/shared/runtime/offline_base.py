"""Load the pinned Python base and build the offline scientific runtime."""
from pathlib import Path
import shutil,subprocess,tempfile
SCIENCE='prophetquant/science:v05'
def ensure(runtime):
    runtime=Path(runtime).resolve()
    def has(image):return subprocess.run(['docker','image','inspect',image],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    if has(SCIENCE):return
    base=(runtime/'base-image.txt').read_text().strip()
    if not has(base):subprocess.run(['docker','load','-i',str(runtime/'python-base.tar.gz')],check=True)
    subprocess.run(['docker','tag',base,'prophetquant/python:3.12.14'],check=True)
    with tempfile.TemporaryDirectory() as t:
        ctx=Path(t)
        for n in ('Dockerfile','requirements.lock'):shutil.copyfile(runtime/n,ctx/n)
        shutil.copytree(runtime/'wheels',ctx/'wheels')
        subprocess.run(['docker','build','--network=none','-t',SCIENCE,str(ctx)],check=True)
if __name__=='__main__':ensure(Path(__file__).resolve().parent)
