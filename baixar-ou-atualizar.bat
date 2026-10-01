<# : lote
@echo off
setlocal DisableDelayedExpansion
rem ===========================================================================
rem  AlterLife Studio - baixar ou atualizar (dois cliques)
rem
rem  BRANCH DA ENTREGA: quando uma entrega nova estiver em outra branch, troque
rem  o nome na linha abaixo (mantenha as aspas), salve e rode de novo.
set "ALTERLIFE_BRANCH=claude/brave-fermat-zuqffm"
rem ===========================================================================
rem  Este arquivo e ao mesmo tempo um .bat e um script do PowerShell: o trecho
rem  de lote abaixo so chama o PowerShell do Windows, que executa a parte de
rem  baixo deste mesmo arquivo. Funciona baixado sozinho do GitHub ou dentro da
rem  pasta do projeto. Nao precisa de outro arquivo.
rem  A linha do powershell.exe encerra o .bat ali mesmo e devolve o codigo de
rem  saida do PowerShell, lido so depois que ele termina (expansao atrasada):
rem  o cmd nao le mais nada deste arquivo, que a atualizacao pode substituir.
title AlterLife Studio - baixar ou atualizar
set "ALTERLIFE_BAT=%~f0"
set "ERRORLEVEL="
where powershell.exe >nul 2>nul || (echo Nao encontrei o PowerShell do Windows ^(powershell.exe^), que faz parte do Windows 10 e 11. & pause & exit /b 4)
setlocal EnableDelayedExpansion
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "try { $t = Get-Content -LiteralPath $env:ALTERLIFE_BAT -Raw -Encoding UTF8; & ([ScriptBlock]::Create($t)) } catch { Write-Host $_ -ForegroundColor Red; Read-Host 'Pressione Enter para fechar'; exit 1 }" & exit /b !ERRORLEVEL!
#>

# =============================================================================
#  Parte PowerShell do baixar-ou-atualizar.bat (o trecho de lote acima a executa).
#
#  Primeira vez: baixa o projeto (git clone) na branch da entrega, numa pasta
#  escolhida. Depois: atualiza a própria cópia, só por avanço (fast-forward).
#
#  Nunca usa reset --hard, clean, stash nem troca de branch sem confirmação;
#  não sobrescreve alterações locais, arquivos fora do Git (inclusive
#  data\alterlife e alterlife.toml) e não pede, grava ou mostra senhas e tokens:
#  quem autentica no GitHub é o próprio Git.
#
#  Códigos de saída: 0 concluído; 1 parou antes de alterar (algo a resolver ou
#  cancelado); 2 falha do Git, da rede ou de acesso; 3 Git ausente.
# =============================================================================

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

# Repositório oficial. ALTERLIFE_REPO_URL existe só para os testes automatizados (repositório temporário).
$Repositorio = 'https://github.com/Coletex-AI/alterlife-studio.git'
if ($env:ALTERLIFE_REPO_URL) { $Repositorio = $env:ALTERLIFE_REPO_URL }
$Branch = ('' + $env:ALTERLIFE_BRANCH).Trim()
$ArquivoBat = '' + $env:ALTERLIFE_BAT
$EhWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
$Estado = @{ Codigo = 0 }
$Parada = 'ALTERLIFE_PARADA'

# ------------------------------------------------------------------ mensagens

function Escrever([string] $Texto = '', [string] $Cor = '') {
    if ($Cor) { Write-Host $Texto -ForegroundColor $Cor } else { Write-Host $Texto }
}

function Etapa([string] $Texto) {
    Escrever ''
    Escrever "== $Texto" 'Cyan'
}

function Ok([string] $Texto) { Escrever "  OK  $Texto" 'Green' }

function Aviso([string] $Texto) { Escrever "  !   $Texto" 'Yellow' }

function Ocultar-Credenciais([string] $Texto) {
    # https://usuario:token@host/... vira https://***@host/... em qualquer mensagem.
    return ($Texto -replace '([A-Za-z][A-Za-z0-9+.-]*://)[^/@\s]+@', '$1***@')
}

function Parar([string[]] $Linhas, [int] $Codigo = 1, [switch] $Erro) {
    $cor = 'Yellow'
    if ($Erro) { $cor = 'Red' }
    Escrever ''
    foreach ($linha in $Linhas) { Escrever (Ocultar-Credenciais $linha) $cor }
    $Estado.Codigo = $Codigo
    throw $Parada
}

# ------------------------------------------------------------------ respostas

function Perguntar([string] $Pergunta) {
    Write-Host "$Pergunta " -NoNewline -ForegroundColor White
    if ([Console]::IsInputRedirected) {
        $resposta = [Console]::In.ReadLine()
        if ($null -eq $resposta) { Write-Host ''; return $null }
        Write-Host $resposta
    } else {
        $resposta = Read-Host
    }
    if ($null -eq $resposta) { return $null }
    return $resposta.Trim()
}

function Confirmar([string] $Pergunta, [bool] $Padrao) {
    $opcoes = '[s/N]'
    if ($Padrao) { $opcoes = '[S/n]' }
    while ($true) {
        $resposta = Perguntar "$Pergunta $opcoes"
        if ($null -eq $resposta) { return $false }
        if ($resposta -eq '') { return $Padrao }
        if ($resposta -match '^(s|sim|y|yes)$') { return $true }
        if ($resposta -match '^(n|nao|não|no)$') { return $false }
        Aviso 'Responda S (sim) ou N (não).'
    }
}

