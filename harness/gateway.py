"""Relay native model requests through a Unix socket shared by two containers."""
import http.client
import http.server
import os
import socket
import socketserver
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit

SOCKET='/relay/model.sock'
class UnixHTTP(http.client.HTTPConnection):
    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout);self.sock.connect(SOCKET)
class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.0'
    def log_message(self,*args):pass
    def do_POST(self):
        route=urlsplit(self.path).path
        if route not in ('/v1/messages','/v1/messages/count_tokens','/v1/responses','/responses'):
            return self.send_error(404,'Unknown model API route')
        gateway=self.server.gateway
        conn=None;sent=False
        try:
            target=self.path
            headers={k:v for k,v in self.headers.items() if k.lower() in ('content-type','accept','anthropic-version','anthropic-beta','openai-beta')}
            if gateway:
                root=urlsplit(os.environ['MODEL_BASE_URL'])
                if root.scheme!='https' or not root.hostname or root.username or root.password or root.query or root.fragment:
                    raise ValueError('An HTTPS API base URL is required')
                conn=http.client.HTTPSConnection(root.hostname,root.port,timeout=600)
                prefix=root.path.rstrip('/')
                target=prefix+(self.path[3:] if prefix.endswith('/v1') and self.path.startswith('/v1/') else self.path)
                key=os.environ['MODEL_API_KEY']
                if os.environ['PQB_API_STYLE']=='claude':headers['x-api-key']=key
                else:headers['Authorization']='Bearer '+key
            else:conn=UnixHTTP('localhost',timeout=610)
            body=self.rfile.read(int(self.headers.get('Content-Length','0')))
            conn.request('POST',target,body=body,headers=headers)
            response=conn.getresponse()
            self.send_response(response.status)
            for k,v in response.getheaders():
                if k.lower() in ('content-type','content-encoding','request-id','x-request-id','retry-after'):
                    self.send_header(k,v)
            self.send_header('Connection','close');self.end_headers();sent=True
            while True:
                data=response.read1(65536)
                if not data:break
                self.wfile.write(data);self.wfile.flush()
        except (OSError,ValueError,http.client.HTTPException):
            if not sent:
                try:self.send_error(502,'Model transport interrupted')
                except OSError:pass
        finally:
            if conn:conn.close()

class UnixService(socketserver.ThreadingMixIn,socketserver.UnixStreamServer):
    daemon_threads=True
def local():
    service=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
    service.gateway=False
    threading.Thread(target=service.serve_forever,daemon=True).start()
    return 'http://127.0.0.1:'+str(service.server_port)
if __name__=='__main__':
    with UnixService(SOCKET,Handler) as server:
        os.chmod(SOCKET,0o666);server.gateway=True;Path('/relay/ready').touch()
        server.serve_forever()
