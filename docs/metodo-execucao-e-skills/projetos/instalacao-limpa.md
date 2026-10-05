# Instalação limpa para amigos — registro do método

**Tipo:** portabilidade e entrega privada. Não é obra (nem autoral nem por referência); segue o mesmo formato de
registro. Plano: `entrega-claude/PLANO-INSTALACAO-LIMPA-GITHUB-PRIVADO-2026-10-05.md`.

**Estado:** etapas A–C feitas e aceitas (`entrega-claude/REVISAO-CLAUDEOMP-F2-02-2026-10-05.md`); F2-03 feita no
mesmo ramo `claude/instalacao-limpa` (worktree `worktrees/instalacao-limpa`, base `main` `1588234`): três
alinhamentos e a etapa D (documental), aguardando revisão. E–H não iniciadas. Sem integração na `main`, sem push.

**Última atualização:** 05/10/2026 (commits em `resultados/F2-02/RELATORIO.md` e `resultados/F2-03/RELATORIO.md` da
frente F2).

## Objetivo e entrada

- **Objetivo:** um amigo instala o Dramatika Studio num Windows limpo, com dependências documentadas, TVideo, vTower,
  extensão compatível, dados vazios e nenhuma credencial ou arquivo pessoal.
- **Entrada:** `entrega-claude/frentes/claude-omp/resultados/RECORTE-IMPLEMENTACAO-v2.md`, aceito pela coordenação
  temporária (sessão Claude Terminal) com duas correções:
  - pasta de inspeções do Flow sem configuração manual para Coletex;
  - passo do MCP opcional no ensaio, com a conta do próprio usuário.
- **Tarefa:** `entrega-claude/frentes/claude-omp/TAREFA-02-INSTALACAO-LIMPA-A-C.md`, `TAREFA-02-CONTINUACAO.md` e
  `TAREFA-03-ETAPA-D-E-ALINHAMENTOS.md`.
- **Decisões de Coletex (05/10/2026)**, em `entrega-claude/frentes/claude-omp/DECISOES-COLETEX-2026-10-05.md`:
  - P1: a extensão AlterLife Flow é versão própria; distribuição permitida, com o crédito ao original;
  - P2: Coletex é o autor do TVideo e do vTower; entram como cópias limpas;
  - P3: o vídeo do piloto pode ir na entrega;
  - P6: "Teco" encerrado;
  - P4 (destino da publicação) e P5 (convidados): ficam para a publicação.

## Etapas

| # | Etapa | Estado | Via | Entrada → saída | Evidência |
|---|---|---|---|---|---|
| 1 | Inventário e mapa (F2-01) | entregue | leitura do código e dos scripts | código → requisitos e pastas | `resultados/INVENTARIO-INSTALACAO.md`, `MAPA-PASTAS-E-ENTREGA.md` |
| 2 | Recorte v2 | aceito com 2 correções | documento | parecer → recorte | `resultados/RECORTE-IMPLEMENTACAO-v2.md` |
| 3 | A: base e isolamento | feita | worktree, venv (`py -3.14`, `requirements-dev.lock`) e `npm ci` próprios | `main` `1588234` → ramo | `resultados/F2-02/linha-de-base-backend.txt` (807/1/1), `linha-de-base-frontend.txt` (328) |
| 4 | B: ajustes de produto | feita, testes automatizados | TDD na configuração e no atualizador; parser do PowerShell no `start.ps1` | recorte → 6 commits | `resultados/F2-02/RELATORIO.md` |
| 5 | C: suítes depois | feita | pytest e `npm run check` | → 810/1/1 e 328 | `resultados/F2-02/depois-backend.txt`, `depois-frontend.txt` |
| 6 | Alinhamentos F2-03: `start.sh` com as faixas do `start.ps1`, `engines.node`, README sem contagens fixas | feita | `bash -n`; `npm run check`; pytest | → 3 commits (`12b6441`, `470c51d`, `11e65d3`) | `resultados/F2-03/RELATORIO.md`, `depois-backend.txt`, `depois-frontend.txt` |
| 7 | D: preparo das ferramentas externas (cópias limpas do TVideo e do vTower, Ollama, mídia do E10) | feita, só documento | leitura de nomes/tipos e do código; nada instalado nem executado nas ferramentas | → listas, comandos de preparo, licença a confirmar | `resultados/F2-03/PREPARO-FERRAMENTAS.md` |
| 8 | E–H: área de entrega, conferência de privacidade, ensaio limpo, publicação | não iniciadas | — | depois da Esteira integrada na `main` | — |

## Prompts, ferramentas e skills

- **Executor:** ClaudeOMP, Oh My Pi, modelo informado no ambiente `anthropic/claude-opus-5-5`, esforço high.
- **Prompts:** os da tarefa e da continuação, nos arquivos acima.
- **Ferramentas:** `read`, `grep`, `glob`, `edit` e `write` do OMP; `bash` para:
  - Git (worktree, commits);
  - `py -3.14 -m venv` e `pip install --require-hashes -r requirements-dev.lock`;
  - `npm ci` e `npm run check`;
  - pytest e ruff (só os arquivos tocados);
  - o parser do Windows PowerShell 5.1 sobre o `start.ps1`, sem executá-lo;
  - F2-03: `bash -n scripts/start.sh`; listagem por nome/tipo das pastas do TVideo e do vTower (`find -printf`, com
    `.venv`, `.git` e caches podados); consulta só de leitura às vozes SAPI do Windows e aos filtros do FFmpeg.
