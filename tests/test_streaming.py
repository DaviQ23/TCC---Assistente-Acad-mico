"""Entrega incremental e persistência final são verificadas separadamente."""
import json
from fastapi.testclient import TestClient
from backend.main import app
from backend import storage,auth
import backend.main as main

def test_stream_sanitizes_final_record_and_orders_fragments(monkeypatch):
    def execute(*args,on_token=None):
        on_token('Olá ');on_token('mundo')
        return {'id':'stream-test','date':'2026-10-18','question':'Pergunta','answer':'Olá mundo',
                'mode':'sem_rag','model':'test','prompt':'private','total_seconds':3,'sources':[]}
    monkeypatch.setattr(main,'run',execute)
    response=TestClient(app).post('/api/experiment/stream',json={'question':'Pergunta teste','mode':'sem_rag'})
    assert response.status_code==200
    events=[json.loads(line) for line in response.text.splitlines()]
    assert ''.join(e['text'] for e in events if e['type']=='token')=='Olá mundo'
    assert events[-1]['type']=='result' and 'prompt' not in events[-1]['record'] and 'total_seconds' not in events[-1]['record']

def test_stream_failure_has_no_result_and_releases_lock(monkeypatch):
    def fail(*args,on_token=None):
        on_token('partial');raise ValueError('Falha local de teste')
    monkeypatch.setattr(main,'run',fail)
    response=TestClient(app).post('/api/experiment/stream',json={'question':'Pergunta teste','mode':'sem_rag'})
    events=[json.loads(line) for line in response.text.splitlines()]
    assert events[-1]=={'type':'error','detail':'Falha local de teste'}
    assert not main.lock.locked()
    assert not any(e['type']=='result' for e in events)

def test_stream_admin_receives_metrics_and_busy_refused(monkeypatch):
    record={'id':'stream-admin','answer':'Resposta','total_seconds':1}
    monkeypatch.setattr(main,'run',lambda *args,**kwargs:record)
    auth.configure('stream-admin-test-password')
    admin=TestClient(app);admin.post('/api/auth/login',json={'password':'stream-admin-test-password'})
    events=[json.loads(line) for line in admin.post('/api/experiment/stream',json={'question':'Pergunta teste','mode':'sem_rag'}).text.splitlines()]
    assert events[-1]['record']['total_seconds']==1
    with main.exclusive():
        assert admin.post('/api/experiment/stream',json={'question':'Pergunta teste','mode':'sem_rag'}).status_code==409

def test_generation_callback_does_not_change_assembled_answer(monkeypatch):
    from backend.llm import ollama
    from backend.config import Settings
    import httpx
    from contextlib import contextmanager
    @contextmanager
    def stream(method,url,**kwargs):
        yield httpx.Response(200,content='{"message":{"content":"Olá "}}\n{"message":{"content":"mundo"}}\n{"done":true}',request=httpx.Request(method,url))
    monkeypatch.setattr(ollama.client(),'stream',stream)
    chunks=[];result=ollama.generate('Pergunta',[],Settings(),on_token=chunks.append)
    assert ''.join(chunks)==result['answer']=='Olá mundo'


def test_disconnect_stops_delivery_and_does_not_finish_execution():
    import threading
    from backend.experiments.streaming import events
    resume=threading.Event();finished=threading.Event()
    completed=[]
    def execute(on_token):
        try:
            on_token('first')
            assert resume.wait(2)
            on_token('later')
            completed.append(True)
            return {'id':'should-not-complete'}
        finally:finished.set()
    generator=events(execute,lambda r:r)
    assert json.loads(next(generator))['type']=='token'
    generator.close();resume.set()
    assert finished.wait(2) and not completed

def test_interrupted_generation_is_not_persisted(monkeypatch):
    from backend.experiments import experiment
    from backend.config import Settings
    import pytest
    monkeypatch.setattr(experiment,'status',lambda:{'models':[{'name':'llama3.2:3b','digest':'test-only'}]})
    def fail(*args,**kwargs):raise InterruptedError('client closed')
    monkeypatch.setattr(experiment,'generate',fail)
    before=len(storage.all_records('experiments'))
    with pytest.raises(InterruptedError):experiment.run('Pergunta de teste','sem_rag',Settings(),on_token=lambda token:None)
    assert len(storage.all_records('experiments'))==before
