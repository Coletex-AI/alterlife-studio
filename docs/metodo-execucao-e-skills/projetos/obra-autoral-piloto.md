# Obra autoral — piloto de ~1 minuto — registro do método

**Tipo:** autoral, com uma referência opcional como repertório (drika7020, ver `referencia-drika7020.md`).

**Estado:** Fase 1 aceita por Coletex, integrada à `main` (`ba5ed71`) e aplicada ao banco principal (v33, conferência estrita OK) em 05/10/2026. Próximo recorte: Esteira autoral.

**Última atualização:** 05/10/2026 (esta sessão; o commit está no STATUS).

“O bolo da mãe” é **só exemplo** de planejamento e dado de ensaio. A história não está escolhida (R-2).

## Objetivo e entrada

- **Objetivo:** um projeto **sem vídeo de origem** nasce de um roteiro e chega ao MP4 final pelo estúdio. Detalhes em
  `docs/planejamento/plano-autoral-nativo-2026-10-05.md`.
- **Formato proposto para o piloto:** Parte 1 de uma série, ~62 s, 9:16, PT-BR, personagens-fruta 3D, 2 cenários, até
  3 personagens por plano, clipes de 4–8 s, sem criança em cena e sem marcas reais.
  - Fonte: `docs/planejamento/referencia-drika7020-e-piloto-autoral-2026-10-05.md`, §2.
- **Método de construção usado na proposta da história:** não ficou registrado como procedimento separado.
  - O documento da revisão 2 diz o que foi aproveitado da referência, o que foi criado e o que foi evitado (§2.3).
  - A pesquisa de 04/10 (`pesquisa/roteiro-metodos-2026-10-04/03-RECOMENDACAO-E-INTEGRACAO.md`) recomenda como padrão
    inicial a ficha, a escada e a virada. **Não está registrado** se a proposta seguiu essa recomendação passo a passo.

## Fontes e estado inicial

| Fonte | Versão | Natureza |
|---|---|---|
| Referência drika7020, proposta de leitura `eb442242` | pendente na página História | observação e proposta (não aprovada) |
| Piloto “O bolo da mãe”, revisão 2 | commit `15aabe2` | proposta criativa |
| Plano do caminho nativo | `07dbd7b`, depois `fd68c69` e esta revisão | plano |
| Parecer do Codex sobre o piloto | `entrega-claude/REVISAO-PILOTO-AUTORAL-09b3a89-2026-10-05.md` | revisão externa |
| Parecer do Codex sobre o plano (AN1–AN4) | `entrega-claude/REVISAO-PLANO-AUTORAL-07dbd7b-2026-10-05.md` | revisão externa |
| Código lido para detalhar os quatro pontos | HEAD `fd68c69` | fato do código |

Nenhum projeto autoral existe no estúdio. O banco real não foi tocado.

## Etapas

| # | Etapa | Estado | Via | Entrada → saída | Evidência |
|---|---|---|---|---|---|
| 1 | Repertório: leitura da referência | proposta pendente (R-1) | MCP | pacote L-5eade3 → proposta `eb442242` | `referencia-drika7020.md` |
| 2 | História proposta (rev. 1 e 2) | proposta; R-2 pendente | documento | leitura + aprendizados → logline, fichas curtas, 10 cenas | `09b3a89`, `15aabe2` |
| 3 | Desenho técnico de ponta a ponta | reconstruída de registro | leitura do código | lacunas G1–G7 → caminho C | doc. drika §3 |
| 4 | Plano em duas fases | planejada | documento | G1–G7 → tarefas 1–13 | `07dbd7b` |
| 5 | Parecer do Codex | recebido | revisão externa | plano → AN1–AN4 e nota sobre `speech_cut` | REVISAO-PLANO-AUTORAL-07dbd7b |
| 6 | Detalhamento dos quatro pontos | planejada (esta sessão) | leitura do código + documento | AN1–AN4 → regras, decisões D-P2/D-P2b/D-P3 e testes | plano, seção “Detalhamento dos quatro pontos” |
| 6b | Parecer do Codex sobre o detalhamento | recebido | revisão externa + SQL refeito em memória (70 tabelas preservadas) | detalhamento → A1 (Elementos bloqueia, não corta), A2 (revisão de conteúdo gravada e comparada igual; seis textos), melhorias do E1 | `entrega-claude/REVISAO-PLANO-AUTORAL-51f12ac-2026-10-05.md` |
| 6c | Correção de A1, A2 e E1 | planejada (05/10, depois da consolidação da `main`) | leitura do código + documento | parecer → ponto 4 com tabela por caminho; regra única `block_content_revision` / `content_revision`; `generation_heading` nos seis textos; aceites 13–18; E1 com contextos separados, manifesto, lotes e omissões | plano, “Revisão 2”; `exercicios/E1-manifesto-frames.sha256` |
| 7 | Fase 1 (fundação e entrada) | **simulada (cópia)**; aguarda aceite | código + testes + ensaio pela interface (Playwright) e pelo MCP | plano → migração 0033, roteiro autoral, materialização, guardas, REST, MCP, interface | `pesquisa/autoral-nativo-2026-10-05/registro-execucao.md` e `RELATORIO-ENSAIO-FASE1.md`; commits `7e6bb39`…`441abdd` |
| 8 | Fase 2 (montagem e exportação final) | não iniciada | — | — | — |
| 9 | Direção, assets, pacotes, geração, revisão e montagem do piloto | não iniciada | — | depende de R-2 e das fases 1–2 | — |

