#!/bin/sh
# Backend e frontend no mesmo processo; não instala dependências.
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
if [ ! -x .venv/bin/python ]; then
    echo "Ambiente Python não encontrado nesta pasta."
    echo "Crie com python3.11 -m venv .venv e instale requirements.txt."
    exit 1
fi
printf '%s\n' 'Abra http://localhost:8000 no navegador.' 'Mantenha o Ollama executando. Para encerrar o site, pressione Ctrl+C.'
exec .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
