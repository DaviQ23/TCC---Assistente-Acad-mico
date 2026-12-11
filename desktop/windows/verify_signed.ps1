param([Parameter(Mandatory=$true)][string]$Path,[Parameter(Mandatory=$true)][string]$Publisher)
$ErrorActionPreference = 'Stop'
$signature = Get-AuthenticodeSignature -FilePath $Path
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch $Publisher) {
    throw 'Assinatura digital do fornecedor nao reconhecida.'
}