## Prompts, ferramentas e skills

**Etapa 6** (esta sessão, 05/10/2026):
- **Executor:** Claude Code, modelo `claude-opus-5-5` (o id da própria sessão).
- **Ferramentas:** leitura de arquivos e buscas no código (Read, Grep, Bash). Arquivos lidos:
  - `mcp/server.py` (`propose_library_item`);
  - `storyboard/service.py` (`update_block`, `split_block`, `merge_with_next`);
  - `prompts/service.py` (`_changes`, `_blockers`, `_view`, `refresh_prompt`, `template_owned`);
  - `prompts/template.py`;
  - `production/flow.py` (`_mark_stale`, `_stale`);
  - `domain/revisions.py`;
  - `library/service.py` e `library/dramatic_profiles.py`;
  - as migrações 0001, 0002, 0010 e 0015.
- **Skills invocadas: nenhuma.**
- **Prompts para outro modelo:** nenhum.
- **Chamadas à API, geração, Flow e migração:** nenhuma.

**Etapas 2–4:** os documentos e commits registram o resultado. Ferramentas e skills usadas nessas sessões **não
ficaram registradas**.

## Decisões

| Decisão | Motivo breve | Alternativa | Quem decidiu | Criativa? |
|---|---|---|---|---|
| Origem planejada própria (`planned_sources`) | não fingir mídia física | linha sintética em `source_media` | proposta de Claude; validada pelo Codex só no SQL | não |
| D-P2: aprovação de cenas e falas pela decisão do roteiro autoral | evita segundo clique por cena | aprovar cada cena na tabela | **proposta**, aguarda Coletex | não |
| D-P2b: texto de geração sem posição na obra autoral | reordenar não deve invalidar vídeos já gerados | manter número e tempo no texto | **proposta** | não |
| D-P3: roteiro autoral como fonte da verdade | sem duas fontes divergentes | sincronia nos dois sentidos | **proposta** | não |
| “O bolo da mãe” como exemplo | dado de ensaio | — | Coletex (R-2 aberta) | sim (exemplo) |

## Qualidade, falhas e correções

| Defeito | Correção | Verificação |
|---|---|---|
| Rev. 1 do piloto disse que o “Projeto vazio” não existia na interface (parecer `09b3a89`) | rev. 2 (`15aabe2`) | conferido pelo Codex |
| Plano `07dbd7b`: “cena mantida” recebia revisão sempre, sem deslocamento de tempo, sem fonte da verdade, sem cenários e objetos (AN1–AN4) | esta revisão do plano | aguarda nova conferência do Codex |
| Números 216 cenas/392 falas no resumo; o banco lido pelo Codex tinha 236/430 | diferença explicada pelo Codex (20 cenas/38 falas da referência nova) | registrado; nada a corrigir no banco |
| Detalhamento acrescenta `line_key` à 0033 | — | conferência refeita pelo Codex em memória: 70 tabelas, 236 cenas e 430 falas preservadas; sem erro de chave estrangeira (só o SQL, não o migrador) |
| A1: o ponto 4 reinstalava o corte automático no vídeo em Elementos | tabela por caminho; Elementos bloqueia (`reference_choice_required`) e nada é anexado sozinho | conferido em `production/flow.py` e `prompts/flow_refs.py`; testes 4.1–4.6 planejados |
| A2: o plano só comparava a revisão de conteúdo em `_changes` e `_blockers`; um roteiro gravado logo depois de um deslocamento podia nascer desatualizado | campo `block_content_revision` gravado e comparado por igualdade; `generation_heading` nos seis textos | seis pontos de recomposição localizados no código; aceites 13–18 planejados |
| E1: comparação podia se contaminar e medir só acertos | contextos separados, manifesto sha256, mesmos lotes, omissões contra lista feita antes | documento; não executado |

