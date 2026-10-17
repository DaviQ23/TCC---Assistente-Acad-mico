"""Regressões: limites de tokens e falha nativa isolada do servidor."""
import pytest
from backend.rag import embeddings
from backend.rag.embedding_worker import token_windows


def test_windows_cover_all_tokens_without_decode():
    class Tokenizer:
        is_fast=True
        model_input_names=['input_ids','attention_mask']
        def __call__(self,text,**options):
            assert options == dict(add_special_tokens=True,truncation=True,max_length=256,
                                   stride=0,return_overflowing_tokens=True,padding=False)
            ids=list(range(1000,1718))
            windows=[[101]+ids[i:i+254]+[102] for i in range(0,len(ids),254)]
            return {'input_ids':windows,'attention_mask':[[1]*len(w) for w in windows],
                    'overflow_to_sample_mapping':[0]*len(windows)}
    windows=token_windows(Tokenizer(),'long text',256)
    assert len(windows)==3
    assert max(len(w['input_ids']) for w in windows)==256
    assert [t for w in windows for t in w['input_ids'][1:-1]]==list(range(1000,1718))
    assert all('overflow_to_sample_mapping' not in w for w in windows)


def test_worker_native_failure_is_a_handled_error(monkeypatch):
    class DeadWorker:
        pid=999999
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def wait(self,timeout):return -11
    def launch(command,**kwargs):
        assert kwargs['env']['HF_HUB_OFFLINE']=='1'
        assert kwargs['env']['OMP_NUM_THREADS']=='1'
        assert kwargs['env']['TOKENIZERS_PARALLELISM']=='false'
        assert '-X' in command and 'faulthandler' in command
        return DeadWorker()
    monkeypatch.setattr(embeddings.subprocess,'Popen',launch)
    with pytest.raises(embeddings.EmbeddingError,match='código -11'):
        embeddings.encode(['texto'],'model')
    assert embeddings.active_worker_pids()==()


def test_worker_failure_returns_503_and_api_survives(monkeypatch):
    from backend.main import app
    from backend.rag import retriever
    from fastapi.testclient import TestClient
    def fail(settings):raise embeddings.EmbeddingError('Falha nativa isolada de teste')
    monkeypatch.setattr(retriever,'process',fail)
    client=TestClient(app)
    assert client.post('/api/documents/process').status_code==503
    assert client.get('/api/documents').status_code==200
    assert client.get('/').status_code==200
