"""Testes de software com dependências de IA substituídas; não são resultados científicos."""
import os, tempfile, io, json
os.environ['ACADEMIC_DATA_DIR']=tempfile.mkdtemp(prefix='academic-tests-')
import numpy as np
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from backend.main import app
from backend import storage
from backend.config import Settings
from backend.rag.chunker import chunk_pages
from backend.rag import retriever
from backend.experiments import experiment
client=TestClient(app)

def pdf():
    writer=PdfWriter();page=writer.add_blank_page(width=612,height=792)
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
    page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
    stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 50 700 Td (Scientific document about retrieval and language models.) Tj ET')
    page[NameObject('/Contents')]=writer._add_object(stream)
    output=io.BytesIO();writer.write(output);return output.getvalue()

def test_chunk_overlap_and_page_boundaries():
    chunks=chunk_pages([{'page':1,'text':' '.join(str(i) for i in range(800))},{'page':2,'text':'other page'}],'doc','paper.pdf')
    assert len(chunks)==4
    assert chunks[0]['text'].split()[-60:]==chunks[1]['text'].split()[:60]
    assert chunks[-1]['page']==2
    assert len(set(c['id'] for c in chunks))==4

def test_validation_and_security():
    from backend import auth
    public=TestClient(app)
    assert public.get("/api/config").status_code==401
    assert public.put("/api/config",json=Settings().model_dump()).status_code==401
    auth.configure("test-only-password-1234")
    assert client.post("/api/auth/login",json={"password":"test-only-password-1234"}).status_code==200
    assert client.put('/api/config',json={**Settings().model_dump(),'overlap':350}).status_code==422
    assert client.post('/api/documents/process',headers={'origin':'https://external.example'}).status_code==403
    assert client.post('/api/documents/upload',files={'file':('bad.pdf',b'not a pdf')}).status_code==400
    assert client.get('/').status_code==200
    assert len(client.get('/api/questions').json())==15

def test_full_storage_rag_evaluation_export(monkeypatch):
    from backend import auth
    auth.configure('test-only-password-1234')
    assert client.post('/api/auth/login',json={'password':'test-only-password-1234'}).status_code==200
    # FAISS/pypdf/persistence are real; encoder and generation are isolated test doubles.
    def encode(texts, model): return np.tile(np.array([[1.,0.,0.]],dtype='float32'),(len(texts),1))
    monkeypatch.setattr(retriever,'encode',encode)
    monkeypatch.setattr(experiment,'status',lambda:{'models':[{'name':'llama3.2:3b','digest':'test-only'}]})
    monkeypatch.setattr(experiment,'generate',lambda *args:{'answer':'SOFTWARE TEST ONLY','generation_seconds':None,'ttft_seconds':None,'tokens':None,'tokens_per_second':None})
    uploaded=client.post('/api/documents/upload',files={'file':('paper.pdf',pdf(),'application/pdf')})
    assert uploaded.status_code==200,uploaded.text
    assert client.post('/api/documents/upload',files={'file':('paper.pdf',pdf(),'application/pdf')}).status_code==400
    assert client.post('/api/documents/process').json()['ready']
    body={'question':'What is retrieval?','mode':'com_rag','connectivity':'offline','browser_online':False,'connectivity_note':'test only','pair_id':'test-pair'}
    r=client.post('/api/experiment',json=body)
    assert r.status_code==200,r.text
    record=r.json();assert record['sources'][0]['page']==1
    assert record['connectivity']=='offline' and record['browser_online'] is False
    assert record['chunks']==1 and record['top_k']==3
    no_rag=client.post('/api/experiment',json={**body,'mode':'sem_rag'}).json()
    assert no_rag['sources']==[] and no_rag['top_k'] is None and no_rag['chunks']==1
    evaluation={'experiment_id':record['id'],'evaluator':'Teste','correctness':3,'relevance':3,'completeness':3,'grounding':3,'clarity':3,'notes':'test'}
    assert client.post('/api/evaluation',json={**evaluation,'clarity':6}).status_code==422
    assert client.post('/api/evaluation',json=evaluation).status_code==200
    exported=client.get('/api/results/export');assert 'offline' in exported.text and 'SOFTWARE TEST ONLY' in exported.text
    assert client.put('/api/config',json={**Settings().model_dump(),'chunk_size':300}).status_code==200
    assert retriever.info(Settings(chunk_size=300))['ready'] is False
    assert client.post('/api/experiment',json=body).status_code==400
    assert client.delete('/api/documents/'+uploaded.json()['id']).status_code==200
    assert client.delete('/api/experiments/'+record['id']).status_code==200
    assert storage.get('evaluations',record['id']) is None

def test_failed_generation_is_not_saved(monkeypatch):
    monkeypatch.setattr(experiment,'status',lambda:{'models':[]})
    count=len(storage.all_records('experiments'))
    assert client.post('/api/experiment',json={'question':'Some valid question','mode':'sem_rag'}).status_code==400
    assert len(storage.all_records('experiments'))==count

def test_ollama_stream_records_only_reported_metrics(monkeypatch):
    import httpx
    from backend.llm import ollama
    from contextlib import contextmanager
    @contextmanager
    def stream(method,url,**kwargs):
        assert url=='http://127.0.0.1:11434/api/chat'
        assert kwargs['trust_env'] is False
        events=[{'message':{'content':'Resposta '}},{'message':{'content':'local.'}},
                {'done':True,'eval_count':4,'eval_duration':2_000_000_000}]
        yield httpx.Response(200,content='\n'.join(json.dumps(e) for e in events),request=httpx.Request(method,url))
    monkeypatch.setattr(ollama.httpx,'stream',stream)
    result=ollama.generate('Pergunta científica válida',[],Settings())
    assert result['answer']=='Resposta local.'
    assert result['generation_seconds']==2 and result['tokens_per_second']==2
    assert result['ttft_seconds']>=0


def test_incomplete_stream_rejected(monkeypatch):
    import httpx
    from contextlib import contextmanager
    from backend.llm import ollama
    @contextmanager
    def stream(method,url,**kwargs):
        yield httpx.Response(200,content='{"message":{"content":"partial"}}',request=httpx.Request(method,url))
    monkeypatch.setattr(ollama.httpx,'stream',stream)
    with pytest.raises(ValueError,match='concluiu'):
        ollama.generate('Pergunta científica válida',[],Settings())
