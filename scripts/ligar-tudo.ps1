<#
.SYNOPSIS
  Liga o Dramatika Studio inteiro: estúdio (8742), instância do agente (8799) e atendente de pedidos. Só liga o que
  está parado; o que já está no ar não é religado nem duplicado. No fim mostra numa linha o que está no ar.

.DESCRIPTION
  1. Estúdio: se a porta não responde, abre o start.ps1 desta cópia (-SemNavegador -Porta N) numa janela própria e
     minimizada, como o reiniciar-estudio.ps1, e espera /api/health responder. Um start.ps1 desta cópia ainda
     preparando a mesma porta (instalação, compilação, migração) não é aberto de novo: o script espera por ele.
  2. Instância do agente: mesmo banco e configuração, revisor "Claude Code — agente (delegação de Coletex)", tipo
     agente (o ambiente do instancia-agente-8799.ps1). Registros em <dados>\logs\agente-<porta>.log.
  3. Atendente: se não houver um vivo desta pasta de dados (logs\atendente.pid), chama o ligar-atendente.ps1.
  Porta ocupada por outro programa, ou por um estúdio de outra pasta de dados (outra cópia, um ensaio): avisa e não
  liga nada nela (nem o atendente, se for a do agente). Duas execuções ao mesmo tempo (atalho + início do
  Windows) não se atropelam: a segunda espera a primeira e só confere.
  As portas padrão vêm do alterlife.toml ([servidor] porta e porta_agente; 8742 e 8799 sem ele).
  Resumo de cada execução em <dados>\logs\ligar-tudo.log. Código de saída: 0 tudo no ar; 1 algo ficou parado.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\ligar-tudo.ps1 -AbrirNavegador
.EXAMPLE
  scripts\ligar-tudo.ps1 -PortaEstudio 8797 -PortaAgente 8796
