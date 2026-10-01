# AlterLife Studio

Estúdio pessoal para revisar e dirigir vídeos a partir de uma referência. Você dirige, revisa e aprova; o
estúdio guarda tudo com histórico.

**Etapa atual: 1 — revisar o piloto (entregue e experimentada; refino visual entregue, aguardando você
experimentar).** O estado detalhado, os testes executados e as limitações estão em
[`docs/STATUS.md`](docs/STATUS.md); a direção visual, em [`docs/design/direcao-visual.md`](docs/design/direcao-visual.md).

## O que a etapa 1 faz

- Telas separadas por tarefa: **Projetos** (escolher ou começar), **Novo projeto** (assistente em etapas),
  **Estúdio** (revisar) e **Ambiente** (diagnóstico). Tema escuro ou claro.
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

Fora desta etapa, de propósito: biblioteca de personagens e prompts, vTower/TVideo, MCP, Google Flow, CapCut,
geração de mídia e qualquer API paga.

## Como rodar no Windows

Pré-requisitos (uma vez):

| Programa | Para quê | Instalação sugerida |
|---|---|---|
| Python 3.11 ou mais novo | servidor local | `winget install Python.Python.3.12` |
| Node.js 22 LTS | compilar a interface (só quando ela muda) | `winget install OpenJS.NodeJS.LTS` |
| FFmpeg (opcional) | cópia de compatibilidade do vídeo | `winget install Gyan.FFmpeg` |
| Chrome ou Edge | usar o estúdio | já instalado |

Depois de instalar, abra um terminal novo. Para iniciar:

1. Dê duplo clique em **`scripts\iniciar.cmd`**
   (ou, no PowerShell: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1`).
2. Na primeira vez o script cria `backend\.venv`, instala as dependências travadas e compila a interface.
3. O navegador abre em **http://127.0.0.1:8742**. Em **Projetos**, clique em **Importar o piloto** e siga o
   assistente (origem → como importar → confirmar). No fim, **Abrir estúdio**.
4. Para encerrar, use **Ctrl+C** na janela do script.

**Atualizar** (depois de um `git pull`): rode `scripts\iniciar.cmd` de novo. O script percebe que a interface
mudou, instala as dependências novas (`npm ci`) e recompila sozinho; os dados em `data\alterlife\` são mantidos.

Os dados ficam em `data\alterlife\` (banco SQLite, cópias de mídia e backups), fora do Git. Opções como
porta, pasta de dados e pastas de pacotes ficam em `alterlife.toml` (copie de `alterlife.example.toml`).
O passo a passo completo e a solução de problemas estão em [`docs/OPERACAO.md`](docs/OPERACAO.md).

> Validação: os scripts e o app foram executados na nuvem (Linux, com PowerShell 7 para o `start.ps1`).
> Você já rodou a etapa 1 no seu Windows (o HEVC tocou no seu navegador). **O refino visual ainda não foi
> experimentado no seu Windows.**

## Linux ou macOS

```bash
scripts/start.sh            # opções: --porta 8750 --sem-navegador --reinstalar --somente-preparar
```

## Testes

```bash
# backend (pytest): 128 testes, inclui conversões reais se o FFmpeg estiver instalado
cd backend
python -m venv .venv && .venv/bin/python -m pip install --require-hashes -r requirements-dev.lock
.venv/bin/python -m pytest
.venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests

# interface (Vitest + build)
cd frontend
npm ci
npm run check            # typecheck + 50 testes + build

# ponta a ponta (Playwright): servidor real + piloto real, com auditoria de acessibilidade (axe-core)
npm run build
npx playwright test                              # Chromium do Playwright
ALTERLIFE_E2E_CHANNEL=msedge npx playwright test # ou o Edge/Chrome instalado
```

No Windows troque `.venv/bin/python` por `.venv\Scripts\python.exe` e defina variáveis com
`$env:ALTERLIFE_E2E_CHANNEL = "msedge"` no PowerShell.

## Estrutura

```text
backend/            API FastAPI, domínio, SQLite, importação, exportações, mídia (Python)
  src/alterlife/    código; tests/ testes pytest; requirements*.lock dependências travadas com hash
frontend/           interface React + TypeScript + Vite; tests/ (Vitest), e2e/ (Playwright)
scripts/            start.ps1 e iniciar.cmd (Windows), start.sh (Linux/macOS)
docs/               STATUS.md, OPERACAO.md, design/ (direção visual), capturas/ (capturas reais)
pacote/             briefing, especificação, plano e piloto — somente leitura
data/alterlife/     dados locais (criado na primeira execução, fora do Git)
```
