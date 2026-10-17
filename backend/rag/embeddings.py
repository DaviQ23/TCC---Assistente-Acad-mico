"""Embeddings em subprocesso local: falhas nativas não encerram a API."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

_active_pids = set()
_active_lock = threading.Lock()

def active_worker_pids():
    with _active_lock:
        return tuple(_active_pids)


ENCODER_REVISION = "minilm-token-windows-v2-isolated-cpu"

class EmbeddingError(RuntimeError):
    pass

def encode(texts, model_name):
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