- **Skills invocadas:** nenhuma.
- **Não executados:** `start.ps1`, `iniciar.cmd`, servidores, banco real, `data/` real, Flow, geração, push, merge;
  na F2-03, nada instalado nem executado nas pastas do TVideo e do vTower, e cookies, bancos, `.vtower/`, `.env`,
  credenciais, capturas e anotações pessoais não foram abertos.

## Decisões

| Decisão | Motivo breve | Alternativa | Quem decidiu | Criativa? |
|---|---|---|---|---|
| Inspeções: `ALTERLIFE_INSPECTION_DIR` > pasta ao lado do repositório se já existir > `data_dir` | Coletex continua igual sem configurar nada; instalação nova não cria pasta fora da cópia | variável obrigatória para Coletex | regra sugerida pela coordenação; implementada assim | não |
| `--data-dir` arrasta as inspeções numa instalação nova | o override fica vazio e a pasta segue `data_dir` | gravar o caminho já resolvido | ClaudeOMP | não |
| Testes do atualizador: a "outra branch" passa a ser a antiga da entrega | modela a migração real das cópias existentes para a `main` | manter `main` como "outra" (impossível: virou a da entrega) | ClaudeOMP | não |
| `start.ps1` para com mensagem quando só há Python mais novo que 3.14 | o lock não tem wheel cp315 do `pydantic-core`; sem a parada, o `pip` falharia ao compilar | deixar o `pip` falhar | ClaudeOMP, pelo recorte aceito | não |
| Node mínimo 22.13, recomendado 24 LTS; `engines.node` = `^22.13.0 \|\| ^24.0.0 \|\| >=26.0.0` | faixas do lockfile (jsdom ^22.13, vitest); a interseção exclui as ímpares 23 e 25 | `>=22.13` simples | recorte aceito; faixa exata pelo ClaudeOMP | não |
| README sem contagens fixas de testes; aponta `pytest --collect-only -q`, o "Tests" do Vitest e `playwright test --list` | os números envelheciam a cada etapa | trocar por números novos | tarefa F2-03 | não |
| Ollama fora do preparo do amigo para o estúdio | `transcribe_audio` usa só `faster-whisper`; o pacote `ollama` vem pelo `pyproject` mas não é chamado | instalar o Ollama e os modelos do README do TVideo | ClaudeOMP, pela leitura do código | não |
| E10 com a voz sintética do Windows (SAPI) e `ffmpeg testsrc` | nada a instalar, sem voz de pessoa real; Piper descartado (vozes treinadas com pessoas reais) | eSpeak NG, `pyttsx3`, Piper | ClaudeOMP, proposta para a coordenação | não |

## Qualidade, falhas e correções

| Defeito | Correção | Verificação |
|---|---|---|
| Primeira linha de base deixada em segundo plano; o canal fechou a vez e a interrompeu | refeita com a vez aberta até o fim | `linha-de-base-backend.txt` |
| A ferramenta de terminal do OMP passa comandos longos para segundo plano sozinha | a vez ficou aberta, acompanhando a saída até o fim; frontend rodou ao mesmo tempo que o backend | saídas completas gravadas |
| `ruff format` reformatou uma linha antiga de `config.py` fora do recorte | a linha foi devolvida ao original; o arquivo continua com essa linha sem formatação, como na `main` | `git diff` só com as linhas do recorte |
| Edição do README apagou a linha `design/ … capturas/` da árvore "Estrutura" | linha restaurada antes do commit | `git diff` |
| Variáveis `$` do PowerShell expandidas pelo bash num `-Command` | conferência em script descartável dentro de `resultados/F2-02/`, removido depois; na F2-03, `-Command` entre aspas simples | saída: 0 erros de sintaxe; tabela de versões |
| F2-03: sessão anterior parou por limite de uso (429) com o README pela metade | sessão nova revisou o diff, tirou também o "3 deles" restante e fez o commit | `11e65d3` |
| F2-03: barras invertidas do caminho do Python comidas pelo bash na primeira chamada da suíte | refeita com `/` | `depois-backend.txt` |

## Continuidade e retomada

- **Ponto de retomada:** revisão da F2-03 pela coordenação: alinhamentos e `resultados/F2-03/PREPARO-FERRAMENTAS.md`
  (Coletex ainda precisa declarar a licença do TVideo e do vTower).
- **E–H** só depois da Esteira autoral integrada na `main`: rebase do ramo, suítes de novo, área de entrega pela lista
  explícita, conferência de privacidade da árvore e do histórico, ensaio E1–E17 num Windows limpo, e só então
  publicação (P4/P5).
- **Para a publicação:** o `$Repositorio` do `baixar-ou-atualizar.bat` e os links do README/OPERACAO ainda apontam
  para `Coletex-AI/alterlife-studio`; mudam se P4 escolher um repositório novo.

## Autorização

- **Autorizado (05/10/2026):** etapas A, B e C em worktree próprio, com commits no ramo; F2-03: três alinhamentos com
  um commit cada e a etapa D só como documento.
- **Não autorizado:** E–H, área de entrega, ensaio, push, merge, `docs/STATUS.md`, checkout principal, worktree da
  Esteira, `start.ps1`, servidores e banco real.
