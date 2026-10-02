<#
.SYNOPSIS
  Prepara a instalação (ou atualização) da extensão AlterLife Flow no Chrome ou no Edge.

.DESCRIPTION
  Não instala nada sozinho e não fala com o Flow: confere a pasta da extensão adaptada e a cópia intacta da
  ELTON FLOW 1.5.3 (hashes), mostra o caminho para "Carregar sem compactação", copia esse caminho para a área de
  transferência e abre a página de extensões do navegador. Os passos seguintes estão em extensao\LEIA-ME.md.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\extensao-flow.ps1
.EXAMPLE
  scripts\extensao-flow.ps1 -Navegador chrome
#>
[CmdletBinding()]
param(
    [ValidateSet('', 'edge', 'chrome')]
    [string]$Navegador = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Raiz = Split-Path -Parent $PSScriptRoot
$Extensao = Join-Path $Raiz 'extensao\alterlife-flow'
$Original = Join-Path $Raiz 'extensao\original\ELTON-FLOW-v1.5.3'
$Hashes = Join-Path $Raiz 'extensao\original\ELTON-FLOW-v1.5.3.sha256'

$Manifesto = Join-Path $Extensao 'manifest.json'
if (-not (Test-Path $Manifesto)) {
    Write-Host "Extensão não encontrada em $Extensao. Atualize a cópia do estúdio (baixar-ou-atualizar.bat)." -ForegroundColor Red
    exit 1
}
$versao = (Get-Content -Raw -Encoding UTF8 $Manifesto | ConvertFrom-Json).version_name

# A cópia do original fica intacta: confere cada arquivo pelo SHA-256 registrado.
$alterados = @()
foreach ($linha in Get-Content -Encoding UTF8 $Hashes) {
    if ($linha -notmatch '^([0-9a-f]{64})\s+\./(.+)$') { continue }
    $arquivo = Join-Path $Original ($Matches[2] -replace '/', '\')
    if (-not (Test-Path $arquivo) -or (Get-FileHash -Algorithm SHA256 $arquivo).Hash.ToLower() -ne $Matches[1]) {
        $alterados += $Matches[2]
    }
}
if ($alterados.Count) {
    Write-Host "Aviso: a cópia da ELTON FLOW original mudou ($($alterados -join ', '))." -ForegroundColor Yellow
} else {
    Write-Host 'Cópia da ELTON FLOW 1.5.3 original conferida (intacta).' -ForegroundColor Green
}

Write-Host ''
Write-Host "AlterLife Flow $versao (adaptada da ELTON FLOW 1.5.3, de Elton Machado)"
Write-Host 'Pasta para "Carregar sem compactação":'
Write-Host "  $Extensao" -ForegroundColor Cyan
try { Set-Clipboard -Value $Extensao; Write-Host '  (caminho copiado para a área de transferência)' } catch { }

function Achar([string[]]$Caminhos) {
    foreach ($c in $Caminhos) { if ($c -and (Test-Path $c)) { return $c } }
    return $null
}
$edge = Achar @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe")
$chrome = Achar @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe", "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe")
if (-not $Navegador) { $Navegador = if ($chrome) { 'chrome' } else { 'edge' } }
$exe = if ($Navegador -eq 'chrome') { $chrome } else { $edge }
$pagina = if ($Navegador -eq 'chrome') { 'chrome://extensions' } else { 'edge://extensions' }

Write-Host ''
Write-Host 'Instalar (primeira vez):'
Write-Host "  1. Em $pagina, ligue o Modo do desenvolvedor."
Write-Host '  2. Carregar sem compactação (Edge: Carregar descompactada) e escolha a pasta acima.'
Write-Host '  3. Se a ELTON FLOW original estiver instalada, desative-a enquanto usa a fila.'
Write-Host '  4. No estúdio: Produção > Imagens automáticas no Flow > Vincular extensão; digite o código no painel da extensão.'
Write-Host 'Atualizar: clique em Recarregar na AlterLife Flow e recarregue a aba do Flow (F5).'
Write-Host 'Nada é enviado ao Flow até você clicar em Iniciar no estúdio. Cada envio gasta créditos.'
Write-Host ''

if ($exe) {
    Start-Process -FilePath $exe -ArgumentList $pagina
} else {
    Write-Host "Não achei o $Navegador instalado; abra $pagina à mão." -ForegroundColor Yellow
}
