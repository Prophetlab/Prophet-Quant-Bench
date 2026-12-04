import argparse,pathlib,shutil
p=argparse.ArgumentParser();p.add_argument('--dest',required=True);a=p.parse_args()
shutil.copytree(pathlib.Path(__file__).parent/'starter',a.dest,dirs_exist_ok=True)
