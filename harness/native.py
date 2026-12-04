"""Start the native research CLI or the local wiring check inside the research container."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from gateway import local

def main():
    config=json.loads(Path('/runner-config/run.json').read_text())
    prompt=Path('/runner/research_instruction.txt').read_text().strip()+'\n\n'+Path('/app/instruction.md').read_text()
    home=Path('/home/researcher');home.mkdir(exist_ok=True)
    os.environ.update(HOME=str(home),XDG_CONFIG_HOME=str(home/'config'),XDG_CACHE_HOME=str(home/'cache'))
    if config['harness']=='example':
        shutil.copytree('/example','/app/submission',dirs_exist_ok=True)
        if config.get('test_feedback'):
            from mcp import request
            feedback=request({config['id_parameter']:config['choice'],'mode':'quick'})
            print(json.dumps(feedback),flush=True)
            if not feedback.get('valid'):raise RuntimeError('Development measurement did not complete')
        return
    url=local()
    tool_script='/runner/mcp.py'
    if config['harness']=='claude':
        os.environ.update(ANTHROPIC_BASE_URL=url,ANTHROPIC_API_KEY='local-session',ANTHROPIC_MODEL=config['model'],ANTHROPIC_DEFAULT_SONNET_MODEL=config['model'],ANTHROPIC_DEFAULT_HAIKU_MODEL=config['model'],ANTHROPIC_DEFAULT_OPUS_MODEL=config['model'],CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1',CLAUDE_CODE_MAX_RETRIES='60',ENABLE_TOOL_SEARCH='false')
        mcp=json.dumps({'mcpServers':{'quant':{'command':'python','args':['-B',tool_script]}}})
        args=['claude','--print','--verbose','--output-format','stream-json','--model',config['model'],'--effort',config['effort'],'--setting-sources','','--strict-mcp-config','--mcp-config',mcp,'--tools','Bash,Read,Edit,Write,Glob,Grep','--permission-mode','bypassPermissions',prompt]
    else:
        (home/'codex').mkdir(exist_ok=True)
        os.environ.update(PQB_SESSION_KEY='local-session',CODEX_HOME=str(home/'codex'))
        opts={'model_provider':'bench','model_providers.bench.name':'Research endpoint','model_providers.bench.base_url':url+'/v1','model_providers.bench.wire_api':'responses','model_providers.bench.env_key':'PQB_SESSION_KEY','model_reasoning_effort':config['effort'],'approval_policy':'never','web_search':'disabled','check_for_update_on_startup':False,'mcp_servers.quant.command':'python','mcp_servers.quant.args':['-B',tool_script]}
        args=['codex','exec','--skip-git-repo-check','--json','--dangerously-bypass-approvals-and-sandbox','-C','/app/work','-m',config['model']]
        for k,v in opts.items():args+=['-c',k+'='+json.dumps(v)]
        args+=[prompt]
    raise SystemExit(subprocess.run(args).returncode)
if __name__=='__main__':main()
