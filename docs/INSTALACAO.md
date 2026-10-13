# Instalar o Dramatika Studio num computador novo (Windows)

Guia para quem vai instalar o estúdio do zero, num computador que nunca o teve. O passo a passo de uso, a
configuração e os problemas comuns estão em [`OPERACAO.md`](OPERACAO.md).

> **Situação deste guia:** o perfil básico foi instalado num clone local novo da `main` **1ff9cc7** no
> Windows de desenvolvimento (Python 3.13.12, Node 24.14.1). HTTP TCP real em **8795** comprovou dados novos,
> criação de projeto e abertura de 24 páginas no Edge headless/mudo. Isso não certifica Windows sem pré-requisitos,
> perfil completo, ferramentas externas, contas ou GitHub privado. O roteiro isolado não inicia serviços de produção.

## 0. Instalação completa em dois cliques (entrega de 13/10)

O clone traz **tudo o que o estúdio usa**: o código do estúdio, a extensão, o **TVideo** e o **vTower** (em
`ferramentas\`, sem ambientes nem dados pessoais) e as versões travadas de cada ambiente.

1. Baixe o projeto (seção 3).
2. Dê dois cliques em **`instalar-tudo.bat`**, na raiz da cópia. Ele instala pelo `winget` só o que faltar (Git,
   Python 3.13 e 3.11, Node.js LTS, FFmpeg Gyan), cria os ambientes do TVideo e do vTower com as versões travadas,
   baixa o modelo Whisper `base` e a galeria de referência (Release `galeria-fenaky`, ~1,1 GB, com o login do
   GitHub que o Git já usa; vai para `referencias\fenaky`), instala o motor de voz local (Chatterbox e vozes do Edge; com placa NVIDIA, torch
   com CUDA), prepara o estúdio e abre a página de extensões. Precisa de internet e de uns 8 GB livres.
3. Rodar de novo só completa o que faltou. Opções: `-SemVozLocal`, `-SemModelo`, `-SemExtensao`, `-SemWinget`,
   `-SemGaleria` e `-ComInfluencersFenaky`. Depois, em Influencers › galeria de vídeos de movimento,
   *Importar conjunto Fenaky*.
5. **Vídeos de referência e os 100 influencers do Fenaky:** dois cliques em **`baixar-galeria-e-influencers.bat`**
   (raiz da cópia). Baixa do Release `galeria-fenaky` a galeria (`referencias\fenaky`, se ainda não veio) e os 100
   influencers (`referencias\influencers-fenaky\influencers`, uma pasta por influencer). À mão: baixe os dois `.zip`
   em <https://github.com/Coletex-AI/alterlife-studio/releases/tag/galeria-fenaky> e extraia nessas pastas.
4. Abra com `scripts\iniciar.cmd`; em **Ajustes › Ferramentas locais**, *Verificar as ferramentas* deve mostrar
   TVideo, vTower e FFmpeg prontos. A extensão é um clique seu: siga `extensao\LEIA-ME.md`.

As seções abaixo descrevem as mesmas camadas, para instalar à mão ou entender uma falha.

Os nomes internos continuam `alterlife` (pasta `alterlife-studio`, arquivo `alterlife.toml`, extensão "AlterLife
Flow"); o produto é o **Dramatika Studio**.

## 1. Dois perfis

| Perfil | Para quê | O que precisa |
|---|---|---|
| **Completo** (a instalação pretendida) | Usar tudo: revisar, analisar vídeo com transcrição, importar por link, montar a prévia, a fila de imagens no Flow e, se quiser, um agente pelo MCP | Tudo da seção 2 |
| **Básico** (só para diagnóstico) | Conferir que o estúdio em si abre e funciona antes de acrescentar as integrações. **Não substitui o completo** | Python, Node.js, navegador |

Monte o completo por camadas: primeiro o básico (seções 3 e 4), depois FFmpeg, TVideo, vTower, extensão e, se
quiser, o MCP (seção 5). Assim, se algo falhar, fica claro em qual camada.

## 2. O que instalar

| Programa | Obrigatório? | Versão recomendada | De onde |
|---|---|---|---|
| Windows 10 ou 11 com Windows PowerShell 5.1 | sim | — | já vem no Windows |
| Python | sim | **3.14** (o script aceita 3.11 a 3.14) | [python.org](https://www.python.org/downloads/windows/) (marque *Add python.exe to PATH*) ou `winget install Python.Python.3.14` |
| Node.js | sim (compila a interface) | **24 LTS** (compatíveis: 22.13–22.x, 24.x ou 26+) | [nodejs.org](https://nodejs.org/) ou `winget install OpenJS.NodeJS.LTS` |
| Edge ou Chrome | sim | 116 ou mais novo; a extensão foi testada no Edge | já instalado |
| Git para Windows, com o Git Credential Manager | para baixar e atualizar pelo `baixar-ou-atualizar.bat` | — | [git-scm.com](https://git-scm.com/download/win) ou `winget install --id Git.Git -e` |
| FFmpeg (com o `ffprobe` na mesma pasta) | perfil completo | uma versão com os codificadores `libx264`, `aac`, `libvpx-vp9` e `libopus` | builds para Windows listados em [ffmpeg.org/download](https://ffmpeg.org/download.html) ou `winget install Gyan.FFmpeg` |
| TVideo | perfil completo (transcrição) | vem no clone, em `ferramentas\tvideo` (Python 3.13) | seção 5.2 |
| vTower | perfil completo (importar por link) | vem no clone, em `ferramentas\vtower` (Python 3.13) | seção 5.3 |
| Motor de voz local | vozes do Edge e Chatterbox na página Vozes | Python **3.11**; instalado pelo `instalar-tudo.bat` | `scripts\vozes\instalar-motor-voz.ps1` |
| Extensão AlterLife Flow | perfil completo (fila de imagens no Flow) | a pasta `extensao\alterlife-flow` desta mesma cópia | seção 5.4 |
| Cliente MCP (ex.: Claude Code) | opcional | — | instalação e conta **suas** (seção 5.5) |
| CapCut | opcional (montagem final à mão) | — | instalação sua |

Os IDs do `winget` acima não foram conferidos contra o catálogo atual (o `Python.Python.3.14` segue o padrão dos IDs
`Python.Python.3.x`); o ensaio confere o que cada um instala.

**Python 3.15:** as dependências travadas do estúdio ainda não têm pacotes prontos para ele. Se só o 3.15 estiver
instalado, o `start.ps1` para e pede o 3.14. As duas versões podem conviver; o script procura o 3.14 primeiro.

**Node.js 20, 23 e 25:** fora das versões aceitas pelo `package.json`. Use o 24 LTS (ou 22.13–22.x / 26+).

**Para que serve o FFmpeg:** abrir e revisar projetos funciona sem ele. Ele é necessário para **analisar vídeo**
(imagens, áudio, frames), gerar a **cópia de compatibilidade** quando o navegador não toca o vídeo, montar a
**prévia MP4** e o áudio do **pacote CapCut**.

Depois de instalar, **abra um terminal novo** (o PATH só é atualizado nas janelas novas).

## 3. Obter o estúdio

- **Pelo repositório privado** (recomendado, porque permite atualizar): siga a seção 1 do
  [`OPERACAO.md`](OPERACAO.md#1-baixar-e-atualizar-o-projeto). O `baixar-ou-atualizar.bat` baixa a branch `main`.
- **Por um pacote .zip:** extraia numa pasta sua (ex.: `%USERPROFILE%\Dramatika\alterlife-studio`). Um .zip não se
  atualiza pelo `.bat`; para atualizar, passe a usar uma cópia baixada pelo Git.

Evite deixar os dados numa pasta sincronizada pelo OneDrive (seção 6).

## 4. Primeiro uso (perfil básico)

1. Dê dois cliques em `scripts\iniciar.cmd`.
2. Na primeira vez, o script cria `backend\.venv`, instala as dependências travadas com hash
   (`backend\requirements.lock`), roda `npm ci` e compila a interface. Só esse passo precisa de internet.
3. O navegador abre em `http://127.0.0.1:8742`. A tela **Séries** começa sem projetos; em
   **Criar → Novo projeto (história ou adaptação)**, o piloto (`pacote\piloto`) aparece para importar.
4. Abra **Ajustes**: ele mostra a pasta de dados, o FFmpeg e as ferramentas locais. Ferramentas do perfil
   completo podem aparecer como não encontradas; não impedem abrir o básico.
5. Para encerrar, use **Ctrl+C** na janela do script.

Os dados ficam em `data\alterlife\` dentro da cópia, criados vazios na primeira execução.

### 4.1 Instalação manual isolada (sem `start.ps1`)

Use este caminho para colaboradores conferirem um clone com dados novos, sem importar piloto, conectar Flow,
iniciar atendente ou usar contas. É o equivalente manual documentado do servidor, não uma validação de `start.ps1`.
Os comandos são para **PowerShell**, na pasta acima do clone. Não use `iniciar.cmd`, `ligar-tudo.ps1` ou
botões **Religar** neste ensaio. Não copie `alterlife.toml`, bancos, mídia ou ambientes de outra instalação.

Troque `<origem-local-autorizada>` pelo caminho do repositório local fornecido pelo dono. Nenhum destino remoto,
conta ou publicação é criado. Use uma pasta de clone que ainda não exista, fora de pastas sincronizadas.

```powershell
git clone --no-hardlinks --single-branch --branch main "<origem-local-autorizada>" dramatika-ensaio
if ($LASTEXITCODE -ne 0) { throw 'Falha no clone; não prossiga.' }
Set-Location dramatika-ensaio
git rev-parse HEAD # registre o commit; a prova P65 usou 1ff9cc75aeee284ba235e539009f7c3a7034b2cb
python -m venv backend\.venv
if ($LASTEXITCODE -ne 0) { throw 'Falha ao criar venv; não prossiga.' }
& .\backend\.venv\Scripts\python.exe -m pip install --require-hashes -r backend\requirements.lock
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar o backend; não prossiga.' }
& .\backend\.venv\Scripts\python.exe -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependências inconsistentes; não prossiga.' }
Push-Location frontend
try {
    npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw 'Falha no npm ci; não prossiga.' }
    npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'Falha no build; não prossiga.' }
} finally {
    Pop-Location
}
```

O aviso de chunk JavaScript maior que 500 kB não é falha de instalação; registre-o sem ocultar.
Downloads de dependências podem aproveitar os caches de pip/npm; venv, `node_modules` e build são novos.
Não é necessário `pip install -e`: `PYTHONPATH` fornece o código; só o lock instala dependências.

Na primeira janela, ainda na raiz do clone:

```powershell
$env:PYTHONPATH = Join-Path $PWD 'backend\src'
$env:PYTHONUTF8 = '1'
$env:ALTERLIFE_DATA_DIR = Join-Path $PWD 'data\ensaio-vazio'
$env:ALTERLIFE_INSPECTION_DIR = Join-Path $env:ALTERLIFE_DATA_DIR 'inspecao-flow'
$env:ALTERLIFE_LABORATORY_DB = Join-Path $env:ALTERLIFE_DATA_DIR 'laboratorio.sqlite3'
$env:ALTERLIFE_WORKSPACE_ROOT = "$PWD"
$env:ALTERLIFE_REVIEWER_KIND = 'human'
if (Test-Path $env:ALTERLIFE_DATA_DIR) { throw 'A pasta de dados já existe; use outro clone novo.' }
if (Test-Path 'alterlife.toml') { throw 'Não use configuração de outra instalação.' }
if (Get-NetTCPConnection -State Listen -LocalPort 8795 -ErrorAction SilentlyContinue) {
    throw '8795 ocupada; não pare nem use o serviço alheio.'
}
& .\backend\.venv\Scripts\python.exe -m alterlife --host 127.0.0.1 --port 8795
```

Mantenha essa janela aberta. Uma única instância serve a interface compilada, sem Vite, atendente ou instância
agente. Porta ocupada: aguarde liberação pelo dono; não troque silenciosamente a porta. A pasta de dados deve
estar ausente **antes** de iniciar; banco SQLite e migrações são criados pela aplicação.

### 4.2 Smoke TCP e páginas para colaboradores

Abra outra janela PowerShell **na raiz do mesmo clone**. Não é necessário repetir as variáveis: esta janela
é só cliente HTTP do servidor já isolado. Execute uma vez, antes de criar qualquer projeto:

```powershell
$base = 'http://127.0.0.1:8795'
$initialPage = Invoke-WebRequest -UseBasicParsing "$base/"
if ($initialPage.StatusCode -ne 200) { throw 'Página inicial indisponível.' }
$projects = Invoke-RestMethod "$base/api/projects"
if ($projects.Count -ne 0) { throw 'O ensaio não começou sem projetos.' }
$diag = Invoke-RestMethod "$base/api/diagnostics"
$expected = Join-Path $PWD 'data\ensaio-vazio'
if ($diag.data_dir -ne $expected -or $diag.port -ne 8795 -or -not $diag.frontend_built) {
    throw 'Servidor não pertence a esta instalação isolada.'
}
$project = Invoke-RestMethod -Method Post -Uri "$base/api/projects" -ContentType 'application/json; charset=utf-8' `
    -Body '{"name":"P65 colaborador TCP","language":"pt-BR","aspect_ratio":"9:16"}'
$persisted = Invoke-RestMethod "$base/api/projects"
if ($persisted.Count -ne 1 -or $persisted[0].id -ne $project.id) { throw 'Projeto não persistiu.' }
$project.id # registre junto dos tempos e do diagnóstico
```

