"""Optional localhost launcher for browsers with restricted file-origin device APIs."""
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
import webbrowser
BASE=Path(__file__).resolve().parent
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(BASE),**kwargs)
    def list_directory(self,path):
        self.send_error(404)
with ThreadingHTTPServer(('127.0.0.1',0),Handler) as s:
    url=f'http://127.0.0.1:{s.server_port}/experiment.html'
    print(url,'  Ctrl+C to stop',flush=True)
    webbrowser.open(url)
    try:s.serve_forever()
    except KeyboardInterrupt:pass
