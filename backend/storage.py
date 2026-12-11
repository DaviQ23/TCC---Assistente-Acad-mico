"""Persistência local; conexões fechadas e leituras com projeção/paginação."""
import json
import sqlite3
import threading
import unicodedata
from contextlib import contextmanager
from .config import DATA

DB = DATA / "study.sqlite3"
_schema_lock = threading.Lock()
_initialized = set()

@contextmanager
def connect():
    c = sqlite3.connect(DB, timeout=30)
    try:
        key = str(DB.resolve())
        if key not in _initialized:
            with _schema_lock:
                if key not in _initialized:
                    c.execute("PRAGMA journal_mode=WAL")
                    c.execute("CREATE TABLE IF NOT EXISTS records (kind TEXT, id TEXT, payload TEXT, PRIMARY KEY(kind,id))")
                    c.commit()
                    _initialized.add(key)
        with c:
            yield c
    finally:
        c.close()

def save(kind, ident, value):
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO records VALUES (?,?,?)", (kind, ident, json.dumps(value, ensure_ascii=False)))

def iter_records(kind, newest=False):
    order = "DESC" if newest else "ASC"
    with connect() as c:
        for row in c.execute(f"SELECT payload FROM records WHERE kind=? ORDER BY rowid {order}", (kind,)):
            yield json.loads(row[0])

def all_records(kind):
    return list(iter_records(kind))

def get(kind, ident):
    with connect() as c:
        row = c.execute("SELECT payload FROM records WHERE kind=? AND id=?", (kind, ident)).fetchone()
        return json.loads(row[0]) if row else None

def delete(kind, ident):
    with connect() as c:
        c.execute("DELETE FROM records WHERE kind=? AND id=?", (kind, ident))

def normalize(text):
    return ''.join(ch for ch in unicodedata.normalize('NFD', text or '') if not unicodedata.combining(ch)).lower()

def history_page(offset=0, limit=10, search='', mode=''):
    """Não desserializa prompts, fontes ou respostas completas no processo Python."""
    where = "kind='experiments'"
    args = []
    if search.strip():
        where += " AND instr(search_text(json_extract(payload,'$.question') || ' ' || json_extract(payload,'$.answer')), ?) > 0"
        args.append(normalize(search.strip()))
    if mode:
        where += " AND json_extract(payload,'$.mode')=?"
        args.append(mode)
    with connect() as c:
        c.create_function('search_text', 1, normalize, deterministic=True)
        total = c.execute(f"SELECT count(*) FROM records WHERE {where}", args).fetchone()[0]
        rows = c.execute(f"""SELECT id, json_extract(payload,'$.date'), json_extract(payload,'$.question'),
            json_extract(payload,'$.mode'), json_extract(payload,'$.model'), substr(json_extract(payload,'$.answer'),1,220),
            length(json_extract(payload,'$.answer')) FROM records WHERE {where} ORDER BY rowid DESC LIMIT ? OFFSET ?""",
            (*args, limit, offset))
        items = [dict(zip(('id','date','question','mode','model','answer_preview','answer_length'), row)) for row in rows]
    return {'items': items, 'total': total, 'offset': offset, 'limit': limit}

def iter_experiments():
    with connect() as c:
        for payload, evaluation in c.execute("""SELECT e.payload, v.payload FROM records e
                LEFT JOIN records v ON v.kind='evaluations' AND v.id=e.id
                WHERE e.kind='experiments' ORDER BY e.rowid DESC"""):
            record = json.loads(payload)
            record['evaluation'] = json.loads(evaluation) if evaluation else None
            yield record

def results_summary():
    # Projeção em SQLite evita materializar respostas/prompts de toda a coleta.
    with connect() as c:
        rows = c.execute("""SELECT json_object(
            'id',e.id, 'date',json_extract(e.payload,'$.date'),
            'question',json_extract(e.payload,'$.question'), 'mode',json_extract(e.payload,'$.mode'),
            'model',json_extract(e.payload,'$.model'), 'connectivity',json_extract(e.payload,'$.connectivity'),
            'total_seconds',json_extract(e.payload,'$.total_seconds'),
            'backend_peak_mb',json_extract(e.payload,'$.backend_peak_mb'),
            'backend_with_encoder_peak_mb',json_extract(e.payload,'$.backend_with_encoder_peak_mb'),
            'ollama_peak_mb',json_extract(e.payload,'$.ollama_peak_mb'),
            'settings',json_object('top_k',json_extract(e.payload,'$.settings.top_k')),
            'evaluation',json(v.payload))
            FROM records e LEFT JOIN records v ON v.kind='evaluations' AND v.id=e.id
            WHERE e.kind='experiments' ORDER BY e.rowid DESC""")
        return [json.loads(row[0]) for row in rows]
