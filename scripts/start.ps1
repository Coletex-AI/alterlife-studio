<#
.SYNOPSIS
  Prepara e inicia o Dramatika Studio no Windows (também roda no PowerShell 7 em Linux/macOS).

.DESCRIPTION
  1. Encontra Python 3.11 a 3.14 (py launcher, python ou python3); o 3.14 é o recomendado.
  2. Cria backend\.venv e instala as dependências travadas com hash (backend\requirements.lock; com -ComCDP,
     backend\requirements-cdp.lock, que acrescenta o Playwright do modo opcional do Flow pelo Chrome via CDP).
  3. Compila a interface com Node.js 22.13+ (24 LTS recomendado) em frontend\dist quando ela falta ou mudou.
  4. Inicia o servidor local em http://127.0.0.1:<porta> e abre o navegador.
  Nada é baixado além das dependências listadas nos lockfiles. Nenhuma API paga é usada.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1
.EXAMPLE
  scripts\start.ps1 -Porta 8750 -SemNavegador
.EXAMPLE
  scripts\start.ps1 -ComCDP
  Instala também o modo opcional do Flow pelo Chrome via CDP (Playwright). A extensão não precisa dele.
#>
[CmdletBinding()]
param(
    [int]$Porta = 0,
    [switch]$SemNavegador,
    [switch]$Reinstalar,
    [switch]$SomentePreparar,
    [switch]$ComCDP
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Raiz = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Raiz 'backend'
$Frontend = Join-Path $Raiz 'frontend'
$EhWindows = ($env:OS -eq 'Windows_NT')
$VersaoMinimaPython = [version]'3.11'
# A versão mais nova com pacotes prontos (wheels) de todas as dependências travadas em backend\requirements*.lock:
# o pydantic-core 2.46.5 do lock não tem wheel para o Python 3.15, e sem ela o pip tentaria compilar (e falharia).
# Ao atualizar os lockfiles, conferir as wheels no backend\uv.lock e subir este valor.
$VersaoMaximaPython = [version]'3.14'
# Faixas do frontend\package-lock.json: vite ^20.19 || >=22.12, jsdom ^22.13 || >=24, vitest ^22.12 || ^24.
$VersaoMinimaNode = [version]'22.13'

function Escrever-Etapa([string]$Texto) {
    Write-Host ''
    Write-Host "==> $Texto" -ForegroundColor Cyan
}

function Parar([string]$Texto) {
    Write-Host ''
    Write-Host "ERRO: $Texto" -ForegroundColor Red
    exit 1
}

function Executar([string]$Programa, [string[]]$Argumentos, [string]$Descricao) {
    & $Programa @Argumentos
    if ($LASTEXITCODE -ne 0) { Parar "$Descricao falhou (código $LASTEXITCODE)." }
}

function Ler-VersaoPython([string]$Programa, [string[]]$Prefixo) {
    $ErrorActionPreference = 'Continue'
    try {
        $saida = & $Programa @Prefixo -c "import sys; print('%d.%d.%d' % sys.version_info[:3])" 2>$null
    } catch {
        return $null
    }
    if ($LASTEXITCODE -ne 0 -or -not $saida) { return $null }
    try { return [version](($saida | Select-Object -Last 1).ToString().Trim()) } catch { return $null }
}

function Hash-Arquivo([string]$Caminho) {
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $Caminho).Hash
}

# ------------------------------------------------------------------ Python
Escrever-Etapa 'Procurando Python 3.11 a 3.14'
$Python = $null
$PythonPrefixo = @()
$candidatos = @()
if ($EhWindows) {
    foreach ($v in @('3.14', '3.13', '3.12', '3.11')) { $candidatos += , @('py', @("-$v")) }
    $candidatos += , @('py', @())
    $candidatos += , @('python', @())
} else {
    foreach ($nome in @('python3.14', 'python3.13', 'python3.12', 'python3.11', 'python3')) { $candidatos += , @($nome, @()) }
}
$PythonNovoDemais = $null
foreach ($c in $candidatos) {
    $versao = Ler-VersaoPython $c[0] $c[1]
    if (-not $versao -or $versao -lt $VersaoMinimaPython) { continue }
    if ([version]('{0}.{1}' -f $versao.Major, $versao.Minor) -gt $VersaoMaximaPython) {
        if (-not $PythonNovoDemais) { $PythonNovoDemais = $versao }
        continue
    }
    $Python = $c[0]
    $PythonPrefixo = $c[1]
    Write-Host ("    Python $versao (" + (@($c[0]) + $c[1] -join ' ') + ')')
    break
}
if (-not $Python) {
    if ($PythonNovoDemais) {
        Parar ("Só encontrei o Python $PythonNovoDemais, mais novo do que as dependências travadas do estúdio " +
            "aceitam (até $VersaoMaximaPython): alguns pacotes ainda não têm versão pronta para ele. Instale também o " +
            'Python 3.14 pelo python.org (marque "Add python.exe to PATH") ou rode: winget install Python.Python.3.14 ' +
            '— as duas versões podem conviver. Depois abra um novo terminal.')
    }
    Parar ('Python 3.11 a 3.14 não encontrado. Instale o 3.14 pelo python.org (marque "Add python.exe to PATH") ' +
        'ou rode: winget install Python.Python.3.14 — depois abra um novo terminal.')
}

