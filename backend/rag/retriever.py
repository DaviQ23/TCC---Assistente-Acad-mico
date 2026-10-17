import json, hashlib, os
from pathlib import Path
from ..config import DATA, DOCUMENTS
from .. import storage
from .loader import load_pages
from .chunker import chunk_pages
from .embeddings import encode, ENCODER_REVISION
INDEX=DATA / "index.faiss"
META=DATA / "index.json"
def fingerprint(settings):
    docs=storage.all_records("documents")
    payload={"documents":sorted((d["id"],d["sha256"]) for d in docs),
             "embedding":settings.embedding,"encoder_revision":ENCODER_REVISION,"size":settings.chunk_size,"overlap":settings.overlap}
    return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
def info(settings):
    if not META.exists() or not INDEX.exists(): return {"ready":False,"chunks":0,"pages":0}
    try:
        meta=json.loads(META.read_text(encoding="utf-8"))
        return {"ready":meta["fingerprint"]==fingerprint(settings),"chunks":len(meta["chunks"]),"pages":meta["pages"]}
    except (ValueError,KeyError): return {"ready":False,"chunks":0,"pages":0}
def process(settings):
    import faiss
    faiss.omp_set_num_threads(1)
    docs=storage.all_records("documents")
    if not docs: raise ValueError("Adicione pelo menos um PDF")
    chunks=[];pages_count=0
    for doc in docs:
        pages=load_pages(DOCUMENTS / (doc["id"]+".pdf"))
        chunks.extend(chunk_pages(pages,doc["id"],doc["name"],settings.chunk_size,settings.overlap))
        pages_count+=len(pages)
    vectors=encode([c["text"] for c in chunks],settings.embedding)
    index=faiss.IndexFlatIP(vectors.shape[1]);index.add(vectors)
    faiss.write_index(index,str(INDEX)+".tmp")
    temp=META.with_suffix(".tmp")
    temp.write_text(json.dumps({"fingerprint":fingerprint(settings),"chunks":chunks,"pages":pages_count},ensure_ascii=False),encoding="utf-8")
    os.replace(str(INDEX)+".tmp",INDEX);os.replace(temp,META)
    return info(settings)
def retrieve(question, settings):
    import faiss
    faiss.omp_set_num_threads(1)
    if not info(settings)["ready"]: raise ValueError("Processe a base: índice ausente ou desatualizado")
    meta=json.loads(META.read_text(encoding="utf-8"))
    index=faiss.read_index(str(INDEX))
    scores,ids=index.search(encode([question],settings.embedding),min(settings.top_k,index.ntotal))
    return [{**meta["chunks"][int(i)],"similarity":float(score)} for score,i in zip(scores[0],ids[0]) if i>=0]
