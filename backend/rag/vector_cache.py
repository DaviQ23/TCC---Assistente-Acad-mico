"""Cache local limitado a 4096 vetores; nunca guarda respostas da LLM."""
import hashlib
import os
from pathlib import Path
import sqlite3
import time
from ..config import DATA

MAX_ENTRIES = 4096

def model_revision(model):
    # Mesmo nome de modelo pode receber novos pesos no cache Hugging Face.
    cache = Path(os.environ.get('HF_HUB_CACHE', os.environ.get('HUGGINGFACE_HUB_CACHE',
                 str(Path(os.environ.get('HF_HOME', str(Path.home()/'.cache/huggingface')))/'hub'))))
    ref = cache / ('models--'+model.replace('/','--')) / 'refs/main'
    try:
        return ref.read_text().strip()
    except OSError:
        return None

def keys(texts, model, encoder_revision):
    revision = model_revision(model)
    # Sem snapshot identificável, não reutiliza vetores de outra instalação.
    if not revision:
        return None
    prefix = model+'\0'+revision+'\0'+encoder_revision+'\0'
    return [hashlib.sha256((prefix+text).encode()).hexdigest() for text in texts]

def _connect():
    c = sqlite3.connect(DATA/'embedding-cache.sqlite3', timeout=.2)
    try:c.execute('CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, dim INTEGER NOT NULL, data BLOB NOT NULL, used REAL NOT NULL)')
    except sqlite3.Error:c.close();raise
    return c

def read(cache_keys):
    import numpy as np
    found = {}
    c = _connect()
    try:
        with c:
            for key in set(cache_keys):
                row = c.execute('SELECT dim,data FROM vectors WHERE key=?', (key,)).fetchone()
                if not row:
                    continue
                dim, data = row
                if not isinstance(dim,int) or not isinstance(data,bytes) or not 1 <= dim <= 4096 or len(data) != dim*4:
                    c.execute('DELETE FROM vectors WHERE key=?', (key,));continue
                vector = np.frombuffer(data, dtype='<f4').copy()
                if not np.isfinite(vector).all() or abs(float(np.linalg.norm(vector))-1) > .01:
                    c.execute('DELETE FROM vectors WHERE key=?', (key,));continue
                found[key] = vector
                c.execute('UPDATE vectors SET used=? WHERE key=?', (time.time(), key))
    finally:
        c.close()
    return found

def write(entries):
    import numpy as np
    c = _connect()
    try:
        with c:
            c.executemany('INSERT OR REPLACE INTO vectors VALUES (?,?,?,?)',
                ((key, len(vector), np.asarray(vector,dtype='<f4').tobytes(), time.time()) for key,vector in entries))
            c.execute('DELETE FROM vectors WHERE key NOT IN (SELECT key FROM vectors ORDER BY used DESC LIMIT ?)', (MAX_ENTRIES,))
    finally:
        c.close()
