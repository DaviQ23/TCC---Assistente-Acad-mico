"""Copia a instalação atual para a instalação existente na Mesa do mesmo Mac."""
from pathlib import Path
import datetime
import hashlib
import shutil
import sqlite3
import subprocess
import sys

SOURCE = Path(__file__).resolve().parents[1]
DESTINATION = Path.home() / 'Desktop' / 'Assitente Acadêmico' / 'outputs' / 'assistente-academico'
SKIP = {'.git', '__pycache__', '.pytest_cache', '.DS_Store'}

def main():
    if SOURCE.resolve() == DESTINATION.resolve():
        raise SystemExit('Execute o atualizador a partir da cópia em Documents/ChatGPT/Davi.')
    if not (DESTINATION / 'backend/main.py').is_file():
        raise SystemExit('A instalação esperada na Mesa não foi encontrada. Nenhum arquivo alterado.')
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    backup = DESTINATION.parent / ('assistente-academico-backup-' + stamp)
    # A versão anterior é preservada antes de qualquer substituição.
    shutil.copytree(DESTINATION, backup, symlinks=True,
                    ignore=shutil.ignore_patterns(*SKIP, '.venv'))
    print('Backup concluído:', backup, flush=True)
    if (DESTINATION / 'backend/data').exists():
        shutil.rmtree(DESTINATION / 'backend/data')
    # O diretório de dados deve refletir a versão atual, sem PDFs antigos remanescentes.
    link = DESTINATION / '.ollama-models/blobs'
    if link.is_symlink():
        link.unlink()
    shutil.copytree(SOURCE, DESTINATION, dirs_exist_ok=True, symlinks=True,
                    ignore=shutil.ignore_patterns(*SKIP, '.venv', '*.sqlite3', '*.sqlite3-wal', '*.sqlite3-shm'))
    # Usa a API de backup do SQLite para capturar também transações confirmadas no WAL.
    for original in (SOURCE / 'backend/data').glob('*.sqlite3'):
        target = DESTINATION / original.relative_to(SOURCE)
        for suffix in ('-wal', '-shm'):
            Path(str(target) + suffix).unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        with sqlite3.connect(str(original)) as src, sqlite3.connect(str(target)) as dst:
            src.backup(dst)
    # Dependências já instaladas no mesmo Mac; ajusta os caminhos do ambiente.
    venv = DESTINATION / '.venv'
    if not venv.exists():
        shutil.copytree(SOURCE / '.venv', venv, symlinks=True)
    subprocess.run([sys.base_prefix + '/bin/python3.11', '-m', 'venv', '--without-pip', str(venv)], check=True)
    checked = 0
    for area in ('backend', 'frontend', 'desktop'):
        for original in (SOURCE / area).rglob('*'):
            relative = original.relative_to(SOURCE)
            if any(part in SKIP or part == 'data' for part in relative.parts) or not original.is_file():
                continue
            copied = DESTINATION / relative
            if hashlib.sha256(original.read_bytes()).digest() != hashlib.sha256(copied.read_bytes()).digest():
                raise RuntimeError('Falha na verificação: ' + str(relative))
            checked += 1
    print('Arquivos de aplicação conferidos:', checked)
    print('Atualização concluída:', DESTINATION)

if __name__ == '__main__':
    main()
