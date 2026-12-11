"""Retorna 10 apenas se uma sessão do supervisor ainda estiver respondendo."""
import json
import os
from pathlib import Path
import sys
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None

try:
    path = Path(os.environ['LOCALAPPDATA']) / 'AssistenteAcademico/control.json'
    saved = json.loads(path.read_text(encoding='utf-8'))
    with build_opener(ProxyHandler({}), NoRedirect()).open('http://127.0.0.1:8765/identity', timeout=2) as response:
        current = json.load(response)
    code = 10 if saved.get('identity') == current.get('identity') else 0
except (OSError, ValueError, KeyError):
    code = 0
sys.exit(code)
