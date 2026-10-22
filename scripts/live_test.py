#!/usr/bin/env python3
"""Real stdio discovery and tool calls against the Kubernetes lab."""
import asyncio,json,os,sys,subprocess,time,urllib.request
from pathlib import Path
from datetime import datetime,timezone
from mcp import Client,StdioServerParameters
ROOT=Path(__file__).resolve().parents[1];LAB=ROOT.parent/'mimir-lab'
async def run():
 checks=[];report={'started_at':datetime.now(timezone.utc).isoformat(),'status':'failed','checks':checks};processes=[]
 try:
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
   tools=(await client.list_tools()).tools;assert {t.name for t in tools}=={'query_promql','list_alerts'}
   checks.append({'check':'real-stdio-discovery','protocol':client.protocol_version,'tools':[t.name for t in tools]})
   result=await client.call_tool('query_promql',{'query':'probe_success{job="notes-http"}'})
   assert not result.is_error and result.structured_content['tenant']=='tenant-a' and len(result.structured_content['samples'])==2
   checks.append({'check':'real-mimir-query','result':result.structured_content})
   result=await client.call_tool('list_alerts',{'state':'all'});assert not result.is_error
   checks.append({'check':'real-prometheus-alerts','result':result.structured_content})
   result=await client.call_tool('query_promql',{'query':'up{tenant="tenant-b"}'});assert result.is_error
   checks.append({'check':'unlisted-query-rejected','is_error':result.is_error})
   try:
    result=await client.call_tool('query_promql',{'query':'probe_success{job="notes-http"}','tenant':'tenant-b'})
    assert result.is_error
   except Exception as exc:
    # SDK schema enforcement may reject before transport, also preventing the override.
    assert 'tenant' in str(exc) or 'Additional' in str(exc),repr(exc)
   checks.append({'check':'tenant-override-rejected'})
  async with Client(StdioServerParameters(command=sys.executable,args=[str(ROOT/'src/server.py')],env={'METRICS_URL':'http://127.0.0.1:1'})) as client:
   result=await client.call_tool('query_promql',{'query':'probe_success{job="notes-http"}'})
   assert result.is_error;checks.append({'check':'backend-failure-is-not-zero','is_error':True})
  report['status']='passed'
 except Exception as exc:report['failure']=repr(exc)
 finally:
  for p,log in processes:
   if p.poll() is None:p.terminate();p.wait(timeout=10)
   log.close()
  report['finished_at']=datetime.now(timezone.utc).isoformat();out=ROOT/'evidence'/('live-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json');out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
 return report['status']=='passed'
if __name__=='__main__':raise SystemExit(0 if asyncio.run(run()) else 1)
