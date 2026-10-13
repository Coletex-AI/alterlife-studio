<#
.SYNOPSIS
  Instala o motor local de voz (Chatterbox Multilingual + edge-tts) num ambiente isolado, dentro da pasta de dados.

.DESCRIPTION
  Cria <dados>\motores\voz\venv e instala chatterbox-tts 0.1.7 sem trocar o torch: o pacote fixa torch 2.6, que não
  roda na RTX 50xx (Blackwell); aqui fica torch/torchaudio 2.7.1 (cu128, ou CPU sem placa NVIDIA).
  -PythonBase reaproveita um Python que já tem torch 2.7.1 (só leitura, --system-site-packages); sem ele, o torch é
  baixado para dentro do venv. Os pesos (~3,2 GB, Hugging Face, download anônimo) ficam em <dados>\motores\voz\hf na
  primeira geração. Não toca no ELTON-VOICE nem no backend\.venv; não abre janela nem toca som.

.EXAMPLE
  scripts\vozes\instalar-motor-voz.ps1 -PastaDados D:\estudio\dados
.EXAMPLE
  scripts\vozes\instalar-motor-voz.ps1 -PastaDados data\copia -PythonBase C:\Users\eu\miniconda3\envs\wan2gp\python.exe
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$PastaDados,
    [string]$PythonBase = '',
    [switch]$SemGpu
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Motor = Join-Path (Resolve-Path $PastaDados) 'motores\voz'
$Venv = Join-Path $Motor 'venv'
$Py = Join-Path $Venv 'Scripts\python.exe'
New-Item -ItemType Directory -Force -Path $Motor | Out-Null
# Daqui em diante só programas externos, cada um conferido pelo $LASTEXITCODE. No PowerShell 5.1, 'Stop' transforma
# qualquer linha no stderr (aviso do pip, traceback da sondagem do torch numa máquina nova) em parada do script.
$ErrorActionPreference = 'Continue'

if (-not (Test-Path $Py)) {
    if ($PythonBase) {
        & $PythonBase -m venv --system-site-packages $Venv
    } else {
        & py -3.11 -m venv $Venv
    }
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível criar o ambiente do motor de voz.' }
}

# O torch do sistema (se houver) satisfaz a restrição; sem ele, instala no venv.
$Restricoes = Join-Path $Motor 'restricoes.txt'
Set-Content -Encoding ascii -Path $Restricoes -Value @('torch==2.7.1', 'torchaudio==2.7.1', 'numpy<2')
& $Py -c "import torch, torchaudio" 2>$null
if ($LASTEXITCODE -ne 0) {
    $Indice = if ($SemGpu) { 'https://download.pytorch.org/whl/cpu' } else { 'https://download.pytorch.org/whl/cu128' }
    & $Py -m pip install --disable-pip-version-check torch==2.7.1 torchaudio==2.7.1 --index-url $Indice
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar o torch.' }
}

& $Py -m pip install --disable-pip-version-check --no-deps chatterbox-tts==0.1.7
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar o chatterbox-tts.' }
# Dependências do chatterbox-tts 0.1.7, menos torch (restrito acima) e gradio (só a demonstração web dele).
& $Py -m pip install --disable-pip-version-check -c $Restricoes 'numpy<2' librosa==0.11.0 s3tokenizer `
    transformers==5.2.0 diffusers==0.29.0 'resemble-perth>=1.0.0' conformer==0.3.2 safetensors==0.5.3 `
    spacy-pkuseg pykakasi==2.3.0 pyloudnorm omegaconf edge-tts==7.2.8
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências do motor de voz.' }

& $Py -c "import torch, chatterbox, edge_tts; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())"
if ($LASTEXITCODE -ne 0) { throw 'O motor de voz foi instalado, mas não abre (torch, chatterbox ou edge_tts).' }
Write-Host "Motor de voz instalado em $Venv. Ligue pela página Vozes do Estúdio."
