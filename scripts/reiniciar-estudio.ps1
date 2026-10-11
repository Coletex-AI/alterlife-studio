<#
.SYNOPSIS
  Religa o AlterLife Studio: para só o estúdio (parar-estudio.ps1) e liga tudo de novo pelo ligar-tudo.ps1 (8742
  pelo start.ps1, que aplica migração pendente com backup automático; depois a instância do agente na 8799 e o
  atendente, se estiver parado).
.DESCRIPTION
  Feito para a mesma regra de permissão restrita do parar-estudio.ps1, para integrações com migração não esperarem
  uma pessoa. O ambiente de cada instância e as esperas são os do ligar-tudo.ps1. -Simular só mostra o plano.
.EXAMPLE
  scripts\reiniciar-estudio.ps1
  scripts\reiniciar-estudio.ps1 -SemAgente
  scripts\reiniciar-estudio.ps1 -Simular
#>
[CmdletBinding()]
param(
    [switch]$SemAgente,
    [switch]$Simular,
    [int]$EsperaSegundos = 300
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$parar = Join-Path $PSScriptRoot 'parar-estudio.ps1'
if ($Simular) {
    & $parar -Simular
    Write-Output "Simulação: depois rodaria o ligar-tudo.ps1$(if ($SemAgente) { ' -SemAgente' })."
    exit 0
}

& $parar
if ($LASTEXITCODE -ne 0) { Write-Output 'O estúdio não parou; nada foi religado.'; exit 1 }

& (Join-Path $PSScriptRoot 'ligar-tudo.ps1') -SemAgente:$SemAgente -EsperaSegundos $EsperaSegundos
exit $LASTEXITCODE
