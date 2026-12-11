"""Constrói pacote Windows x64 no próprio Windows; não inclui dados do pesquisador."""
import argparse
from contextlib import contextmanager
import ctypes
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[2]
PYTHON_VERSION = '3.13.16'
PYTHON_SHA256 = '97dae5274cc54867065e8d5a3226e48c35017ed332a0fdb0e27d5b5821961297'


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def download(url, destination, digest=None):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and digest and sha256(destination) == digest:
        return
    temp = destination.with_suffix(destination.suffix + '.partial')
    print('Baixando', destination.name, flush=True)
    try:
        with urlopen(Request(url, headers={'User-Agent': 'AcademicLocalBuilder/0.1'}), timeout=90) as source, temp.open('wb') as output:
            shutil.copyfileobj(source, output, 1024*1024)
        if digest and sha256(temp) != digest:
            raise RuntimeError(f'Checksum incorreto: {destination.name}')
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)


def extract(archive, directory):
    """Valida todos os membros antes de extrair: sem traversal, symlink ou drive."""
    directory.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as source:
        infos = source.infolist()
        for info in infos:
            name = info.filename.replace('\\', '/')
            mode = info.external_attr >> 16
            if name.startswith('/') or ':' in name or '..' in Path(name).parts or stat.S_ISLNK(mode):
                raise ValueError(f'Membro ZIP não permitido: {name}')
        size = sum(info.file_size for info in infos)
        if shutil.disk_usage(directory).free < size + 256*1024**2:
            raise RuntimeError('Disco insuficiente para extrair o pacote')
        source.extractall(directory)


def run(args, **kwargs):
    print('Executando:', ' '.join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), check=True, **kwargs)


def copy_source(destination):
    # Allowlist: nenhuma base SQLite, PDF, credencial ou backup entra no instalador.
    for folder in ('backend', 'frontend', 'desktop'):
        shutil.copytree(ROOT / folder, destination / folder,
            ignore=shutil.ignore_patterns('data', '__pycache__', '*.pyc', '*.log', '.DS_Store'), dirs_exist_ok=True)
    for name in ('README.md', 'ADMINISTRACAO.md', 'requirements.txt', 'prepare_models.py', 'configurar_admin.py'):
        shutil.copy2(ROOT / name, destination / name)


def ollama_asset(version):
    suffix = 'latest' if not version else 'tags/' + version
    url = 'https://api.github.com/repos/ollama/ollama/releases/' + suffix
    with urlopen(Request(url, headers={'User-Agent': 'AcademicLocalBuilder/0.1'}), timeout=60) as response:
        release = json.load(response)
    asset = next(a for a in release['assets'] if a['name'] == 'ollama-windows-amd64.zip')
    digest = asset.get('digest', '')
    if not digest.startswith('sha256:'):
        raise RuntimeError('Release sem SHA-256 publicado. Selecione outra versão; não será usado download sem verificação.')
    return release['tag_name'], asset['browser_download_url'], digest.split(':')[1]


def require_windows():
    if sys.platform != 'win32' or platform.machine().lower() not in ('amd64', 'x86_64'):
        raise RuntimeError('Gere este pacote em Windows x64. Não copie o ambiente do Mac.')
    if sys.version_info[:2] != (3, 13) or sys.maxsize < 2**32:
        raise RuntimeError('Use Python 3.13 x64 para resolver as mesmas wheels do runtime privado.')


def occupied_drives():
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    if not mask:
        raise RuntimeError('Nao foi possivel consultar as unidades do Windows')
    return {chr(65+i)+':' for i in range(26) if mask & (1 << i)}


@contextmanager
def short_payload_path(payload):
    """Alias temporário no mesmo processo/logon; sem cópia nem alteração de arquivos."""
    if sys.platform != 'win32':
        yield str(payload)
        return
    occupied = occupied_drives()
    drive = next((letter+':' for letter in 'RSTUVWXYZQPONMLKJIHGFED' if letter+':' not in occupied), None)
    if drive is None:
        raise RuntimeError('Nenhuma letra de unidade livre para o caminho curto. Use uma pasta curta para construir.')
    subst = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/subst.exe'
    subprocess.run([str(subst), drive, str(payload)], check=True)
    try:
        print('Usando caminho curto temporario:', drive, '->', payload, flush=True)
        # Sem barra final: a macro do Inno acrescenta a barra em Source.
        yield drive
    finally:
        removed = subprocess.run([str(subst), drive, '/D'], check=False)
        if removed.returncode:
            print('Aviso: encerre processos que usam', drive, 'e remova o alias com subst', drive, '/D', flush=True)


