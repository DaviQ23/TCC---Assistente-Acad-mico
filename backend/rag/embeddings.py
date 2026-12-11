"""Embeddings em subprocesso local: falhas nativas não encerram a API."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import sqlite3
from contextvars import ContextVar
from . import vector_cache

_active_pids = set()
_active_lock = threading.Lock()

def active_worker_pids():
    with _active_lock:
        return tuple(_active_pids)


ENCODER_REVISION = "minilm-token-windows-v2-isolated-cpu"

class EmbeddingError(RuntimeError):
    pass

def _encode_uncached(texts, model_name):
    import numpy as np
    if not texts:
        raise ValueError("Não há texto para gerar embeddings")
    # Diretório temporário privado, removido inclusive em caso de erro.
    with tempfile.TemporaryDirectory(prefix="academic-embeddings-") as temp:
        directory = Path(temp)
        source = directory / "input.json"
        output = directory / "vectors.npy"
        error = directory / "error.json"
        source.write_text(json.dumps({"texts": texts, "model": model_name}, ensure_ascii=False), encoding="utf-8")
        env = os.environ.copy()
        env.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                    "HF_HUB_DISABLE_TELEMETRY": "1", "TOKENIZERS_PARALLELISM": "false",
                    "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "OPENBLAS_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"})
        try:
            with subprocess.Popen(
                [sys.executable, "-X", "faulthandler", str(Path(__file__).with_name("embedding_worker.py")),
                 str(source), str(output), str(error)],
                env=env,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" and env.get("ACADEMIC_APP_VERSION") else 0,
            ) as worker:
                with _active_lock:
                    _active_pids.add(worker.pid)
                try:
                    try:
                        returncode = worker.wait(timeout=1800)
                    except subprocess.TimeoutExpired:
                        worker.kill()
                        worker.wait()
                        raise
                finally:
                    with _active_lock:
                        _active_pids.discard(worker.pid)
        except subprocess.TimeoutExpired as exc:
            raise EmbeddingError("O processamento de embeddings excedeu 30 minutos e foi encerrado. A API continua disponível.") from exc
        if returncode != 0:
            if error.exists():
                detail = json.loads(error.read_text(encoding="utf-8"))["detail"]
            else:
                detail = (f"O processo local de embeddings encerrou inesperadamente (código {returncode}). "
                          "A API continua disponível. Consulte o terminal para diagnosticar as bibliotecas nativas.")
            raise EmbeddingError(detail)
        if not output.exists():
            raise EmbeddingError("O encoder encerrou sem produzir os vetores")
        vectors = np.load(output, allow_pickle=False)
        if vectors.ndim != 2 or len(vectors) != len(texts) or not np.isfinite(vectors).all():
            raise EmbeddingError("O encoder produziu vetores inválidos; o índice não foi atualizado")
        return vectors.astype("float32", copy=False)

_stats = ContextVar('embedding_stats', default=None)

def last_stats():
    return dict(_stats.get() or {})

def encode(texts, model_name, use_cache=True):
    import numpy as np
    if not texts:
        raise ValueError("Não há texto para gerar embeddings")
    cache_keys = vector_cache.keys(texts, model_name, ENCODER_REVISION) if use_cache else None
    cache_error=False
    try:found=vector_cache.read(cache_keys) if cache_keys else {}
    except (sqlite3.Error,OSError):found={};cache_error=True
    if model_name=='sentence-transformers/all-MiniLM-L6-v2':
        found={key:vector for key,vector in found.items() if len(vector)==384}
    # Mesmos textos dentro de um lote são codificados uma única vez.
    unique = list(dict.fromkeys(texts))
    key_by_text = dict(zip(texts, cache_keys)) if cache_keys else {}
    missing = [text for text in unique if key_by_text.get(text) not in found]
    computed = _encode_uncached(missing, model_name) if missing else None
    vectors = {text:found[key_by_text[text]] for text in unique if key_by_text.get(text) in found}
    if missing:
        vectors.update(zip(missing, computed))
        if cache_keys:
            try:vector_cache.write((key_by_text[text], vectors[text]) for text in missing)
            except (sqlite3.Error,OSError):cache_error=True
    hits = sum(key_by_text.get(text) in found for text in texts)
    _stats.set({'embedding_cache_hits':hits,'embedding_cache_misses':len(missing),
                'embedding_cache_error':cache_error,'embedding_cache_enabled':bool(use_cache),'embedding_cache_snapshot_known':bool(cache_keys)})
    return np.stack([vectors[text] for text in texts]).astype('float32', copy=False)
