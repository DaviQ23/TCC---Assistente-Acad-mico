"""Caminhos do aplicativo; não reutiliza a base de pesquisa do código-fonte."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]

def data_directory():
    if os.environ.get('ACADEMIC_APP_DATA_DIR'):
        return Path(os.environ['ACADEMIC_APP_DATA_DIR']).expanduser().resolve()
    if sys.platform == 'win32':
        base = Path(os.environ['LOCALAPPDATA'])
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share'))
    return base / 'AssistenteAcademico'

def environment(root=ROOT, data=None):
    data = data or data_directory()
    env = os.environ.copy()
    env.update({
        'ACADEMIC_DATA_DIR': str(data / 'study'),
        'ACADEMIC_OLLAMA_URL': 'http://127.0.0.1:11435',
        'HF_HOME': str(root / 'resources/huggingface'),
        'HF_HUB_CACHE': str(root / 'resources/huggingface/hub'),
        'HUGGINGFACE_HUB_CACHE': str(root / 'resources/huggingface/hub'),
        'OLLAMA_MODELS': str(root / 'resources/ollama-models'),
        'OLLAMA_HOST': '127.0.0.1:11435',
        'ACADEMIC_CPU_ONLY': '1',
        'OLLAMA_NO_CLOUD': '1', 'OLLAMA_NUM_PARALLEL': '1',
        'OLLAMA_MAX_LOADED_MODELS': '1', 'OLLAMA_CONTEXT_LENGTH': '2048',
        'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1',
        'HF_HUB_DISABLE_TELEMETRY': '1', 'TOKENIZERS_PARALLELISM': 'false',
        'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
        'PYTHONNOUSERSITE': '1', 'PYTHONUTF8': '1',
    })
    return env

def python_executable():
    path = Path(sys.executable)
    console = path.with_name('python.exe') if sys.platform == 'win32' else path
    return str(console if console.exists() else path)

def engine_executable(root=ROOT):
    return root / 'engine' / ('ollama.exe' if sys.platform == 'win32' else 'ollama')