## Continuidade e retomada

**Ponto de retomada (05/10, depois da integração e da aplicação):**
1. Coletex decide o plano da Esteira autoral (`docs/planejamento/plano-esteira-autoral-2026-10-05.md`), com D-E1 a
   D-E3, e autoriza ou não a execução.
2. Pendentes e separados: Fase 2, R-1 e R-2.

**Etapa 7, execução da Fase 1** (05/10):
- Claude Code (`claude-opus-5-5`).
- **Skills invocadas:** `superpowers:executing-plans` e `superpowers:using-git-worktrees`.
- Detalhes, falhas F1–F13 e correções em `pesquisa/autoral-nativo-2026-10-05/registro-execucao.md`.

**Procedimento que funcionou** (candidato a skill de “implementar recorte com ensaio em cópia”):
1. Linha de base numa árvore congelada (`git archive`).
2. Implementação em TDD por tarefa, com commit a cada uma.
3. Suíte inteira sem editar a árvore enquanto ela roda.
4. Cópia nova dos dados com impressão linha a linha e workspaces pelo código antigo.
5. Servidor da cópia com o código novo (migra com backup).
6. Scripts de ensaio depurados numa cópia descartável e só depois rodados na cópia limpa.
7. Preservação conferida (linhas antigas, workspaces e banco real).
8. Capturas no computador e no celular, temas claro e escuro.
9. Relatório para avaliação.

**Etapa 7b, correções do parecer 199d3eb** (05/10):
- AF1 (validade da revisão mostrada e renovação de fontes) e AF2 (união com conflitos explícitos);
- VI1: ensaio só pela tela, 26/26.
- Lições registradas em `registro-execucao.md` (F14 e regras).
- **Skills invocadas:** nenhuma nova.

**Etapa 8, integração e aplicação** (05/10):
- procedimento coordenado executado: consumidores fechados; estado antes; backup com tags; fast-forward; suítes
  (807 e 328); `start.ps1` migrou 32 → 33 com backup automático; conferência estrita OK; principal reaberto; ramo e
  worktree encerrados.
- **Incidente menor:** o diretório vazio do worktree ficou preso pelo shell, e foi removido com `rmdir`.
- **Skills invocadas:** nenhuma nova.

**Etapa 8b, plano da Esteira autoral** (05/10):
- só documento, sem implementar;
- leitura de `pipeline/service.py` (`build_pipeline`, `_images_stage`, `run_pipeline`, `_execute`),
  `authored/script.py`, `authored/materialize.py`, `review/sets.py`, `prompts/proposals.py`, dos testes
  `test_esteira.py`, `test_obra_autoral_vinculos.py`, `quadro_aprovado.py` e da Esteira na interface;
- **achados:** as fontes do roteiro guardam o estado do item, o que daria laço “aprovar item → roteiro desatualizado”
  (regra D-E2); e o MCP não tem ferramenta da Esteira (D-E3);
- **Skills invocadas:** `superpowers:writing-plans`.

**Etapa 8c, revisão 2 do plano da Esteira (parecer EA1/EA2)** (05/10):
- só documento;
- leitura de `authored/script.py` (`propose_script`, `decide_script`, `script_view_in`), `library/service.py`
  (`update_variant`, `delete_variant`, `delete_entity`, `record_library_decision`), `AuthoredScript.tsx`, dos testes
  `test_obra_autoral_roteiro.py`, `test_ficha_protecao_fontes.py` e `obra-autoral.test.tsx`, e do parecer FD1/FD2
  (`REVISAO-FICHA-DRAMATICA-545b2c6`);
- **decisão de desenho:** uma função de classificação, usada pela vista, pela aprovação e pela Esteira. Propor com
  leitura velha continua recusado, para não gravar um estado que ninguém leu;
- **achado lateral:** remover item ou aparência na Biblioteca mexe nos vínculos das cenas autorais sem
  `authored_owned`; registrado, sem mudança neste recorte;
