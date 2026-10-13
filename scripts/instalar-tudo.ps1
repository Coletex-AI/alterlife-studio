<#
.SYNOPSIS
  Instalação completa do Dramatika Studio num Windows novo: programas, ferramentas (TVideo e vTower), modelo de
  transcrição, motor de voz e o próprio estúdio. Rodar de novo só completa o que falta.

.DESCRIPTION
  1. Programas (pelo winget, só os que faltam): Git, Python 3.13 (estúdio, TVideo e vTower), Python 3.11 (motor de
     voz), Node.js LTS e FFmpeg (build Gyan, com libx264, aac, libvpx-vp9 e libopus).
  2. Ferramentas que vêm no clone, em ferramentas\: cria o .venv de cada uma com as versões travadas
     (requisitos-travados.txt, as mesmas da instalação de referência) e instala a própria ferramenta.
  3. Modelo Whisper "base" (~142 MB, Hugging Face, download anônimo) no cache do usuário: o estúdio só usa modelo
     que já está no computador.
  3b. Galeria de referência (Fenaky, ~1,1 GB) pelo scripts\baixar-referencias.ps1 (Release "galeria-fenaky").
     -ComInfluencersFenaky baixa também os 100 influencers do Fenaky (ou: baixar-galeria-e-influencers.bat).
  4. Motor de voz local (Chatterbox + vozes do Edge) em <dados>\motores\voz; com placa NVIDIA, torch com CUDA.
     Os pesos do Chatterbox (~3,2 GB) baixam na primeira geração de voz.
  5. Estúdio: scripts\start.ps1 -SomentePreparar (dependências travadas do backend e a interface compilada).
  6. Extensão: mostra a pasta e abre a página de extensões do navegador (carregar a extensão é um clique seu).
  Nada pessoal é criado ou copiado: banco, projetos e configuração começam vazios. Nenhuma API paga é usada.

.EXAMPLE
  instalar-tudo.bat            (dois cliques, na raiz do clone)
.EXAMPLE
  scripts\instalar-tudo.ps1 -SemVozLocal -SemExtensao
#>
[CmdletBinding()]
param(
    [switch]$SemVozLocal,
    [switch]$SemModelo,
    [switch]$SemExtensao,
    [switch]$SemWinget,
    [switch]$SemGaleria,
    [switch]$ComInfluencersFenaky
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Raiz = Split-Path -Parent $PSScriptRoot
$Ferramentas = Join-Path $Raiz 'ferramentas'
$Dados = Join-Path $Raiz 'data\alterlife'

function Etapa([string]$Texto) { Write-Host ''; Write-Host "==> $Texto" -ForegroundColor Cyan }
function Parar([string]$Texto) {
    Write-Host ''
    Write-Host $Texto -ForegroundColor Red
    throw 'Instalação interrompida.'
}

function Atualizar-Path {
    # O winget grava o PATH no registro; esta janela só o vê relendo.
    $maquina = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $usuario = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = ($maquina, $usuario | Where-Object { $_ }) -join ';'
}

function Tem-Winget { return [bool](Get-Command winget -ErrorAction SilentlyContinue) }

function Garantir([string]$Nome, [scriptblock]$Teste, [string]$IdWinget, [string]$ComoInstalar) {
    if (& $Teste) { Write-Host "    ${Nome}: ok"; return }
    if ($SemWinget -or -not (Tem-Winget)) {
        Parar "$Nome não encontrado. $ComoInstalar Depois rode este instalador de novo."
    }
    Write-Host "    ${Nome}: instalando pelo winget ($IdWinget)..."
    & winget install --id $IdWinget --exact --silent --accept-source-agreements --accept-package-agreements
    Atualizar-Path
    if (-not (& $Teste)) {
        Parar ("$Nome ainda não aparece depois do winget. Feche esta janela, abra outra e rode o instalador de " +
            "novo (o Windows às vezes só atualiza o PATH numa janela nova). Se continuar: $ComoInstalar")
    }
    Write-Host "    ${Nome}: ok"
}

function Python-Ok([string]$Versao) {
    $ErrorActionPreference = 'Continue'  # sondagem: a falha (versão ausente) vem pelo stderr e é a resposta
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) { return $false }
    & py "-$Versao" -c 'import sys' 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

function Node-Ok {
    $ErrorActionPreference = 'Continue'
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) { return $false }
    $texto = (& node --version 2>$null) -replace '^v', ''
    try { return ([version]$texto -ge [version]'22.13') } catch { return $false }
}

function FFmpeg-Ok {
    $ErrorActionPreference = 'Continue'
    if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { return $false }
    if (-not (Get-Command ffprobe -ErrorAction SilentlyContinue)) { return $false }
    $codificadores = (& ffmpeg -hide_banner -encoders 2>$null) -join "`n"
    foreach ($c in @('libx264', 'aac', 'libvpx-vp9', 'libopus')) {
        if ($codificadores -notmatch "\b$([regex]::Escape($c))\b") { return $false }
    }
    return $true
}

function Executar([string]$Programa, [string[]]$Argumentos, [string]$Descricao) {
    $ErrorActionPreference = 'Continue'  # avisos no stderr (pip) não são falha; o código de saída decide
    & $Programa @Argumentos
    if ($LASTEXITCODE -ne 0) { Parar "Falhou: $Descricao (código $LASTEXITCODE). Leia as mensagens acima." }
}

