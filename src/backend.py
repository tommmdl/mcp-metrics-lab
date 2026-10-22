"""Bounded, fixed-destination, read-only backend for MCP tools."""
import json
import os
import re
import urllib.request
import urllib.parse
from datetime import datetime,timezone

ALLOWED_QUERIES=(
 'probe_success{job="notes-http"}',
 'probe_http_status_code{job="notes-http"}',
 'time() - timestamp(probe_success{job="notes-http"})',
 'sum(rate(notes_http_requests_total[1m]))',
 'sum by (http_response_status_code) (rate(notes_http_requests_total[1m]))',
)
MAX_BYTES=262144
MAX_ITEMS=20

class BackendError(Exception):pass

class Backend:
 def __init__(self,metrics_url=None,alerts_url=None,tenant=None,timeout=5):
  self.metrics_url=(metrics_url or os.getenv('METRICS_URL','http://127.0.0.1:8025/prometheus')).rstrip('/')
  self.alerts_url=(alerts_url or os.getenv('ALERTS_URL','http://127.0.0.1:8027')).rstrip('/')
  self.tenant=tenant or os.getenv('METRICS_TENANT','tenant-a')
  if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',self.tenant):raise ValueError('Invalid fixed tenant')
  self.timeout=timeout
 def fetch(self,url,tenant=False):
  headers={'X-Scope-OrgID':self.tenant} if tenant else {}
  # Redirects are not followed: the destination is an operator setting, never a tool argument.
  class NoRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,*args,**kwargs):return None
  opener=urllib.request.build_opener(NoRedirect)
  try:
   with opener.open(urllib.request.Request(url,headers=headers),timeout=self.timeout) as response:raw=response.read(MAX_BYTES+1)
   if len(raw)>MAX_BYTES:raise BackendError('Backend response exceeds the configured limit')
   data=json.loads(raw)
   if data.get('status')!='success':raise BackendError('Backend did not return a successful query')
   return data['data']
  except BackendError:raise
  except (OSError,ValueError,KeyError) as exc:raise BackendError('Metrics backend unavailable or returned invalid data') from exc
 def query(self,query):
  if query not in ALLOWED_QUERIES:raise ValueError('Query is not in the read-only allowlist')
  data=self.fetch(self.metrics_url+'/api/v1/query?'+urllib.parse.urlencode({'query':query,'timeout':'3s'}),tenant=True)
  samples=data['result']
  return {'tenant':self.tenant,'query':query,'observed_at':datetime.now(timezone.utc).isoformat(),'samples':samples[:MAX_ITEMS],'total_samples':len(samples),'truncated':len(samples)>MAX_ITEMS,'no_data':not samples}
 def alerts(self,state='firing'):
  if state not in ('firing','pending','all'):raise ValueError('Unknown alert state')
  alerts=self.fetch(self.alerts_url+'/api/v1/alerts')['alerts']
  selected=[a for a in alerts if state=='all' or a.get('state')==state]
  return {'source':'dedicated Prometheus A','state':state,'alerts':selected[:MAX_ITEMS],'total_alerts':len(selected),'truncated':len(selected)>MAX_ITEMS,'observed_at':datetime.now(timezone.utc).isoformat()}