# ------------------------------------------------------------------ git

function Executar-Git([string[]] $Argumentos, [string] $Pasta = '') {
    $todos = @()
    if ($Pasta) { $todos += @('-C', $Pasta) }
    $todos += @('-c', 'color.ui=never', '-c', 'core.quotepath=false')
    $todos += $Argumentos
    $antes = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $saida = @(& git @todos 2>&1 | ForEach-Object { "$_" })
        $codigo = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $antes
    }
    return [pscustomobject]@{ Codigo = $codigo; Saida = $saida; Texto = ($saida -join "`n") }
}

function Ultima($Resultado) {
    $linhas = @($Resultado.Saida | Where-Object { $_ -match '\S' })
    if ($linhas.Count -eq 0) { return '' }
    return $linhas[$linhas.Count - 1].Trim()
}

function Ajuda-Acesso {
    return @(
        'O GitHub recusou o acesso ou não encontrou o repositório com a conta conectada ao Git.',
        'O repositório é privado: o Git precisa estar conectado a uma conta do GitHub com acesso a',
        'Coletex-AI/alterlife-studio. Como resolver:',
        '  1. Rode este .bat de novo. O Git para Windows (com o Git Credential Manager) abre a janela de login',
        '     do GitHub no navegador; entre com a conta que tem acesso ao repositório.',
        '  2. Se a janela não aparecer, ou se a conta salva for outra: instale o GitHub CLI',
        '     (winget install --id GitHub.cli), abra um Prompt de Comando novo, rode "gh auth login" e depois',
        '     "gh auth setup-git", e rode este .bat de novo.',
        'Este .bat não pede nem guarda senhas ou tokens: quem autentica é o próprio Git.'
    )
}

function Falha-Git([string] $Acao, $Resultado) {
    $texto = $Resultado.Texto
    $linhas = @("Não foi possível $Acao (o Git terminou com código $($Resultado.Codigo)).")
    $codigo = 2
    if ($texto -match "Remote branch .+ not found|couldn't find remote ref") {
        $linhas += "A branch '$Branch' não existe no repositório. Confira a linha ALTERLIFE_BRANCH no início do .bat."
        $codigo = 1
    } elseif ($texto -match 'Authentication failed|could not read Username|could not read Password|terminal prompts disabled|Repository not found|repository .+ not found|does not appear to be a git repository|returned error: 40[134]|Permission denied|Logon failed|Access denied') {
        $linhas += Ajuda-Acesso
    } elseif ($texto -match 'Could not resolve|Failed to connect|Connection refused|Connection timed out|timed out|Network is unreachable|Could not connect|proxy|SSL|TLS|unable to access|early EOF|RPC failed') {
        $linhas += 'Não consegui falar com o GitHub. Confira a internet (e proxy ou firewall, se houver) e rode o .bat de novo.'
    }
    $detalhe = @($Resultado.Saida | Where-Object { $_ -match '\S' } | Select-Object -Last 4)
    if ($detalhe.Count -gt 0) {
        $linhas += 'Detalhe do Git:'
        $linhas += @($detalhe | ForEach-Object { "    $_" })
    }
    $linhas += 'O atualizador parou aqui; rode o .bat de novo depois de resolver (ele confere tudo antes de cada passo).'
    Parar $linhas -Codigo $codigo -Erro
}

function Exigir-Git {
    if (Get-Command git -ErrorAction SilentlyContinue) {
        Ok ('Git encontrado: ' + (Ultima (Executar-Git -Argumentos @('--version'))))
        return
    }
    Parar @(
        'O Git não está instalado (ou não está no PATH). Ele é necessário para baixar e atualizar o projeto.',
        'Como resolver:',
        '  1. Instale o Git para Windows: num Prompt de Comando, rode  winget install --id Git.Git -e',
        '     (ou baixe em https://git-scm.com/download/win). Mantenha marcada a opção Git Credential Manager:',
        '     é ela que faz o login no GitHub para o repositório privado.',
        '  2. Feche esta janela e abra o .bat de novo.',
        'Este .bat não instala nada sozinho.'
    ) -Codigo 3 -Erro
}

function Raiz-Git([string] $Pasta) {
    if (-not (Test-Path -LiteralPath $Pasta -PathType Container)) { return '' }
    $r = Executar-Git -Pasta $Pasta -Argumentos @('rev-parse', '--show-toplevel')
    if ($r.Codigo -eq 0) { return [IO.Path]::GetFullPath((Ultima $r)) }
    if ($r.Texto -match 'dubious ownership') {
        Parar (@(
            "O Git recusou a pasta $Pasta por segurança: ela pertence a outro usuário do Windows.",
            'Se a pasta é sua e você confia nela, libere-a uma vez com o comando que o Git sugere abaixo',
            '(num Prompt de Comando) e rode o .bat de novo. Nada foi alterado.'
        ) + @($r.Saida | Where-Object { $_ -match 'safe.directory' } | ForEach-Object { "    $_" }))
    }
    return ''
}

function Origem([string] $Raiz) {
    $r = Executar-Git -Pasta $Raiz -Argumentos @('remote', 'get-url', 'origin')
    if ($r.Codigo -ne 0) { return '' }
    return (Ultima $r)
}

