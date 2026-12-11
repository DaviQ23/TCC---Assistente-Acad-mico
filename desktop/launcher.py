"""Supervisor local com painel leve, sem Electron, Tk ou downloads implícitos."""
import argparse
import ctypes
from contextlib import closing
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import Request, build_opener, ProxyHandler
import webbrowser

from desktop.paths import ROOT, data_directory, environment, python_executable, engine_executable

PANEL_PORT = 8765
APP_URL = 'http://127.0.0.1:8000'
PANEL_URL = f'http://127.0.0.1:{PANEL_PORT}'
OPENER = build_opener(ProxyHandler({}))


def local_json(url, timeout=3):
    # Sem proxies e sem redirecionamentos para endereços externos.
    from urllib.parse import urlsplit
    from urllib.request import HTTPRedirectHandler
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    if urlsplit(url).hostname != '127.0.0.1':
        raise ValueError('Somente endereço local')
    with build_opener(ProxyHandler({}), NoRedirect()).open(url, timeout=timeout) as response:
        return json.load(response)


def port_busy(port):
    with socket.socket() as sock:
        return sock.connect_ex(('127.0.0.1', port)) == 0


def stop_process(process):
    if process is None or process.poll() is not None:
        return
    import psutil
    try:
        root = psutil.Process(process.pid)
        targets = root.children(recursive=True) + [root]
    except psutil.NoSuchProcess:
        return
    for target in targets:
        try: target.terminate()
        except psutil.NoSuchProcess: pass
    _, alive = psutil.wait_procs(targets, timeout=5)
    for target in alive:
        try: target.kill()
        except psutil.NoSuchProcess: pass
    process.wait(timeout=10)


