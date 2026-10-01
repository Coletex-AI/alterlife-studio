# STATUS — AlterLife Studio

Fonte da verdade para retomada. Atualizado em 01/10/2026, depois das **correções pedidas na revisão de `ec99491`**.

## Etapa atual

- **Etapa 0 — concluída.**
- **Etapa 1 — concluída e experimentada pelo usuário no Windows.** O refino visual (`ec99491`) foi revisado e
  recebido por ele. Na revisão ele reproduziu **dois defeitos de backend**, agora corrigidos (ver abaixo).
  **Aguardando a revisão das correções.**
- Etapas 2–6: **não autorizadas.** A etapa 2 não começa sem pedido explícito.

## Próxima ação

1. Usuário: revisar os commits `fb0082c` (regressões, falham de propósito), `c48a114` (partição) e `894658f`
   (null nos patches). Para experimentar: `git pull` e `scripts\iniciar.cmd` (a interface mudou pouco e é
   recompilada; o banco não mudou: esquema 1, sem migração).
2. Se o defeito 1 foi reproduzido na pasta de dados real, o projeto afetado agora mostra o aviso "O storyboard
   não pode ser aprovado assim" com os trechos de fora; basta voltar o início do primeiro bloco para 0 e o fim do
   último para a duração e reaprovar esses blocos.
3. Etapa 2 (biblioteca de personagens e prompts) só quando o usuário pedir.

## Revisão de `ec99491` e correções (01/10/2026)

**O que o usuário executou no Windows (relato dele):** a atualização pelo `start.ps1` detectou as dependências
novas e recompilou; passaram 50 testes da interface, tipos/build, 127 testes do backend (1 ignorado por
falta de privilégio para criar link simbólico no Windows), Ruff e os 2 testes ponta a ponta no Edge. Refino
visual recebido.

**Defeito 1 — partição incompleta.** `update_block` deixava mover o início do primeiro bloco (0 → 1 s) e o fim
do último (69,4 → 68 s), ambos com 200; com os 12 blocos aprovados, `storyboard_review.can_approve` ficava
verdadeiro e o storyboard era aprovado com trechos do vídeo fora dos blocos. Correção (`c48a114`):

- o primeiro bloco começa sempre em 0 e o último termina sempre na duração: mover esses extremos é recusado
  com 422 `partition_edge` e mensagem em português (sugere dividir o bloco para separar o começo/final);
  limites internos continuam contínuos (o vizinho acompanha); **voltar** ao extremo é permitido, para reparar
  dados antigos;
- a aprovação do conjunto confere a cobertura (`domain/partition.py`): com trecho fora dos blocos, lacuna ou
  sobreposição, `can_approve` é falso, a decisão é recusada com 422 `storyboard_coverage`, uma aprovação anterior
  deixa de valer (fica "desatualizada") e `storyboard_review.problems` lista cada trecho
  ("O trecho 0,00–1,00 s, no início do vídeo, não está em nenhum bloco.");
- pacote importado que já não cobre o vídeo continua aceito, mas o aviso passou de "informação" para
  "atenção" e explica que a aprovação do conjunto fica bloqueada até o ajuste;
- interface: a barra do storyboard mostra os trechos (antes diria "Faltam 0 blocos"), a aba ganha um alerta e
  o cartão do bloco não diz mais que só falta aprovar o conjunto. **Recorte de vídeo não foi implementado.**

