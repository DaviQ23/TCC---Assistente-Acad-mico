import json, sqlite3
from .config import DATA
DB = DATA / "study.sqlite3"
def connect():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS records (kind TEXT, id TEXT, payload TEXT, PRIMARY KEY(kind,id))")
    return c
def save(kind, ident, value):
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO records VALUES (?,?,?)", (kind,ident,json.dumps(value,ensure_ascii=False)))
def all_records(kind):
    with connect() as c: return [json.loads(x[0]) for x in c.execute("SELECT payload FROM records WHERE kind=? ORDER BY rowid",(kind,))]
def get(kind, ident):
    with connect() as c:
        row=c.execute("SELECT payload FROM records WHERE kind=? AND id=?",(kind,ident)).fetchone()
        return json.loads(row[0]) if row else None
def delete(kind, ident):
    with connect() as c: c.execute("DELETE FROM records WHERE kind=? AND id=?",(kind,ident))