No navegador, abra `http://127.0.0.1:8795/#/`: o projeto deve aparecer. Confira **Influencers**, **Para aprovar**,
**Publicação**, **Laboratório**, **Flow** e **Ajustes**; no projeto, **Roteiro**, **Biblioteca**, **Cenas**,
**Prompts** e **Montagem**. Recarregue para conferir persistência. **Flow desconectado**, Biblioteca vazia,
ausência de cenas/vídeo e ferramentas opcionais ausentes são estados esperados, não falhas de instalação.
Montagem/Edição consultam `timeline`/`editing`; no projeto vazio respondem **422 `no_media`**.
Isso não autoriza ignorar outros 4xx/5xx nem iniciar geração para fazer o smoke passar.
O Laboratório sem banco anterior cria seu banco isolado e apresenta o catálogo distribuído no código;
“dados novos” significa sem banco/projetos pessoais, não catálogo vazio.

Para conferir as páginas automaticamente com o Edge instalado, **headless e mudo**, use o Playwright já instalado
pelo `npm ci` (não precisa baixar Chromium). Na mesma segunda janela, onde `$project` ainda está definido:

```powershell
$env:P65_PROJECT_ID = $project.id
$previousOutputEncoding = $OutputEncoding
$OutputEncoding = New-Object System.Text.UTF8Encoding # PowerShell 5.1: preservar acentos no stdin do Node
Push-Location frontend
try {
@'
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true, args: ["--mute-audio"] });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    const errors = [];
    page.on("pageerror", e => errors.push(String(e)));
    const id = process.env.P65_PROJECT_ID;
    if (!/^[0-9a-f-]{36}$/i.test(id || "")) throw new Error("Execute primeiro o bloco HTTP, na mesma janela.");
    const routes = [["#/", "Séries"], ["#/influencers", "Influencers"], ["#/para-aprovar", "Para aprovar"],
      ["#/publicacao", "Publicação"], ["#/laboratorio", "Laboratório"], ["#/flow", "Flow"], ["#/ambiente", "Ajustes"],
      [`#/projeto/${id}`, "Estúdio"], [`#/projeto/${id}/biblioteca`, "Biblioteca"], [`#/projeto/${id}/prompts`, "Prompts"]];
    for (const [hash, title] of routes) {
      await page.goto(`http://127.0.0.1:8795/${hash}`);
      await page.waitForFunction(title => document.title === `${title} · Dramatika Studio`, title);
      await page.locator("#conteudo h1, #conteudo h2").first().waitFor({ state: "visible" });
      console.log(hash, await page.title());
    }
    if (errors.length) throw new Error(errors.join("\\n"));
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
'@ | node.exe
    if ($LASTEXITCODE -ne 0) { throw 'Falha no smoke headless.' }
} finally {
    Pop-Location
    $OutputEncoding = $previousOutputEncoding
    Remove-Item Env:P65_PROJECT_ID -ErrorAction SilentlyContinue
}
```

Registre commit, versões, tempo por comando, respostas HTTP e capturas. Esse smoke prova abertura e persistência,
não certifica as integrações. Não importe vídeo/piloto, aprove cadastro, crie cena, vincule extensão, clique
**Iniciar**, **Ler caixa**, **Religar**, solicite agente ou envie algo ao provedor.
Encerre **somente o servidor desse ensaio** com Ctrl+C na primeira janela; confira que 8795 deixou de escutar.
Volte à pasta acima do clone e apague **somente o clone temporário que você criou**, incluindo os dados sintéticos,
depois de salvar as evidências fora dele. Nunca aplique essa limpeza à instalação de uso.


## 5. Completar a instalação

### 5.1 FFmpeg

Instale (seção 2) e confira em **Ambiente** a versão e os quatro codificadores (`libx264`, `aac`, `libvpx-vp9`,
`libopus`) marcados como presentes. Se houver mais de um FFmpeg no computador, o estúdio usa o primeiro do PATH;
para fixar um, informe `[ferramentas] ffmpeg` no `alterlife.toml`.

O FFmpeg não vem no pacote. Os builds com `libx264` são GPL, e quem redistribui o binário precisa oferecer o
código-fonte correspondente. Instalando da fonte oficial, essa obrigação fica com quem publica o build.

### 5.2 TVideo (transcrição)

O TVideo é de Coletex e **vem neste clone**, em `ferramentas\tvideo` (só o código; sem ambiente, dados nem
modelos). O estúdio procura primeiro uma pasta `Tvideo` na Área de Trabalho (instalações antigas) e depois a do
clone; `[ferramentas] tvideo` no `alterlife.toml` fixa outra.

1. O `instalar-tudo.bat` já faz os passos 2 e 4.
2. À mão, dentro de `ferramentas\tvideo`: `py -3.13 -m venv .venv`, depois
   `.venv\Scripts\python -m pip install -r requisitos-travados.txt` e
   `.venv\Scripts\python -m pip install --no-deps -e .`.
3. O README do TVideo lista também o **Ollama** como pré-requisito. Ainda não foi verificado se a transcrição usada
   pelo estúdio depende dele; instale-o se o diagnóstico ou a transcrição pedirem.
4. O modelo Whisper é obtido **pelo próprio TVideo**, conforme a configuração dele (o perfil básico usa o `base`,
   ≈ 142 MB). O estúdio nunca baixa modelos: ele só procura o modelo na pasta do TVideo, em
   `%USERPROFILE%\.cache\whisper`, no cache do Hugging Face ou em `[ferramentas] tvideo_pasta_modelos`.
5. Em **Ambiente › Ferramentas locais**, clique em *Verificar as ferramentas*. Devem aparecer a função
   `transcribe_audio`, o Python da `.venv`, o modelo encontrado e o perfil básico utilizável.

### 5.3 vTower (importar por link público)

O vTower é de Coletex e **vem neste clone**, em `ferramentas\vtower` (os arquivos versionados dele; sem
ambiente, banco, arquivos baixados, cookies nem as anotações de acesso). A busca segue a mesma ordem do TVideo.

1. O `instalar-tudo.bat` já faz o passo 2.
2. À mão, dentro de `ferramentas\vtower`: `py -3.13 -m venv .venv`, depois
   `.venv\Scripts\python -m pip install -r requisitos-travados.txt` e
   `.venv\Scripts\python -m pip install --no-deps -e .`. O `yt-dlp` usa o Node.js já instalado para o YouTube.
3. Em **Ambiente › Ferramentas locais**, confira a função `vtower.downloader.baixar` com `cookiefile`.
4. O estúdio **sempre** passa um arquivo de cookies vazio e nunca usa a sessão de nenhum site. Se a plataforma pedir
   login, a tarefa para e explica. Use só links que você tem direito de baixar.

### 5.4 Extensão AlterLife Flow

É uma versão própria do estúdio, derivada da ELTON FLOW 1.5.3; o crédito ao original está no
[`extensao/LEIA-ME.md`](../extensao/LEIA-ME.md). Use **sempre a pasta da mesma cópia** do estúdio, para que as
versões combinem.

1. `scripts\extensao-flow.ps1 -Navegador edge` mostra o caminho da pasta e abre a página de extensões.
2. Ligue o **Modo de desenvolvedor**, clique em **Carregar descompactada** e escolha `extensao\alterlife-flow`.
3. Vincule pelo código de 4 letras (passo a passo no `extensao/LEIA-ME.md`).
4. A fila no Flow usa a **sua** conta do Google Flow, e cada envio gasta os **seus** créditos.

### 5.5 Agente pelo MCP (opcional)

`scripts\mcp-config.ps1` imprime os comandos para ligar um agente ao estúdio ([`MCP.md`](MCP.md)). É preciso ter o
cliente instalado e entrar com a **sua** conta nele. Foi testado com o Claude Code; Codex e Claude Desktop estão
marcados como não testados.

## 6. Configuração

Tudo é opcional. Para mudar algo, copie `alterlife.example.toml` para `alterlife.toml` e ajuste (detalhes na
seção 6 do [`OPERACAO.md`](OPERACAO.md#6-configuração)). Caminhos aceitam `~` e variáveis como `%USERPROFILE%`.
Se a sua Área de Trabalho for sincronizada pelo OneDrive, prefira uma pasta de dados fora dela, por exemplo
`[dados] diretorio = '~\AppData\Local\DramatikaStudio'`.

As inspeções da tela do Flow mandadas pela extensão ficam em `data\alterlife\inspecao-flow\`, ou em
`ALTERLIFE_INSPECTION_DIR`, se essa variável estiver definida.

## 7. O que não vem incluído, e por quê

| Item | Por quê | Como obter |
|---|---|---|
| Python, Node.js, Git, FFmpeg | programas de terceiros, instalados da fonte oficial pelo `instalar-tudo.bat` (winget); ambientes copiados de outra máquina levam caminhos e versões dela | seção 0 |
| `backend\.venv`, `frontend\node_modules`, `frontend\dist` e os `.venv` de `ferramentas\` | gerados na sua máquina a partir dos arquivos travados | `instalar-tudo.bat` |
| Modelo Whisper e pesos do Chatterbox | grandes; baixados do Hugging Face na instalação (`base`) ou na primeira voz (Chatterbox) | seção 0 |
| Caches, cookies, bancos e anotações de acesso do TVideo e do vTower | pessoais de quem já os usava | ficam fora |
| Vozes do ELTON-VOICE e o conjunto Fenaky | mídia de terceiros na máquina de Coletex; opcionais | Vozes › importar; `[importacao] fenaky` |
| Banco, projetos, backups e `alterlife.toml` de outra pessoa | dados pessoais | começam vazios |
| Contas e sessões (GitHub, Google Flow, agentes) | cada pessoa entra com a própria | login próprio |

## 8. Atualizar

Feche o estúdio e rode o `baixar-ou-atualizar.bat` da cópia. Ele avança só por fast-forward na branch `main` e
preserva `data\alterlife`, o `alterlife.toml` e os arquivos fora do Git. Depois, `scripts\iniciar.cmd` reinstala o
que mudou. Na extensão, clique em **Recarregar** em `edge://extensions`.

Uma cópia antiga, ainda na branch `claude/brave-fermat-zuqffm`, recebe do `.bat` novo o pedido de troca para a
`main` e só troca com a sua confirmação.

## 9. Ensaio num Windows limpo (planejado, ainda não executado)

O ensaio é feito num Windows sem os programas, os dados nem as contas de Coletex. Ele monta o perfil completo por
camadas: básico, FFmpeg, TVideo, vTower e extensão, com o MCP no fim, se o usuário do ensaio quiser.

- O passo do **MCP** é **opcional** e usa a conta do próprio usuário do ensaio no cliente (por exemplo, o Claude
  Code). Nenhuma conta de Coletex entra no ensaio.
- O **Google Flow** fica fora do ensaio: a extensão é instalada e vinculada, mas nada é enviado e nenhum crédito é
  gasto.
