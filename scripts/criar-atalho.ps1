<#
.SYNOPSIS
  Cria o atalho "Dramatika Studio" na Área de Trabalho: roda o ligar-tudo.ps1 desta cópia e abre o navegador.
  Com -Inicializacao, cria o item de inicialização do Windows (liga tudo ao entrar na conta, sem abrir o navegador).

.DESCRIPTION
  O atalho aponta para esta cópia do repositório (crie-o a partir da cópia que você usa). Refazer substitui o
  atalho anterior com o mesmo nome. O item de inicialização roda quando você entra na conta do Windows (não antes do
  login); a janela fica minimizada e, se algo ficar parado, espera um Enter para você ler o motivo.
  Para tirar: apague o atalho (Área de Trabalho) ou o item em shell:startup.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\criar-atalho.ps1
.EXAMPLE
  scripts\criar-atalho.ps1 -Inicializacao
.EXAMPLE
  scripts\criar-atalho.ps1 -Pasta C:\temp\ensaio
#>
[CmdletBinding()]
param(
    [switch]$Inicializacao,
    [string]$Pasta = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Raiz = Split-Path -Parent $PSScriptRoot
$Ligar = Join-Path $PSScriptRoot 'ligar-tudo.ps1'
if (-not $Pasta) { $Pasta = [Environment]::GetFolderPath($(if ($Inicializacao) { 'Startup' } else { 'Desktop' })) }
$Nome = if ($Inicializacao) { 'Dramatika Studio (ligar ao entrar).lnk' } else { 'Dramatika Studio.lnk' }
$Extra = if ($Inicializacao) { '-PausarSeFalhar' } else { '-AbrirNavegador -PausarSeFalhar' }

New-Item -ItemType Directory -Force -Path $Pasta | Out-Null
$Caminho = Join-Path $Pasta $Nome
$shell = New-Object -ComObject WScript.Shell
$atalho = $shell.CreateShortcut($Caminho)
$atalho.TargetPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$atalho.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$Ligar`" $Extra"
$atalho.WorkingDirectory = $Raiz
$atalho.WindowStyle = $(if ($Inicializacao) { 7 } else { 1 })  # 7 = minimizada; 1 = normal
$atalho.Description = 'Liga o Dramatika Studio (estúdio, instância do agente e atendente) só no que estiver parado'
$atalho.Save()
Write-Output "Atalho criado: $Caminho"
