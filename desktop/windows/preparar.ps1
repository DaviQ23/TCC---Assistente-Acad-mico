param([switch]$SemModelos)

function Assert-ExecutableDownload {
    param([Parameter(Mandatory=$true)][string]$FilePath,
          [Parameter(Mandatory=$true)][string]$ExpectedHash)
    $stream = [System.IO.File]::OpenRead($FilePath)
    $reader = $null
    try {
        $reader = [System.IO.BinaryReader]::new($stream)
        if ($stream.Length -lt 64 -or $reader.ReadUInt16() -ne 0x5A4D) {
            throw 'O download nao e um executavel Windows. Pode ser uma pagina HTML ou resposta da rede. Nada foi executado.'
        }
        $stream.Position = 0x3C
        $offset = [long]$reader.ReadUInt32()
        if ($offset -lt 64 -or $offset -gt ($stream.Length - 4)) {
            throw 'Cabecalho do executavel incompleto ou invalido. Nada foi executado.'
        }
        $stream.Position = $offset
        if ($reader.ReadUInt32() -ne 0x00004550) {
            throw 'Assinatura PE do executavel invalida. Nada foi executado.'
        }
    } finally {
        if ($null -ne $reader) { $reader.Dispose() } else { $stream.Dispose() }
    }
    $actualHash = (Get-FileHash -LiteralPath $FilePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $ExpectedHash.ToLowerInvariant()) {
        throw "SHA-256 do Inno Setup diferente do publicado. Esperado: $ExpectedHash. Obtido: $actualHash. Nada foi executado."
    }
}

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Este pacote requer Windows de 64 bits.' }
$project = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$tools = Join-Path $env:LOCALAPPDATA 'AssistenteAcademicoBuild'
New-Item -ItemType Directory -Force -Path $tools | Out-Null
$pythonDir = Join-Path $tools 'python'
$pythonExe = Join-Path $pythonDir 'python.exe'
if (-not (Test-Path $pythonExe)) {
    Write-Host 'Baixando Python privado para construir o aplicativo...'
    $archive = Join-Path $tools 'python-3.13.16-embed-amd64.zip'
    Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/3.13.16/python-3.13.16-embed-amd64.zip' -OutFile $archive
    $expected = '97dae5274cc54867065e8d5a3226e48c35017ed332a0fdb0e27d5b5821961297'
    if ((Get-FileHash $archive -Algorithm SHA256).Hash.ToLower() -ne $expected) { throw 'Checksum do Python incorreto.' }
    Expand-Archive -Path $archive -DestinationPath $pythonDir -Force
    Set-Content -Encoding ASCII -Path (Join-Path $pythonDir 'python313._pth') -Value @('python313.zip','.','Lib/site-packages','import site')
}
# pip é ferramenta de construção; não será exigido no computador dos alunos.
$packages = Join-Path $pythonDir 'Lib\site-packages'
if (-not (Test-Path (Join-Path $packages 'pip'))) {
    Write-Host 'Preparando ferramenta de dependencias...'
    $metadata = Invoke-RestMethod 'https://pypi.org/pypi/pip/json'
    $wheel = $metadata.urls | Where-Object { $_.filename -like '*py3-none-any.whl' } | Select-Object -First 1
    if (-not $wheel) { throw 'Pacote pip nao encontrado no repositorio oficial.' }
    $archive = Join-Path $tools 'pip.zip'
    Invoke-WebRequest -UseBasicParsing $wheel.url -OutFile $archive
    if ((Get-FileHash $archive -Algorithm SHA256).Hash.ToLower() -ne $wheel.digests.sha256) { throw 'Checksum do pip incorreto.' }
    New-Item -ItemType Directory -Force -Path $packages | Out-Null
    Expand-Archive -Path $archive -DestinationPath $packages -Force
}
$innoDir = Join-Path $tools 'inno'
$compiler = Join-Path $innoDir 'ISCC.exe'
if (-not (Test-Path $compiler)) {
    Write-Host 'Preparando Inno Setup 6.7.3 do repositorio oficial...'
    # Link da pagina oficial https://jrsoftware.org/isdl.php .
    # SHA-256 publicado na release is-6_7_3; fixo para reproduzir a preparacao.
    $installer = Join-Path $tools 'innosetup-6.7.3.exe'
    $innoHash = '9c73c3bae7ed48d44112a0f48e66742c00090bdb5bef71d9d3c056c66e97b732'
    $innoUrl = 'https://github.com/jrsoftware/issrc/releases/download/is-6_7_3/innosetup-6.7.3.exe'
    $reuse = $false
    if (Test-Path -LiteralPath $installer) {
        try {
            Assert-ExecutableDownload -FilePath $installer -ExpectedHash $innoHash
            $reuse = $true
            Write-Host 'Instalador oficial ja baixado e conferido.'
        } catch {
            Write-Host 'Download anterior incompleto ou incorreto. Baixando novamente...'
        }
    }
    if (-not $reuse) {
        $partial = "$installer.partial"
        try {
            Invoke-WebRequest -UseBasicParsing -Uri $innoUrl -OutFile $partial -TimeoutSec 180
            Assert-ExecutableDownload -FilePath $partial -ExpectedHash $innoHash
            Move-Item -LiteralPath $partial -Destination $installer -Force
        } finally {
            if (Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial -Force }
        }
    }
    $signature = Get-AuthenticodeSignature -FilePath $installer
    # Fornecedor oficial atual: https://jrsoftware.org/isdl-verify.php
    # A validacao do Windows continua obrigatoria; nao aceitar arquivo sem assinatura.
    if ($signature.Status -ne 'Valid') {
        $details = [string]$signature.StatusMessage
        throw "O Windows nao validou a assinatura do Inno Setup. Estado: $($signature.Status). Detalhe: $details. O arquivo passou pela verificacao PE e SHA-256 oficial. Confira os certificados, a data/hora e a conexao do Windows. Arquivo: $installer"
    }
    $subject = [string]$signature.SignerCertificate.Subject
    $expectedPublisher = '(^|,\s*)(CN|O)="?Pyrsys B\.V\."?(,|$)'
    if ($subject -notmatch $expectedPublisher) {
        throw "Fornecedor do Inno Setup diferente do esperado (Pyrsys B.V.). Certificado encontrado: $subject. Arquivo: $installer"
    }
    Write-Host 'Assinatura do Inno Setup validada: Pyrsys B.V.'
    $arguments = @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/CURRENTUSER',"/DIR=`"$innoDir`"")
    $process = Start-Process -FilePath $installer -ArgumentList $arguments -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw "Falha ao instalar Inno Setup: $($process.ExitCode)" }
}
Set-Location $project
$argsBuild = @('desktop\windows\build.py','--iscc',$compiler)
if (-not $SemModelos) { $argsBuild += '--offline' }
& $pythonExe @argsBuild
if ($LASTEXITCODE -ne 0) { throw 'Construcao interrompida. Consulte a mensagem anterior.' }
Write-Host 'Instalador gerado em dist\windows. Copie o EXE junto com todos os arquivos BIN.'