def compile_payload(payload, output, compiler, mode):
    payload = Path(payload).resolve()
    output = Path(output).resolve()
    compiler = Path(compiler).resolve()
    if not compiler.is_file():
        raise RuntimeError('Compilador Inno Setup nao encontrado: '+str(compiler))
    required = ('runtime/python.exe', 'engine/ollama.exe', 'frontend/index.html',
                'desktop/app.json', 'integrity.json', 'prerequisites/VC_redist.x64.exe')
    if any(not (payload/name).is_file() for name in required):
        raise RuntimeError('Pacote ainda nao preparado. Esta opcao so finaliza a etapa de compilacao.')
    manifest = json.loads((payload/'desktop/app.json').read_text(encoding='utf-8'))
    if bool(manifest.get('offline_bundle')) != (mode == 'offline'):
        raise RuntimeError('O modo selecionado nao corresponde ao pacote preparado')
    if mode == 'offline' and not manifest.get('cpu_smoke_test_completed'):
        raise RuntimeError('A validacao CPU do pacote offline ainda nao foi concluida')
    output.mkdir(parents=True, exist_ok=True)
    print('Conferindo arquivos preparados. Nenhum download sera realizado...', flush=True)
    integrity = json.loads((payload/'integrity.json').read_text(encoding='utf-8'))
    for relative, digest in integrity.items():
        path = Path(relative)
        if path.is_absolute() or '..' in path.parts or ':' in relative:
            raise RuntimeError('Caminho invalido no manifesto: '+relative)
        file = payload/path
        if not file.is_file() or sha256(file) != digest:
            raise RuntimeError('Arquivo preparado ausente ou alterado: '+relative)
    # Inno 6 recebe nomes de origem curtos mesmo quando Downloads tem nomes longos.
    with short_payload_path(payload) as short:
        run([compiler, f'/DPayloadDir={short}', f'/DOutputFolder={output}', f'/DBundleMode={mode}',
             ROOT/'desktop/windows/installer.iss'])
    print('Instalador gerado em', output, flush=True)
    print('Copie o EXE junto com TODOS os arquivos BIN para a mesma pasta.', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--compile-only', action='store_true', help='Reaproveita o pacote ja preparado; nao baixa dependencias nem modelos')
    parser.add_argument('--offline', action='store_true', help='Inclui ambos os modelos; requer internet na construção')
    parser.add_argument('--ollama-version', help='Tag exata; omitida resolve uma vez e registra no manifesto')
    parser.add_argument('--model', default='llama3.2:1b')
    parser.add_argument('--iscc', type=Path, help='Inno Setup 6: caminho de ISCC.exe')
    parser.add_argument('--output', type=Path, default=ROOT / 'dist/windows')
    args = parser.parse_args()
    require_windows()
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    if not args.model or any(x in args.model.lower() for x in ('cloud', '://', '/', '\\')):
        raise ValueError('Informe uma tag de modelo local, como llama3.2:1b')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    payload = output / ('payload-offline' if args.offline else 'payload-online')
    if args.compile_only:
        if not args.iscc:
            raise RuntimeError('Informe --iscc para finalizar o instalador')
        compile_payload(payload, output, args.iscc, 'offline' if args.offline else 'online')
        return
    if payload.exists():
        raise RuntimeError(f'Destino já existe: {payload}. Use outro --output para preservar o pacote anterior.')
    payload.mkdir()
    cache = output / 'downloads'
    runtime_zip = cache / f'python-{PYTHON_VERSION}-embed-amd64.zip'
    download(f'https://www.python.org/ftp/python/{PYTHON_VERSION}/{runtime_zip.name}', runtime_zip, PYTHON_SHA256)
    extract(runtime_zip, payload / 'runtime')
    pth = payload / 'runtime/python313._pth'
    pth.write_text('python313.zip\n.\n..\nLib/site-packages\nimport site\n', encoding='utf-8')
    copy_source(payload)
    runtime = payload / 'runtime/python.exe'
    site_packages = payload / 'runtime/Lib/site-packages'
    wheels = output / 'wheels'
    wheels.mkdir(exist_ok=True)
    # Resolve PyTorch exclusivamente no índice CPU; evita baixar CUDA para o pacote.
    with tempfile.TemporaryDirectory(prefix='academic-torch-') as temp:
        run([sys.executable, '-m', 'pip', 'download', '--only-binary=:all:', '--no-deps',
             '--index-url', 'https://download.pytorch.org/whl/cpu', '--dest', temp, 'torch'])
        torch_wheel = next(Path(temp).glob('torch-*.whl'))
        with zipfile.ZipFile(torch_wheel) as archive:
            metadata = next(name for name in archive.namelist() if name.endswith('.dist-info/METADATA'))
            torch_version = BytesParser().parsebytes(archive.read(metadata))['Version']
        if '+cpu' not in torch_version:
            raise RuntimeError('A wheel de PyTorch não declara distribuição CPU')
        wheel_file = wheels / torch_wheel.name
        shutil.copy2(torch_wheel, wheel_file)
        run([sys.executable, '-m', 'pip', 'download', '--only-binary=:all:', '--dest', wheels,
             '-r', ROOT / 'requirements.txt', wheel_file])
    run([sys.executable, '-m', 'pip', 'install', '--only-binary=:all:', '--no-index', '--find-links', wheels,
         '--no-compile', '--target', site_packages, '-r', ROOT / 'requirements.txt', f'torch=={torch_version}'])
    # PyTorch/FAISS podem depender do runtime C++ do Windows.
    # O mesmo instalador oficial acompanha a distribuição para máquinas limpas.
    redist = payload / 'prerequisites/VC_redist.x64.exe'
    download('https://aka.ms/vc14/vc_redist.x64.exe', redist)
    run(['powershell.exe', '-NoProfile', '-File', ROOT / 'desktop/windows/verify_signed.ps1',
         '-Path', redist, '-Publisher', 'Microsoft Corporation'])
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64') as key:
            cpp_installed = winreg.QueryValueEx(key, 'Installed')[0] == 1
    except OSError:
        cpp_installed = False
    if not cpp_installed:
        # O instalador assinado solicita a permissão do Windows quando necessária.
        completed = subprocess.run([str(redist), '/install', '/passive', '/norestart'])
        if completed.returncode not in (0, 1638):
            raise RuntimeError('Conclua o runtime Microsoft C++ (reinicie se solicitado) e construa novamente.')
    run([runtime, '-c', 'import torch,faiss,psutil,fastapi,pypdf,sentence_transformers; assert torch.version.cuda is None; print("Dependências CPU disponíveis")'])
    version, url, digest = ollama_asset(args.ollama_version)
    engine_zip = cache / f'ollama-{version}-windows-amd64.zip'
    download(url, engine_zip, digest)
    extract(engine_zip, payload / 'engine')
    # Remove somente diretórios explicitamente GPU. A geração CPU real é validada
    # no pacote offline; um layout diferente exige revisar a lista antes de publicar.
    excluded = []
    for directory in sorted((payload / 'engine').rglob('*'), key=lambda p: len(p.parts)):
        if directory.is_dir() and any(key in directory.name.lower() for key in ('cuda', 'rocm', 'vulkan', 'mlx')):
            excluded.append(str(directory.relative_to(payload / 'engine')))
            shutil.rmtree(directory)
    (payload / 'CPU-ENGINE.json').write_text(json.dumps({'excluded_gpu_directories': excluded}, indent=2), encoding='utf-8')
    engine = payload / 'engine/ollama.exe'
    run([engine, '--version'])
    manifest = json.loads((payload / 'desktop/app.json').read_text(encoding='utf-8'))
    manifest.update({'model': args.model, 'offline_bundle': args.offline, 'python': PYTHON_VERSION,
                     'torch': torch_version, 'ollama': version, 'ollama_archive_sha256': digest})
    (payload / 'desktop/app.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    from desktop.paths import environment
    env = environment(payload, output / 'validation-data')
    with (output / 'dependency-versions.json').open('w', encoding='utf-8') as report:
        run([runtime, '-c', 'import importlib.metadata as m,json; print(json.dumps(sorted((d.metadata["Name"],d.version) for d in m.distributions()),indent=2))'],
        stdout=report)
    shutil.copy2(output / 'dependency-versions.json', payload / 'BUILD-DEPENDENCIES.json')
    # Índice e SQLite temporários de validação nunca entram no payload.
    run([runtime, '-m', 'desktop.bootstrap', 'initialize', '--model', args.model], cwd=payload, env=env)
    if args.offline:
        online_env = dict(env)
        online_env.pop('HF_HUB_OFFLINE', None)
        online_env.pop('TRANSFORMERS_OFFLINE', None)
        run([runtime, '-m', 'desktop.bootstrap', 'embedding'], cwd=payload, env=online_env)
        run([runtime, '-m', 'desktop.bootstrap', 'check'], cwd=payload, env=env)
        env['OLLAMA_HOST'] = '127.0.0.1:11436'
        from desktop.launcher import local_json, port_busy
        if port_busy(11436): raise RuntimeError('Porta de preparação 11436 ocupada')
        with (output / 'model-preparation.log').open('wb') as log:
            process = subprocess.Popen([str(engine), 'serve'], env=env, stdout=log, stderr=log)
            try:
                import time
                for _ in range(120):
                    if process.poll() is not None: raise RuntimeError('Motor encerrou na preparação')
                    try:
                        local_json('http://127.0.0.1:11436/api/tags'); break
                    except OSError: time.sleep(.5)
                else: raise RuntimeError('Motor não respondeu')
                run([engine, 'pull', args.model], env=env)
                # Guarda a licença e os metadados reais do modelo na distribuição.
                from urllib.request import build_opener, ProxyHandler
                request = Request('http://127.0.0.1:11436/api/show',
                    data=json.dumps({'model': args.model}).encode(), headers={'Content-Type':'application/json'})
                with build_opener(ProxyHandler({})).open(request, timeout=30) as response:
                    model_info = json.load(response)
                if model_info.get('remote_host') or model_info.get('remote_model'):
                    raise RuntimeError('Modelos remotos não são permitidos')
                (payload / 'MODEL-LICENSE.txt').write_text(model_info.get('license', 'Consulte a licença do modelo selecionado.'), encoding='utf-8')
                tags = local_json('http://127.0.0.1:11436/api/tags')
                manifest['models'] = tags['models']
                request = Request('http://127.0.0.1:11436/api/generate',
                    data=json.dumps({'model':args.model, 'prompt':'Responda apenas: teste local.',
                        'stream':False, 'keep_alive':0, 'options':{'num_gpu':0, 'num_predict':8,
                        'num_ctx':2048, 'num_thread':2, 'num_batch':32}}).encode(),
                    headers={'Content-Type':'application/json'})
                with build_opener(ProxyHandler({})).open(request, timeout=600) as response:
                    probe = json.load(response)
                if not probe.get('done') or not probe.get('response','').strip():
                    raise RuntimeError('Falha na validação real do motor CPU')
                manifest['cpu_smoke_test_completed'] = True
            finally:
                if process.poll() is None:
                    subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], check=False)
                    process.wait(timeout=30)
        (payload / 'desktop/app.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    # O download por Sentence Transformers já seleciona os pesos necessários.
    # Não duplica pesos em cache de pip nem distribui wheels ao usuário final.
    (payload / 'Iniciar.cmd').write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\nstart "" "%~dp0runtime\\pythonw.exe" -m desktop.launcher\r\n')
    files = {str(p.relative_to(payload)).replace('\\','/'): sha256(p)
             for p in payload.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    (payload / 'integrity.json').write_text(json.dumps(files, indent=2), encoding='utf-8')
    if args.iscc:
        mode = 'offline' if args.offline else 'online'
        compile_payload(payload, output, args.iscc, mode)
    print('Pacote preparado:', payload)
    print('Valide o instalador num Windows limpo e depois repita com a rede desconectada.')


if __name__ == '__main__':
    # Execução direta: torna o pacote desktop importável pelo construtor.
    sys.path.insert(0, str(ROOT))
    main()
