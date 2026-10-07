<#
.SYNOPSIS
  Religa o AlterLife Studio: para só o estúdio (parar-estudio.ps1) e abre a 8742 pelo start.ps1 (que aplica migração
  pendente com backup automático) e depois a instância de agente na 8799.
.DESCRIPTION
  Feito para a mesma regra de permissão restrita do parar-estudio.ps1, para integrações com migração não esperarem
  uma pessoa.
    - 8742: start.ps1 -SemNavegador numa janela própria (minimizada); revisor humano como sempre.
    - 8799 (sem -SemAgente): mesmo banco e configuração, revisor "Claude Code — agente (delegação de Coletex)",
      tipo agente; logs em data\alterlife\logs\agente-8799*.log.
  Espera cada porta responder (/api/reviewer) e para com erro se não responder a tempo. -Simular só mostra o plano.
.EXAMPLE
  scripts\reiniciar-estudio.ps1
  scripts\reiniciar-estudio.ps1 -SemAgente
  scripts\reiniciar-estudio.ps1 -Simular
#>
[CmdletBinding()]
param(
    [switch]$SemAgente,
    [switch]$Simular,
    [int]$EsperaSegundos = 180
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Raiz = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Raiz 'backend\.venv\Scripts\python.exe'
$Logs = Join-Path $Raiz 'data\alterlife\logs'

function Wait-Porta([int]$Porta, [int]$Segundos) {
    $fim = (Get-Date).AddSeconds($Segundos)
    do {
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$Porta/api/reviewer" -TimeoutSec 5
            if ($r.StatusCode -eq 200) { return $true }
        } catch { }
        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $fim)
    return $false
}

$parar = Join-Path $PSScriptRoot 'parar-estudio.ps1'
if ($Simular) {
    & $parar -Simular
    Write-Output "Simulação: depois abriria a 8742 pelo start.ps1 -SemNavegador$(if (-not $SemAgente) { ' e a 8799 de agente' })."
    exit 0
}

& $parar
if ($LASTEXITCODE -ne 0) { Write-Output 'O estúdio não parou; nada foi religado.'; exit 1 }

$start = Join-Path $PSScriptRoot 'start.ps1'
Start-Process -FilePath 'powershell.exe' -WorkingDirectory $Raiz -WindowStyle Minimized `
    -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $start, '-SemNavegador')
if (-not (Wait-Porta 8742 $EsperaSegundos)) { Write-Output '8742 não respondeu a tempo (veja a janela do start.ps1).'; exit 1 }
Write-Output '8742 no ar (start.ps1).'

if (-not $SemAgente) {
    New-Item -ItemType Directory -Force -Path $Logs | Out-Null
    $env:PYTHONPATH = Join-Path $Raiz 'backend\src'
    $env:ALTERLIFE_REVIEWER = 'Claude Code — agente (delegação de Coletex)'
    $env:ALTERLIFE_REVIEWER_KIND = 'agent'
    $p = Start-Process -FilePath $Py -ArgumentList @('-m', 'alterlife', '--port', '8799') `
        -WorkingDirectory (Join-Path $Raiz 'backend') -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $Logs 'agente-8799.log') -RedirectStandardError (Join-Path $Logs 'agente-8799.err.log')
    if (-not (Wait-Porta 8799 60)) { Write-Output "8799 não respondeu a tempo (PID $($p.Id); veja $Logs)."; exit 1 }
    Write-Output "8799 no ar (agente, PID $($p.Id))."
}
exit 0