# ------------------------------------------------------------------ 1. programas
Etapa 'Programas necessários'
Garantir 'Git' { [bool](Get-Command git -ErrorAction SilentlyContinue) } 'Git.Git' 'Instale pelo git-scm.com.'
Garantir 'Python 3.13' { Python-Ok '3.13' } 'Python.Python.3.13' `
    'Instale o Python 3.13 pelo python.org (marque "Add python.exe to PATH" e o "py launcher").'
if (-not $SemVozLocal) {
    Garantir 'Python 3.11 (motor de voz)' { Python-Ok '3.11' } 'Python.Python.3.11' `
        'Instale o Python 3.11 pelo python.org, ou rode com -SemVozLocal para pular o motor de voz.'
}
Garantir 'Node.js 22.13 ou mais novo' { Node-Ok } 'OpenJS.NodeJS.LTS' 'Instale o Node.js LTS pelo nodejs.org.'
Garantir 'FFmpeg com libx264/aac/libvpx-vp9/libopus' { FFmpeg-Ok } 'Gyan.FFmpeg' `
    'Instale um FFmpeg completo (por exemplo o build "full" do gyan.dev) e ponha a pasta bin no PATH.'

# ------------------------------------------------------------------ 2. ferramentas
foreach ($nome in @('tvideo', 'vtower')) {
    $pasta = Join-Path $Ferramentas $nome
    Etapa "Ferramenta $nome"
    if (-not (Test-Path -LiteralPath (Join-Path $pasta 'pyproject.toml'))) { Parar "Pasta da ferramenta ausente: $pasta" }
    $venv = Join-Path $pasta '.venv'
    $py = Join-Path $venv 'Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $py)) {
        Write-Host "    Criando o ambiente em $venv (Python 3.13)"
        Executar 'py' @('-3.13', '-m', 'venv', $venv) "criar o ambiente de $nome"
    }
    $travado = Join-Path $pasta 'requisitos-travados.txt'
    $marca = Join-Path $venv '.dramatika-requisitos.sha256'
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $travado).Hash
    if (-not (Test-Path -LiteralPath $marca) -or (Get-Content -LiteralPath $marca -Raw).Trim() -ne $hash) {
        Write-Host '    Instalando as versões travadas (pode levar alguns minutos na primeira vez)...'
        Executar $py @('-m', 'pip', 'install', '--disable-pip-version-check', '-r', $travado) "dependências de $nome"
        Executar $py @('-m', 'pip', 'install', '--disable-pip-version-check', '--no-deps', '-e', $pasta) "instalar $nome"
        Set-Content -LiteralPath $marca -Value $hash -Encoding ascii
    } else {
        Write-Host '    Já instalada nestas versões.'
    }
}

# ------------------------------------------------------------------ 3. modelo de transcrição
if (-not $SemModelo) {
    Etapa 'Modelo de transcrição Whisper "base"'
    $pyTvideo = Join-Path $Ferramentas 'tvideo\.venv\Scripts\python.exe'
    Executar $pyTvideo @('-c', "from faster_whisper import WhisperModel; WhisperModel('base', device='cpu', compute_type='int8'); print('    modelo base pronto')") 'baixar o modelo base'
}

# ------------------------------------------------------------------ 3b. galeria de referência
if (-not $SemGaleria) {
    Etapa 'Galeria de referência (Fenaky)'
    $argumentos = @{}
    if ($ComInfluencersFenaky) { $argumentos.ComInfluencers = $true }
    & (Join-Path $PSScriptRoot 'baixar-referencias.ps1') @argumentos
    $ErrorActionPreference = 'Stop'
}

# ------------------------------------------------------------------ 4. motor de voz
if (-not $SemVozLocal) {
    Etapa 'Motor de voz local (Chatterbox + vozes do Edge)'
    New-Item -ItemType Directory -Force -Path $Dados | Out-Null
    $motorPy = Join-Path $Dados 'motores\voz\venv\Scripts\python.exe'
    $pronto = $false
    if (Test-Path -LiteralPath $motorPy) {
        $ErrorActionPreference = 'Continue'
        & $motorPy -c 'import torch, chatterbox, edge_tts' 2>$null
        $pronto = ($LASTEXITCODE -eq 0)
        $ErrorActionPreference = 'Stop'
    }
    if ($pronto) {
        Write-Host '    Já instalado.'
    } else {
        $gpu = [bool](Get-Command nvidia-smi -ErrorAction SilentlyContinue)
        Write-Host ("    " + $(if ($gpu) { 'Placa NVIDIA encontrada: torch com CUDA.' } else { 'Sem placa NVIDIA: torch para processador (mais lento).' }))
        $argumentos = @{ PastaDados = $Dados }
        if (-not $gpu) { $argumentos.SemGpu = $true }
        & (Join-Path $PSScriptRoot 'vozes\instalar-motor-voz.ps1') @argumentos
        $ErrorActionPreference = 'Stop'
    }
}

# ------------------------------------------------------------------ 5. estúdio
Etapa 'Estúdio (backend e interface)'
& (Join-Path $PSScriptRoot 'start.ps1') -SomentePreparar

# ------------------------------------------------------------------ 6. extensão
if (-not $SemExtensao) {
    Etapa 'Extensão do navegador'
    & (Join-Path $PSScriptRoot 'extensao-flow.ps1')
}

Write-Host ''
Write-Host 'Instalação completa.' -ForegroundColor Green
Write-Host '  Abrir o estúdio: dois cliques em scripts\iniciar.cmd (ou scripts\start.ps1).'
Write-Host '  Conferir: Ajustes > Ferramentas locais > "Verificar as ferramentas" (TVideo, vTower e FFmpeg).'
Write-Host '  Extensão: siga extensao\LEIA-ME.md (carregar a pasta e vincular pelo código de 4 letras).'
