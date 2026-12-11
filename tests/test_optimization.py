"""Regressões de cache, custos de leitura, permissões e parâmetros; não são coleta científica."""
import json
import sqlite3
from pathlib import Path
import numpy as np
import pytest
from fastapi.testclient import TestClient
from backend import storage,auth
from backend.config import Settings
from backend.main import app
from backend.rag import embeddings,vector_cache,retriever

@pytest.fixture
def vector_store(tmp_path,monkeypatch):
    monkeypatch.setattr(vector_cache,'DATA',tmp_path)
    monkeypatch.setattr(vector_cache,'model_revision',lambda model:'snapshot-A')
    calls=[]
    def encode(texts,model):
        calls.append(list(texts));return np.tile(np.array([[1.,0.,0.]],dtype='float32'),(len(texts),1))
    monkeypatch.setattr(embeddings,'_encode_uncached',encode)
    return calls

def test_cache_reuses_exact_text_and_encodes_only_changes(vector_store):
    first=embeddings.encode(['A','B','A'],'local-model')
    second=embeddings.encode(['B','C'],'local-model')
    assert vector_store==[['A','B'],['C']]
    assert first.shape==(3,3) and second.shape==(2,3)
    assert embeddings.last_stats()['embedding_cache_hits']==1
    assert embeddings.last_stats()['embedding_cache_misses']==1

def test_cache_off_and_snapshot_change_do_not_reuse(vector_store,monkeypatch):
    embeddings.encode(['A'],'m')
    embeddings.encode(['A'],'m',use_cache=False)
    assert len(vector_store)==2
    monkeypatch.setattr(vector_cache,'model_revision',lambda model:'snapshot-B')
    embeddings.encode(['A'],'m')
    assert len(vector_store)==3
    monkeypatch.setattr(vector_cache,'model_revision',lambda model:None)
    embeddings.encode(['A'],'m');embeddings.encode(['A'],'m')
    assert len(vector_store)==5

def test_corrupt_and_evicted_cache_entries_recomputed(vector_store,monkeypatch):
    monkeypatch.setattr(vector_cache,'MAX_ENTRIES',2)
    embeddings.encode(['A','B','C'],'m')
    with sqlite3.connect(vector_cache.DATA/'embedding-cache.sqlite3') as c:
        assert c.execute('SELECT count(*) FROM vectors').fetchone()[0]==2
        c.execute('UPDATE vectors SET data=?',(b'corrupt',))
    embeddings.encode(['C'],'m')
    assert vector_store[-1]==['C']

def test_storage_connections_are_closed():
    with storage.connect() as connection:connection.execute('SELECT 1')
    with pytest.raises(sqlite3.ProgrammingError):connection.execute('SELECT 1')

def test_paginated_history_search_and_private_details():
    student=TestClient(app)
    ids=['opt-test-'+str(i) for i in range(17)]
    try:
        for ident in ids:
            storage.save('experiments',ident,{'id':ident,'date':'2026-10-18T00:00:00Z','question':'Células humanas '+ident,
                'answer':'Resposta importante '+('longa '*1000),'mode':'com_rag','model':'test','settings':{'top_k':3},
                'prompt':'private','total_seconds':7,'sources':[{'document':'a.pdf','page':1,'text':'contexto','similarity':.5}]})
        page=student.get('/api/history/page',params={'search':'celulas humanas opt-test','limit':10}).json()
        assert page['total']==17 and len(page['items'])==10
        assert all(len(item['answer_preview'])<=220 and 'answer' not in item and 'prompt' not in item for item in page['items'])
        next_page=student.get('/api/history/page',params={'search':'opt-test','offset':10,'limit':10}).json()
        assert len(next_page['items'])==7
        assert not set(r['id'] for r in page['items'])&set(r['id'] for r in next_page['items'])
        assert student.get('/api/history/page',params={'limit':999}).status_code==422
        detail=student.get('/api/history/'+ids[0]).json()
        assert len(detail['answer'])>220 and 'total_seconds' not in detail and 'prompt' not in detail
        assert 'similarity' not in detail['sources'][0]
        assert student.get('/api/experiments/'+ids[0]).status_code==401
        assert student.get('/api/results/summary').status_code==401
        assert student.get('/api/history/unknown-id').status_code==404
        auth.configure('optimization-only-password-1234')
        admin=TestClient(app);assert admin.post('/api/auth/login',json={'password':'optimization-only-password-1234'}).status_code==200
        summaries=admin.get('/api/results/summary').json()
        summary=next(r for r in summaries if r['id']==ids[0])
        assert summary['total_seconds']==7 and 'answer' not in summary and 'sources' not in summary and 'prompt' not in summary
        assert admin.get('/api/experiments/'+ids[0]).json()['prompt']=='private'
    finally:
        for ident in ids:storage.delete('experiments',ident)

