import sys,unittest,json,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from backend import Backend,BackendError,MAX_BYTES
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200);self.end_headers()
  if self.path.startswith('/large'):self.wfile.write(b'x'*(MAX_BYTES+1))
  elif self.path.startswith('/invalid'):self.wfile.write(b'not json')
  else:self.wfile.write(json.dumps({'status':'success','data':{'result':[]}}).encode())
 def log_message(self,*args):pass
class BackendTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.http=HTTPServer(('127.0.0.1',0),Handler);cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start();cls.url='http://127.0.0.1:'+str(cls.http.server_port)
 @classmethod
 def tearDownClass(cls):cls.http.shutdown();cls.http.server_close();cls.thread.join()
 def test_query_allowlist_prevents_expensive_arbitrary_queries(self):
  with self.assertRaises(ValueError):Backend().query('sum({__name__=~".+"})')
 def test_federated_tenant_is_not_accepted(self):
  with self.assertRaises(ValueError):Backend(tenant='tenant-a|tenant-b')
 def test_no_data_stays_no_data(self):self.assertTrue(Backend(metrics_url=self.url).query('probe_success{job="notes-http"}')['no_data'])
 def test_oversized_response_is_rejected(self):
  with self.assertRaises(BackendError):Backend().fetch(self.url+'/large')
 def test_invalid_backend_json_is_an_error(self):
  with self.assertRaises(BackendError):Backend().fetch(self.url+'/invalid')
 def test_refused_backend_is_an_error(self):
  with self.assertRaises(BackendError):Backend().fetch('http://127.0.0.1:1')
if __name__=='__main__':unittest.main()
