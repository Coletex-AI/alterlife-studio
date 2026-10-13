# Histórico das etapas (README até 13/10/2026)

> Este era o README do repositório até a entrega completa de 13/10/2026. Fica aqui como registro do que cada etapa trouxe; a página inicial nova é o [README](../README.md).

*Crie a história. Dirija cada detalhe.* Estúdio pessoal para revisar e dirigir vídeos a partir de uma referência ou
de um roteiro próprio. Você dirige, revisa e aprova; o estúdio guarda tudo com histórico. (Os nomes internos — pasta
`alterlife-studio`, pacote `alterlife`, `alterlife.toml` — continuam os mesmos.)

**Instalar num computador novo:** [`docs/INSTALACAO.md`](INSTALACAO.md) (perfil completo, dependências,
TVideo, vTower e extensão). Para clone vazio sem inicializador/serviços de produção, use
[instalação manual isolada, §4.1](INSTALACAO.md#41-instalação-manual-isolada-sem-startps1) e
[smoke TCP para colaboradores, §4.2](INSTALACAO.md#42-smoke-tcp-e-páginas-para-colaboradores), na porta 8795.
O [passo a passo de cinco linhas do GitHub privado](INSTALACAO-GITHUB-PRIVADO.md) fica com o dono:
destino, publicação e contas não foram criados nem certificados nesta entrega.

**Método e skills do executor (P63):** [inventário INT9/INT10 e limites](metodo-execucao-e-skills/AUDITORIA-INT9-INT10.md).
Propostas não são aprovações; skills em disco não comprovam executor externo instalado.

**Etapa atual: 6 entregue na nuvem — montagem (linha do tempo com o áudio original inteiro, prévia MP4 e pacote
para montar no CapCut à mão). A etapa 5 trouxe o Flow assistido (pacote com os prompts aprovados e revisão dos
arquivos que você gerar) e a etapa 4, agentes pelo MCP e direção por voz ([`docs/MCP.md`](MCP.md)). O
estúdio não gera mídia nem gasta créditos. As validações no
Windows ficam juntas para o final
([lista](STATUS.md#validações-no-windows-acumuladas-para-o-final)), inclusive o fechamento da etapa 3.** A etapa 1 está concluída e
validada no seu Windows; a etapa 2 refinada passou na sua revisão no Windows (`b9a68c9`); o atualizador
`baixar-ou-atualizar.bat` ainda aguarda a validação com a sua cópia real. O estado detalhado, os testes executados e as limitações estão em [`docs/STATUS.md`](STATUS.md);
os requisitos aprovados para as próximas etapas, em
[`docs/planejamento/continuidade-2026-10-01.md`](planejamento/continuidade-2026-10-01.md); a direção
visual, em [`docs/design/direcao-visual.md`](design/direcao-visual.md).

## Navegação por tarefa

- Topo: **Séries · Influencers · Para aprovar · Biblioteca · Publicação** + **Mais** (Personagens novos,
  Vozes, Flow, Laboratório e Agente/Autonomia). O atalho de autonomia destaca a seção existente em Para aprovar.
  O contador mostra **N suas · total no total**: “suas” inclui somente `by_decider.pessoa` do mesmo
  `GET /api/para-aprovar`, não as decisões do revisor ou pessoa/agente. Ficha de influencer marca Influencers;
  Biblioteca e Publicação do projeto marcam suas próprias áreas. Endereços antigos são preservados.
- **+ Criar** reúne os caminhos existentes: novo vídeo do influencer, criar influencer, ideia nova no
  Laboratório e adaptar um vídeo (assistente de novo projeto). O menu não inicia geração ao ser aberto.
- **Ajustes**, com engrenagem, abre o diagnóstico antes chamado Ambiente. O chip **Flow** mostra a conexão;
  conta, projeto, fila e motivos de atenção aparecem na dica ao passar o mouse. Dentro de um projeto,
  clicar no chip continua abrindo sua fila.
- Na Produção, as etapas usam nomes legíveis (Revisão, Edição) e estados como “aguardando”. A opção para
  subir imagens novamente mantém o contrato `allow_copy`, sem pedir outra geração.
- Estados vazios de Influencer, Publicação e Laboratório oferecem uma ação para começar ou resolver
  o que falta, sem gravar só por abrir a tela.
- **Influencers** abre na lista de vídeos com etiquetas e contagem (Para conferir · Precisa confirmar envio ·
  Em andamento · Com problema · Aprovados · Movimentos para novos vídeos). Cada linha tem um botão; “Conferir”
  abre um painel com resultado × original e Aprovar/Refazer, sem pedir gasto; confirmar o envio é outra etiqueta.
- A **ficha do influencer** mostra foto, nome, status da ficha (“rev. N · aprovada” ou “rascunho” com Aprovar) e
  “Novo vídeo com …”, em abas: Visão geral · Vídeos · Ficha e referências · Posts · Mais (Roteiro, Cenas, Montagem
  e trocas avançadas). `?aba=videos|ficha|posts|mais` abre a aba; os atalhos “mostrar onde” abrem a aba e a
  etiqueta do item antes de destacá-lo.


## O que a etapa 1 faz

- Telas separadas por tarefa: **Séries** (lista de projetos), **Novo projeto** (assistente em etapas),
  **Estúdio** (revisar) e **Ajustes** (diagnóstico). Tema escuro ou claro.
- Importa o pacote do piloto (`pacote/piloto`) copiando para o estúdio ou vinculando somente leitura.
  Caminhos que escapam da pasta são recusados; mídia ausente vira diagnóstico; reimportar não duplica.
- Mostra o vídeo, a linha do tempo, os **35 frames observados**, os **12 blocos editoriais aproximados** e
  as **31 falas automáticas** (cada fala existe uma vez; os blocos a referenciam). Clicar num bloco, frame
  ou fala leva o vídeo ao instante certo.
- Edita tempos, títulos, visual observado, leitura narrativa e incertezas; divide e une blocos; edita,
  acrescenta e exclui falas. Toda alteração vira revisão no histórico.
- Aprova, rejeita ou retira aprovação de cada bloco, cada fala, do storyboard e da transcrição — sempre
  sobre a **revisão exata**. Editar depois deixa a aprovação **desatualizada**.
- Exporta storyboard em JSON (IDs e microssegundos) e Markdown, transcrição em SRT e um pacote de revisão (.zip).
- Se o navegador não reproduzir o vídeo original (HEVC), oferece gerar no seu computador, com FFmpeg, uma
  cópia de compatibilidade H.264/AAC (ou VP9/Opus). O original nunca é alterado.

## O que a etapa 2 faz

- Cada projeto tem três páginas: **Estúdio · Biblioteca · Prompts**, com endereço próprio e o que pede decisão.
- **Biblioteca**: personagens, cenários e objetos da adaptação em cartões com filtros e o próximo passo de cada um.
  Dois caminhos separados: **Criar meu personagem** (cadastro guiado em 5 passos — Quem é, Como aparece, Imagens,
  Onde aparece, Conferir; uma aparência basta, outras são opcionais) ou **Usar o exemplo do piloto** (só no
  piloto, fechado até você abrir), que mostra os frames de 40 s e 52 s do vídeo original para explicar duas
  aparências do mesmo personagem. **Imagens de referência** são carregadas por você (PNG, JPEG, WebP). Salvar
  não é aprovar.
- Cada item é ligado às cenas em que aparece (com a aparência de cada cena).
- **Prompts por cena**, em sequência: escolher a cena, conferir quem aparece (com links diretos para resolver o
  que falta), **Preparar prompt** e revisar. Primeiro o texto legível; os campos ficam em seções que abrem e
  fecham. Cada revisão guarda as **versões exatas** (cena, itens, aparências, imagens) que usou. O frame do vídeo
  original aparece só como guia de enquadramento, separado das imagens da adaptação.
- **Ajustar início e fim** de um bloco no Estúdio: vizinhos, frames e falas perto de cada limite, buscas finas,
  "Usar este instante", o efeito antes de salvar (vizinho, aprovações e prompts que ficam desatualizados) e o
  quadro que o navegador de fato exibe. **Tocar bloco** para antes do fim (fim exclusivo) sem mudar tempo nenhum.
- Tudo nasce em rascunho e só vale com a sua aprovação da revisão exata. Se algo que um prompt aprovado usa
  mudar, ele fica com **aprovação desatualizada** e mostra o que mudou; atualizar é sempre escolha sua.
- **Aprimorar com um agente** (opcional, em seção à parte): **pacote para o agente** (.zip) e **importação de
  proposta**: você leva o pacote ao Claude (ou outro agente),
  traz a `proposta.json` de volta e aceita **campo a campo**; aceitar cria uma revisão em rascunho, nunca
  aprova. O estúdio não chama agente nem API.

## O que a etapa 3 faz

- **Novo projeto a partir de um vídeo:** arquivo do computador (enviado pelo navegador, com progresso; o estúdio
  nunca recebe um caminho) ou **link público** pelo seu **vTower**. Se a plataforma pedir login ou cookies, a
  tarefa para e explica; nada é contornado. O original é guardado com SHA-256, metadados e todas as trilhas de
  áudio.
- **Análise em segundo plano**, em tarefas que sobrevivem ao fechamento do estúdio, com progresso por passo,
  cancelar e retomar: mede o áudio (pausas, som sem fala), transcreve com o **seu TVideo** (Whisper `base` como
  linha de base; perfil preciso só com um modelo que já esteja no computador — o estúdio não baixa modelos), lê as
  imagens com FFmpeg (cortes e transições graduais, exposição, nitidez relativa ao próprio vídeo) e sugere blocos.
- Três camadas separadas: **limites visuais** (cada um com a evidência), **tempos das falas** (nunca cortados nem
  movidos para caber num bloco; a fala que atravessa um limite é marcada) e **frames de referência** (observações
  do vídeo, com medidas, agrupadas sem perder instantes).
- Projeto novo recebe tudo como **"Precisa revisar"**; projeto que já tem trabalho humano (como o piloto) recebe
  uma **proposta para comparar**, sem mudar nada no Estúdio. A página **Análise** mostra limites, frames, pontos
  de atenção com *Ir ao trecho* e a **comparação com a referência do projeto**, incluindo os pontos de inspeção
  conhecidos do piloto (limite 02/03 em 16,5 s e o riso perto de 16 s).
- **Ajustes › Ferramentas locais**: onde estão o vTower e o TVideo, a função e a assinatura encontradas, o que cada
  uma aceita (o vTower recebe o arquivo final e um `cookiefile` vazio, para nunca usar o arquivo padrão de cookies
  dele; o TVideo atual escolhe o próprio modelo e não oferece tempos por palavra), versões, modelos Whisper no
  computador e a GPU como detecção. As ferramentas rodam no ambiente delas e nunca são modificadas.

Pendentes da etapa 3: OCR de texto na imagem (3D), tradução, anotações de sons fora da fala exportada, três vídeos
de referência e a comparação humana real completa. Fora destas etapas, de propósito: MCP, Google Flow, CapCut,
geração de mídia e qualquer API paga.

## Baixar ou atualizar (Windows, dois cliques)

Use o **`baixar-ou-atualizar.bat`**, na raiz do repositório. Ele precisa do
[Git para Windows](https://git-scm.com/download/win) (com o Git Credential Manager, que vem no instalador).

- **Primeira vez**: entre no GitHub pelo navegador com a conta que tem acesso, abra
  [o arquivo na branch `main`](https://github.com/Coletex-AI/alterlife-studio/blob/main/baixar-ou-atualizar.bat)
  e clique em **Download raw file**. Salve-o na pasta onde o projeto deve ficar — a pasta **acima** da sua
  cópia, se ela já existir (ex.: `%USERPROFILE%\Desktop\Dramatika\`) — e dê dois cliques. Ele
  reconhece a cópia que estiver ao lado e a atualiza, ou pergunta a pasta e baixa o projeto (`git clone`).
- **Atualizar**: feche o estúdio e dê dois cliques no `baixar-ou-atualizar.bat` de dentro da pasta do projeto.
  Ele confere tudo antes (estúdio aberto, arquivos alterados, conflitos, branch, commits locais), mostra o que
  chegou, aplica **só por avanço** (fast-forward) e oferece abrir `scripts\iniciar.cmd`. Nunca usa
  `reset --hard`, `clean` nem `stash`; **preserva** `data\alterlife`, o `alterlife.toml` e arquivos fora do Git.
- **Acesso**: o repositório é privado; o login é o do próprio Git (janela do GitHub aberta pelo Git Credential
  Manager, ou `gh auth login` + `gh auth setup-git`). Nenhum token vai no .bat.
- **Branch**: a linha `set "ALTERLIFE_BRANCH=main"`, no começo do .bat. Uma cópia ainda na branch antiga da
  entrega (`claude/brave-fermat-zuqffm`) troca para a `main` só com a sua confirmação. Para outra branch, edite essa
  linha no .bat da pasta de cima (fora da cópia); ele para se a branch não existir.

Passo a passo, mensagens e soluções: [`docs/OPERACAO.md`, seção 1](OPERACAO.md#1-baixar-e-atualizar-o-projeto).

## Como rodar no Windows

Pré-requisitos (uma vez; versões, origens e o perfil completo em [`docs/INSTALACAO.md`](INSTALACAO.md)):

| Programa | Para quê | Instalação sugerida |
|---|---|---|
| Python 3.14 (o script aceita 3.11 a 3.14) | servidor local | `winget install Python.Python.3.14` |
| Node.js 24 LTS (compatíveis: 22.13–22.x, 24.x ou 26+) | compilar a interface (só quando ela muda) | `winget install OpenJS.NodeJS.LTS` |
| FFmpeg | analisar vídeo, cópia de compatibilidade, prévia MP4 e pacote CapCut (abrir e revisar funcionam sem ele) | `winget install Gyan.FFmpeg` |
| Chrome ou Edge | usar o estúdio | já instalado |

Depois de instalar, abra um terminal novo. Para iniciar:

1. Dê duplo clique em **`scripts\iniciar.cmd`**
   (ou, no PowerShell: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1`).
2. Na primeira vez o script cria `backend\.venv`, instala as dependências travadas e compila a interface.
3. O navegador abre em **http://127.0.0.1:8742**. Em **Séries**, clique em **Importar o piloto** e siga o
   assistente (origem → como importar → confirmar). No fim, **Abrir estúdio**.
4. Para encerrar, use **Ctrl+C** na janela do script.

**Depois de atualizar** (pelo `baixar-ou-atualizar.bat` ou `git pull`): rode `scripts\iniciar.cmd` de novo. O
script percebe que a interface mudou, instala as dependências novas (`npm ci`) e recompila sozinho; os dados em
`data\alterlife\` são mantidos.

Os dados ficam em `data\alterlife\` (banco SQLite, cópias de mídia e backups), fora do Git. Opções como
porta, pasta de dados e pastas de pacotes ficam em `alterlife.toml` (copie de `alterlife.example.toml`).
O passo a passo completo e a solução de problemas estão em [`docs/OPERACAO.md`](OPERACAO.md).

> Validação: os scripts e o app foram executados na nuvem (Linux, com PowerShell 7 para o `start.ps1` e para
> a parte PowerShell do `baixar-ou-atualizar.bat`). Você já rodou no seu Windows a etapa 1, o refino visual e
> as correções. Os 38 testes do `baixar-ou-atualizar.bat` passaram no seu Windows (inclusive os 3 pelo `cmd.exe`);
> a atualização da sua cópia real com login do GitHub ainda depende da sua validação. O refino da etapa 2 passou
> na sua revisão no Windows (`b9a68c9`). **O fluxo da etapa 3 foi aceito por você no Windows com `7ec44c6`** (tarefa
> real retomada e concluída); os testes automatizados usam vTower e TVideo **simulados** nos contratos reais.

## Linux ou macOS

```bash
scripts/start.sh            # opções: --porta 8750 --sem-navegador --reinstalar --somente-preparar
```

## Testes

```bash
# backend (pytest): inclui conversões e análises reais de vídeo se o FFmpeg estiver instalado, vTower e TVideo
# SIMULADOS (nunca os seus) e, com PowerShell e Git, o baixar-ou-atualizar.bat rodando em repositórios temporários
# (sem PowerShell, esses são pulados; os que rodam o .bat inteiro pelo cmd.exe só executam no Windows).
# Quantos testes existem hoje: .venv/bin/python -m pytest --collect-only -q (última linha); o resumo do pytest diz
# quantos passaram, foram pulados ou falharam.
cd backend
# requirements-dev.lock = padrão + perfil cdp (Playwright) + pytest, pytest-asyncio, httpx2 e ruff
python -m venv .venv && .venv/bin/python -m pip install --require-hashes -r requirements-dev.lock
.venv/bin/python -m pytest
.venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests

# interface (Vitest + build)
cd frontend
npm ci
npm run check            # typecheck + testes (o Vitest mostra o total em "Tests") + build

# ponta a ponta (Playwright): servidor real + piloto real, com auditoria de acessibilidade (axe-core).
# Quantos e quais: npx playwright test --list. Cobrem, entre outros: o fluxo da etapa 1 (começa com o estúdio vazio)
# e a recusa de caminho externo; Biblioteca e Prompts (etapa 2), no piloto e num projeto novo; o ajuste de limites
# com o vídeo (compara o quadro exibido com os do arquivo pelo ffprobe, quando ele está instalado); vídeo do
# computador, link, reanálise do piloto, relatório comparativo, sons e ferramentas em Ajustes (etapa 3; precisam do
# FFmpeg no PATH); direção por voz com o microfone falso do Chromium (etapa 4); pacote para o Flow e revisão de
# resultados, com imagens feitas pelo próprio teste (etapa 5); prévia MP4 e pacote CapCut conferido (etapa 6;
# precisa do FFmpeg). O vTower e o TVideo são SIMULADOS (pastas falsas na pasta temporária do teste): suas
# ferramentas reais nunca são usadas pelos testes
npm run build
npx playwright install chromium                  # uma vez: o Chromium da versão do @playwright/test
npx playwright test                              # Chromium do Playwright
ALTERLIFE_E2E_CHANNEL=msedge npx playwright test # ou o Edge/Chrome instalado
```

No Windows troque `.venv/bin/python` por `.venv\Scripts\python.exe` e defina variáveis com
`$env:ALTERLIFE_E2E_CHANNEL = "msedge"` no PowerShell. Os testes do atualizador
(`tests/test_atualizador.py`) usam o `powershell.exe` do Windows (o mesmo do .bat), o `cmd.exe` (alguns deles rodam
o .bat inteiro, como num duplo clique) e o Git do computador,
isolados das suas configurações: sem login, sem tocar na sua cópia nem nos seus dados.

## Estrutura

```text
baixar-ou-atualizar.bat  baixa (primeira vez) ou atualiza a cópia, com dois cliques (Windows)
backend/            API FastAPI, domínio, SQLite, importação, exportações, mídia (Python)
  src/alterlife/    código; tests/ testes pytest; requirements*.lock dependências travadas com hash
frontend/           interface React + TypeScript + Vite; tests/ (Vitest), e2e/ (Playwright)
scripts/            start.ps1 e iniciar.cmd (Windows), start.sh (Linux/macOS), mcp-config.ps1 (conectar agentes)
docs/               INSTALACAO.md, STATUS.md, OPERACAO.md, MCP.md, planejamento/ (requisitos aprovados das próximas etapas),
                    design/ (direção visual), capturas/ (capturas reais)
pacote/             briefing, especificação, plano e piloto — somente leitura
data/alterlife/     dados locais (criado na primeira execução, fora do Git)
```
