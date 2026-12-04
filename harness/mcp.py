"""Development feedback tool over MCP stdio. One snapshot per call."""
import json
import os
from pathlib import Path
import sys
import time
import uuid

def request(args):
    ident=uuid.uuid4().hex
    src=Path('/feedback/requests')/(ident+'.tmp');dest=src.with_suffix('.json')
    src.write_text(json.dumps(args));src.replace(dest)
    reply=Path('/feedback/replies')/(ident+'.json')
    while not reply.exists():time.sleep(.2)
    return json.loads(reply.read_text())
def main():
    tool=json.loads(Path('/runner-config/tool.json').read_text())
    for line in sys.stdin:
        obj=json.loads(line)
        if 'id' not in obj:continue
        method=obj.get('method')
        if method=='initialize':value={'protocolVersion':obj.get('params',{}).get('protocolVersion','2024-11-05'),'serverInfo':{'name':'quant','version':'1.0'},'capabilities':{'tools':{}}}
        elif method=='tools/list':value={'tools':[{'name':'evaluate','description':tool['description'],'inputSchema':tool['input_schema']}]}
        elif method=='tools/call' and obj['params'].get('name')=='evaluate':
            value={'content':[{'type':'text','text':json.dumps(request(obj['params'].get('arguments',{})),allow_nan=False)}]}
        elif method=='ping':value={}
        else:
            print(json.dumps({'jsonrpc':'2.0','id':obj['id'],'error':{'code':-32601,'message':'Unknown method'}}),flush=True);continue
        print(json.dumps({'jsonrpc':'2.0','id':obj['id'],'result':value}),flush=True)
if __name__=='__main__':main()