- **Skills invocadas:** nenhuma nova (formato do `superpowers:writing-plans` mantido).

**Etapa 8d, ajustes da validação da revisão 2** (05/10):
- Coletex aceitou a revisão 2 (`d7dc5ca`) depois de conferir as premissas contra o código: 7 de 7, numa pasta fora do
  repositório;
- dois ajustes de documento:
  - descrição de `get_authored_script` (`mcp/server.py`) e um teste no MCP, levando a 21 testes de backend;
  - item só no elenco da história (“não citado em nenhuma cena”; a Esteira não trava nenhuma cena);
- **lição:** contrato novo de uma vista também precisa chegar à descrição da ferramenta do MCP que a devolve, senão o
  agente interpreta os campos pela regra antiga;
- **Skills invocadas:** nenhuma.

**Etapa 9, Esteira autoral executada** (05/10, ramo `claude/esteira-autoral`):
- Tarefas 1–5 em TDD (`7bb5bd0`…`577b5d0`). Tarefa 6: cópia nova, critério 1, ensaios pelo MCP e pela instância de
  agente e pela tela, preservação.
- Correções achadas no ensaio: `1ccdd41` e `1c34257`.
- **Skills invocadas:** `superpowers:executing-plans`.
- Detalhes, falhas (E1–E3 e T6-1…T6-6) e lições em `pesquisa/esteira-autoral-2026-10-05/registro-execucao.md` e
  `RELATORIO-ENSAIO.md`.
- **Lição para skill:** olhar as capturas, não só as conferências. Dois defeitos de tela só apareceram nelas.

**Etapa 9b, EA3** (05/10):
- acabamento pedido pelo Codex (`3304f76`): a Esteira autoral fala do roteiro autoral aprovado e esconde “Criar
  adaptação”;
- 2 testes de componente e 8 conferências na cópia.

**Etapa 10, integração da Esteira autoral** (05/10, aceite de Coletex):
- mesmo procedimento coordenado da Fase 1, sem migração;
- passos: 8742 parada → impressão e backup do real → etiquetas → fast-forward para `bafc019` → suítes na `main`
  (828/335) → 8742 reaberta pelo `start.ps1` → conferência estrita OK → 8797 parada, ramo e worktree encerrados;
- **Skills invocadas:** nenhuma nova;
- **candidato a skill “integrar recorte aceito sem migração”:** igual ao da Fase 1, mais a conferência de que a 8742
  serve o `dist` novo e de que a Esteira de cada projeto pela API é igual à do código da `main`.

**Etapa 11, plano revisado da Fase 2** (05/10, só documento; base `6a1ac93` → `519f645`):
- **Leitura do código atual:**
  - `timeline/service.py`, `outputs.py`, `jobs.py`;
  - `exports/ffmpeg.py`, `capcut.py`;
  - `production/flow.py` (`speech_end_us`, `last_sound_us`, `approved_results`), `production/returns.py`
    (`audio_check`);
  - `jobs/service.py` (`reconcile`) e `worker.py`;
  - `domain/assembly.py`, `authored/origin.py`;
  - migrações 0008/0012/0025 (`assembly_outputs`, colunas de `generation_results`);
  - rotas de montagem em `api/app.py`, ferramentas do MCP;
  - `AssemblySection.tsx` e a tela da cena;
  - nomes dos testes de `test_montagem.py` e `test_jobs.py`.
- **Ferramentas:** Read, Grep, Bash, Write, Edit. Leitura somente do backup da integração, para conferir as fichas.
- **Skills invocadas:** `superpowers:writing-plans`.
- **Desvio de formato:** o plano dá contratos, interfaces e testes nomeados, sem o código completo de cada passo. É
  um estudo pedido como documento; o código entra na execução, por TDD.
- **Falha registrada:** um comando com `python -` sobrando ficou esperando entrada e foi parado; as tabelas foram
  lidas direto das migrações.
- **Lição para skill:** antes de planejar uma fase, ler os CHECKs das tabelas e o `reconcile` das tarefas. Os dois
  mudaram o desenho (migração obrigatória; exportação que se repetiria sozinha).

**Etapa 11b, revisão 2 do plano da Fase 2 (MF1–MF4)** (05/10, só documento; base `0fa4254` → `c6a3c40`):
- leitura da revisão do Codex e da evidência `audio-em-memoria.json`;
- conta, à mão, de p10/p90/limiar para cada caso de teste da classificação. Um caso estava errado (estalos raros caem
  em “contínuo”) e foi corrigido antes do commit;
