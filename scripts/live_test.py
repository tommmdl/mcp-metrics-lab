#!/usr/bin/env python3
"""Real stdio discovery and tool calls against the Kubernetes lab."""
import asyncio,json,os,sys,subprocess,time,urllib.request
from pathlib import Path
from datetime import datetime,timezone
from mcp import Client,StdioServerParameters
ROOT=Path(__file__).resolve().parents[1];LAB=ROOT.parent/'mimir-lab'
def require(condition, message):
 if not condition:
  raise AssertionError(message)

async def run():
 checks=[];report={'started_at':datetime.now(timezone.utc).isoformat(),'status':'failed','checks':checks};processes=[]
 try:
  (ROOT/'.local').mkdir(exist_ok=True)
  for name,port,remote in [('mimir',8025,9009),('prometheus-a',8027,9090)]:
   log=(ROOT/'.local'/('forward-'+name+'.log')).open('w');p=subprocess.Popen(['bash',str(LAB/'scripts/k.sh'),'-n','mimir-lab','port-forward','--address','127.0.0.1','service/'+name,f'{port}:{remote}'],stdout=log,stderr=log);processes.append((p,log))
  end=time.monotonic()+40
  for port,path in [(8025,'/ready'),(8027,'/-/ready')]:
   while True:
    try:
     with urllib.request.urlopen(f'http://127.0.0.1:{port}'+path,timeout=3) as response:
      if response.status==200:break
    except OSError:pass
    if time.monotonic()>end:raise TimeoutError('Forward/backend not ready')
    await asyncio.sleep(1)
  checks.append({'check':'backends-ready'})
  parameters=StdioServerParameters(command=sys.executable,args=[str(ROOT/'src/server.py')])
  async with Client(parameters) as client:
   tools=(await client.list_tools()).tools;require({t.name for t in tools}=={'query_promql','list_alerts'}, 'Unexpected MCP tool set')
   checks.append({'check':'real-stdio-discovery','protocol':client.protocol_version,'tools':[t.name for t in tools]})
   result=await client.call_tool('query_promql',{'query':'probe_success{job="notes-http"}'})
   require(not result.is_error and result.structured_content['tenant']=='tenant-a' and len(result.structured_content['samples'])==2, 'Expected two samples from tenant-a')
   checks.append({'check':'real-mimir-query','result':result.structured_content})
   result=await client.call_tool('list_alerts',{'state':'all'});require(not result.is_error, 'Prometheus alert query failed')
   checks.append({'check':'real-prometheus-alerts','result':result.structured_content})
   result=await client.call_tool('query_promql',{'query':'up{tenant="tenant-b"}'});require(result.is_error, 'Unlisted query was accepted')
   checks.append({'check':'unlisted-query-rejected','is_error':result.is_error})
   try:
    result=await client.call_tool('query_promql',{'query':'probe_success{job="notes-http"}','tenant':'tenant-b'})
   except Exception as exc:
    # SDK schema enforcement may reject before transport, also preventing the override.
    require('tenant' in str(exc) or 'Additional' in str(exc), 'Unexpected tenant validation error')
   else:
    require(result.is_error, 'Tenant override was accepted')
   checks.append({'check':'tenant-override-rejected'})
  async with Client(StdioServerParameters(command=sys.executable,args=[str(ROOT/'src/server.py')],env={'METRICS_URL':'http://127.0.0.1:1'})) as client:
   result=await client.call_tool('query_promql',{'query':'probe_success{job="notes-http"}'})
   require(result.is_error, 'Backend failure was reported as a successful query');checks.append({'check':'backend-failure-is-not-zero','is_error':True})
  report['status']='passed'
 except Exception as exc:report['failure']=repr(exc)
 finally:
  for p,log in processes:
   if p.poll() is None:p.terminate();p.wait(timeout=10)
   log.close()
  (ROOT/'evidence').mkdir(exist_ok=True)
  report['finished_at']=datetime.now(timezone.utc).isoformat();out=ROOT/'evidence'/('live-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json');out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
 return report['status']=='passed'
if __name__=='__main__':raise SystemExit(0 if asyncio.run(run()) else 1)
