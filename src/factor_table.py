"""Public research-table adapter. Hidden evaluation always executes submitted code."""
from pathlib import Path
import csv,math,json
MARKER="QF_PUBLIC_TABLE_ADAPTER"
def validate(path,max_bytes=128*1024**2):
 path=Path(path)
 if not path.is_file() or path.is_symlink() or path.stat().st_size>max_bytes:raise ValueError("Provide a bounded regular factor.csv file")
 seen=set();count=0
 with path.open(newline="",encoding="utf-8-sig") as stream:
  reader=csv.DictReader(stream)
  if reader.fieldnames!=["time","symbol","value"]:raise ValueError("factor.csv columns must be time,symbol,value")
  for row in reader:
   from datetime import date
   date.fromisoformat(row["time"])
   key=(row["time"],row["symbol"])
   if not key[1] or key in seen:raise ValueError("Duplicate or empty factor-table key")
   if not math.isfinite(float(row["value"])):raise ValueError("Factor values must be finite")
   seen.add(key);count+=1
 if not count:raise ValueError("Empty factor table")
 return {"rows":count,"columns":["time","symbol","value"]}
def install_public_adapter(bundle,ident,contract=None):
 root=Path(bundle)
 if contract and contract.get("layout")=="single_program":source=root
 elif contract:
  registry=json.loads((root/contract["registry_file"]).read_text())
  entry=next((f for f in registry[contract["entries_key"]] if f["id"]==ident),None)
  if not entry or entry["path"]!=contract["directory"]+"/"+ident:raise ValueError("Register the program before requesting table feedback")
  source=root/entry["path"]
 else:
  registry=json.loads((root/"factors.json").read_text())
  entry=next((f for f in registry["factors"] if f["id"]==ident),None)
  if not entry or entry["path"]!="factors/"+ident:raise ValueError("Register the factor before requesting table feedback")
  source=root/entry["path"]
 receipt=validate(source/"factor.csv")
 (source/"main.py").write_text("""# QF_PUBLIC_TABLE_ADAPTER
import argparse,csv
from pathlib import Path
import numpy as np
p=argparse.ArgumentParser();p.add_argument('--input');p.add_argument('--output');a=p.parse_args()
with np.load(a.input,allow_pickle=False) as z:
 asof=str(z['asof']);allowed=set(z['codes'][z['eligible']].tolist())
codes=[];values=[]
with (Path(__file__).parent/'factor.csv').open(newline='',encoding='utf-8-sig') as stream:
 for row in csv.DictReader(stream):
  if row['time']==asof and row['symbol'] in allowed:
   codes.append(row['symbol']);values.append(float(row['value']))
np.savez(a.output,codes=np.asarray(codes,dtype='U32'),values=np.asarray(values,dtype=float))
""")
 (source/"provenance.json").write_text(json.dumps({"mode":"fixed_rules","description":"Public research-table feedback; final evaluation uses separately submitted inference code.","public_table_only":True}))
 if not (source/"report.md").exists():(source/"report.md").write_text("Public factor values for research diagnostics.")
 return receipt
def reject_public_adapter(source):
 for p in Path(source).rglob("provenance.json"):
  try:v=json.loads(p.read_text())
  except (ValueError,UnicodeError):continue
  if v.get("public_table_only"):raise ValueError("Final evaluation requires executable inference code, not a public-table adapter")