- **Skills:** nenhuma nova (formato do `superpowers:writing-plans` mantido);
- **lição para skill:** quando um contrato classifica sinais, escrever a ordem das regras e conferir cada caso de
  teste com números, porque categorias sobrepostas (silêncio × contínuo) só aparecem nas contas.

**Etapa 12, piloto real — lote 1 C02–C04** (06/10, Flow real, agente; a 1ª prova C07 de 05/10 está em
`entrega-claude/frentes/claude-terminal/piloto-execucao-2026-10-05/REGISTRO-EXECUCAO.md`):
- C07 com revisão concluída (aprovação de Coletex registrada pelo agente); C02–C04 do roteiro aprovado ao clipe
  importado em uso provisório, 1 tentativa cada, 24 créditos; prévia do trecho 02–04;
- **ferramentas:** REST da 8799 (fichas, roteiros, Esteira, filas, revisões, montagem), fila do estúdio + extensão
  .25, TVideo (faster-whisper small offline) e FFmpeg para as medidas; Read para olhar cada imagem e as folhas de
  quadros;
- **skills invocadas:** nenhuma;
- **falhas:** script esperando 200 onde a criação de fila responde 201 (fila retomada, sem duplicar); extensão
  offline até Coletex abrir o painel lateral;
- **candidato a skill “lote de cenas no Flow”:** conferir a Identidade compilada contra as fichas (F2-07) → “Quadro
  inicial” quando o começo da cena esconde alguém → imagens do vídeo (quem fala primeiro) → aprovar → quadros x2 →
  escolher olhando continuidade com as cenas já aprovadas (o mesmo bolo, o mesmo troféu) → vídeo uma cena por fila,
  com o custo lido igual ao previsto → medidas como indício → uso provisório → prévia do trecho → parar para a escuta.
  Detalhes em `entrega-claude/frentes/claude-terminal/lote1-2026-10-06/REGISTRO-EXECUCAO-LOTE1.md`.

**Etapa 13, integração F2-08 + piloto real — lote 2 C09/C05/C08** (06/10):
- integração sem migração antes de qualquer decisão do piloto (`pesquisa/integracao-f208-2026-10-06/REGISTRO.md`):
  retrato pela API com os serviços no ar → parar só os processos do estúdio (porta + linha de comando) → impressão,
  backup, hashes de `projects/` → tags → `merge --no-ff` → suíte backend (962/1/1) → reabrir → conferência estrita →
  encerrar ramo/worktree;
- lote 2: C02–C04 concluídas com a avaliação de Coletex; Evitar R6 só na C05; quadros em 3 rodadas grátis; 3 vídeos em
  1 tentativa (21 créditos); prévias 02–05 e 07–09;
- **ferramentas:** git, REST 8799, fila + extensão .25, pytest, TVideo/FFmpeg, Read para as imagens;
- **skills invocadas:** nenhuma;
- **falhas:** conferência estrita comparando campos voláteis (heartbeat da extensão, `checked_at` das ferramentas) —
  1ª execução falhou só por eles; critérios de fala enviados para cena sem fala (422); errata do ASR da C04 no lote 1;
- **lições para a skill “lote de cenas no Flow”:** (1) quadro A grátis: refazer com redação melhor em vez de aceitar
  rosto escondido; (2) “virar-se para X” → pôr a câmera do lado de X; (3) descrever objetos recorrentes como na cena
  aprovada (o bolo “liso, sem cobertura”); (4) com 4 imagens no Elementos o vídeo pode ignorar o quadro A — conferir
  o primeiro quadro do vídeo contra o quadro A; (5) conferências de integração devem listar os campos voláteis
  conhecidos.

**Etapa 14, refação autorizada da C08** (06/10, 1 tentativa, 7 créditos; registro em
`entrega-claude/frentes/claude-terminal/refacao-c08-2026-10-06/REGISTRO-REFACAO-C08.md`):
- C05/C09 concluídas com aprovação geral; C08 rev. 8 só com a Continuidade (direção do Codex corrigida contra o quadro A
  real); pacote `7a8598`; envio único incerto resolvido por “verify” (procura sem reenvio); novo em uso provisório com
  `replace`; anterior rejeitado com motivo, arquivo intacto; prévia 07–09;
