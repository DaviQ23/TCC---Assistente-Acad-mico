# Executa somente testes locais da validacao de download; nao instala programas.
$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot 'preparar.ps1'
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($scriptPath, [ref]$tokens, [ref]$errors)
if ($errors.Count -gt 0) { throw ($errors | Out-String) }
$definition = $ast.Find({ param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Assert-ExecutableDownload'
}, $true)
if ($null -eq $definition) { throw 'Funcao de validacao nao encontrada.' }
. ([scriptblock]::Create($definition.Extent.Text))
$directory = Join-Path ([System.IO.Path]::GetTempPath()) ('academic-download-test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $directory | Out-Null
try {
    $path = Join-Path $directory 'fixture.bin'
    $valid = [byte[]]::new(128)
    $valid[0] = 0x4D; $valid[1] = 0x5A
    [Array]::Copy([BitConverter]::GetBytes([uint32]64),0,$valid,60,4)
    $valid[64] = 0x50; $valid[65] = 0x45
    [IO.File]::WriteAllBytes($path,$valid)
    $hash = (Get-FileHash $path -Algorithm SHA256).Hash
    Assert-ExecutableDownload -FilePath $path -ExpectedHash $hash
    $rejected = $false
    try { Assert-ExecutableDownload -FilePath $path -ExpectedHash ('0' * 64) } catch { $rejected = $true }
    if (-not $rejected) { throw 'Arquivo com hash incorreto foi aceito.' }
    [IO.File]::WriteAllText($path,'<!DOCTYPE html><html>Pagina de download</html>')
    $hash = (Get-FileHash $path -Algorithm SHA256).Hash
    $rejected = $false
    try { Assert-ExecutableDownload -FilePath $path -ExpectedHash $hash } catch { $rejected = $true }
    if (-not $rejected) { throw 'HTML foi aceito como executavel.' }
    $valid[64] = 0
    [IO.File]::WriteAllBytes($path,$valid)
    $hash = (Get-FileHash $path -Algorithm SHA256).Hash
    $rejected = $false
    try { Assert-ExecutableDownload -FilePath $path -ExpectedHash $hash } catch { $rejected = $true }
    if (-not $rejected) { throw 'Cabecalho PE invalido foi aceito.' }
    Write-Host 'Validacao local aprovada: estrutura PE, SHA-256 e rejeicao de HTML.'
} finally {
    Remove-Item -LiteralPath $directory -Recurse -Force
}
