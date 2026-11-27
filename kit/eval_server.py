"""Evaluation service. Agents reach the forward model only through this, with a per-trial token."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from multiprocessing import Pool
from urllib.parse import urlparse, parse_qs
import evalcore

TOKENS = evalcore.PRIVATE/'tokens'
PORT = 18765
POOL = None


def work(job):
    return evalcore.evaluate(*job)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        try:
            token = q['token'][0]
            if not token.isalnum():
                raise KeyError(token)
            cfg = json.loads((TOKENS/(token+'.json')).read_text())
            job = (float(q['phi1'][0]), float(q['t'][0]), cfg['ledger'], cfg['target'], cfg['budget'])
        except (KeyError, ValueError, IOError):
            body = {'error': 'usage: ./evaluate <phi1_prog_deg> <t_end_myr>'}
        else:
            body = POOL.apply(work, (job,))
        data = (json.dumps(body)+'\n').encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    POOL = Pool(16)
    ThreadingHTTPServer(('127.0.0.1', PORT), Handler).serve_forever()