- **ferramentas:** REST 8799, fila + extensão .25, TVideo/FFmpeg, Read para quadro A e folhas de quadros;
- **skills invocadas:** nenhuma;
- **falhas:** leitura da caixa com a aba fora da grade (clique de Coletex); blocos estranhos na grade → envio incerto;
  `already_approved` ao pôr o novo em uso;
- **lições para a skill “refação”:** (1) conferir a direção proposta pixel a pixel contra o quadro A antes de enviar;
  (2) envio incerto → `verify`, nunca reenvio; (3) trocar resultado em uso = `replace` + motivo no anterior; (4) texto
  explícito corrigiu roupas e objetos, não a arquitetura do cenário (falha registrada, causa não assumida).

**Etapa 15, piloto real — lote 3 (C06, C10; C11 parada)** (06/10; registro em
`entrega-claude/frentes/claude-terminal/lote3-preparo-2026-10-06/REGISTRO-LOTE3.md`):
- quadros A → continuidade e contato físico escritos contra o quadro A real → **grep de cada orientação no texto do
  pacote** antes de enviar → um vídeo por vez com conferência antes do próximo → parada na divergência importante;
- **ferramentas:** REST 8799, fila + extensão .25, TVideo/FFmpeg, Read para quadros e folhas;
- **skills invocadas:** nenhuma;
- **falhas/achados:** C10 com identidade humanizada apesar de quadro A e direção corretos; os três vídeos com 4 imagens
  derivaram (padrão, não prova);
- **lição para a skill “lote de cenas no Flow”:** com orçamento por cena e parada em divergência, conferir cada clipe
  antes de enviar o seguinte é o que segura o gasto (a C11 não foi gasta).

**Ao executar:** cada tarefa atualiza este registro (etapa, testes realmente rodados, falhas).

**Etapa 15b — revisão visual do Codex e futura skill** (06/10, somente registro):
- detalhamento em [Revisão visual do piloto](piloto-revisao-visual-2026-10-06.md): fontes, arquivos/hashes, método de comparação, casos C05/C08/C06/C10, erros da direção proposta, adendo da porta ausente do texto enviado, feedback de Coletex e propostas não executadas;
- catálogo de casos em `../exercicios/casos-revisao-visual-piloto-2026-10-06.json`, candidato P-H;
- **limite corrigido:** Codex viu quadros amostrados; não conferiu todos os frames ou ouviu áudio. “Pixel a pixel” não descreve a cobertura demonstrada;
- C08 nova concluída por aprovação geral; C06 provisória; C10 com divergência de identidade. Claude parou antes de C11. Total identificado 82; os 10 restantes eram para C11, redistribuição para refação C10 ainda depende de Coletex;
- comparar menos referências na mesma cena é proposta, não execução nem prova de que quatro causam deriva. Nenhuma skill criada/instalada/validada. Autorizações históricas abaixo não substituem as posteriores registradas na coordenação.

**Etapa 16 — teste de refação da C10 com dois anexos (quadro A + Framboesa)** (06/10; registro em
`entrega-claude/frentes/claude-terminal/refacao-c10-2026-10-06/REGISTRO-REFACAO-C10.md`):
- **Variável do teste:** só as imagens do vídeo (de quadro A + 3 para quadro A + Framboesa). Roteiro rev. 7 com `fields`
  e texto compilado iguais (conferido); texto do pacote `8ed9a9` **idêntico byte a byte** ao da tentativa anterior
  (`cmp`, sha `d4f606b5…`); referências “parcial” (Romã e Melancia só pelo texto e pelo quadro A), como desenhado.
- **Resultado do teste: nenhum.** O envio foi aceito (10 créditos lidos), mas a fila importou de novo o arquivo da
  tentativa anterior (mesmo sha `ee25373e…`, mesmo bloco `2cf56236`, mesmo `edit_id`).
- **Causa verificada (defeito de produto, não corrigido aqui):** linha de base com `…/video/<id>` e resultado com
  `…/image/<id>` para o mesmo bloco → bloco antigo tratado como novo; com texto idêntico, o histórico “confere”.
  Antes não aparecia porque cada envio tinha texto diferente.
- **Nada se conclui sobre a quantidade de imagens.** O teste continua em aberto até o vídeo novo ser trazido.
- **Ferramentas:** REST 8799, fila + extensão .25, sqlite em leitura (linha de base e opções), `cmp`/sha256.
  **Skills invocadas:** nenhuma.