**Defeito 2 — null em campo obrigatório virava 500.** `PATCH /api/blocks/{id}` com `source_start_us: null` e
`PATCH /api/segments/{id}` com `text: null` respondiam 500 (`TypeError`/`IntegrityError`). Correção (`894658f`):
null explícito é recusado na validação com 422 `validation_error` ("patch.text: null não é aceito; omita o campo
para mantê-lo como está") em `title`, `source_start_us`, `source_end_us`, `observed_visual`,
`narrative_inference`, `uncertainty_notes`, `frame_asset_ids` (bloco) e `start_us`, `end_us`, `text` (fala).
Campos omitidos continuam sem mudar; texto se limpa com `""`; `speaker_label` continua aceitando null para
limpar. O OpenAPI mostra esses campos como opcionais e não anuláveis.

**Reprodução antes × depois** (mesmo script, pela API, sobre o piloto real em modo vínculo):

| Chamada | `ec99491` | depois |
|---|---|---|
| primeiro bloco: início 0 → 1 000 000 | 200 | 422 `partition_edge` |
| último bloco: fim 69 400 000 → 68 000 000 | 200 | 422 `partition_edge` |
| 12 blocos aprovados com trechos fora | `can_approve = true`, storyboard aprovado | `can_approve = false`, aprovação recusada (422 `storyboard_coverage`) |
| bloco `source_start_us: null` / fala `text: null` | 500 / 500 | 422 / 422 |
| bloco `title`, `source_end_us`, `observed_visual`, `frame_asset_ids` null; fala `start_us`, `end_us` null | 500 | 422 |

**Regressões** (`fb0082c`, escritas antes e vistas falhando sobre `ec99491`: 22 falhas + `test_core.py` sem
importar): extremos nos dois sentidos, bloco único, limites internos dos extremos, reparo de dados antigos,
aprovação do conjunto com trechos fora (serviço e API), aprovação antiga que deixa de valer, pacote que não
cobre o vídeo, null em cada campo obrigatório (modelo e API) conferindo que **dados, revisões, revisões do
conjunto e histórico não mudam**, campos omitidos e `speaker_label: null`, OpenAPI sem null. Na interface, um
teste novo cobre o aviso de cobertura.

## Retorno do usuário sobre a etapa 1 (capturas `tela.png` e `tela2.png`)

- O app rodou no Windows em `C:\Users\Coletex\Desktop\AlterLife Studio\alterlife-studio`, com dados em
  `data\alterlife`. O vídeo **HEVC original tocou** no navegador dele (não apareceu o painel de codec nem a cópia
  de compatibilidade). Revisor gravado: "Coletex". Ele aprovou 12/12 blocos e 31/31 falas; storyboard na rev 2.
- Pedidos: interface "mais amigável"; a tela inicial tinha uma sequência confusa e funções misturadas
  (importar, criar projeto e diagnóstico na mesma página); as "barras amarelas" da linha do tempo (falas que
  atravessam o limite entre blocos) não eram intuitivas; organizar melhor os fluxos do estúdio.
- Referências que ele forneceu: guia de design do Antigravity e "FASE 6 — frontend design e ferramentas"
  (tokens, camadas, ícones Lucide, estados explícitos, verificação com Playwright + axe, temas claro/escuro).

## O que o refino mudou

Direção completa em [`docs/design/direcao-visual.md`](design/direcao-visual.md).

- **Uma tarefa por tela.** Barra superior com *Projetos*, *Ambiente*, tema e *Novo projeto*.
  - **Projetos**: sem projetos, um cartão "Comece pelo piloto" com o pacote encontrado (69,4 s · 12 blocos ·
    31 falas · 35 frames), o fluxo em 3 passos e um único botão. Com projetos, cartões com capa (frame do 1º
    bloco), progresso de storyboard e transcrição e **próximo passo** ("Revisar 11 blocos pendentes"…).
  - **Novo projeto**: assistente em etapas — Origem → Como importar (copiar × vincular, nome) → Confirmar
    (o que vai acontecer) → Pronto (diagnóstico + Abrir estúdio). Projeto vazio tem o próprio caminho.
  - **Ambiente**: servidor, dados e backup, FFmpeg, pastas de pacotes, revisor, versões — cada um com o que fazer.
- **Estúdio**: o vídeo aparece já na primeira tela (linha do tempo e guia foram para a coluna da direita);
  guia rápido de 4 passos (ocultável); abas com contagem de pendências; painel do bloco com **Revisão humana
  no topo**, seções Intervalo / Descrição / Frame candidato / Falas / Dividir ou unir / Histórico; barra
  **Salvar** fixa só quando há alteração; botão **Próximo pendente**; filtros por estado na transcrição;
  ações por ícone; menu Exportar com descrição de cada arquivo; histórico do projeto com etiquetas por tipo.
- **Linha do tempo legível**: régua em segundos, trilhas rotuladas (*Tempo*, *Blocos*, *Falas*), cor do bloco =
  estado de revisão (com número e ícone), falas do bloco selecionado realçadas, **fala que atravessa o limite
  entre blocos marcada com listras** (padrão, não mais amarelo), leitura do ponto sob o mouse e **legenda**.
- **Confirmações em diálogo** (`<dialog>` nativo, foco preso, Esc cancela) no lugar de `window.confirm`;
  sair de uma tela com alteração não salva pergunta antes. **Avisos** (toasts) para salvar/aprovar.
- **Sistema visual**: tokens em `frontend/src/styles/tokens.css` (tema escuro padrão, claro e "seguir o
  sistema", guardado no navegador), fontes Figtree e JetBrains Mono **embutidas** (nada baixado da internet),
  ícones Lucide, estados sempre com ícone + texto + cor, contraste WCAG ≥ 4,5:1.
- **Backend**: o resumo de projeto passou a trazer contagens por estado, estado do storyboard/transcrição e o
  frame de capa (usados nos cartões). Sem migração de banco.

## Distinção: entregue × testado × não validado

| Item | Situação |
|---|---|
| Backend, interface, scripts, docs, lockfiles, migração | **Entregue** (commits no branch `claude/brave-fermat-zuqffm`) |
| Etapa 1 (versão anterior ao refino) no Windows do usuário, com HEVC tocando no navegador dele | **Validado pelo usuário** (capturas `tela.png`/`tela2.png`) |
| Refino `ec99491` no Windows do usuário: atualização pelo `start.ps1`, 50 Vitest, tipos/build, 127 pytest (1 ignorado: link simbólico sem privilégio), Ruff, 2 E2E no Edge | **Validado pelo usuário** (relato) |
| Os dois defeitos sobre `ec99491` (extremos/cobertura e null → 500) | **Reproduzidos na nuvem antes da correção** (script pela API e 22 regressões falhando) |
| 166 testes pytest + ruff, em Python 3.11.15, 3.12.3, 3.13.14 e 3.14.7, depois das correções | **Executado na nuvem, passou** (inclui os 38 casos novos) |
| 51 testes Vitest (5 arquivos) + `tsc` + build Vite, depois das correções | **Executado na nuvem, passou** |
| 2 testes Playwright ponta a ponta (servidor real, piloto real, Chromium 141 headless), com o assistente, edição, aprovação, desatualização, diálogo, filtro, tema claro, recarga e SRT | **Executado na nuvem, passou** |
| Auditoria axe-core 4.13 (WCAG 2.2 A/AA) em 12 telas/estados, temas escuro e claro, celular | **Executado na nuvem, de novo depois das correções: 0 violações** (nenhuma de qualquer gravidade) |
| Nenhum erro de console/CSP durante o fluxo E2E | **Executado na nuvem, passou** (o teste falha se houver) |
| 20 capturas reais em `docs/capturas/` (escuro e claro; 1920×1080, 1366×768, 390×844) | **Geradas pelo E2E e revisadas** |
| Correções dos dois defeitos no Windows do usuário | **Não validado** (aguardando a revisão dele) |
| Projeto da pasta de dados real do usuário, se o defeito 1 foi reproduzido nela | **Não verificado** (sem acesso a esses dados); o comportamento esperado está descrito em "Próxima ação" |
| Atualização pelo `start.ps1` (versão anterior → esta), em clone limpo com espaço no caminho | **Executado com PowerShell 7.4.6 no Linux, passou**: o script rodou `npm ci` (lock mudou) e recompilou a interface |
| `start.ps1` / `iniciar.cmd` no Windows | **Validado pelo usuário** (atualização de `ec99491`); a versão do PowerShell não foi informada |
| FFmpeg do computador do usuário | **Não validado** (não foi necessário: o HEVC tocou) |
| vTower, TVideo, ELTON-FLOW, CapCut, MCP | **Fora da etapa 1**; nada foi executado nem configurado |

Comandos usados (todos na nuvem):

```bash
cd backend && .venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests
cd backend && .venv/bin/python -m pytest -q                               # 166 passed (e em 3.12, 3.13, 3.14)
cd frontend && npm run check                                              # tsc + 51 passed + build
cd frontend && npx playwright test                                        # 2 passed (com axe)
cd frontend && ALTERLIFE_CAPTURAS=../docs/capturas npx playwright test     # gera as 20 capturas
pwsh -NoProfile -File scripts/start.ps1 -SomentePreparar                   # clone limpo
```

## Critérios de aceite da etapa 1

| Critério do plano | Como foi verificado |
|---|---|
| Importar o piloto mostra 69,4 s, 12 blocos e 31 falas | pytest (`test_piloto_tem_duracao_blocos_falas_e_frames`), API e E2E (agora pelo assistente) |
| Fala que cruza limite continua única no SRT | pytest: SRT do piloto recém-importado é **idêntico byte a byte** ao original; após dividir um bloco no meio de uma fala ela continua única; E2E confere o SRT |
| Editar bloco aprovado o torna `stale` | pytest, Vitest e E2E (selo “Aprovação desatualizada”) |
| Busca do player chega ao intervalo | E2E: clicar no bloco 06 leva o vídeo a 31,00 s (dentro de 31,00–36,70 s); ↓ leva ao bloco 07 em 36,70 s |
| Reiniciar preserva texto editado | pytest (novo app sobre o mesmo banco) e E2E (recarregar a página) |
| Pacote com caminho externo é recusado | pytest: `../`, absoluto, `C:\`, `C:`, UNC, link simbólico — nada é gravado |
| Testes de importação escritos antes | commit `654a6af` (testes falhando) antes do `463399a` (importador) |
| Conflito de `expected_revision` → 409 sem sobrescrita | pytest (serviço e API) e Vitest |
| Interfaces `import_pilot`, `get_project`, `update_block`, `approve_subject` no OpenAPI | pytest (`operationId` conferidos) |
| Visual desktop/notebook/celular, teclado, estados | 20 capturas reais (dois temas, três tamanhos, foco de teclado, alteração pendente, diálogo, codec); axe sem violações; estados carregando/erro/vazio/arquivo ausente/codec/ferramenta indisponível/transcrição pendente/não salvo cobertos por Vitest |

## O que existe (etapa 1)

- **Backend** (`backend/src/alterlife`): domínio em µs (`domain/`), SQLite com migração `0001` e backup
  antes de migrar (`storage/`), importador do piloto (`imports/pilot.py`), edição/aprovação/histórico
  (`storyboard/`), projetos/workspace (`projects/`), exportações (`exports/storyboard.py`), leitor MP4 e
  cópia de compatibilidade (`media/`), API FastAPI (`api/`), `python -m alterlife`.
- **Interface** (`frontend/src`): casca e rotas (`App.tsx`, `navigation.tsx`); páginas `Projects`,
  `NewProject` (assistente), `Workbench` (estúdio) e `Environment`; componentes `Timeline`, `VideoReview`,
  `FrameStrip`, `StoryboardEditor`, `TranscriptEditor`, `RevisionHistory`, `ReviewStatus`, `ui` (botões,
  avisos, seções, etapas), `feedback` (diálogo de confirmação e toasts); estilos `tokens.css`, `base.css`,
  `pages.css`, `studio.css`.
- **Scripts**: `scripts/start.ps1`, `scripts/iniciar.cmd`, `scripts/start.sh`. **Config**: `alterlife.example.toml`.
- **Docs**: `README.md`, `docs/OPERACAO.md`, `docs/design/direcao-visual.md`, `docs/capturas/`, este arquivo.

## Versões fixadas

Backend (`backend/requirements.lock`, hashes, universal Windows/Linux/macOS, Python ≥ 3.11): FastAPI
0.142.2, Starlette 1.7.0, Uvicorn 0.54.0, Pydantic 2.13.5. Dev: pytest 9.1.1, httpx2 2.13.1, ruff 0.16.9.
Interface (`frontend/package-lock.json`): React 19.3.0, Vite 8.3.2, @vitejs/plugin-react 6.1.1,
TypeScript 6.0.3, lucide-react 1.49.0, @fontsource-variable/figtree 5.3.0, @fontsource-variable/jetbrains-mono
5.3.0. Dev: Vitest 5.0.3, jsdom 29.1.1, Testing Library 16.3.3, @playwright/test 1.56.1,
@axe-core/playwright 4.13.0. O lockfile inclui os binários nativos de Windows (rolldown e lightningcss
win32-x64). Node ≥ 20.19 para compilar; ≥ 22.13 para os testes.

## Decisões e desvios do plano (com motivo)

1. **Nomes de arquivo adaptados**: além dos previstos, `domain/errors.py`, `domain/timecode.py`,
   `storyboard/queries.py`, `media/mp4.py`, `media/ffmpeg.py`, `media/compat.py`, `exports/storyboard.py`.
   `domain/revisions.py` (previsto para a etapa 2) foi criado já, porque a aprovação por revisão é da etapa 1.
   Na interface, o refino separou páginas e componentes (ver "O que existe"); `PackageImport.tsx` virou o
   assistente `pages/NewProject.tsx`.
2. **Cópia VP9/Opus além de H.264/AAC**: o plano pede H.264/AAC; o Chromium da nuvem não toca H.264, então
   o estúdio oferece apenas os formatos que o navegador declara tocar (H.264 primeiro). Sem isso não seria
   possível validar o player na nuvem.
3. **Vínculos bloco→fala derivados por sobreposição** (verificado: no piloto eles são exatamente as
   sobreposições). Assim, mover limites nunca deixa referência inconsistente.
4. **Blocos formam partição contínua**: mover um limite ajusta o vizinho e desatualiza a aprovação dele.
   Pacotes com blocos sobrepostos ou com lacunas são recusados.
5. **Importação por pastas configuradas** (`[importacao] raizes`): o navegador escolhe um ID; nunca envia caminho.
6. **Asset sem `review_state`** nesta etapa (frames são observações, não aprovados); entra com a biblioteca.
7. **Quem fala** é texto livre (`speaker_label`); ligação a personagens (`speaker_id`) fica para a etapa 2.
8. **Sem jobs** (etapa 3): a cópia de compatibilidade roda na requisição, com tempo limite e arquivo
   temporário; se o servidor cair no meio, nada é registrado. O estado “job interrompido” ainda não existe.
9. **Dev**: `httpx2` em vez de `httpx` (o TestClient do Starlette 1.7 marca `httpx` como obsoleto).
10. **Dados de exemplo**: o piloto fica em `pacote/` (somente leitura); testes copiam para pastas temporárias.
    Um gancho do pytest confere os 54 hashes do manifesto ao fim de cada sessão.
11. **Refino visual sem trocar a base de estilos**: Tailwind, shadcn/ui, Motion e Storybook (citados nas
    referências do usuário) foram avaliados e **adiados** — CSS com tokens atende às poucas telas e não traz
    ganho funcional agora. Podem entrar se a biblioteca (etapa 2) pedir componentes mais complexos.
12. **Preferências só no navegador**: tema e "guia rápido oculto" ficam no `localStorage` (conveniência
    por navegador); nada disso vai para o banco.
13. **Sem dados embutidos como `data:`** no build (`assetsInlineLimit: 0`): a CSP do servidor só aceita
    fontes e imagens do próprio estúdio.
14. **Extremos da partição só voltam ao extremo**: mover o início do primeiro bloco ou o fim do último para
    outro valor é recusado; manter o valor atual ou voltar para 0/duração é aceito. Assim dados antigos com
    trecho de fora podem ser reparados sem bloquear outras edições do bloco.
15. **Aprovação do conjunto exige cobertura**: lacuna ou sobreposição tornam o storyboard não aprovável e anulam
    uma aprovação anterior (estado "desatualizada"), em vez de criar um estado novo de revisão.
16. **Null nos patches**: recusado na validação (422) para campos obrigatórios; `ProjectPatch` não foi alterado
    (fora do pedido): nele null já era ignorado e resulta em 422 "Nenhuma alteração informada", nunca em 500.
17. **isort do ruff** reconhece `alterlife` como pacote do projeto (`known-first-party`), para que importar um
    módulo novo nos testes não mude a ordem dos imports.

## Observações sobre o piloto (para a revisão humana)

- O SHA-256 do vídeo confere; HEVC Main nível 186 + HE-AAC 44,1 kHz; 69,4 s.
- Aos 16,5 s (início do bloco 03) o vídeo ainda mostra o 7 rindo, com “hahaha” na legenda queimada; a loja de
  frascos aparece por volta de 17 s. O limite 02/03 parece cedo — bom candidato a ajuste na revisão.
- As legendas queimadas mostram risos que o Whisper não transcreveu (ex.: “hahaha”); dá para acrescentar
  como fala manual.

## Limitações conhecidas

- Uso pessoal, sem login: o servidor só escuta em 127.0.0.1.
- Sem desfazer/restaurar revisão antiga pela interface (o histórico mostra o conteúdo de cada revisão).
- Excluir projeto não existe na interface (dados ficam em `data/alterlife`).
- Reimportar o pacote exportado (.zip) ainda não é suportado.
- Waveform não implementada (o plano a pede “somente se necessária”).
- A linha do tempo é um atalho de mouse; pelo teclado, a lista de blocos e a transcrição dão o mesmo acesso.
- Não há recorte de vídeo: para deixar o começo ou o final de fora da revisão, divide-se o bloco (o trecho
  continua fazendo parte do storyboard).
- No cartão do projeto (tela Projetos), o "próximo passo" de um storyboard com trecho fora dos blocos ainda diz
  "Aprovar o storyboard inteiro"; o motivo real aparece no estúdio. Não foi alterado para não ampliar o pedido.

## Ambiente da nuvem (etapa 0, resumido)

Python 3.11/3.12/3.13 (+3.14.7 instalado via uv para teste), Node 22.22.0, FFmpeg 6.1.1, Chromium 141
headless (Playwright 1.56.1; sem HEVC/H.264/AAC), PowerShell 7.4.6 baixado só para checar o `start.ps1`.
Sem acesso ao Windows do usuário. Pacote: 54/54 hashes conferem.