def test_index_metadata_reused_and_file_changes_invalidate(tmp_path,monkeypatch):
    import faiss
    meta=tmp_path/'index.json';index=tmp_path/'index.faiss'
    monkeypatch.setattr(retriever,'META',meta);monkeypatch.setattr(retriever,'INDEX',index)
    monkeypatch.setattr(retriever,'fingerprint',lambda settings:'fingerprint')
    model=faiss.IndexFlatIP(3);model.add(np.array([[1.,0.,0.]],dtype='float32'));faiss.write_index(model,str(index))
    payload={'fingerprint':'fingerprint','chunks':[{'text':'one'}],'pages':1}
    meta.write_text(json.dumps(payload));retriever.clear_cache()
    first,_=retriever._load();second,_=retriever._load()
    assert first is second
    payload['chunks'].append({'text':'two'});meta.write_text(json.dumps(payload))
    assert retriever.info(Settings())['chunks']==2
    with pytest.raises(ValueError,match='inconsistente'):retriever.retrieve('query',Settings())
    retriever.clear_cache()

def test_sampler_discovers_processes_less_frequently(monkeypatch):
    from backend.experiments import metrics
    times=[0.]
    monkeypatch.setattr(metrics.time,'monotonic',lambda:times[0])
    scans=[];rss_reads=[]
    class Process:
        def __init__(self,pid,name):self.pid=pid;self.info={'name':name}
        def memory_info(self):rss_reads.append(self.pid);return type('Memory',(),{'rss':100})()
    monkeypatch.setattr(metrics.psutil,'process_iter',lambda attrs:scans.append(attrs) or iter([Process(1,'ollama'),Process(2,'other')]))
    sampler=metrics.MemorySampler();sampler.sample();sampler.sample()
    assert len(scans)==1 and 2 not in rss_reads
    times[0]=1.1;sampler.sample();assert len(scans)==2

def test_llm_resource_settings_and_offline_transport(monkeypatch):
    from backend.llm import ollama
    from contextlib import contextmanager
    import httpx
    captured=[]
    @contextmanager
    def stream(method,url,**kwargs):
        captured.append(kwargs['json'])
        yield httpx.Response(200,content='{"message":{"content":"real format test"}}\n{"done":true}',request=httpx.Request(method,url))
    monkeypatch.setattr(ollama.client(),'stream',stream)
    ollama.generate('Test question',[],Settings(num_thread=2,num_batch=32,ollama_keep_alive_seconds=0))
    assert captured[0]['keep_alive']==0 and captured[0]['options']['num_thread']==2 and captured[0]['options']['num_batch']==32
    assert ollama.client().trust_env is False


def test_cache_database_failure_falls_back_to_calculation(vector_store,monkeypatch):
    def fail(*args):raise sqlite3.DatabaseError('broken cache')
    monkeypatch.setattr(vector_cache,'read',fail)
    monkeypatch.setattr(vector_cache,'write',fail)
    assert embeddings.encode(['A'],'m').shape==(1,3)
    assert embeddings.last_stats()['embedding_cache_error'] is True

def test_unchanged_index_does_not_reencode(tmp_path,monkeypatch):
    monkeypatch.setattr(retriever,'info',lambda s:{'ready':True,'chunks':2,'pages':1})
    monkeypatch.setattr(retriever,'encode',lambda *args,**kwargs:pytest.fail('Encoder chamado sem alteração no corpus'))
    assert retriever.process(Settings())['unchanged'] is True

def test_large_upload_is_rejected_and_partial_file_removed():
    import backend.main as main
    from backend.config import DOCUMENTS
    class Stream:
        def __init__(self):self.calls=0;self.max_read=0
        def read(self,size):
            self.calls+=1;self.max_read=max(self.max_read,size)
            if self.calls>400:return b''
            return b'%PDF-'+b' '*(size-5)
    stream=Stream()
    upload=type('Upload',(),{'filename':'too-large.pdf','file':stream})()
    before=set(DOCUMENTS.iterdir())
    with pytest.raises(ValueError,match='20 MB'):main.upload(upload)
    assert set(DOCUMENTS.iterdir())==before
    assert stream.max_read<=64*1024

@pytest.mark.parametrize('cpu_only', [True,False])
def test_desktop_cpu_mode_is_explicit_and_recorded_in_prompt(monkeypatch,cpu_only):
    from backend.llm import ollama
    from contextlib import contextmanager
    import httpx
    if cpu_only:monkeypatch.setenv('ACADEMIC_CPU_ONLY','1')
    else:monkeypatch.delenv('ACADEMIC_CPU_ONLY',raising=False)
    @contextmanager
    def stream(method,url,**kwargs):
        yield httpx.Response(200,content='{"message":{"content":"teste"}}\n{"done":true}',request=httpx.Request(method,url))
    monkeypatch.setattr(ollama.client(),'stream',stream)
    generated=ollama.generate('Pergunta de teste',[],Settings())
    options=generated['prompt']['options']
    if cpu_only:assert options['num_gpu']==0
    else:assert 'num_gpu' not in options
