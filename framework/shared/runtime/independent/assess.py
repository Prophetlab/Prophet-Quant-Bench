"""Research capability assessment with isolated, configurable Codex CLI sessions."""
import argparse,json,os,shutil,subprocess,tempfile
from pathlib import Path
from capability_core import adjudicate,load,put,packet,digest
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('task','card','submission','config','output'):ap.add_argument('--'+key,type=Path,required=True)
    ap.add_argument('--public-feedback',type=Path);args=ap.parse_args()
    conf=load(args.config);card=load(args.card);raw=args.task.read_bytes().decode()
    packet_data=packet(args.submission,args.public_feedback)
    with tempfile.TemporaryDirectory(prefix='pqb-capability-') as temp:
        tmp=Path(temp);(tmp/'packet.json').write_text(json.dumps(packet_data,ensure_ascii=False),encoding='utf8')
        def judge(role,prompt,schema,pack,dest,key):
            profile=conf[role];ensure=shutil.which(profile.get('executable','codex'))
            if not ensure:raise ValueError('Install Codex CLI or specify executable')
            # Work outside the dataset. Reviewers have a read-only evidence server and no shell.
            with tempfile.TemporaryDirectory(dir=tmp) as turn:
                wd=Path(turn);home=wd/'home';home.mkdir();work=wd/'work';work.mkdir()
                env={**os.environ,'CODEX_HOME':str(home)}
                cmd=[ensure,'exec','--ignore-user-config','--ignore-rules','--skip-git-repo-check','--sandbox','read-only','-C',str(work),'-m',profile['model'],'--output-schema',str(wd/'schema.json'),'-o',str(wd/'answer.json')]
                put(wd/'schema.json',schema)
                opts={'model_reasoning_effort':profile['effort'],'features.shell_tool':False,'features.apps':False,'features.plugins':False,'agents.enabled':False,'web_search':'disabled','approval_policy':'never','mcp_servers.evidence.command':os.sys.executable,'mcp_servers.evidence.args':[str(Path(__file__).with_name('evidence_server.py').resolve()),str(tmp/'packet.json'),str(wd/'access.jsonl')],'mcp_servers.evidence.required':True,'mcp_servers.evidence.default_tools_approval_mode':'writes'}
                if profile.get('base_url'):
                    var=profile['api_key_env']
                    if not env.get(var):raise ValueError('Missing credential environment variable '+var)
                    opts.update({'model_provider':'configured','model_providers.configured.name':'configured','model_providers.configured.base_url':profile['base_url'],'model_providers.configured.env_key':var,'model_providers.configured.wire_api':'responses','model_providers.configured.requires_openai_auth':False})
                    if profile.get('catalog'):opts['model_catalog_json']=str(Path(profile['catalog']).resolve())
                else:
                    location=profile.get('auth_file') or str(Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))/'auth.json')
                    shutil.copyfile(Path(location).expanduser(),home/'auth.json');(home/'auth.json').chmod(0o600)
                for k,v in opts.items():cmd+=['-c',k+'='+json.dumps(v)]
                subprocess.run(cmd+['-'],input=(Path(__file__).with_name('judge-instructions.txt').read_text(encoding='utf8')+'\n'+prompt).encode(),stdout=subprocess.DEVNULL,check=True,env=env,cwd=work,timeout=profile.get('timeout_seconds',2400))
                return load(wd/'answer.json')
        settings={k:{name:v.get(name) for name in ('model','effort','base_url')} for k,v in conf.items()}
        # Resume state is written to the user's output directory; dataset files stay immutable.
        assessment=adjudicate(raw,card,packet_data,judge,args.output,settings)
        print(json.dumps(assessment,ensure_ascii=False))
if __name__=='__main__':main()
