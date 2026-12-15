"""Локальный просмотр витрины + приём миниатюр (POST /__thumb/<id>)."""
import http.server, os, base64, sys
DIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dist')
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=DIST, **k)
    def end_headers(s):
        s.send_header('Cache-Control', 'no-store'); super().end_headers()
    def do_POST(s):
        if not s.path.startswith('/__thumb/'): return s.send_error(404)
        pid = os.path.basename(s.path)
        body = s.rfile.read(int(s.headers['Content-Length'])).decode()
        os.makedirs(os.path.join(DIST, 'img', 'thumbs'), exist_ok=True)
        open(os.path.join(DIST, 'img', 'thumbs', pid + '.webp'), 'wb').write(base64.b64decode(body.split(',', 1)[1]))
        s.send_response(200); s.end_headers()
http.server.ThreadingHTTPServer(('127.0.0.1', int(os.environ.get("PORT") or (sys.argv[1] if len(sys.argv) > 1 else 8765))), H).serve_forever()
