<#
.SYNOPSIS
  Baixa a galeria de referência (126 vídeos-base do Fenaky com as receitas) e, se pedido, os 100 influencers do
  Fenaky, do Release "galeria-fenaky" do repositório privado no GitHub.

.DESCRIPTION
  Usa o login do GitHub que o Git já usa (o mesmo com que o projeto foi baixado); não pede nem mostra token.
  Confere o SHA-256 publicado no GitHub e extrai, fora do Git:
    referencias\fenaky              galeria de referência (~1,1 GB) — o estúdio a encontra sozinho
    referencias\influencers-fenaky  os 100 influencers do Fenaky (~245 MB) — material de consulta
  O que já estiver baixado não é baixado de novo. Quem já tem a galeria ao lado do repositório
  (..\producao\referencias-fenaky) continua com ela.

.EXAMPLE
  baixar-galeria-e-influencers.bat      (dois cliques, na raiz: os dois)
.EXAMPLE
  scripts\baixar-referencias.ps1 -ComInfluencers
#>
[CmdletBinding()]
param(
    [switch]$ComInfluencers,
    [switch]$SemGaleria
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Raiz = Split-Path -Parent $PSScriptRoot

function Parar([string]$Texto) {
    Write-Host ''
    Write-Host $Texto -ForegroundColor Red
    throw 'Download interrompido.'
}

function Baixar-DoRelease([string]$Tag, [string]$Arquivo, [string]$Destino) {
    # Login: o mesmo do Git (Git Credential Manager). O token só vai num arquivo de cabeçalho temporário, apagado no fim.
    $ErrorActionPreference = 'Continue'
    $origem = (& git -C $Raiz remote get-url origin 2>$null)
    $repo = if ($origem -match 'github\.com[/:]([^/]+/[^/.]+)') { $Matches[1] } else { 'Coletex-AI/alterlife-studio' }
    $credencial = ("protocol=https`nhost=github.com`n`n" | & git credential fill 2>$null)
    $token = ($credencial | Where-Object { $_ -like 'password=*' } | Select-Object -First 1) -replace '^password=', ''
    if (-not $token) { Parar "Sem login do GitHub no Git. Baixe $Arquivo em https://github.com/$repo/releases/tag/$Tag e extraia em $Destino." }
    $cabecalho = [IO.Path]::GetTempFileName()
    $zip = Join-Path ([IO.Path]::GetTempPath()) $Arquivo
    try {
        Set-Content -LiteralPath $cabecalho -Encoding ascii -Value "Authorization: Bearer $token"
        $info = (& curl.exe -sSf -H "@$cabecalho" -H 'Accept: application/vnd.github+json' "https://api.github.com/repos/$repo/releases/tags/$Tag") -join "`n"
        if ($LASTEXITCODE -ne 0) { Parar "Não consegui ler o Release $Tag de $repo (acesso ao repositório?)." }
        $asset = ($info | ConvertFrom-Json).assets | Where-Object { $_.name -eq $Arquivo } | Select-Object -First 1
        if (-not $asset) { Parar "O Release $Tag não tem o arquivo $Arquivo." }
        Write-Host ("    Baixando $Arquivo ({0:N0} MB)..." -f ($asset.size / 1MB))
        & curl.exe -fL --retry 3 -H "@$cabecalho" -H 'Accept: application/octet-stream' -o $zip $asset.url
        if ($LASTEXITCODE -ne 0) { Parar "Falhou o download de $Arquivo (código $LASTEXITCODE)." }
        $esperado = ''
        if ($asset.PSObject.Properties['digest'] -and $asset.digest) { $esperado = ($asset.digest -replace '^sha256:', '').ToUpper() }
        if ($esperado -and (Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash -ne $esperado) {
            Parar "$Arquivo chegou diferente do publicado (SHA-256). Rode o instalador de novo."
        }
        Write-Host "    Extraindo em $Destino..."
        $parcial = "$Destino.parcial"
        if (Test-Path -LiteralPath $parcial) { Remove-Item -LiteralPath $parcial -Recurse -Force }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($zip, $parcial)
        if (Test-Path -LiteralPath $Destino) { Remove-Item -LiteralPath $Destino -Recurse -Force }
        Move-Item -LiteralPath $parcial -Destination $Destino
    } finally {
        Remove-Item -LiteralPath $cabecalho -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
    }
}

if (-not $SemGaleria) {
    $aoLado = Join-Path (Split-Path -Parent $Raiz) 'producao\referencias-fenaky'
    $galeria = Join-Path $Raiz 'referencias\fenaky'
    if (Test-Path -LiteralPath (Join-Path $aoLado 'recipes.json')) {
        Write-Host "    Galeria de referência: já existe ao lado do repositório ($aoLado)."
    } elseif (Test-Path -LiteralPath (Join-Path $galeria 'recipes.json')) {
        Write-Host "    Galeria de referência: já baixada ($galeria)."
    } else {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $galeria) | Out-Null
        Baixar-DoRelease 'galeria-fenaky' 'galeria-fenaky.zip' $galeria
        Write-Host "    Galeria de referência pronta em $galeria."
    }
    Write-Host '    No estúdio: Influencers > galeria de vídeos de movimento > "Importar conjunto Fenaky".'
}
if ($ComInfluencers) {
    $influencers = Join-Path $Raiz 'referencias\influencers-fenaky'
    if (Test-Path -LiteralPath (Join-Path $influencers 'free-influencers.json')) {
        Write-Host "    Influencers do Fenaky: já baixados ($influencers)."
    } else {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $influencers) | Out-Null
        Baixar-DoRelease 'galeria-fenaky' 'influencers-fenaky.zip' $influencers
        Write-Host "    Os 100 influencers do Fenaky estão em $influencers (abra a pasta; cada um tem retrato, folha e metadados)."
    }
}