function Identidade([string] $Url) {
    # Mesmo repositório em qualquer forma: https, ssh, git@github.com:dono/repo, com ou sem .git e credenciais.
    if (-not $Url) { return '' }
    $u = $Url.Trim() -replace '\\', '/'
    $u = $u -replace '^[A-Za-z][A-Za-z0-9+.-]*://([^/@]*@)?', ''
    if ($u -match '^[^/@:]+@([^:/]+):(.*)$') { $u = $Matches[1] + '/' + $Matches[2] }
    $u = ($u -replace '\.git/*$', '') -replace '/+$', ''
    return $u.ToLowerInvariant()
}

function Arquivo-De-Versao([string] $Pasta) {
    return (Join-Path (Join-Path (Join-Path (Join-Path $Pasta 'backend') 'src') 'alterlife') '__init__.py')
}

function Parece-O-Projeto([string] $Pasta) {
    # Os arquivos do AlterLife Studio, com ou sem Git (por exemplo, uma cópia baixada como ZIP).
    return (Test-Path -LiteralPath (Arquivo-De-Versao $Pasta) -PathType Leaf)
}

function Test-Copia-Do-Projeto([string] $Raiz) {
    $origem = Origem $Raiz
    if (-not $origem) { return $false }
    return ((Identidade $origem) -eq (Identidade $Repositorio))
}

