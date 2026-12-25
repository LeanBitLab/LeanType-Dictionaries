"""Checks words.web against a local server that is busy, cuts or drops the first answers. Usage: test_web.py"""
import http.server, os, sys, threading, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import web
hits=[]
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def do_GET(s):
        hits.append(s.path); n=hits.count(s.path)
        if s.path=='/404': s.send_error(404)
        elif s.path=='/503' or s.path=='/busy' and n<3: s.send_error(503)
        elif s.path=='/cut' and n<2: s.send_response(200); s.send_header('Content-Length','9'); s.end_headers(); s.wfile.write(b'ab')
        elif s.path=='/drop' and n<2: s.connection.close()
        else: s.send_response(200); s.send_header('Content-Length','2'); s.end_headers(); s.wfile.write(b'ok')
v=http.server.ThreadingHTTPServer(('127.0.0.1',0),H); threading.Thread(target=v.serve_forever,daemon=True).start(); B=f'http://127.0.0.1:{v.server_port}'
for p in('/ok','/busy','/cut','/drop'): assert web(B+p,3,0)==b'ok',p
for p,k in(('/404',1),('/503',3)):
    try: web(B+p,3,0); assert 0,p
    except urllib.error.HTTPError: assert hits.count(p)==k
print('web ok')
