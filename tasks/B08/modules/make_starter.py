"""Install the declared constant-correlation program in an empty directory."""
import argparse
from pathlib import Path
import shutil

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dest",type=Path,required=True)
    dest=p.parse_args().dest
    dest.mkdir(exist_ok=True,parents=True)
    for src in (Path(__file__).parent/"starter").iterdir():
        with (dest/src.name).open("xb") as out,src.open("rb") as f:
            shutil.copyfileobj(f,out)
