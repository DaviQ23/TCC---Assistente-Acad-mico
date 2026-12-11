import json
import hashlib
import os
import threading
from ..config import DATA, DOCUMENTS
from .. import storage
from .loader import load_pages
from .chunker import chunk_pages
from .embeddings import encode, ENCODER_REVISION
from .vector_cache import model_revision

INDEX=DATA / 'index.faiss'
META=DATA / 'index.json'
CACHE_LIMIT=4*1024*1024
_cache_lock=threading.RLock()
_cached_signature=None
_cached_meta=None
_cached_index=None
_cached_summary=None

def fingerprint(settings):
    docs=storage.all_records('documents')
    payload={'documents':sorted((d['id'],d['sha256']) for d in docs),
             'embedding':settings.embedding,'model_revision':model_revision(settings.embedding),'encoder_revision':ENCODER_REVISION,'size':settings.chunk_size,'overlap':settings.overlap}
    return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()

def clear_cache():
    global _cached_signature,_cached_meta,_cached_index,_cached_summary
    with _cache_lock:
        _cached_signature=_cached_meta=_cached_index=_cached_summary=None

def _signature():
    result=[]
    for p in (META,INDEX):
        stat=p.stat();result.append((str(p),stat.st_mtime_ns,stat.st_size,stat.st_ino))
    return tuple(result)

def _load(with_index=False):
    global _cached_signature,_cached_meta,_cached_index,_cached_summary
    with _cache_lock:
        signature=_signature()
        if signature != _cached_signature:
            clear_cache()
        meta=_cached_meta
        if meta is None:
            meta=json.loads(META.read_text(encoding='utf-8'))
        small=sum(item[2] for item in signature)<=CACHE_LIMIT
        index=_cached_index
        if with_index and index is None:
            import faiss
            faiss.omp_set_num_threads(1)
            index=faiss.read_index(str(INDEX))
        _cached_signature=signature
        _cached_summary={'fingerprint':meta['fingerprint'],'chunks':len(meta['chunks']),'pages':meta['pages']}
        if small:
            _cached_meta=meta
            if index is not None:
                _cached_index=index
        return meta,index

def info(settings):
    try:
        with _cache_lock:
            if _signature()!=_cached_signature or _cached_summary is None:_load()
            summary=dict(_cached_summary)
        return {'ready':summary['fingerprint']==fingerprint(settings),'chunks':summary['chunks'],'pages':summary['pages']}
    except (OSError,ValueError,KeyError,TypeError):
        return {'ready':False,'chunks':0,'pages':0}

def process(settings,force=False):
    import faiss
    faiss.omp_set_num_threads(1)
    state=info(settings)
    if state['ready'] and not force:return {**state,'unchanged':True}
    docs=storage.all_records('documents')
    if not docs:raise ValueError('Adicione pelo menos um PDF')
    chunks=[];pages_count=0
    for doc in docs:
        pages=load_pages(DOCUMENTS/(doc['id']+'.pdf'))
        chunks.extend(chunk_pages(pages,doc['id'],doc['name'],settings.chunk_size,settings.overlap))
        pages_count+=len(pages)
        del pages
    vectors=encode([c['text'] for c in chunks],settings.embedding,use_cache=settings.embedding_cache)
    index=faiss.IndexFlatIP(vectors.shape[1]);index.add(vectors)
    faiss.write_index(index,str(INDEX)+'.tmp')
    temp=META.with_suffix('.tmp')
    temp.write_text(json.dumps({'fingerprint':fingerprint(settings),'chunks':chunks,'pages':pages_count,'model_revision':model_revision(settings.embedding)},ensure_ascii=False),encoding='utf-8')
    os.replace(str(INDEX)+'.tmp',INDEX);os.replace(temp,META)
    clear_cache()
    return info(settings)

def retrieve(question,settings):
    meta,index=_load(with_index=True) if META.exists() and INDEX.exists() else (None,None)
    if meta is None or meta['fingerprint']!=fingerprint(settings):
        raise ValueError('Processe a base: índice ausente ou desatualizado')
    if index.ntotal!=len(meta['chunks']):
        clear_cache();raise ValueError('Índice inconsistente. Reprocesse a base.')
    vector=encode([question],settings.embedding,use_cache=settings.embedding_cache)
    scores,ids=index.search(vector,min(settings.top_k,index.ntotal))
    return [{**meta['chunks'][int(i)],'similarity':float(score)} for score,i in zip(scores[0],ids[0]) if i>=0]
