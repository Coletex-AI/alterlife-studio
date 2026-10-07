<#
.SYNOPSIS
  Para SÓ o AlterLife Studio: os processos "python -m alterlife" que escutam nas portas do estúdio (8742 e 8799).
.DESCRIPTION
  Feito para uma regra de permissão restrita a este script (integrações com migração precisam parar e religar o
  estúdio). Para cada porta:
    - acha o processo que escuta nela;
    - confere que é python com a linha de comando "-m alterlife" (o servidor do estúdio); qualquer outro processo é
      ignorado e reportado, nunca parado;
    - para o servidor e o lançador pai do venv quando ele também é "python -m alterlife" (o venv do Windows abre o
      servidor como filho). Nada além disso: nem o start.ps1, nem outros pythons, nem o navegador.
  Antes de parar, mostra o que vai parar; com -Simular só mostra. No fim confere que as portas ficaram livres.
  Não mexe no banco nem em arquivos. Código de saída: 0 portas livres; 1 algo continuou escutando.
.EXAMPLE
  scripts\parar-estudio.ps1 -Simular
  scripts\parar-estudio.ps1
  scripts\parar-estudio.ps1 -Portas 8742
#>
[CmdletBinding()]
param(
    [int[]]$Portas = @(8742, 8799),
    [switch]$Simular
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

function Get-Processo([int]$Id) {
    Get-CimInstance Win32_Process -Filter "ProcessId = $Id" -ErrorAction SilentlyContinue
}

function Test-Estudio($Proc) {
    if ($null -eq $Proc -or $null -eq $Proc.CommandLine) { return $false }
    return ($Proc.Name -match '^python(w)?(3(\.\d+)?)?\.exe$') -and ($Proc.CommandLine -match '(^|\s)-m\s+alterlife(\s|"|$)')
}

$alvos = [ordered]@{}
foreach ($porta in $Portas) {
    $escutas = @(Get-NetTCPConnection -LocalPort $porta -State Listen -ErrorAction SilentlyContinue)
    if ($escutas.Count -eq 0) {
        Write-Output "Porta $porta`: livre."
        continue
    }
    foreach ($escuta in $escutas) {
        $proc = Get-Processo $escuta.OwningProcess
        if (-not (Test-Estudio $proc)) {
            $nome = if ($proc) { "$($proc.Name) (PID $($proc.ProcessId))" } else { "PID $($escuta.OwningProcess)" }
            Write-Output "Porta $porta`: $nome NÃO é o servidor do estúdio — ignorado, não será parado."
            continue
        }
        $alvos["$($proc.ProcessId)"] = "servidor da porta $porta"  # chave texto: inteiro em OrderedDictionary vira índice
        $pai = Get-Processo $proc.ParentProcessId
        if (Test-Estudio $pai) { $alvos["$($pai.ProcessId)"] = "lançador do venv da porta $porta" }
    }
}

if ($alvos.Count -eq 0) {
    Write-Output 'Nada do estúdio para parar.'
} else {
    foreach ($id in $alvos.Keys) { Write-Output "Parar PID $id ($($alvos[$id]))" }
    if ($Simular) {
        Write-Output 'Simulação: nada foi parado.'
        exit 0
    }
    foreach ($id in $alvos.Keys) {
        Stop-Process -Id ([int]$id) -Force -ErrorAction SilentlyContinue
    }
}

$fim = (Get-Date).AddSeconds(15)
do {
    $ocupadas = @($Portas | Where-Object { @(Get-NetTCPConnection -LocalPort $_ -State Listen -ErrorAction SilentlyContinue).Count -gt 0 })
    if ($ocupadas.Count -eq 0) { break }
    Start-Sleep -Milliseconds 500
} while ((Get-Date) -lt $fim)

if ($ocupadas.Count -gt 0) {
    Write-Output "Ainda escutando: $($ocupadas -join ', ')"
    exit 1
}
Write-Output "Portas livres: $($Portas -join ', ')"
exit 0