class Controller:
    def __init__(self, root=ROOT, data=None, engine=None):
        self.root = root
        self.data = data or data_directory()
        self.data.mkdir(parents=True, exist_ok=True)
        self.logs = self.data / 'logs'
        self.logs.mkdir(exist_ok=True)
        self.env = environment(root, self.data)
        self.engine = engine or engine_executable(root)
        self.job_lock = threading.Lock()
        self.stopping = threading.Event()
        self.children_lock = threading.Lock()
        self.children = []
        self.handles = []
        self.message = 'Verificando preparação local…'
        self.error = ''
        self.ready = False
        self.backend = None
        self.ollama = None
        self.manifest = json.loads((root / 'desktop/app.json').read_text(encoding='utf-8'))
        self.env['ACADEMIC_APP_VERSION'] = self.manifest['version']
        log = logging.getLogger(f'academic-launcher-{id(self)}')
        log.setLevel(logging.INFO)
        handler = RotatingFileHandler(self.logs / 'launcher.log', maxBytes=1024*1024,
                                      backupCount=2, encoding='utf-8')
        log.addHandler(handler)
        self.log = log

    def spawn(self, args, name, *, stdin=None, online=False):
        if self.stopping.is_set():
            raise RuntimeError('Aplicativo em encerramento')
        env = dict(self.env)
        if online:
            env.pop('HF_HUB_OFFLINE', None)
            env.pop('TRANSFORMERS_OFFLINE', None)
        # Rotação antes de abrir, sem materializar logs inteiros na RAM.
        path = self.logs / f'{name}.log'
        if path.exists() and path.stat().st_size > 2*1024*1024:
            path.replace(path.with_suffix('.previous.log'))
        output = path.open('ab', buffering=0)
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
        with self.children_lock:
            if self.stopping.is_set():
                output.close()
                raise RuntimeError('Aplicativo em encerramento')
            process = subprocess.Popen(args, cwd=self.root, env=env,
                stdout=output, stderr=subprocess.STDOUT,
                stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                creationflags=flags)
            self.children.append(process)
            self.handles.append(output)
            process._academic_log = output
        if stdin is not None:
            process.stdin.write(stdin)
            process.stdin.close()
        return process

    def command(self, args, name, **kwargs):
        process = self.spawn(args, name, **kwargs)
        try:
            code = process.wait(timeout=7200)
        except subprocess.TimeoutExpired:
            stop_process(process)
            raise RuntimeError(f'{name}: tempo limite excedido. Consulte os registros locais.')
        process._academic_log.close()
        if code:
            raise RuntimeError(f'{name}: falha de execução (código {code}). Consulte o diagnóstico.')
        return process

    def python(self, action, **kwargs):
        return self.command([python_executable(), '-m', 'desktop.bootstrap', action,
                             '--model', self.manifest['model']], action, **kwargs)

    def launch_job(self, action):
        if not self.job_lock.acquire(blocking=False):
            return False
        def job():
            self.error = ''
            try:
                action()
            except Exception as exc:
                self.ready = False
                self.error = str(exc)
                self.message = 'Não foi possível concluir. Seus dados foram preservados.'
                self.log.exception('Falha de preparação/inicialização')
            finally:
                self.job_lock.release()
        threading.Thread(target=job, daemon=True).start()
        return True

    def start_engine(self):
        if self.ollama and self.ollama.poll() is None:
            return
        if not self.engine.is_file():
            raise RuntimeError('Motor local ausente. Use o pacote Windows completo.')
        if port_busy(11435):
            raise RuntimeError('A porta local 11435 está ocupada por outro processo. Feche a outra instância.')
        if port_busy(11434):
            self.log.warning('Outro Ollama detectado em 11434; pode consumir memória. Não será encerrado.')
        self.ollama = self.spawn([str(self.engine), 'serve'], 'ollama')
        for _ in range(120):
            if self.stopping.wait(.5):
                raise RuntimeError('Inicialização cancelada')
            if self.ollama.poll() is not None:
                raise RuntimeError('O motor encerrou. Confira a compatibilidade do processador no diagnóstico.')
            try:
                local_json('http://127.0.0.1:11435/api/tags')
                return
            except (OSError, ValueError): pass
        raise RuntimeError('O motor local não respondeu em 60 segundos.')

    def prepare(self):
        if self.backend and self.backend.poll() is None:
            raise RuntimeError('Encerre e reabra o aplicativo antes de preparar modelos.')
        self.message = 'Baixando o encoder local. Esta etapa utiliza internet…'
        self.python('embedding', online=True)
        self.message = 'Preparando o modelo de linguagem. O download pode levar vários minutos…'
        self.start_engine()
        self.command([str(self.engine), 'pull', self.manifest['model']], 'download-model')
        self.start()

    def configured(self):
        path = self.data / 'study/study.sqlite3'
        if not path.exists(): return False
        try:
            with closing(sqlite3.connect(path)) as db:
                return bool(db.execute("SELECT 1 FROM records WHERE kind='auth' AND id='admin'").fetchone())
        except sqlite3.Error: return False

    def start(self):
        if self.backend and self.backend.poll() is None:
            self.ready = True
            return
        self.message = 'Conferindo arquivos locais…'
        self.python('initialize')
        self.start_engine()
        tags = local_json('http://127.0.0.1:11435/api/tags')['models']
        # Usa o modelo salvo da instalação; atualização nunca troca parâmetros silenciosamente.
        with closing(sqlite3.connect(self.data / 'study/study.sqlite3')) as db:
            row = db.execute("SELECT payload FROM records WHERE kind='settings' AND id='current'").fetchone()
            model = json.loads(row[0])['model']
        if not any(m['name'] == model for m in tags):
            raise RuntimeError(f'Modelo {model} não preparado. Use Preparar com internet ou o pacote offline correspondente.')
        # Encoder é testado uma vez por instalação/versão; não fica residente no supervisor.
        marker = self.data / 'encoder-validation.json'
        identity = hashlib.sha256((self.root / 'desktop/app.json').read_bytes() + sys.version.encode()
                                  + str(self.root).encode()).hexdigest()
        valid = False
        if marker.exists():
            try: valid = json.loads(marker.read_text()) == identity
            except (ValueError, OSError): pass
        if not valid:
            self.message = 'Validando encoder neste computador. Aguarde…'
            self.python('check')
            marker.write_text(json.dumps(identity), encoding='utf-8')
        if port_busy(8000):
            raise RuntimeError('A porta 8000 está ocupada. Feche o servidor antigo antes de iniciar este aplicativo.')
        self.message = 'Iniciando o assistente…'
        self.backend = self.spawn([python_executable(), '-m', 'uvicorn', 'backend.main:app',
            '--host', '127.0.0.1', '--port', '8000', '--workers', '1'], 'backend')
        for _ in range(120):
            if self.stopping.wait(.5): raise RuntimeError('Inicialização cancelada')
            if self.backend.poll() is not None:
                raise RuntimeError('O assistente encerrou durante a inicialização. Consulte o diagnóstico.')
            try:
                local_json(APP_URL + '/api/auth/session')
                self.ready = True
                self.message = 'Assistente pronto. O processamento é local.'
                return
            except (OSError, ValueError): pass
        raise RuntimeError('O backend não respondeu em 60 segundos.')

    def set_admin(self, password):
        if len(password) < 12 or len(password) > 1024:
            raise ValueError('Use uma senha de 12 a 1024 caracteres.')
        # A verificação ocorre novamente no processo antes de salvar.
        self.python('admin', stdin=json.dumps({'password': password}).encode('utf-8'))
        self.message = 'Administrador configurado. Pode abrir o assistente.'

    def status(self):
        import psutil
        disk = shutil.disk_usage(self.root)
        return {'message': self.message, 'error': self.error, 'busy': self.job_lock.locked(),
                'ready': self.ready and bool(self.backend and self.backend.poll() is None and self.ollama and self.ollama.poll() is None),
                'admin_configured': self.configured(), 'app_url': APP_URL,
                'ram_total_gib': round(psutil.virtual_memory().total/1024**3, 2),
                'ram_available_gib': round(psutil.virtual_memory().available/1024**3, 2),
                'disk_free_gib': round(disk.free/1024**3, 2),
                'other_ollama': port_busy(11434), 'version': self.manifest['version'],
                'logs_directory': str(self.logs), 'model': self.manifest['model']}

    def diagnostic(self):
        # Só logs técnicos de preparação; respostas, PDFs e SQLite não são exportados.
        parts = []
        for path in sorted(self.logs.glob('*.log')):
            with path.open('rb') as stream:
                stream.seek(max(0, path.stat().st_size - 4096))
                parts.append(path.name + '\n' + stream.read(4096).decode('utf-8', errors='replace'))
        return '\n\n'.join(parts)

    def stop(self):
        self.stopping.set()
        self.ready = False
        with self.children_lock:
            children = list(reversed(self.children))
        for process in children:
            try: stop_process(process)
            except Exception: self.log.exception('Falha no encerramento de processo próprio')
        for handle in self.handles: handle.close()


class ControlServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != 'nt'
    def server_bind(self):
        if os.name == 'nt':
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def handler_for(controller, token, identity):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass  # Não registra URL/capacidade/senhas.
        def respond(self, status, body, content_type='application/json; charset=utf-8'):
            raw = json.dumps(body, ensure_ascii=False).encode() if isinstance(body, dict) else body
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(raw)

        def authorized(self):
            return secrets.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + token)

        def do_GET(self):
            if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
                return self.respond(403, {'error': 'Host não permitido'})
            if self.path == '/identity': return self.respond(200, {'identity': identity})
            assets = {'/': ('panel.html', 'text/html; charset=utf-8'),
                      '/panel.js': ('panel.js', 'text/javascript; charset=utf-8'),
                      '/panel.css': ('panel.css', 'text/css; charset=utf-8')}
            if self.path in assets:
                name, kind = assets[self.path]
                return self.respond(200, (controller.root / 'desktop' / name).read_bytes(), kind)
            if not self.authorized(): return self.respond(403, {'error': 'Acesso local não autorizado'})
            if self.path == '/status': return self.respond(200, controller.status())
            if self.path == '/diagnostic':
                return self.respond(200, controller.diagnostic().encode('utf-8'), 'text/plain; charset=utf-8')
            self.respond(404, {'error': 'Endereço inexistente'})

        def do_POST(self):
            origin = self.headers.get('Origin')
            expected = f'http://127.0.0.1:{self.server.server_port}'
            if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}' or origin != expected or not self.authorized():
                return self.respond(403, {'error': 'Acesso local não autorizado'})
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if size < 0 or size > 8192: raise ValueError('Pedido excede o limite')
                body = json.loads(self.rfile.read(size) or b'{}')
                if not isinstance(body, dict): raise ValueError('Objeto JSON esperado')
                if self.path == '/shutdown':
                    self.respond(200, {'ok': True})
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                    return
                if self.path == '/prepare': action = controller.prepare
                elif self.path == '/start': action = controller.start
                elif self.path == '/admin':
                    password = body.get('password', '')
                    if not isinstance(password, str) or not 12 <= len(password) <= 1024:
                        raise ValueError('Use uma senha de 12 a 1024 caracteres.')
                    action = lambda: controller.set_admin(password)
                else: return self.respond(404, {'error': 'Operação inexistente'})
                accepted = controller.launch_job(action)
                self.respond(202 if accepted else 409, {'ok': accepted})
            except (ValueError, TypeError) as exc:
                self.respond(400, {'error': str(exc)})
    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--engine', type=Path, help='Desenvolvimento: caminho do motor local')
    args = parser.parse_args()
    controller = Controller(engine=args.engine)
    token = secrets.token_urlsafe(32)
    identity = secrets.token_hex(16)
    handoff = controller.data / 'control.json'
    try:
        server = ControlServer(('127.0.0.1', PANEL_PORT), handler_for(controller, token, identity))
    except OSError:
        try:
            saved = json.loads(handoff.read_text())
            if local_json(PANEL_URL + '/identity')['identity'] != saved['identity']:
                raise ValueError('Outra aplicação utiliza a porta do painel')
            if not args.no_browser: webbrowser.open(PANEL_URL + '/#' + saved['token'])
            return 0
        except (OSError, ValueError, KeyError):
            raise RuntimeError('Porta 8765 ocupada. Encerre a outra instância do aplicativo.')
    handoff.write_text(json.dumps({'token': token, 'identity': identity}), encoding='utf-8')
    if os.name != 'nt': handoff.chmod(0o600)
    try:
        controller.launch_job(controller.start)
        if not args.no_browser: webbrowser.open(PANEL_URL + '/#' + token)
        server.serve_forever(poll_interval=.5)
    except KeyboardInterrupt: pass
    finally:
        controller.stop()
        server.server_close()
        handoff.unlink(missing_ok=True)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        if sys.platform == 'win32':
            ctypes.windll.user32.MessageBoxW(None, str(exc), 'Assistente Acadêmico Local', 0x10)
        else: print(str(exc), file=sys.stderr)
        raise SystemExit(1)
