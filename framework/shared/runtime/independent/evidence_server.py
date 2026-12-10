"""Read-only, paginated transport for immutable judge evidence."""
from pathlib import Path
import sys,json,hashlib
def query(packet,name,args):
 evidence=packet["evidence"]
 if name=="read_evidence":
  ids=args["ids"]
  if not isinstance(ids,list) or not 1<=len(ids)<=2 or any(x not in evidence for x in ids):raise ValueError("Select 1–2 registered evidence IDs")
  return {"evidence":{key:evidence[key] for key in ids}},ids
 if name in ("list_evidence","search_evidence"):
  rows=[]
  for key,row in evidence.items():
   if args.get("scope") and args["scope"]!=row.get("scope"):continue
   if args.get("owner") and args["owner"]!=row.get("owner"):continue
   if args.get("path_contains","").lower() not in str(row.get("path","")).lower():continue
   needle=args.get("query","").lower()
   if needle and needle not in row["text"].lower():continue
   item={k:v for k,v in row.items() if k!="text"};item.update(id=key,characters=len(row["text"]))
   if needle:
    at=row["text"].lower().find(needle);item["match_excerpt"]=row["text"][max(0,at-120):at+300]
   rows.append(item)
  offset=args.get("offset",0);count=args.get("count",50)
  if not isinstance(offset,int) or offset<0 or not isinstance(count,int) or not 1<=count<=100:raise ValueError("Invalid catalogue page")
  return {"total":len(rows),"offset":offset,"items":rows[offset:offset+count],"next_offset":offset+count if offset+count<len(rows) else None},[]
 if name=="read_context":
  section=args.get("section","subject")
  if section not in ("subject","rules","entry_points","criteria","critical_checks","review_cases"):raise ValueError("Unknown context section")
  text=json.dumps(packet.get(section,{}),ensure_ascii=False)
  offset=args.get("offset",0);count=args.get("characters",12000)
  if not isinstance(offset,int) or offset<0 or not isinstance(count,int) or not 1<=count<=24000:raise ValueError("Invalid context page")
  return {"section":section,"offset":offset,"text":text[offset:offset+count],"characters":len(text),"next_offset":offset+count if offset+count<len(text) else None},[]
 raise ValueError("Unsupported evidence operation")
def definitions():
 def tool(name,description,properties,required=()):
  return {"name":name,"description":description,"annotations":{"readOnlyHint":True,"destructiveHint":False,"idempotentHint":True,"openWorldHint":False},"inputSchema":{"type":"object","properties":properties,"required":list(required),"additionalProperties":False}}
 filters={"scope":{"type":"string"},"owner":{"type":"string"},"path_contains":{"type":"string"},"offset":{"type":"integer","minimum":0},"count":{"type":"integer","minimum":1,"maximum":100}}
 return [
 tool("list_evidence","Page the complete frozen evidence catalogue. Metadata is not evidence content.",filters),
 tool("search_evidence","Search all registered evidence text; retrieve matching IDs with read_evidence.",{**filters,"query":{"type":"string"}},["query"]),
 tool("read_evidence","Read exact full contents for 1–2 registered E IDs. Use these IDs in the final judgment.",{"ids":{"type":"array","items":{"type":"string"},"minItems":1,"maxItems":2}},["ids"]),
 tool("read_context","Page the complete subject, rules or review-case context.",{"section":{"type":"string"},"offset":{"type":"integer","minimum":0},"characters":{"type":"integer","minimum":1,"maximum":24000}})]
def main():
 source=Path(sys.argv[1]);packet=json.loads(source.read_text())
 initial=hashlib.sha256(source.read_bytes()).hexdigest()
 for line in sys.stdin:
  try:
   request=json.loads(line);ident=request.get("id")
   if ident is None:continue
   method=request["method"]
   if method=="initialize":result={"protocolVersion":request["params"]["protocolVersion"],"capabilities":{"tools":{}},"serverInfo":{"name":"frozen-evidence","version":"2"}}
   elif method=="tools/list":result={"tools":definitions()}
   elif method=="ping":result={}
   elif method=="tools/call":
    if hashlib.sha256(source.read_bytes()).hexdigest()!=initial:raise ValueError("Frozen evidence changed")
    value,ids=query(packet,request["params"]["name"],request["params"].get("arguments",{}))
    with Path(sys.argv[2]).open("a") as f:f.write(json.dumps({"tool":request["params"]["name"],"evidence_ids":ids})+"\n")
    result={"content":[{"type":"text","text":json.dumps(value,ensure_ascii=False)}]}
   else:raise ValueError("Unsupported evidence operation")
   print(json.dumps({"jsonrpc":"2.0","id":ident,"result":result}),flush=True)
  except Exception as exc:print(json.dumps({"jsonrpc":"2.0","id":request.get("id"),"error":{"code":-32603,"message":str(exc)}}),flush=True)
if __name__=="__main__":main()
