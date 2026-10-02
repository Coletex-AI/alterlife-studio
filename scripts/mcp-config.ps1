<#
.SYNOPSIS
  Mostra como conectar um agente (Claude Code, Codex, Claude Desktop) ao servidor MCP local do AlterLife Studio.

.DESCRIPTION
  Não altera nada: só imprime os comandos e trechos de configuração com os caminhos desta pasta.
  Pré-requisito: ter aberto o estúdio uma vez com scripts\start.ps1 (cria backend\.venv e prepara o banco).
  O servidor MCP roda pelo stdio (o próprio cliente o inicia); não precisa de porta nem de credencial.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\mcp-config.ps1
.EXAMPLE
  scripts\mcp-config.ps1 -PastaDados D:\estudio\dados
#>
[CmdletBinding()]
param(
    [string]$PastaDados = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Raiz = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Raiz 'backend'
$Src = Join-Path $Backend 'src'
$EhWindows = ($env:OS -eq 'Windows_NT')
$Python = if ($EhWindows) { Join-Path $Backend '.venv\Scripts\python.exe' } else { Join-Path $Backend '.venv/bin/python' }

if (-not (Test-Path $Python)) {
    Write-Host "Ambiente Python não encontrado em $Python." -ForegroundColor Yellow
    Write-Host 'Rode antes: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1 -SomentePreparar'
    exit 1
}

$argsMcp = @('-m', 'alterlife.mcp')
if ($PastaDados) { $argsMcp += @('--data-dir', $PastaDados) }

function Json([object]$Valor) { return ($Valor | ConvertTo-Json -Compress) }

Write-Host ''
Write-Host '== Teste rápido (deve mostrar a versão e sair) ==' -ForegroundColor Cyan
Write-Host "`$env:PYTHONPATH = '$Src'; & '$Python' -m alterlife.mcp --version"

Write-Host ''
Write-Host '== Claude Code (terminal) ==' -ForegroundColor Cyan
$extra = if ($PastaDados) { " --data-dir `"$PastaDados`"" } else { '' }
Write-Host "claude mcp add alterlife-studio -e PYTHONPATH=`"$Src`" -e PYTHONUTF8=1 -- `"$Python`" -m alterlife.mcp$extra"
Write-Host 'Depois: claude mcp list   (deve mostrar alterlife-studio ... Connected)'

Write-Host ''
Write-Host '== Codex CLI (~/.codex/config.toml) — NÃO TESTADO nesta entrega ==' -ForegroundColor Cyan
Write-Host '[mcp_servers.alterlife-studio]'
Write-Host ("command = " + (Json $Python))
Write-Host ("args = " + (Json $argsMcp))
Write-Host ("env = { PYTHONPATH = " + (Json $Src) + ', PYTHONUTF8 = "1" }')

Write-Host ''
Write-Host '== Claude Desktop (claude_desktop_config.json, chave mcpServers) — NÃO TESTADO nesta entrega ==' -ForegroundColor Cyan
$desktop = [ordered]@{
    'alterlife-studio' = [ordered]@{
        command = $Python
        args = $argsMcp
        env = [ordered]@{ PYTHONPATH = $Src; PYTHONUTF8 = '1' }
    }
}
Write-Host ($desktop | ConvertTo-Json -Depth 5)
Write-Host ''
Write-Host 'O agente lê e propõe; aprovar continua só na interface do estúdio.'
