# Instalar o Dramatika Studio num computador novo (Windows)

Guia para quem vai instalar o estúdio do zero, num computador que nunca o teve. O passo a passo de uso, a
configuração e os problemas comuns estão em [`OPERACAO.md`](OPERACAO.md).

> **Situação deste guia:** o perfil básico foi instalado num clone novo da INT10 no Windows de desenvolvimento
> (Python 3.13.12, Node 24.14.1), sem copiar dados. Isso não certifica outro computador, ferramentas externas,
> contas ou distribuição privada. O roteiro isolado abaixo não usa o inicializador nem serviços de produção.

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
| Node.js | sim (compila a interface) | **24 LTS** (o script aceita 22.13 ou mais novo) | [nodejs.org](https://nodejs.org/) ou `winget install OpenJS.NodeJS.LTS` |
| Edge ou Chrome | sim | 116 ou mais novo; a extensão foi testada no Edge | já instalado |
| Git para Windows, com o Git Credential Manager | para baixar e atualizar pelo `baixar-ou-atualizar.bat` | — | [git-scm.com](https://git-scm.com/download/win) ou `winget install --id Git.Git -e` |
| FFmpeg (com o `ffprobe` na mesma pasta) | perfil completo | uma versão com os codificadores `libx264`, `aac`, `libvpx-vp9` e `libopus` | builds para Windows listados em [ffmpeg.org/download](https://ffmpeg.org/download.html) ou `winget install Gyan.FFmpeg` |
| TVideo | perfil completo (transcrição) | a cópia que vem com a entrega | seção 5.2 |
| vTower | perfil completo (importar por link) | a cópia que vem com a entrega | seção 5.3 |
| Extensão AlterLife Flow | perfil completo (fila de imagens no Flow) | a pasta `extensao\alterlife-flow` desta mesma cópia | seção 5.4 |
| Cliente MCP (ex.: Claude Code) | opcional | — | instalação e conta **suas** (seção 5.5) |
| CapCut | opcional (montagem final à mão) | — | instalação sua |

Os IDs do `winget` acima não foram conferidos contra o catálogo atual (o `Python.Python.3.14` segue o padrão dos IDs
`Python.Python.3.x`); o ensaio confere o que cada um instala.

**Python 3.15:** as dependências travadas do estúdio ainda não têm pacotes prontos para ele. Se só o 3.15 estiver
instalado, o `start.ps1` para e pede o 3.14. As duas versões podem conviver; o script procura o 3.14 primeiro.

**Node.js 20:** fora de suporte e abaixo do que as dependências da interface pedem. Use o 24 LTS (ou 22.13+).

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
3. O navegador abre em `http://127.0.0.1:8742`. A tela **Projetos** começa vazia; o piloto que vem junto
   (`pacote\piloto`) aparece para importar.
4. Abra **Ambiente**: ele mostra a pasta de dados, o FFmpeg e as ferramentas locais (por enquanto "não
   encontradas", com o próximo passo de cada uma).
5. Para encerrar, use **Ctrl+C** na janela do script.

Os dados ficam em `data\alterlife\` dentro da cópia, criados vazios na primeira execução.

### 4.1 Instalação manual isolada (sem `start.ps1`)

Use este caminho para ensaiar o repositório com dados vazios, sem piloto, Flow, atendente ou contas.
Os comandos são para **PowerShell**, a partir da raiz do clone. Não use `iniciar.cmd`: ele chama o
inicializador normal. Não copie `alterlife.toml`, bancos, mídia ou ambientes de outra instalação.

```powershell
git clone --single-branch --branch claude/integracao-1110b <origem-autorizada> dramatika-ensaio
Set-Location dramatika-ensaio
python -m venv backend\.venv
& .\backend\.venv\Scripts\python.exe -m pip install --require-hashes -r backend\requirements.lock
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar o backend; não prossiga.' }
Push-Location frontend
npm.cmd ci
if ($LASTEXITCODE -ne 0) { throw 'Falha no npm ci; não prossiga.' }
npm.cmd run build
if ($LASTEXITCODE -ne 0) { throw 'Falha no build; não prossiga.' }
Pop-Location
$env:PYTHONPATH = Join-Path $PWD 'backend\src'
$env:PYTHONUTF8 = '1'
$env:ALTERLIFE_DATA_DIR = Join-Path $PWD 'data\ensaio-vazio'
$env:ALTERLIFE_INSPECTION_DIR = Join-Path $env:ALTERLIFE_DATA_DIR 'inspecao-flow'
$env:ALTERLIFE_LABORATORY_DB = Join-Path $env:ALTERLIFE_DATA_DIR 'laboratorio.sqlite3'
$env:ALTERLIFE_WORKSPACE_ROOT = "$PWD"
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
  Where-Object { $_.LocalPort -in 8797,8796 }
```

**Se aparecer um serviço em 8797/8796, não o pare nem execute o smoke contra ele:** pertence a outro
ensaio e não prova instalação limpa. Aguarde liberação pelo dono. Não troque silenciosamente as portas.
Antes da primeira execução, `data\ensaio-vazio` não deve existir. As variáveis devem ser iguais nas duas
janelas; repita o bloco de variáveis na segunda, aberta na mesma raiz do clone.

```powershell
# Primeira janela: instância humana de ensaio; manter aberta.
$env:ALTERLIFE_REVIEWER_KIND = 'human'
& .\backend\.venv\Scripts\python.exe -m alterlife --host 127.0.0.1 --port 8797
# Segunda janela: instância agente, nos mesmos dados temporários; manter aberta.
$env:ALTERLIFE_REVIEWER_KIND = 'agent'
$env:ALTERLIFE_REVIEWER = 'executor-ensaio'
& .\backend\.venv\Scripts\python.exe -m alterlife --host 127.0.0.1 --port 8796
```

Não é necessário `pip install -e`: `PYTHONPATH` fornece o código; só o lock instala dependências.
As duas instâncias servem a interface compilada, sem Vite e sem inicialização automática do atendente.
Abra `http://127.0.0.1:8797`: crie um projeto vazio, abra a Biblioteca e cadastre um adulto fictício
em rascunho; recarregue para conferir persistência. Abra Flow e a fila: sem extensão vinculada e sem envio.
Para provar a criação da fila local, aprove **somente o cadastro sintético desse ensaio** na instância humana,
monte o pacote da Biblioteca e crie sua fila ×1. Ela deve ficar **pronta (nada enviado)**, com zero tentativas
e resultados. Não clique em **Iniciar** ou **Ler caixa**, não conecte extensão e não use cadastro/dados reais.
Em `8796/api/reviewer`, confira o tipo agente e a mesma pasta de dados em `/api/diagnostics`.
Registre respostas, capturas, revisões e versão do clone. Encerre **somente estes processos** com Ctrl+C.

Escopo dessa prova: abertura, projeto, Biblioteca e criação local da fila sem envio. Iniciar geração,
transcrever, importar por link, instalar ferramentas e certificar o Google Flow são provas distintas.

## 5. Completar a instalação

### 5.1 FFmpeg

Instale (seção 2) e confira em **Ambiente** a versão e os quatro codificadores (`libx264`, `aac`, `libvpx-vp9`,
`libopus`) marcados como presentes. Se houver mais de um FFmpeg no computador, o estúdio usa o primeiro do PATH;
para fixar um, informe `[ferramentas] ffmpeg` no `alterlife.toml`.

O FFmpeg não vem no pacote. Os builds com `libx264` são GPL, e quem redistribui o binário precisa oferecer o
código-fonte correspondente. Instalando da fonte oficial, essa obrigação fica com quem publica o build.

### 5.2 TVideo (transcrição)

O TVideo é de Coletex e **não está neste clone**. A entrega completa precisa fornecer separadamente uma
cópia limpa do código, sem ambiente virtual, caches, configurações pessoais ou modelos.

1. Coloque a pasta com o nome `Tvideo` na sua Área de Trabalho (o estúdio procura lá sozinho) ou em outro lugar,
   informando `[ferramentas] tvideo` no `alterlife.toml`.
2. Dentro dela, num terminal: `py -3.14 -m venv .venv` e depois `.venv\Scripts\python -m pip install -e .`.
3. O README do TVideo lista também o **Ollama** como pré-requisito. Ainda não foi verificado se a transcrição usada
   pelo estúdio depende dele; instale-o se o diagnóstico ou a transcrição pedirem.
4. O modelo Whisper é obtido **pelo próprio TVideo**, conforme a configuração dele (o perfil básico usa o `base`,
   ≈ 142 MB). O estúdio nunca baixa modelos: ele só procura o modelo na pasta do TVideo, em
   `%USERPROFILE%\.cache\whisper`, no cache do Hugging Face ou em `[ferramentas] tvideo_pasta_modelos`.
5. Em **Ambiente › Ferramentas locais**, clique em *Verificar as ferramentas*. Devem aparecer a função
   `transcribe_audio`, o Python da `.venv`, o modelo encontrado e o perfil básico utilizável.

### 5.3 vTower (importar por link público)

O vTower é de Coletex e **não está neste clone**. A entrega completa precisa fornecer separadamente uma
cópia limpa do código, sem ambiente virtual, banco, arquivos baixados ou cookies.

1. Coloque a pasta com o nome `vtower` na sua Área de Trabalho ou informe `[ferramentas] vtower`.
2. Dentro dela: `py -3.14 -m venv .venv` e `.venv\Scripts\python -m pip install -e .` (instala o `yt-dlp` e as
   demais dependências declaradas no `pyproject.toml` dele).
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
| Python, Node.js, Git, FFmpeg | programas de terceiros, instalados da fonte oficial; ambientes copiados de outra máquina levam caminhos e versões dela | seção 2 |
| `backend\.venv`, `frontend\node_modules`, `frontend\dist` | gerados na sua máquina a partir dos arquivos travados | `scripts\iniciar.cmd` |
| Modelos Whisper | grandes (75 MB a 2,9 GB) e obtidos pelo TVideo | seção 5.2 |
| Ambientes, caches, cookies e bancos do TVideo e do vTower | pessoais de quem já os usava | seções 5.2 e 5.3 |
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
