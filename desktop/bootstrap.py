"""Preparação explícita; nunca executada durante um experimento."""
import argparse
import json
import os
from pathlib import Path


def initialize(model):
    from backend import storage
    from backend.config import Settings
    # Instalação nova recebe perfil econômico. Bases existentes não são alteradas.
    if storage.get('settings', 'current') is None:
        storage.save('settings', 'current', Settings(
            model=model, chunk_size=120, overlap=20, top_k=2,
            num_ctx=4096, max_tokens=256, num_batch=32,
            num_thread=2, ollama_keep_alive_seconds=0,
        ).model_dump())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['initialize', 'embedding', 'check', 'admin'])
    parser.add_argument('--model', default='llama3.2:1b')
    args = parser.parse_args()
    if args.action == 'embedding':
        os.environ.pop('HF_HUB_OFFLINE', None)
        os.environ.pop('TRANSFORMERS_OFFLINE', None)
        from sentence_transformers import SentenceTransformer
        SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', device='cpu')
    elif args.action == 'check':
        # Realiza inferência curta do encoder para detectar incompatibilidade nativa.
        from backend.rag.embeddings import _encode_uncached
        vectors = _encode_uncached(['Validação local do aplicativo.'],
                                   'sentence-transformers/all-MiniLM-L6-v2')
        if vectors.shape != (1, 384):
            raise RuntimeError('Encoder produziu dimensão inesperada')
    elif args.action == 'admin':
        # A senha nunca aparece nos argumentos, arquivos ou logs.
        import sys
        from backend import auth
        value = json.loads(sys.stdin.read(8192))
        if auth.credentials():
            raise RuntimeError('Administrador já configurado; senha preservada.')
        auth.configure(value['password'])
    else:
        initialize(args.model)


if __name__ == '__main__':
    main()
