<#
.SYNOPSIS
  Liga o atendente de pedidos ao agente junto da instância do agente (8799): o “Preencher automaticamente” da ficha
  de influencer passa a ser atendido sozinho, sempre em rascunho (Coletex aprova na tela).

.DESCRIPTION
  Usa a mesma pasta de dados do estúdio (ALTERLIFE_DATA_DIR / alterlife.toml do ambiente que chama este script).
  Se já houver um atendente desta pasta de dados, ele é trocado pelo novo (código atualizado). Um só por vez: a trava
  fica em <dados>\logs\atendente.lock e o registro em <dados>\logs\atendente.log.
  Modelo padrão: pool gratuito do Gemini pelo OMP. Alternativa: -Modelo anthropic/claude-opus-5-5.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\ligar-atendente.ps1
.EXAMPLE
  scripts\ligar-atendente.ps1 -Porta 8796 -Python C:\outro\backend\.venv\Scripts\python.exe
#>
[CmdletBinding()]
param(
    [int]$Porta = 8799,
    [string]$Modelo = '',
    [string]$Python = ''
)

$ErrorActionPreference = 'Stop'
$Raiz = Split-Path -Parent $PSScriptRoot
if (-not $Python) { $Python = Join-Path $Raiz 'backend\.venv\Scripts\python.exe' }
$Script = Join-Path $PSScriptRoot 'atendente\atendente.py'
$env:PYTHONPATH = Join-Path $Raiz 'backend\src'
$env:PYTHONUTF8 = '1'

$Dados = (& $Python -c 'from alterlife.config import load_settings; print(load_settings().data_dir)').Trim()
$PidArquivo = Join-Path $Dados 'logs\atendente.pid'
if (Test-Path $PidArquivo) {
    $antigo = (Get-Content $PidArquivo -Raw).Trim()
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$antigo" -ErrorAction SilentlyContinue
    if ($proc -and $proc.CommandLine -like '*atendente.py*') {
        Stop-Process -Id $antigo -Force
        Wait-Process -Id $antigo -Timeout 10 -ErrorAction SilentlyContinue
        Write-Output "Atendente anterior (PID $antigo) desligado."
    }
}

$argumentos = @("`"$Script`"", '--url', "http://127.0.0.1:$Porta")
if ($Modelo) { $argumentos += @('--modelo', $Modelo) }
$p = Start-Process -FilePath $Python -ArgumentList $argumentos -WorkingDirectory $Raiz -WindowStyle Hidden -PassThru
Write-Output "Atendente PID $($p.Id) para a porta $Porta; registro em $(Join-Path $Dados 'logs\atendente.log')"
