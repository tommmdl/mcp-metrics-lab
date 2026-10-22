import asyncio,json,sys,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from mcp import Client,StdioServerParameters
ROOT=Path(__file__).resolve().parents[1]
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200);self.end_headers()
  if self.path.startswith('/api/v1/alerts'):data={'alerts':[]}
  else:data={'result':[{'metric':{'job':'notes-http'},'value':[1,'1']}]}
  self.wfile.write(json.dumps({'status':'success','data':data}).encode())
 def log_message(self,*args):pass
class ProtocolTests(unittest.IsolatedAsyncioTestCase):
 async def test_stdio_discovery_structured_results_and_tenant_guard(self):
  http=HTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
  url='http://127.0.0.1:'+str(http.server_port)
  try:
   async with Client(StdioServerParameters(command=sys.executable,args=[str(ROOT/'src/server.py')],env={'METRICS_URL':url+'/prometheus','ALERTS_URL':url})) as client:
    self.assertEqual({t.name for t in (await client.list_tools()).tools},{'query_promql','list_alerts'})
    response=await client.call_tool('query_promql',{'query':'probe_success{job="notes-http"}'})
    self.assertFalse(response.is_error);self.assertEqual(response.structured_content['tenant'],'tenant-a')
    response=await client.call_tool('query_promql',{'query':'probe_success{job="notes-http"}','tenant':'tenant-b'});self.assertTrue(response.is_error)
    response=await client.call_tool('list_alerts',{'state':'all'});self.assertFalse(response.is_error)
  finally:http.shutdown();http.server_close();thread.join()
if __name__=='__main__':unittest.main()