# ------------------------------------------------------------------ ambiente virtual
$Venv = Join-Path $Backend '.venv'
if ($EhWindows) { $VenvPython = Join-Path $Venv 'Scripts\python.exe' } else { $VenvPython = Join-Path $Venv 'bin/python' }
if ($Reinstalar -and (Test-Path -LiteralPath $Venv)) {
    Escrever-Etapa 'Removendo o ambiente virtual anterior (-Reinstalar)'
    Remove-Item -LiteralPath $Venv -Recurse -Force
}
if (-not (Test-Path -LiteralPath $VenvPython)) {
    Escrever-Etapa "Criando ambiente virtual em $Venv"
    Executar $Python ($PythonPrefixo + @('-m', 'venv', $Venv)) 'Criar o ambiente virtual'
}

# O perfil CDP é o padrão mais o Playwright; trocar de perfil reinstala pelo lockfile escolhido.
if ($ComCDP) { $Lock = Join-Path $Backend 'requirements-cdp.lock' } else { $Lock = Join-Path $Backend 'requirements.lock' }
$MarcaLock = Join-Path $Venv '.alterlife-requirements.sha256'
$hashLock = Hash-Arquivo $Lock
$instalado = $null
if (Test-Path -LiteralPath $MarcaLock) { $instalado = (Get-Content -LiteralPath $MarcaLock -Raw).Trim() }
if ($instalado -ne $hashLock) {
    Escrever-Etapa ('Instalando dependências do backend (versões e hashes travados: ' + (Split-Path -Leaf $Lock) + ')')
    # Um ambiente virtual criado sem pip (ou que o perdeu) recebe o pip embutido no Python antes da instalação.
    & $VenvPython -m pip --version *> $null
    if ($LASTEXITCODE -ne 0) {
        Executar $VenvPython @('-m', 'ensurepip', '--upgrade') 'Instalar o pip no ambiente virtual'
    }
    Executar $VenvPython @('-m', 'pip', 'install', '--disable-pip-version-check', '--no-input', '--require-hashes', '-r', $Lock) 'Instalar dependências do backend'
    Set-Content -LiteralPath $MarcaLock -Value $hashLock -Encoding ASCII
} else {
    Write-Host '    Dependências do backend já instaladas.'
}

# ------------------------------------------------------------------ interface
$Dist = Join-Path $Frontend 'dist'
$IndexDist = Join-Path $Dist 'index.html'
$fontes = @()
foreach ($item in @('src', 'public', 'index.html', 'package.json', 'package-lock.json', 'vite.config.ts', 'tsconfig.json')) {
    $caminho = Join-Path $Frontend $item
    if (Test-Path -LiteralPath $caminho) { $fontes += Get-ChildItem -LiteralPath $caminho -Recurse -File }
}
$maisNova = ($fontes | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1).LastWriteTimeUtc
$precisaCompilar = (-not (Test-Path -LiteralPath $IndexDist)) -or ((Get-Item -LiteralPath $IndexDist).LastWriteTimeUtc -lt $maisNova)

if ($precisaCompilar) {
    Escrever-Etapa 'Compilando a interface (Node.js)'
    $node = Get-Command node -ErrorAction SilentlyContinue
    if (-not $node) {
        if (Test-Path -LiteralPath $IndexDist) {
            Write-Host '    AVISO: Node.js não encontrado; usando a interface já compilada (pode estar desatualizada).' -ForegroundColor Yellow
            $precisaCompilar = $false
        } else {
            Parar ('Node.js não encontrado e a interface ainda não foi compilada. Instale o Node.js 24 LTS ' +
                '(winget install OpenJS.NodeJS.LTS), abra um novo terminal e rode este script de novo.')
        }
    }
}
if ($precisaCompilar) {
    $versaoNode = [version]((& node --version).Trim().TrimStart('v'))
    if ($versaoNode -lt $VersaoMinimaNode) { Parar "Node.js $versaoNode é antigo para as dependências da interface; instale o 24 LTS (mínimo $VersaoMinimaNode)." }
    Write-Host "    Node.js $versaoNode"
    $LockNpm = Join-Path $Frontend 'package-lock.json'
    $MarcaNpm = Join-Path $Frontend 'node_modules\.alterlife-package-lock.sha256'
    $hashNpm = Hash-Arquivo $LockNpm
    $npmInstalado = $null
    if (Test-Path -LiteralPath $MarcaNpm) { $npmInstalado = (Get-Content -LiteralPath $MarcaNpm -Raw).Trim() }
    Push-Location $Frontend
    try {
        if ($npmInstalado -ne $hashNpm) {
            Write-Host '    Instalando dependências da interface (npm ci)...'
            Executar 'npm' @('ci', '--no-audit', '--no-fund') 'npm ci'
            Set-Content -LiteralPath $MarcaNpm -Value $hashNpm -Encoding ASCII
        }
        Executar 'npm' @('run', 'build') 'Compilar a interface'
    } finally {
        Pop-Location
    }
} else {
    Write-Host '    Interface já compilada e atualizada.'
}

if ($SomentePreparar) {
    Escrever-Etapa 'Pronto (-SomentePreparar): ambiente e interface preparados; servidor não iniciado.'
    exit 0
}

# ------------------------------------------------------------------ servidor
Escrever-Etapa 'Iniciando o AlterLife Studio'
$env:PYTHONPATH = Join-Path $Backend 'src'
$env:PYTHONUTF8 = '1'
$argumentos = @('-m', 'alterlife')
if ($Porta -gt 0) { $argumentos += @('--port', "$Porta") }
if (-not $SemNavegador) { $argumentos += '--abrir-navegador' }
& $VenvPython @argumentos
exit $LASTEXITCODE