- **Falha minha:** cópia do texto gravada com `write_text` (CRLF no Windows) deu sha diferente; regravada byte a byte
  do zip.
- **Lições para skills:** (1) **refação com o mesmo texto exige conferir que o sha do arquivo importado é diferente
  de todas as tentativas anteriores** do item; (2) um “resultado” em ~17 s para um vídeo de 6 s é sinal de bloco
  antigo; (3) gravar evidência de texto sempre com bytes, nunca com `write_text`; (4) teste de variável única: registrar
  o diff exato do texto e dos anexos antes de enviar.

**Etapa 17 — integração F2-09/FQ1** (06/10; `pesquisa/integracao-f209-2026-10-06/REGISTRO.md`):
- mesmo procedimento da F2-08 (retrato pela API → parar só o estúdio → impressão/backup/hashes → tags → `merge --no-ff`
  da ponta aceita → suítes → reabrir → conferência estrita → encerrar ramo), com **`docs/STATUS.md` alterado nos dois
  lados**: `merge --no-commit` e conferência à mão de que todas as linhas novas de cada lado ficaram (4 + 30) antes do
  commit;
- verificações em coletas separadas: backend 979/1/1, frontend `npm run check` 347, extensão 34/34 (`node --test` um a um);
  o frontend depois do backend, não em paralelo (teste do FFmpeg sensível a tempo);
- extensão sem empacotar no **Edge** (descoberto em `Secure Preferences`, leitura): recarregar é clique humano; vigia no
  batimento até `.26`. **Skills:** nenhuma.

**Etapa 18 — recuperação da C10 sem reenvio** (06/10; `refacao-c10-2026-10-06/REGISTRO-REFACAO-C10.md`, etapa 2):
- `search_result` na mesma tentativa; provas de não reenvio: 1 tentativa no item, `timings.clique` igual, `may_have_spent`
  inalterado; candidatos conhecidos excluídos com motivo; candidato único; sha diferente do antigo antes de comparar;
- comparação com o quadro A por folha de quadros, quadros inteiros na mesma altura e recorte das mãos em resolução cheia
  (o recorte mostrou um segundo contato, com a Romã, que a folha só sugeria);
- **lições para skills:** (1) a recuperação é etapa separada da integração, com pré-condições conferidas; (2) recortar em
  resolução cheia a região do contato físico pedido; (3) o teste de variável (dois anexos) é um par de amostras — registrar
  sem conclusão causal. **Skills:** nenhuma.

**Etapa 19 — conclusão autônoma do piloto (C11, C01, C12, montagem final)** (06/10;
`entrega-claude/frentes/claude-terminal/conclusao-2026-10-06/AVALIACAO-CONSOLIDADA-PILOTO.md`):
- ciclo por cena: revisão explícita do roteiro (só a Continuidade e as imagens do vídeo) → pacote com o texto conferido
  nos bytes do zip → envio com leitura de preço → `verify` se incerto (sem reenvio) → hash, quadros inteiros contra o
  quadro A, recorte do contato físico, ASR/energia como indício → uso provisório (agente) ou refação com hipótese;
- refação da C11 justificada por defeito concreto (pele humana nas duas sem referência) e hipótese explícita (as três
  referências + frase de corpos e rostos) → corrigiu; C01 sem refação (o remédio mudaria a direção);
- montagem: prévia completa, **marcação final pelo agente delegado** (o estúdio grava autor e blocos provisórios), MP4
  final; nenhuma edição de áudio fora do estúdio (o estúdio não tem ganho por bloco);
- **ferramentas:** REST 8799, fila + extensão .26, TVideo/FFmpeg (ASR, loudness por cena), Read para quadros;
  **skills:** nenhuma; **gasto:** 40 (piloto 132 conservador).
- **Candidatos a skill:** “cena no Flow com conferência visual” (o ciclo acima) e “fechamento de obra” (linha do tempo
  completa → prévia → marcação final com provisórios explícitos → MP4 → loudness por cena).

## Autorização

- **Autorizado (05/10):** D-P2, D-P2b e D-P3; implementar a Fase 1 numa cópia nova, a partir da `main`; integrar à
  `main` depois do aceite.
- **Não autorizado:**
  - Fase 2;
  - geração, chamadas pagas, Flow;
  - aplicar ao banco principal sem autorização própria;
  - R-1 e R-2.
