"""Autenticação local: senha derivada, sessões revogáveis e limite de tentativas."""
import hashlib
import hmac
import secrets
import threading
import time
from fastapi import HTTPException, Request
from . import storage

COOKIE = 'academic_admin_session'
TTL = 4 * 60 * 60
ITERATIONS = 600_000
_sessions = {}
_attempts = {}
_lock = threading.Lock()

def credentials():
    return storage.get('auth', 'admin')

def configure(password):
    if len(password) < 12:
        raise ValueError('Use uma senha com pelo menos 12 caracteres.')
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), ITERATIONS).hex()
    storage.save('auth', 'admin', {'salt': salt, 'hash': digest, 'iterations': ITERATIONS, 'revision': secrets.token_hex(16)})

def is_admin(request: Request):
    token = request.cookies.get(COOKIE)
    current = credentials()
    if not token or not current:
        return False
    key = hashlib.sha256(token.encode()).hexdigest()
    with _lock:
        session = _sessions.get(key)
        if not session:
            return False
        if session['until'] <= time.monotonic() or session['revision'] != current['revision']:
            _sessions.pop(key, None)
            return False
        return True

def require_admin(request: Request):
    if not is_admin(request):
        raise HTTPException(401, 'Acesso exclusivo dos administradores. Entre na área administrativa.')

def login(password, request):
    address = request.client.host if request.client else 'local'
    with _lock:
        now = time.monotonic()
        # Mantém o limite por IP apenas para os últimos 10 minutos.
        for key in list(_attempts):
            _attempts[key] = [t for t in _attempts[key] if now-t < 600]
            if not _attempts[key]: del _attempts[key]
        recent = _attempts.setdefault(address, [])
        if len(recent) >= 5:
            raise HTTPException(429, 'Muitas tentativas. Aguarde 10 minutos.')
        current = credentials()
        if not current:
            raise HTTPException(503, 'Administrador ainda não configurado. Execute configurar_admin.py no computador do projeto.')
        recent.append(now)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(current['salt']), current['iterations']).hex()
    if not hmac.compare_digest(digest, current['hash']):
        raise HTTPException(401, 'Senha incorreta.')
    token = secrets.token_urlsafe(32)
    with _lock:
        _attempts.pop(address, None)
        for key in list(_sessions):
            if _sessions[key]['until'] <= now: del _sessions[key]
        _sessions[hashlib.sha256(token.encode()).hexdigest()] = {'until': now+TTL, 'revision': current['revision']}
    return token

def logout(request):
    token=request.cookies.get(COOKIE, '')
    with _lock:
        _sessions.pop(hashlib.sha256(token.encode()).hexdigest(), None)

def student_record(record):
    # Allowlist: novos campos de pesquisa nunca são expostos por acidente.
    result={key:record.get(key) for key in ('id','date','question','mode','model','answer')}
    result['sources']=[{key:source.get(key) for key in ('document','page','text')}
                       for source in record.get('sources', [])]
    return result