function Mesma-Pasta([string] $A, [string] $B) {
    $x = [IO.Path]::GetFullPath($A).TrimEnd('\', '/')
    $y = [IO.Path]::GetFullPath($B).TrimEnd('\', '/')
    if ($EhWindows) { return ($x -eq $y) }
    return ($x -ceq $y)
}

function Branch-Atual([string] $Raiz) {
    $r = Executar-Git -Pasta $Raiz -Argumentos @('symbolic-ref', '--quiet', '--short', 'HEAD')
    if ($r.Codigo -ne 0) { return '' }
    return (Ultima $r)
}

function Conferir-Branch-Remota([string] $Url, [string] $Pasta = '') {
    Escrever "  ... conferindo o acesso ao repositório e a branch $Branch"
    $r = Executar-Git -Pasta $Pasta -Argumentos @('ls-remote', '--exit-code', '--heads', $Url, "refs/heads/$Branch")
    if ($r.Codigo -eq 2) {
        Parar @(
            "A branch '$Branch' não existe no repositório.",
            'Nada foi baixado nem alterado. Confira o nome da branch da entrega e corrija a linha',
            'ALTERLIFE_BRANCH no início do baixar-ou-atualizar.bat (abra-o com o Bloco de Notas).'
        )
    }
    if ($r.Codigo -ne 0) { Falha-Git 'falar com o repositório no GitHub' $r }
    Ok "Acesso ao repositório confirmado; a branch $Branch existe."
}

# ------------------------------------------------------------------ estúdio aberto

function Porta-Do-Estudio([string] $Raiz) {
    if (('' + $env:ALTERLIFE_PORT) -match '^\d+$') { return [int]$env:ALTERLIFE_PORT }
    $toml = Join-Path $Raiz 'alterlife.toml'
    if (Test-Path -LiteralPath $toml -PathType Leaf) {
        $texto = Get-Content -LiteralPath $toml -Raw -Encoding UTF8
        if ($texto -match '(?ms)^\s*\[servidor\][^\[]*?^\s*porta\s*=\s*(\d+)') { return [int]$Matches[1] }
    }
    return 8742
}

function Estudio-Aberto([int] $Porta) {
    try {
        $pedido = [System.Net.WebRequest]::Create("http://127.0.0.1:$Porta/api/health")
        $pedido.Timeout = 1500
        $pedido.Proxy = $null
        $resposta = $pedido.GetResponse()
        try {
            $leitor = New-Object System.IO.StreamReader($resposta.GetResponseStream())
            $corpo = $leitor.ReadToEnd()
        } finally {
            $resposta.Close()
        }
        return ($corpo -match '"status"\s*:\s*"ok"')
    } catch {
        return $false
    }
}

function Pythons-Da-Copia([string] $Raiz) {
    # O estúdio roda com o Python de backend\.venv desta cópia (scripts\start.ps1), em qualquer porta.
    $venv = [IO.Path]::GetFullPath((Join-Path (Join-Path $Raiz 'backend') '.venv')).TrimEnd('\', '/')
    $venv += [IO.Path]::DirectorySeparatorChar
    $achados = @()
    foreach ($processo in @(Get-Process -Name 'python*' -ErrorAction SilentlyContinue)) {
        $caminho = $null
        try { $caminho = $processo.Path } catch { $caminho = $null }
        if ($caminho -and $caminho.StartsWith($venv, [StringComparison]::OrdinalIgnoreCase)) {
            $achados += "$($processo.ProcessName) (PID $($processo.Id))"
        }
    }
    return $achados
}

function Conferir-Estudio-Fechado([string] $Raiz) {
    $porta = Porta-Do-Estudio $Raiz
    while ($true) {
        $sinais = @()
        if (Estudio-Aberto $porta) { $sinais += "responde em http://127.0.0.1:$porta" }
        $pythons = @(Pythons-Da-Copia $Raiz)
        if ($pythons.Count -gt 0) { $sinais += 'o Python desta cópia está em uso: ' + ($pythons -join ', ') }
        if ($sinais.Count -eq 0) { break }
        Aviso ('O AlterLife Studio está aberto (' + ($sinais -join '; ') + ').')
        Escrever '      Feche-o antes de atualizar: na janela do estúdio, pressione Ctrl+C (ou feche a janela).'
        Escrever '      Feche também outra janela que esteja usando o Python do projeto (por exemplo, testes).'
        $resposta = Perguntar '      Depois de fechar, pressione Enter. Para desistir, digite N e Enter:'
        if (($null -eq $resposta) -or ($resposta -match '^(n|nao|não|no)$')) {
            Parar @('Atualização cancelada com o estúdio aberto. Nada foi alterado.')
        }
    }
    Ok 'O estúdio não está aberto.'
}

# ------------------------------------------------------------------ conferências da cópia

function Conferir-Operacao-Em-Andamento([string] $Raiz) {
    foreach ($nome in @('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply')) {
        $caminho = Ultima (Executar-Git -Pasta $Raiz -Argumentos @('rev-parse', '--git-path', $nome))
        if (-not $caminho) { continue }
        if (-not [IO.Path]::IsPathRooted($caminho)) { $caminho = Join-Path $Raiz $caminho }
        if (Test-Path -LiteralPath $caminho) {
            Parar @(
                'Há uma operação do Git pela metade nesta cópia (mesclagem, rebase ou cherry-pick).',
                'O atualizador não mexe nela. Termine ou cancele essa operação (por exemplo, no GitHub Desktop)',
                'e rode o .bat de novo. Nada foi alterado.'
            )
        }
    }
}

function Conferir-Alteracoes([string] $Raiz) {
    $r = Executar-Git -Pasta $Raiz -Argumentos @('status', '--porcelain=v1', '--untracked-files=no')
    if ($r.Codigo -ne 0) { Falha-Git 'ler o estado da cópia' $r }
    $linhas = @($r.Saida | Where-Object { $_ -match '\S' })
    if ($linhas.Count -eq 0) {
        Ok 'Nenhum arquivo do projeto foi alterado nesta cópia.'
        return
    }
    $conflitos = @($linhas | Where-Object { $_ -match '^(DD|AU|UD|UA|DU|AA|UU) ' })
    $titulo = 'Há arquivos do projeto alterados nesta cópia (o atualizador não mexe neles):'
    if ($conflitos.Count -gt 0) { $titulo = 'Há conflitos do Git não resolvidos nesta cópia:' }
    $lista = @($linhas | Select-Object -First 15 | ForEach-Object { '    ' + $_.Substring(3) })
    if ($linhas.Count -gt 15) { $lista += "    ... e mais $($linhas.Count - 15)" }
    if (@($linhas | Where-Object { $_.Substring(3) -eq 'baixar-ou-atualizar.bat' }).Count -gt 0) {
        $lista += @(
            'O próprio baixar-ou-atualizar.bat desta cópia foi alterado (por exemplo, para trocar a branch).',
            'Ele é um arquivo do projeto e vem junto com as atualizações. Para trocar de branch sem alterá-lo:',
            "  1. Copie este .bat para a pasta de cima ($(Split-Path -Parent $Raiz)), com a branch nova.",
            '  2. Aqui na cópia, desfaça a alteração dele (num Prompt de Comando na pasta:',
            '     git restore baixar-ou-atualizar.bat  ou, no GitHub Desktop, "Discard changes").',
            '  3. Rode o .bat da pasta de cima: ele reconhece esta cópia e troca a branch com a sua confirmação.'
        )
    }
    Parar (@($titulo) + $lista + @(
        'O que fazer:',
        '  - Se as alterações não são suas ou não importam, desfaça-as (no GitHub Desktop: botão direito no',
        '    arquivo, "Discard changes"; ou num Prompt de Comando na pasta: git restore "<arquivo>").',
        '  - Se importam, copie esses arquivos para outra pasta antes de desfazer.',
        'Depois rode o .bat de novo. Nada foi alterado. Seus dados (data\alterlife) e o alterlife.toml ficam',
        'fora do Git: não entram nesta lista e são sempre preservados.'
    ))
}

function Conferir-Colisoes([string] $Raiz, [string] $De, [string] $Para) {
    # O Git recusa sobrescrever arquivo não rastreado, mas sobrescreve arquivo ignorado (ex.: alterlife.toml)
    # sem avisar. Por isso a conferência é feita antes, para qualquer arquivo que a versão nova acrescente.
    $r = Executar-Git -Pasta $Raiz -Argumentos @('diff', '--name-only', '--no-renames', '--diff-filter=A', '-z', $De, $Para)
    if ($r.Codigo -ne 0) { Falha-Git 'comparar a cópia com a versão nova' $r }
    $novos = @($r.Texto -split "`0" | ForEach-Object { $_.Trim("`r", "`n") } | Where-Object { $_ })
    $colidem = @()
    foreach ($caminho in $novos) {
        $local = Join-Path $Raiz ($caminho -replace '/', [IO.Path]::DirectorySeparatorChar)
        if (Test-Path -LiteralPath $local) { $colidem += $caminho }
    }
    if ($colidem.Count -eq 0) { return }
    $linhas = @(
        'A versão nova traz arquivos que já existem nesta pasta fora do Git. Para não sobrescrevê-los,',
        'nada foi alterado:'
    )
    $linhas += @($colidem | Select-Object -First 15 | ForEach-Object { "    $_" })
    if ($colidem -contains 'baixar-ou-atualizar.bat') {
        $linhas += 'Se for o baixar-ou-atualizar.bat que você baixou: mova-o para a pasta de cima da cópia e rode-o'
        $linhas += 'de lá; ele reconhece a cópia e a atualiza (a versão nova dele vem junto).'
    }
    $linhas += 'O que fazer: mova (ou renomeie) esses arquivos para fora da pasta e rode o .bat de novo; depois'
    $linhas += 'compare o conteúdo com as versões novas.'
    Parar $linhas
}

# ------------------------------------------------------------------ resultado

function Versao-Do-Estudio([string] $Raiz) {
    $arquivo = Arquivo-De-Versao $Raiz
    if (-not (Test-Path -LiteralPath $arquivo -PathType Leaf)) { return '' }
    $texto = Get-Content -LiteralPath $arquivo -Raw -Encoding UTF8
    if ($texto -match '__version__\s*=\s*"([^"]+)"') { return $Matches[1] }
    return ''
}

function Mostrar-Resultado([string] $Raiz, [string] $Resumo, [switch] $Atualizacao) {
    $commit = Ultima (Executar-Git -Pasta $Raiz -Argumentos @('log', '-1', '--date=format-local:%d/%m/%Y %H:%M', '--format=%h|%cd|%s'))
    $partes = @($commit -split '\|', 3)
    Etapa 'Pronto'
    Ok $Resumo
    Escrever "      Pasta:   $Raiz"
    Escrever "      Branch:  $(Branch-Atual $Raiz)"
    if ($partes.Count -eq 3) { Escrever "      Versão:  commit $($partes[0]) de $($partes[1]) - $($partes[2])" }
    $versao = Versao-Do-Estudio $Raiz
    if ($versao) { Escrever "               AlterLife Studio $versao" }
    if ($Atualizacao) {
        Escrever '      Dados (data\alterlife ou a pasta configurada), projetos, aprovações e alterlife.toml não foram tocados.'
    }
}

function Branch-Do-Bat([string] $Arquivo) {
    if (-not (Test-Path -LiteralPath $Arquivo -PathType Leaf)) { return '' }
    $texto = Get-Content -LiteralPath $Arquivo -Raw -Encoding UTF8
    if ($texto -match '(?m)^set "ALTERLIFE_BRANCH=([^"\r\n]*)"') { return $Matches[1].Trim() }
    return ''
}

function Avisar-Branch-Nova([string] $Raiz) {
    # Só quando quem roda é o .bat da própria cópia: a versão recebida dele pode apontar a branch seguinte.
    $proprio = Join-Path $Raiz 'baixar-ou-atualizar.bat'
    if (-not (Mesma-Pasta $proprio $ArquivoBat)) { return }
    $nova = Branch-Do-Bat $proprio
    if ($nova -and ($nova -ne $Branch)) {
        Escrever ''
        Aviso "A versão recebida deste atualizador indica a branch '$nova' para as próximas entregas."
        Escrever '      Rode o baixar-ou-atualizar.bat de novo para seguir para ela (ele pede confirmação antes de trocar).'
    }
}

function Oferecer-Abrir([string] $Raiz) {
    $iniciar = Join-Path (Join-Path $Raiz 'scripts') 'iniciar.cmd'
    if (-not (Test-Path -LiteralPath $iniciar -PathType Leaf)) { return }
    Escrever ''
    Escrever 'Para usar o estúdio, abra scripts\iniciar.cmd: ele prepara as dependências e recompila a interface'
    Escrever 'quando preciso (na primeira vez demora alguns minutos). Se o estúdio estava aberto, abra-o de novo agora.'
    if (Confirmar 'Abrir o AlterLife Studio agora?' $true) {
        Start-Process -FilePath $iniciar -WorkingDirectory $Raiz
        Ok 'O estúdio está abrindo em outra janela.'
    }
}

# ------------------------------------------------------------------ atualizar

function Comparar([string] $Raiz, [string] $Local) {
    # Commits só na cópia (frente) e só no GitHub (atrás). Caminhos diferentes param aqui, antes de alterar.
    $r = Executar-Git -Pasta $Raiz -Argumentos @('rev-list', '--left-right', '--count', "$Local...refs/remotes/origin/$Branch")
    if ($r.Codigo -ne 0) { Falha-Git 'comparar a cópia com o GitHub' $r }
    $numeros = @((Ultima $r) -split '\s+')
    $frente = [int]$numeros[0]
    $atras = [int]$numeros[1]
    if (($frente -gt 0) -and ($atras -gt 0)) {
        Parar @(
            "A cópia e o GitHub seguiram caminhos diferentes: há $frente commit(s) só nesta cópia e $atras só no GitHub.",
            'O atualizador só avança (fast-forward): não mistura históricos nem descarta commits. Nada foi alterado.',
            'Para ver os commits que só existem aqui, num Prompt de Comando na pasta:',
            "    git log --oneline origin/$Branch..$Branch",
            'Peça ajuda a quem cuida do projeto antes de qualquer outro passo.'
        )
    }
    return @($frente, $atras)
}

function Trocar-De-Branch([string] $Raiz, [string] $Atual) {
    Aviso "A cópia está na branch '$Atual', mas a entrega configurada está na branch '$Branch'."
    Escrever '      Só troco de branch com a sua confirmação. Os commits da branch atual continuam guardados nela.'
    if (-not (Confirmar "Trocar a cópia para a branch '$Branch'?" $false)) {
        Parar @(
            "A cópia continua na branch '$Atual'; nada foi alterado.",
            "Se a entrega certa é a da branch '$Atual', corrija a linha ALTERLIFE_BRANCH no início do .bat."
        )
    }
    $local = Executar-Git -Pasta $Raiz -Argumentos @('show-ref', '--verify', '--quiet', "refs/heads/$Branch")
    if ($local.Codigo -eq 0) {
        # A branch já existe nesta cópia (talvez mais antiga): tudo o que o avanço conferiria é conferido antes.
        $null = Comparar $Raiz "refs/heads/$Branch"
        Conferir-Colisoes $Raiz 'HEAD' "refs/heads/$Branch"
        Conferir-Colisoes $Raiz "refs/heads/$Branch" "refs/remotes/origin/$Branch"
        $r = Executar-Git -Pasta $Raiz -Argumentos @('checkout', $Branch)
    } else {
        Conferir-Colisoes $Raiz 'HEAD' "refs/remotes/origin/$Branch"
        $r = Executar-Git -Pasta $Raiz -Argumentos @('checkout', '-b', $Branch, '--track', "origin/$Branch")
    }
    if ($r.Codigo -ne 0) { Falha-Git "trocar para a branch $Branch" $r }
    Ok "A cópia agora está na branch $Branch."
}

function Avancar([string] $Raiz, [bool] $Trocou) {
    $alvo = "refs/remotes/origin/$Branch"
    $diferenca = @(Comparar $Raiz 'HEAD')
    $frente = $diferenca[0]
    $atras = $diferenca[1]
    if ($atras -eq 0) {
        if ($frente -gt 0) {
            Aviso "A cópia tem $frente commit(s) local(is) que não estão no GitHub; não há novidades para receber."
            $resumo = 'Nada a receber do GitHub.'
        } elseif ($Trocou) {
            $resumo = 'Branch trocada; ela já está no ponto mais recente do GitHub.'
        } else {
            $resumo = 'A cópia já estava atualizada: não há novidades no GitHub.'
        }
        Mostrar-Resultado $Raiz $resumo -Atualizacao
        Oferecer-Abrir $Raiz
        return
    }
    Escrever ''
    Escrever "  Novidades no GitHub ($atras commit(s)):"
    $log = Executar-Git -Pasta $Raiz -Argumentos @('log', '--format=      %h %s', '--max-count=15', "HEAD..$alvo")
    foreach ($linha in $log.Saida) { Escrever $linha }
    if ($atras -gt 15) { Escrever "      ... e mais $($atras - 15)" }
    Conferir-Colisoes $Raiz 'HEAD' $alvo
    if (-not (Confirmar 'Aplicar a atualização agora?' $true)) {
        if ($Trocou) {
            Parar @("Atualização cancelada. A cópia ficou na branch $Branch (troca confirmada), sem as novidades; nada mais foi alterado.")
        }
        Parar @('Atualização cancelada. Nada foi alterado.')
    }
    $r = Executar-Git -Pasta $Raiz -Argumentos @('merge', '--ff-only', $alvo)
    if ($r.Codigo -ne 0) { Falha-Git 'aplicar a atualização (somente avanço)' $r }
    $agora = Ultima (Executar-Git -Pasta $Raiz -Argumentos @('rev-parse', 'HEAD'))
    $esperado = Ultima (Executar-Git -Pasta $Raiz -Argumentos @('rev-parse', $alvo))
    if ($agora -ne $esperado) {
        Parar @('A atualização não chegou à versão esperada do GitHub. Rode o .bat de novo para conferir.') -Codigo 2 -Erro
    }
    Mostrar-Resultado $Raiz "Cópia atualizada: $atras commit(s) novo(s)." -Atualizacao
    Avisar-Branch-Nova $Raiz
    Oferecer-Abrir $Raiz
}

function Atualizar([string] $Raiz) {
    Etapa 'Atualizar a cópia existente'
    Escrever "      Pasta:  $Raiz"
    Escrever "      Origem: $(Ocultar-Credenciais (Origem $Raiz))"
    Conferir-Estudio-Fechado $Raiz
    Conferir-Operacao-Em-Andamento $Raiz
    Conferir-Alteracoes $Raiz
    $atual = Branch-Atual $Raiz
    if (-not $atual) {
        Parar @(
            'A cópia não está em nenhuma branch (o Git chama isso de "detached HEAD").',
            'O atualizador não muda isso sozinho. Para voltar à entrega, num Prompt de Comando na pasta, rode:',
            "    git checkout $Branch",
            'e depois rode o .bat de novo. Nada foi alterado.'
        )
    }
    Conferir-Branch-Remota -Url 'origin' -Pasta $Raiz
    Escrever '  ... buscando as novidades (git fetch)'
    $r = Executar-Git -Pasta $Raiz -Argumentos @('fetch', 'origin', "+refs/heads/${Branch}:refs/remotes/origin/${Branch}")
    if ($r.Codigo -ne 0) { Falha-Git 'buscar as novidades' $r }
    $trocou = $false
    if ($atual -ne $Branch) {
        Trocar-De-Branch $Raiz $atual
        $trocou = $true
    }
    Avancar $Raiz $trocou
}

# ------------------------------------------------------------------ primeira vez

function Ajuda-Copia-Sem-Git {
    return @(
        'Uma pasta assim não pode ser atualizada no lugar com segurança, e baixar outra cópia dentro dela',
        'misturaria as duas. Nada foi feito; seus dados nela continuam onde estão. Para passar a usar o .bat:',
        '  1. Mova este .bat para a pasta de cima (ou outra pasta) e rode-o de lá: ele baixa uma cópia com o Git',
        '     numa pasta nova.',
        '  2. Com o estúdio fechado, copie data\alterlife e o alterlife.toml (se existir) da pasta antiga para a',
        '     cópia nova. A pasta antiga pode ficar guardada até você conferir que está tudo lá.'
    )
}

function Copias-Vizinhas([string] $Pasta) {
    $achadas = @()
    foreach ($item in @(Get-ChildItem -LiteralPath $Pasta -Directory -Force -ErrorAction SilentlyContinue)) {
        if (-not (Test-Path -LiteralPath (Join-Path $item.FullName '.git'))) { continue }
        $raiz = Raiz-Git $item.FullName
        if ($raiz -and (Mesma-Pasta $raiz $item.FullName) -and (Test-Copia-Do-Projeto $raiz)) { $achadas += $raiz }
    }
    return $achadas
}

function Escolher-Destino([string] $PastaDoBat) {
    $sugerida = Join-Path $PastaDoBat 'alterlife-studio'
    Etapa 'Primeira vez: onde guardar o projeto'
    Escrever "      Pasta sugerida: $sugerida"
    $resposta = Perguntar '      Enter para usar a pasta sugerida, ou cole outro caminho:'
    if ($null -eq $resposta) { Parar @('Nenhuma pasta informada. Nada foi feito.') }
    $resposta = $resposta.Trim([char[]]@('"', "'", ' '))
    $destino = $sugerida
    if ($resposta -ne '') { $destino = $resposta }
    if (-not [IO.Path]::IsPathRooted($destino)) { $destino = Join-Path $PastaDoBat $destino }
    return [IO.Path]::GetFullPath($destino)
}

function Baixar-Ou-Reconhecer([string] $Destino) {
    if (Test-Path -LiteralPath $Destino -PathType Leaf) {
        Parar @("Já existe um arquivo com esse nome: $Destino", 'Escolha outra pasta. Nada foi feito.')
    }
    if (Test-Path -LiteralPath $Destino -PathType Container) {
        $raiz = Raiz-Git $Destino
        if ($raiz) {
            if (Test-Copia-Do-Projeto $raiz) {
                if (Mesma-Pasta $raiz $Destino) {
                    Ok "A pasta $Destino já tem o projeto: vou atualizar essa cópia (não baixo outra)."
                    Atualizar $raiz
                    return
                }
                Parar @(
                    "A pasta $Destino fica dentro da cópia do projeto em $raiz.",
                    "Para atualizar essa cópia, informe a pasta $raiz (ou use o .bat que está dentro dela). Nada foi feito."
                )
            }
            $onde = "A pasta $Destino já é um repositório Git"
            if (-not (Mesma-Pasta $raiz $Destino)) { $onde = "A pasta $Destino fica dentro do repositório Git $raiz" }
            Parar @(
                "$onde de outro projeto (origem: $(Ocultar-Credenciais (Origem $raiz))).",
                'Escolha outra pasta. Nada foi feito.'
            )
        }
        $itens = @(Get-ChildItem -LiteralPath $Destino -Force)
        if (Parece-O-Projeto $Destino) {
            Parar (@("A pasta $Destino já tem os arquivos do AlterLife Studio, mas sem o Git (por exemplo, baixada como ZIP).") + (Ajuda-Copia-Sem-Git))
        }
        if ($itens.Count -gt 0) {
            Parar @(
                "A pasta $Destino já existe e não está vazia, mas não é uma cópia do AlterLife Studio.",
                'Para não misturar arquivos, nada foi baixado. Escolha uma pasta nova (ou vazia).'
            )
        }
    }
    Conferir-Branch-Remota -Url $Repositorio
    Etapa 'Baixando o projeto (git clone)'
    Escrever "      Destino: $Destino"
    Escrever '      Pode levar alguns minutos. Se o Git pedir login no GitHub, entre com a conta que tem acesso.'
    $r = Executar-Git -Argumentos @('clone', '--branch', $Branch, '--', $Repositorio, $Destino)
    if ($r.Codigo -ne 0) { Falha-Git 'baixar o projeto' $r }
    if ((Branch-Atual $Destino) -ne $Branch) {
        Parar @("O projeto foi baixado em $Destino, mas não ficou na branch $Branch. Rode o .bat de novo para conferir.") -Codigo 2 -Erro
    }
    Mostrar-Resultado $Destino 'Projeto baixado.'
    Escrever '      Para atualizar depois, use o baixar-ou-atualizar.bat que veio dentro dessa pasta.'
    Oferecer-Abrir $Destino
}

function Principal {
    Etapa 'AlterLife Studio - baixar ou atualizar'
    Escrever "      Repositório: $(Ocultar-Credenciais $Repositorio) (privado)"
    Escrever "      Branch da entrega: $Branch"
    Escrever '      (para mudar a branch, abra este .bat no Bloco de Notas e edite a linha ALTERLIFE_BRANCH)'
    if (-not $Branch) { Parar @('A branch da entrega não está configurada (linha ALTERLIFE_BRANCH no início do .bat).') }
    if ((-not $ArquivoBat) -or (-not (Test-Path -LiteralPath $ArquivoBat -PathType Leaf))) {
        Parar @('Rode o atualizador pelo arquivo baixar-ou-atualizar.bat (dois cliques nele).')
    }
    Etapa 'Conferindo o Git'
    Exigir-Git
    if ((Executar-Git -Argumentos @('check-ref-format', '--branch', $Branch)).Codigo -ne 0) {
        Parar @("'$Branch' não é um nome de branch válido. Corrija a linha ALTERLIFE_BRANCH no início do .bat.")
    }
    $pastaDoBat = Split-Path -Parent ([IO.Path]::GetFullPath($ArquivoBat))

    # Dentro da cópia do projeto: atualiza essa cópia, sem criar outra pasta.
    $raiz = Raiz-Git $pastaDoBat
    if ($raiz -and (Test-Copia-Do-Projeto $raiz)) {
        Ok "Este .bat está dentro da cópia do projeto em $raiz."
        Atualizar $raiz
        return
    }
    if ($raiz -and (Parece-O-Projeto $raiz)) {
        $origem = Ocultar-Credenciais (Origem $raiz)
        if (-not $origem) { $origem = '(nenhuma origem chamada origin)' }
        Parar @(
            "Este .bat está numa cópia do AlterLife Studio em $raiz, mas ela não vem do repositório oficial:",
            "    origem desta cópia: $origem",
            "    repositório oficial: $Repositorio",
            'Para não misturar cópias, nada foi feito. Se esta cópia veio de outro lugar e você quer passar a',
            'atualizá-la pelo .bat, baixe uma cópia nova: mova este .bat para uma pasta fora dela e rode-o de lá;',
            'depois, com o estúdio fechado, copie data\alterlife e o alterlife.toml (se existir) para a cópia nova.'
        )
    }
    if (Parece-O-Projeto $pastaDoBat) {
        Parar (@("A pasta $pastaDoBat tem os arquivos do AlterLife Studio, mas sem o Git (por exemplo, baixada como ZIP).") + (Ajuda-Copia-Sem-Git))
    }
    if ($raiz) { Aviso "Este .bat está dentro de outra pasta do Git ($raiz), que não é o AlterLife Studio." }

    # Baixado sozinho: reconhece uma cópia ao lado dele antes de oferecer baixar outra.
    $sugerida = Join-Path $pastaDoBat 'alterlife-studio'
    $vizinhas = @(Copias-Vizinhas $pastaDoBat)
    $naSugerida = @($vizinhas | Where-Object { Mesma-Pasta $_ $sugerida })
    if ($naSugerida.Count -gt 0) {
        Ok "Encontrei o projeto em $($naSugerida[0]): vou atualizar essa cópia (não baixo outra)."
        Atualizar $naSugerida[0]
        return
    }
    if ($vizinhas.Count -eq 1) {
        Aviso "Encontrei uma cópia do projeto em $($vizinhas[0])."
        if (Confirmar 'Atualizar essa cópia (em vez de baixar outra)?' $true) {
            Atualizar $vizinhas[0]
            return
        }
    }
    Baixar-Ou-Reconhecer (Escolher-Destino $pastaDoBat)
}

# ------------------------------------------------------------------ execução

$codigoFinal = 0
try {
    try {
        # Acentos certos na janela e nas mensagens do Git, que chegam em UTF-8. A entrada só muda quando vem
        # redirecionada (testes automatizados); digitando na janela, o PowerShell já lê Unicode.
        [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
        if ([Console]::IsInputRedirected) { [Console]::InputEncoding = New-Object System.Text.UTF8Encoding $false }
    } catch {
        $null = $_  # sem console de verdade: segue com a codificação padrão
    }
    $env:LC_ALL = 'C'   # mensagens do Git em inglês: o diagnóstico de rede e acesso depende delas
    $env:LANG = 'C'
    Principal | Out-Null
    $codigoFinal = $Estado.Codigo
} catch {
    if ("$_" -eq $Parada) {
        $codigoFinal = $Estado.Codigo
    } else {
        Escrever ''
        Escrever ('Erro inesperado: ' + (Ocultar-Credenciais $_.Exception.Message)) 'Red'
        Escrever 'O atualizador parou aqui. Copie esta mensagem para quem cuida do projeto.' 'Red'
        $codigoFinal = 1
    }
} finally {
    Escrever ''
    if ($codigoFinal -eq 0) {
        Escrever 'Concluído.' 'Green'
    } else {
        Escrever "Não concluído (código $codigoFinal). Leia as mensagens acima." 'Yellow'
    }
    if (-not $env:ALTERLIFE_SEM_PAUSA) {
        Write-Host 'Pressione Enter para fechar esta janela.'
        [void](Read-Host)
    }
}
exit $codigoFinal