#>
[CmdletBinding()]
param(
    [int]$PortaEstudio = 0,
    [int]$PortaAgente = 0,
    [switch]$SemAgente,
    [switch]$SemAtendente,
    [switch]$AbrirNavegador,
    [switch]$PausarSeFalhar,
    [int]$EsperaSegundos = 600,
    [string]$Python = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Raiz = Split-Path -Parent $PSScriptRoot
$RevisorAgente = 'Claude Code — agente (delegação de Coletex)'

# ------------------------------------------------------------------ verificações (testadas por dot-source)

function Get-Json([int]$Porta, [string]$Rota) {
    $pedido = [System.Net.HttpWebRequest]::Create("http://127.0.0.1:$Porta$Rota")
    $pedido.Proxy = $null  # sem o proxy do sistema
    $pedido.Timeout = 3000
    $pedido.ReadWriteTimeout = 3000
    $resposta = $pedido.GetResponse()
    try {
        $leitor = New-Object System.IO.StreamReader($resposta.GetResponseStream(), [System.Text.Encoding]::UTF8)
        return ($leitor.ReadToEnd() | ConvertFrom-Json)
    } finally { $resposta.Close() }
}

function Test-MesmaPasta([string]$A, [string]$B) {
    $normal = { param($p) [System.IO.Path]::GetFullPath($p).TrimEnd('\', '/') }
    return [string]::Equals((& $normal $A), (& $normal $B), [System.StringComparison]::OrdinalIgnoreCase)
}

function Get-EstadoPorta([int]$Porta, [string]$Dados = '') {
    <# no_ar: responde como o estúdio (com -Dados, o desta pasta de dados); outro_estudio: um estúdio de outra pasta
       de dados (outra cópia, um ensaio); ocupada: outro programa escuta; parado: ninguém escuta. #>
    try {
        if ((Get-Json $Porta '/api/health').app -eq 'AlterLife Studio') {
            if (-not $Dados) { return 'no_ar' }
            if (Test-MesmaPasta (Get-Json $Porta '/api/diagnostics').data_dir $Dados) { return 'no_ar' }
            return 'outro_estudio'
        }
    } catch { }
    $cliente = New-Object System.Net.Sockets.TcpClient
    try {
        $conexao = $cliente.ConnectAsync('127.0.0.1', $Porta)
        if ($conexao.Wait(1500) -and $cliente.Connected) { return 'ocupada' }
    } catch { } finally { $cliente.Close() }
    return 'parado'
}

function Get-PartidaEmAndamento([string]$Raiz, [int]$Porta) {
    <# PIDs que já estão ligando esta porta: "python -m alterlife --port N" ainda sem responder (migração, por exemplo)
       ou o start.ps1 desta cópia com -Porta N enquanto ele trabalha (tem um filho além do conhost: py, pip, npm,
       python). A janela -NoExit de um start.ps1 que já terminou (servidor caiu ou foi parado) não conta. #>
    $start = [regex]::Escape((Join-Path $Raiz 'scripts\start.ps1'))
    $todos = @(Get-CimInstance Win32_Process)
    $comFilho = @{}
    foreach ($p in $todos) { if ($p.Name -ne 'conhost.exe') { $comFilho[[int]$p.ParentProcessId] = $true } }
    $achados = @()
    foreach ($p in $todos) {
        if ($null -eq $p.CommandLine -or $p.ProcessId -eq $PID) { continue }
        if ($p.Name -like 'python*' -and $p.CommandLine -match "-m\s+alterlife\b.*--port\s+$Porta(\D|$)") {
            $achados += [int]$p.ProcessId
        } elseif ($p.Name -match '^(powershell|pwsh)' -and $p.CommandLine -match "$start.*-Porta\s+$Porta(\D|$)" -and
                  $comFilho.ContainsKey([int]$p.ProcessId)) {
            $achados += [int]$p.ProcessId
        }
    }
    return $achados
}

function Get-AtendenteAtivo([string]$Dados) {
    <# PID do atendente vivo desta pasta de dados (o mesmo critério do ligar-atendente.ps1), ou $null. #>
    $arquivo = Join-Path $Dados 'logs\atendente.pid'
    if (-not (Test-Path -LiteralPath $arquivo)) { return $null }
    $texto = (Get-Content -LiteralPath $arquivo -Raw).Trim()
    if ($texto -notmatch '^\d+$') { return $null }
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$texto" -ErrorAction SilentlyContinue
    if ($proc -and $proc.CommandLine -like '*atendente.py*') { return [int]$texto }
    return $null
}

function Wait-NoAr([string]$Raiz, [int]$Porta, [int]$Segundos, [string]$Dados = '') {
    <# Espera o estúdio responder. "ocupada" enquanto alguém desta máquina ainda liga a porta é o servidor subindo
       (já escuta, mas ainda não responde): continua esperando. #>
    $fim = (Get-Date).AddSeconds($Segundos)
    do {
        $estado = Get-EstadoPorta $Porta $Dados
        if ($estado -in 'no_ar', 'outro_estudio') { return $estado }
        if ($estado -eq 'ocupada' -and @(Get-PartidaEmAndamento $Raiz $Porta).Count -eq 0) { return $estado }
        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $fim)
    return $estado
}

function Read-Configuracao([string]$Py) {
    <# Pasta de dados e portas pelo load_settings desta cópia; $null se o venv ainda não existe. #>
    if (-not (Test-Path -LiteralPath $Py)) { return $null }
    $env:PYTHONPATH = Join-Path $Raiz 'backend\src'
    $env:PYTHONUTF8 = '1'
    $linhas = @(& $Py -c 'from alterlife.config import load_settings as l; s = l(); print(s.data_dir); print(s.studio_port); print(s.agent_port)')
    if ($LASTEXITCODE -ne 0 -or $linhas.Count -lt 3) { throw "O Python de $Py não leu a configuração do estúdio." }
    return @{ Dados = $linhas[0].Trim(); Estudio = [int]$linhas[1]; Agente = [int]$linhas[2] }
}

if ($MyInvocation.InvocationName -eq '.') { return }  # dot-source (testes): só as funções

# ------------------------------------------------------------------ execução

if ([Console]::IsOutputRedirected) { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false }
if (-not $Python) { $Python = Join-Path $Raiz 'backend\.venv\Scripts\python.exe' }
$config = Read-Configuracao $Python
if ($PortaEstudio -le 0) { $PortaEstudio = if ($config) { $config.Estudio } else { 8742 } }
if ($PortaAgente -le 0) { $PortaAgente = if ($config) { $config.Agente } else { 8799 } }

$estado = [ordered]@{ "Estúdio $PortaEstudio" = 'parado' }
if (-not $SemAgente) { $estado["Agente $PortaAgente"] = 'parado' }
if (-not $SemAgente -and -not $SemAtendente) { $estado['Atendente'] = 'parado' }
$Texto = @{ no_ar = 'no ar'; parado = 'parado'; ocupada = 'ocupada por outro programa'; outro_estudio = 'ocupada por outro estúdio (outra pasta de dados)' }

function Escrever-Resumo {
    $linha = ($estado.Keys | ForEach-Object { "$_`: $($Texto[$estado[$_]])" }) -join ' · '
    Write-Output $linha
    if ($config) {
        $logs = Join-Path $config.Dados 'logs'
        New-Item -ItemType Directory -Force -Path $logs | Out-Null
        Add-Content -LiteralPath (Join-Path $logs 'ligar-tudo.log') -Encoding UTF8 -Value "$(Get-Date -Format s) $linha"
    }
}

$trava = New-Object System.Threading.Mutex($false, "Local\DramatikaLigarTudo-$PortaEstudio-$PortaAgente")
$comTrava = $false
try {
    try { $comTrava = $trava.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $comTrava = $true }
    if (-not $comTrava) {
        Write-Output 'Outro ligar-tudo está em andamento; espero ele terminar e só confiro.'
        try { $comTrava = $trava.WaitOne($EsperaSegundos * 1000) } catch [System.Threading.AbandonedMutexException] { $comTrava = $true }
    }

    # ---------------------------------------------------------- estúdio
    $chave = "Estúdio $PortaEstudio"
    $dados = if ($config) { $config.Dados } else { '' }  # sem venv ainda: só confere que é um estúdio
    $agora = Get-EstadoPorta $PortaEstudio $dados
    $andamento = @(if ($agora -in 'parado', 'ocupada') { Get-PartidaEmAndamento $Raiz $PortaEstudio })
    if ($andamento.Count -gt 0) {
        Write-Output "$chave`: já está sendo ligado (PID $($andamento -join ', ')); espero."
        $agora = Wait-NoAr $Raiz $PortaEstudio $EsperaSegundos $dados
    } elseif ($agora -eq 'parado') {
        $env:ALTERLIFE_REVIEWER_KIND = 'human'
        Remove-Item Env:ALTERLIFE_REVIEWER -ErrorAction SilentlyContinue
        Start-Process -FilePath 'powershell.exe' -WorkingDirectory $Raiz -WindowStyle Minimized -ArgumentList @(
            '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $PSScriptRoot 'start.ps1')`"",
            '-SemNavegador', '-Porta', "$PortaEstudio")
        Write-Output "$chave`: start.ps1 aberto numa janela minimizada; espero responder."
        $agora = Wait-NoAr $Raiz $PortaEstudio $EsperaSegundos $dados
    } elseif ($agora -eq 'no_ar') {
        Write-Output "$chave`: já estava no ar."
    }
    $estado[$chave] = $agora
    if ($agora -ne 'no_ar') {
        Write-Output "$chave`: $($Texto[$agora])$(if ($agora -eq 'parado') { ' (veja a janela do start.ps1)' }); agente e atendente ficam para depois dele."
    } else {
        if ($AbrirNavegador) { Start-Process "http://127.0.0.1:$PortaEstudio/" }
        if (-not $config) { $config = Read-Configuracao $Python }  # instalação nova: o start.ps1 acabou de criar o venv
        if (-not $config) {
            Write-Output "Sem $Python nesta cópia: agente e atendente ficam parados (rode o start.ps1 dela uma vez)."
            $SemAgente = $true
        }

        # ------------------------------------------------------ instância do agente
        if (-not $SemAgente) {
            $chave = "Agente $PortaAgente"
            $agora = Get-EstadoPorta $PortaAgente $config.Dados
            $andamento = @(if ($agora -in 'parado', 'ocupada') { Get-PartidaEmAndamento $Raiz $PortaAgente })
            if ($andamento.Count -gt 0) {
                Write-Output "$chave`: já está sendo ligado (PID $($andamento -join ', ')); espero."
                $agora = Wait-NoAr $Raiz $PortaAgente 120 $config.Dados
            } elseif ($agora -eq 'parado') {
                $logs = Join-Path $config.Dados 'logs'
                New-Item -ItemType Directory -Force -Path $logs | Out-Null
                $env:PYTHONPATH = Join-Path $Raiz 'backend\src'
                $env:PYTHONUTF8 = '1'
                $env:ALTERLIFE_REVIEWER = $RevisorAgente
                $env:ALTERLIFE_REVIEWER_KIND = 'agent'
                $p = Start-Process -FilePath $Python -ArgumentList @('-m', 'alterlife', '--port', "$PortaAgente") `
                    -WorkingDirectory (Join-Path $Raiz 'backend') -WindowStyle Hidden -PassThru `
                    -RedirectStandardOutput (Join-Path $logs "agente-$PortaAgente.log") `
                    -RedirectStandardError (Join-Path $logs "agente-$PortaAgente.err.log")
                Write-Output "$chave`: ligado (PID $($p.Id)); espero responder."
                $agora = Wait-NoAr $Raiz $PortaAgente 120 $config.Dados
            } elseif ($agora -eq 'no_ar') {
                Write-Output "$chave`: já estava no ar."
            }
            $estado[$chave] = $agora
            if ($agora -ne 'no_ar') { Write-Output "$chave`: $($Texto[$agora])." }

            # -------------------------------------------------- atendente (depende da instância do agente)
            if (-not $SemAtendente) {
                $vivo = Get-AtendenteAtivo $config.Dados
                if ($vivo) {
                    Write-Output "Atendente: já estava ligado (PID $vivo)."
                } elseif ($agora -ne 'no_ar') {
                    Write-Output 'Atendente: não liguei, a instância do agente não está no ar.'
                } else {
                    & (Join-Path $PSScriptRoot 'ligar-atendente.ps1') -Porta $PortaAgente -Python $Python
                    $fim = (Get-Date).AddSeconds(30)
                    while (-not ($vivo = Get-AtendenteAtivo $config.Dados) -and (Get-Date) -lt $fim) { Start-Sleep -Seconds 1 }
                }
                $estado['Atendente'] = if ($vivo) { 'no_ar' } else { 'parado' }
            }
        }
    }
    Escrever-Resumo
} finally {
    if ($comTrava) { $trava.ReleaseMutex() }
    $trava.Dispose()
}

$falhou = @($estado.Values | Where-Object { $_ -ne 'no_ar' }).Count -gt 0
if ($falhou -and $PausarSeFalhar) { Read-Host 'Algo ficou parado. Enter fecha esta janela' | Out-Null }
exit ([int]$falhou)
