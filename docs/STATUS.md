# STATUS — AlterLife Studio

## INT29 — Os 7 pontos do teste de ponta a ponta de 12/10, aplicada e enviada — 13/10/2026

- main `a35181d` (ramo `claude/e2e-correcoes`), sem migração; tags `antes-int29`/`archive/int29-aceita`; backup
  `antes-int29-studio-v63-…Z.sqlite3` (integrity ok, 21 projetos); nada em andamento antes.
- Voz liga o motor local ao gerar (sem motor: manda rodar instalar-tudo.bat); conversa de Para aprovar conhece o lote;
  tempo de segmento tolerante no Laboratório ("0,00 s"); lixeira nomeada; Novo episódio só diz "não há anterior" com
  a resposta atual; História de obra autoral leva ao Roteiro; conexão principal do Flow igual no topo e na Produção.
- Não reproduzido em teste: o piscar de "não há anterior" (um quadro de renderização); o teste cobre o "Carregando".
- Testes: backend 1835 passed, 2 skipped, 1 xfailed; frontend 736/736. 8742 e 8799 religados, dist novo servido.

## INT28 — Decidir só em Para aprovar, aplicada e enviada — 13/10/2026

- main `a1971fc` (ramo `claude/decisoes-para-aprovar`: `ad4c01d` + `a1971fc`), sem migração; tags `antes-int28` e
  `archive/int28-aceita`; backup `antes-int28-studio-v63-…Z.sqlite3` (integrity ok, 21 projetos); nada em andamento antes.
- Para aprovar recebe roteiro autoral e sinopse propostos, prompt pronto para aprovar, ficha dramática proposta, proposta
  de voz (só a pessoa) e cena sem aprovação que já tem prompt; a "Revisão em conjunto desta cena" abre lá (?cena=).
  Páginas trocam Aprovar/Recusar por "Decidir em Para aprovar" (link com ?origem=&pedido=&voltar=).
- Fica no Estúdio: aprovação das cenas de vídeo só analisado, sem prompt (176 nos dados reais).
- Testes: backend 1823 passed, 2 skipped, 1 xfailed; frontend 732/732. 8742 e 8799 religados; Para aprovar com as 3
  cenas nas duas instâncias; 8742 serve o dist novo.

## INT27 — T67 (arquivar) + entrega completa, aplicada e enviada ao GitHub — 13/10/2026

- main `d69bec8` = `ae51ac2` + T67 (`b980beb`) + entrega completa (`44ee0de`), merges `--no-ff`; tags `antes-int27`
  e `archive/int27-aceita`. Banco v62 → **v63** (0063 `archived_items`); backup `antes-int27-studio-v62-…Z.sqlite3`
  (integrity ok, 21 projetos) além do automático do start.ps1. Antes: 0 trocas enviadas, 0 Gemini, 0 filas, 0 tarefas.
- T67: arquivar pela tela em 8 tipos (filtros nas listas e em Para aprovar; bloqueios de item em andamento);
  Mais → Arquivados com Restaurar; "Remover da biblioteca" à vista no passo Conferir.
- Entrega completa: TVideo e vTower em `ferramentas/` (só código; versões travadas dos ambientes de referência);
  busca Área de Trabalho → `ferramentas/`; Laboratório usa o Python do TVideo quando falta o ambiente de pesquisa;
  `instalar-tudo.bat`. Ensaio num clone novo (`C:\Users\Coletex\dramatika-ensaio-1310`, `-SemWinget -SemExtensao`,
  Área de Trabalho desligada): saída 0; ferramentas `available` no clone; transcrição real pelo TVideo/base.
  Corrigido no ensaio: `instalar-motor-voz.ps1` parava numa máquina sem torch (stderr com `Stop` no PS 5.1).
- Testes do ramo de integração: backend **1815 passed, 2 skipped, 1 xfailed**; frontend **726/726** (uma rodada
  concorrente com o backend teve 1 falha de tempo; duas rodadas isoladas, 726/726).
- 8742 e 8799 religados por `reiniciar-estudio.ps1`; `/api/arquivados` responde nos dois; 8742 serve o dist novo.
- README virou página inicial; o texto anterior está em `docs/HISTORICO-DAS-ETAPAS.md`. Push da `main` para
  `Coletex-AI/alterlife-studio` (privado) autorizado por Coletex em 13/10.
- Não validado: Windows realmente limpo (o ensaio usou programas já instalados; winget não exercitado).

## T65 — Corpo compatível no Novo vídeo, entrega isolada — 12/10/2026

- Implementação `163f09a`; main `f7d3209` (interface v62/conversa global) mesclada no ramo por `6a89d7a`.
  Ramo `codex/t65-corpo-compativel`, worktree `worktrees/t65-corpo-compativel-2`; não integrado/aplicado.
- Corpo por revisão/hash/trecho, cache absoluto reutilizável entre influencers; referência aprovada e
  congelada no pedido. RT-DETR/ViTPose locais Apache-2.0, extra `body` com PyTorch CPU; sem downloads implícitos.
- Novo vídeo/galeria: etiquetas, cobertura, filtro Só compatíveis e nota no orçamento. Aviso não bloqueia.
- Conferência: intervalos de 2 s consecutivos abaixo de 0,85; ausência de medida não vira zero nem falha de geração.
- Continuação v62 em cópia do kit T65 anterior, sem reler banco/mídias reais nem repetir inferência:
  escadaria fonte 0,59, resultado 0,65 com avisos 0–1 s / 12–13 s; caminhonete fonte 0,99,
  resultado 1,03 sem aviso. Chromium headless/mudo, temas escuro/claro, build/API reais, porta própria 8866 encerrada.
- T65 não exige migração; 0062 da A01 preservada, **0063 livre**. Sem edição própria em Influencers/ficha,
  `PersonSwaps.tsx` ou `App.tsx`; alterações da main incorporadas pelo merge.
- Backend da área **88 passaram / 1 opcional ignorado**; frontend completo **702/702 em 81 arquivos**.
  Typecheck/build, ruff (`--select F`) e lock CPU aprovados. Cópia v61→v62, **0 jobs/envios/reservas**,
  2 pedidos históricos e 5 caches intactos. Notas/filtro/orçamento/conferência exercitados nos 2 temas.
  Evidências e relatório em `entrega-claude/frentes/codex-dev4/resultados/T65/`.
- Sem banco real, portas 8742/8799, gasto, nova geração de provedor, merge na main ou push.

## UX-S8 — Biblioteca: busca e itens existentes primeiro, entrega isolada — 12/10/2026

- Ramo `claude/ux-s8-biblioteca`, worktree `worktrees/ux-s8-biblioteca`. Trabalho `0fbb6c8`
  renomeado para commit limpo `b1442f6`; main `8141ecf` mesclada localmente em `a01fed2`, sem conflitos.
- Biblioteca geral: busca de projeto/item, filtros Séries · Avulsos · Testes, lista compacta com capa.
  Biblioteca do projeto: busca de nome/aparência, filtros Elenco · Cenários · Objetos, itens primeiro;
  cadastro/importação em Adicionar e arquivamento em Mais ações.
- Pendências por item levam a `#/para-aprovar?item=<id>`; URLs antigas, Ctrl+K e ShowDestination
  preservados. Catálogo ganha apenas `cover_asset_id` opcional; nenhuma rota HTTP ou ferramenta MCP removida.
- Após a mesclagem, fixture atualizada para `PendingItem.entity_name`. Typecheck/build aprovados;
  frontend **673/673 em 79 arquivos**, recorte Biblioteca/caixa/atalhos **53/53** (incluído no total).
  Backend Biblioteca/adaptação/caixa/lote **58/58**, MCP **12/12**. FFmpeg do Chocolatey usado após
  falha de preparação com `libx264` ausente no FFmpeg do Conda; produto não alterado para contornar o ambiente.
- Edge headless/mudo, 1440×900, porta própria **18688**, cópia anterior em `%TEMP%/ux-s8-dados`;
  workers/lifespan desligados. **26 verificações**, **10 prints finais**, **0 erros JS**, **0 overflow horizontal**.
  Jonny a **512 px** do topo; geral **1333 px**, projeto **1934 px** com Adicionar fechado.
- Prints antes e depois, JSON e relatório em `entrega-claude/frentes/claude-omp5/resultados/UX-S8/`.
  Antes preservado da rodada ClaudeOMP, não recapturado. Servidor isolado encerrado.
- Sem acesso ao banco real, uso das portas 8742/8799, gasto, integração na main ou push nesta continuação.
  Sem geração/importação/aprovação real, transporte MCP externo, suíte backend completa ou validação móvel.
## UX-S9 — Séries com capas, entrega isolada — 12/10/2026

- Ramo `codex/ux-s9-series`, worktree `worktrees/ux-s9-series`; base atualizada com `main` INT19 `8141ecf`.
  Sem integração na main, push, banco real, portas 8742/8799, geração ou gasto.
- Início: um cartão por série, contagem de episódios/vídeos disponíveis e último episódio. Capa abre
  `#/series?serie=…`, com miniaturas, roteiro/cenas/pronto/postado e próximo passo; rotas antigas preservadas.
- Capas usam quadro existente ou quadro pausado/mudo do MP4 final, no tempo da Publicação, sem gerar imagens.
  Vídeo de origem/arquivo ausente não conta como final; falha da Publicação não vira zero vídeos.
- Influencer fora de Séries; pilotos e projetos soltos em Avulsos; testes no Arquivo recolhido e reversível.
  Organização salva somente no navegador; nenhum projeto é apagado ou alterado no banco.
- Edge 155 headless/mudo, 1440×900, nos dois temas, em cópia de snapshot congelado INT19:
  19 projetos, 9 episódios, 4 arquivos de vídeo disponíveis. Capa do final aos 68 s conferida;
  série recarregável, 9 miniaturas/próximos passos, volta, restauração persistente/rearquivamento e rotas antigas exercitados.
- Verificação final: **670/670 testes em 78 arquivos**, typecheck e build aprovados. Regressões da capa sem
  `cover_frame_id`, precedência da Publicação e Arquivo persistente; teste de edição aguarda hidratação antes de digitar.
  Avisos observados: `scrollTo` não implementado no jsdom e bundle acima de 500 kB.
- Evidências em `entrega-claude/frentes/codex-dev2/resultados/UX-S9/`: prints antes/depois da INT19 na mesma cópia.
  Um quadro vinculado está ausente no snapshot e responde 404; depois mostra Sem capa. Arquivos externos não copiados.
  Nenhum erro JavaScript ou acesso externo/escrita do navegador observado. MCP end-to-end e serviços reais não exercitados.
## A01 — Conversa global por texto/voz, entregue no ramo, não integrada — 12/10/2026

- Continuação de `c6e8582`, ramo `codex/a01-conversa-global`, worktree `worktrees/a01-conversa-global`.
  `main` `8141ecf` incorporada por `a3b45ed`; migração A01 renumerada para **0062** em `a324266`,
  preservando 0060 X03 e 0061 T60/V06. Nenhum merge na main nem push.
- Conversa disponível sem projeto, com Enter/Enviar, rota e conteúdo visível; histórico de 12 turnos por página.
  Modelo/voz e contratos MCP existentes preservados; nenhuma alteração própria na navegação do `App.tsx`.
- Pedido ao agente fica aberto; troca fica em `awaiting_confirmation`, sem reserva ou envio, com link para
  a conferência existente. Ficha Gemini mostra prompts sem fila; criar a ficha exige confirmação humana.
  Aprovar, gastar, identidade e excluir retornam link e “falta o seu clique”.
- API por projeto preservada, inclusive áudio binário, `operation_id` e histórico anterior à A01.
  Regressão comprovada antes (404) e depois (teste aprovado). Rotas globais adicionadas, não substituem as antigas.
- Backend focado **72/72**; frontend **675/675 em 78 arquivos**, com `--maxWorkers=2 --testTimeout=15000`;
  conversa **11/11**, typecheck/build e ruff (`--select F`) aprovados. Rodada frontend padrão anterior:
  **674 passaram / 1 timeout de 5 s** em fala longa de `obra-autoral`, sem alterar esse teste.
- Tentativa de suíte backend completa encerrada pelo limite do comando (**1.200 s**), depois do progresso de 60%;
  sem resumo final, não considerada aprovada. Limpeza final do teste Gemini: **1/1**, mantendo a invariante
  de não criar fila/candidato e retirando asserts de cópia de campos/prompts.
- Edge headless/mudo, build real: **25 turnos / 14 rotas / 2 temas / 19 prints**; histórico restaurado e
  recarregado, Enter, cancelamento da ficha e link da troca exercitados; **0 erros JS, 0 áudio, 0 microfone**.
  “Antes” usa cópia imutável de `8141ecf`; não usa alterações de navegação em andamento no checkout principal.
- Dados sintéticos v61 copiados para v62, backup automático; **104 tabelas / 22 linhas** fora das alterações
  esperadas idênticas; 1 pedido aberto, 1 troca aguardando confirmação, **0 reservas/jobs/fichas Gemini/pedidos de imagem/candidatos**.
  Só portas próprias 8826/8827, já encerradas; scaffolds removidos. Nada no banco real ou em 8742/8799.
- Smoke usa substituto determinístico de modelo/transcrição, com conexões de saída bloqueadas: **0 chamadas de
  provedor**. Não valida entendimento do modelo real, gravação/transcrição real, reprodução de voz, geração ou envio.
- MCP real por stdio na cópia: **84 ferramentas**, projeto sintético e pedido A01 aberto lidos pelo protocolo;
  nenhum claim, proposta, decisão ou provedor chamado. Evidência adicional em `smoke-mcp.json`.
- Evidências e relatório em `entrega-claude/frentes/codex-omp/resultados/A01/`; operação em `docs/OPERACAO.md` §12.

## INT19 — T60 + U08 + L20 + V06, montada e ensaiada, não aplicada — 12/10/2026

- Base INT18 `d20244c` (inclui main `d3908f6`), ramo `claude/integracao-1210b`, worktree `worktrees/integracao-1210b`.
- Merges `--no-ff` em ordem: T60 `f036e03`, U08 `b0b8f8e`, L20 `94d6f85`, V06 `623d279`.
  Nenhum merge separado de `438e5cd`: a 0060 canônica da X03 foi preservada, sem duplicação de conteúdo.
- V06 trazia `0060_lip_sync.sql`, colidindo com X03. SQL V06 incorporado integralmente ao fim da 0061 T60:
  coluna `audio_shift_us` e trigger de imutabilidade; destino v61, nenhuma 0062. Extensão idêntica à INT18, **.51**.
- Conflitos apenas aditivos em `docs/STATUS.md` (T60/L20); históricos de X03, P65, T62, T60 e L20 preservados.
- Frontend completo **669/669 em 78 arquivos** tanto com um worker quanto com workers padrão; typecheck/build.
  Extensão **88/88 Node**, **146/146 Vitest**. Timeout histórico de fala não reproduzido em seis rodadas controladas
  com um/dois workers (360/360 execuções), sem aumentar timeout ou alterar testes; causa exata não isolada.
- Kit `pesquisa/integracao-1210b/`, PARTE1/PARTE2, cópia nova de snapshot INT17; **v59 → v61**,
  conferência estrita **50/50**, 108 tabelas / 21.065 linhas antigas e 2.807 arquivos preservados.
  Backup próprio e único automático v59 conferidos; esquema/trigger V06 e valores T60 por movimento comparados.
- Desktop Edge headless/mudo: caixa agrupada, lote inicialmente bloqueado, análise L20 disponível, V06 com primeiro
  quadro e seleção de boca/rosto; sem envio, aprovação ou mutação. Atendente/modelos não iniciados.
  Servidores próprios 19901/19902 encerrados; nenhuma operação nas portas reais.
- Relatório, XMLs, JSONs e diagnóstico em `entrega-claude/frentes/codex-pesquisa/resultados/INT19/`.
  Sem banco real, gasto, geração por provedor, merge na main, push ou aplicação.
## UX-S5 — Personagens novos: decidir primeiro — 12/10/2026

- Base **d20244c** (INT18); ramo `claude/ux-s5-candidatos`, worktree `worktrees/ux-s5-candidatos`. Só frontend e docs;
  API, MCP, rotas antigas e `data-testid` (`cand-card`, `cand-drop`, `candidate-{id}`) preservados.
- Abas **Para decidir · Em andamento · Histórico** (Aprovados, Recusados, Retirados). Cartões com capa e vistas
  pequenas, 12 por página com Anterior/Próxima, busca pelo nome; **Conferir** abre as vistas grandes e as decisões de
  antes (inclusive Refazer só esta vista e Retirar). Importação atrás de **Importar**; proveniência em Detalhes de origem.
- Fila do Gemini resumida por personagem em Em andamento; recusa, vista parada e lote que parou ficam na faixa
  **Gemini web** em qualquer aba. `?candidato={id}` e `?aba=` novos; Para aprovar → Abrir leva à conferência do item;
  `ShowDestination` pede à página para revelar aba/página antes de destacar (`useRevealDestination`).
- Verificação: frontend **78 arquivos / 672 testes**, typecheck e build aprovados (9 testes novos). Smoke Edge
  headless/mudo na porta 19951 com cópia de dados: **29/29**; página de 31.974 px (35,5 telas) para 1.392 px (1,55).
  Relatório: `entrega-claude/frentes/claude-omp4/resultados/UX-S5/`.

## X03 — Identidade por vista e refação isolada — 12/10/2026

- Base `main` **5f19af7**; ramo `codex/x03-identidade-vista`, worktree `worktrees/x03-identidade-vista`.
- Migração **0060** só em bancos temporários. Extensão intocada; sem integração, push, geração ou gasto.
- Cada vista de personagem e os quatro recortes da folha são comparados com a frente: divergência recebe
  uma retentativa na mesma conversa com frente anexada e traços reforçados; segunda divergência para para
  conferência humana, sem candidato. Métricas e imagem recebida ficam visíveis.
- Calibração real Maracujá/Valquíria: alegria errada SIFT **0,0205**; closes/expressões consistentes
  **0,1342–0,3159**, limite **0,08**. Corpo **0,0131–0,1908**, limite **0,01**; distância HSV ≤ **0,45**.
  No conjunto medido: **1/1 divergência detectada, 15/15 controles preservados**; não é prova universal.
- **Refazer só esta vista**, API e botão: um pedido na conversa original, frente anexada, sem regenerá-la;
  nova ficha completa pendente com apenas uma vista trocada. Original e decisões preservados.
- Margem de recorte limitada ao meio do vão entre figuras; contatos reais corrigidos conferidos visualmente.
- Verificação: backend ampliado **88 passaram**; depois dos últimos ajustes, Gemini/identidade/vistas
  **59 passaram**, mais **1** caso de original aprovado. Frontend **76 arquivos / 651 testes**;
  typecheck, build e ruff aprovados. Smoke Edge headless/mudo: 2 tentativas de identidade, 1 pedido
  de refação, 6 vistas preservadas, nenhum overflow de botão/erro JS/requisição externa.
- Relatório e evidências: `entrega-claude/frentes/codex-dev3/resultados/X03/`. Gemini logado e geração real
  não exercitados; nenhuma alteração retroativa nas fichas reais.

## P65 — Instalação limpa e smoke TCP, entrega isolada — 12/10/2026

- Ramo `codex/p65-instalacao`, base `main` **1ff9cc7**; sem merge, push ou criação de destino remoto.
- Clone Git local, venv novo, lock Python com hashes, `npm ci` (115 pacotes), build (2045 módulos) e `pip check`
  concluídos no Windows 10, Python 3.13.12, Node 24.14.1. Caches de downloads usados, ambientes não copiados.
- Equivalente manual documentado: servidor real em **127.0.0.1:8795**, dados/inspeções/Laboratório/workspace
  próprios, sem `alterlife.toml` copiado ou inicialização de atendente/instância agente.
- HTTP: início **200**, projetos inicialmente **[]**, criação sintética **201** e persistência. Edge **155.0.4283.45**
  headless/mudo abriu **24 páginas** sem exceções JavaScript. Montagem/Edição produziram três **422 `no_media`**
  esperados para projeto sem vídeo; não esconder essas respostas nem classificá-las como dependência quebrada.
- `INSTALACAO.md` troca branch histórica por `main`, duas portas por uma instância em 8795, atualiza nomes
  de telas/compatibilidade Node e inclui smoke PowerShell/Edge e encerramento. README/Operação apontam para o roteiro.
- Evidências e tempos: `entrega-claude/frentes/codex-dev3/resultados/P65/`. O ensaio usa computador com
  pré-requisitos existentes: não certifica Windows do zero, perfil completo, TVideo/vTower, contas ou GitHub privado.

## L20 — Analisar um link do Laboratório, entrega isolada — 12/10/2026

- Ramo `codex/l20-analise-link`, base `main` **1ff9cc7**, worktree `worktrees/l20-analise-link`.
  Sem banco real, portas 8742/8799, geração, gasto pago, merge ou push.
- Botão **Analisar este link** com fila durável, progresso, cancelamento e recarga. vTower + proxy pelo
  `pesquisa/lab-baixar/baixar.py` → quadros de origem a cada 0,2 s → Whisper local offline → Codex/OMP → proposta.
- PTS reais por quadro e duração FFprobe; ASR alinhado ao início da faixa de áudio. Síntese seleciona evidências
  existentes; citações são montadas pelo código. OCR/observações visuais separados do ASR; interpretação marcada.
- Ficha sempre proposta, sem aprovação. Gravador agora somente insere, com transação de escrita e 409 se já existe
  qualquer ficha. Corrida entre proponentes preserva a primeira. Post apagado/privado tem negativa persistente por URL;
  nenhum giro de proxy ou retomada depois da negativa.
- 64 testes backend tocados passaram; os dois casos de sobrescrita falharam antes e passaram depois.
  Frontend Laboratório/progresso: 39 passes; typecheck/build aprovados. Suíte frontend: 650 passes e um timeout de
  5 s em `obra-autoral.test.tsx` (sem alteração desse arquivo; não declarado como sucesso da suíte).
- Três links reais do inventário E08 → três propostas isoladas: **305/335/361 quadros** e **24/25/19 segmentos**
  Whisper. Comparação por sete campos com E08/E12; primeiro download recuperado manualmente pelo proxy já funcional.
  Final aberto exercitado em resíntese separada, sem substituir a proposta inicial. Lacunas delimitadas por lote.
  Cenas usam o campo `texto` existente; desktop mostra descrição/citações e selo compacto, sem ajuste móvel.
- Edge headless/mudo, API e dados isolados: clique → 202 → fila, recarga preserva job, cancelamento e negativa privada
  bloqueada com 422. Nenhuma geração ou envio da fixture. Evidências em
  `entrega-claude/frentes/codex-omp/resultados/L20/`; operação em `OPERACAO.md`, seção L20.

## T62 — Originais Fenaky no lugar das cópias leves, entrega isolada — 12/10/2026

- Ramo `claude/t62-fenaky-originais` a partir da `main` **ea19974**; sem migração, sem merge e sem push.
- `scripts/fenaky_originais.py` copia (nunca move nem sobrescreve) `Downloads/fenaky-original-<id>.mp4` para
  `videos/originais/<id>.mp4` quando a duração bate com a cópia leve (± 0,2 s) e regrava o
  `manifesto-originais.json` (sha256, bytes, largura, altura, duração; origem anterior preservada; versão anterior
  guardada ao lado). `--simular` só confere.
- Importação Fenaky: movimento ainda com a cópia leve ganha revisão nova (`change_kind` `original`) com o original —
  mesmo id, trecho e conferências; derivados refeitos; cópia leve fica na pasta. Receita já ligada ou gêmeo pela
  mesma cópia leve nunca cria segundo movimento. Resultado traz `upgraded`. Posts presos à revisão anterior passam a
  pedir a escolha da revisão nova, como em qualquer revisão de movimento.
## T60 — Emendas inteligentes e pessoa anônima — 12/10/2026 (entregue para revisão, não integrado)

- Ramo `claude/t60-troca-emendas`, base `ea19974`. Trabalho herdado de `87e8a34` concluído sem banco real,
  listeners em 8742/8799, Flow real, gasto, merge na main ou push; `referencias.py` preservado.
- Emendas medidas no vídeo-fonte com Haar frontal/nitidez, escolhidas juntas entre 7 e 10 s quando possível.
  Piso conservador de 4 s também no último trecho; cortes entre 10 e 11 s usam 4–10 s para não violar esse piso.
  Orçamento e pedido usam os mesmos pontos; nenhum envio adicional para melhorar a emenda.
- Migração T60 **0061**: conferência trivalente de pessoa anônima; lista T61 de 126 vídeos (84 anônimas,
  16 riscos de figura pública/marca, 26 dúvidas). Apenas Flow Omni bloqueia sem confirmação positiva;
  motivo e conferência no Novo vídeo. Conferência desfeita também bloqueia o clique posterior.
- A **0060 é da X03**, idêntica em nome/conteúdo à canônica de `a62dfe7`, isolada no commit de pré-requisito
  `438e5cd` para manter este worktree executável. Na INT18, usar a X03 e somente o commit funcional T60;
  não reaplicar o pré-requisito nem criar outra 0060. Wip preservado em `archive/t60-wip-87e8a34`.
- Junção T63: crossfade de 6 quadros a 25 qps (0,24 s), com 3 clones por lado e yuv420p antes do xfade.
  Duração e quadros fora da janela preservados; sem interpolação nem promessa de corrigir identidade.
  Ficha mostra emendas/aviso sem rosto; “Ver de 1 s antes” toca original e resultado juntos, respeitando o início do corte.
- Verificação: frontend completo **653/653**, typecheck/build; regressão FFmpeg em **3/3** casos de 1/2/3 trechos.
  Backend completo: **1.713 passaram, 2 skips, 1 xfail**, sem falhas/erros; XML com 1.716 casos.
  Skips do kit real opcional e privilégio de symlink; xfail conhecido do Proactor/CPython no Windows.
  Edge desktop: emendas 7,2/16,2 s, pulo dos dois players para 15,2 s e bloqueio/liberação pela conferência.
  Smoke app/worker + painel/content scripts reais sobre Flow JSDOM: candidato de 13 s com áudio e emenda em 9 s;
  recusa simulada terminal sem retry. Não é validação do provedor real.
- Relatório e XMLs/capturas: `entrega-claude/frentes/claude-omp3/resultados/T60/RELATORIO.md`
  e subpasta `conclusao-codex/`; evidências anteriores preservadas.

## INT16 — U06 + X01 + R01, montagem sem aplicação

- Base `main` **4215617**, ramo `claude/integracao-1110h`, worktree `worktrees/integracao-1110h`.
- Merges `--no-ff`: U06 **2930f20** (inclui 4741cf9 e sincronização com main), X01 **49fb01c**, R01 **e1d15ae**.
- Migrações **0055** retirada U06, **0056** Gemini web, **0057** trilha Gemini, **0058** roteador. Banco **v54 → v58**.
- Rebuild X01 preserva candidatos, elos de variação, `withdrawn` e motivo/remetente/data obrigatórios.
- Extensão **1.5.3-alterlife.43**: Gemini web e correções T45–T51 da main, sem retrocesso.
- Kit `pesquisa/integracao-1110h/`, padrão INT11; tabelas antigas comparadas linha a linha, nunca exigidas vazias.
- Revisão e aplicação reservadas ao Claude. U06 correção 2 ainda em outra frente: segundo merge só quando solicitado.
- Evidências finais em `entrega-claude/frentes/codex-omp/resultados/INT16/`.
- Verificação: frontend 639; extensão 88 Node + 126 Vitest; ensaio 37/37, 113 candidatos preservados.
- Backend completo: 1662 aprovados, 2 skips e 1 xfail; única falha era expectativa incidental de versão 55
  no teste R01. Removida sem repinar; roteador/migrações finais 15/15. Suíte inteira não repetida.

## U06 — Correções 1 e 2, entrega isolada — 11/10/2026

- `main` `4215617` incorporada a `codex/nada-escondido`, sem conflitos; preservadas T44–T51 da extensão e do Flow Omni.
  Não integrada à main e sem push. A entrega original abaixo permanece como histórico.
- Decisões antes de cadastro nas três entradas: Para conferir agora, Em andamento, Com problema, influencers,
  galeria, rascunhos e outros personagens recolhidos. Seções vazias ocultas e pedidos sem duplicação.
- Players de resultado/original grandes; Aprovar/Refazer à vista, nota opcional na UI e na API. Candidato entra na
  caixa Para aprovar e sai após a decisão humana; aprovados continuam nos rascunhos.
- Vozes: falha ou ausência de início em 3 s marca/persiste diagnóstico, tenta outra; vozes funcionais primeiro,
  falhas recolhidas, teste sequencial e silenciamento/cancelamento respeitados.
- Galeria oferece Recortar em pé: derivado 9:16, centro da pessoa heurístico ou manual; original e áudio preservados.
  Sem detecção, o uso do centro é explicitado. Cópia requer nova conferência visual; nenhuma migração adicional.
- Smoke em Edge headless/mudo com mídia lavfi e HTTP sintético nas três telas e nas duas entradas de voz.
  API real em dados temporários: recorte fora do centro, simulado local, aprovação sem nota e retirada da caixa.
  Limites preservados: sem banco real, 8742/8799, envio ao Flow ou gasto.

## U06 — Nada escondido, entrega isolada — 11/10/2026

- Base INT14 `2a03801`; ramo `codex/nada-escondido`, worktree `worktrees/nada-escondido`.
- Cartões de Influencers com último pedido/situação/ação; Vídeos pedidos global e ficha individual,
  incluindo todos os participantes. Galeria com prévia e uso no Novo vídeo sem envio.
- Vozes permite atribuir por personagem no topo. Acesso Agente expõe avaliação por projeto e delegação;
  ausência de montagem não oculta cenas. Sem implementar avaliação de troca de pessoa.
- Remetente humano/agente pode retirar seu próprio candidato pendente com motivo, preservando
  candidato, mídia, histórico e deduplicação. Outros remetentes, decisões e variações são bloqueados.
- Erros apontam a destinos acionáveis; link de candidato revela a situação mesmo com filtros diferentes.
  Corrigido overflow desktop dos botões novos, que interceptava Aprovar no cartão vizinho.
- Prova: Edge headless/mudo, cópia sintética, sete jornadas com ação visível em até dois cliques;
  retry ficou na fila com reserva local, vídeo reproduzido mudo, aprovação/retirada/voz/pedido de parecer/
  delegação exercitados. Enviando/Gerando conferidos por respostas HTTP sintéticas, não por provedor.
- Check observado: 624 testes frontend; regressão de cena disponível sem montagem (8 testes no arquivo).
  Backend: 70 casos aprovados nos XMLs consolidados, 1 skip do kit real de Jonny indisponível.
  Os 22 erros/falhas iniciais por FFmpeg Conda sem x264 passaram com FFmpeg Chocolatey.
- Migração 0055 inevitável (CHECK de estados). X01 também reconstrói candidatos: ordem de integração
  preparada U06 0055, X01 0056/0057, mantendo withdrawn e sua restrição no rebuild X01. Ensaio em memória
  preservou três candidatos, aceitou origem gemini-web e conferiu integridade/FKs; fontes X01 não alteradas.
- Relatório e prints: `entrega-claude/frentes/codex-dev2/resultados/U06/`. Sem banco real, 8742/8799,
  envio ao Flow, gasto, merge, push ou retirada das 13 duplicatas reais.
## R01 — Roteador de agentes e cotas — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `codex/roteador-agentes`, base **main `2a03801` (INT14, v54)** encontrada no início; INT12 `7322302`
  indicado no pedido já não era a main atual. Worktree `worktrees/roteador-agentes`.
- `alterlife.agents.router` centraliza escolha e reservas de ficha/aparência/imagem, roteiro, parecer e voz.
  Gemini é padrão, exceto roteiro (Claude); atendente, parecer e voz migrados ao mesmo adaptador OMP.
- Troca apenas por cota, pausa 20 s, cadeia finita e modelo esgotado excluído dos lotes seguintes do pedido.
  Migração **0055** cria configuração/histórico; ensaio 0054→0055 preservou projeto e histórico, com backup.
- **Ajustes → Agentes e cotas**: escolha persistida, pool por conta/janela com leitura mascarada do OMP,
  histórico e login oficial em dois passos. Claude/GPT shared exercitados em `google-antigravity`;
  Sonnet aceita imagens no catálogo, GPT-OSS só texto.
- `entrega-claude/frentes/conversar-auto.ts` prepara passagem para ClaudeOMP livre após cota Codex;
  exige confirmação do coordenador Claude e nunca envia prompt sozinho.
- Verificação: 48 testes backend direcionados; typecheck, build e 13 testes frontend direcionados;
  navegador headless/mudo em 1440×1000, persistência após recarga e 13 contas do pool;
  dois testes de coordenação e ensaio do CLI. Gemini real respondeu em 4,31 s; Sonnet/GPT shared também responderam.
- Suíte frontend completa observou 621/623: teste de voz corrigido e depois passou no recorte acima;
  falha não alterada em `adaptation.test.tsx` (nome recebido `RosinhaRosa`, esperado `Rosa`).
- Relatório/evidências: `entrega-claude/frentes/codex-omp/resultados/R01/`. Sem banco real, 8742/8799,
  Flow, geração de mídia, merge na main ou push. **0055 também existe na frente X01: renumerar na integração**.

## INT13 — Cinco entregas e três ajustes, sem aplicação — 11/10/2026

- Base INT12 `7322302` (v50); ramo `claude/integracao-1110e`, worktree `worktrees/integracao-1110e`.
- Merges `--no-ff`, em ordem: V05 `8f5404d`, M02 `befe1f5`, P56 `5722c14`, P36/P45 `c38a442`.
  A 0050 trazida pela V05 é idêntica byte a byte à da main.
- Migrações renumeradas: P56 `0048_video_review` → **0052**; P36/P45 `0050_agent_delegations` → **0053**;
  F02 `0051_candidatos_fenaky` → **0054**. Com a 0051 de vozes, banco final **v54**.
- M02: a importação Fenaky prefere o original de `videos/originais/` conferido pelo SHA-256 do
  `manifesto-originais.json` e cai para `videos/playback/` só sem ele (resultado traz `playback`). O aviso de baixa
  resolução mostra a resolução real do vídeo (ex.: `600×338 px`).
- Personagens novos aceitam origem `fenaky` (patch F02). Os 42 pacotes `free-*` (59–100), que traziam os atributos
  padrão do Zico, ficaram com atributos “não informado”; valores anteriores registrados no relatório INT13.
- Atendente: a junção perdeu `video_review` no filtro de pedidos elegíveis; restaurado.
- Correção: `propose_assembly_block`/`propose_clip_edit` (M01) exigem `delegation_id` válido do tipo `montagem`,
  conferido na transação que grava; sem ele, `delegation_denied`. Corte/volume do agente entra no resumo diário e
  se desfaz na Montagem. Os 10 testes de P36/P45 foram alinhados à regra nova (esteira que envia é operada pela
  pessoa; nomes de ferramentas e textos incidentais). Skill do atendente unificada em
  `docs/metodo-execucao-e-skills/skills/ficha-influencer-automatica/`; a cópia `skills/dramatika/` saiu. Detalhes em
  `entrega-claude/frentes/claude-omp4/resultados/INT13/`.
- Entregue somente no ramo/kit `pesquisa/integracao-1110e/`; Claude revisa e aplica. Sem banco real, 8742/8799,
  start.ps1, Flow, geração, gasto, aplicação na main ou push.

## INT12 — Cinco entregas e duas correções, sem aplicação — 11/10/2026

- Base INT11 `4219234` (v49); ramo `claude/integracao-1110d`, worktree `worktrees/integracao-1110d`.
- Merges `--no-ff`, em ordem: M01 `3d0d27c`, V03 `c452ebf`, V04 `c0707de`, P37 `6e446f8`, G01 `a13ded6`.
  Preservadas as seções anteriores; pré-rolo V03 e limpeza de fala P30 permanecem juntos no render final.
- G01: Personagens novos, candidatos pendentes Colab/Gemini, comparação, aprovação humana para a Biblioteca,
  pedido de variação e proveniência. Migração `0050_personagens_novos.sql`; banco final **v50**.
- V04 acrescenta evidência acústica por fala ao pacote narrativo, sem diarização ou migração.
- Laboratório: número busca somente `r.id`, texto somente `r.codigo`, nunca `f.id`.
  Regressão com ids/código numérico colidentes falhou antes e passou depois; API da cópia retorna ref. 17 / ficha 37.
  `salvar_ficha_proposta` relê pelo `ref_id` já resolvido, preservando propostas com código numérico.
  Regressão adicional falhou antes/passou depois; serviço real em SQLite sintético retornou a mesma ficha salva.
- **Importar pasta** aceita `antigravity.character-candidate/1` com pacote.json e PNGs por nome.
  Backend converte para G01: Gemini / **gerador de imagem do Antigravity**, manifesto original preservado,
  licença ausente explicitada e referências externas só textuais. Reenvio sem duplicação; aprovação só humana.
- Kit `pesquisa/integracao-1110d/`: v49 → v50, candidatos vazios e atendente A01 religado.
  Ensaio isolado **19851/19852**, 19 projetos/171 respostas, **36 checks** aprovados;
  linhas, arquivos, workspaces, APIs, Laboratório e backup v49 preservados. Serviços próprios encerrados.
- Edge desktop headless e mudo: pasta sintética importada com 8 vistas, reenvio, recusa de aprovação pelo agente,
  aprovação humana ensaiada e Biblioteca/proveniência, painel P37 silenciado; zero erros JS, sem modelo/microfone.
- Frontend completo: **72 arquivos / 614 testes**, typecheck e build aprovados. Extensão: **80 testes** aprovados.
  Resultado do backend completo, commit final e conferências para Claude em
  `entrega-claude/frentes/codex-dev2/resultados/INT12/RELATORIO.md`.
- Entregue somente no ramo/kit; Claude revisa e aplica. Sem banco real, 8742/8799, start.ps1, Flow,
  geração, gasto, aplicação na main ou push.

## INT11 — Oito entregas reunidas, sem aplicação — 11/10/2026

- Base `b078dea` (INT10), ramo `claude/integracao-1110c`, worktree `worktrees/integracao-1110c`.
- Ordem: P65/P63, P30/P28, P47/P34, V01, T43, A03, A02, V02; merges `--no-ff`.
- Pedidos preservam `episode_script` e `entity_from_image`, suas validações e conclusão somente em proposta/rascunho.
- Colisão de 0048: T43 criada às 12:58 permanece `0048_teto_por_pedido.sql`; P47, criada às 13:10,
  passa a `0049_library_test_archive.sql`. Banco final v49; pedidos antigos têm `request_ceiling = NULL`.
- “Quem é” informa preenchimento pelo agente e conferência/aprovação por Coletex.
- Aplicação reservada ao Claude após revisão. Kit em `pesquisa/integracao-1110c/`; o launcher 8799 religa A01.
  A03 não substitui `start.ps1` real nesta rodada. Sem main/push, dados reais, portas protegidas ou Flow.
- Ensaio do kit em cópia privada, portas 8785/8784: v47 → v49, 35 checks aprovados; backup prévio,
  linhas/arquivos/workspaces/APIs/laboratório preservados, ambos os tipos no OpenAPI e A01 religado pelo kit.
- Edge desktop + REST TCP + MCP real: pedidos de imagem/roteiro pela tela, conclusão inválida recusada,
  propostas concluídas (`draft`/`proposed`, nunca aprovadas), zero erros JS; sem modelo ou Flow.
  Pedido antigo sintético do código v47 preservado após v48/v49, teto NULL, FK íntegra e migração idempotente.
- Frontend completo: 70 arquivos / 604 testes, typecheck e build; extensão Node: 80 passaram.
  Resultado do backend completo e demais evidências em `entrega-claude/frentes/codex-omp/resultados/INT11/`.

## P30 + P28 — Limpeza de falas VEO e figura do cartaz — 11/10/2026 (entregue no ramo, não integrado)

- Ramo `codex/chiado-e-cartaz`, base `b078dea` (`claude/integracao-1110b`, INT10), worktree `worktrees/chiado-e-cartaz`.
- MP4 final inteiro/trecho: `clean_veo_audio=true`, checkbox desktop e registro `audio_cleanup` na saída.
  Passa-alta 80 Hz + afftdn só nos intervalos de fala do roteiro, em resultados com recibo VEO e áudio do modelo;
  outros intervalos contornam os filtros. Música/efeitos separados não recebem limpeza; sons embutidos na fala
  podem mudar (não há separação de fontes). Desligado gera arquivo/tarefa distintos, sem sobrescrever o anterior.
  Modelo/origem do recibo entram no snapshot: mudança invalida marcação/saída.
- Três vídeos reais da cópia medidos, SHA-256 preservados, seis WAVs antes/depois. Dois sem recibo de modelo,
  terceiro Omni 1.1 Flash: **não comprova diagnóstico VEO**. Nenhum recibo VEO encontrado na cópia; não inferir
  pelo modelo sugerido ou pelo nome. Medidas/espectro não substituem aceite auditivo nem identificam a causa.
- P28 é o cartaz de procurada dentro da cena, não capa da Publicação (evidência de 02/10).
  Caminho existente da Biblioteca comprovado por pacote ZIP: imagem da variante escolhida/aprovada, mesmos bytes,
  referência e hash; apoio não aprovado recusado. Regressão reforçada para não substituir pela imagem principal.
  Proposta de encerrar o defeito de entrada/exportação; fidelidade artística de vídeo/cartaz existente não certificada.
- `npm run check`: TypeScript, 68 arquivos/589 testes e build aprovados. Backend: grupos de 128, 53, 19 e 3 testes
  aprovados (sobrepostos; não somar). Ruff aprovado. FFmpeg Chocolatey usado: o da miniconda não tem libx264.
- Smoke de API/worker/FFmpeg em banco temporário: MP4s 720×1280, 30 fps, H.264 High, AAC 48 kHz, 7 s,
  faststart, com/sem limpeza; hashes/arquivos distintos. Chromium 1440×1000: opção marcada, desligamento enviado,
  saída correspondente visível, zero erros de página. Portas 8796/8797 ocupadas foram preservadas; smoke próprio
  usou porta efêmera em dados temporários. Sem portas protegidas, banco real, Flow, gasto, start.ps1, merge ou push.
- Relatório e propostas de encerramento: `entrega-claude/frentes/codex-dev2/resultados/P30-P28-CHIADO-E-CARTAZ/`.
## P47/P34 — Limpeza reversível e autonomia — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `codex/limpeza-teste`, worktree `worktrees/limpeza-teste`, base `b078dea`
  (`claude/integracao-1110b`, INT10). Migração **0049_library_test_archive.sql** (renumerada na INT11; a T43 mantém 0048).
- **Arquivar itens de teste** na Biblioteca global e por projeto: candidatos conservadores sem uso;
  proposta sem ocultar; pessoa confirma em **Para aprovar**; **Restaurar** mantém revisões, mídia e decisões.
  Agentes não confirmam nem restauram. Revisão alterada/uso novo bloqueia confirmação.
- Cópia da INT9 consultada em `mode=ro`: somente **Juca**, id `0464c0a5-3e03-4694-9765-cd8f5e5a0765`,
  projeto **Piloto 7647297738756967710**, revisão 1. Nenhum item da cópia ou do banco real arquivado.
- P34: atualizador local e `.bat` existentes são acionáveis pela pessoa, sem sessão de agente.
  Proposta de **no principal** para autonomia local já existente; atalho/todos os serviços aguardam
  aceite/aplicação da A03. Não certificada distribuição remota com credenciais de colaborador.
  Nenhum segundo atualizador ou botão que aplique kit não aceito foi criado.
- `npm run check`: TypeScript, **68 arquivos / 589 testes**, build aprovados.
  Backend P47/Biblioteca/caixa: **53 passaram**; atualizador existente: **6 passaram**.
  FFmpeg com libx264 somente em PATH temporário; encoder do sistema não alterado.
- Smoke desktop Chromium 1440×900 na **8937**, FastAPI e SQLite temporários: listar/propor/cancelar/confirmar/
  arquivar/restaurar; dados idênticos após restauração, zero erros JS/HTTP. Quatro capturas.
  Smoke do `.bat` real em remoto/checkout temporários: saída 0, avanço e dados preservados.
- Relatório: `entrega-claude/frentes/codex-dev3/resultados/P47-P34-LIMPEZA-E-AUTONOMIA/`.
  Banco real, portas protegidas, `start.ps1`, Flow, geração, main e push não utilizados.

## V03 — Pré-rolo do trecho seguinte (P20) — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `codex/pre-rolo`, base `feaa3dc` (`claude/extracao-validada`), worktree `worktrees/pre-rolo`.
- A marcação atual do trecho imediatamente anterior, no modo original e com silêncio confirmado, autoriza
  recuperar todas as falas silenciadas: áudio original com o primeiro quadro do primeiro bloco congelado. Sem marcação atual,
  o corte real no começo continua bloqueando. Modo adaptação e final do projeto inteiro não mudam.
- `plan_segment` desloca os blocos apenas na vista de render; o snapshot inclui as falas recuperadas e a marcação
  anterior. `final_export.prepare` congela o início do original e o silêncio do fim no relógio deslocado.
- Painel do trecho, contrato REST/MCP e instruções mostram pré-rolo, falas recuperadas e duração da entrega.
- Novela 08→09 em cópia privada: “Você acha que o rei vai gostar de mim?” (57,19–60,19 s), borda 57,82 s:
  0,63 s recuperado antes da imagem; entrega 09 passa de 4,405 para 5,035 s. O excesso de 2,37 s após a borda
  não é o pré-rolo: é a porção da fala que já ficava no bloco 09.
- Prova end-to-end: marcação 08, conferência/marcação 09 e tarefa MP4 final com FFmpeg/ffprobe. A cópia V01
  não traz os visuais da adaptação: somente no ensaio, frames da fonte substituem esses insumos ausentes.
- Relatório, WAV/MP4 antes/depois e números dos testes:
  `entrega-claude/frentes/codex-dev2/resultados/V03/RELATORIO.md`.
- Sem banco real, 8742/8799, Flow, geração, merge ou push.
- Correção 1: retirado o preto do pré-rolo para preservar o gancho visual desde 0 s; duração e áudio inalterados.
  O snapshot registra `pre_roll_visual=first_frame`, sem reaproveitar finais anteriores sobre preto.
  Teste de render em imagem e vídeo: 2 passaram; no caso 09, pixel em 0,30 s = (103, 65, 49), igual ao primeiro
  quadro da cena. Só `depois-09.mp4` refeito dos insumos congelados; medidas atualizadas, restante da prova preservado.

## V01 — Final de um trecho: fala que passa a borda por menos de 0,1 s — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `claude/extracao-validada`, base `b078dea` (`claude/integracao-1110b`), worktree `worktrees/extracao-validada`.
- Achado na validação V01 (cópia, novela adaptada): “Anda logo.” começa 0,05 s antes do bloco 07 e “Ninguém jamais viu o
  novo rei.” 0,045 s antes do 08; o final dos trechos 07 e 08 bloqueava por cortes de menos de um quadro e meio.
- `timeline/segment_final.py`: a mesma regra dos avisos da montagem (`SMALL_CROSSING_US`, 0,1 s). Fala que fica menos
  de 0,1 s num trecho e o resto fora é do trecho vizinho: não conta, não pede silêncio, não bloqueia o começo.
  A partir de 0,1 s nada muda: continua `speech_cut_start`/`speech_cut_end` e o silêncio do fim.
- Esse limite observado na V01 foi corrigido pela V03 acima (pré-rolo condicionado à marcação anterior atual).
- Teste `test_fala_que_passa_a_borda_por_menos_de_0_1_s_fica_no_trecho_seguinte` (falha na base, passa no ramo).
- Relatório: `entrega-claude/frentes/claude-omp4/resultados/V01/RELATORIO.md`. Sem banco real, Flow, portas protegidas,
  `start.ps1`, merge na main ou push.

## P37 — Conversa por voz no Estúdio — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `codex/voz-agente`, base `main b078dea`, worktree `worktrees/voz-agente`.
- **Falar com o agente** fixo ao lado de **Ir para…**; seleção Gemini/Claude do P37 foi substituída no R01
  pelo padrão/reservas em Ajustes; segurar/soltar, texto, voz pt-BR e silenciar continuam.
- Transcrição pelo Whisper/TVideo local já usado na análise, offline; áudio temporário não vai ao modelo.
  Adaptador A01 migrado no R01 para `alterlife.agents.omp`/`router`, sem ferramentas/sessão, sem API paga nova.
- Contexto do banco só em leitura: projeto/episódio, cena e falas, Biblioteca/ficha/imagem abertas.
  Ações criam somente pedidos de ficha, aparência ou `episode_script`; nunca aprovam, gastam ou enviam ao Flow.
- `episode_script` ausente nesta base: contrato da entrega A02 reutilizado sem merge, com conclusão só por
  roteiro proposto de episódio novo. A01 mantém ficha/aparência; agente de roteiro usa a fila MCP.
- Histórico: últimos 12 turnos por projeto em `history`; outros eventos preservados. Sem migração nova.
- Edge desktop, cópias de banco sintético em **18937** (simulado) e **18938** (única pergunta real).
  Gemini identificou projeto e personagem; leitura **Microsoft Daniel, pt-BR, local** observada até o fim.
  Segurar → início da resposta falada **14,158 s**; soltar → início **7,615 s**; até o fim **23,001 s**.
- Verificação: 27 testes backend de voz/pedidos/A01; 11 de voz repetidos após ajuste do limite de instrução.
  TypeScript, 69 arquivos/593 testes frontend e build aprovados; Ruff dos módulos alterados de voz/pedidos/A01.
  Smoke HTTP com transcrição simulada de 1.279 caracteres: pergunta inteira preservada, ação longa recusada
  pelo limite de instrução existente, zero pedidos. Topo rolado confirmado em y=0; prints não criaram POST.
- Banco real, microfone de Coletex, 8742/8799, Flow, geração, aprovação, merge e push não usados.
- Evidências: `entrega-claude/frentes/codex-dev2/resultados/P37/`. Operação em `OPERACAO.md`, seção 12.

### P37 — Correção 1: vozes e ensaio silencioso

- Seletor **Voz** pelo nome e **Ouvir exemplo**. Prioridade para Francisca Online (Natural),
  Antonio Online (Natural) e Thalita (Natural), se o navegador as expuser em pt-BR.
  Padrões distintos para Gemini/Claude quando possível; preferência por agente lembrada no navegador.
- Sem natural, fallback pt-BR com aviso. A voz atual é resolvida quando a resposta chega;
  preferências sobrevivem a recarga e a listas de vozes que chegam depois.
- Edge **155.0.4283.45**, headless e `--mute-audio`: inventário real retornou somente
  **Microsoft Daniel - Portuguese (Brazil)** e **Microsoft Maria - Portuguese (Brazil)**, ambas locais.
  Seleção das três naturais validada com inventário simulado, não com reprodução acústica.
- Smoke na cópia sintética em **18937**, modelo/transcrição simulados; `speechSynthesis.speak`
  interceptado e gravado por nome, sem reprodução nativa, janela ou microfone de Coletex.
  Configuração base do Playwright agora fixa headless e mudo. Nenhuma nova chamada real ao modelo.
- TypeScript, build, 10 testes específicos e **70 arquivos / 599 testes frontend** aprovados.
  Ensaios encerrados: **zero listeners em 18937/18938**. Sem alterações de backend ou banco real.
- Prints, inventário e eventos em `resultados/P37/correcao-1/`; seção **Correção 1** no relatório P37.

## U05 — Página inicial O que fazer agora — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `codex/inicio-agora`, base `48072e2` (`claude/integracao-1110b`, INT10), worktree `worktrees/inicio-agora`.
- Até cinco cartões por urgência, com frase, motivo, destino existente e **Mostrar onde**.
  Conexão em três passos, aprovações agrupadas, parada real do episódio, publicação pronta, primeiro vídeo e resposta de ficha.
- Sem pendências: **Tudo em dia** e próxima sugestão; consultas incompletas não fingem conclusão.
- Destaque por cinco segundos no botão real, após carregar a página; nenhuma ação de alteração é executada.
- Tutorial inicial e guia genérico de revisão removidos; U02/U03 preservadas. Backend e outras frentes inalterados.
- U04 não integrada nesta base: conexão/autorização usam a fila de um projeto; sem projetos, a escolha atual `#/flow`.
  Página e contador Para aprovar existentes reutilizados; roteiro pendente abre diretamente na proposta existente.
- Smoke Chromium desktop 1440×900 com FastAPI e SQLite temporários: seis tipos principais, Tudo em dia e
  sete destaques reais; zero erros de página, falhas HTTP ou mutações durante o percurso. Dez capturas.
- `npm run check`: TypeScript, **67 arquivos / 579 testes**, build aprovados. Verificação final dos destinos:
  TypeScript e **3 arquivos / 42 testes** aprovados. Avisos anteriores de scrollTo/JSDOM e bundle grande preservados.
- Evidências: `entrega-claude/frentes/codex-dev3/resultados/U05/`. Sem banco real, Flow real, portas protegidas,
  `start.ps1`, merge na main ou push.
## A03 — Ligar tudo num clique — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `claude/ligar-tudo` sobre `claude/integracao-1110b` (INT10), sem migração.
- `scripts/ligar-tudo.ps1`: 8742 pelo `start.ps1` (janela minimizada) → espera → 8799 (ambiente do
  `instancia-agente-8799.ps1`) → atendente. Só liga o que está parado; não duplica um `start.ps1` ainda subindo;
  porta de outro programa ou de um estúdio de **outra pasta de dados** não recebe nada. Uma linha de resumo no fim.
- `scripts/criar-atalho.ps1` (Área de Trabalho; `-Inicializacao` para o início do Windows, **não instalado**).
- Ajustes › **Serviços** (`GET /api/servicos`, `POST /api/servicos/religar`: só pessoa, só 127.0.0.1).
- `[servidor] porta_agente` (padrão 8799). `reiniciar-estudio.ps1` passa a usar o `ligar-tudo.ps1`.
- Testes `backend/tests/test_servicos.py` e `test_ligar_tudo.py`; `frontend/tests/servicos.test.tsx`.
  Evidências: `entrega-claude/frentes/claude-omp2/resultados/A03/`.
## V02 — Auditoria do MCP (P62) e imagem → campos (P12) — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `claude/mcp-e-imagem` sobre `2e60583` (`claude/integracao-1110b`), sem migração (banco v47).
- P12: Biblioteca **Enviar imagem e preencher** → item em rascunho + pedido `entity_from_image`; atendente A01
  preenche nome, descrição física, traços, roupa e papel pela imagem; nunca aprova. Ver `docs/MCP.md`.
- P62: MCP ganhou `get_library_entity`, `propose_library_entity_edit`, `list_flow_packages` e `get_episode_pipeline`.
  Auditoria e lista priorizada do que falta: `entrega-claude/frentes/claude-omp5/resultados/V02/`.

## U03 — Encontrar fichas, publicação e progresso — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `codex/onde-se-perde`, base `85e490d` (INT9), worktree `worktrees/onde-se-perde`.
- Publicação mantém **Registrar como postado no TikTok** visível; rascunho explica o bloqueio e oferece atalho.
- Influencers usa **Ver ficha** para abrir o personagem existente; aprovação mostra motivo ao lado;
  **Ver imagem na Biblioteca** posiciona a imagem-mestra para conferir e aprovar.
- Biblioteca no topo e nome completo da aba; selo Flow sempre clicável com destino contextual; **Mais ferramentas**.
- **+ Criar → Novo episódio de série**, escolha da série e **Cancelar**. Roteiro obrigatório conforme contrato existente,
  explicado como arquivo entregue pelo agente, sem alterar backend.
- **Abrir episódio** no card; **Tempo e progresso** na visão geral abre **Tempo por etapa** já posicionado.
- Smoke desktop 1440×900 com API real e dados sintéticos temporários: navegação dos sete itens,
  zero mutações HTTP durante o percurso e zero erros de página; cinco pares antes/depois e três capturas extras.
- `npm run check` aprovado: TypeScript, **65 arquivos / 560 testes** e build; avisos não fatais de JSDOM/scrollTo e bundle grande preservados.
- Evidências: `entrega-claude/frentes/codex-dev3/resultados/U03/`.
- T42/Para aprovar e U02/Ir para… preservados; mudanças no topo localizadas em `App.tsx`.
  Sem banco real, Flow real, geração, portas protegidas, `start.ps1`, merge na main ou push.

## A01 — Atendente de pedidos ao agente — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `claude/atendente` sobre `85e490d` (INT9, banco v47), sem migração nem mudança de backend/telas.
- `scripts/atendente/` atende sozinho os pedidos da F2-43 (ficha e aparência) com o Gemini do pool pelo OMP;
  `scripts/ligar-atendente.ps1` liga junto da 8799. Detalhes em `docs/MCP.md` (Atendente automático).
- Testes `backend/tests/test_atendente.py` (modelo simulado, MCP em processo); ensaio 8797/8796 sobre cópia.
  Evidências: `entrega-claude/frentes/claude-omp2/resultados/A01/`.

## U04 — Página própria Flow — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `codex/pagina-flow`, worktree `worktrees/pagina-flow`, base `main` em `85e490d`.
- `#/flow` no topo: conexão, versão/sinal/conta/projeto, autorização/recusa, código, contas observadas e todas as
  filas abertas (inclui prontas e pausadas). GET `/api/flow-painel` sem migração e sem limite de histórico recente.
- Polling GET a cada 5 s; estado da ponte compartilhado no shell, selo e quadro da fila. Faixa global autoriza
  sem sair da página. Selo sempre abre `#/flow`; esse destino prevalece sobre a alteração paralela da U03.
- `npm run check`: TypeScript, **65 arquivos / 559 testes**, build. Seis testes frontend novos, um teste antigo
  do destino do selo removido. Backend: regressão de fila antiga além das últimas 20 e contas do histórico passou.
- Smoke Edge 1440×900 com API/banco temporários: pedido novo sem F5 nas duas páginas, faixa em Séries,
  autorização/coleta do token, recusa, código e navegação para fila. Zero erros JS; escritas só de vínculo.
- F2-42: sete testes existentes passaram; smoke de `chrome.storage.local` simulado preservou token, endereço e
  contas na recarga .35 → .36. Causa do incidente R6UD não comprovada; extensão e manifesto não alterados.
- Relatório/cinco prints: `entrega-claude/frentes/codex-dev2/resultados/U04/`.
  Sem acesso ao banco/Flow real, portas 8742/8799, `start.ps1`, T42/U02, merge ou push.

## A02 — Novo episódio sem arquivo: roteiro pedido ao agente — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `claude/roteiro-pelo-agente` sobre `85e490d`; sem migração (usa a 0047 da F2-43).
- Pedido `episode_script`: alvo = série, `source_project_id` = episódio anterior da mesma série, base = maior episódio
  conhecido. Concluir exige roteiro **proposto** de preparo concluído desta série, número maior que a base e projeto
  criado depois do pedido; nunca aprova. MCP reaproveita `prepare_new_episode`; skill
  `estudio/skills-dramatika/roteiro-episodio-pelo-agente`.
- Tela: **Novo episódio** mostra **Pedir roteiro ao agente** (ideia opcional) e estados; o .json fica em **Tenho um
  roteiro pronto (avançado)**.
- Verificação e prints: `entrega-claude/frentes/claude-omp3/resultados/A02/`. Banco temporário, porta 8871; sem banco
  real, Flow, geração, 8742/8799, merge ou push.

## F2-41 — Tempo por etapa — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `codex/tempo-por-etapa`, worktree `worktrees/tempo-por-etapa`, com merge existente `9dca3c8` de `df705d0`.
- Cálculo de leitura com SQLite `mode=ro`, sem migração: Preparo, Roteiro, Biblioteca, Quadros A, Vídeos,
  Montagem e Publicação; agente, Flow, recuperação/refação, espera até decisão humana e testes.
- Lacunas/autoria desconhecida e concorrência entre parcelas não são estimadas. Rotina local não mede modelo;
  espera humana inclui noite. União de intervalos evita somar cenas paralelas.
- API GET e MCP de episódio/média; painel na Esteira com evidências e destaque por mais tempo medido;
  Publicação mostra média dos últimos até cinco postados com amostra explícita, sem provar cadência diária.
- Retomada preservou calibração, smokes e prints: oito projetos (eps. 1–6 e dois pilotos), zero checkpoints
  no retrato; apenas Ep. 1 postado, média parcial 14,9 h. Agente/humano/testes não medidos no retrato.
- Backend tocado: **73 passaram**. `npm run check`: TypeScript, **63 arquivos/549 testes** e build aprovados.
  Ruff dos cinco arquivos novos passou; avisos de lint do bloco geral de imports e dois SIM105 em `api/app.py`
  fora da F2-41 permanecem. Avisos JSDOM scrollTo e bundle grande não fatais.
- Evidências e tabela: `entrega-claude/frentes/codex-dev2/resultados/F2-41/RELATORIO.md`.
  Smokes existentes: GET 200/POST 405, MCP stdio e banco temporário inalterado; desktop 1440×900 sem
  escrita/erro/overflow. Nenhuma medição, calibração ou captura foi refeita nesta retomada.
- `App.tsx`, `lib/labels.ts`, orçamento de fala e `start.ps1` preservados; sem escrita no banco real,
  Flow, geração, portas 8742/8799, merge na main ou push.

## F2-37 — Retomada 4: menu real e fechamento confirmado — 11/10/2026 (entregue para revisão, não integrado)

- Continuação em `codex/flow-ler-menu`, sobre `df705d0` conforme encaminhamento; alterações da sessão anterior preservadas.
- Leitura real .35 `inspecao-20261011-021951-2b62f5`: Omni 1.1 Flash, Elementos, 9:16, 720p, ×1,
  10 s no gatilho e 20 créditos. Menu/lista conferidos; geração/histórico/download reais não exercitados.
- Duração do vídeo-fonte só conferida no gatilho, nunca procurada/ajustada no menu. Ausente/diferente bloqueia.
- Estado dos toggles por `aria-checked`, `aria-pressed` ou classe do `mat-button-toggle`; modelo pelo texto da família.
  Diagnóstico inclui texto interno/classes e quatro `menuitem` de modelos, sem assinaturas/URLs privadas.
- Escape sem efeito: usa fechamento existente por fundo/gatilho, confere menu e lista; só então `completa: true`.
  Persistência de menu deixa leitura incompleta no painel. Alteração de `sidepanel.js` limitada a diagnóstico/status.
- **73/73 testes da extensão passaram**. Smoke JSDOM: ajustes Omni/720p/×1, prompt literal, vídeo primeiro,
  botão de geração habilitado sem clique; leitura completa pelo botão do painel após fechamento por gatilho/fundo.
  Fonte 8 s/pacote 10 s bloqueada antes do ajuste. **0 gerações** nos três cenários.
- Evidências: `entrega-claude/frentes/codex-omp/resultados/F2-37-R4/`.
  Sem prova visual no Edge; sem Flow/banco real, portas protegidas, `start.ps1`, merge ou push.
  Manifesto permanece .35; numeração na integração por Claude.

## F2-43 — Ficha preenchida pelo agente — 11/10/2026 (entregue para revisão, não integrado)

- Ramo `codex/ficha-automatica`, base `df705d0`; migração `0047_agent_requests` (banco v47).
- Criador: só nome/ideia opcional; ficha: botão de preenchimento automático. Andamento e cancelamento visíveis,
  atualização a cada 2 s; imagem aprovada no passo 2 abre pedido de aparência automaticamente.
- MCP: listar, pegar e concluir pedido com rascunho posterior do alvo. Nenhuma aprovação automática nem modelo embutido.
- Skill em `estudio/skills-dramatika/ficha-influencer-automatica/` (fora do repositório de código).
- Verificação e prints desktop em dados temporários: `entrega-claude/frentes/codex-dev2/resultados/F2-43/`.

## INT8 — telas novas, Novo episódio, orçamento de fala, pacote de personagem e extensão .35 — 10/10/2026

- `claude/integracao-1010f` sobre a INT7 (`9196429`): UX R2/R5 `08b625a`, R3/R4/R6 `77596e2`, R7 `de829ae`, F2-38 `2749f4b`
  (+ botão Novo episódio por série), F2-39 `1d5942a` + `65fb95d`, F2-40 `d053dab` e F2-37 r3 `2485f03` (.35).
- Migrações: `0045_orcamento_de_fala` e `0046_persona` (renumerada na integração; as duas entregas usavam 0045).
  O MCP fecha as entradas (`extra=forbid`) depois de registrar também as ferramentas do pacote de personagem.
- Verificação: backend 1434 passaram, 2 skips, 1 xfail; `npm run check` aprovado; extensão 62/62 + 111 testes de
  contrato. Ensaio em cópia (8797/8796): 44 → 46 com uma cópia automática `studio-v44-*`, PARTE2 34/34.
- Integração terminada por Claude Terminal depois que a cota do Codex acabou no meio da rodada.

## F2-37 — Retomada 3: ler configurações automaticamente (.35; entregue para revisão, não integrado)

- Base **9196429 / banco v44**, INT7 aplicada e .34 recarregada conforme Coletex; ramo
  `codex/flow-ler-menu`, worktree normal `worktrees/flow-ler-menu`, coordenação Claude, sem subagentes.
- Terceira inspeção `inspecao-20261011-010941-342350.json`/PNG lida: anexos na caixa normal,
  gatilho sem modelo/créditos e menu novamente ausente. Não repetidas tentativas manuais no Flow.
- Botão **Ler configurações do Flow (não envia)**: mesmo `AL_DIR_SETTINGS` fresco do envio real,
  abre somente gatilho/lista de modelos e fecha com Escape, sem selecionar opção, aceitar direitos ou gerar.
- Salva texto/papel/estados das opções, estrutura plana de nós de custo e conclusão do leitor no
  contrato existente de inspeções (`relatorio.configuracoes_flow`), inclusive falhas. Prompt/anexos preservados.
- **62 testes da extensão passaram, 0 falharam**; 8 novos casos de leitura ativa/fechamento/salvamento.
  Smoke do botão real em JSDOM + HTTP/SQLite temporários passou, porta **58984**:
  1 abertura do gatilho, 1 da lista, custo 20 da frase, 0 opções/gerações/uploads, JSON persistido/listado.
  Contrato frontend do modo direto passou **35/35**. Guarda adicional exige controle de abrir lista:
  nome de modelo em opção não autoriza clique; smoke normal/ambíguo teve 0 opções/gerações e fechou os menus.
- Evidências: `entrega-claude/frentes/codex-omp/resultados/F2-37/retomada-3-smoke/`.
  Nenhum backend/migração alterado; sem Flow/navegador/banco real, créditos, portas protegidas,
  `start.ps1`, merge ou push. Compatibilidade visual do menu real ainda depende do clique de Coletex na .35.
- O aviso externo histórico do arquivo de inspeção é passivo; o relatório desta leitura identifica
  explicitamente os cliques limitados de abrir menus em `travas`/`configuracoes_flow.acoes`.

## INT7 — tela real Flow .34 + importar por link vTower — 10/10/2026 (ramo de integração; main não avançada)

- `claude/integracao-1010e`, base `06ef7a9`: F2-37 r2 `5f838d5`, depois T40 r1 `f8a0819`; merges sem conflito textual.
- Banco permanece **v44**, sem migração, tabela/coluna nova ou alteração dos locks/dependências.
- Extensão AlterLife Flow **1.5.3.34**; Colar link usa o vTower/cookies dele e o corte 9:16 cria cópia sem apagar o original.
- Correção de contrato nos dois testes frontend do modo direto: custo no nó filho `N créditos`, como a leitura .34;
  removidas asserções de redação incidental da recusa/cache, mantidas as de preservação e ausência de envio.
- Ensaio em cópia nova do banco real (`mode=ro` na origem), 8797/8796: PARTE1/backup v44 e PARTE2 **30/30**.
  Sem alteração de linhas, arquivos, workspaces/APIs ou backups automáticos; Laboratório igual ao retrato.
  Jonny presente e rota de importar por link registrada pelo OpenAPI nas duas; nenhuma importação externa executada.
- **54/54** testes Node Flow; smoke HTTP/worker/FFmpeg + JSDOM passou (13 s, 10+3, áudio, emenda em 10 s, candidato;
  recusa sem retry). TikTok no Edge headless passou, sem erro de página e sem clique de publicação pela extensão.
- Backend completo, uma execução: **1375 passed, 2 skipped, 1 xfailed**, 0 falha, 21 min; skips de kit opcional e
  privilégio de symlink Windows; xfail já documentado do Proactor CPython/Windows.
- `npm run check` executado uma vez: typecheck passou, testes apontaram 10 falhas nos dois fixtures antigos.
  Após ajuste apenas dos fixtures, **48/48** testes desses dois arquivos passaram; build isolado passou.
  Os demais 56 arquivos / 475 testes já tinham passado no check original; suíte completa não foi repetida.
- Smoke T40 HTTP/ASGI, SQLite temporário, runner real + vTower simulado local/FFmpeg: importação **201** como
  `third_party`; corte **201**, 320×180 → 100×180, original preservado integralmente; nenhuma rede externa.
- Guia: `entrega-claude/INTEGRAR-7-RODADA-QUANDO-COLETEX-VOLTAR.md`; evidências em
  `entrega-claude/frentes/codex-pesquisa/resultados/INT7/` e `pesquisa/integracao-1010e/ensaio/`.
- A aplicação real e o carregamento .34 no navegador de Coletex continuam pendentes da execução acompanhada do guia.

## F2-37 — Retomada 2: edição Omni ajustada às inspeções Edge (.34; aceita por Claude, preparada na INT7; main pendente)

- Base **06ef7a9 / banco v44**, INT6 aplicada segundo Coletex; novo ramo `codex/flow-omni-tela-real`,
  worktree normal `worktrees/flow-omni-tela-real`, coordenação Claude, sem subagentes.
- Caixa normal ProseMirror, sem compositor separado/input MP4 permanente; subida capturada existente
  de `direto.js`, uma mídia por vez. Vídeo identificado pelo componente, mesmo com miniatura IMG `/image/<id>`.
  Anexos/recibo vinculados por tipo/id, não posição visual; referências conservam a ordem do pacote.
- Modelo/duração/resolução/quantidade compartilham o configurador/leitor de `direto.js`; prompt literal,
  custo lido novamente antes do clique, latch de envio único inclusive sem recibo, sem retry.
- Imagem/vídeo preferem **Concordo, não mostrar essa mensagem de novo**, senão **Concordo**; nunca Cancelar.
- Inspeção passiva lê DOM/captura ao fim dos 10 s, permitindo reabrir à mão o menu que fecha ao clicar no painel.
  Ícone abre explicitamente o painel usando `activeTab` existente; PNG vinculado à aba, descartado se ela mudar.
- **54 testes da extensão passaram, 0 falharam** (`node --test scripts/tests/*.test.cjs`).
  Smoke HTTP/worker/FFmpeg + JSDOM em porta efêmera **62012**, SQLite/mídias temporários:
  13 s → 10+3, continuidade, áudio, candidato, emenda em 10 s; recusa com um clique e sem retry.
- **Nenhum backend/migração/frontend de produto alterado**. Extensão .34 + testes/documentação.
  Recortes JSON reais (sem conta/recaptcha) em `scripts/tests/flow-video-inspection-fragments.json`;
  evidências em `entrega-claude/frentes/codex-omp/resultados/F2-37/retomada-2-smoke/`.
- Limite: JSDOM/Chrome API simulada não provam renderização nem concessão de captura no Edge real.
  Menu/durações restantes (inclusive fracionárias), custo, automação, histórico/download precisam de conferência
  humana após revisão. Sem Flow real, navegador, crédito, banco real, portas protegidas, merge ou push.

## UX R6 — Produção e Esteira focadas nas pendências (não integrado)

- Base `05e9909`, ramo `codex/ux-paginas-curtas`, worktree `worktrees/ux-paginas-curtas`; continuação de R3/R4, sem subagentes.
- Próxima ação no topo; cenas validadas e sem pendências ficam recolhidas. Esteira agrupa pendências por etapa.
  Atalhos abrem os recolhíveis da Produção e levam aos grupos da Esteira, sem mudar endereços.
- Resultados de cenas prontas, tentativas rejeitadas/substituídas e itens de pacotes antigos ficam recolhidos,
  preservando revisão, importação, avisos, escolhas, lote, montagem e edição.
- `npm run check`: TypeScript, 60 arquivos/536 testes e build aprovados; build independente aprovado.
  Seis regressões novas cobrem cenas provisórias/desatualizadas, escolhas, expansão, erro e próxima ação.
- Smoke Chromium 1440 × 900, sem banco: 15 cenas/120 s, 12 prontas, 3 pendentes, 12 pacotes/180 itens e 180 tentativas.
  Produção: 74.951 → 1.720 px (83,28 → 1,91 telas); Resultados aberto: 4.082 px/4,54 telas.
  Esteira: 4.281 → 2.335 px (4,76 → 2,59 telas). Próxima ação visível nas duas primeiras telas, sem rolar.
- Nenhuma escrita, erro de console/página, chamada desconhecida ou overflow horizontal no smoke.
  Mídias sintéticas sem reprodução validada; os avisos de JSDOM/volume do bundle permanecem não fatais.
- `App.tsx`, `EpisodeSection.tsx` e `lib/labels.ts` preservados. Sem dados reais, portas 8742/8799, start.ps1, Flow, merge ou push.
- Evidências: `entrega-claude/frentes/codex-dev2/resultados/UX-R6/`; integração depende da revisão de Claude.

## UX R3/R4 — Séries e episódio em cinco etapas — 10/10/2026 (não integrado)

- Base `f8a0819`, ramo `codex/ux-series-episodio`, worktree `worktrees/ux-series-episodio`; coordenação Claude, sem subagentes.
- A tela inicial reúne episódios pela série da Publicação; sem ficha, reconhece `<série> — Ep. N`.
  A ficha prevalece sobre o nome e os episódios ficam em ordem numérica. Avulsos ficam separados; ensaios/testes identificados pelo nome ficam recolhidos.
- Cartões autorais e vazios abrem Roteiro; vídeo abre Estúdio. `#/series` é alias de `#/`, sem mudar os endereços das páginas.
- Autoral: Roteiro, Elenco e cenários, Cenas, Montagem, Publicação. Esteira, Prompts, Análise, Fila do Flow e História ficam em Ferramentas técnicas.
  Vídeo: Estúdio, História e Análise na linha principal; demais ferramentas continuam acessíveis no recolhível.
  Abrir diretamente uma ferramenta revela o recolhível e mantém a indicação da página ativa.
- `npm run check`: typecheck, 59 arquivos/530 testes e build aprovados. Build independente também aprovado.
  Smoke Chromium do build em 1440 × 900, com dez projetos temporários: sete prints, nenhuma escrita, erro de console/página ou overflow horizontal.
- Sem botão Novo episódio (F2-38), backend, migração, dados reais, portas 8742/8799, Flow, merge ou push.
  `App.tsx`, `lib/labels.ts`, `FlowStatus.tsx` e `EpisodeSection.tsx` preservados; topo e logotipo inicial aguardam R2.
- Evidências: `entrega-claude/frentes/codex-dev2/resultados/UX-R3-R4/`.

## F2-39 — Retomada 1: tasklist no Windows (correção isolada; não integrado)

- Ramo `codex/tasklist-utf8`, base `1d5942a`; worktree próprio, sem alteração no ramo INT8.
- `tasklist` textual ocorre só em `test_processo_orfao.py`, não no produto: leitura com `encoding="oem"` e
  `errors="replace"`. Stdout ausente gera erro explícito, nunca TypeError nem falso “processo encerrado”.
- Teste de encerramento do filho executado **5 vezes seguidas no Windows: 5 passaram**; Ruff do teste passou.
- Smoke real: PID atual encontrado, PID inexistente ausente; byte `0x80` decodificado em OEM sem falha.
- Sem banco/portas reais, Flow, geração, subagentes, merge ou push; só processos temporários do próprio teste.

## F2-39 — Orçamento de fala e propostas estritas (ramo de entrega; não integrado)

- Base `f8a0819`, ramo `codex/orcamento-de-fala`; sem subagentes, merge ou push.
- Estimativa pura por cena; taxa persistida por projeto (padrão 2,5 palavras/s), aviso sem bloquear edição/aprovação.
- Conferência de pacote REST/MCP: excesso vira `impedimento`, com a mesma mensagem portuguesa.
- Entradas MCP e fontes aninhadas recusam chaves desconhecidas nomeadas; 69 JSON Schemas publicados em `docs/schemas`.
- Calibração offline ep. 1–6: 78 cenas, zero acima de 2,5 ou 3,0; maior taxa 1,875. Não distingue empiricamente as duas taxas.
- Planos externos `producao/edicao/ep01..06/PLANO-EP*.json` incompatíveis por `nome`, `fonte`, `musica.arquivo`;
  arquivos reais preservados. Nenhum `producao/**/roteiro*.json` encontrado; não declarar validação inexistente.
- Contrato e operação em [PROPOSTAS-E-ORCAMENTO-DE-FALA.md](PROPOSTAS-E-ORCAMENTO-DE-FALA.md).
- Interface: 525 testes, tipos/build, Ruff afetado e smoke desktop/API/MCP temporários passaram.
- Suíte backend ampla: 1352 passaram; três fixtures de migração ajustadas sem shim no produto.
  Falha não relacionada em `test_processo_orfao.py`: decodificação de `tasklist` deixou stdout nulo; suíte ampla não verde.
- Evidências e verificações em `entrega-claude/frentes/codex-colab-h3/resultados/F2-39/`.
  Banco/serviço temporários apenas; sem geração, Flow, créditos, portas reais ou alterações nas frentes protegidas.

## F2-37 — Retomada 1: revisão de Claude e decisão de Coletex — 10/10/2026 (integrado pela INT6; registro da entrega)


- Mesmo ramo/worktree, continuação de `084f30e`, sem subagentes. Corrigido teste de aparar: verifica impedimento
  real do corte de 2 s, sem depender da redação do intervalo exibido.
- Prompt genérico de roupa/corpo: preserva mangas, silhueta e proporções **da referência**, sem inventar listras
  ou ombros; campos portugueses e pontuação mantidos, sem o ponto duplicado.
- **0044 ampliada**: `third_party` / **Referência de terceiro** no CHECK, tabela reconstruída sem perder movimentos,
  revisões/posts antigos e gatilhos de pesquisa recriados. Post/troca permitem terceiro sem aviso/confirmação extra.
  Link/autor/data em **Origem** e histórico existente; sem importação por link (T40).
- Interface: opção no importador/editor, sem exigência de licença/adulto autorizante para esse direito.
  Confirmação de **gasto** permanece humana; “só pesquisa” permanece recusado por domínio e banco.
- Migração com dados v43 passou; regressão de direitos passa para simulado/Flow sem licença ou performer.
  **12 testes frontend**, typecheck/build e Ruff afetado passaram; smoke HTTP/worker/DOM temporário
  com fonte `third_party`: 13 s → 10+3 s, continuidade, áudio, candidato, emenda em 10 s e recusa sem retry.
- Evidências da retomada em `entrega-claude/frentes/codex-omp/resultados/F2-37/retomada-1-smoke/`.
  Sem Flow/navegador/banco real, crédito, merge ou push; seletores da extensão continuam não conferidos.

## F2-37 — Trocar a pessoa via Flow Omni — 10/10/2026 (integrado pela INT6; registro da entrega)

- Base `ff1dbb4`, ramo `codex/trocar-pessoa-flow`, worktree normal sem junções; coordenação Claude, sem subagentes.
- Banco **0044**: preserva v43; engine `flow_omni`, teto/reserva em créditos separados de USD, trechos persistidos.
- Influencer → Trocar a pessoa: pacote de referências aprovadas e prompt fixo, corte até 10 s,
  quadro de continuidade nítido com rosto detectado, costura FFmpeg e emendas visíveis; resultado candidato.
- AlterLife Flow **.33**: MP4 primeiro, imagens uma por vez, Omni/720p/duração/×1, prompt exato, clique único,
  recuperação/download, crédito indicado e recusa sem retry. Inspeção completamente passiva, sem abrir menus.
- **44 testes backend**, **5 frontend**, **38 extensão** (4 novos); typecheck/build e lint dos módulos afetados passam.
  Kit Jonny usado somente para corte/pacote. Smoke HTTP/worker + painel/content scripts reais em JSDOM:
  13 s → 10+3 s, quadro dos últimos 2 s, candidato H.264 com áudio e emenda em 10 s;
  outro pedido recusado no primeiro trecho, um clique, reserva preservada, nenhum retry.
- Sem navegador/Flow/banco real, gasto, portas 8742/8797/8799, start.ps1, merge ou push.
  Limite visual: JSDOM não prova renderização Chromium nem aceitação de eventos pelo site real.
  Seletores de edição **não conferidos**; inspeção pela pessoa após revisão de Claude ainda necessária.
- Evidências: `entrega-claude/frentes/codex-omp/resultados/F2-37/`; instruções em Operação e LEIA-ME da extensão.

## F2-31 — Publicação e números manuais — 09/10/2026 (CodexOMP; ramo de entrega, não integrado)

- Base `5be655d` (`claude/fila-global-flow`), worktree `worktrees/publicacao`, ramo `codex/publicacao`, sem junções.
- **0040_publicacao.sql**: duas tabelas novas, `publications` e `publication_readings`; v39 ensaiada com dados
  preservados, backup v39 e chaves estrangeiras íntegras.
- Tela desktop **Publicação** no menu principal e no projeto: fila por série/episódio, próximo destacado, ficha
  editável com arquivo preferido Edição pro/final, gancho/legenda/cinco tags/horário/capa e histórico dos números.
- Pronto/postado exclusivamente humanos, por revisão esperada; arquivo/caminho/hash congelados ao marcar pronto;
  agente não retira decisão pronta nem altera postado. URL e horário guardados sem enviar nada.
- CLI `python -m alterlife.publicacao importar <pasta>`: fichas ausentes apenas, referências locais aos MP4s,
  nenhum apagamento ou criação de cenas. Importação dos nove episódios em banco **descartável** repetida com zero
  novas fichas. Ep. 1: 08/10 11:01 Brasília, 229 views, 9,2% e 20,9 s; URL e demais números desconhecidos.
- REST de leitura/rascunho/decisões/leituras/pasta; MCP de fila/ficha/sugestão e rascunho apenas. A identificação de
  agentes usa a fronteira local de instância/cabeçalho existente; não é autenticação contra cliente dissimulado.
- Meta manual: seguidores da leitura mais recente e views por diferença dos acumulados em 30 dias, com aviso de
  janela parcial/aproximada. Não soma snapshots, não atesta elegibilidade/monetização.
- Regressões específicas: **9 backend** e **6 frontend**. A leitura pendente bloqueia salvar correção de URL/data,
  para não perder números digitados; regressão falhando antes/passando depois e smoke de navegador real.
- Smoke Windows/Chromium 1440×1000, porta isolada 8886: fila/MP4, clipboard de legenda/tags, pedido de abertura da
  pasta, rascunho → pronto → postado, duas leituras preservadas ao recarregar, meta e agente recusado com 403;
  sem erro JavaScript. Capturas/JSON em `entrega-claude/frentes/codex-omp/resultados/F2-31/`.
- Banco real, serviços/portas de produção, publicação TikTok, APIs externas, geração e Flow não usados nesta
  implementação. Sem `start.ps1`, merge ou push. Mobile existente intocado. Integração/conferência real é da
  coordenação; comandos e limites em [Operação, seção 11](OPERACAO.md#11-publicação-por-episódio-e-números-manuais-f2-31)
  e [MCP](MCP.md).

## F2-32 — retomada: toda imagem ×1, no ramo de entrega sem integração — 09/10/2026

- `codex/esteira-episodio`, base F2-29 `5be655d`, worktree normal isolado: CLI `episodio --ate` e `refazer`.
- Oito etapas retomáveis, três paradas por decisão registrada (quadros A, vídeos, pronto para postar).
  Estado/checkpoints e motivos/textos culpados no histórico SQLite do projeto; sem migração nem estado paralelo.
- Produção ganha faixa Esteira, etapas/créditos, configuração do teto/conta, confirmação pendente e avisos.
  Reusa fila/vez global/conferência, identidade F2-24, revisão densa 0,2 s, montagem e edição F2-27.
- Prova descartável do roteiro ep. 5: 15 cenas × 8 s, três refações de quadro e uma de vídeo,
  18 envios de imagem (um candidato por envio) + 16 de vídeo, 192/200 créditos simulados, três paradas,
  MP4 editado H.264/AAC 720×1280 com 120 s. CLI real reexecutada: mesmos 34 resultados e mesmo gasto.
  Browser Edge headless 1600×1000: formulário real ×1, sem seletor de quantidade, zero erros de página.
- `npm run check`: 48 arquivos / 433 testes, typecheck e build passaram. Backend: 31 testes específicos,
  incluindo quadro rejeitado sem seleção, refação ×1, bloqueio de novas filas múltiplas e de envio de filas antigas ×2.
  Após aprovação do candidato, a confirmação no Estúdio seleciona o único resultado aprovado sem CLI intermediária;
  os nove testes da esteira e a prova final também passaram por esse percurso.
- Evidências: `entrega-claude/frentes/codex-pesquisa/resultados/F2-32/`. Mídias e decisões sintéticas:
  não prova qualidade artística, Flow real, cobrança real nem cadência de um episódio por dia.
  Não usa banco real, portas protegidas, geração, merge ou push; pausa de geração permanece.
  Skill externa do operador atualizada; integração/publicação continuam com a coordenação Claude.
- Decisão de Coletex: quadro A, objetos e referências saem ×1, nunca ×2; aprovado segue, rejeitado pede
  `refazer Cxx --motivo … --prompt-patch …`. Sem geração automática depois da rejeição. Filas antigas permanecem
  legíveis como histórico, mas não podem enviar com quantidade maior que um. Prova final: `resultados/F2-32/prova-x1-final/`.

## Rotina por cena v1 + folha densa + extensão 1.5.3.28 na main — 08/10/2026 (Claude Code)

- **Extensão 1.5.3-alterlife.28** (`ee667ab`):
  - reconhece o projeto do Flow em `flow.google.com/u/N/project/<id>`;
  - no “limite de uso”, troca sozinha para a próxima conta logada no Edge (só muda o N do endereço) e guarda conta → projeto;
  - inclui a correção .27 (título truncado);
  - testes da extensão: 64/64.
  - Teste real: conta 0 no limite → conta 1, projeto `2ae3a48d`.
  - No 1º envio de imagem de cada conta nova, o Flow pede para concordar com a declaração de direitos de imagem: aceite manual (não automatizar).
- **Backend** (`2cd84de`, avanço direto):
  - rotina por cena v1 (`68feb02`, `python -m alterlife.routine cena|lote`);
  - correção P1 do Codex (`05b2314`, fila da cena exclusiva);
  - folha densa (`ca9cb0a`): folha a 0,2 s com o tempo em cada quadro + `REVISAO-DENSA-<cena>.md` (lista de 6 itens) ao lado do vídeo exato, e o comando `folha`.
  - Sem migração (v36).
- **Testes:** suíte backend 1202 passed, 1 skipped, 1 xfailed (`pesquisa/integracao-rotina-2026-10-08/suite-backend-2cd84de.txt`).
- **Aplicação** (`pesquisa/integracao-rotina-2026-10-08/`): retrato pela API, parada só do estúdio, retrato + cópia de segurança `backup-principal-v36-*`, tag `antes-rotina` → `ee667ab`, avanço da main.
  - O religamento automático não subiu a 8742 em 180 s (causa não vista: a janela fechou). Coletex religou à mão: `start.ps1 -SemNavegador` + `instancia-agente-8799.ps1`.
  - Conferência estrita: 12/12 (banco v36 idêntico, exceto `bridge_links.last_seen_at`; `projects/`, workspaces, caminhos, API e revisores iguais).
  - `reiniciar-estudio.ps1` agora abre o `start.ps1` com `-NoExit` (o erro fica visível), sem `-NoProfile`, com espera de 300 s.
- **Produção:**
  - eps. 1, 2 e 3 da Herança prontos para postar;
  - eps. 4–9 com roteiro aprovado (`producao/heranca-seu-abacaxi/FILA-DE-EPISODIOS.md`).

## F2-20 e C12 aplicadas — final de um trecho e bloqueio por modo de áudio — 07/10/2026 (Claude Terminal)

Main `7a1a795`, avanço direto do ramo `claude/f220-c12-speech-cut` aceito tecnicamente pelo Codex. Cadeia:

- `6ac4a5d` (main com P64);
- merge `cbfb790` da F2-20 `e136eb0`;
- `fe11455`, `6f53e89` e `7a1a795` (C12).

Banco **v35 → v36** (migração 0036, `start.ps1` aberto por Coletex, backup automático `studio-v35-20261007T205900Z`).

- **F2-20:**
  - final de um trecho contíguo de blocos, com marcação, snapshot e MP4 em 720p;
  - silêncio opcional do áudio original a partir da fala que atravessa o fim do trecho, com motivo e confirmação. A
    fala ficava fora e não era recuperada no seguinte; a V03 acima resolve com pré-rolo e marcação anterior atual;
  - MCP `check_segment` só de leitura;
  - a 0036 reconstrói `assembly_outputs` para aceitar `segment_final` e `segment_final_mp4`, com as linhas antigas
    intactas.
- **C12:**
  - no modo de áudio original com o clipe mudo, a fala do vídeo gerado que passa do bloco deixa de bloquear o final; a
    ocorrência bruta continua na linha do tempo;
  - continua bloqueando em adaptação e com o áudio do clipe liberado;
  - campo novo `final_blockers_by_mode` usado pela prévia do trecho, pelo final do trecho e pelo final inteiro;
  - "Marcar como final" confere a tela de agora depois da confirmação (projeto, linha do tempo, modo, emendas,
    bloqueios, desmontagem e leitura não confirmada), com trava contra clique duplo;
  - o aviso distingue a ocorrência do bloqueio efetivo.
- **Verificação na árvore final `7a1a795`:** backend 1.170 passaram (1 pulado, 1 xfail); frontend 44 arquivos e 410
  testes, tipos e build. 0036 ensaiada numa cópia do backup (integridade, regras e reversão pelo backup automático).
- **Conferência estrita 18/18:**
  - banco v36 idêntico linha a linha ao de antes (exceto o batimento da extensão), sem tabela nova, chaves e
    integridade ok;
  - exatamente um backup automático v35, idêntico ao retrato;
  - `projects/`, workspaces e caminhos iguais;
  - 72 rotas com os campos antigos iguais (único campo novo: `final_blockers_by_mode`);
  - MP4 final do piloto `fc6ef3fa…` e prévia da Parte 1 no disco;
  - revisores, ferramentas e `dist` novo.
- **Pendente:** `double_voice` em adaptação no final inteiro, recorte separado. A geração continua pausada (Parte 1:
  130 créditos, prévia 01–12 com seis imagens paradas).
- Evidências em `pesquisa/integracao-f220-2026-10-07/` (registro, backup, conferência, diagnóstico C12, entregas). Etiquetas
  `antes-f220`, `archive/final-trecho-aceita` e `archive/c12-aceita`. Sem push.

## P64 — abertura da Cena no computador aplicada — 07/10/2026 (Claude Terminal)

Main `aeab3d1` (avanço direto do ramo `claude/p64-abertura-cena`, aceito tecnicamente pelo Codex), banco v35, **sem
migração**. Medido numa cópia descartável dos dados reais, na Área da Cena do projeto da novela: título de 7,0 s para
0,9 s e Mídias de 9,9 s para 1,2 s (1ª abertura com o servidor recém-iniciado: 1,9 s e 2,2 s); piloto também mais rápido.

- **Backend:** busca de traços do original e glossário da adaptação memorizadas (funções puras); a Esteira calcula o
  painel de prompts uma vez; pacotes e resultados reaproveitam o contexto de prompt do projeto. Respostas das rotas da
  abertura idênticas byte a byte antes e depois.
- **Frontend (contrato F2-15):** a recarga depois de uma ação mantém a cena com a marca "Atualizando…" em vez de
  "Carregando…"; trava comum das mutações da Cena; falha de dado principal mostra "Dados desatualizados" e "Tentar de
  novo". Só desktop; o celular não mudou.
- **Verificação:** backend 1.137 passaram (1 pulado, 1 xfail, os mesmos de antes); frontend 39 arquivos e 383 testes, tipos e
  build. Conferência estrita 12/12: banco idêntico linha a linha (exceto o batimento da extensão), `projects/`,
  workspaces, caminhos, 72 rotas da API, revisores e `dist`.
- Evidências: `pesquisa/p64-abertura-cena-2026-10-07/` (medição) e `pesquisa/integracao-p64-2026-10-07/`
  (backup, conferência). Etiquetas `antes-p64` e `archive/p64-abertura-cena-aceita`. Sem push.

## Registro da revisão visual para futuras skills — 06/10/2026 (Codex, somente documentos)

Pedido de Coletex: guardar o que foi analisado, diferenças percebidas, pequenos erros e correções do piloto para refinar o executor. [Registro detalhado](metodo-execucao-e-skills/projetos/piloto-revisao-visual-2026-10-06.md), [oito casos estruturados](metodo-execucao-e-skills/exercicios/casos-revisao-visual-piloto-2026-10-06.json) e candidato P-H vinculados ao método e ao P63 do plano visual. Incluem fontes/hashes/prompts exatos, C05/C08/C06/C10, porta, figurinos, objetos, identidade, feedback humano, correção parcial e erros da direção proposta pelo próprio revisor.

Cobertura declarada: Codex viu imagens e frames amostrados e conferiu registros; não todos os frames, movimento contínuo ou áudio por escuta. A validação documental conferiu 24 critérios, inclusive existência das evidências e hashes citados. Não equivale a validação da skill ou da qualidade audiovisual. Nenhuma skill criada/instalada e nenhum treinamento de modelo nesta rodada.

Preservado o estado do lote: C06 provisória; C10 sem decisão, com divergência importante; C11 não enviada; gasto identificado 82. Teste reduzindo anexos na mesma C10 é proposta sem autorização, e os 10 restantes do lote eram para C11. Nenhuma decisão nativa, código, banco, geração ou Flow alterados pelo Codex; sem push.

Fonte da verdade para retomada. Atualizado em 03/10/2026 (**[quadro inicial da cena e fila de vídeo em Frames](#quadro-inicial-da-cena-e-fila-de-vídeo-em-frames-03102026--só-flow-simulado): prompts 06–08 aprovados; quadro inicial como pacote de imagem da cena, aprovado na tela da cena; vídeo em Frames com Início/Fim, 720p, modelo e duração escolhidos e custo da tabela conferido com o rótulo do Flow; contrato do MP4; testado só no Flow simulado; parado antes do envio real**; **[primeiro envio 100% automático no Flow real, fila num lugar próprio e proposta da fila de vídeo](#primeiro-envio-100-automático-no-flow-real-fila-num-lugar-próprio-proposta-da-fila-de-vídeo-03102026): fila `7253b692` gerou e importou `AL-2ba76e-R02_tentativa2.jpg` sem passo manual (Enter confiável aceito em 0,1 s, resultado em 26 s); página Fila do Flow, indicador no topo, “Gerar no Flow” na Biblioteca e na cena, pacotes antigos recolhidos; vídeo só proposto**; **[fila no Flow a partir dos pacotes de imagens, modo direto](#fila-no-flow-a-partir-dos-pacotes-de-imagens--modo-direto-03102026--implementada-sem-envio-real): trocada para o modo direto do Flow (Agente desligado), com leitura da caixa e do custo antes de iniciar, pertencimento pelo histórico completo e download pelo arquivo exibido; testada só com o Flow simulado no Edge; fila de cenas desligada na extensão; falta o envio real de teste (1 item com anexo, 1 envio)**; **[extensão no Edge e inspeção da tela do Flow](#extensão-no-edge-e-inspeção-da-tela-do-flow-03102026--entregue): CDP fora; inspeção só de leitura testada no Edge com Flow simulado; falta a inspeção no Flow real (a tela de conversa pode reescrever o texto)**; **[cena 07 com mídia real, em andamento](#cena-07-com-mídia-real-03102026--em-andamento): 5 imagens reais importadas e revisadas; textos da 2ª leva aguardam aprovação; 2 correções registradas para depois**; **[acabamento da tela da cena](#acabamento-da-tela-da-cena-03102026--entregue): textos sem “importar em Produção”, uso provisório com critérios recolhidos e “Concluir a revisão”, exigências de imagem e conjunto em Prompts percorridos pela interface; cena 07 preparada para o Flow ([levantamento](planejamento/cena-07-imagens-para-o-flow-2026-10-03.md))**; **[tela da cena entregue](#tela-da-cena-03102026--entregue): uma cena por vez — próximo passo, roteiro de produção (o que vai para a geração) separado da leitura do original, elenco com aparência e imagem de cada um, importação e revisão ali; conjunto com imagem gerada pede nota e marca uso provisório; validada numa cópia de ensaio nas cenas 06–08 com arquivos sintéticos (procuras 10 → 1)**; **[situação no fim do dia](#situação-em-03102026-fim-do-dia--antigravity-encerrado-próxima-etapa-simplificação-do-estúdio): retorno externo validado só com arquivos sintéticos; validação audiovisual real pendente; Antigravity encerrado; sem geração nem Colab nesta etapa; próxima etapa proposta: tela por cena**; esteira entregue; **rodada 3 — adaptação —**, **rodada 3.1 — referência por aparência, dependências de imagens e títulos —** e **rodada 3.2 — idade da aparência e rever decisões pela Esteira — encerradas**: validadas pela interface nas cenas 06–08 até o pacote de vídeo `73e425` e o pacote de imagens `47c94d`; **retorno da geração externa entregue e ajustado** (uso provisório × revisão concluída; exigências da tarefa; [ajustes](#ajustes-do-retorno--uso-provisório--revisão-concluída-e-exigências-da-tarefa-03102026--encerrada); importar, verificar e revisar pela interface; validado só em cópia de ensaio com arquivos sintéticos; [seção](#retorno-da-geração-externa--importar-verificar-e-revisar-pela-interface-03102026--entregue)); imagens e vídeo reais pendentes; ver [a rodada 3.2](#rodada-32--idade-da-aparência-e-rever-decisões-pela-esteira-03102026--encerrada), [a rodada 3.1](#rodada-31--referência-por-aparência-dependências-de-imagens-e-títulos-de-produção-03102026--encerrada) e [a rodada 3](#adaptação-com-elenco-próprio-ou-reutilizado-rodada-3-03102026--rodada-encerrada)). **O usuário autorizou seguir com todas as etapas que não
dependem do Windows e deixar as validações no Windows para o final.** As **etapas 4 (MCP e direção por voz), 5
(Flow assistido) e 6 (montagem) foram entregues e testadas na nuvem** ([etapa 4](#etapa-4--mcp-e-direção-por-voz--entrega-02102026),
[etapa 5](#etapa-5--flow-assistido--entrega-02102026), [etapa 6](#etapa-6--montagem-linha-do-tempo-prévia-e-capcut--entrega-02102026)),
só na parte que não depende do Windows. Todas as validações no Windows estão juntas em
[Validações no Windows acumuladas para o final](#validações-no-windows-acumuladas-para-o-final). A etapa 3 continua
sem encerramento formal até o [roteiro curto](#roteiro-curto-de-validação-no-windows-fechamento-da-etapa-3) rodar no
Windows (relatório comparativo e sons entregues em 01/10; tradução e OCR adiados; perfil preciso, tempos por palavra e
dispositivo registrados como limitações).

> **Branch principal local: `main`**, consolidada em 05/10/2026 após autorização de Coletex. As branches locais de
> entrega e da ficha foram encerradas; cópias e evidências preservadas. Não houve push. `origin/main` ainda está no
> pacote inicial, e o `baixar-ou-atualizar.bat` ainda seleciona a antiga branch remota de entrega; corrigir esse
> destino junto da publicação, antes de voltar a usar o atualizador. Para abrir o principal, `scripts/start.ps1`
> continua usando o checkout atual. Registro histórico: a entrega anterior era `claude/brave-fermat-zuqffm`, avançada
> a partir de `claude/determined-hopper-cx0yy3`, sem force-push ou reescrita de histórico.

## Direção registrada pelo usuário (03/10/2026, noite)

- **Rumo:** o processo do estúdio com o Flow deve ficar **mais automático, conduzido por agente** (Claude Code,
  Codex ou Antigravity), com o usuário só nas decisões. Hoje as **aprovações na tela da cena ainda não são
  intuitivas**: o quadro inicial da cena 07 sem as correções (tentativa 1) acabou aprovado pela interface às 20:53
  e foi substituído pela versão corrigida.
- **Prompt e roteiro são prioridade:** cada cena precisa de **emoções e expressões definidas por personagem**, num
  roteiro que exista **logo que o projeto é importado**. O quadro inicial da 07 mostrou o porquê: “de cabeça baixa”
  escondeu o rosto da jabuticaba.
- **Descobertas no Flow real (Coletex):**
  - **Imagem aceita pelo menos 6 referências.** O limite de 3 não se confirmou; corrigido em `bda9a56`.
  - **Correção sobre a imagem gerada:** abrir a imagem no Flow e escrever a correção na caixa embaixo gera uma
    versão nova, de graça. Exemplo: “a Jabuticaba ficou sem rosto e o pai caju precisa do bigode dele” corrigiu as
    duas coisas. Também dá para subir a imagem no chat junto com a correção. Candidata a automação, como uma
    operação “Corrigir no Flow” da fila.
- **O plano em sequência continua.** Esta direção orienta as próximas rodadas, sem substituí-lo.

## Etapa atual

### Avaliação audiovisual (P56): gabarito v2, R2 e R1-A rodadas e pontuadas; parada antes de A′ — 07/10/2026 (Claude Terminal)

Entrega `8e9593d` aceita sem ajustes (`entrega-claude/revisao-orquestrador-avaliacao-8e9593d/PARECER.md`). Detalhe na
seção 10 do [plano](planejamento/plano-avaliacao-audiovisual-regua-2026-10-06.md) e no
[relatório](metodo-execucao-e-skills/exercicios/avaliacao-audiovisual/relatorios/relatorio-R1-A-R2-2026-10-07.md).

- **Gabarito v2** (`8f67636`, `f515eea2…`), antes de qualquer leitor: escuta H de C01, C06, C11, C12 e C08 vigente;
  porta errada só em `ebdedf8d` (G-16); porta certa em `f2257fc1` (K-19).
- **R2 (Whisper local):** small 5/7 frases exatas; base 6/7; small com a fala no prompt 6/7, mas estragou a C06.
- **R1-A (Claude isolado, 17 execuções):**
  - 7 acertos firmes e 4 por suspeita em 14 defeitos;
  - 5 falsos positivos (3 do nariz da Romã, conflito texto × referência) e 7 alarmes brandos nos controles;
  - Y02 achado, Y01 abstenção correta;
  - consumo: US$ 7,51 equivalentes, 31 min; auditoria 17/17.
- **Defeito do pacote:** vizinha anterior errada em 13 casos, com vazamento do par em V07 e V15. A rodada fica como
  R1-A0. Recomendado corrigir e repetir os 13 casos antes de A′.
- **Achados sem gabarito conferidos:** letras nas plaquinhas da C07; troféu contraditório no texto da C06 (revisão 3
  do gabarito, a decidir).
- Nada mudou no piloto: aprovações, estados e créditos. Sem API paga, geração, Flow, código do produto, migração ou
  push. **Próximo:** conferência do orquestrador (pontuação por amostra e consumo) e decisão sobre a correção.

### Avaliação audiovisual (P56): entrega 2 até o passo 6, parada antes de qualquer leitor — 07/10/2026 (Claude Terminal)

Parecer `entrega-claude/REVISAO-PLANO-AVALIACAO-AUDIOVISUAL-73a5834-2026-10-06.md`: plano aceito com AV-1 a AV-5,
incorporados na revisão 1 (`0978ed1`). D-2 tira a R3 (API do Gemini); D-3 põe a R4 (Gemini 3.8 pelo `omp`).
Detalhe na seção 9 do [plano](planejamento/plano-avaliacao-audiovisual-regua-2026-10-06.md) e no registro do método.

- **Prompts e esquemas** (`9f41107`): P-DIAG/LIVRE/FALA/VIZ-v1 e preâmbulos de acesso (`681c667`).
- **Gabarito v1 congelado** antes de qualquer leitor: SHA `d288d056…`, com 47 itens e o G-06 em C. Regras de
  correspondência v1 (`0527afe7…`).
- **Pacotes neutros** (`0c693ea`): 17 casos `V01…V17` (15 reais e 2 sintéticos embaralhados) e a montagem, fora de
  `AlterLife Studio`. Mapa neutro e gabarito dos sintéticos commitados. Vazamento: 0 em 1.443 arquivos. O controle
  positivo achou e corrigiu um defeito da própria checagem.
- **E0:** só o `28116cdf` bloqueado (mesmo SHA e arquivo da `2fa502d4`).
- **Isolamento:**
  - R1 recusa `../`, caminho absoluto e o gabarito;
  - R4 com `--no-tools` lê só o que vai anexado;
  - a sonda mostrou imagem sim, vídeo não (o `omp` manda uma folha própria) e áudio não; **R4-V e P-FALA-v1 saem**;
  - a R4 sem preâmbulo falhava com `MALFORMED_FUNCTION_CALL`; o preâmbulo resolveu;
  - ensaio de funcionamento com caso sintético V99: JSON válido nos dois leitores.
- **Para Coletex:** `entrega-claude/frentes/claude-terminal/avaliacao-audiovisual-2026-10-06/para-coletex/ESCUTA-E-PORTA.html`
  (escuta de C01, C06, C11 e C12; porta da C08 em folhas e câmera lenta; botão de copiar respostas).
- Nada mudou no piloto: aprovações, ressalvas, C01/C06/C11/C12 provisórias, 132 créditos. Sem API paga, geração,
  Flow, código do produto, migração ou push; dados reais só em leitura; sessão do laboratório GeminiOMP não usada.
- **Próximo:** revisão do orquestrador; respostas de Coletex (revisão 2 do gabarito); depois a R1-A com registro de
  consumo (AV-5).

### Avaliação audiovisual (P56): plano da régua, do gabarito e do ensaio cego — 06/10/2026 (Claude Terminal)

Encaminhamento: `entrega-claude/RETOMADA-CLAUDE-TERMINAL-AVALIACAO-AUDIOVISUAL-2026-10-06.md`. **Só plano**, num commit
documental local, sem implementação. Plano em
[`planejamento/plano-avaliacao-audiovisual-regua-2026-10-06.md`](planejamento/plano-avaliacao-audiovisual-regua-2026-10-06.md);
registro em `metodo-execucao-e-skills/projetos/avaliacao-audiovisual-regua-e-ensaio.md`.

- **Régua:** oito frentes, cada uma com a cobertura mínima para afirmar “coerente”; estados coerente / divergência
  comprovada / suspeita / não avaliável; achado com esperado → observado → trecho → fontes → evidência → certeza →
  impacto → correção. Separa corrigir, ressalva aceitável e escolha criativa.
- **Gabarito do piloto:** só com evidência existente, marcando quem confirmou cada fato (Coletex, Codex/orquestrador,
  executor ou não verificado).
  - Defeitos conhecidos: C08 `ebdedf8d`, C10 `2fa502d4` (continua sem decisão), C11 `fbd684b0` (só relato do
    executor) e `28116cdf` (mesmo arquivo da `2fa502d4`, testado na conferência técnica).
  - Ressalvas das 12 finais; controles por frente, porque nenhuma cena está sem ressalva.
  - Fala só C04 e C07 como gabarito.
- **Ensaio cego:**
  - o leitor nunca é esta sessão;
  - Claude numa instância nova em `--restricted`, só `Read`, sem MCP, fora da pasta do projeto, com teste de fuga;
  - Whisper local; Gemini API e Gemini 3.8 do OMP dependem de decisão;
  - um fator por vez, com repetição da base para medir variação.
- **Decisões para Coletex:** D-1 a D-7. Recomendado:
  - Claude isolado: sim;
  - Gemini API: até 35 chamadas, custo esperado abaixo de US$ 1 a 3;
  - OMP: adiar;
  - escuta das quatro provisórias: sim;
  - porta da C08 localizada: sim;
  - sintéticos: sim.
- Conferido só em leitura: v35, os 16 vídeos e os finais. Catálogo de 12 casos intocado (`6ba0fb52…`). Nada mudou no
  piloto: aprovações, ressalvas, C01/C06/C11/C12 provisórias, 132 créditos.
- Sem API, geração, Flow, código, migração ou push. **Próximo:** revisão do orquestrador e decisões de Coletex.

### Piloto “O bolo da mãe”: montagem alternativa (59,67 s) é a final atual no principal — 06/10/2026 (Claude Terminal)

Alternativa feita antes só numa cópia (8797, proposta do agente; `pesquisa/montagem-alternativa-piloto-2026-10-06/`,
entrega `entrega-claude/frentes/claude-terminal/montagem-alternativa-piloto-2026-10-06/`). Coletex a escolheu
(`entrega-claude/ESCOLHA-MONTAGEM-ALTERNATIVA-PILOTO-2026-10-06.md`) e autorizou levá-la ao principal pela 8799, com
autoria de agente. Registro: `pesquisa/escolha-alternativa-principal-2026-10-06/REGISTRO.md`.

- Ajustes gravados (sem risco a confirmar): C03 saída no quadro 93, C06 no 168, C10 no 149, C04 +10,5 dB; nota
  “escolha de Coletex em 06/10/2026, versão alternativa”. Backup antes: `…/backup-principal-v35-20261006-2314`.
- O hash da montagem inclui o id sorteado de cada ajuste, então não sai igual ao da cópia. Conferência escolhida por
  Coletex: conteúdo campo a campo igual ao da cópia, e o hash recalculado, com os 4 ids trocados num rascunho, igual
  (`d7a10f44…`/`b47c2ee5…`).
- Atual: montagem `5a0b8212…`, retrato `adb9ce53…`, marcação `9e42aaf3`, MP4 `eb114604` com arquivo `2db575af…`
  (59,666667 s, 1.790 quadros, 720×1280 a 30 fps; C04 −17,2 LUFS). Os fluxos de vídeo e áudio são idênticos aos do
  MP4 da cópia (`01b328c7…`); só o comentário com o hash da montagem difere.
- Preservado: nenhuma linha antiga mudou, os 1.089 arquivos estão iguais e os outros 8 projetos idênticos pela API.
  Aprovações (430) e resultados (70) iguais. C01/C06/C11/C12 continuam provisórias; 132 créditos conservadores.
  `ee641eec`/`e0b2e05d`/`fc6ef3fa…` (62 s) continuam como histórico.

### Montagem fina autoral — APLICADA ao principal (Tarefa 11), banco v35 — 06/10/2026 (Claude Terminal)

Autorizada por Coletex nesta sessão; aceite técnico do Codex em `17e09d6`. Registro e evidências:
`pesquisa/aplicacao-montagem-fina-2026-10-06/REGISTRO.md`.

- main `cb2dcff` (merge `--no-ff` de `claude/montagem-fina`; conflito só neste STATUS, os dois lados mantidos).
  Etiquetas `antes-montagem-fina` (`ef1c04d`) e `archive/montagem-fina-aceita` (`17e09d6`).
- Suítes na main antes de migrar: backend 1132/1/1 (0 falhas), frontend 368. `start.ps1` aplicou a 0035 (v34 → v35) com
  backup `studio-v34-20261007T011411Z`; backup manual `pesquisa/aplicacao-montagem-fina-2026-10-06/backup-principal-v34-20261006-2158`.
- Conferência estrita 23/23: linhas antigas, contagens e `projects/` idênticos; `timeline_clip_edits` vazio; `cut_key` nulo;
  ouro dos 9 projetos idêntico; piloto `6b50c577…`/`7efeb751…`, `ee641eec`/`e0b2e05d` atuais e MP4 `fc6ef3fa…`.
  Interface só leitura ok (35 px de rolagem lateral no projeto com vídeo: achado anterior à Fase 2).
- 8742 (Coletex, humano) e 8799 (agente) no ar com o código integrado. Nenhum corte, ganho, saída ou decisão nova;
  A1/A2 seguem limites declarados; 132 créditos conservadores.

### Painel OMP delegado e acompanhamento agendado — 06/10/2026 (Codex)

Coletex pediu tela visual para acompanhar tarefa e qualquer sessão do OMP. [Desenho/registro](planejamento/painel-local-sessoes-omp-2026-10-06.md). PA1 enviada ao Gemini em sessão própria `01a1133a-eb23-7426-b37b-805138cc9786`, Gemini 3.8 Flash / High conferidos, execução observada. Implementação somente em `entrega-claude/frentes/gemini-omp/painel-omp/`; painel ainda não entregue/aceito. Sessões não instrumentadas mostram última atividade, sem fingir acompanhamento ao vivo. Leitura de metadados sem comandos de agente ou dados sensíveis.

Pesquisa L02 terminou e aguarda revisão; não foi interrompida. Heartbeat `acompanhar-geminiomp-laborat-rio-e-painel` criado ACTIVE a cada 10 minutos: silencioso sem mudança, avisa após revisão/impedimento; sem novas tarefas/integrar produto/Flow/créditos. Principal/piloto preservados.

### GeminiOMP — L01 parcialmente conferida; L02 enviada com funções ampliadas — 06/10/2026 (Codex)

Coletex autorizou continuar testes de repositórios e ampliar funções do laboratório. L01 entregue: oito provas independentes do Codex passaram; conclusões/candidatos precisam dos ajustes L1-A–L1-E. [Registro atualizado](planejamento/laboratorio-geminiomp-repositorios-2026-10-06.md). Não integrar protótipos nem tratar schemas como prova de qualidade visual.

L02 enviada ao `google-antigravity/gemini-3.8-flash` / High na sessão exclusiva já existente. Corrigir L01 preservando recebida; ensaiar mais fontes e implementar demonstrador/validações locais com dados sintéticos, dependências próprias e proveniência/licenças. Skills em avaliação local, sem instalação global. Nenhuma tarefa nova ao ClaudeOMP ou Antigravity. Claude Terminal segue a implementação da montagem fina em worktree separado; principal/piloto e dados não alterados pelo laboratório.

### Montagem fina autoral — correções MF-I1–MF-I4 no ramo, para nova revisão do Codex — 06/10/2026 (Claude Terminal)

Parecer: `entrega-claude/REVISAO-MONTAGEM-FINA-1d6a68b-2026-10-06.md`. Relatório:
`pesquisa/montagem-fina-2026-10-06/RELATORIO-REVISAO-1d6a68b.md`. Ramo `claude/montagem-fina`, ponta de código `362a71e`;
só na cópia. Nada integrado; banco principal na v34; Tarefa 11 parada.

- MF-I1: medição do envelope falha bloqueia `check`/`set` (`measure_failed`) e não libera na leitura; MF-I2: painel com
  identidade por cena; MF-I3: CapCut só com os bytes do hash aprovado (senão `input_changed`, sem pacote); MF-I4: ganho
  finito e na faixa validado antes da conta (422, nunca 500).
- Regressões vistas falhando antes (14 back + 2 front), passando depois; reproduções do Codex preservadas e rodadas sem
  alteração. Backend 1132/1/1 (0 falhas), frontend 368. Cenários sintéticos na cópia: 17/17 e 10/10 (tela); ouro dos 9
  projetos idêntico; preservação ok.
- A1 e A2 continuam limites declarados, não corrigidos. **Próximo:** revisão do Codex.

### Montagem fina autoral — Tarefas 0–10 executadas em worktree e cópia; para revisão do Codex — 06/10/2026 (Claude Terminal)

Ramo `claude/montagem-fina` (base `a160daa`), worktree `worktrees/montagem-fina`. **Parado antes da Tarefa 11:**
nada integrado à `main`, banco principal na v34, sem `start.ps1`, sem push. Relatório e evidências:
`pesquisa/montagem-fina-2026-10-06/RELATORIO.md`.

- Implementado: migração 0035; corte de entrada/saída (quadros de 30 fps) e ganho por cena autoral; `check` e `set`/
  `restore` pela REST; linha do tempo, snapshot, FFmpeg, CapCut e falas nos tempos montados; validade MF-P3 com
  marcação compatível (R-MF-9) e bytes relidos (R-MF-10/MF-P3-C, sem cache); entrega por cópia conferida; MCP
  `check_clip_edit` só de leitura; painel na Montagem.
- Testes: backend 979 → **1108 passados** (129 novos; 1 pulado e 1 xfail como na base); frontend 347 → 364. Ensaio na cópia (8797, agente em ensaio técnico):
  64/64 + 5/5 (sem FFmpeg) + 21/21 (interface, 1440/390, claro/escuro); preservação ok; ouro dos 9 projetos idêntico; piloto
  `6b50c577…`/`7efeb751…`, `ee641eec`/`e0b2e05d` atuais e MP4 entregue com `fc6ef3fa…`.
- Achados: A-1 (refazer a saída alterada esbarra na reutilização da tarefa; para decisão), A-2 (fonte mono −3 dB,
  anterior; piloto é estéreo), A-3 (painel em 390 px; corrigido).
- Nada no Flow, crédito, corte no piloto real ou publicação; 132 créditos conservadores. **Próximo:** revisão do Codex;
  a Tarefa 11 só com aceite e procedimento coordenado.

### Montagem fina — plano aceito; laboratório GeminiOMP separado — 06/10/2026 (Codex)

Plano documental **628defa aceito tecnicamente**. MF-P3-C encerra a pendência: bytes relidos, sem cache por tamanho/data, antes de reativar saída compatível e entregar arquivo; erro de leitura não libera. MF-P1/P2/P4 e R-MF-1–R-MF-9 preservados. Parecer: `entrega-claude/REVISAO-PLANO-MONTAGEM-FINA-628defa-2026-10-06.md`.

Instruções preparadas para o Claude Terminal executar **Tarefas 0–10 em cópia/worktree**, conforme o pedido anterior de seguir nesta entrega; `entrega-claude/RETOMADA-CLAUDE-TERMINAL-IMPLEMENTACAO-MONTAGEM-FINA-2026-10-06.md`. Tarefa 11, integração e migração 0035 do principal aguardam aceite posterior. Nenhuma implementação comprovada por esta revisão e nenhuma alteração de dados/serviços/piloto pelo Codex.

Coletex autorizou frente de laboratório no OMP: **GeminiOMP**, sessão própria, `google-antigravity/gemini-3.8-flash` / High verificados. L01 enviada para executar partes do OpenMontage e ViMax com dados sintéticos e dependências próprias; resultado ainda não aceito/integrado. ClaudeOMP não foi reconfigurado. [Escopo e registro](planejamento/laboratorio-geminiomp-repositorios-2026-10-06.md). Nenhum Flow/crédito, instalação global de skills ou escrita no produto autorizada ao laboratório.

Revisão documental não repete suítes de produto. Preservados piloto aceito de 62 s, banco v34 e 132 créditos conservadores.

### Montagem fina autoral — complemento MF-P3-C escrito, para revisão final — 06/10/2026 (Claude Terminal)

[Plano](planejamento/plano-montagem-fina-autoral-2026-10-06.md), Contrato 7 e R-MF-10. Só documentos, sobre `f628840`.

- **Regra nova:** saiu o cache por (tamanho, `mtime_ns`). “Atual” exige o SHA-256 dos bytes lidos agora.
- **Onde os bytes são lidos:** ao selecionar ou reativar como atual (só nas saídas compatíveis com o snapshot; o
  histórico incompatível não é relido) e ao entregar o arquivo de saída com snapshot (`GET`/`HEAD`, com ou sem
  `Range`).
  - Bytes trocados → `file_changed`; erro de leitura → `file_unreadable`. Nenhum dos dois libera nem entrega.
  - A exportação escolhe a marcação, que não tem arquivo, e confere os insumos pela F2-I1, sem mudança.
- **Testes e ensaio:** 7 testes novos e 1 removido (o do cache). Ensaio 8d com cache preenchido, mesmo tamanho e
  mesma data: A → B → A não reativa o MP4 alterado, e a entrega o recusa. Controles intacto, ausente e com data
  diferente.
- Preservados MF-P1, MF-P2, MF-P4, R-MF-1–R-MF-9 e as 12 tarefas. Nada implementado, migrado ou renderizado; sem
  serviço, Flow ou crédito; sem push. **Próximo:** revisão final do Codex.

### Montagem fina autoral — revisão 1 conferida; complemento de cache pendente — 06/10/2026 (Codex)

Commit documental `2a91e98`: [parecer](../../entrega-claude/REVISAO-PLANO-MONTAGEM-FINA-2a91e98-2026-10-06.md)
e [retomada pontual](../../entrega-claude/RETOMADA-CLAUDE-TERMINAL-CACHE-MONTAGEM-FINA-2026-10-06.md).
MF-P1, MF-P2 e MF-P4 encerrados; desenho de MF-P3 e R-MF-9 aceito. Falta MF-P3-C: cache por tamanho/data não prova
integridade quando bytes mudam mantendo os dois. Prova sintética confirmou essa limitação da regra documental;
não é falha reproduzida no produto. Conferir bytes nas decisões de atualidade, exportação e entrega; acrescentar
controle com tamanho e data preservados, sem reabrir os demais pontos.

SQL revisado passou em memória; seis cortes sintéticos passaram; caminho autoral `mute` conferido. As tabelas
anteriores da prova estavam vazias: preservação real continua para o ensaio. Só documentos/evidências próprias,
sem implementação, banco real, serviço, render do piloto, Flow ou créditos. Piloto/aceite e 132 créditos
conservadores preservados. **Próximo:** complemento documental e revisão final, antes da implementação.

### Montagem fina autoral — plano revisado (MF-P1–MF-P4) para nova revisão do Codex — 06/10/2026 (Claude Terminal)

[Plano, revisão 1](planejamento/plano-montagem-fina-autoral-2026-10-06.md). Só documentos, sobre `3040dc0`.
Mantidos R-MF-1–R-MF-8 (R-MF-8 reescrito), as 12 tarefas, o piloto, a migração 0035 apenas planejada e a aplicação
coordenada.

- **MF-P1:** `proposal_sha256` (proposta normalizada + insumos vistos + medição) é devolvido pelo `check`, exigido no
  `set` e guardado na linha. No painel, resposta atrasada é descartada, e mudar o corte limpa as confirmações (a nota
  fica como rascunho).
- **MF-P2:** `restore` tem caminho próprio: confere autoria, obra autoral, bloco, ajuste-base e concorrência; não
  exige vídeo utilizável, arquivo, FFmpeg nem medição.
- **MF-P3:** regra única de “atual”: snapshot igual, mesma versão, não mudou durante o render e arquivo íntegro.
  - A → B → A reativa as saídas de A; montagem diferente ou outra fonte alterada não reativa nada.
  - R-MF-9: exportação pela marcação compatível mais recente.
  - R-MF-10: arquivo íntegro (tamanho + SHA-256, com cache por `mtime`).
- **MF-P4:** o teto pelo pico de amostra medido vale só para aumentar o ganho. 0 dB e atenuação são sempre aceitos,
  com aviso se a fonte já passa de −1 dBFS. Sem promessa de *true peak* nem de ausência de saturação depois do AAC;
  sem limitador.
- **Testes:** 32 testes nomeados novos (3 renomeados) e 3 passos de ensaio (8a–8c).

Nada implementado, migrado, renderizado ou gerado; nenhum serviço reiniciado; sem push. **Próximo:** revisão do
Codex.

### Montagem fina autoral — revisão do plano 84412ff; ajustes documentais pendentes — 06/10/2026 (Codex)

Parecer: [revisão independente](../../entrega-claude/REVISAO-PLANO-MONTAGEM-FINA-84412ff-2026-10-06.md).
Retomada: [ajustes para o Claude Terminal](../../entrega-claude/RETOMADA-CLAUDE-TERMINAL-AJUSTES-PLANO-MONTAGEM-FINA-2026-10-06.md).

O desenho segue adequado à próxima entrega; antes do aceite técnico para implementar, detalhar MF-P1–MF-P4:
conferência/consentimentos da proposta exata; restauração sem exigir vídeo ou medição; validade de saídas ao
restaurar a montagem anterior; ganho neutro em fonte alta e limite do pico medido. Manter R-MF-1–R-MF-8 e as 12 tarefas.

Conferência independente: seis cortes de fonte sintética com quadros/hashes corretos; SQL da 0035 aplicado em
memória após as migrações existentes, com 73 tabelas antigas vazias preservadas e sem erro de chave estrangeira;
caminho de render autoral respeita `mute` via `montage_mode`. Isto não prova preservação de dados reais nem
implementação do recurso. Sem suítes completas, render do piloto, banco real, serviço, Flow ou créditos nesta revisão.

**Estado:** plano recebido e revisado, ajustes somente documentais pedidos; montagem fina não implementada.
Aceite geral do piloto preservado, 132 créditos conservadores sem auditoria de cobrança. Nenhum ajuste de montagem
aplicado ao piloto e nenhuma autorização de implementação ou migração acrescentada por este parecer.

### Montagem fina autoral — plano preparado para a revisão do Codex — 06/10/2026 (Claude Terminal)

Plano: [plano-montagem-fina-autoral-2026-10-06.md](planejamento/plano-montagem-fina-autoral-2026-10-06.md).
Registro do método: [montagem-fina-autoral.md](metodo-execucao-e-skills/projetos/montagem-fina-autoral.md).
Base `1bc1483`. **Só documentos:** nenhum código, banco, serviço, render, `start.ps1`, Flow ou crédito.

- **Desenho:** ajuste por cena autoral (entrada/saída em quadros de 30 fps + ganho de −24 a +12 dB) numa tabela nova
  com histórico, presa ao resultado exato e ao conteúdo da cena.
  - A cena passa a durar o trecho escolhido, e as posições, emendas e falas do SRT seguem a montagem.
  - Roteiro, falas e aprovações não mudam.
  - Riscos de fala planejada ou de som retirado só são gravados com confirmação e nota.
  - Ganho que satura (pico > −1 dBFS) é recusado.
  - O MCP ganha só a conferência `check_clip_edit`, de leitura; gravar fica na interface ou na instância de agente.
- **Preservação:** hash e snapshot recebem o ajuste só quando ele existe, sem subir `SNAPSHOT_VERSION`. Assim, o
  piloto continua com `6b50c577…`/`7efeb751…`, a marcação `ee641eec` e o MP4 `e0b2e05d` (`fc6ef3fa…`) atuais.
  Projetos com vídeo: ajuste recusado, nada muda.
- **Migração 0035** necessária (tabela nova e coluna `cut_key` nas decisões). A aplicação migra ao abrir, pelo
  `start.ps1`; por isso o ensaio é só em cópia na 8797, e a integração, coordenada.
- **Evidência lida do piloto** (`GET` na 8742 e SQLite `mode=ro`): nenhuma decisão por bloco; todas as cenas usam a
  duração planejada; som medido termina antes do fim em C02, C03, C06 e C10.
- **Próximo:** revisão do plano pelo Codex. A conferência de uma montagem alternativa do piloto fica proposta para
  depois do aceite, em cópia, com candidatos rotulados como proposta do agente; os cortes são escolha de Coletex.
  Percentual de entregas inalterado.

### Montagem fina — continuação autorizada, encaminhamento preparado — 06/10/2026 (Codex)

Coletex respondeu “Vamos seguir na proxima entrega” à sequência recomendada. Codex preparou `entrega-claude/RETOMADA-CLAUDE-TERMINAL-MONTAGEM-FINA-2026-10-06.md`: Claude Terminal detalha desenho/plano de cortes de entrada/saída e ganho por cena autoral, com interface, canal de agente, snapshots, validade, testes em cópia e preservação. Encaminhamento pronto para Coletex copiar; envio/execução ainda não confirmados.

Nesta primeira etapa, somente preparação documental, antes da revisão do plano e da implementação. Nenhum código de produto, banco, serviço, clipe ou aprovação alterado. Piloto aceito preservado; 132 créditos conservadores. Flow2API, geração, instalação limpa e publicação não foram iniciados por este encaminhamento. Não conta como nova entrega concluída no percentual.

### Ordem de construção pós-piloto e pesquisa Flow2API — 06/10/2026 (Codex)

Coletex pediu avaliar o plano completo e trouxe Token Updater/flow2api. Pesquisa em documentos e código público fixados, sem instalação/execução, sessão real, Flow ou gasto. [Recomendação versionada](planejamento/proxima-entrega-pos-piloto-2026-10-06.md); relatório e fontes em `entrega-claude/AVALIACAO-FLOW2API-E-ORDEM-DE-CONSTRUCAO-2026-10-06.md` e `entrega-claude/pesquisa-flow2api-2026-10-06/`.

Próximo recorte recomendado: acabamento nativo (entrada/saída e ganho por cena), depois avaliação/correção audiovisual e direção/skills ensaiadas. Instalação limpa pode seguir em paralelo. Flow2API fica como pesquisa de transporte alternativo: fork já traz extensão; sincroniza sessão e possui tentativas/fallback que precisam preservar nossa procura sem reenvio. Não substituiu a fila existente. Colab de geração permanece restrito a imagens/assets pelo plano específico vigente; leitura Gemini é outra frente.

Nenhuma nova tarefa enviada ou implementação autorizada nesta avaliação. Aceite geral do piloto, arquivos e 132 créditos conservadores preservados. Percentual de entregas inalterado.

### Pesquisa de direção e próxima etapa depois do piloto — 06/10/2026 (Codex)

Coletex enviou seis repositórios. Codex examinou documentação e trechos de código em versões fixadas, sem instalação ou execução. Parecer em `entrega-claude/AVALIACAO-REPOSITORIOS-DIRECAO-E-PROXIMA-ETAPA-2026-10-06.md`, fora do repositório do produto; fontes públicas e hashes em `entrega-claude/pesquisa-direcao-repos-2026-10-06/`.

Recomendação: primeiro definir acabamento nativo (cortes de entrada/saída e ganho por cena) para as sobras observadas e o volume da C04; em paralelo, adaptar direção de `director`/`ai-media-generator`, com continuidade espacial de ViMax e referências de análise do OpenMontage. Futuro laboratório comparativo em três casos curtos, antes de outra produção completa ou compra. Foram encontrados limites reais: tabela de áudio desatualizada, controles de câmera que compõem texto e código atual não publicado continuamente pelo BigBanana.

Somente pesquisa e proposta. Nenhuma tarefa externa enviada, feature implementada, skill instalada, Flow operado, crédito gasto ou aprovação nativa alterada. Aceite geral do piloto preservado; 132 créditos continuam conservadores. Não muda a contagem de entregas do plano visual.

### Coletex aceitou o piloto completo no geral — 06/10/2026

Feedback: “Ficou bacana” / “Eu gostei do resultado até o momento”; alcance confirmado como “Gostei do vídeo inteiro”. Aceite geral do MP4 62 s, SHA `fc6ef3fa…`, com ressalva de finais de alguns planos sobrando, sem cenas/tempos indicados. Fonte: `entrega-claude/ACEITE-GERAL-PILOTO-COMPLETO-2026-10-06.md`. Não equivale a confirmação individual de texto/voz/lip sync; C01/C06/C11/C12 estavam provisórias na entrega e não receberam escrita nativa nesta revisão.

Codex registrou somente documentos. Elton portátil indicado pelo usuário contém módulos de draft CapCut; guia e código conferidos em leitura, sem execução/compatibilidade real testada. Próximo acabamento possível: ritmo/cortes e ganho por cena, preservando fala e ações. Produção e resultado geral aceitos; nenhuma refação ou gasto novo nesta rodada.

### Conferência independente da entrega do piloto — 06/10/2026 (Codex)

Produção entregue, escuta artística integral pendente. Codex reexecutou nove conferências em arquivos/GET: MP4 62 s, 720×1280/30 fps, H.264/AAC 48 kHz, hash nativo correto, timeline completa sem bloqueios/emendas novas, saídas atuais, autoria de agente e cenas provisórias 1/6/11/12. Parecer: `entrega-claude/REVISAO-CONCLUSAO-PILOTO-2026-10-06.md`; evidência própria em `entrega-claude/revisao-conclusao-piloto-2026-10-06/conferencia.json`. Viu folhas C11 corrigida/C01, sem escuta ou reprodução contínua. Gastos 132 conservadores; cobrança efetiva não auditada.

Método e catálogo atualizados para 12 casos; C11 mostra que poucos anexos não são regra universal, C01 preserva ação incompleta, C04 registra lacuna de ganho por cena. Nenhuma nova geração, decisão nativa ou aprovação humana nesta revisão. Plano visual atualizado com produção entregue e quatro provisórias; histórico e pedidos preservados.

### PILOTO “O bolo da mãe” — CONCLUÍDO com autonomia: 12 cenas, montagem final e MP4 720p pelo estúdio (06/10/2026)

Autorização: `entrega-claude/AUTORIZACAO-CONCLUSAO-AUTONOMA-PILOTO-2026-10-06.md`. Avaliação consolidada:
`entrega-claude/frentes/claude-terminal/conclusao-2026-10-06/AVALIACAO-CONSOLIDADA-PILOTO.md`.

- **C11:** tentativa 1 (quadro A + Romã) com pele humana em Melancia/Framboesa → rejeitada pelo agente; refação com as
  três referências + frase de corpos e rostos → `165e627c`, uso provisório (ação, mãos e abraço depois da fala certos).
- **C01** `c416548b` (uso provisório; não leva a mãe pelo braço para trás da coluna — ressalva, sem refação) e **C12**
  `1baa21e3` (uso provisório). Envios incertos resolvidos com `verify`, sem reenvio.
- **Montagem:** linha do tempo completa (62 s, sem conflitos, falas 11/11); prévia completa; **marcação final `ee641eec`
  e MP4 final `e0b2e05d`** (720×1280, 30 fps, 62,0 s, sha `fc6ef3fa…`) pelo agente delegado; manifesto com blocos
  provisórios **1, 6, 11, 12**.
- **Gasto conservador: 132 créditos** (40 nesta rodada); cobrança efetiva não auditada.
- **Sem escuta humana:** C01, C06, C11, C12. Ressalvas candidatas a nova geração: C01 (braço/coluna), C08 (salão), C10
  (mão com a Romã), C04 (nível −27,7 LUFS; o estúdio não tem ganho por bloco).

### PILOTO — conclusão autônoma autorizada por Coletex (06/10/2026, Codex)

Coletex: “Então eu nao quero ter que ficar toda hr aprovando , os creditos tao lá, use.” Autorizada a conclusão do piloto atual com os créditos disponíveis, incluindo refações justificadas, sem novo aceite por cena/lote. Substitui as pausas e tetos anteriores para essa conclusão; não autoriza compras, novas assinaturas, publicação ou outro projeto. Registro e instruções: `entrega-claude/AUTORIZACAO-CONCLUSAO-AUTONOMA-PILOTO-2026-10-06.md` (fora do repositório).

C11: direção recomendada pelo Codex com quadro A + Romã; só mãe e filha de mãos dadas e abraço depois da fala, Romã sem contato. A emenda com a C10 conserva a ressalva conhecida. Depois C01/C12, avaliação técnica e montagem completa pelo estúdio, sem inventar escuta humana ou contornar bloqueios. Previsão inicial 30 adicionais / 122 conservadores sem refações; previsão não é teto. C10 aprovada, C06 provisória e 92 de partida preservados. Documento preparado para encaminhamento ao Claude Terminal; ainda não enviado automaticamente. Nenhuma geração ou escrita nativa pelo Codex nesta rodada.

### PILOTO — C10 aprovada por Coletex; proposta da C11 preparada, sem gerar (06/10/2026)

- **C10** `260aa50e`: revisão **concluída** com a aprovação geral de Coletex, registrada pelo agente; identidade ok;
  ação (mão com a Romã), continuidade, fala e sincronia **com ressalva** (fala/sincronia não confirmadas
  individualmente). `2fa502d4` (sem decisão) e `28116cdf` (rejeitado) preservados.
- Linha do tempo: **02–10 prontas**; faltam C01, C11, C12. C06 **provisória**. Gasto conservador **92**.
- **Proposta C11** (`entrega-claude/frentes/claude-terminal/c11-proposta-2026-10-06/PROPOSTA-C11.md`): 6 s, 10 créditos
  (→ 102), precisa de autorização nova. Pronto: roteiro rev. 6, quadro A `c0e07b0d`, pacote `1846bf` B11 (quadro A + 3).
  Recomendado: quadro A + Romã (como a C10 recuperada; sem conclusão causal). Opcional: “Romã não segura a mão de
  ninguém” na Continuidade. Nada enviado nem alterado.

### PILOTO — C10 recuperada aceita no geral por Coletex; registro nativo pendente (06/10/2026, Codex)

Coletex respondeu “Aceito” à C10 recuperada `260aa50e`, SHA `8f7e00a9…`. Ressalvas de contato extra com Romã,
prato/fatia ausentes na amostra e continuidade preservadas; fala/sincronia não confirmadas individualmente.
Aceitação registrada em `entrega-claude/APROVACAO-C10-RECUPERADA-2026-10-06.md`; Terminal deve concluir a revisão
no estúdio como registro do agente da decisão humana. Codex não gravou decisão nativa nem mudou montagem.
C06 provisória; C11/C01/C12 sem envio; 92 créditos conservadores. Próximo: registro da C10 e proposta da C11,
sem geração ou novo gasto autorizado nesta aceitação. Não houve código, migração, Flow ou push neste registro.

### PILOTO — C10 recuperada sem reenvio pela procura nativa; a revisar (06/10/2026, depois da integração F2-09)

Registro: `entrega-claude/frentes/claude-terminal/refacao-c10-2026-10-06/REGISTRO-REFACAO-C10.md` (etapa 2).

- Extensão **`.26`** no batimento (Edge recarregado por Coletex). Ação **“Procurar o resultado deste envio”** na fila
  `ed40a7ff`, tentativa `a5bba178`: mesma tentativa, **sem novo Enter nem gasto novo**; 7 blocos já conhecidos e
  `28116cdf` ficaram de fora; **1 candidato único** conferiu (texto, dois anexos, contrato).
- **Resultado `260aa50e`**, sha `8f7e00a9…` (≠ `ee25373e…`), **a revisar, sem decisão**, fora da montagem. `2fa502d4` e a
  rejeição de `28116cdf` preservadas.
- Comparação com o quadro A: identidades e figurinos **ok** (Romã com rosto desenhado; Melancia de lenço e membros
  verdes); bolo liso com o vão ok, pratinho com a fatia ausente; salão com cortinas e mesa menor; **mãos: mãe e filha
  de mãos dadas como orientado, mas Framboesa também segura a mão da Romã** (fora do roteiro). Fala: só indícios (ASR
  com o texto); escuta de Coletex pendente.
- Teste dos dois anexos: um par de amostras; **sem conclusão causal**. Gasto conservador **92**; C06 provisória;
  C11/C01/C12 paradas.

### F2-09/FQ1 integrada à main sem migração: `6642e6a`, conferência estrita OK, ramo encerrado (06/10/2026)

Aceite: `entrega-claude/REVISAO-CLAUDEOMP-F2-09-FECHAMENTO-2fbc5e7-2026-10-06.md` (ponta `2fbc5e7`, código `bf8f2c5`).
Evidências e passos: `pesquisa/integracao-f209-2026-10-06/REGISTRO.md`.

- Retrato pela API e backup `backup-principal-v34-20261006-1509` (426 aprovações, 2.100 de histórico, 1.074 arquivos);
  tags `antes-f209` e `archive/f209-fila-identidade-aceita`; `merge --no-ff` de `2fbc5e7` com `docs/STATUS.md`
  conferido à mão (entradas dos dois lados inteiras).
- **Na main:** backend **979/1 pulado/1 xfail**; frontend `npm run check` **347**; extensão **34/34**.
- Reaberta sem migração; conferência estrita **12/12** antes de qualquer recuperação (banco idêntico, exceto o
  heartbeat; nenhuma ação automática). Worktree removido e ramo apagado. Sem push.
- **Extensão `.26`:** está na pasta do repositório, carregada sem empacotar no **Edge**; falta recarregar (clique de
  Coletex). A procura da C10 é a próxima etapa, separada.

### FILA DO FLOW — identidade do resultado e procura sem reenvio (F2-09 + FQ1), no ramo; aguarda aceite (06/10/2026)

Ramo `claude/fila-identidade-resultados` (worktree `worktrees/fila-identidade-resultados`), base `fd8f8dc`. Código
final em `bf8f2c5` (inclui o FQ1); os commits seguintes são só documentação. **Não integrado; aceite técnico do Codex
pendente.** Relatório: `entrega-claude/frentes/claude-omp/resultados/F2-09/RELATORIO.md`.

- **Causa do incidente da C10:**
  - o mesmo bloco aparece como `/video/<id>` na linha de base e `/image/<id>` depois;
  - a comparação era pelo texto do endereço e o histórico tinha o texto idêntico;
  - o estúdio não excluía o que já tinha sido importado.
- **Correção:**
  - identidade pelo recurso, na extensão `1.5.3-alterlife.26` e no estúdio;
  - bloco da base, ou já importado no mesmo projeto do Flow (recurso, editor, arquivo), não vira resultado;
  - arquivo com SHA repetido não entra como novo;
  - ação **"Procurar o resultado deste envio"**: a mesma tentativa só procura, sem envio nem gasto, e o candidato
    antigo fica no histórico;
  - **FQ1:** um download que repete bytes antigos sai das pendentes, com diagnóstico; o candidato tem um download a
    mais e depois fica de fora; uma falha comum de download não é diagnóstico.
- **Testes no ramo** (só fixtures sintéticas):
  - novos: 17 do backend e 8 da extensão;
  - extensão 34/34; recorte de filas e Flow 144; frontend `npm run check` com 347 (em `5c83407`).
  - **Backend completo:**
    - 1ª execução, em `5c83407`: 973, **1 falha** (cancelamento do FFmpeg na exportação, `WinError 32`; fora do diff;
      isolado, passou 3/3 no ramo e 3/3 na base), 1 pulado, 1 xfail;
    - **2ª execução, em `bf8f2c5`: 979, 0 falhas**, 1 pulado, 1 xfail.
  - A causa da falha da 1ª execução continua incerta (provável corrida de tempo no Windows, não provada).
- **Sem migração.** Filas legadas não mudam até alguém usar uma ação. A ação nova só se aplica à tentativa
  `a5bba178`; o replay só leitura mostra 1 de 85 tentativas.
- **C10:** não recuperada. Nada prova que o vídeo novo está no Flow. Gasto conservador **92 créditos**, cobrança efetiva
  não auditada. C11, C01 e C12 paradas; C06 provisória.
- **Próximo:** aceite do Codex. Depois, integração pelo Terminal, atualização da extensão e procura da C10 sem custo,
  por instrução da coordenação.

### PILOTO “O bolo da mãe” — refação da C10 com dois anexos: envio aceito, vídeo novo NÃO importado (defeito da fila) (06/10/2026)

Autorização de Coletex: uma tentativa, até 10 créditos, quadro A + Framboesa; C11 parada; C06 provisória.
Registro: `entrega-claude/frentes/claude-terminal/refacao-c10-2026-10-06/REGISTRO-REFACAO-C10.md`.

- C10 rev. 7: só as imagens do vídeo mudaram (texto do pacote `8ed9a9` idêntico byte a byte ao anterior). Leitura do
  Flow: **10 créditos**; 1 envio aceito → **piloto 92** (gasto provável).
- **Defeito:** a fila importou de novo o arquivo da tentativa anterior (`28116cdf` = `2fa502d4`, sha `ee25373e…`): a
  linha de base guarda `…/video/<id>` e o resultado vem como `…/image/<id>`; com texto idêntico, o histórico “confere”.
  `28116cdf` rejeitado com o motivo; `2fa502d4` intacta, sem decisão, fora da montagem.
- O vídeo novo está só no Flow; sem reenvio. **Teste sem resultado; nada concluído sobre a quantidade de imagens.**
- **Decisão de Coletex (06/10):** o Codex confirmou o defeito e passou a correção (identificação dos resultados e
  recuperação sem reenvio) ao ClaudeOMP. **Em espera** até a revisão e a integração desse recorte; depois, recuperar o
  vídeo do envio já aceito sem novo Enter nem créditos. Sem nova tentativa da C10 e sem C11/C01/C12; C06 provisória.
  **92 créditos = contabilização conservadora** (cobrança efetiva não auditada). Teste dos dois anexos inconclusivo.

### PILOTO “O bolo da mãe” — lote 3: C06 em uso provisório; C10 com divergência importante; C11 não enviada (06/10/2026)

Autorização de Coletex: C06, C10, C11, até 30 créditos, uma tentativa por cena, parar em divergência importante.
Registro: `entrega-claude/frentes/claude-terminal/lote3-preparo-2026-10-06/REGISTRO-LOTE3.md`.

- Quadros A x2 (0 créditos): aprovados C06 `b28d8451`, C10 `e5240722`, C11 `c0e07b0d`. Continuidade e contato físico
  (colher, mãos, abraço depois da fala) escritos contra cada quadro A e **conferidos no texto do pacote** `1846bf`.
- **C06** `88655e8f` (10): colherada antes da fala, sem corte, bolo e salão como na C07 → **uso provisório**.
- **C10** `2fa502d4` (10): Romã com rosto humano, Melancia com pele humana e roupa fora da ficha → **sem decisão**;
  mãos dadas e salão certos.
- **C11 não enviada.** Gasto do lote 20; **piloto 82**. Prévia “blocos 05–07” (16 s).
- Achado: os três vídeos com quadro A + 3 imagens derivaram (C08 ×2, C10); padrão, não prova.

**Próximo:** decisão de Coletex sobre a C10 e a C11. Sem refação nem envio automático; C01/C12 fora.

### PILOTO “O bolo da mãe” — C08 aprovada; próximo lote preparado, aguarda decisão de Coletex (06/10/2026)

- **C08** (refação `f2257fc1`): revisão **concluída** com a aprovação geral de Coletex (“Gostei da C08 nova…”),
  registrada pelo agente; fala e sincronia com ressalva; ressalva de continuidade do salão preservada. Sem refação.
- **Aprovadas:** C02, C03, C04, C05, C07, C08, C09. **Gasto: 62 créditos.**
- **Preparo sem Flow** das 5 restantes (C01, C06, C10, C11, C12; todas 6 s, 10 créditos cada pela tabela): F2-07 sem
  divergência; roteiros aprovados pelo agente com “Quadro inicial” (rostos visíveis, bolo liso com o vão) e imagens do
  vídeo escolhidas. Proposta: lote 3 = C06, C10, C11 (30 → 92); lote 4 = C01, C12 (20 → 112).
  `entrega-claude/frentes/claude-terminal/lote3-preparo-2026-10-06/PROPOSTA-LOTE3.md`.
- **Próximo:** decisão de Coletex sobre as cenas e o custo antes de qualquer envio (inclusive dos quadros).

### PILOTO “O bolo da mãe” — C05/C09 concluídas; refação da C08 (1 tentativa, 7 créditos) em uso provisório; aguarda avaliação (06/10/2026)

**Origem:** `entrega-claude/RETOMADA-CLAUDE-TERMINAL-REFACAO-C08-2026-10-06.md` e a autorização de Coletex (“uma
tentativa de refação da C08, até 7 créditos”). Registro e avaliação:
`entrega-claude/frentes/claude-terminal/refacao-c08-2026-10-06/REGISTRO-REFACAO-C08.md`.

- **C05 e C09:** revisão **concluída** com a aprovação geral de Coletex, registrada pelo agente (C09: fala e sincronia
  com ressalva; C05 sem critérios de fala, como o estúdio define).
- **C08 rev. 8:** só a Continuidade mudou (salão, roupas e objetos do quadro A, conferidos contra a imagem aprovada).
  Pacote Elementos `7a8598`, mesmas 4 imagens; custo lido **7**; **1 envio**, que ficou incerto (2 blocos estranhos na
  grade) e foi resolvido pela procura sem reenvio. Resultado `f2257fc1` em **uso provisório**; o anterior `ebdedf8d`
  ficou como histórico (rejeitado com o motivo; arquivo e hash intactos). **Piloto: 62 créditos.**
- **Resultado:** figurinos e bolo com o vão agora como no quadro A; **o salão continua diferente** (janelas em arco,
  arandelas, mesa pequena) — falha registrada, sem nova refação. Voz em duas rajadas de novo (ASR “Melancia?”); só a
  escuta decide.
- Prévia “blocos 07–09” (14 s) sem conflitos.

**Próximo:** avaliação de Coletex da C08. Nenhuma outra refação nem cena nova (C10, C11, C01, C06, C12) sem decisão dele.

### PILOTO “O bolo da mãe” — lote 1 aprovado por Coletex; lote 2 (C09, C05, C08) gerado no Flow real; aguarda avaliação (06/10/2026)

**Origem:** `entrega-claude/RETOMADA-CLAUDE-TERMINAL-INTEGRAR-CORRECOES-E-LOTE2-2026-10-06.md` e a mensagem de
Coletex (“Aprovei o lote C02–C04. Na C04, “Fui eu” está correto e acompanha claramente a boca.”). Registro:
`entrega-claude/frentes/claude-terminal/lote2-2026-10-06/` (`REGISTRO-EXECUCAO-LOTE2.md`, `AVALIACAO-LOTE2.md`).
Feito depois da integração F2-08 abaixo, na main `2924e83`.

**Estados reais:**
- **C02–C04:** revisão **concluída** com a avaliação de Coletex registrada pelo agente (C04: fala e sincronia ok;
  C02/C03: fala e sincronia com ressalva — aprovação geral, não respondidas individualmente).
- **C05:** só o **Evitar** trocado pela redação R6 (revisão explícita, rev. 5); demais campos iguais (conferido).
- **Quadros A** (12 imagens, **0 créditos**, 3 rodadas): aprovados C05 `b0756af6`, C09 `0b69e570` (2ª redação, bolo
  liso) e C08 `49d32c8a` (3ª redação, câmera junto à porta para Romã ficar de frente).
- **Vídeos** (pacote `b4e273`, Elementos, Omni 1.1 Flash, 4 s; anexos por id conferido; custo lido igual à tabela):
  C09 `5a81c358`, C05 `bb82092c`, C08 `ebdedf8d`; **1 tentativa cada; 21 créditos no lote, 55 no piloto.**
  Importados com contrato; **uso provisório**.
- **Prévias** “blocos 02–05” (18 s) e “blocos 07–09” (14 s), sem conflitos.

**Indícios, não conferência:** ASR com o texto da C09 e “Melancia?” na C08 (voz em duas rajadas); C05 sem fala, ambiente
−48 LUFS. **Ressalva forte na C08:** o vídeo não seguiu o quadro A (outro salão; figurinos de Romã e Melancia
diferentes); candidata a refação (+7) só por decisão de Coletex. C05 com a mesa sem os bolos.

**Próximo:** escuta e avaliação de Coletex. Nenhuma refação nem cena nova (C10, C11, C01, C06, C12) sem decisão dele.

### F2-08 (M1/M2) integrada à main sem migração: `2924e83`, conferência estrita OK, ramo encerrado (06/10/2026)

Aceite técnico do Codex: `entrega-claude/REVISAO-CLAUDEOMP-F2-08-2026-10-06.md` (`bf8cc52`). Evidências e passos:
`pesquisa/integracao-f208-2026-10-06/REGISTRO.md`.

- **M1:** renovar o roteiro autoral leva a ficha corrigida à Identidade/Estilo ainda do modelo; campo editado segura
  a dependência até o refresh consciente. **M2/R6:** Evitar autoral sem fala (“ninguém fala… som ambiente leve, sem
  música”); cena antiga intacta não é reescrita.
- 8742/8799 paradas; retrato e backup `backup-principal-v34-20261006-1111`; tags `antes-f208` e
  `archive/f208-correcoes-aceitas`; `merge --no-ff` sobre `f393932` (só documentos depois da base).
- **Backend na main: 962 passados, 1 pulado, 1 xfail.** Frontend, extensão e migrações sem mudança (suíte do
  frontend não reexecutada por isso).
- Reaberta pelo `start.ps1` sem migração (v34, sem backup novo). Conferência estrita 12/12: banco idêntico linha a
  linha (exceto o heartbeat `bridge_links.last_seen_at`), `projects/` com os mesmos hashes, workspaces, caminhos e
  `/prompts`, `/pipeline` e `/timeline` dos 9 projetos iguais; revisores mantidos.
- Worktree `correcoes-prompts-autoral` removido e ramo apagado depois de provar que estava inteiro na main. Sem push.

### PILOTO “O bolo da mãe” — C07 aprovada por Coletex; lote 1 (C02, C03, C04) gerado no Flow real; aguarda avaliação (06/10/2026)

**Origem:** `entrega-claude/RETOMADA-CLAUDE-TERMINAL-LOTE1-2026-10-06.md` e a mensagem de Coletex nesta conversa
(gerar C02–C04 pelo estúdio e pelo Flow, conferir preços, parar ao fim do lote). Registro:
`entrega-claude/frentes/claude-terminal/lote1-2026-10-06/` (`REGISTRO-EXECUCAO-LOTE1.md`, `AVALIACAO-LOTE1.md`).

**Base:** main `f98c05e`, banco v34, sem migração, código ou merge. 8742 subida pelo `start.ps1` (revisor humano
inalterado); 8799 de agente. Trabalho do ClaudeOMP (F2-08, worktree próprio) não incorporado.

**Estados reais:**
- **C07:** revisão **concluída** com a aprovação de Coletex registrada pelo agente (“Ficou bom sim , o lip  sync/
  sincronização ficou top!”): sincronia ok; fala com ressalva (avaliação geral positiva, sem confirmação individual
  de texto e voz).
- **Conferência F2-07:** Identidade compilada de C02–C04 igual às fichas atuais; nenhum refresh necessário.
- **Roteiros de produção** C02 (rev. 5, com “Quadro inicial”), C03 (rev. 4) e C04 (rev. 3) **aprovados** pelo agente;
  falas, duração e elenco sem mudança.
- **Quadros A:** pacote `b3324a`, x2, **0 créditos**; aprovados `42867152`, `65c27e5c`, `09be7c3e` (um rejeitado por
  cena, com motivo).
- **Vídeos** (pacote Elementos `8d1255`, Omni 1.1 Flash, 720p; anexos reaproveitados com o id conferido; custo lido
  no Flow antes de cada envio igual à tabela): C02 `5d0013dc` (6 s, 10), C03 `254e6168` (4 s, 7), C04 `511ae318`
  (4 s, 7). **1 tentativa cada; 24 créditos no lote, 34 no piloto.** Importados com contrato; **uso provisório**.
- **Prévia** “blocos 02–04” (14,0 s) montada pelo estúdio, sem conflitos.

**Indícios, não conferência:** o ASR reconheceu o texto do roteiro em C02 e C03; na C04 transcreveu “Foi eu.” (roteiro: “Fui eu.”; errata — Coletex confirmou depois “Fui eu” correto). Ressalvas para a
escuta: C04 com fala baixa (−27,7 LUFS) e parte de uma personagem na borda; C03 sem apontar com a colher; C02 com
troféu de base marrom.

**Próximo:** escuta e avaliação de Coletex. Nenhuma refação nem lote novo sem decisão dele; C05 espera a R6.

### PILOTO “O bolo da mãe” — projeto real preparado e 1ª prova da C07 gerada no Flow real; aguarda avaliação (05/10/2026)

**Origem:**
- história escolhida por Coletex nesta conversa (rev. 3.1, com rival);
- referências geradas no Flow pelo agente (`entrega-claude/AUTORIZACAO-PILOTO-FLOW-2026-10-05.md`);
- registro: `entrega-claude/frentes/claude-terminal/piloto-execucao-2026-10-05/` (`REGISTRO-EXECUCAO.md`,
  `AVALIACAO-C07.md`).

**Autoria:**
- instância de agente 8799, “Claude Code — agente (delegação de Coletex)”, tipo agente;
- a 8742 ficou intocada;
- sem mudança de código, migração ou push.

**Estados reais:**
- **Projeto:** “O bolo da mãe — piloto 62 s” (`270a0139-03f6-40b8-baea-2130f5dcbf15`), **criado**.
- **Biblioteca:** 4 personagens e 2 cenários, **aprovados** pelo agente.
- **Roteiro autoral:** 12 cenas, 62 s, **aprovado**; na rev. 2, mesmo texto e fontes renovadas.
- **Referências:** 6, **geradas** no Flow real pela fila e **aprovadas** pelo agente.
  - 16 imagens no total, contando a correção da Romã (ficha rev. 2: a 1ª geração saiu com rosto humano realista).
  - **0 créditos**, custo lido no Flow.
- **C07:**
  - roteiro de produção **aprovado** (rev. 5), com o “Quadro inicial” de rosto visível;
  - quadro A **gerado** (x2) e **aprovado** (`576e9e36`);
  - pacote de vídeo **Elementos** `667781`, **enviado** e **gerado** em 1 tentativa (Omni 1.1 Flash, 6 s, 720p,
    **10 créditos**, custo lido no Flow igual à tabela);
  - **importado** com contrato (720×1280, 6,02 s, com áudio);
  - em **uso provisório** (fala e sincronia não conferidas por escuta);
  - prévia do trecho **montada** pelo estúdio.

**Primeira observação no Flow real:**
- Elementos com o quadro A fixado;
- reuso por id dos 3 anexos, com posições conferidas;
- Enter aceito em 0,2 s;
- download e importação sem intervenção.

**Inspeção:** o relatório completo do botão “Inspecionar” exige um clique no painel, e o agente não controla a tela.
Foi usada a leitura sem envio da própria fila (projeto, modo, modelo, duração e custo), que recusa o início se algo
diverge.

**Indícios da C07, não conferência:**
- ASR faster-whisper small: o texto exato, em pt;
- energia: fala de ~0,5 a ~5,1 s;
- sem saturação;
- nos quadros, a boca de Romã se move e Framboesa fica calada.

**Achados para recortes próprios:**
- R6, texto autoral sem diálogo, antes da C05;
- ficha corrigida só chega ao texto de geração com refresh do roteiro de produção.

**Próximo:** escuta e avaliação de Coletex. O lote (C02, C03, C04, C09…) só depois disso. A 8799 foi encerrada ao
fim da rodada.

### FASE 2 — aplicada ao principal (Tarefa 11): main `cd26f7f`, banco v34, conferência estrita OK (05/10/2026)

Aceite técnico do Codex: `entrega-claude/REVISAO-FASE2-F2-I1-531e53d-2026-10-05.md`. Evidências:
`pesquisa/fase2-aplicacao-2026-10-05/`.

- **Antes**, com a 8742 parada e o código da main antiga `c1c304b`:
  - impressão linha a linha, resumo, workspaces, caminhos, diagnóstico, ferramentas, revisor e linhas do tempo pela
    API;
  - ouro dos 7 projetos com vídeo;
  - backup completo `backup-principal-v33-20261005-2122` (banco + 1.002 arquivos), igual à impressão.
- **Git:**
  - etiquetas `antes-fase2` (`c1c304b`) e `archive/fase2-montagem-aceita` (`cd26f7f`);
  - `git merge --ff-only`: main `c1c304b` → `cd26f7f`.
- **Suítes na main:** backend 944 passados, 1 pulado, 1 xfail; frontend 347 testes, build ok; ruff com os mesmos 32
  avisos antigos.
- **Migração:** `start.ps1 -SemNavegador` aplicou `0034_montagem_autoral.sql`, com backup automático
  `data/alterlife/backups/studio-v33-20261006T003551Z.sqlite3`, igual ao antes.
- **Conferência estrita: OK.**
  - Banco: v34. Nenhuma linha antiga alterada; nenhuma tabela antiga com linha a mais ou a menos.
  - Colunas novas vazias: `assembly_outputs.snapshot_sha256` e `generation_results.speech_measure_json`.
  - `timeline_block_decisions` vazia; **nenhum projeto sintético transferido**.
  - 358 aprovações, 1.687 linhas de histórico e 8 projetos, iguais.
  - Workspaces e caminhos iguais.
  - Os 7 projetos com vídeo estão idênticos ao ouro (hash, conflitos, saídas e argumentos da prévia). `/timeline`
    com o mesmo status e o mesmo núcleo; “Rosinha”, projeto vazio, continua 422.
  - Diagnóstico igual, exceto `schema_version` 33→34; ffmpeg, revisor e ferramentas iguais.
  - A 8742 serve o `dist` da main; Esteira 8 de 8.
- **Interface do principal** (só leitura, escritas bloqueadas): Montagem como antes, com a seção nova “MP4 final
  (720p)” pedindo marcar como final; sem erros no console.
- **Achado anterior, fora do escopo:** a 390 px a Produção rola 35 px na horizontal, por causa dos critérios do cartão
  de resultado. Os mesmos 35 px e os mesmos elementos aparecem no código antigo `c1c304b`, servido sobre uma cópia
  do backup na 8796. Não é da Fase 2; fica registrado para correção futura.
- **Encerramento:**
  - servidor da cópia de ensaio (8797) encerrado;
  - worktree `worktrees/fase2-montagem` removido e ramo `claude/fase2-montagem` apagado;
  - o código fica na etiqueta `archive/fase2-montagem-aceita`; a cópia e as evidências ficam em
    `pesquisa/fase2-montagem-2026-10-05/`.
- **Serviços:** 8742 no ar com a main nova (banco v34). Sem push.
- **Não feito nesta rodada:** geração, Flow, publicação e outra fase.

### FASE 2 — correção F2-I1 reapresentada; Tarefa 11 continua parada (05/10/2026)

Revisão do Codex sobre `ac827bd`: `entrega-claude/REVISAO-FASE2-ac827bd-2026-10-05.md`.

- **F2-I1:** arquivo aprovado trocado no disco antes do `prepare` era congelado e saía como atual.
- **Correção `531e53d`:**
  - antes de congelar, cada arquivo é conferido contra o hash do resultado aprovado que o snapshot cita;
  - a fonte original do novo MP4 dos projetos com vídeo é conferida contra o hash da mídia autorizada;
  - divergência: `input_changed` no `prepare`, sem renderizar nem registrar, sem tocar em hashes, aprovações ou
    medições.
- **Testes:**
  - 5 regressões novas, incluindo as reproduções do Codex com Retomar depois de devolver o arquivo;
  - recorte afetado com 150 testes passando;
  - na cópia 8797, 15 conferências passaram;
  - preservação e banco real (v33) iguais.
- **Evidências:** `pesquisa/fase2-montagem-2026-10-05/f2-i1/` e §0 do relatório.

### FASE 2 — Tarefas 0–10 entregues e ensaiadas em cópia; parado para avaliação (05/10/2026)

Ramo `claude/fase2-montagem` (worktree `worktrees/fase2-montagem`, a partir de `c1c304b`), commits `6861f76` …
`7c922cc` + documentação. Relatório: `pesquisa/fase2-montagem-2026-10-05/RELATORIO-ENSAIO-FASE2.md`. Registro do
método: `docs/metodo-execucao-e-skills/projetos/fase2-montagem-autoral.md`.

- **Entregue:**
  - migração 0034;
  - medição do som (MF1);
  - linha do tempo autoral e decisões por bloco (MF4);
  - snapshot e marcação nova (MF3);
  - perfis prévia/final;
  - `render_final` em 5 passos (MF2);
  - prévia e CapCut autorais;
  - MCP `get_assembly` (só leitura);
  - interface.
- **Testes:** backend 940 passados, 1 pulado, 1 xfail (base: 831/1/1); frontend 347, build ok (base: 335).
- **Ensaio** na cópia nova na 8797 (revisor “Claude Code — agente (ensaio técnico)”):
  - 7 clipes sintéticos, com conflitos e decisões como no Contrato 1;
  - emendas novas confirmadas;
  - MP4 final 720p conferido por ffprobe, quadros e níveis;
  - validade testada (retirar aprovação → desatualizado; marcar e exportar de novo);
  - interface por Playwright com capturas.
- **Achados corrigidos no ramo:**
  - (a) o MP4 autoral somava o áudio de clipe “mudo” (`0caa178`);
  - (b) **FFmpeg órfão no Windows:** na interrupção real (`taskkill /F` só no servidor do ensaio), o FFmpeg filho
    continuava escrevendo; agora cada ferramenta entra num Job Object “encerrar ao fechar” (`f93868d`), e a repetição
    do ensaio confirmou que ele morre junto;
  - (c) poluição visual na tabela (`7c922cc`).
- **Preservação:**
  - cópia linha a linha sem mudança nas linhas antigas;
  - linhas novas só dos 2 projetos de ensaio;
  - colunas novas nulas nas antigas;
  - 7 projetos com vídeo idênticos às referências de ouro;
  - banco real igual ao início (v33).
- **Não feito:**
  - Tarefa 11: integração e aplicação com a 0034 ao principal, só depois do aceite;
  - publicação, R-1/R-2, Flow real;
  - HTML de coordenação: a barra de progresso pedida por Coletex é do Codex.

A cópia continua servida na 8797 para conferência (só o processo do ensaio).

### FASE 2 — decisões de Coletex e autorização da execução em cópia (05/10/2026)

Registro do Codex: `entrega-claude/AUTORIZACAO-FASE2-MONTAGEM-2026-10-05.md`. Parecer técnico:
`REVISAO-PLANO-FASE2-ead5fac-2026-10-05.md`. Plano: revisão 2 (`c6a3c40`).

**Escolhas aprovadas**, iguais às recomendações do plano:
- **D-F2-1:** nenhum preenchimento automático de clipe curto. Decisão por cena entre congelar o último quadro e preto;
  o final fica bloqueado até decidir.
- **D-F2-2:** permitido declarar que o som depois de X não é fala, com nota, autoria e validade ligada aos insumos.
- **D-F2-3:** exportação permitida com uso provisório explicitamente identificado, sem declarar a revisão audiovisual
  completa dessas cenas.
- **D-F2-4:** histórico e alcance legado preservados; MP4 novo exige marcação nova e conferência das aprovações
  atuais.
- **D-F2-5:** pessoa ou agente delegado pode marcar e exportar, com autoria registrada; o MCP continua só leitura.

**Autorizado:** Tarefas 0–10, em worktree próprio e cópia nova, com clipes sintéticos locais e ensaio de interrupção no
Windows.

**Não autorizado:**
- aplicar ao principal durante o ensaio (a Tarefa 11 vem depois do aceite);
- R-1/R-2, Flow real, geração paga, publicação e E/F/G/H.

**Observação:** a resposta de Coletex também pediu “uma barra de progresso no html no topo”. O HTML de coordenação é
do Codex e está fora do escopo do Claude Terminal; fica para o Codex.

### FASE 2 — plano, revisão 2 (MF1–MF4), aguardando as decisões e a autorização (05/10/2026)

**Base:** antes `0fa4254`; depois `c6a3c40` (plano) e o commit deste registro. Só documento. Pedido:
`entrega-claude/RETOMADA-CLAUDE-TERMINAL-AJUSTES-PLANO-FASE2-2026-10-05.md` (revisão
`REVISAO-PLANO-FASE2-0fa4254`).

- **MF1:** áudio classificado em ordem fixa:
  - sem trilha → não medido → muda (abaixo de −60 dBFS; inclui o silêncio digital) → contínuo (sem dinâmica) →
    `som_ate` (fim por energia, rotulado como som e não como fala);
  - o legado (`speech_end_us`, `last_sound_us`) não muda;
  - testes com resultado exato.
- **MF2:**
  - pedido velho é recusado sem arquivo (`stale_snapshot`);
  - o `prepare` congela os insumos; uma mudança durante a montagem vai para o histórico com o snapshot efetivamente
    usado;
  - passos `prepare`/`render`/`verify`/`publish`/`register`, cada um com retomada definida; `register` idempotente;
    nenhum render escondido; parcial nunca oferecido.
- **MF3:** marcação antiga × marcação nova × MP4.
  - Toda exportação revalida aprovações, bloqueios, snapshot e modo de áudio, em todo projeto.
  - Marcação antiga nunca libera MP4.
  - O D-F2-4 tem alcance exato.
- **MF4:** decisões por bloco presas a clipe, revisão, hash, revisão audiovisual, duração, medição e conteúdo da cena;
  ficam históricas quando um deles muda. O deslocamento puro (`retimed`) preserva. Limites de X definidos.
- **Pendente:** Coletex escolhe D-F2-1 a D-F2-5 e autoriza (ou não) a execução na cópia. A aplicação com a 0034 é
  etapa separada.

### FASE 2 — plano revisado sobre a `main` consolidada, aguardando autorização (05/10/2026)

**Base:** antes `6a1ac93`; depois `519f645` (plano) e o commit deste registro. Só documento: sem ramo, migração,
serviço, geração ou Flow. Pedido: `entrega-claude/RETOMADA-CLAUDE-TERMINAL-PLANO-FASE2-2026-10-05.md`.

- **Plano:** `docs/planejamento/plano-fase2-montagem-autoral-2026-10-05.md`, que substitui as Tarefas 9–13 do plano
  autoral (preservado, com cabeçalho de estado).
  - 7 contratos: duração × clipe, áudio e limites da energia, validade por snapshot, perfis
    (prévia/CapCut/MP4 720p), tarefas e retomada, interface e agente, ensaio e aplicação.
  - Tarefas 0–11, com testes nomeados.
  - **Migração 0034 necessária:** `assembly_outputs` com `final_mp4` e `snapshot_sha256`; `speech_measure`;
    `timeline_block_decisions`.
- **Achados do código atual registrados no plano:**
  - a linha do tempo exige vídeo original (422 na obra autoral);
  - o hash do final não inclui aprovações;
  - a prévia pode sair de outra linha do tempo que a pedida, sem aviso;
  - uma exportação se repetiria sozinha depois de fechar o estúdio;
  - parcial órfão;
  - `speech_end_us = None` junta ausente, muda, contínua e não medida.
- **Decisões novas para Coletex:** D-F2-1 (preencher clipe curto), D-F2-2 (declarar “não é fala”), D-F2-3 (MP4 com uso
  provisório), D-F2-4 (regra de “atual” dos projetos com vídeo), D-F2-5 (quem marca e exporta).
- **Correção de leitura:** `"fichas_dramaticas": 0` no resumo da integração da instalação limpa contava nomes de
  tabela. São **6 fichas aprovadas** em `character_profiles`. Nota em
  `pesquisa/integracao-instalacao-limpa-2026-10-05/NOTA-CORRECAO-MEDICAO-FICHAS.md`; os originais não foram editados.
- **Ponto de retomada:** Coletex decide D-F2-1 a D-F2-5 e autoriza (ou não) a execução da Fase 2. E/F materiais,
  G/H, R-1/R-2, geração, Flow e publicação seguem separados.

### INSTALAÇÃO LIMPA A–D INTEGRADA À `main` (05/10/2026)

**Aceite:** F2-02, F2-03 e F2-04 pela coordenação (`entrega-claude/REVISAO-CLAUDEOMP-F2-0{2,3,4}-2026-10-05.md`), com
a autorização geral de Coletex para levar o aprovado ao principal. Integração pelo Claude Terminal, no padrão da
Esteira, **sem migração**. Evidências em `pesquisa/integracao-instalacao-limpa-2026-10-05/`.

1. **Antes, com a 8742 parada e pelo código antigo `785ca6a`:**
   - diagnóstico e ferramentas da 8742 gravados enquanto ela estava no ar;
   - impressão de todas as tabelas, contagens (v33, 358 aprovações, 8 projetos, 1687 linhas de histórico) e
     workspaces dos 8 projetos;
   - caminhos efetivos de `load_settings()`, sem segredos;
   - backup do banco e de `projects/` (1002 arquivos), conferido (`backup-principal-v33-20261005-1730/`).
2. **Etiquetas:** `antes-instalacao-limpa` (`785ca6a`) e `archive/instalacao-limpa-aceita` (`7966251`). A `main`
   avançou direto (fast-forward) de `785ca6a` para `7966251`, preservando o merge `2c14614`. O STATUS veio idêntico,
   porque o ramo não o editou.
3. **Checks na `main`:**
   - backend **831 passaram, 1 pulado, 1 xfail** (828 + 3 de `test_config.py`);
   - frontend `npm run check` com **335**, typecheck e build;
   - `ruff check` na árvore inteira: 32 avisos, os mesmos 32 da base `785ca6a`, nenhum novo.
4. **Sem migração no diff.** A 8742 foi reaberta pelo `start.ps1` novo: Python 3.14.4 dentro da faixa 3.11–3.14,
   dependências e interface já em dia. Node 24.14.1 também atende à nova faixa mínima, 22.13.
5. **Conferência estrita OK** (`conferencia.json`):
   - banco com a impressão igual, linha a linha, e as mesmas contagens;
   - workspaces iguais pelo código novo;
   - caminhos efetivos iguais; a pasta de inspeções continua `AlterLife Studio/pesquisa/inspecao-flow`, sem
     intervenção;
   - diagnóstico, ffmpeg, revisor (Coletex, humano) e ferramentas (vTower e TVideo, mesmas pastas) iguais;
   - a 8742 serve o `dist` da `main`; a Esteira dos 8 projetos é igual e responde 200;
   - nada sintético foi transferido;
   - o `alterlife.toml` e o atualizador remoto não foram tocados nem usados.
6. **Encerramento:** o ramo `claude/instalacao-limpa` foi apagado e o worktree saiu do Git. Sobrou só a pasta vazia
   `worktrees/instalacao-limpa`, com 0 arquivos, presa por outro processo (provavelmente um terminal aberto nela). Pode
   ser apagada quando esse terminal fechar. Os resultados do ClaudeOMP seguem em `entrega-claude/frentes/claude-omp/`.

**Limites:** esta integração consolida **A–D**. Ela não certifica a instalação limpa em outra máquina. Continuam
pendentes nos recortes próprios:
- E (área instalável) e F (privacidade);
- G (ensaio) e H (publicação);
- as licenças do TVideo e do vTower;
- o destino da publicação e os convites.

Fase 2, R-1/R-2, geração, Flow e publicação não começaram.

### ESTEIRA AUTORAL INTEGRADA À `main` (05/10/2026)

**Aceite** de Coletex: `entrega-claude/ACEITE-ESTEIRA-AUTORAL-EA3-2026-10-05.md` (Tarefas 1–6 e EA3). Integração pelo
procedimento combinado, **sem migração** (o ramo não trazia migração; o banco segue na v33). Evidências em
`pesquisa/esteira-autoral-2026-10-05/integracao/`.

1. A 8742 foi parada; a 8799 já estava fora do ar.
2. Estado de antes do banco real, só leitura: v33, 358 aprovações, 8 projetos, 1687 linhas de histórico, nenhum
   roteiro autoral. Backup com a API do SQLite e `projects/` (1002 arquivos), conferido igual
   (`backup-principal-v33-20261005-1652/`).
3. Etiquetas `antes-esteira-autoral` (`1588234`) e `archive/esteira-autoral-aceita` (`bafc019`). A `main` avançou
   direto (fast-forward) de `1588234` para `bafc019`.
4. Suítes na `main`: backend **828 passaram, 1 pulado, 1 xfail**; frontend `npm run check` **335 testes**, typecheck e
   build.
5. 8742 reaberta pelo `start.ps1`: sem migração, “Interface já compilada e atualizada”.
6. Conferência estrita **OK** (`conferencia.json`):
   - banco real com a impressão igual à de antes, linha a linha, e as mesmas contagens;
   - nada da cópia de ensaio veio para o principal;
   - a 8742 serve o `index.html` do `dist` da `main`;
   - a Esteira dos 8 projetos responde 200, igual à calculada pelo código da `main`.
7. A 8797 da cópia foi parada; ramo `claude/esteira-autoral` e worktree removidos. A cópia e as evidências ficam em
   `pesquisa/esteira-autoral-2026-10-05/`.

**Pendências mantidas** (não corrigidas):
- 422 de `/timeline` na cena autoral (Fase 2);
- legenda “Envio de Coletex” para imagem enviada pelo agente;
- guarda das remoções na Biblioteca.

**Próximo:** o Codex libera a retomada do ClaudeOMP (instalação limpa) sobre esta base. Fase 2, R-1/R-2, geração,
Flow real e publicação seguem com decisões próprias.

### ESTEIRA AUTORAL — Tarefas 1–6 e EA3 no ramo, ensaiada na cópia (8797) para avaliação (05/10/2026)

**EA3** (parecer `REVISAO-ESTEIRA-AUTORAL-724c3df`): commit `3304f76`.
- **O que mudou:** na obra autoral, a Esteira fala do “roteiro autoral aprovado” na introdução e na contagem, e
  “Criar adaptação” some com o formulário. Nos projetos com vídeo nada muda.
- **Testes rodados:** 2 testes de componente novos (autoral e controle com vídeo); 41 testes de tela, typecheck e
  build. As suítes completas não foram reexecutadas (frontend esperado: 335).
- **Na cópia:** 8 conferências (`07-conferir-ea3.py`); preservação medida de novo depois do projeto da conferência: OK.
- **Limite:** o console da cena autoral **não** fica limpo, porque `/timeline` responde 422 `no_media` (Fase 2).

**Ramo** `claude/esteira-autoral` (worktree `worktrees/esteira-autoral`), commits `7bb5bd0`…`3304f76`. Sem merge, sem
push, sem migração; a 8742 e o banco real não foram tocados. Plano:
`docs/planejamento/plano-esteira-autoral-2026-10-05.md` (D-E1–D-E3 aprovados por Coletex).

- **Testes:** backend 828 passaram, 1 pulado, 1 xfail (807 + 21); frontend `npm run check` com 333 testes (328 + 5),
  typecheck e build ok.
- **Critério 1:** a Esteira dos 8 projetos com vídeo ficou idêntica, código da `main` × código do ramo:
  `"diferentes": []`.
- **Ensaios na cópia nova** (`pesquisa/esteira-autoral-2026-10-05/`, relatório em `RELATORIO-ENSAIO.md`):
  - MCP e instância de agente: 30 conferências, 0 falhas; 7 passos pelo MCP e 17 pela REST, com a tabela de canais;
  - interface: 35 conferências e 25 capturas (1440/390, claro/escuro), sem rolagem lateral;
  - EA1 sem ciclo e renovação legítima, percorridos até “pacote pronto” (quadro A sintético; nada gerado);
  - preservação OK.
- **Achados corrigidos no ramo:**
  - `1ccdd41`: botão do próximo passo passava da tela de 390;
  - `1c34257`: tela da cena autoral travada falava em “leitura aceita”.
- **Limites e pendências separadas** (no relatório):
  - 422 de `/timeline` na cena autoral (Fase 2, sem autorização);
  - “Envio de Coletex” na legenda das imagens enviadas pelo agente (pendência da entrada de referências e do MCP);
  - guarda das remoções na Biblioteca.
  - Os textos da Esteira e o botão “Criar adaptação” foram resolvidos no EA3.
- **Para conferir:** a 8797 segue aberta com o projeto “Conferência de Coletex — Esteira autoral”, parado antes do
  conjunto. Ali o revisor é o agente, então os cliques ficam registrados como do agente.
- **Próximo:** aceite de Coletex → integração pela política. Sem migração, não há aplicação ao banco.

### FASE 1 AUTORAL INTEGRADA À `main` E APLICADA AO PRINCIPAL (05/10/2026)

Autorização de Coletex: aceite técnico da Fase 1 e autorização de integrar e aplicar **juntas**, pelo procedimento
`docs/planejamento/integracao-e-aplicacao-fase1-autoral-2026-10-05.md`. Parecer favorável do Codex:
`entrega-claude/REVISAO-FASE1-AUTORAL-ba5ed71-2026-10-05.md`. Evidências em `pesquisa/autoral-nativo-2026-10-05/aplicacao/`.

1. **Consumidores fechados:** 8742, 8799 e MCP do principal fora do ar. A 8797 servia só a cópia.
2. **Estado antes:**
   - banco v32, SHA-256 `a11f8bd8…5f18f55` (igual ao conferido pelo Codex);
   - 358 aprovações, 8 projetos, 1.687 linhas de histórico;
   - impressão linha a linha e workspaces pelo código antigo (`antes-*.json`).
3. **Backup:**
   - `aplicacao/backup-principal-v32-20261005-1328`, com banco e 1.002 arquivos de `projects/`, conferidos iguais;
   - tags `archive/main-antes-autoral` (`b41944a`) e `archive/autoral-aceito` (`ba5ed71`).
4. **Integração:**
   - fast-forward da `main` de `b41944a` para `ba5ed71`, sem conflito, sem push;
   - suítes na `main`: backend **807 passaram, 1 pulado, 1 xfail**; frontend **328 passaram**, tipos e build OK.
5. **Aplicação:** `start.ps1 -SemNavegador` migrou de 32 para 33, com backup automático
   (`data\alterlife\backups\studio-v32-20261005T164002Z.sqlite3`). O estúdio foi fechado logo em seguida.
6. **Conferência estrita: OK** (`aplicacao/conferencia.json`):
   - versão 33;
   - nenhuma linha antiga alterada; nenhuma tabela antiga com linha a mais ou a menos;
   - `planned_sources` e `authored_scripts` vazias (nenhuma obra autoral criada);
   - 358 aprovações antes e depois;
   - os 8 workspaces iguais aos de antes (só `origin_kind` e as chaves vazias).
7. **Reaberto:** o 8742 voltou com `start.ps1 -SemNavegador`, iniciado nesta sessão, sem nova migração. Se precisar,
   reabra com `scripts\start.ps1`.
8. **Ramo encerrado:** `claude/autoral-nativo` apagado (a tag `archive/autoral-aceito` guarda a ponta) e worktree
   `worktrees/autoral-nativo` removido. Cópias de ensaio, scripts e relatórios preservados em
   `pesquisa/autoral-nativo-2026-10-05/`.

**Sem geração, Flow ou push.** Os ensaios na cópia continuam lá, sem servidor (a 8797 foi fechada).

**Próximo:** recorte da **Esteira autoral**, antes da produção (plano em
`docs/planejamento/plano-esteira-autoral-2026-10-05.md`, aguardando autorização). Fase 2, R-1 e R-2 seguem separadas.
- **Revisão 2 do plano (05/10), pelo parecer `REVISAO-PLANO-ESTEIRA-AUTORAL-2026-10-05`.**
  - EA1: contrato “fonte alterada × aprovação atualizada”, igual no Roteiro e na Esteira.
    - Aprovação atualizada é aviso, e a aprovação da proposta fica permitida.
    - Propor com leitura velha continua recusado.
    - Fichas e sinopse ficam com FD1/FD2.
  - EA2: retirada e nova aprovação, aparência alterada ou retirada, item removido, revisão aprovada seguida de outra.
  - 21 testes de backend e 4 de interface planejados.
  - Só documento; D-E1 a D-E3 aguardam Coletex.
- **Revisão 2 aceita por Coletex, com 2 ajustes de documento (feitos):**
  - descrição de `get_authored_script` no MCP (só fonte alterada em `needs_review`/`changes`; `approval_updates` e
    `approved_*` são aviso), com 1 teste em `test_obra_autoral_mcp.py`;
  - item só em `story.cast`: “Precisa de revisão” com “não citado em nenhuma cena”, e na Esteira todas as cenas seguem
    com aviso.

### FASE 1 AUTORAL — complemento AF2-F corrigido na cópia (05/10/2026)

Parecer: `entrega-claude/REVISAO-FASE1-AUTORAL-7703c6a-2026-10-05.md` (AF1 conferido; VI1 documentado pela tela).

- **AF2-F** (`ee14086`):
  - editar, mover, tirar, dividir ou acrescentar cenas com uma união pendente **cancela o painel**, com aviso;
  - confirmar confere que o par atual é exatamente o apresentado;
  - as cenas ficam intactas até uma confirmação válida.
- **Testes:**
  - 6 de componente (controle sem mudanças, editar, mover, dividir, tirar, cena nova sem chave); sem a correção, os
    5 casos de mudança falham;
  - frontend **328 passaram**, tipos e build OK; backend autoral **74 passaram** (backend sem mudança).
- **Navegador na 8797:** as duas reproduções do Codex cancelam o painel e mantêm as cenas; nenhuma escrita (tudo além
  de GET bloqueado).
- **Principal:** sem integração nem migração; hash do banco real igual (`a11f8bd8…`).
- **Esteira autoral:** continua como o próximo recorte antes da produção.
- **Para retomar:** aceite técnico de Coletex; depois, integração e aplicação na mesma sessão, pelo procedimento.

### FASE 1 AUTORAL — correções do parecer 199d3eb (AF1, AF2, VI1), reapresentada na cópia (05/10/2026)

Parecer: `entrega-claude/REVISAO-FASE1-AUTORAL-199d3eb-2026-10-05.md`. Tudo no ramo `claude/autoral-nativo` e na
cópia da 8797; o principal continua em `b41944a`, com o banco real igual (v32).

- **AF1** (`1d1beac`):
  - validade e motivos da revisão **mostrada**, separados da mais nova, inclusive quando a mostrada está aprovada;
  - fontes gravadas × fontes de agora;
  - **Renovar as fontes (mesmo texto)**: proposta nova, sem aprovar.
- **AF2** (`027907e`):
  - unir conserva o compatível, inclusive a passagem do meio, elenco, objetos e falas;
  - cenário, aparência, atuação, título, Onde e câmera diferentes exigem escolha explícita; as duas cenas ficam até
    confirmar.
- **VI1:** ensaio de ponta a ponta **só pela tela**, inclusive cadastro e decisões da Biblioteca, união com conflitos
  e renovação de fontes: **26/26** na cópia (projeto “ensaio, interface completa”). Decisões como agente, no ensaio
  técnico.
- **Testes:** backend **807 passaram, 1 pulado, 1 xfail**; frontend `npm run check` **322 passaram**, tipos e build OK.
- **Lacuna registrada:** a **Esteira autoral não está implementada**. Recorte e critérios em
  `docs/planejamento/lacuna-esteira-autoral-2026-10-05.md`, a resolver antes da produção.
- **Integração e aplicação coordenadas:** como `start.ps1` migra sozinho, integrar a 0033 na `main` já autoriza a
  migração na próxima abertura. Procedimento numa sessão só, em
  `docs/planejamento/integracao-e-aplicacao-fase1-autoral-2026-10-05.md`.
- **Para retomar:**
  1. Coletex avalia a 8797 (`pesquisa/autoral-nativo-2026-10-05/RELATORIO-ENSAIO-FASE1.md`, seção Reapresentação).
  2. Aceite técnico e, separadamente, autorização da aplicação.
  3. Integração e aplicação na mesma sessão, pelo procedimento.

### FASE 1 AUTORAL IMPLEMENTADA E ENSAIADA EM CÓPIA — aguarda avaliação (05/10/2026, ramo `claude/autoral-nativo`)

Autorização de Coletex: D-P2, D-P2b e D-P3 aprovadas; implementar a Fase 1 numa cópia nova, a partir da `main`
(`b41944a`). Sem Fase 2, geração, chamadas pagas ou Flow. Worktree `worktrees/autoral-nativo`.

- **Entregue (commits `7e6bb39` a `441abdd`):**
  - migração 0033, com as colunas novas no fim das tabelas;
  - roteiro autoral (propor, decidir, ler), com as fontes FD1/FD2 de personagens, cenários e objetos;
  - materialização com `retimed` e revisão de conteúdo (A2), cabeçalho único sem posição (D-P2b), aprovação de cenas e
    falas pela decisão do roteiro (D-P2) e campo editado à mão virando proposta (D-P3);
  - guarda `authored_owned`; REST;
  - MCP: `get_authored_script`, `propose_authored_script`, `list_library_uploads`, `get_reference_image`,
    `propose_story_synopsis`, e Biblioteca sem frames num projeto vazio;
  - interface: Roteiro autoral, Estúdio sem player, convites, selo “proposto pelo agente”.
- **Testes:**
  - backend: **806 passaram, 1 pulado, 1 xfail** (linha de base 733, 1, 1);
  - frontend `npm run check`: **315 passaram**, tipos e build OK;
  - ruff e prettier só nos arquivos tocados.
- **Ensaio na cópia nova** (`pesquisa/autoral-nativo-2026-10-05/`, servida na **8797**):
  - pelo MCP, começando do zero: **38/38 conferências**;
  - pela interface (Playwright, computador e celular, claro e escuro): **28/28**;
  - preservação: nenhuma linha antiga mudou (só o contador `sqlite_sequence`); os 8 workspaces existentes estão
    iguais aos da `main`; **banco real igual ao início (v32)**.
- **Achados corrigidos no caminho:**
  - colunas no fim das tabelas;
  - campos do modelo só nas cenas que mudaram;
  - rascunho mantido depois de recusar a primeira revisão;
  - nome acessível dos seletores de cenário;
  - leiaute no celular.
  - Registro completo em `registro-execucao.md`.
- **Pendências reais:**
  - a **Esteira não acompanha a obra autoral** (só a mensagem foi corrigida);
  - Fase 2;
  - R-1 e R-2.
- **Para retomar:**
  1. Coletex avalia a 8797 (`RELATORIO-ENSAIO-FASE1.md`).
  2. Com o aceite, integrar o ramo à `main` local e encerrar o ramo.
  3. Aplicar a 0033 ao principal depende de autorização separada.

### PLANO AUTORAL REVISÃO 2 — A1, A2 e E1 corrigidos (05/10/2026, só documento, na `main`)

Parecer seguido: `entrega-claude/REVISAO-PLANO-AUTORAL-51f12ac-2026-10-05.md`. Trabalho feito na `main` local, sem
ramo novo, sem push.

- **A1** (ponto 4 do plano): cada caminho mantém a regra aprovada, conferida em `production/flow.py` e
  `prompts/flow_refs.py`.
  - Imagem e quadro A: seleção, essenciais e exclusões atuais, com aviso.
  - Elementos: quadro A obrigatório + só o que foi escolhido para o vídeo. Nada é anexado sozinho. Excesso bloqueia
    (`reference_choice_required`) sem reduzir a escolha, e imagem escolhida indisponível bloqueia a cena.
  - Frames: só os quadros fixados.
  - Na obra autoral, cenário e objetos aparecem como opções. Testes 4.1–4.6.
- **A2** (ponto 2): regra única. `block_content_revision` é gravado por `_dependencies` em todo caminho que grava
  revisão e comparado por igualdade com `content_revision(...)` em `_changes`, `_blockers`, `_view`, `_mark_stale`,
  `_stale` e `_revalidate`.
  - A concorrência continua pela revisão real.
  - D-P2b vale para os **seis** textos enviados (vídeo, imagem, quadros inicial e final, Elementos e tarefa da fila),
    por meio de `generation_heading`. A duração e os tempos relativos de fala ficam.
  - Aceites 13–18: criar e atualizar depois do deslocamento, dois deslocamentos seguidos, conteúdo depois do
    deslocamento, decisões na mesma revisão e snapshots antigos.
- **SQL com `line_key`:** conferido pelo Codex em memória (70 tabelas, 236 cenas e 430 falas preservadas). O plano
  registra isso.
- **D-P2, D-P2b e D-P3:** reescritas com as precisões do parecer. O Codex as recomenda, mas isso não é aprovação de
  Coletex.
- **Plano alinhado à política de integração:** ramo a partir da `main`, integração e encerramento a cada aceite.
- **E1:**
  - contextos separados para A e B;
  - manifesto `docs/metodo-execucao-e-skills/exercicios/E1-manifesto-frames.sha256`, com 105 frames, gerado só por
    leitura;
  - os mesmos lotes nas duas condições, com a tabela de identidades mantida dentro de cada execução;
  - omissões medidas contra uma lista feita antes de ler as saídas;
  - a amostra de 20 frames não prova os 105;
  - a cobertura do relatório guardado é desconhecida.
  - **Não executado.**

**Para retomar:**
1. Coletex decide D-P2, D-P2b e D-P3 e a execução da Fase 1.
2. Se autorizada: ramo `claude/autoral-nativo` a partir da `main`.
3. R-1 e R-2 pendentes.

Nada implementado, migrado ou gerado. Sem API e sem Flow.

### MAIN CONSOLIDADA — 05/10/2026 (Codex; autorização de Coletex)

Coletex autorizou validar e integrar entregas já aprovadas antes de abrir outra branch. Executado fast-forward de
`main` (`c598698` → `51f12ac`), checkout principal na `main`, mesma árvore de código testada. Ramos locais
`claude/ficha-dramatica` e `claude/brave-fermat-zuqffm` encerrados após conferir inclusão. Cópia da ficha preservada
no commit `862975c`, com HEAD fixo; nenhuma pasta ou evidência apagada. Tags locais de recuperação registradas.

Validação: **733 backend, 305 frontend, 26 painel**, com typecheck/build concluídos; backend mantém 1 pulado e 1
falha esperada. FFmpeg dos testes corrigido apenas no PATH da execução (instalação existente com `libx264`). Ruff
0.16.9 aponta **32 pendências preexistentes**; não foi declarado limpo nem alterado código para esse fim.

Sem migração, transferência de dados, geração, Flow ou push. Planos pendentes acompanharam a consolidação com seus
estados explícitos: **Fase 1 autoral não autorizada**, D-P2/D-P2b/D-P3 e R-1/R-2 pendentes. A revisão documental
de Codex pede corrigir A1 (excesso em Elementos bloqueia, sem exclusão automática) e detalhar A2 (gravar/comparar
revisão de conteúdo após deslocamento). SQL atualizado ensaiado só em memória, com preservação das 70 tabelas.

Procedimento, política vigente e limites: `docs/planejamento/consolidacao-main-e-politica-de-integracao-2026-10-05.md`.
**Retomada:** trabalhar a partir da `main`; fechar entregas aceitas com integração local antes de abrir novo ramo.
Concluir os ajustes do plano autoral, ainda sem implementar. Publicação e troca do destino do atualizador são
etapa separada. Não repetir aprovações/transferências já aplicadas ao banco principal.

### PONTO DE RETOMADA — 05/10/2026: quatro pontos detalhados; registro do método iniciado (só documento)

**Situação:**
- **A Fase 1 do caminho autoral nativo continua NÃO autorizada.**
- Nada foi implementado, migrado nem gerado.
- Não houve chamada à API nem ação no Flow, e nenhum projeto foi criado.
- R-1 (leitura `eb442242`) e R-2 (história do piloto) continuam pendentes. “O bolo da mãe” é só exemplo.

**1. Os quatro pontos estão detalhados no plano** (`docs/planejamento/plano-autoral-nativo-2026-10-05.md`, seção
“Detalhamento dos quatro pontos”). Responde às lacunas AN1–AN4 do parecer do Codex, com regras, códigos de recusa e
testes nomeados, depois de reler o código no HEAD `fd68c69`:
- **Ponto 1:** `propose_library_item` num projeto sem mídia.
  - Sem frames: só com descrição (`notes` obrigatório) ou com imagens enviadas por Coletex.
  - Ferramentas novas de leitura: `list_library_uploads` e `get_reference_image`.
  - O item fica em rascunho até a decisão na Biblioteca, sem mecanismo novo.
  - O ensaio MCP começa num projeto **sem mídia, sem cenas e sem Biblioteca**.
- **Ponto 2:** separa conteúdo de posição.
  - A cena que só muda de posição recebe a revisão `retimed`, que não invalida o roteiro de produção. Assim o pacote,
    os vídeos gerados e as fichas continuam em dia.
  - As falas ganham `key` estável. **Isso acrescenta uma coluna nula, `line_key`, à 0033**, e a conferência do Codex
    em memória precisa ser refeita.
  - A linha do tempo e as saídas ficam desatualizadas, o que é correto.
- **Ponto 3:** o roteiro autoral aprovado é a fonte da verdade da história.
  - A edição direta na obra autoral (dividir, unir, falas, vínculos) é recusada com `authored_owned` e levada ao
    Roteiro autoral com um rascunho preenchido.
  - `scene_key` nunca é reaproveitada, e `derived_from` rastreia a divisão e a união.
  - Um campo do roteiro de produção editado à mão vira proposta pendente, sem ser sobrescrito.
- **Ponto 4:** `setting` (0–1) e `props` (0–6) com aparência, gravados em `block_library_links`.
  - As fontes FD1/FD2 de todos os itens são conferidas.
  - O teste do pacote simulado inclui o modo Elementos e o limite de imagens.
- **Fase 2:** `speech_cut` já existe e será reaproveitado. A ressalva é que vem da energia sonora.
- **Decisões propostas para Coletex:** D-P2 (aprovação de cenas e falas pela decisão do roteiro autoral), D-P2b
  (texto de geração sem posição na obra autoral) e D-P3 (fonte da verdade). O plano as usa como padrão.

**2. Registro do método e preparação do Antigravity** (direção de Coletex,
`entrega-claude/PLANO-METODO-SKILLS-E-EXECUTOR-ANTIGRAVITY-2026-10-05.md`). A pasta nova
`docs/metodo-execucao-e-skills/` fica versionada; a `pesquisa/` de fora não tem Git. Ela traz:
- `LEIA-ME.md`: regras (evidência ou “não registrado”, prompt exato, skill realmente invocada, modelo só se
  observado), modelo do registro, estados e caminho da prática à skill;
- **galeria de skills:** etapa futura, sem implementação nem instalação;
- `projetos/`:
  - obra autoral (em andamento);
  - referência drika7020;
  - novela “frutas” (reconstruída de registro, com as lacunas declaradas);
- `procedimentos-candidatos.md`: P-A a P-G. Os primeiros recortes são P-A (leitura de referência com evidências) e
  P-B (preparação autoral, ainda dependente da Fase 1);
- `exercicios/E1-leitura-por-frame-drika7020.md`:
  - diagnóstico da entrega do Antigravity (cobertura não declarada, agrupamento, papel social, intenção e marca
    tratados como vistos);
  - prompt E1 v1 com as colunas VISTO, MUDANÇA, INTERPRETAÇÃO (apoio; certeza) e DÚVIDA;
  - execuções A, B, C e D, critérios de avaliação e o par audiovisual G1 para a investigação com o Gemini.
  - **Não executado.**

**Para retomar:**
1. O Codex confere o plano revisado (inclusive `line_key` na 0033) e a pasta do método.
2. Coletex decide D-P2, D-P2b e D-P3 e a autorização da Fase 1.
3. Quando Coletex quiser, roda o E1 no Antigravity (execuções A e B), e Claude avalia.
4. R-1 e R-2 seguem separadas.

**Estado dos serviços:** nesta sessão, 8742, 8799 e 8797 não responderam ao `/api/health`. Pelo registro anterior, o
principal estava na versão 32, com as fichas dramáticas.

### Ponto de parada anterior — 05/10/2026, madrugada (Coletex encerrou o dia)

**Situação:**
- **A Fase 1 do caminho autoral nativo NÃO está autorizada.**
- Nada foi implementado, migrado nem gerado, e não houve chamada nova à API.
- O Codex conferiu o SQL da migração 0033 numa cópia em memória: os dados existentes foram preservados.

**Para retomar,** detalhar no plano (`docs/planejamento/plano-autoral-nativo-2026-10-05.md`, seção “Ponto de
parada”, hoje “Detalhamento dos quatro pontos”) e nos testes:
1. cadastro dos primeiros personagens pelo MCP num projeto vazio, sem frames;
2. atualização dos tempos ao mudar a duração ou a ordem das cenas, preservando o que não mudou;
3. coerência entre dividir e unir cenas, editar falas e revisar o roteiro autoral;
4. vínculos dos cenários e objetos da Biblioteca com as cenas e os pacotes.

**Adotado no planejamento:** investigar a leitura audiovisual com o Gemini (melhorar os prompts; usos na importação
de vídeos e em projetos criados do zero). Só estudo, sem chamada a API.

**Continuam pendentes:**
- R-2: escolha da história (“O bolo da mãe” é só exemplo);
- R-1: leitura da referência `eb442242`, ainda sem decisão.

**Estado dos serviços:**
- o principal (8742) está no ar na versão 32, com as fichas dramáticas;
- a 8799 está fechada;
- a 8797 serve a cópia da ficha (`pesquisa/ficha-dramatica-2026-10-04`).

### Plano do caminho autoral nativo (duas fases), só documento (05/10/2026)

Plano: `docs/planejamento/plano-autoral-nativo-2026-10-05.md`. “O bolo da mãe” aparece só como exemplo de
planejamento; a história não está escolhida. Nada foi implementado, migrado ou gerado.

**Fase 1 — fundação e entrada (G1, G2, G3, G4, G7):**
- **Migração 0033:** `planned_sources` e `authored_scripts`; cenas e falas reconstruídas com origem **exclusiva**
  (vídeo **ou** planejada), no padrão `_copia` da 0029, preservando ids, revisões e as 8 tabelas que as referenciam.
- **Roteiro autoral:** revisões, autoria e fontes (FD1/FD2). A aprovação materializa cenas, falas, elenco e roteiros
  de produção em rascunho, numa só transação, ligando revisões pela `scene_key`.
- **Guardas nos consumidores:** um teste garante que nenhum caminho abre arquivo da origem planejada.
- **REST, MCP e interface:**
  - MCP: `get_authored_script`, `propose_authored_script`, `propose_story_synopsis` e item da Biblioteca sem frame
    só na obra autoral;
  - interface: “Roteiro autoral” no projeto vazio e Estúdio sem player.
- **Ensaio em cópia pela interface (Playwright) e pelo MCP,** com preservação conferida por impressão de todas as
  tabelas por projeto.

**Fase 2 — montagem e exportação (G5, G6):**
- linha do tempo pela duração planejada, com o áudio dos vídeos gerados como padrão;
- conflitos `speech_cut` e `no_audio`;
- prévia e pacote CapCut;
- **exportação final 720p para todo projeto** (H.264 CRF 18, AAC);
- `get_assembly` (leitura) no MCP;
- **ensaio com clipes sintéticos do FFmpeg,** sem geração nem Flow.

Aceite por fase, riscos e aplicação ao principal com autorização própria estão no plano. Aguarda autorização para
executar.

### Piloto autoral — revisão 2 do documento, conforme o parecer do Codex (05/10/2026)

Parecer: `entrega-claude/REVISAO-PILOTO-AUTORAL-09b3a89-2026-10-05.md`. Só o documento
`docs/planejamento/referencia-drika7020-e-piloto-autoral-2026-10-05.md` mudou.

1. **Projeto vazio:** corrigido. Ele já existe na interface (“Projeto vazio”, `createEmpty`). A lacuna é criar cenas e
   falas planejadas e montar sem vídeo original.
2. **Cena 7:** Pêssego fala só do que presenciou (a mentira e a revelação): “O bolo é da sua mãe? Você mentiu para a
   jurada!” A alternativa de mostrá-la na cena 1 ficou registrada.
3. **Cena 8:** reconhecimento moral sem prêmio: “Esse bolo sai do concurso. Mas a sua verdade, eu respeito.” A bolsa
   fica em aberto para a Parte 2.
4. **Desenho técnico completo:**
   - percurso de ponta a ponta;
   - entrada pela interface (“Roteiro autoral” no projeto vazio) e pelo MCP (`propose_authored_script`,
     `get_authored_script`, item da Biblioteca sem frame, sinopse);
   - **fonte planejada validada:** uma linha falsa em `source_media` foi rejeitada, porque 16 módulos tratam a mídia
     como arquivo. A recomendação é uma origem planejada própria, com cena e fala ligadas a exatamente uma origem e
     os consumidores listados;
   - montagem com o áudio dos vídeos gerados como padrão, conflito de “fala cortada”, e troca de voz como etapa
     própria;
   - exportação final 720p no estúdio.

   **Nova ordem:** fase 1 = G1, G2, G3, G4 e G7; fase 2 = G5 e G6.

A história, a leitura `eb442242` e a implementação seguem aguardando Coletex.

### Referência drika7020: leitura proposta pelo MCP e piloto autoral “O bolo da mãe” (05/10/2026)

Documento: `docs/planejamento/referencia-drika7020-e-piloto-autoral-2026-10-05.md`. Evidências e scripts:
`pesquisa/referencia-drika7020-2026-10-04/`.

**Leitura narrativa proposta pelo MCP no principal:**
- proposta `eb442242`, **pendente** na História;
- 20 cenas, contexto e 47 ligações de fala;
- 66 frames recebidos por `get_frame` na mesma sessão;
- observado, dito, inferido e proposto separados.
- Um aviso do estúdio: na cena 03, um frame de fora do bloco foi citado para a aparência da tia.

**Conferência das falas, sem escuta humana:**
- transcrição do estúdio, uma 2ª passada base e uma 3ª com o modelo small;
- correções prováveis: “Mana”, “uma à outra”, “eu entendo”, “egoísta”, “o mais importante”;
- **nome em aberto: Liz × Alice**;
- locutores inferidos pelos frames;
- não há legenda gravada na imagem.

**Piloto autoral proposto: “O bolo da mãe”.**
- Formato: ~62 s, 10 cenas, 2 cenários, 5 personagens-fruta, nenhuma criança, Parte 1 com gancho.
- Aproveita da referência só a construção: abertura na emoção, cadeia de revelações com close, ironia dramática,
  material e figurino dizendo classe.

**Verificado no código:**
- a montagem exige vídeo original (`no_media`), e a linha do tempo segue os tempos do original;
- cenas e falas exigem mídia de origem (`NOT NULL`);
- não há criação de cenas por roteiro, nem na interface, nem no MCP.

**Caminhos:**
- recomendado: projeto autoral nativo, com as lacunas G1–G7 (G1, G2 e G5 primeiro);
- vídeo-guia: só como ensaio;
- derivar da referência: não recomendado.

Nada aprovado, implementado, gerado ou enviado ao Flow. Decisões R-1 a R-4 com Coletex.

### Estudo D3 — revisão 2 do documento, conforme o parecer do Codex (04/10/2026, noite)

Parecer: `entrega-claude/REVISAO-ESTUDO-PARTES-D3-78f2001-2026-10-04.md`. Só o documento
`docs/planejamento/estudo-partes-d3-2026-10-04.md` mudou.

1. **Cenários pela Biblioteca:** a P1 tem 3 cenários ligados, com 2 transições (Porta 01–03, Sala 04–10, Jardim
   11–12). As 12 descrições de “Onde:” não são 12 cenários. A revisão 1 dizia 11. As demais partes também ganharam a
   contagem pela Biblioteca.
2. **Falas nos cortes 12|13 e 35|36:** os roteiros fazem a voz entrar 2,54 s e 1,71 s antes, sobre a cena anterior.
   - Ficou explícito que isso é **pendência de montagem**. As opções são A (sem corte em J na emenda, +0 s) e B
     (repetir o fim da cena anterior: +2,54 s na P2 e +1,71 s na P5).
   - O registro de partes só anota a emenda.
   - Roteiros preservados; nada é cortado nem deslocado automaticamente.
3. **Contexto “Antes…”:** versões de 36–43 caracteres (~2,9–3,4 s de leitura, a 15 caracteres/s mais 0,5 s,
   referência de legendagem e hipótese no celular).
   - Como cartela: +12,7 s nas P2–P5.
   - Como texto sobre os primeiros planos: +0 s, disputando a atenção com a fala.
   - A duração base continua 259,1 s, com o acréscimo separado.
4. **S5:** o levantamento passa a incluir **Objetos** além da Atuação nas cenas 40 e 41 (“Jabuticaba com luz
   violeta…”, “A jabuticaba com a luz violeta”). Inclui o texto proposto e o que se preserva. Nada foi aplicado.

A amostra deixou de ser usada como duração mínima. As cinco partes continuam a recomendação, e as quatro, a
alternativa. P-1 a P-6 seguem pendentes, sem implementação, correção aplicada ou geração.

### Estudo da divisão da novela em partes (D3) — só documento, para avaliação (04/10/2026, noite)

- **Estudo:** `docs/planejamento/estudo-partes-d3-2026-10-04.md`.
- **Dados e cálculos:** `pesquisa/partes-d3-2026-10-04/dados/`, lidos do principal só por GET:
  - sinopse revisão 2, aprovada e em dia;
  - 41 roteiros (40 aprovados e a cena 08 desatualizada);
  - as seis fichas aprovadas;
  - total de 259,1 s planejados.

**Recomendação: 5 partes.** A proposta anterior, de 4 partes, foi avaliada como hipótese inicial e continua como
alternativa (P4 e P5 juntas, 84,2 s).

| Parte | Cenas | Duração | Termina em |
|---|---|---|---|
| 1 | 01–12 | 81,4 s | “Uma jabuticaba não pode ser.” |
| 2 | 13–19 | 54,8 s | “…quem Luna realmente é.” |
| 3 | 20–28 | 38,6 s | “…se Luna e Alba são filhas desse casal.” |
| 4 | 29–35 | 37,9 s | “Então nada impede que você seja minha rainha.” (satisfação) |
| 5 | 36–41 | 46,4 s | “…toda escolha tem um preço.” (gancho final) |

**O estudo traz:**
- para cada parte: resumo, progressão pelas fichas, começo e contexto necessário, final e ligação, motivo do corte e
  dificuldades;
- as emendas com fala atravessando: a fala fica inteira na parte seguinte;
- a separação entre observação da amostra e hipótese não testada;
- o desenho no Roteiro: etiquetas “Partes” na abertura, divisórias na tabela e na leitura, detalhes em `ws-fold`. A
  Área da Cena não muda.

**Propostas separadas (nada aplicado):**
- S1–S3: textos de montagem (legenda de abertura, nomes, cartela “Antes…”);
- S4: um plano novo de reação de Alba, que exige geração com autorização;
- S5: correção da atuação das cenas 40–41, que descreve a Amora sombria como “jabuticaba” e “rosa”, enquanto a
  identidade aprovada é uma amora-preta.

Decisões P-1 a P-6 com Coletex. Sem implementação, alteração de roteiros ou aprovações, migração, geração ou Flow.

### Ficha dramática aplicada ao estúdio principal (04/10/2026, noite)

Autorizado por Coletex. Executado por Claude seguindo
`docs/planejamento/aplicacao-ficha-dramatica-ao-principal-2026-10-04.md` (revisão AP1). Evidências em
`pesquisa/ficha-dramatica-2026-10-04/aplicacao/`.

1. **Antes de começar:** banco real igual ao início da etapa (versão 31, 1671 linhas). O 8742 foi fechado; a 8799
   já estava fechada.
2. **Backup completo:** `backup-principal-20261004-2254` (banco, `projects/` e impressão).
3. **Merge** de `claude/ficha-dramatica` no principal (`50d5014`, sem push).
   - O STATUS foi conciliado à mão: as entradas da ficha vindas do ramo e a entrada-ponteiro do principal.
   - Nenhuma linha dos dois lados se perdeu (conferido).
4. **Testes no principal:**
   - backend: 733 aprovados, 1 pulado, 1 falha esperada;
   - `npm run check`: 305, com o `frontend/dist` reconstruído.
5. **Migração:** `start.ps1` migrou da versão 31 para a 32, com backup automático
   (`data/alterlife/backups/studio-v31-20261005T020228Z.sqlite3`).
   - **5b:** estúdio fechado e backup v32 antes da transferência em `backup-principal-v32-20261004-2302` (versão 32,
     sem fichas, tabelas protegidas iguais às do backup v31).
6. **Transferência:** a conferência prévia deu OK, sem gravar; depois a gravação concluiu sem erro, e não houve
   aplicação parcial.
7. **Conferência final estrita:** OK (código 0).
   - versão 32, com as 18 tabelas protegidas idênticas, inclusive as aprovações existentes;
   - histórico 1671 → 1683 (+12);
   - seis fichas na revisão 1, aprovadas, com campos, notas por campo e fontes iguais aos da cópia;
   - autoria e procedência registradas.
8. **Reabertura:** 8742 reaberto com `start.ps1` (já na versão 32, sem nova migração). A 8799 continua fechada, como
   estava.
   - **Conferência visual** (Luna e Mãe → Conferir; computador e celular, claro e escuro):
     - campos, notas de interpretação e campos sem informação no lugar;
     - fontes com estado;
     - aprovação registrada pelo agente com a nota de Coletex;
     - sem erros no console.

**Fichas no principal**, todas na revisão 1, aprovadas e em dia:

| Ficha | Revisão aprovada na cópia |
|---|---|
| Luna (jabuticaba) | 2 |
| Alba (lichia) | 2 |
| Rei (jabuticaba) | 2 |
| Pai (caju) | 2 |
| Rainha (lichia), tia do rei | 2 |
| Mãe (goiaba) | 3 |

As revisões são registradas por “Claude Code — agente” (tipo agent), com a nota “Aprovada por Coletex na conversa de
04/10/2026”.

Sem geração, Flow, publicação ou push. D3 (partes), laboratório e Shorts continuam no plano.

### Ficha dramática — AP1 corrigido na preparação da aplicação (04/10/2026, noite)

Parecer: `entrega-claude/REVISAO-APLICACAO-FICHA-ea9c348-2026-10-04.md`. O Codex confirmou:
- as seis aprovações (cinco na revisão 2, Mãe na 3), que **continuam válidas**;
- o resultado salvo do ensaio.

AP1: a conferência final passava num banco v32 com zero fichas.

**Correção** (scripts em `pesquisa/ficha-dramatica-2026-10-04/aplicacao/`):
- **`03-conferir-depois.py`** agora falha (código 1) se faltar qualquer critério:
  - versão 32;
  - as 18 tabelas protegidas idênticas;
  - histórico exatamente +12 (seis propostas e seis decisões);
  - exatamente os seis personagens, só na revisão 1, aprovada, e nenhuma outra ficha;
  - campos, notas por campo e fontes (com estado e decisão) iguais aos aprovados na cópia;
  - autoria, decisão e procedência.

  Ele identifica as fichas pelo id do personagem, porque os nomes se repetem em outros projetos.
- **`02-transferir-fichas.py`** distingue a recusa inicial (“NADA GRAVADO”) da falha depois de começar a gravar
  (“APLICAÇÃO PARCIAL”, com a lista do que foi gravado e a instrução de não repetir).
- **Procedimento:**
  - backup v32 logo antes da transferência (passo 5b), como ponto de recuperação;
  - estúdio fechado durante a transferência;
  - STATUS conciliado à mão no merge, preservando os registros dos dois lados.

**Testes** (`aplicacao/test_conferir_depois.py`, 15, só com dados descartáveis):
- aplicação completa e de ponta a ponta (02 + 03), com a repetição recusada;
- v32 sem fichas (a reprodução do Codex), ficha faltando, aplicação parcial, decisão pendente;
- revisão a mais, ficha inesperada;
- campo, campo sem informação preenchido, nota de interpretação perdida, fonte pendente com estado mudado;
- procedência, tabela protegida e versão.

**Verificação:**
- o 03 dá OK no ensaio completo e falha na pasta da reprodução do Codex (v32 sem fichas);
- o banco do ensaio continuou idêntico (sha256);
- o banco real continua igual ao início (versão 31, 1671 linhas).

**Próximo passo:** autorização de Coletex para Claude executar a aplicação ao principal. Sem geração, Flow ou push.

### Ficha dramática — seis fichas aprovadas por Coletex na cópia; aplicação ao principal preparada (04/10/2026, noite)

Coletex aprovou a apresentação e o conteúdo das seis fichas como base da novela atual, com um ajuste em
“Contradição” da Mãe.

**Na cópia (8797):**
- **Revisão 3 da Mãe,** pelo MCP:
  - “Contradição” passa a “Defende Luna e questiona a decisão do Pai, mas a criação desigual das irmãs continua.”;
  - nota de campo: “Redação de Coletex nesta conversa (04/10/2026), registrada pelo agente.”;
  - os demais campos e notas são os da revisão 2, que fica no histórico.
- **Conferência antes de aprovar,** nas seis fichas:
  - a revisão esperada é a mais nova e está proposta;
  - nenhuma fonte mudou (revisão, estado ou decisão);
  - campos iguais aos aprovados;
  - notas de interpretação presentes (Luna “O que quer”, Alba “Contradição”);
  - campos sem informação vazios (Luna medo/segredo; Rei medo/segredo e contradição; Rainha contradição).
- **Fontes que já estavam pendentes na leitura,** identificadas:
  - roteiro da cena 08, desatualizado (Luna, Alba, Pai, Mãe);
  - aparência “Depois da transformação”, em rascunho (Luna).
- **Revisões aprovadas,** registradas pelo agente (“Claude Code — agente (ensaio técnico)”, tipo agent), com a nota
  “Aprovada por Coletex nesta conversa (04/10/2026), registrada pelo agente”:

  | Ficha | Revisão aprovada | Histórico |
  |---|---|---|
  | Luna (jabuticaba) | 2 | revisão 1 proposta, substituída |
  | Alba (lichia) | 2 | revisão 1 proposta, substituída |
  | Rei (jabuticaba) | 2 | revisão 1 proposta, substituída |
  | Pai (caju) | 2 | revisão 1 proposta, substituída |
  | Rainha (lichia), tia do rei | 2 | revisão 1 proposta, substituída |
  | Mãe (goiaba) | 3 | revisões 1 e 2 propostas, substituídas |

- **Preservação:**
  - cópia: as 18 tabelas protegidas ficaram idênticas, com 7 linhas de histórico a mais (1 proposta e 6
    aprovações);
  - banco real: igual ao início (versão 31, 1671 linhas).

**Aplicação ao principal: preparada, aguardando autorização.**
- Procedimento: `docs/planejamento/aplicacao-ficha-dramatica-ao-principal-2026-10-04.md`.
- Scripts: `pesquisa/ficha-dramatica-2026-10-04/aplicacao/`:
  - backup e impressão;
  - transferência pelo caminho oficial, que recusa fontes diferentes das aprovadas;
  - conferência depois.
- Ensaio numa cópia nova dos dados reais:
  - migração 31 → 32 com backup;
  - seis fichas transferidas na revisão 1 e aprovadas, com campos, notas e fontes idênticos aos da cópia;
  - as 18 tabelas protegidas idênticas;
  - repetir a transferência foi recusado.

Sem geração, Flow ou publicação.

### Ficha dramática — FD1/FD2 encerradas em simulação (04/10/2026, noite)

O Codex conferiu a correção (`ab5249d`, STATUS `f8686b2`) e confirmou **FD1 e FD2 encerradas em simulação**. Quem
relatou a confirmação foi Coletex; não há documento separado do Codex para esta conferência.

**Situação:**
- As seis fichas da cópia (revisão 2) continuam **sem aprovação**. Coletex está avaliando o conteúdo e a
  apresentação.
- A aplicação ao principal continua pendente e é uma decisão separada.
- Próximo passo: **aguardar a avaliação de Coletex** antes de seguir para outra etapa. D3, laboratório, Shorts,
  geração e publicação continuam no plano, sem execução.

### Ficha dramática — correção FD1/FD2 da revisão do Codex (04/10/2026, noite)

Parecer: `entrega-claude/REVISAO-FICHA-DRAMATICA-545b2c6-2026-10-04.md`. Tudo no ramo `claude/ficha-dramatica` e na
cópia; nenhuma ficha aprovada; nada aplicado ao principal.

**FD1, estado e decisão das fontes:**
- Cada fonte grava a revisão, o **estado lido** e a **decisão** que produziu esse estado. Os estados são: aprovado,
  a revisar, desatualizado, rascunho, e “registrado” no papel da adaptação.
- Retirar ou refazer uma aprovação sem mudar a revisão conta como mudança:
  - recusa a proposta feita com a leitura antiga;
  - bloqueia aprovar (recusar continua possível);
  - marca a ficha aprovada como “precisa de revisão”, e ela continua mostrada.
- Vale para cadastro, aparências e roteiros. O estado dos roteiros é o mesmo do painel, inclusive “desatualizado”.
- Uma fonte que **já** estava pendente na leitura pode ser usada: fica identificada e não conta como mudança.
- A leitura enviada sem o estado é recusada.

**FD2, validade da sinopse:**
- A sinopse aprovada usada grava se estava em dia com os roteiros dela.
- Se um roteiro da sinopse muda, mesmo de uma cena que não é fonte direta do personagem, a ficha percebe na
  proposta, na aprovação e depois dela.
- A fonte histórica não é substituída: a revisão gravada continua dizendo como a sinopse estava na leitura.

**Revisões antigas e conteúdo:**
- Revisões gravadas antes da correção aparecem como “estado não registrado”, sem reescrita.
- As seis fichas da cópia ganharam a **revisão 2**, pelo MCP:
  - mesmo texto da revisão 1;
  - nota corrigida: 40 roteiros aprovados e o da cena 08 desatualizado, que está nas fontes de Luna, Alba, Pai e
    Mãe com esse estado;
  - nota de campo “Interpretação de Claude” em “O que quer” da Luna e em “Contradição” da Alba.
- A revisão 1 fica no histórico, sem decisão, marcada como substituída.
- A aparência “Depois da transformação” da Luna aparece nas fontes como rascunho, identificada.

**Testes:**
- 14 regressões novas em `tests/test_ficha_protecao_fontes.py`, com controles sem mudança;
- as 4 reproduções do Codex, sem alteração, em `tests/test_ficha_reproducoes_codex.py`;
- backend completo: 733 aprovados, 1 pulado e 1 falha esperada já documentada;
- `npm run check`: 305 testes, tipos e build.

**Verificação na cópia e no banco real:**
- Cópia: as 18 tabelas protegidas ficaram idênticas, e entraram 6 revisões e 6 linhas de histórico.
- Banco real: continua igual ao início (versão 31, 1671 linhas).
- Capturas refeitas, sem erros no console.

### Ficha dramática do personagem (D2) — implementada e conferida só na cópia (04/10/2026, noite)

Decisões de Coletex: **D1** aprovado como referência inicial flexível (os outros métodos continuam disponíveis) e
**D2** aprovado (começar pelas fichas). **D3** (partes) fica para depois; laboratório e Shorts seguem previstos sem
bloquear. Plano: `docs/planejamento/plano-ficha-dramatica-2026-10-04.md`.

**Onde está:** ramo `claude/ficha-dramatica`, no worktree `worktrees/ficha-dramatica`. Ele **não** está na árvore do
estúdio real: o `start.ps1` aplica migrações pendentes, e a 0032 não pode chegar ao banco real nesta etapa.

**O que faz:**
- **Ficha** em registro próprio (`character_profiles`, migração 0032) ao lado do item da Biblioteca:
  - campos: função, o que quer, medo ou segredo, contradição, voz, relações e como o visual comunica;
  - de onde vem cada campo (cenas);
  - revisões, autoria, decisão e histórico.
- **Fontes com versão exata:** cadastro, aparências, roteiros das cenas do personagem, papéis da adaptação e
  sinopse aprovada.
  - **Conferidas ao propor:** o pedido traz as versões lidas (`sources_read`); se uma mudou, nada é gravado.
  - **Conferidas de novo ao aprovar:** se uma fonte mudou, aprovar é recusado (recusar continua possível).
  - Uma fonte que muda depois aparece como “precisa de revisão”, e a revisão aprovada continua mostrada.
- **Autoria:** a decisão grava quem decidiu e o tipo (pessoa ou agente). Assim continua possível a autonomia já
  registrada em tarefas delegadas; a delegação em si não foi implementada.
- **MCP:**
  - leitura: `get_character_profiles` e `get_story_synopsis`;
  - proposta: `propose_character_profile`;
  - **sem ferramenta de aprovar** (funcionamento padrão).
- **Interface:** seção “Ficha dramática” no passo Conferir do personagem, com:
  - selo de estado;
  - campos, quem escreveu e quem decidiu;
  - aviso do que mudou;
  - aprovar e recusar;
  - formulário que propõe uma revisão nova;
  - fontes e histórico sob demanda.
  - Cenários e objetos não mostram a seção.
- **Fica igual:** identidade, aparências, imagens, roteiros, aprovações e pacotes. A ficha não entra no texto
  compilado.

**Testes executados:**
- backend completo no código final: 715 aprovados (inclui 12 testes da ficha e 1 do MCP), 1 pulado e 1 falha
  esperada já documentada;
- `npm run check`: 304 testes, tipos e build;
- testes de interface da ficha: 5.
- Ruff e prettier só nos arquivos novos; os avisos que restam já existiam na HEAD.

**Conferência na cópia** (`pesquisa/ficha-dramatica-2026-10-04/`):
- **Cópia e servidor:** cópia nova dos dados reais, servida na 8797; a migração 0032 foi aplicada só nela, com
  backup.
- **Propostas pelo MCP** (protocolo real, apontado para a cópia):
  - fichas de Luna, Alba, Rei, Pai, Mãe e Rainha, a partir dos roteiros, da sinopse revisão 2 e dos papéis;
  - campo sem apoio nas fontes ficou vazio;
  - **nenhuma aprovada**: a decisão é de Coletex.
  - **Ressalva:** a nota das seis propostas diz “41 roteiros aprovados”, mas são 40 aprovados e a cena 08 está
    desatualizada (as versões gravadas estão certas).
- **Preservação:** as 18 tabelas protegidas que existem neste banco ficaram idênticas na cópia (hash); a 19ª da lista, `adaptation_appearances`, não existe aqui (correção: a primeira versão deste registro dizia 19). O banco real continua na versão 31,
  com 1671 linhas de histórico, igual ao início.
- **Capturas:** computador e celular, temas claro e escuro; sem erros no console e sem rolagem lateral.

**Próximo passo:** Coletex avalia as fichas na cópia (8797 → Biblioteca → personagem → Conferir). Aplicar ao
estúdio real é etapa separada, com backup. D3, geração e publicação seguem separadas.

### Ficha dramática (D2) em andamento fora desta árvore (04/10/2026, noite)

A implementação está no ramo `claude/ficha-dramatica`, no worktree `worktrees/ficha-dramatica`, conferida só numa
cópia dos dados (8797). FD1/FD2 (revisão do Codex) foram corrigidas e confirmadas pelo Codex como
encerradas em simulação. As seis fichas foram aprovadas por Coletex na cópia (registro do agente).
A aplicação a esta árvore está preparada (AP1 do Codex corrigido na conferência final) e aguarda
autorização de Coletex: ver o procedimento no ramo. Ela traz a migração 0032; por isso não foi trazida para esta árvore, de onde o `start.ps1`
do estúdio real aplicaria migrações pendentes. Detalhes no STATUS daquele ramo.

### Pesquisa de roteiros — revisão 2 e recorte mínimo de integração (04/10/2026, noite)

Revisão curta conforme o parecer do Codex (`entrega-claude/REVISAO-PESQUISA-ROTEIRO-6f19385-2026-10-04.md`):
- **Finais da amostra:** 7 abertos e 2 fechados (o resumo anterior dizia 6).
- **Métricas:** “segmentos da transcrição automática” e “cobertura dos intervalos do ASR”, sobre a duração do
  arquivo; não são falas nem tempo real de fala.
- **Cena dramática ≠ clipe de geração:** blocos são avaliados pela função, e a falta de virada não provoca corte
  nem junção automática.
- **V5:**
  - passa a ser hipótese inicial, com o viés da avaliação declarado;
  - câmera, bilhete e bolsa foram explicados;
  - um bloco de 14 s aparece dividido em dois clipes, sem fala atravessando o limite.
- **Laboratório:** a lacuna do YouTube Shorts está registrada, e o laboratório cresce sem bloquear a primeira
  história.
- **Novo `04-RECORTE-MINIMO-INTEGRACAO.md`:**
  - ficha dramática ao lado da Biblioteca, sem tocar na identidade, nas aparências e nas aprovações;
  - leitura e proposta pelo MCP, sem ferramenta de aprovar;
  - partes só como organização;
  - montagem e exportação por parte num passo separado.

Só documentos: nada foi implementado, migrado ou gerado. D1–D5 continuam com Coletex.

### Pesquisa de construção de roteiros — estudo entregue em documentos separados (04/10/2026, noite)

A pesquisa segue a direção de Coletex (`entrega-claude/DIRECAO-PESQUISA-ROTEIRO-METODOS-CLAUDE-2026-10-04.md`) e
fica em `pesquisa/roteiro-metodos-2026-10-04/`, fora do produto:

- `01-ESTUDO.md`: fontes, as quatro camadas, 6 métodos e as skills avaliadas pelo conteúdo;
- `02-EXEMPLOS-MESMO-BRIEFING.md`: cinco construções do mesmo briefing, “PATRÃO TESTE”;
- `03-RECOMENDACAO-E-INTEGRACAO.md`: padrão, alternativas, base comum, integração e decisões D1–D5;
- `lab/`: amostra de 9 vídeos do Notion, com transcrição, folhas de quadros e reconstruções.

Nada mudou no produto: roteiros, aprovações, banco e Flow ficaram intocados, e nenhuma mídia foi gerada. As decisões
D1–D5 estão com Coletex.

### Entrega aprovada APLICADA AO PRINCIPAL — 8742 (04/10/2026, noite)

Coletex autorizou diretamente ao Codex: **“Pode aplicar no original”**. Codex ensaiou o procedimento numa cópia nova do banco original, aplicou no banco original e reiniciou somente a instância 8742. A cópia 8797 continua preservada.

- **Banco original:** v29 → v31 (0030/0031). Backup manual consistente em `../entrega-claude/aplicacao-principal-2026-10-04/original-v29-backup.sqlite3` e backup automático em `data/alterlife/backups/studio-v29-20261004T230840Z.sqlite3`. Integridade e referências do SQLite conferidas.
- **Decisões transferidas:** 11 correções aceitas e aprovadas (05, 16, 17, 18, 19, 22, 24, 27, 28, 36, 37), somente os trechos autorizados. Cena 22 mantém a nota de reconstrução contextual. Frase/sinopse mantidas; revisão 2 aprovada com as 41 fontes atuais. Autoria dos registros novos: Codex/agente, com notas da decisão de Coletex e da transferência autorizada. Não foi substituído o banco pelo da cópia.
- **Conferência:** campos e revisões finais das 41 cenas e fontes da sinopse iguais à cópia aprovada. Sem propostas pendentes. Os 1634 registros históricos anteriores ficaram intactos; +37 registros = **1671**. Pacotes, tentativas e resultados anteriores preservados. Migração registrou **83 mídias** do Flow; 4 pacotes antigos em Frames pelas filas e 13 sem modo registrado.
- **Interface:** build passou, servidor principal voltou em http://127.0.0.1:8742. Roteiro/abertura, Área da Cena e identidade Dramatika disponíveis no principal. Configuração normal mantida para Coletex; não foi deixada em modo de registro pelo agente. Roteiro e sinopse observados na interface da 8742. Relatório e captura em `../entrega-claude/aplicacao-principal-2026-10-04/`.
- **Sem nova produção:** nenhum pacote remontado, geração, envio ou inspeção no Flow. Nenhum job ativo após o reinício. Não repetir 09/10/13 no principal para esta transferência: as decisões já estão lá.
- **Git:** branch de entrega `claude/brave-fermat-zuqffm`; main local continua no pacote inicial c598698. Sem integração com main ou push. A aplicação à instalação local não publica os commits.

**Pendências que permanecem:** pacotes das 11 cenas, Flow real, largura de editor/Produção no celular, extensão/favicons definitivos, locutores, desempenho e integração/publicação Git. Pesquisa de roteiro e demais frentes continuam na direção futura. As seções abaixo relatam o encerramento na cópia ANTES desta transferência.


### Etapa visual ENCERRADA — Roteiro, Área da Cena e identidade Dramatika Studio (04/10/2026, noite)

Coletex **aprovou a identidade Dramatika Studio aplicada na cópia** e encerrou a etapa visual. Ela foi validada só na cópia (8797) e não chegou ao estúdio real.

**Aprovado por Coletex nesta etapa:**

- organização da Área da Cena (protótipo Antigravity rev. 4);
- apresentação do Roteiro: abertura com a sinopse da adaptação e o roteiro em sequência;
- sinopse revisão 2 e as 11 correções dos roteiros;
- identidade Dramatika Studio: logo, nome, slogan e cores, nos temas claro, escuro e sistema.

**Pendências preservadas, cada uma para decisão separada:**

1. **Migração do banco real.** A interface nova só chega à 8742 quando o estúdio real for reiniciado com o código novo, e isso também migra o banco: `start.ps1` faz backup e passa da v29 para a v31 (0030 e 0031). Depois disso, gravar de novo lá a sinopse e as correções aprovadas, com os scripts 09, 10 e 13 de `pesquisa/roteiro-cena-antigravity/`, só com autorização.
2. **Inspeção e teste no Flow real:** reuso da mídia pelo id, Elementos e as correções R1/R2/R1-F/R1-G, que hoje estão verificadas só em simulação.
3. **Pacotes do Quadro A desatualizados** nas 11 cenas corrigidas (05, 16, 17, 18, 19, 22, 24, 27, 28, 36 e 37). Montá-los de novo depende de decisão de Coletex; não foram montados.
4. **Largura no celular** das páginas Estúdio (editor, 409 px em 390) e Produção (834 px em 390). O problema já existia e ficou fora desta etapa.
5. **A marca ainda não chegou à extensão:** ela continua como “AlterLife Flow” até a reformulação dela. Os favicons definitivos dependem de avaliação nos tamanhos de uso.
6. **Locutores incertos** nas cenas 03, 06, 07 e 08 (“Locutor não identificado”) e na 27 (“Guardiã das memórias, depois a rainha”): ficam como estão até uma decisão.
7. **Tempo de abertura da Cena (~10 s):** depende do `GET /pipeline` (6,2 s sozinho); otimizar fica para outra etapa.
8. **Commits só locais**, sem push.

### Identidade Dramatika Studio na cópia (04/10/2026, noite)

Coletex aprovou a apresentação do Roteiro na cópia e pediu a identidade **Dramatika Studio**: logo, nome, slogan e
cores, a partir de `entrega-claude/identidade-dramatika-2026-10-04/README.md`. Commit local `4bf6ba1`, sem push. A
organização do Roteiro e a Área da Cena continuam iguais; só as cores mudaram.

**O que mudou na interface:**

- **Cabeçalho:** o símbolo vai num chip carvão, com o nome e o slogan (“Crie a história. Dirija cada detalhe.”) como
  texto real. Leva também uma luz âmbar/vinho discreta.
- **Página Projetos:** marca completa sobre um painel carvão.
- **Título e ícones:** título da aba “… · Dramatika Studio”; favicons e ícone do celular com o símbolo.
- **Paleta:** aplicada pelos tokens compartilhados nos temas escuro e claro (“sistema” resolve para um dos dois),
  inclusive na Área da Cena e no Roteiro. Os estados semânticos ficaram como estavam. Detalhes e contrastes em
  `docs/design/direcao-visual.md`.
- **Nada interno renomeado:** pastas, ids, API e a extensão “AlterLife Flow” ficam como estão.
- **Correção de largura:** `.page` passou a ter coluna `minmax(0, 1fr)`. Com isso, a Esteira não rola mais para o lado
  no celular. Antes chegava a 414 px em 390, também na interface anterior.

**Conferência na cópia (8797):**

- **Capturas** em `pesquisa/roteiro-cena-antigravity/capturas-dramatika/`: Projetos, Roteiro, Cena 07, Esteira e Fila;
  no computador (1440) e no celular (390); nos temas escuro e claro. O console não teve erros.
- **Largura** (`16-largura-celular.py`): nenhuma página rola para o lado no tablet (1024). No celular, todas cabem
  menos duas, e as duas já transbordavam na interface anterior (conferido com ela num servidor temporário):
  - **Estúdio:** 409 px em 390;
  - **Produção:** 834 px em 390.

  Ficam como pendência fora desta etapa.
- **Teclado** (`06-teclado.py`): filtros, “Abrir área”, modo e histórico; o foco fica dentro do diálogo e volta ao
  botão; o filtro continua ao voltar.
- **Testes:** interface 299, typecheck ok.
- **Banco:** a cópia continua na v31 (1671 linhas de histórico) e o banco real na v29 (1634). Nenhum pacote foi
  montado, nada foi feito no Flow e a 8742 não foi reiniciada.

### Abertura do Roteiro e sinopse da adaptação — implementadas na cópia (04/10/2026, noite)

Coletex aprovou a frase de abertura, a sinopse da adaptação e a direção da leitura consolidada
([proposta rev. 2](planejamento/proposta-abertura-e-leitura-do-roteiro-2026-10-04.md)). Commit local `2c3c45f`, sem
push. **A Área da Cena não mudou.**

**O que mudou no produto:**

- **Sinopse da adaptação** (migração `0031_sinopse_da_adaptacao.sql`, tabela `story_synopses`):
  - grava a frase, a sinopse e o mapa trecho → cenas;
  - registra autoria, revisão, estado (proposta, aprovada ou recusada) e quem decidiu, com nota;
  - guarda as **versões exatas dos roteiros usados** (prompt, revisão, estado e sha256 do texto).
- **“Precisa de revisão”:** é calculado na leitura, quando um roteiro usado mudou de revisão, foi retirado ou surgiu
  cena nova com roteiro. Uma revisão antiga não pode ser aprovada com fontes mudadas; registra-se uma revisão nova
  (o mesmo texto é permitido), que volta a pedir decisão. Nada é alterado sozinho.
- **API:**
  - `GET /api/projects/{id}/story-synopsis`;
  - `POST /api/projects/{id}/story-synopsis` para propor;
  - `POST /api/projects/{id}/story-synopsis/decision` para decidir.
- **Abertura do Roteiro, “Do que trata a história”**, antes da tabela:
  - a frase e a sinopse da adaptação, com o estado e a autoria;
  - os números e a ligação para as propostas pendentes em Prompts;
  - os personagens da adaptação;
  - a navegação por sequências, **agrupadas pelo cenário (automático, dito assim)**.

  **Sob demanda:** sinopse, premissa e incertezas da leitura do original (com a procedência), correspondência do
  elenco e glossário, fontes da sinopse (trecho → cenas e versões dos roteiros) e histórico da sinopse.
- **Modos “Tabela das cenas” e “Roteiro em sequência”.** A leitura é compacta (o que acontece e as falas com tempo).
  - **Cena sem fala:** aparece só como “cena sem falas”, sem aviso de lacuna.
  - **Cena 08:** sinalizada como roteiro desatualizado, com o texto atual.
  - **“Ver todos os campos”**, por cena ou geral: identidade, estilo, composição, ação inteira, quadro inicial,
    câmera, falas, continuidade, evitar e duração, como estão.

**Na cópia (8797)**, que foi migrada para a v31 ao reiniciar o servidor dela:

- **Sinopse:** gravada como proposta do agente, com os 41 roteiros como fonte (40 aprovados e a cena 08
  desatualizada), e aprovada. A aprovação foi registrada pelo agente com a nota “Frase de abertura e sinopse aprovadas
  por Coletex na conversa de 04/10/2026 (registrado pelo agente)”. Script:
  `pesquisa/roteiro-cena-antigravity/09-gravar-sinopse.py`.
- **Correções dos roteiros:** viraram **11 propostas pendentes, uma por cena**: 05, 16, 17, 18, 19, 22, 24, 27, 28, 36
  e 37. As cenas 17, 19, 27 e 37 só citam a fala corrigida noutra cena. Cada proposta troca só o trecho e explica o
  motivo; nada foi aplicado nem aprovado.
  - Script: `10-propostas-de-correcao.py`. Arquivos: `propostas-correcao/`.
  - Enquanto estiverem pendentes, a Esteira mostra essas cenas com “proposta pendente: revise na página Prompts”
    (comportamento de sempre).
  - Aceitar uma proposta muda a revisão do roteiro, e a sinopse passa a “precisa de revisão”.
- **Capturas:** `capturas/abertura-*.png` e `capturas/leitura-*.png`. Nem o desktop nem o celular rolam para o lado,
  e o console não teve erros.

**Testes (executados):** backend 699 (`test_sinopse.py` 4: sem roteiros, autoria/versões/decisão, roteiro mudado
sinaliza e bloqueia, conflito de revisão); interface 296 (`roteiro-abertura` 4).

**S1 encerrado em simulação** — o Codex confirmou: 14 testes específicos e o typecheck passaram. **S1 corrigido** (Codex, `entrega-claude/REVISAO-ENTREGA-ABERTURA-03d3a04-2026-10-04.md`, commit `0d7b6ec`). Quando a revisão mais nova é recusada e a abertura mostra a aprovada anterior, a validade agora é conferida pelas fontes da revisão **mostrada**. A API passou a devolver `shown`, `shown_changes` e `shown_needs_review`; os campos `current`, `changes` e `needs_review` continuam sendo da mais nova e seguem protegendo a aprovação. O selo e o aviso dizem qual revisão está na tela (“Mostrando a revisão 1 (aprovada). A revisão 2, mais nova, foi recusada por …”), e “registrar revisão nova” usa o texto dela, sem aprovar nada.

Regressões, todas falhando no código anterior: no backend, `test_sinopse.py` ganhou 3 casos (aprovada anterior desatualizada, aprovada anterior ainda válida e recusa sem aprovada anterior); na interface, `roteiro-abertura.test.tsx` ganhou os mesmos 3. Totais: backend 702, interface 299. A cópia foi reiniciada com o código corrigido; dados, sinopse e as 11 propostas ficaram como estavam (histórico da cópia em 1647 = 1634 + 2 da sinopse + 11 propostas).

**Comparação das 11 propostas de correção** para a avaliação de Coletex: [comparacao-propostas-correcao-roteiros-2026-10-04.md](planejamento/comparacao-propostas-correcao-roteiros-2026-10-04.md). Ela traz cena, trecho atual, texto proposto, motivo e contexto, separa grafia/nomes (A), transcrição que muda o sentido literal (B) e termo da adaptação (C), e mostra os grupos que devem ser decididos juntos (18 com 17 e 19; 28 com 27; 36 com 37). Os locutores incertos não mudam. Nada foi aplicado nem aprovado.

**Correções dos roteiros aplicadas na cópia (04/10/2026).** Coletex aprovou as 11 exatamente como na comparação: na 05, “A lichia será criada como uma princesa.”; na 22, “Existe uma antiga história…”, registrada como reconstrução apoiada no contexto.

- As propostas foram aceitas e as revisões resultantes aprovadas, registradas pelo agente com a nota da decisão de Coletex (script `13-aceitar-e-aprovar-correcoes.py`): 05 rev. 4→5, 37 rev. 4→5 e as outras rev. 5→6.
- Conferido depois: só os trechos aprovados mudaram; tempos, locutores e instruções ficaram iguais; os grupos 17/18/19, 27/28 e 36/37 citam o mesmo texto; os locutores não identificados continuam 9 no projeto; não restou proposta pendente.
- Como previsto, os pacotes do Quadro A dessas 11 cenas ficaram desatualizados, e a Esteira pede para montar de novo (isso não foi feito). A tentativa do Quadro A da 05 continua, marcada como feita sobre o roteiro anterior.
- A sinopse ficou “precisa de revisão” nas 11 cenas. A **revisão 2** foi proposta com o mesmo texto e as fontes atuais, e **aguarda a decisão única de Coletex**; a revisão 1 aprovada continua no histórico.
- Histórico da cópia: 1670 linhas.
- **Sinopse revisão 2 aprovada por Coletex**, registrada pelo agente na cópia com nota: texto mantido e fontes atualizadas; a revisão 1 continua no histórico. Ela está em dia com os roteiros, e o histórico da cópia ficou em 1671 linhas. Por decisão de Coletex, nenhum pacote novo foi montado. A migração do banco real, a inspeção e os testes no Flow continuam como decisões separadas.

**Banco real:** continua na v29, com 1634 linhas de histórico. A 8742 não foi reiniciada; nada foi enviado ao Flow
nem gerado. Quando o banco real for migrado (v30 e v31), a sinopse e as propostas precisam ser gravadas de novo lá
com os scripts 09 e 10, e só com autorização.

### Roteiro e cena no layout do Antigravity rev. 4 — implementado e conferido em simulação (04/10/2026, noite)

Coletex aprovou L1, L2, L3, L5, L6 e L7 e a consulta de L4 com os cuidados do Codex
(`entrega-claude/REVISAO-PLANO-ANTIGRAVITY-9bf103a-2026-10-04.md`). O plano com as decisões está em
[plano-roteiro-e-cena-antigravity-2026-10-04.md](planejamento/plano-roteiro-e-cena-antigravity-2026-10-04.md).
Commits locais, sem push: `dc1a54d` (plano), `c977223` (L4 no backend), `b96a437` (interface) e `5534e75` (ordem
de carga, foco contido, detalhes do membro).

**O que mudou no produto:**

- **Área nova “Roteiro”** no menu do projeto, ao lado de “Cena” (L5). Mostra a tabela de todas as cenas:
  - título de produção, com a leitura do original abaixo e identificada (L1);
  - cenário e elenco da adaptação; sem roteiro de produção, os da leitura, com o rótulo de origem (L2);
  - duração e a situação real da Esteira (L7).

  Os filtros mostram contagens. A 07 aparece ao mesmo tempo em “Vídeo validado” e “Com pendência”. “Última tentativa
  com problema” e “Com ocorrência no Flow (histórico)” são filtros separados (L4). Ao voltar da cena, o filtro e a
  rolagem continuam os mesmos.
- **Área de Trabalho da Cena** (a página “Cena” refeita). De cima para baixo:
  - cabeçalho com a troca de cena e a faixa do modo do próximo pacote de vídeo **desta cena**. Elementos é o padrão,
    Frames é opcional e a escolha fica guardada só na sessão (L3). Pacotes e aprovações anteriores não mudam, e o
    passo da Esteira continua em Elementos;
  - o próximo passo real da Esteira, que não é bloqueado por ocorrências antigas;
  - à esquerda: roteiro e decupagem (blocos só quando o texto já vem nessa forma), a leitura integral do original com
    o JSON, a atuação por personagem e as falas com tempo e avisos;
  - à direita: elenco e referências, mídias e textos.
    - **Elenco e referências:** uma caixa “usar como referência extra” por membro. O limite é o do Omni: A + 3 = 4
      permitido, e a quinta fica bloqueada sem nada ser retirado sozinho. Em Frames as caixas ficam desabilitadas e a
      escolha é preservada.
    - **Mídias:** Quadro A, Quadro B (dispensável em Elementos, obrigatório em Frames) e vídeo. Cada uma mostra a
      decisão de resultado de sempre, “Gerar no Flow”, que abre a Fila, a **última tentativa** no Flow e, à parte, o
      **histórico de ocorrências**. Há também “Montar o pacote de vídeo (modo)” só desta cena; ele não envia nada.
    - **Textos integrais e pacotes:** o roteiro, o pacote de vídeo com o quadro fixado e as mudanças de texto, os
      pacotes dos quadros e a tabela de pacotes da cena.
  - o histórico de versões abre num `<dialog>`, com o foco preso dentro e devolvido ao botão.

  Todas as operações anteriores continuam lá: execução da Esteira com escolhas, vizinhas no mesmo pacote, exigências
  do arquivo, decisões de aparência, importação, revisão de resultado, áudio na montagem e detalhes técnicos. A
  aprovação em conjunto continua em Prompts e na Esteira. Nenhum botão novo envia ao Flow.
- **L4 no backend:** `GET /api/projects/{id}/flow-occurrences`, só leitura, uma chamada por projeto.
  - A cena é identificada pelo item gravado no pacote. As operações são Quadro A, Quadro B e vídeo.
  - `failed` continua sendo “o Flow recusou ou falhou”.
  - `sending` com `enter_incerto` sai como Enter incerto, com o possível gasto; nunca vira “nada enviado”.
  - Erro sem gasto não entra no histórico.
  - R1/R2/R1-F/R1-G não foram tocados.
- **Tema (L6):** tokens `--ws-*` com a paleta do protótipo no escuro e a mesma hierarquia no claro.
- **Ordem de carga:** a Esteira (`GET /pipeline`) carrega primeiro e os pedidos secundários esperam por ela. O motivo
  é medido: em paralelo, os pedidos disputam a CPU do servidor (pipeline 6,2 s sozinha, 10,3 s junto dos outros). O
  card de mídias espera os dados dele para não mostrar “não gerado” antes de saber.
- **Trocar de cena** não recarrega mais o projeto inteiro (a página não é remontada).

**Testes (executados):** backend 695 (1 skipped, 1 xfail; 4 novos em `test_ocorrencias_flow.py`: sem tentativa,
falha antiga seguida de sucesso, quadro mais novo que o vídeo e Enter incerto sem gravar nada); interface 288 (novos:
`roteiro-texto` 4 e `roteiro-e-cena` 11; `tela-da-cena` ajustado à caixa por membro); painel 26.

**Conferido numa cópia nova dos dados** (`pesquisa/roteiro-cena-antigravity/copia-dados`, porta 8797; agente; nada
gravado além da sessão do navegador):

- **Ocorrências:** a 01 tem o Quadro B que falhou no pacote `09e39b` e depois deu certo no `346a07` (histórico, sem
  travar), e o vídeo `48797b` está incerto (última tentativa). A 07 tem o vídeo com erro sem gasto e depois concluído
  (fica fora do histórico).
- **Capturas lado a lado com a rev. 4** em `pesquisa/roteiro-cena-antigravity/lado-a-lado/`: visão geral; cenas 01,
  04 e 07; a 04 em Frames; a 07 em 1024 e 390 px. Há também capturas no tema claro em `capturas/`. Nos três tamanhos
  a página não rola para o lado, e o console não teve erros.
- **Teclado** (`06-teclado.py`, Chromium): Tab alcança os filtros, “Abrir área”, o modo e o histórico; Espaço filtra;
  Enter abre. No diálogo, o foco fica dentro em todos os Tabs, Esc fecha e o foco volta para “Histórico de versões”.
  O filtro continua ao voltar.
- **Tempo de abertura** (`03-medir-abertura.py`, página aberta direto, 15 s entre medidas, mediana de 3; o mesmo
  backend, com a interface antiga e a nova):

  | Página | Antes | Depois |
  |---|---|---|
  | Esteira | 6,5 s | 6,5 s |
  | Cena 01, 04 e 07 | 11,05 / 11,10 / 11,11 s | 10,52 / 10,56 / 10,07 s |
  | Roteiro (nova) | — | 7,5 s |

  A primeira medida (≈ 10–18 s) estava contaminada: a lista de projetos, aberta antes, deixava pedidos rodando no
  servidor. Ela foi refeita com o método corrigido.
- **Banco real:** continua na v29, com 1634 linhas de histórico, antes e depois. O estúdio real na 8742 seguiu no ar
  sem ser reiniciado. A interface nova foi compilada fora de `frontend/dist` (`dist-depois`).

**Revisão do Codex (`entrega-claude/REVISAO-ENTREGA-ROTEIRO-CENA-8e06ed7-2026-10-04.md`), ajuste C1 corrigido:** o cenário da tabela segue a ordem cenário ligado à Biblioteca → “Onde:” do roteiro de produção → leitura do original identificada (antes, o nome da leitura passava na frente do “Onde:” adaptado). Regressão `tests/roteiro-cenario.test.ts` (produção e original divergentes falha no código anterior; controles com cenário ligado e sem produção); interface 292 testes. Nas 41 cenas da cópia todas têm cenário ligado, então a tela da cópia não muda.

**Limites e pendências:**

- **Atuação e falas:** só são divididas quando o texto do prompt já tem essa forma; senão aparecem inteiras. A
  atribuição incerta de locutor fica na leitura integral e não é cruzada com as falas.
- **Seletor de modo:** guarda Frames só na sessão do navegador, por cena. O pacote registra o modo quando é montado.
- **Aceite pendente:** nada disso foi visto no Flow real. A aceitação visual e artística é de Coletex.
- **Continuam separados:** inspeção no Flow, migração do banco real (`start.ps1` migra para a v30 com backup) e teste
  real. A interface nova só chega ao estúdio real quando ele for reiniciado com o código novo, e isso também migra o
  banco.

### Etapa 1 — rodada de correções R1/R2 ENCERRADA em simulação (04/10/2026, noite)

O Codex conferiu os commits até `0af63ef`: `entrega-claude/REVISAO-R1-G-0af63ef-2026-10-04.md`. Coletex encerrou a
rodada.

| Rodada | Situação | Detalhe |
| --- | --- | --- |
| R1 | Implementada, verificada em simulação | Conferência final dos anexos. |
| R2 | Implementada, verificada em simulação | Revalidação do pacote e dos quadros fixados na autorização. |
| R1-F | Implementada, verificada em simulação | Clique de fallback conferido. |
| R1-G | Implementada, verificada em simulação | Incerteza preservada na procura e na retomada. |

- **Não observado no Flow real.** Não foi simulada uma interrupção física do navegador ou do processo no Windows.
- **Banco real:** continua na versão 29, sem migração.
- **Extensão:** `1.5.3-alterlife.25`.
- **Próximo passo:** Coletex avalia a navegação, e o recorte de layout é consolidado com o Codex antes de qualquer
  implementação no produto.
- **Etapas separadas, que dependem de decisão de Coletex:** inspeção no Flow sem envio, migração de uso com backup
  (`scripts\start.ps1`) e teste real. Nada é iniciado por causa deste encerramento.

### Etapa 1 — R1-G: incerteza depois do Enter preservada na procura e na retomada (revisão Codex de `2954e8c`) — IMPLEMENTADO, testado em simulação (04/10/2026, noite)

Fonte: `entrega-claude/REVISAO-R1-F-2954e8c-2026-10-04.md`. Reprodução do Codex:
`pesquisa/etapa1-reuso/revisao-codex/codex-revisao-r1-incerto-procura.test.cjs`, que **agora passa (2 de 2)**. O
Codex confirmou a proteção do clique (`.24`).

**O que é cada coisa:**
- **Implementado:** sim.
- **Verificado em simulação:** sim.
- **Observado no Flow real:** **não**.

Banco real não migrado, nada enviado ao Flow, sem push. Commits locais: `94cbf0a` (extensão e painel, `.25`) e
`82c74d0` (estúdio).

- **A lacuna:**
  - depois do Enter, com os anexos mudados e sem o clique, a procura chamava a checagem “o pedido continua na caixa”;
  - essa checagem olhava só texto, **quantidade** e grade, e transformava o caso em “não aceito / nada enviado”;
  - isso zerava a marca de possível gasto antes de procurar o resultado.
- **A correção:**
  - **No envio:** o painel registra no estúdio o evento novo `enter_uncertain`. A tentativa continua “enviando”, com
    possível gasto, e a etapa fica `enter_incerto`. A procura recebe a marca e **não checa a caixa**: procura o
    resultado sem reenviar.
  - **No estúdio:** depois do Enter incerto, “não aceito / nada enviado” é **recusado**. A retomada (procurar de novo)
    recebe `uncertain_after_enter`. Sem resultado, a tentativa fica **incerta**, com possível gasto.
  - **Na checagem da caixa (`intacto`):** agora confere ids, posições e funções contra os ids aceitos de cada imagem.
    Sem essa conferência, ou com divergência, não conclui “intacto”. A retomada sem a marca também não vira “nada
    enviado” por causa da quantidade.
  - **Preservado:** a proteção do clique da `.24`; com a caixa realmente intacta e a grade igual, “não aceito” como
    antes; com aceite registrado, procura direto.
- **Regressões novas:**
  - `scripts/tests/flow-incerto-procura-painel.test.cjs`, com **10 testes** usando `enviarPacote` e
    `procurarPacote` reais e `intacto` e `divergenciasDosAnexos` reais do `direto.js`, sem substituto da procura:
    - imagem trocada, ordem invertida e Início/Fim trocados, no envio e na retomada sem marca;
    - retomada com marca;
    - 2 controles;
    - a checagem sem conferência.
    - **Contra o código anterior, 8 falham** e os 2 controles passam.
  - `backend/tests/test_envio_final.py`: 2 testes (Enter incerto e retomada; controle sem a marca).
  - O teste antigo do painel que usava a procura falsa saiu; ficou no lugar dele uma nota que aponta o arquivo novo.
  - O teste antigo da checagem no DOM manda a conferência e afirma que, sem ela, a resposta não é “intacto”.
- **Testes executados:**
  - backend inteiro: **691 passaram** (1 pulado, 1 xfail);
  - interface: **273** (30 arquivos), typecheck limpo, incluindo os 5 da proteção do clique;
  - painel (Node): **26**;
  - reprodução do Codex: 2 de 2;
  - Ruff limpo; sintaxe da extensão ok.
- **Para usar:** quando Coletex decidir, `scripts\start.ps1` migra o banco real para a v30 (com backup), e a extensão
  deve ser recarregada na versão `.25`. Inspeção sem envio, migração de uso e teste real autorizado seguem separados.

### Etapa 1 — R1-F: clique de fallback conferido (revisão Codex de `4157cce`) — IMPLEMENTADO, testado em simulação (04/10/2026, noite)

Fonte: `entrega-claude/REVISAO-CORRECOES-R1-R2-4157cce-2026-10-04.md`. Reprodução do Codex em
`pesquisa/etapa1-reuso/revisao-codex/codex-revisao-r1-fallback.test.ts`. O Codex confirmou a R2 em simulação.

**O que é cada coisa:**
- **Implementado:** sim.
- **Verificado em simulação:** sim.
- **Observado no Flow real:** **não**.

Banco real não migrado, nada enviado ao Flow, sem push. Commit local `7e1edab` (extensão `.24`).

- **A lacuna:** depois de um Enter sem sinal de aceite, a extensão podia clicar em “Iniciar geração” comparando só a
  quantidade de anexos. Uma imagem trocada durante a espera passava pelo clique.
- **A correção:**
  - antes do clique de fallback, a extensão relê os anexos (ids, posições e funções) e compara com o pacote;
  - se mudaram depois do Enter, **não clica**;
  - como o Enter já tinha sido tentado, o resultado é **incerto**, não “nada enviado”. O painel não limpa a caixa nem
    registra “não aceito”: procura o resultado sem reenviar, e a tentativa fica incerta se nada aparecer;
  - a igualdade usada para o clique e para concluir “não aceito” passou a comparar também os ids, posições e funções;
  - caixa intacta: o clique de fallback continua; aceite logo depois do Enter: nenhum clique.
- **Regressões novas:**
  - `frontend/tests/extensao-direto.test.ts`: 5 casos (troca de id, inversão, Início/Fim trocados, caixa intacta, aceite
    após o Enter). **Contra o `direto.js` anterior, os 3 de divergência falham** (o clique acontecia); os 2 de controle
    passam nas duas versões.
  - `scripts/tests/flow-envio-final-painel.test.cjs`: 1 caso (incerto: procura, sem “não aceito” e sem limpar).
- **Testes executados:**
  - interface: **273** (30 arquivos), typecheck limpo;
  - painel (Node): **17**;
  - sintaxe da extensão ok.
  - O backend não mudou desde `d057e0c` (689 passaram naquela execução) e não foi rodado de novo.
- **Para usar:** quando Coletex decidir, `scripts\start.ps1` migra o banco real para a v30 (com backup), e a extensão
  deve ser recarregada na versão `.24`. Inspeção sem envio, migração de uso e teste real autorizado seguem separados.

### Etapa 1 — correções R1 e R2 da revisão Codex de `5b4060c` — IMPLEMENTADAS, testadas em simulação (04/10/2026, noite)

Fonte: `entrega-claude/REVISAO-ENTREGA-ETAPA1-5b4060c-2026-10-04.md`. Reproduções do Codex em
`pesquisa/etapa1-reuso/revisao-codex/`.

**O que é cada coisa:**
- **Implementado:** sim.
- **Verificado em simulação:** sim.
- **Observado no Flow real:** **não**.

Banco real não migrado, nada enviado ao Flow, nenhuma mídia gerada, sem push. Commits locais: `c619707` (extensão e
painel, versão `.23`) e `d057e0c` (estúdio, R1 e R2).

- **R1 — os anexos efetivos são relidos até o último momento.**
  - A extensão lê a caixa de novo: id de cada anexo, posição e função (Início/Fim/elemento).
    - **depois de colar o texto:** o preparo devolve essa leitura, não a lista acumulada;
    - **na leitura final do painel**, depois da espera pelas gerações da grade;
    - **dentro do envio, imediatamente antes do Enter.**
  - Ela compara com o pacote e com os ids aceitos de cada imagem (o conferido e os equivalentes conhecidos).
  - Divergência recusa **antes de qualquer entrada que possa enviar** e vira “não aceito, nada enviado”:
    - troca de imagem com a mesma quantidade;
    - inversão da ordem;
    - Início/Fim trocados;
    - id ilegível;
    - anexo a mais ou a menos.
  - Depois da recusa, a caixa é limpa e as mídias já registradas continuam registradas, então a retomada não sobe de
    novo.
  - O “vou enviar” agora **leva a leitura final** e o estúdio a confere outra vez com a mesma conferência completa.
    Sem a leitura, o envio não é autorizado.
- **R2 — o pacote e os quadros fixados são revalidados na autorização final.**
  - No “vou enviar”, o estúdio recarrega o pacote e repete as verificações dele: estado do roteiro, quadros fixados
    contra os aprovados e arquivos.
  - Isso vale também durante a espera pela grade.
  - Quadro rejeitado ou outro aprovado depois do preparo, final trocado em Frames, prompt alterado: o item é bloqueado
    com o motivo, nada é enviado, nada é gasto, e o pacote (quadros fixados e texto) fica como histórico.
  - Sem mudanças, o envio é autorizado.
- **Regressões novas:**
  - `backend/tests/test_envio_final.py`: 10 testes. **Contra o `asset_queue.py` anterior, 9 falham**; só “sem mudanças”
    passa.
  - `frontend/tests/extensao-direto.test.ts`: 7 casos R1.
  - `scripts/tests/flow-envio-final-painel.test.cjs`: 3 casos.
- **Ajuste no simulador:** os anexos simulados passaram a “carregar”, como no Flow. O preparo agora espera até 15 s
  pelo carregamento antes da leitura final, para uma miniatura lenta não virar divergência falsa.
- **Testes executados:**
  - backend inteiro: **689 passaram** (1 pulado, 1 xfail);
  - interface: **268** (30 arquivos), typecheck limpo;
  - painel (Node): **16**;
  - sintaxe da extensão ok; Ruff limpo nos arquivos tocados.
- **Para usar:** quando Coletex decidir, `scripts\start.ps1` migra o banco real para a v30 (com backup) e recompila a
  interface. A extensão deve ser recarregada na versão `.23`. A inspeção sem envio, a migração de uso e um eventual
  teste real autorizado continuam como passos separados.

### Etapa 1 — reuso das imagens no Flow e vídeo em Elementos — IMPLEMENTADA, testada em simulação (04/10/2026, tarde); R1/R2 acima

**O que é cada coisa:**
- **Implementado:** sim.
- **Verificado em simulação:** sim (números abaixo).
- **Observado no Flow real:** **não**.
- **Aceito artisticamente:** não se aplica.

Nada foi gerado, enviado ao Flow, apagado ou publicado (sem push). Plano:
[`planejamento/plano-implementacao-reuso-e-elementos-2026-10-04.md`](planejamento/plano-implementacao-reuso-e-elementos-2026-10-04.md),
com as correções C1–C4 da revisão `1912510` e os cuidados D1–D8.

- **Commits locais, em ordem:**
  - `0ad4efe` migração 0030;
  - `8b74eec`/`4431223` serviço das mídias do Flow;
  - `a67588b` imagens do vídeo por cena;
  - `c733633` pacote de vídeo;
  - `901d0dc` fila com o modo do pacote;
  - `7ce45f4` ponte (C1 e C2);
  - `527fa07` não localizada;
  - `e9e78cc`/`d42b8dd` resultado gerado como mídia (o `e9e78cc` entrou com um teste falhando, corrigido no seguinte);
  - `0565e4b` Esteira;
  - `7773e78` extensão (C3);
  - `65dc8cd` painel e versão `.22`;
  - `3e93101` interface;
  - e o commit desta documentação.
- **Testes executados:**
  - backend inteiro: **679 passaram**, 1 pulado e 1 xfail (os mesmos de antes);
  - interface: **261** (30 arquivos), com typecheck limpo;
  - painel da extensão (Node): **13**;
  - Ruff limpo nos arquivos tocados (os 2 avisos SIM105 de `app.py` são anteriores).
- **Migração numa cópia nova dos dados reais** (`pesquisa/etapa1-reuso/`, servida na 8797 e depois desligada):
  - **Banco real intocado:** continua na versão 29, com histórico de 1.634 antes e depois.
  - **Manifestos e anexos anteriores:** idênticos byte a byte.
  - **`flow_media`:** 83 mídias (50 geradas, 33 enviadas) em 61 grupos; 21 grupos com original e cópia, as cópias
    ligadas à original e uma preferida por grupo.
  - **Quadro final da 01:** `7e18655f` original preferida e `097b141c` cópia.
  - **Sala `1148bcad78`:** 2 enviadas, a mais antiga (`f4f7bf9e`) preferida.
  - **Pacotes de vídeo:** 4 `Frames/fila` e 13 `sem_registro`.
  - Capturas no desktop e em tela menor em `pesquisa/etapa1-reuso/capturas/`: cena 09, cena 01 e Fila com o pacote
    antigo `b0e0a5` bloqueado para fila nova.
- **O que mudou para quem usa:**
  - **Vídeo em Elementos por padrão.**
    - O pacote fixa o quadro A aprovado: resultado, tentativa e decisão. O arquivo do quadro vai no `.zip` e o texto
      leva a abertura aprovada.
    - D7, com registro em `text_changes`: saem só as declarações “a imagem anexada é…” de imagens que não vão.
    - Frames continua opcional e exige A e B fixados.
    - Aprovação posterior deixa o pacote desatualizado; não troca a imagem.
  - **Imagens do vídeo escolhidas por cena,** com a conta contra o confirmado do modelo. O excesso bloqueia e pede
    escolha.
  - **A Esteira monta o pacote do quadro inicial** antes do pacote de vídeo (D3).
  - **Reuso das mídias no Flow.**
    - A fila só aceita o id do anexo que pertence à imagem. Nada sobe quando a mídia é conhecida e não foi localizada.
    - A pausa “não localizada nesta busca” tem motivo e quatro saídas.
    - Antes do envio, o estúdio confere id, função, posição e ordem de cada anexo.
- **Decisões tomadas na execução (dentro do aprovado; para a avaliação):**
  1. **38 testes antigos adaptados**, sem perder o que cada um conferia.
     - Eles montavam pacote de vídeo sem quadro ou com as imagens automáticas do elenco.
     - O quadro passou a vir de importação manual (`tests/quadro_aprovado.py`).
     - As asserções de escolha automática do elenco foram para o pacote de imagem ou de quadro.
     - O teste de fidelidade do texto agora confere, byte a byte, o texto aprovado mais as transformações registradas.
  2. **O caminho “achada pelo nome” saiu da extensão (C2).** Com mídia registrada, decide o id; sem ela, sobe e
     registra.
  3. **Motivo novo `nenhuma_confere`:** candidatas conferidas, menos de 5, nenhuma com o id. “Sem candidata” seria
     inexato.
  4. **O quadro fixado vai no `.zip` do pacote de vídeo.** Sem isso, quem gera à mão não teria o arquivo para anexar.
  5. **O auxiliar de teste da fila simula ids únicos por conteúdo.** O registro passou a recusar o mesmo id com outro
     conteúdo, como no Flow real.
- **Pendências:**
  - **Tarefa 13** (inspeção só de leitura: retirar um anexo, título no editor) não executada, por ser separada. D5 e D6
    seguem: reconstrução da caixa e termo digitado.
  - **Validação no Flow real:** separada, e depende de autorização.
  - **Ao subir o estúdio de novo** (`scripts\start.ps1`): o banco real migra para a versão 30, com backup automático, e
    a interface recompila. A extensão precisa ser recarregada na versão `.22`.
  - A instância 8742 que ficou aberta nesta sessão roda o código anterior.

### Reuso das imagens no Flow e vídeo em Elementos — desenho rev. 2 (04/10/2026, manhã) — implementado na etapa 1 acima

Desenho completo em [`planejamento/reuso-de-midia-e-video-em-elementos-2026-10-04.md`](planejamento/reuso-de-midia-e-video-em-elementos-2026-10-04.md).
**Nada implementado; nenhuma mídia gerada; nenhum crédito gasto.** A novela inteira fica **em pausa por decisão de
Coletex** (“já ficou provado que tem bastante potencial”). Nenhum vídeo será gerado até nova decisão; a aprovação do
desenho **não** autoriza geração de mídia.

- **Rev. 1 (`123dd2d`):** Coletex aprovou a direção (reuso pelo id, Elementos como padrão, abertura proposta), com
  cinco ajustes que a **rev. 2 incorpora**:
  1. **Original e cópias:** tabela `flow_media`, uma linha por mídia do Flow. Mais de uma mídia pode ter o mesmo
     sha256 (`origin`, `copy_of`). A preferida é explícita (gerada > primeira enviada > troca registrada), e as
     equivalentes também são aceitas.
  2. **“Não localizada nesta busca”** com motivo (`limite`, `sem_titulo`, `sem_candidata`, `falha_de_leitura`), sem
     concluir perda. Saídas: “Procurar de novo” (relê o título no editor; aceita termo digitado), “Escolher no Flow”
     (confere o id), “Subir uma cópia nova” (autoria registrada) ou “Cancelar”.
  3. **Referências acima do confirmado do modelo:** bloqueiam a montagem e a fila e pedem quais conservar; nada é
     retirado sozinho (o quadro A conta).
  4. **Antes de qualquer envio,** conferência da lista completa de anexos: id, função e ordem.
  5. **Modo registrado no pacote** (`flow_exports.video_mode`): Elementos nos pacotes novos. Os anteriores recebem o
     modo **das filas que os usaram** (origem `fila`). Sem fila ou com filas divergentes, ficam **sem modo e
     sinalizados** (`sem_registro`, `filas_divergentes`), sem classificação pelo padrão da época e sem mudar texto
     nem referências. Filas anteriores mantêm o modo gravado. *(Corrigido em 04/10: a rev. 2 dizia “marcados Frames”.)*
- **Direção de 04/10 incorporada** (`entrega-claude/DIRECAO-ROTEIRO-LAYOUT-AUTOMACAO-2026-10-04.md`), seção 7 do
  desenho. A sequência é:
  1. reuso/Elementos;
  2. mapa do roteiro e da jornada, com a matriz campo → interface → agente;
  3. visão geral do roteiro e área de trabalho da cena, com protótipo de conteúdo real;
  4. fatia implementada;
  5. políticas e retomada da automação com ou sem agente.

  Simplificar preserva a riqueza dos dados.

- **Decisões de Coletex:**
  - **Reuso “caminho 1”:** vínculo pelo id do Flow, por projeto do Flow e por versão da imagem (sha256). O nome só
    ajuda a buscar; a escolha confere o id. Id conhecido e imagem não encontrada → avisar antes de subir outra cópia.
  - **Vídeo em Elementos como padrão**, com Frames opcional. O quadro B só é exigido em Frames.
  - Em Elementos, o quadro A aprovado é a referência principal (composição, cenário, luz, roupas, identidade), com
    movimento natural pelo roteiro, **sem exigir reprodução exata**.
  - As imagens do elenco que acompanham o quadro A são **escolhidas por cena** (padrão: só o quadro A).
- **Confirmado (banco em leitura e duas inspeções só de leitura no Flow real):**
  - **Causa da duplicação:** a busca pelo **nome do arquivo do estúdio** nunca acha imagem gerada no Flow, que tem
    título próprio.
    - Exemplo: quadro final 01, gerado com id `7e18655f`, entrou no vídeo como cópia nova `097b141c`.
    - 9 imagens geradas e reusadas viraram cópia em 03–04/10.
    - A sala `1148bcad78` subiu duas vezes porque o nome da variante mudou com o mesmo conteúdo.
  - **Onde aparece o id:**
    - **anexo da caixa: tem o id**, e é estável (21 imagens, sempre o mesmo id em até 10 usos);
    - **linhas e prévia do seletor “+”: não têm o id**, só título e um link opaco `flow.google.com/asb/…`, o mesmo da grade
      (`inspecao-20261004-132729-84429e`, `inspecao-20261004-133206-56ae08`);
    - os títulos do Flow vêm cortados e se repetem.
  - **Conclusão:** a identidade só se confirma depois de incluir. O processo é buscar pelo título, incluir, ler o id do
    anexo e trocar de candidata se não bater.
- **Proposto (rev. 2; detalhes e pontos “a conferir” no desenho):**
  - tabela `flow_media` (original e cópias, preferida explícita), com carga inicial dos dados de 03–04/10, nada
    descartado;
  - anexar conferindo o id, com remoção do anexo errado (a inspecionar) ou reconstrução conferida;
  - pausa “não localizada nesta busca”;
  - Elementos padrão nos pacotes novos: quadro A + imagens marcadas na cena, abertura nova no texto do vídeo, quadro
    final opcional na tela da cena.
- **Plano de implementação da etapa 1 escrito (04/10, tarde), NÃO implementado:**
  [`planejamento/plano-implementacao-reuso-e-elementos-2026-10-04.md`](planejamento/plano-implementacao-reuso-e-elementos-2026-10-04.md).
  - 14 tarefas com testes e critérios de aceite, todos em simulação.
  - Incorpora os cuidados de Coletex:
    - a migração usa o modo das filas: 4 pacotes `Frames/fila`, 13 `sem_registro` (ambíguos sinalizados), conferido
      no banco;
    - o pacote fixa a versão exata do quadro A (e do B, em Frames): resultado, tentativa e decisão. Aprovação
      posterior deixa o pacote desatualizado em vez de trocar a imagem;
    - a reconciliação (`entrega-claude/RECONCILIACAO-CONTEXTO-APRENDIZADOS-PESQUISA-2026-10-04.md`) entra na
      sequência: os 20 aprendizados com destino, as regressões 15/16/18 preservadas e as afirmações do manual recusadas
      como regra.
  - Decisões D1–D8 a confirmar na aprovação, entre elas:
    - pacotes anteriores sem versões fixadas não abrem fila nova;
    - a Esteira monta o quadro inicial antes do pacote de vídeo;
    - a escolha manual espera a inclusão na caixa;
    - a reconstrução substitui a retirada de um anexo até haver inspeção.
- **Próximo passo:** Coletex aprova o plano (e as decisões D1–D8); só então começa a implementação. Nenhum envio de mídia.

### Novela inteira — preparada até as 41 cenas; vídeos parados a pedido (04/10/2026, ~01h45) — EM PAUSA

Coletex pediu a novela inteira, depois encerrar com poucos vídeos (“gera 1 pelo menos, quero dormir”). Elenco, orçamento e
áudio original aprovados por ele; o resto foi feito pelo agente com autonomia.

- **Leitura do original:** 41/41 cenas lidas e aceitas (pacotes de análise L-33566d, L-b5d27e, L-eb6d02; scripts em
  `pesquisa/novela-inteira/`).
- **Elenco da adaptação:** Rei jabuticaba, Rainha lichia (tia), Guardiã uva, pais verdadeiros (jabuticaba e lichia),
  Amora sombria, Figura encapuzada; aparências Bebê, Noiva, Terno de festa; 9 cenários novos; 40 papéis decididos;
  glossário com 37 trocas (o áudio original continua dizendo “rosa”, decisão do usuário).
- **Biblioteca:** 31 imagens novas aprovadas (3 refeitas; a Luna noiva com ressalva de proporção).
- **Roteiros:** 38 propostos pela leitura, câmera e estilo preenchidos, dúvidas assumidas, títulos aplicados; 38 cenas
  e 38 roteiros aprovados em conjunto.
- **Quadros iniciais:** 01–05, 09 e 10 gerados; 01–03 e 09 aprovados com o quadro final. A fila dos outros foi parada.
- **Vídeos:** cena 09 gerada e importada sozinha (720×1280, 4,01 s, 7 créditos), aprovada. Cena 01: o Flow RECUSOU o
  vídeo por política de menores (bebês), sem cobrança; o quadro final da 01 também tinha sido recusado e passou com o
  texto reescrito em tom acolhedor. Cenas 02–03 (bebês) não enviadas.
- **Studio corrigido no caminho:** extensão .20 e .21 (grade preguiçosa e blocos de vídeo não travam a fila; o erro diz
  o motivo) e escolha automática de até 6 imagens de apoio (`a20d6ef`).
- **Aprendizados (20):** `docs/planejamento/aprendizados-novela-inteira-2026-10-04.md`. Os de prioridade A ainda
  abertos: exportação final 720p no estúdio, fila concluída que fica pausada, continuidade de cenário, conflito
  áudio × glossário, política de menores e vídeo recusado não reconhecido como falha.
- **Para retomar:** quadros e vídeos das cenas 04–05 e 10–41 (sem bebês primeiro); ~390 créditos estimados.

### Piloto 06–08 completo no Flow real e montado em 720p (04/10/2026, ~00h) — ENTREGUE

**Autonomia dada por Coletex** para completar o piloto, revisar e gerar o vídeo final. As aprovações abaixo são do
agente (instância 8799), com nota e ressalvas; a revisão artística de Coletex continua pendente.

- **Escopo:** cenas 06–08, as únicas com roteiro de produção aprovado entre as 41 do projeto. As outras 38 exigem
  roteiro, imagens e cerca de 15 créditos de vídeo cada; ficam para depois de roteiro, atuação e continuidade.
- **Flow real, extensão .19, sem intervenção:**
  - quadros iniciais 06+08: pacote `c53ca9`, fila `b4a23cb8`, ~2 min;
  - quadros finais 06+08, cada um partindo do inicial aprovado: pacote `cc8800`, fila `c35d05dc`;
  - vídeos 06+08 (Omni 1.1 Flash, Frames, 720p, 10 s): pacote `1bd40d`, fila `e96ef2d8`. A troca Imagem→Vídeo foi
    automática; o rótulo de 15 créditos foi conferido; Início e Fim foram conferidos no histórico. Os vídeos foram
    baixados por “Baixar mídia → 720p Tamanho original” e importados com contrato (720×1280, 10,01 s, com áudio), em
    ~3 min, **sem retorno manual à grade**. Isso valida o caminho completo da .19.
- **Aprovados:**
  - cena 06: quadros `1e2fa912` e `c9ad6e7c`, vídeo `496eb4e8`;
  - cena 07: vídeo `21dcb200`;
  - cena 08: quadros `ef1bacdc` e `4b27b3a1`, vídeo `fdae5c5e`.
  - Ressalvas registradas: fala e sincronia não conferidas (vale o áudio original); braços marrom-pele na 07; olhares
    do quadro final da 08.
- **Áudio:** política “mudo” (vale o original) também no vídeo da 07, que entrou com “preserve” por ter sido importado à
  mão.
- **Montagem 720p (fora do estúdio):** `pesquisa/piloto-06-08/montar.py` lê pela API os vídeos aprovados e os tempos
  das cenas, ajusta cada clipe à duração planejada (corta ou segura o último quadro, sem acelerar) e usa o áudio
  original. Conferência pelo ffprobe: **720×1280, 30,17 s** (esperado 30,21 s), AAC 48 kHz.
- **Entrega:** `C:\Users\Coletex\Desktop\AlterLife Studio\entrega-piloto-06-08\`, com o vídeo final, as cenas (quadros,
  vídeo, textos exatos dos pacotes, imagens de apoio, índice com aprovações), os scripts, o LEIA-ME e o plano visual
  atualizado (`entrega-claude/PLANO-VISUAL-ALTERLIFE.html`; a versão anterior foi guardada).
- **Achado para a próxima etapa:** o cenário muda entre as cenas 06, 07 e 08, porque o “Onde” de cada cena vem da
  leitura do original. Pede uma continuidade de cenário (bíblia de continuidade).
- **Créditos de vídeo do piloto:** 45 (07, 06 e 08, 15 cada).

### Extensão 1.5.3-alterlife.19 — integração das .16–.18 (Codex) e volta sozinha do editor à grade (03/10/2026, 23:20 local)

- **Revisado e integrado (Claude):** as mudanças locais do Codex (.16–.18): busca de vídeo só entre blocos de vídeo,
  editor mantido aberto com candidato único, espera de até 8 s pelos anexos do histórico, download sem sucesso →
  incerto sem reenvio, e volta à grade após resultado recusado. Testes do Codex: `scripts/tests/flow-video-download.test.cjs`.
- **Novo (Claude):** a intervenção manual do ensaio da .18 (voltar do editor à grade) deixa de ser necessária.
  - Na procura, aba parada no editor de uma mídia → a extensão volta à grade sozinha (até 3 vezes por procura).
  - Antes de cada item (`AL_DIR_RESET`), o mesmo: volta à grade antes de esvaziar a caixa.
  - `voltar()`: “voltar” do navegador; se a aba continuar no editor, o botão “Voltar” do cabeçalho do Flow.
- **Executado:** 9 regressões do painel (Node, 1 nova), 14 testes da extensão no DOM simulado (1 novo), interface
  completa e typecheck (ver o commit). **No Flow real: ainda não validado** — o próximo vídeo real é a validação
  (não dá para repetir o download da 07 pela fila: os resultados dela já estão conferidos e importados).
- **Correção (04/10, 00h):** há **um só** vídeo da cena 07 (`21dcb200`). O arquivo que a fila baixou é idêntico, no
  SHA-256, ao baixado à mão por Coletex; o estúdio ligou a tentativa ao mesmo resultado, sem duplicar. O registro
  anterior, que falava em dois arquivos diferentes, estava errado.

### Vídeo da cena 07 baixado e importado no Flow real — .18 (03/10/2026, 23:04 local)

Coletex confirmou o download após voltar manualmente do editor à grade. Conferido no banco em somente leitura: tentativa `done`; arquivo `AL-c18ec7-B07_tentativa2.mp4`, `video/mp4`, **720×1280**, **10,01 s**, **com áudio**; histórico confere e contrato técnico `ok`. Resultado importado como tentativa, **aguardando revisão artística na tela da cena**.

O caminho de download/entrega real foi demonstrado. Não equivale a aprovação de atuação, fala ou sincronismo. Houve intervenção para voltar à grade: a busca atual exige grade visível para localizar os candidatos, e ficou esperando enquanto o usuário estava no editor. Retomar diretamente do editor continua como melhoria; não marcar o percurso inteiro como totalmente autônomo neste ensaio. Nenhuma geração nova foi feita nesta revisão do Codex.

### Extensão 1.5.3-alterlife.18 — espera pelos anexos do histórico e retorno após recusa (03/10/2026, noite local)

Evidência real nova: inspeção `inspecao-20261004-020014-6c884e.json`, versão .17, reconhece editor de vídeo, lê duas referências exatas e oferece 720p Tamanho original. A leitura automática anterior havia retornado zero. Reprodução: texto do histórico chega antes dos anexos; leitura imediata conta zero e recusa o resultado.

- A leitura recebe a quantidade de referências da tarefa e espera até 8 s pelos anexos com IDs, antes de devolvê-los para a comparação existente no backend. Quantidade ou identidade incorreta continua recusada; não substitui os anexos lidos pelos esperados.
- Resultado recusado retorna à grade, evitando deixar a escuta buscando a caixa de geração no editor.
- **Executado:** 247 testes da interface, 8 regressões do painel, typecheck e sintaxe passaram. Download real da .18 **ainda não validado**; nenhum vídeo gerado ou baixado nesta sessão.
- Para recuperar: recarregar extensão e aba; na Fila do Flow usar **Procurar de novo** no item existente, não criar nova tentativa. A ação `verify` preserva o envio e só repete a busca; não exige reiniciar a fila para gastar créditos.

### Extensão 1.5.3-alterlife.17 — busca de vídeo separada de imagens e navegação entre candidatos (03/10/2026, noite local)

Depois da .16, Coletex mostrou a grade com “11 blocos novos, 1 em andamento” para um pedido de vídeo. A .16 não cobria vários candidatos: manter o editor aberto impediria abrir o seguinte na grade. Corrigido e reproduzido com testes novos antes da alteração.

- `AL_DIR_RESULTS` recebe o tipo da tarefa; vídeo considera somente `flow-video-tile`. Imagens antigas com endereço diferente não entram como candidatos de vídeo nem como processamento dele.
- Um vídeo carregado pode ter seu histórico conferido sem esperar outros vídeos em processamento. A seleção final continua exigindo texto completo e referências compatíveis no backend.
- Manter editor aberto somente para candidato único. Com vários candidatos carregados, ler cada histórico e voltar à grade antes do seguinte; o download abre o resultado que o estúdio conferiu.
- Executado: **246 testes da interface**, **7 regressões do painel**, typecheck, sintaxe dos scripts e diff sem erros. **Flow real ainda não validado na .17.** Nenhum vídeo gerado nem baixado nesta sessão. Recarregar extensão e aba do Flow (F5); usar a tentativa existente.

### Extensão 1.5.3-alterlife.16 — vídeo segue do histórico ao download no mesmo editor (03/10/2026, noite local)

Correção do Codex integrada sobre `3888cf3`, depois de conferir que não havia alterações concorrentes nos arquivos envolvidos. Coletex relatou que a .15 ainda abria e fechava o vídeo. Reproduzido em simulação: leitura `ok` com `baixar_disponivel: false` não conta como falha, volta à grade e repete; cinco rodadas sem parar no limite de três.

- Histórico de vídeo conferido mantém o editor aberto; a tentativa segue para o menu de download, que espera o botão habilitar. Não depende mais de `baixar_disponivel` na leitura anterior para iniciar essa etapa.
- Erro de leitura volta à grade; imagens mantêm o percurso anterior.
- Download de vídeo sem sucesso registra `uncertain` com o motivo e encerra, sem reenvio de geração.
- Manifesto `.16`; testes de regressão em `scripts/tests/flow-video-download.test.cjs` (Node).
- **Executado nesta revisão:** 245 testes da interface passaram; 6 regressões do painel passaram; typecheck, sintaxe do painel e `git diff --check` passaram.
- **Flow real ainda não validado nesta correção.** Não gerado nem baixado vídeo por esta sessão; é necessário recarregar a extensão e a aba do Flow (F5) e retomar a escuta do item existente. A inspeção real disponível era da .14; o novo percurso ainda pode revelar uma falha específica do menu ou da captura de download.

### Extensão 1.5.3-alterlife.12 — caixa sempre limpa, Frames com Início e Fim, quadro final do inicial (04/10/2026)

**O que aconteceu no 1º vídeo real (cena 07):** a fila pausou antes de enviar (nada gasto). O quadro inicial
**tinha entrado** no espaço Início, mas a extensão não o reconheceu: o espaço cheio vira o chip “Elemento de imagem”,
sem o rótulo, e ela procurava pelo texto “Início” (inspeção `inspecao-20261004-004712-3e68ce.json` e print `17.png`).

**Fatos do Flow real (Coletex, 04/10/2026):** o modo **Frames só gera com Início E Fim**. O modo Elementos segue o texto
e as imagens de referência.

**Pedidos do usuário:** a extensão resolve sozinha — tira anexos e limpa o campo antes de cada sequência — para um
erro não travar a fila nem gerar coisa sem sentido. O usuário deixou a escolha do caminho com o agente: **Frames com
Início e Fim**, o final gerado a partir do inicial aprovado.

**Entregue:**
- **Caixa vazia antes de cada item** (`AL_DIR_RESET`): o que sobrou é apagado por “Apagar comando” (clique comum;
  depois, entrada confiável) e conferido; não esvaziou → erro sem envio.
- **Erro antes do envio volta sozinho uma vez** (estúdio): o item vai para “nova tentativa”, sem pausar; o segundo
  erro seguido pausa com o motivo.
- **Espaços Início/Fim pela posição** na barra de ingredientes (`flow-ingredient-bar`, em volta de “Trocar o
  primeiro e o último frame”); o chip cheio conta uma vez nos anexos.
- **Vídeo em Frames exige Início e Fim aprovados**; sem um deles a fila não é criada.
- **Quadro final parte do inicial aprovado:** o pacote do final diz que a 1ª imagem anexada é o inicial aprovado, e
  a fila a anexa antes do elenco. Sem inicial aprovado, o pacote avisa.

**Testado:** estúdio **641 passaram** (1 pulado, 1 xfail conhecido); interface **244 passaram**; sintaxe dos scripts ok.

**No Flow real (04/10/2026):**
- **ajuste automático confirmado:** a `.12` trocou a caixa de Vídeo para Imagem sozinha (Nano Banana Pro, 9:16, x1,
  0 créditos);
- **quadro final da cena 07** (pacote `fa9673`, fila `ddc05d22`): gerado e importado em ~1 min, com 5 imagens (4 já
  no projeto pelo nome exato, a do Pai subiu). Aguarda revisão;
- **quadro inicial aprovado:** a versão corrigida no Flow por Coletex (`f44e1ba0`), aprovada pelo agente com a nota
  do usuário; substituiu a tentativa 1, aprovada sem as correções pela interface às 20:53.

### Extensão 1.5.3-alterlife.11 — caixa ajustada sozinha, escuta ligada por padrão (03/10/2026)

**Pedidos do usuário:**
- a extensão troca modelo e tipo de geração sem intervenção dele;
- a escuta da fila vem ligada ao carregar. Antes abria “Pausada”.

**Situação:** commits locais, sem push. Testado só em DOM simulado; **no Flow real, a conferir**. Nada gerado.

- **`c12dc6f` (Claude):** ajuste da caixa pelo menu do gatilho quando a leitura não confere com a fila (antes de
  iniciar e antes de cada envio). A leitura passou a ignorar ícones por ligadura: “crop_free Frames” não era lido
  no Flow real, e o vídeo da 07 ficou parado por isso (o estúdio recusou iniciar, como deve).
- **`cb658ea` (Codex, revisado e integrado por cherry-pick do `3dffd9b`):** falha fechada. O ajuste é recusado com
  caixa ocupada, parâmetros inválidos, opção indisponível ou ambígua e clique sem confirmação; não roda dois ajustes
  ao mesmo tempo; o menu fecha mesmo na falha; o painel repassa o erro.
- **Integração (Claude):**
  - a leitura periódica (a cada 20 s, fila pronta) não força abrir o menu: reaproveita a última leitura com o
    gatilho igual, para o menu não piscar. Antes de cada envio a leitura é sempre nova;
  - **escuta ligada por padrão**, guardando a escolha se a pessoa desligar. Liga também com o estúdio fora do ar
    (tenta a cada rodada). Nada é enviado sem “Iniciar” no estúdio;
  - versão `1.5.3-alterlife.11`;
  - testes: **243 da interface passaram**, `typecheck` e sintaxe dos scripts ok.
- **Decisão do usuário (03/10/2026): o `hijack_bypass.js` NÃO é removido.** Fica como está. O agente não o amplia.
  Registro do risco apontado: ele intercepta o reCAPTCHA do Flow em toda página, embora o modo direto não use os
  caminhos que dependem dele (`AL_MINT_RECAPTCHA`, RPC).

Notas da revisão do Codex (texto original):

Preparado por Codex sobre `c12dc6f`, sem aplicar na cópia de trabalho do Claude. A troca automática e a leitura de
Frames com ícones implementadas pelo Claude foram preservadas. O complemento recusa ajuste com texto/referências
já presentes, parâmetros inválidos, opções desabilitadas/ambíguas e cliques sem confirmação; impede ajustes
simultâneos, fecha o menu e invalida o cache mesmo em falha. `fresh` passa a forçar leitura nova também para imagens;
o painel usa leitura atual e propaga falhas do ajuste. Manifesto `.10` para distinguir a versão complementar.

Verificação executada na cópia isolada: **243 testes da interface passaram (30 arquivos)**, typecheck passou,
sintaxe dos dois scripts e `git diff --check` passaram. Os 15 testes adicionais usam DOM simulado e as funções do
painel. O simulador emite avisos existentes sobre `scrollTo`; nenhum teste falhou. **Flow real não validado nesta
revisão; nada gerado, nenhuma aprovação de mídia, nenhum crédito gasto.** A integração deve preservar alterações
posteriores do Claude. A extensão ainda prepara a caixa nas leituras periódicas de filas prontas, mas agora recusa
ajuste se ela estiver ocupada; a política de quando preparar uma fila fica para uma mudança própria.

- **Etapa 0 — concluída.** **Etapa 1 — concluída e validada pelo usuário no Windows.**
- **Atualizador Windows** (`baixar-ou-atualizar.bat`): entregue e corrigido (código de saída pelo `cmd.exe`). **A
  correção foi verificada pelo usuário no Windows: os 38 testes de `tests/test_atualizador.py` passaram, inclusive
  os 3 pelo `cmd.exe`.** Ainda sem validação: a atualização da cópia real com a sua conta (ver abaixo).
- **Etapa 2 — entregue (`a7beead`), refinada (`b9a68c9`) e revisada pelo usuário no Windows.** Relato do usuário
  sobre `b9a68c9` (não executado por mim): **267 testes do backend, 83 da interface e os cinco fluxos completos no
  Edge passaram, incluindo a auditoria de contraste; os dados dele foram preservados.** Detalhes:
  [Refino da etapa 2](#refino-da-etapa-2-01102026),
  [Revisão Windows de a7beead](#revisão-windows-de-a7beead-relato-externo--o-que-foi-reproduzido-aqui) e
  [Etapa 2 — entrega](#etapa-2--entrega-01102026).
- **Etapa 3 — fluxo testado aceito pelo usuário no Windows (`7ec44c6`); etapa ainda não encerrada.**
  [Aceite do fluxo testado](#aceite-do-fluxo-testado-no-windows--7ec44c6-01102026) ·
  [O que falta](#o-que-falta-para-encerrar-a-etapa-3). Rodadas anteriores:
  [falha do frame final em 885f8c4](#falha-do-frame-final-em-885f8c4-e-correções-01102026),
  [Revisão Windows de 7509e66 e correções](#revisão-windows-de-7509e66-e-correções-01102026), com as
  [pendências](#pendências-da-etapa-3-atualizadas-após-o-aceite-do-fluxo). Entrega original: [Etapa 3 — entrega](#etapa-3--entrega-01102026).
  Nenhum download real nem transcrição real foi feito daqui (os reais foram feitos pelo usuário).
- **Etapa 3 — fechamento: relatório comparativo e anotações de sons entregues** (decisão do usuário de 01/10/2026,
  [entrega](#relatório-comparativo-e-anotações-de-sons--entrega-01102026)); falta a validação no Windows.
- **Etapa 4 — entregue e testada na nuvem (02/10/2026):** servidor MCP local (13 ferramentas, sem aprovação) e
  notas de direção por voz ([entrega](#etapa-4--mcp-e-direção-por-voz--entrega-02102026)). Validação no Windows
  acumulada para o final.
- **Etapa 5 — Flow assistido entregue e testado na nuvem (02/10/2026):** pacote com os prompts aprovados e
  manifesto; importação e revisão dos arquivos gerados ([entrega](#etapa-5--flow-assistido--entrega-02102026)).
  Nada é gerado pelo estúdio. Formato da extensão e geração real ficam para o Windows, no final.
- **Etapa 6 — montagem entregue e testada na nuvem (02/10/2026):** linha do tempo com o áudio original inteiro,
  prévia MP4 e pacote para montar no CapCut à mão ([entrega](#etapa-6--montagem-linha-do-tempo-prévia-e-capcut--entrega-02102026)).
  Revisada para resultados desatualizados, arquivos ausentes e mídias inválidas
  ([revisão](#revisão-da-etapa-6-pedida-na-revisão-de-3caf25b-02102026)).
  Revisão Windows de d936b4d: falas no pacote CapCut, arquivos de apoio e testes stdio corrigidos
  ([correções](#revisão-windows-de-d936b4d-e-correções-02102026)).
  CapCut real e draft nativo ficam para o Windows, no final.
- **Complemento da etapa 5 — imagens automáticas no Flow com a ELTON FLOW 1.5.3 adaptada (02/10/2026):**
  implementado e testado na nuvem **só com Flow simulado** (extensão real carregada no Chromium). **Integração real
  não validada**; nenhum crédito gasto ([entrega](#imagens-automáticas-no-flow-elton-flow-153-adaptada--entrega-02102026),
  [plano](planejamento/integracao-flow-referencias.md)).
- **Refino da extensão AlterLife Flow: auto-vínculo e identidade visual do Studio (02/10/2026):**
  avaliação e simplificação do sistema de chaves (auto-vínculo e 1-clique sem digitação de código manual, origem `chrome-extension://` restrita protegida pelo navegador); novos ícones oficiais com o símbolo e padrão de cores do Studio (16, 32, 48, 128 px); redesign completo do painel lateral no padrão escuro Grafite (`#0F1217`, `#161A21`, `#7AA7FF`, `#FFD166`), console de monitoramento e status em tempo real.
  **O auto-vínculo sem autorização foi substituído** na correção da revisão de `bf35a4a` (abaixo).
- **Correções da revisão de `bf35a4a` (02/10/2026, rodada local no Windows):** vínculo só com autorização no
  estúdio, fila presa a transporte e projeto do Flow escolhidos, worker CDP sem início automático, dependências
  Playwright/pytest-asyncio declaradas e o erro `Server._detach()` do Python 3.14
  ([detalhes](#correções-da-revisão-de-bf35a4a--02102026)). **Flow real não validado.**
- **Prioridade atual (02/10/2026): ensaio curto com o MCP — 1–2 blocos reais em português**
  ([documento](planejamento/ensaio-mcp-dois-blocos-pt-br-2026-10-02.md), [andamento](#ensaio-mcp-de-1-2-blocos-em-português--02102026)).
  Depois, em incrementos, a [leitura narrativa e a Biblioteca automática](planejamento/leitura-narrativa-e-biblioteca-2026-10-02.md).
- **Todas as etapas do plano estão entregues na parte que não depende do Windows.** O que falta é a
  [lista acumulada de validações no Windows](#validações-no-windows-acumuladas-para-o-final).


## Ensaio MCP de 1–2 blocos em português — 02/10/2026

Escopo e prioridade: [`ensaio-mcp-dois-blocos-pt-br-2026-10-02.md`](planejamento/ensaio-mcp-dois-blocos-pt-br-2026-10-02.md).
O ciclo **só fecha com mídia real gerada (à mão, pelo usuário, no Flow), importada e um trecho reproduzível** — pacote
de prompts e testes simulados não bastam.

### Incremento 1 — preparação, MCP real e material para revisão

- **Uso local preparado pelo caminho normal:** backup verificado em `backups\antes-ensaio-mcp-2026-10-02`
  (`studio.sqlite3` versão 9, integridade ok; `alterlife.toml`); servidor antigo (`bf35a4a`) encerrado; estúdio
  iniciado por `scripts\start.ps1 -SemNavegador`, que aplicou `0010` e `0011` com backup automático
  (`data\alterlife\backups\studio-v9-20261002T145001Z.sqlite3`). Os 4 projetos continuam lá.
- **MCP conectado de verdade:** registrado no Claude Code com o comando do `scripts\mcp-config.ps1`
  (`claude mcp list` → `alterlife-studio … ✔ Connected`). Nesta sessão as chamadas foram feitas por um cliente MCP
  real (SDK oficial `mcp`, stdio, mesmo comando), fora do repositório: `pesquisa\ensaio-mcp\mcp_cli.py`; cada
  chamada está em `pesquisa\ensaio-mcp\chamadas-mcp.jsonl`. Ferramentas usadas com sucesso: `list_tools` (13),
  `list_projects`, `get_project`, `get_storyboard`, `get_transcript`, `list_references`, `list_prompts`,
  `list_direction_notes`, `get_frame` (9 frames, 0–16 s), `propose_storyboard_patch` (blocos 01 e 02, com os frames da
  mesma sessão como evidência) e `propose_prompt_revision` (blocos 01 e 02).
- **Leitura do piloto inteiro** (12 blocos, 69,4 s) e escolha dos blocos 01 e 02 (arco cartaz → ideia). Achados:
  6 verde ligada à variante errada no bloco 01; personagem de teste “Juca” no elenco; sem cenário; nenhuma imagem de
  referência; bloco 02 sem prompt; legendas em inglês gravadas em todos os frames; o cartaz muda de “SLIM 6” para
  “PERFECT 6” entre os blocos (descontinuidade do original); a risada final do bloco 02 não foi transcrita.
- **Gravado no estúdio, tudo em rascunho/pendente (nada aprovado):** blocos 01 (rev. 3) e 02 (rev. 5) com descrição
  nova; cenário “Rua de terra do vilarejo”; 6 referências reais recortadas dos frames (origem na legenda); elenco dos
  blocos 01 e 02 corrigido (Juca fora, a pedido do usuário; 6 antes da transformação); prompt do bloco 01 atualizado
  (rev. 2) e do bloco 02 criado (rev. 1); propostas em português nos dois.
- **Código:** campo novo **Falas (pt-BR)** no prompt (`dialogue`, opcional): camada própria das falas da adaptação,
  com locutor; entra no texto de vídeo e fica fora do texto de imagem da exportação; a transcrição original não muda;
  vazio não aparece; prompts antigos continuam abrindo. Interface: seção “Falas da adaptação (pt-BR)” na aba Prompts.
- **Pacote de rascunho para revisão e geração manual:** `entrega-ensaio\piloto-blocos-01-02\` (`LEIA-ME.md`,
  `REVISAR.md`, `manifesto.json`; corte 01 do bloco 01, cortes 2A e 2B do bloco 02, cada um com descrição, prompt de
  imagem, prompt de vídeo, falas pt-BR e referências). Não é a exportação oficial.
- **Testes:** `test_prompts`, `test_propostas`, `test_flow`, `test_fila_flow`, `test_mcp`, `test_api_etapa2` → 118
  passaram antes das regressões novas; `test_flow` com as 2 regressões do campo novo → passaram; interface: typecheck
  e 129 testes.

### Incremento 2 — áudio só da adaptação, prévia de um trecho e textos coerentes (02/10/2026)

Decisão do usuário: **fechar primeiro só o bloco 01**; ele revisa e aprova; nada de créditos por Claude.

- **Prévia com áudio só da adaptação** (`audio_mode: "adaptation"`): nenhum áudio original; entra o áudio de cada
  vídeo gerado aprovado, no tempo do seu bloco; bloco sem esse áudio fica em **silêncio** e a prévia sai
  “incompleta”, com o aviso “Sem áudio da adaptação (silêncio): bloco NN”. O modo **original** continua o padrão e
  igual ao de antes (áudio original inteiro + áudio gerado só onde liberado). O aviso de “dupla voz” não se aplica
  ao modo adaptação.
- **Prévia de um trecho** (`block_ids`): blocos vizinhos, sem buraco; tempos a partir de zero; o áudio original
  (no modo original) é cortado no mesmo intervalo. Rótulo, por exemplo, “prévia · bloco 01 · só áudio da adaptação”;
  o manifesto registra modo, trecho, se o áudio original foi usado e os blocos em silêncio. Interface: Produção →
  Montagem → “Áudio” e “Trecho: do bloco … até o bloco …”.
- **Coerência imagem × vídeo:** campo opcional **Quadro inicial (imagem)**; o **texto para imagem** (exportação de
  imagens, fila automática de imagens e aba Prompts) não leva câmera, falas nem duração e usa o quadro inicial no
  lugar da ação (ou a ação, se vazio); o **texto para vídeo** leva ação, câmera e as falas pt-BR. Com falas
  preenchidas, o prompt **não aprova** enquanto “Evitar” pedir “sem voz gerada” (instrução do modelo padrão, que
  pressupõe o áudio original). A fila automática de imagens passou a conferir e enviar o texto para imagem.
- **Proposta corrigida do bloco 01** enviada pelo MCP (`a6d8aa2c`), porque o usuário já tinha aceitado a primeira
  (`24acf3c6`) segundos antes: acrescenta o quadro inicial e deixa “Evitar” só visual (voz/áudio nas falas).
- Sequência exata para o usuário: `entrega-ensaio\piloto-blocos-01-02\SEQUENCIA-BLOCO-01.md`.
- **Testes:** backend completo (venv limpo, Python 3.14, FFmpeg com libx264 na sessão) → **538 passaram, 1 pulado,
  1 xfail** (defeito conhecido do CPython); 3 regressões novas de prévia com **FFmpeg real e o áudio real do piloto**
  (no modo adaptação a janela 2,5–4 s, onde o original fala em inglês e o clip está em silêncio, mede < −80 dB; no
  modo original, > −60 dB; trecho do bloco 01 com 6 s medidos), regressão de texto imagem/vídeo e do bloqueio
  “sem voz gerada”; interface: typecheck e 130 testes; `ruff`: 32 erros, os mesmos da base.

### Incremento 3 — página de Prompts simplificada (02/10/2026)

Pedido do usuário: ficou perdido ao resolver as referências. Agora cada cena abre com **um próximo passo** (frase +
uma ação principal) e as pendências com a ação de cada uma; depois **“A cena em português”** (o que acontece, quadro
inicial, quem aparece com imagens e estado, falas pt-BR); a proposta do agente explicada (diz quando corrige uma já
aceita; por campo, o que **acrescenta** e o que **tira**); nota da última proposta aceita com o texto incorporado;
edição, elenco, versões e histórico recolhidos; “Aceitar proposta” separado de “Aprovar prompt”; a Biblioteca aberta a
partir da cena mostra “Voltar à cena”. **Validado no navegador** com uma **cópia** dos dados do usuário (porta 8798):
percurso completo da cena 01 do piloto em 9 passos até “Prompt aprovado”; o estúdio real não foi alterado (prompt do
bloco 01 continua na revisão 3, rascunho; as propostas pendentes intactas). Commit `8986725`.

### Incremento 4 — Biblioteca por proposta MCP, até 3 imagens e segundo piloto (02/10/2026)

- **`propose_library_item` (MCP)**: rascunho de personagem/cenário/objeto com aparência opcional, blocos e recortes de
  frames recebidos na mesma sessão como imagens de referência (origem na legenda); recusa frame não recebido, de outro
  projeto ou fora dos blocos; repetir não duplica nem sobrescreve texto. Sem aprovação. (A tabela da Biblioteca só
  aceita as origens “user”/“pilot_suggestion”: o item entra como “user” e quem propôs fica no ator “agente via MCP”.)
- **Até 3 imagens por geração**: escolha gravada na revisão do prompt; automática por padrão (personagens, cenário,
  objetos); função de cada imagem; troca na página Prompts; só as escolhidas precisam de aprovação e entram no pacote e
  na fila; pacote com nomes legíveis (`1-personagem-…png`) e a lista de anexos em `prompts.txt`. Commit `cbee239` e o
  commit deste registro.
- **Segundo piloto — “Novela — ensaio técnico”** (`c3ffa9f4-64e7-4e65-aee5-c4d0ad0d4124`, `exemplo-novela.mp4`,
  259,1 s): importado **pela interface** (TVideo real, português; 41 blocos, 80 falas, 174 frames). MCP: leitura do
  projeto, storyboard, transcrição; 8 frames vistos; descrições dos blocos 04 e 05; 6 rascunhos na Biblioteca (Pai,
  Mãe, Alba e Luna como bebês, Sala, Porta); propostas de prompt pt-BR (falas originais com correções do ASR, locutor
  provável). Interface (autorizado só neste projeto): “Preparar prompt”, aceite das propostas, aprovação dos blocos,
  itens, aparências e imagens, **troca das imagens** (a automática deixou o Pai de fora; ficou Alba-com-as-duas-bebês,
  Mãe e Pai), aprovação dos prompts e **pacote de vídeo `738621`** (B04 2,0 s; B05 8,0 s). Entrega organizada em
  `entrega-ensaio\novela-blocos-04-05\`. **Ressalva:** as aprovações feitas por Claude na interface ficaram no
  histórico com o ator “Coletex” (a interface local não distingue quem clicou). Outros projetos não foram tocados.
- Limitações vistas no ensaio: a análise automática cria blocos sem descrição (título = primeira fala); a escolha
  automática de imagens não sabe quem fala na cena (por isso a troca manual).
- **Testes**: MCP 11; fila/Flow/prompts/montagem afetados passando; interface 135; `ruff` 30 erros (os de base menos 2
  corrigidos no `app.py`).

### Incremento 5 — gerações reais, limite por operação, essenciais, adaptação e fim da fala (02/10/2026)

Pedido: [`entrega-claude/REVISAO-GERACAO-REAL-FLOW-2026-10-02.md`](../../entrega-claude/REVISAO-GERACAO-REAL-FLOW-2026-10-02.md).
Relatório das gerações: `pesquisa/geracao-real-flow/RELATORIO.md` (fora do repositório).

- **Resultados reais (Coletex gerou à mão; nada importado nem aprovado):** `omni.mp4`, `veo fast.mp4`, `veo lite.mp4`
  e `omni com 4 referencias.mp4`, guardados como tentativas distintas, com SHA-256 (originais intactos em
  Downloads). O modelo vem dos nomes dos arquivos e precisa ser confirmado por Coletex. Nas três primeiras o cartaz
  saiu com outra figura (um homem de chapéu); na de 4 referências, com uma figura verde esguia. “WANTED” aparece nas
  quatro. A última fala termina entre 6,8 e 7,6 s; o bloco tem 6 s. **Causa da perda do cartaz:** o
  `prompt-video.txt` do rascunho era um resumo paralelo que omitiu a figura. O pacote antigo foi marcado com
  `SUPERADO.md`, sem alterar os arquivos.
- **Limite por operação/modelo** (`domain/flow_capabilities.py`, `GET /api/flow/capabilities`):
  - imagem: até 3;
  - vídeo Omni: 4 confirmadas;
  - Veo Fast e Veo Lite: 3 confirmadas;
  - vídeo com modelo não informado: 3 confirmadas.

  O máximo do vídeo não é conhecido. A seleção guardada no prompt vai até 8 (teto contra listas absurdas, não limite
  do Flow). Nada é cortado em silêncio: o excedente aparece como “fora desta operação” no manifesto e no
  `prompts.txt`, e acima do confirmado há um aviso. A fila de imagens manda 3 e avisa quem ficou de fora. A constante
  global `MAX_REFERENCES_PER_ITEM` foi removida.
- **Essenciais por cena** (`PUT /api/prompts/{id}/essentials`, nova revisão): vão primeiro na escolha das imagens e
  entram no começo do texto exportado (vídeo e imagem), em “Essencial nesta cena (não pode faltar nem mudar)”. Se um
  essencial fica fora do limite ou sem imagem, há um aviso. Regressão: a figura do cartaz aparece no texto
  efetivamente exportado.
- **Modo de exportação:**
  - Reconstrução (padrão): leva o frame do original como guia de enquadramento.
  - Adaptação: não leva frame e recusa recortes do vídeo original como identidade (`adaptation_original_crop`). Os
    recortes do MCP agora se chamam `recorte-do-video-original-<frame>.png`.

  A Produção ganhou a escolha de modelo e modo; o manifesto registra os dois.
- **Fim da fala** (migração `0012_fim_da_fala.sql`, aplicada no seu banco com o backup
  `studio-v11-20261002T174816Z.sqlite3`): medido ao importar, pela energia em janelas de 50 ms. A primeira versão
  usava `silencedetect` e falhava com o ruído real (picos acima de −40 dBFS); a falha foi achada medindo os 4 vídeos
  reais e foi corrigida com regressão. Nos reais o estúdio mede 7,55 / 7,55 / 7,45 / 6,80 s. A montagem cria o
  conflito `speech_cut` quando a fala passa do bloco; a Produção mostra “A última fala termina em …”.
- **Chiado nos VEO** (medido, não escutado):
  - veo fast: estalos de banda larga nas pausas (~3,4–3,7 s e 5,7–5,8 s);
  - veo lite: sibilância áspera no “S” de “Só” (~6,2 s), mais rajadas agudas;
  - omni: saturação gravada (+0,3 dBFS);
  - omni com 4 referências: o mais limpo.

  As cópias limpas em `limpeza-teste/` baixaram o agudo das pausas em 6–8 dB, com a fala igual; os originais estão
  intactos. Coletex precisa ouvir.
- **Adaptação do bloco 01 (criação, não reprodução)** — projeto separado “Piloto — adaptação Jabuticaba (ensaio
  técnico)” (`c6ef9f3d-e1f7-4618-988d-c13e73f47afe`). Mapeamento:
  - 6 verde → Jabuticaba (antes: vestido de chita);
  - 6 esguia do cartaz → Jabuticaba “Depois” (vestido vinho) = **retrato do cartaz**;
  - 7 → Caju (calado);
  - rua → feira livre;
  - WANTED/$6.7M → PROCURA-SE/R$ 500 MIL (texto da cena em português, sem legenda).

  O que foi feito:
  - **Biblioteca:** 5 imagens próprias desenhadas por Claude (SVG → PNG), nada do original.
  - **Bloco:** alongado para 0–8 s no Estúdio.
  - **Proposta pelo MCP:** com o mapeamento, as falas novas em pt-BR terminando até 7 s e direção de áudio explícita.
    O “Preparar prompt” tinha copiado a observação do original (6, 7, WANTED) para a Ação; a proposta troca tudo.
  - **Cartaz:** marcado como essencial.
  - **Pacote `024a32`:** Vídeo — Omni, modo adaptação, 4 imagens com o cartaz primeiro.
  - **Entrega:** `entrega-ensaio\adaptacao-jabuticaba-bloco01\`.
- **Ator do agente:** uma segunda instância do estúdio (porta 8799, `ALTERLIFE_REVIEWER="Claude Code — agente (ensaio
  técnico)"`, mesmo banco). Os 43 eventos do projeto de ensaio estão atribuídos ao agente (42 pela interface, 1 pelo
  MCP), nenhum a Coletex. **Ressalva:** a decisão gravada pela interface traz `actor_kind: human` com o nome do agente;
  a interface não tem como marcar “agente”. Pendência abaixo.
- **Commits locais:** `0750359` (limite, essenciais, adaptação, fim da fala, interface) e o commit deste registro
  (medição pela energia, view da exportação, documentação). **Sem push**: aguardando a sua autorização.

### Incremento 6 — bloqueio: referências provisórias; pacote oficial de imagens de referência (02/10/2026)

Pedido: [`entrega-claude/REVISAO-JABUTICABA-FLOW-2026-10-02.md`](../../entrega-claude/REVISAO-JABUTICABA-FLOW-2026-10-02.md)
e o plano consolidado (só a prioridade desta rodada: referências de qualidade para um bloco; os demais itens do
plano **não** foram implementados).

- **Bloqueio registrado:** Coletex gerou `Character_reading_wanted_poster_20261002153126.mp4` com o pacote
  `024a32` (SHA-256 `c41732c8…66525`). Houve uma adaptação real (feira, roupa floral, cartaz em português), mas:
  - o retrato do cartaz é uma cabeça genérica, sem o corpo esguio nem o vestido vinho;
  - o Caju perdeu a castanha, o bigode e a calça bege.

  **Causa:** as referências eram desenhos SVG simples feitos por Claude, e eu não deixei claro que eram só
  protótipos antes de indicar a geração. O vídeo foi registrado na Produção do projeto de ensaio como evidência: "a
  revisar", ligado ao B01, última fala em 6,8 s, marcado como desatualizado. Não foi aprovado nem rejeitado.
  `SUPERADO.md` na entrega antiga, sem alterar arquivos.
- **Sem geração de imagens funcionando sem gastar créditos:** a fila automática do Flow gasta créditos, e o Colab
  ainda não tem prova. Por isso entreguei o **pacote oficial para geração manual**, sem novos desenhos.
- **Implementado — prompts de imagem da Biblioteca** (`library/asset_prompts.py`, `domain/asset_prompts.py`, migração
  `0013_pacotes_de_referencia.sql`, aplicada no seu banco com o backup `studio-v12-20261002T184928Z.sqlite3`):
  - O prompt de cada item ou aparência sai da **ficha aprovada** (Quem é + aparência) e de uma **direção de arte**
    comum, gravada em cada pacote.
  - Personagem: corpo inteiro, da cabeça aos pés, de frente, fundo neutro, 9:16, sem texto. Cenário: vazio, sem
    texto. Objeto: só o texto da ficha, em português.
  - A outra aparência aparece só pelo nome; a descrição dela não entra, para não contaminar a imagem.
  - **Dependências impostas:** uma aparência (variante) só sai com a imagem **gerada e aprovada** da aparência
    principal anexada (mesmo rosto). As imagens de apoio, por exemplo a figura de um retrato, precisam estar
    aprovadas; se forem provisórias, há aviso.
  - Pacote com `prompts/AL-<código>-R<nn>.txt`, `apoio/`, `manifesto.json` (revisões, hashes, direção de arte) e
    `LEIA-ME.txt`.
  - **Importação** pelo prefixo: a imagem entra no item e na aparência certos, em rascunho, marcada como "gerada".
  - API em `/api/projects/{id}/asset-prompts`, `/asset-exports` e `/asset-results`. Na Biblioteca, a seção
    "Imagens de referência para gerar no Flow".
- **Executado no projeto de ensaio, pela interface do agente** (porta 8799, ator "Claude Code — agente (ensaio
  técnico)"):
  - Fichas reforçadas e aprovadas:
    - Caju: castanha no topo como marca, bigode grosso, calça bege de sarja (não jeans).
    - Jabuticaba: antes "quase tão larga quanto alta"; Depois "metade da largura", vestido vinho até os pés.
    - Cartaz: retrato **de corpo inteiro** da Depois.
    - Feira: poste livre, sem cartaz.
  - **Pacote da etapa 1 `496f96`:** Caju, Jabuticaba (antes) e Feira. O `361c5e`, da mesma tarde, ficou superado:
    repetia a descrição da "Depois" e punha um cartaz no cenário.
  - Entrega em `entrega-ensaio\adaptacao-jabuticaba-bloco01\imagens-referencia\`.
- **Testes executados (Windows, Python 3.14):** backend **548 passaram**, 1 pulado (links simbólicos), 1 xfail (defeito
  do CPython, monitorado); 3 deles são novos (`tests/test_pacote_referencias.py`). Interface: typecheck limpo, **137
  passaram** (com o teste novo da seção). `ruff`: 30 erros, os mesmos de antes. Commit local, sem push.
- **Etapa 1 das referências — feita (02/10/2026, tarde):** Coletex gerou `AL-496f96-R01/R02/R03_tentativa1.jpg`.
  - Importadas pela Biblioteca (botão "Importar imagens geradas") na instância do agente. Cada uma entrou no item
    certo, em rascunho, marcada como gerada, com SHA-256 igual ao do arquivo.
  - Conferidas visualmente contra as fichas: Caju com castanha, bigode e calça bege (só as mangas dobradas fogem da
    ficha); Jabuticaba antes redonda, de chita; Feira vazia e sem texto, com o poste livre.
  - Aprovadas pelo agente ("Claude Code — agente (ensaio técnico)").
- **Etapa 2 — pacote `12d57e`:** Jabuticaba "Depois", com a imagem aprovada da "antes" anexada (`apoio/`). Montado
  pela interface.
  - O `dec6fa`, montado minutos antes, ficou superado: o texto da aparência ainda transcrevia a aparência principal
    (chita, corpo redondo).
  - **Corrigido no código:** a principal agora só é citada, e a imagem anexada serve só para copiar cabeça, rosto e
    cor da pele.
  - Entrega em `imagens-referencia\etapa2-12d57e\`.
- **Etapa 2 das referências — feita:** `AL-12d57e-R01_tentativa1.jpg`, modelo **Nano Banana 2** (informado por
  Coletex).
  - Importada pela Biblioteca. **Novo:** o campo "Modelo usado no Flow" grava o modelo na origem do asset e na
    legenda; teste incluído.
  - Conferida e aprovada pelo agente como aparência "Depois".
  - A `tentativa2` (informada como Nano Banana Pro) **é idêntica byte a byte** à tentativa1 (SHA-256 `7e08437a…`). Não
    foi importada para não registrar um modelo falso; pendente até chegar o arquivo certo.
  - Os arquivos estavam em `etapa2-12d57e\apoio\…` e foram copiados para `geradas\`.
  - Modelo das imagens da etapa 1: não informado.
- **Etapa 3 — pacote `a162cc`:** cartaz PROCURA-SE com a "Depois" aprovada anexada como "Figura retratada". Montado
  pela interface.
  - Antes, a ficha do cartaz foi para a revisão 5: tirei a menção à Jabuticaba "antes" de chita, que podia levar o
    gerador a desenhar as duas.
  - Entrega em `imagens-referencia\etapa3-a162cc\`.
- **Etapa 3 — feita:** `AL-a162cc-R01_tentativa1.jpg` (modelo não informado).
  - Importado pela Biblioteca e comparado com a "Depois" aprovada. Diferenças registradas: a coroinha virou uma coroa
    alta, de tiara; olhos amendoados, de íris arroxeada; vestido com decote em V, saia evasê e cinto largo; cabeça
    menor.
  - Corpo esguio, vestido vinho e texto em português corretos. **Avaliação:** a identidade não fica comprometida para
    o ensaio. Para arte final, regerar com a coroinha pequena e os olhos castanhos.
  - Aprovado pelo agente.
- **Referências SVG desligadas** (5) pela interface; o histórico guarda as revisões.
- **Prompt do B01:**
  - Atualizado pela interface ("usar as versões atuais e manter o texto"), indo para a revisão 4.
  - Proposta MCP `2ce9ce64`, só Identidade e Estilo, calculada com o modelo do Estúdio a partir das fichas atuais;
    aceita e aprovada pelo agente na revisão 5.
  - Escolha automática: cartaz (essencial) → Caju → Jabuticaba antes → Feira, todas imagens geradas.
- **Pacote de vídeo `211a4b`:** Omni, adaptação, 4 imagens.
  - Texto byte a byte igual ao da revisão aprovada; anexos com o SHA-256 das imagens geradas; sem frame do original;
    sem aviso.
  - Entrega em `entrega-ensaio\adaptacao-jabuticaba-bloco01\video-211a4b\`.
  - **Achado de uso:** "manter o texto" mantém Identidade e Estilo antigos quando as fichas mudam. Foi preciso uma
    proposta só desses campos. Melhoria futura: oferecer "atualizar Identidade/Estilo pelas fichas, manter o resto".
- **Vídeo do pacote `211a4b`** (Coletex, `Jabuticaba_reading_wanted_poster_20261002172623.mp4`, SHA-256
  `57568bb8…`).
  - Registrado na Produção do projeto de ensaio, ligado ao B01, como "a revisar" (sem aprovação do agente).
  - **Melhorou:** o Caju mantém castanha, bigode e calça bege; o cartaz tem a figura magra e o texto em português.
  - **Falas** (transcrição local e energia, **sem escuta**): as três, corretas e em pt-BR, dentro do planejado
    (0,2–2,2 / 2,7–4,8 / 5,1–6,8 s). Em 7,4–8,0 s há um som vocal sem palavras, provavelmente uma risadinha (altura
    na faixa da voz dela), onde o prompt pedia silêncio.
  - **Áudio:** limpo pelas medições (pico −3,5 dBFS, chão de −46,5 dB estável, sem estalos). Relatório em
    `pesquisa/revisao-jabuticaba-211a4b/RELATORIO.md`.
- **Consistência corporal antes/depois:** na cena o corpo é curto; no retrato, alongado. Causa: fichas "baixa" ×
  "alta" e a referência "Depois" `7e08437a`.
  - **Regra registrada:** a transformação muda o volume e a roupa, mantém a estatura e as proporções. A altura dela
    não se iguala à do Caju (era um mal-entendido) e não se compara com o tamanho do retrato impresso.
  - Fichas revisadas e aprovadas pelo agente: Jabuticaba rev 5, variante "Depois" rev 3, Cartaz rev 6 (com a coroinha
    pequena e os olhos castanhos).
  - Prompt do B01: proposta MCP `4e73b9dd` aceita (Identidade e Estilo pelas fichas; "esguia" virou "magra, mesmas
    proporções" em Composição, Continuidade e Evitar). Revisão 7, **ainda sem aprovação de propósito**, para não
    sair vídeo com o cartaz antigo.
- **Implementado:** apoio "Versão anterior desta imagem" (mantém roupa, acessórios, composição e acabamento; o texto
  manda no que muda) e imagem de apoio extra também para aparências. Teste incluído.
- **Pacote de correção `baaa71`:** Jabuticaba "Depois", com a "antes" R02 e a "Depois" anterior anexadas. O próximo
  é o cartaz.
- **Correção `baaa71`: NÃO obtida** (relato de Coletex). O corpo continuou alongado, como na "Depois" anterior.
  - O arquivo do resultado não foi recebido, portanto não foi importado.
  - Causas prováveis:
    1. A "Depois" alongada ia anexada como "versão anterior".
    2. O texto da aparência dizia "da principal, copie só cabeça, rosto e cor", liberando as proporções.
  - **Corrigido no Estúdio:** a aparência agora é "a principal com SÓ as mudanças descritas". Da imagem da principal
    vêm estatura, proporções (tamanho da cabeça em relação ao corpo, tronco, braços e pernas), enquadramento e escala;
    caem só a roupa e os acessórios. Regressão incluída.
- **Tentativa `6ed3a1`:** Jabuticaba "Depois", com **apenas** a "Antes" R02 anexada. A "Depois" alongada saiu.
  - Ainda está aprovada na Biblioteca; será desligada quando a nova for aprovada.
  - Cartaz e vídeo aguardam.
- **Prompt de EDIÇÃO para aparências** (gerador do Estúdio, não um arquivo avulso). Coletex apontou que o `6ed3a1`
  era repetitivo e conflitante: "mesmas proporções" × largura que muda, "evitar mudar a forma", "metade da largura",
  "85% do quadro" × manter o enquadramento, voz, cartaz e materiais de cenário.
  - **Agora:** quando o item é uma aparência e a primeira imagem anexada é a da aparência principal, o texto é uma
    edição.
    - Começa por "Edite a única imagem anexada… mudando só isto:", com os itens de "O que muda" da ficha.
    - Segue "Preservar exatamente como na imagem anexada": rosto, cabeça (forma e tamanho) e cor; altura total e
      comprimento do tronco e dos membros; pose, enquadramento, escala, fundo, luz e acabamento.
    - A roupa e os acessórios antigos saem.
    - Sem direção de arte, "Quem é", enquadramento de 85% ou "Evitar" genérico.
  - Ficha "Depois" rev 4: "O que muda" só com as mudanças. Proporções e o papel no cartaz foram para "Notas", que não
    entram no prompt.
  - Regressões incluídas.
- **Pacote `d30422`:** Jabuticaba "Depois", prompt de edição de 817 caracteres e uma única imagem anexada (a "Antes"
  R02).
  - Superados: o `6ed3a1`, antes de gerar, e o `e6b433` (minutos antes; trazia "coroinha" na lista genérica de
    preservar, corrigido).
  - Cartaz e vídeo aguardam a nova "Depois".
- **Nova "Depois" aprovada:** `AL-d30422-R01_tentativa2.jpg` (`56e5d468…`), escolhida por Coletex.
  - Importada e comparada lado a lado com a "Antes": cabeça do mesmo tamanho no quadro, mesma altura e mesmos
    comprimentos, só mais estreita. Aprovada pelo agente.
  - A tentativa1 (tiara de frutas) não foi importada. A "Depois" alongada `12d57e` foi desligada.
  - **Rastreabilidade:** a imagem foi baixada às 18:09:58, antes do pacote `d30422` (18:13:24). O texto usado não é o
    exportado. Modelo não informado.
- **Prompt de RETRATO para objeto com figura retratada** (gerador). Quando um objeto leva como apoio a imagem de um
  personagem de outro item:
  - a imagem manda ("reproduza a figura… exatamente como ela é…, de corpo inteiro");
  - o texto descreve só o objeto, o texto escrito nele e o quadro;
  - não entram direção de arte, "Quem é", "Evitar" genérico nem a lista de anexos.
  - Ficha do cartaz (rev 8) enxuta: diz quem é retratado, sem redescrever a figura.
  - Regressão incluída.
- **Pacote do cartaz `b683f8`:** só a nova "Depois" anexada; 1.045 caracteres. O `7e26c5` ficou superado (montado
  minutos antes, com os mesmos problemas do 6ed3a1).
- **Próximos passos:**
  1. Coletex gera a etapa 1 no Flow e importa (ou me manda as imagens).
  2. Eu confiro o acabamento e aprovo; monto a etapa 2 (Depois, com a "antes" anexada).
  3. Etapa 3: o cartaz, com a "Depois" validada anexada.
  4. Removo os SVG, atualizo o prompt do bloco 01, aprovo e reexporto o pacote de vídeo, conferindo visualmente
     antes de qualquer nova geração.

### Pendências do ciclo

1. ~~Usuário: revisar o rascunho `entrega-ensaio\piloto-blocos-01-02\` e gerar à mão~~ — **feito (4 gerações reais);
   o rascunho ficou superado** (`SUPERADO.md`): o texto para o Flow agora sai só do pacote exportado (incremento 5).
2. Claude: ~~modo de áudio só da adaptação e prévia de um trecho~~ — **implementados no incremento 2**; falta usá-los
   com a mídia real do bloco 01 (conferir arquivo importado, trilha de áudio e a prévia de 6 s).
3. ~~Repetir com `exemplo-novela.mp4`~~ — **feito até o pacote do Flow** (incremento 4); falta a geração por Coletex, a importação e a prévia com áudio da adaptação (blocos 04–05).
4. Monitorar o defeito do `accept` do CPython durante o ensaio (decisão do usuário: sem patch nesta rodada; se o
   estúdio parar de responder, registrar e interromper sem reenviar gerações incertas).
5. **Adaptação do bloco 01:** ~~gerar o pacote `024a32`~~ — gerado por Coletex; referências provisórias reprovadas (incremento 6). **Agora:** imagens de referência em 3 etapas (`imagens-referencia\LEIA-ME.md`), depois reexportar o vídeo. Texto antigo: Coletex gera à mão `entrega-ensaio\adaptacao-jabuticaba-bloco01\` (Omni,
   4 imagens na ordem, texto de `prompts/AL-024a32-B01.txt`, 8 s); importa no projeto de ensaio; Claude confere
   (cartaz = Jabuticaba esguia, PROCURA-SE, fim da fala, ruído) e faz a prévia com áudio da adaptação; Coletex aprova
   artisticamente. Só então ampliar a integração.
6. Coletex: confirmar o modelo de cada uma das quatro gerações e ouvir as cópias limpas.
7. Claude (pendente): a decisão gravada pela interface tem `actor_kind` sempre “human”; a instância do agente devia
   gravar “agent”. Na página Prompts, um item essencial aparece duas vezes no texto (em “Essencial” e em “Identidade”):
   é proposital (redundância), mas aumenta o texto em ~500 caracteres.

## Rodada 2 — entendimento do vídeo e Biblioteca assistida (02/10/2026, noite)

Reconciliação do plano consolidado com o código, e a ordem das entregas pequenas:
[`planejamento/reconciliacao-plano-consolidado-2026-10-02.md`](planejamento/reconciliacao-plano-consolidado-2026-10-02.md).

### Entrega 2.1 — Leitura narrativa (página História) — entregue

- **Modelo da leitura** (`domain/narrative.py`):
  - **Contexto:** sinopse, premissa, conflito, estrutura (só se houver), personagens, acontecimentos e dúvidas.
  - **Por bloco:** título descritivo; cenário; personagens com aparência, emoção, intenção, comportamento e mudança;
    objetos; ação; estado inicial e final; quem fala cada fala; função narrativa; atmosfera; efeito no público;
    dúvidas.
  - Cada afirmação tem **base** (observado/dito/inferido/proposto), **certeza** e **evidência** (frames, falas).
- **Regras** (`narrative/service.py`, migração `0014_leitura_narrativa.sql`, aplicada com o backup
  `studio-v13-20261002T214309Z.sqlite3`):
  - Recusa, sem gravar nada: bloco, frame ou fala de outro projeto; "observado" sem frame; "dito" sem fala; locutor
    "observado"; arquivo fora do formato.
  - Avisa (sem recusar): frame ou fala de fora do bloco; cobertura parcial.
  - O mesmo documento não duplica.
  - **Não muda** storyboard, Biblioteca nem prompts.
- **Caminhos do Claude, sem API nova:**
  - MCP `propose_narrative_reading`: exige frames recebidos por `get_frame` na sessão.
  - Arquivo JSON importado na página.
- **Página História** (entre Estúdio e Biblioteca):
  - cobertura (lidos, aguardando, sem leitura) e quem decide nesta instância;
  - propostas com "Ver o que a leitura diz";
  - **aceite em grupo** (contexto + blocos marcados) e descarte;
  - contexto aceito; por bloco, as afirmações com selo de base, certeza, frames de evidência e falas citadas.
- **Autoria × decisão:**
  - a leitura guarda o agente autor;
  - o aceite guarda quem decidiu e o **tipo de ator** (`human`/`agent`, por `ALTERLIFE_REVIEWER_KIND=agent` na
    instância do agente);
  - o histórico diz "(agente)" ou "(usuário)".
  - `GET /api/reviewer` mostra a identidade da instância.
- **Ensaio real (novela, projeto de ensaio delegado):**
  - Claude Code leu os blocos **01–08** pelo MCP real, com 19 frames vistos e recebidos na sessão. O contexto da
    história inteira veio das 80 falas (marcado como "dito"; o que não foi visto não é "visto").
  - Proposta `b4aee4fa` aceita em grupo pela página História, na instância do agente (`actor_kind = agent`).
  - **Cobertura: 8 de 41 blocos.**
  - Histórico: "proposta por … (MCP)" e "aceita por Claude Code — agente (ensaio técnico) (agente)".
  - Evidências em `pesquisa/leitura-novela/` (folhas de frames, sessão MCP, capturas da página).
- **Testes:**
  - backend **553 passaram** (5 novos em `test_leitura_narrativa.py`, inclusive o MCP), 1 pulado, 1 xfail;
  - interface **141 passaram** (3 novos em `story.test.tsx`), typecheck limpo;
  - `ruff`: 30 erros (os mesmos).
- **O que experimentar:** abra a novela → **História**. O contexto e as cenas 01–08 aparecem com os selos e as
  evidências; as cenas 09–41 aparecem "Sem leitura". Para outra fonte, peça no Claude Code: "leia a história do
  projeto X pelo MCP do AlterLife e proponha a leitura narrativa".
- **Pendências desta entrega (vão para as próximas):**
  - a leitura aceita ainda não alimenta Biblioteca, storyboard nem prompts (2.2 e 2.4);
  - sem pacote zip para o Claude sem MCP (2.3; hoje só JSON);
  - leitura do vídeo inteiro: só 8 blocos;
  - aceite por bloco não registra edição humana do texto (aceita ou descarta, não edita).
  - O defeito do `actor_kind` em decisões antigas (bloco, Biblioteca e prompt pela interface) continua; a leitura
    narrativa já usa o tipo certo.

### Entrega 2.2 — Da leitura aceita para a Biblioteca (prévia e lote) — entregue

- **Prévia** (`narrative/library_plan.py`, `GET /api/projects/{id}/narrative/library-plan`). Para cada personagem,
  cenário e objeto da leitura aceita, o Estúdio mostra:
  - a ação sugerida: criar rascunho, usar um item existente (sugestão por nome parecido ou ligação lembrada) ou
    ignorar;
  - as aparências (nova ou já existente, com as cenas);
  - os vínculos com as cenas (novo ou já vinculado);
  - os avisos e o que a leitura cita mas não vira item.
  - Nada é gravado na prévia.
- **Regras:**
  - A identidade vem do contexto (`identity`, traços permanentes); cada aparência vem do rótulo da cena
    (`appearance_label`).
  - Emoção, intenção e comportamento **não** entram na ficha.
  - **Ficha existente nunca é alterada** (a diferença aparece na prévia). Itens novos entram em rascunho, com papel,
    evidências, dúvidas e autoria nas notas.
  - Vínculo existente com outra aparência é mantido (com aviso).
  - Personagem só do contexto (nenhuma cena lida) é ignorado por padrão.
- **Aplicação em lote** (`POST …/narrative/library-apply`, migração `0015_leitura_para_biblioteca.sql`, aplicada
  com o backup `studio-v14-20261002T221240Z.sqlite3`):
  - recusa uma prévia de outra versão da leitura (`reading_version`);
  - grava o mapa "nome na leitura → item" e "rótulo → aparência", então **repetir não duplica**;
  - registra a aplicação com escolhas, resultado, quem decidiu e o tipo de ator; o histórico diz "(agente)" ou
    "(usuário)";
  - em erro parcial, o resto fica aplicado e repetir é seguro.
- **Correção da leitura por nova revisão:**
  - a leitura pode declarar `base_proposal_id` (a que corrige); a anterior fica no histórico;
  - cada cena mostra quantas versões teve;
  - uma proposta pendente baseada em leitura anterior é marcada ("Baseada em leitura anterior");
  - a prévia aponta os itens aplicados a partir da versão anterior ("a leitura mudou depois da última aplicação").
- **Interface:** na página História, a seção "Levar para a Biblioteca" mostra a escolha por item, as aparências e
  cenas, os avisos, "Aplicar: criar N, reaproveitar M, ignorar K" e a última aplicação com o ator.
- **Ensaio real na novela** (só blocos 01–08, nenhum bloco novo lido):
  1. A prévia sobre a leitura `b4aee4fa` mostrou por que não aplicá-la: nomes combinados ("bebês rosa branca e rosa
     negra", "homem … e mulher …"), 11 citações sem nome e aparências sem rótulo.
  2. Revisão 2 pelo MCP (`09f7887a`, `base_proposal_id = b4aee4fa`): mesmos 19 frames; nomes separados, rótulos de
     aparência, nomes curtos e identidade visual.
  3. Aceita em grupo e aplicada **pela interface** na instância do agente:
     - 4 rascunhos (figura encapuzada; mantas; caixa de presente; vassoura e balde) e 6 itens reaproveitados (Alba,
       Luna, Pai, Mãe, Porta, Sala);
     - 5 aparências novas (Alba: Menina, Moça, Moça de vestido de gala; Luna: Moça; figura: Capa com capuz) e 23
       vínculos;
     - rei e guardiã ignorados (só no contexto).
  4. **Repetição:** 0 criado, 0 aparência, 0 vínculo.
  - As fichas aprovadas continuaram rev 1, aprovadas, com o mesmo texto. Os prompts B04 e B05 continuaram aprovados
    (o elenco não mudou).
  - Histórico só com o agente (e o MCP no recebimento da proposta).
  - Evidências em `pesquisa/leitura-novela/` (prévias JSON, sessões MCP, capturas 10–14).
- **Testes:**
  - backend **556 passaram** (3 novos em `test_leitura_para_biblioteca.py`), 1 pulado, 1 xfail;
  - interface **142 passaram** (com a prévia e a aplicação), typecheck limpo;
  - `ruff`: 30 erros (os mesmos).
- **Pendências:**
  - as novas aparências e rascunhos esperam revisão na Biblioteca (a aprovação continua item a item: a aprovação
    agrupada é o complemento da rodada 1);
  - não há "atualizar ficha a partir da leitura" (de propósito, nada é sobrescrito; uma mudança desejada se faz na
    ficha);
  - a sugestão por nome parecido usa palavras em comum (50% reaproveita; abaixo disso, só sugere);
  - a 2.3 (pacote para o Claude sem MCP) e a 2.4 (prompts alimentados pela leitura) seguem pendentes;
  - o restante da novela continua sem leitura.

### Entrega 2.4 — Prompts pela leitura e pela Biblioteca, com revisão em conjunto — entregue

- **Proposta de prompt pela leitura** (`narrative/prompt_proposals.py`, `POST …/narrative/prompt-proposals`; botão
  "Propor prompts pelas leituras aceitas" na página História).
  - Só blocos com leitura aceita; os demais recebem "sem leitura aceita: nada é proposto".
  - **Ação:** onde, o que acontece, começo e fim, objetos e, por personagem (com o nome do item da Biblioteca e o
    rótulo da aparência), o que se vê, a emoção traduzida em atuação visível, a intenção e a mudança. Cada trecho
    leva "visto/dito/inferido/proposto" e certeza baixa quando for o caso; as incertezas ficam como "Incertezas da
    leitura (não mostrar como fato)".
  - **Falas:** cada fala com o personagem e os tempos relativos à cena; locutor incerto marcado.
  - **Identidade e Estilo:** refeitos pelo modelo do estúdio a partir das fichas atuais (aparência certa na cena).
    Diferença de Estilo vira aviso ("pode ser decisão de direção"); Estilo vazio nas fichas vira aviso para
    preencher na página Prompts.
  - **Câmera, Composição, Continuidade e duração não entram** (direção). "Evitar" só muda se ainda for o padrão do
    modelo (que dizia "sem voz gerada"); escrito pela direção, fica, com aviso de conflito.
  - Passa pelo fluxo de propostas: diferenças antes de aceitar; aceitar cria revisão em rascunho; a revisão
    aprovada anterior fica no histórico. Repetir não cria proposta igual.
- **Nome parecido é só sugestão** (mudança na 2.2): item com nome parecido fica "Escolha…" (`decide`); aplicar é
  recusado até alguém escolher (`choice_required`). Só a ligação já decidida numa aplicação anterior reaproveita
  sozinha.
- **Revisão em conjunto** (`review/sets.py`, `GET/POST …/review-set`; painel "Revisão em conjunto desta cena" na
  página Prompts):
  - o bloco, as fichas, as aparências e as imagens do elenco e o prompt, nas revisões exatas, numa decisão;
  - se algo mudou entre abrir e aprovar, **nada é aprovado** (409);
  - o prompt só entra se o que o bloqueia é resolvido pelo próprio conjunto; falta de campo ou proposta pendente
    fica de fora, com o motivo;
  - no "Próximo passo", os passos "aprove a cena no Estúdio", "aprove X na Biblioteca" e "aprove a imagem" viraram
    **um só**: "Revise e aprove em conjunto".
- **Tipo de ator das decisões** (migração `0016_prompts_pela_leitura_e_conjuntos.sql`, aplicada com o backup
  `studio-v15-20261002T224057Z.sqlite3`):
  - a tabela `approvals` exige `actor_kind = 'human'`; em vez de reconstruí-la, o tipo real fica em
    `decision_actor_kinds` (conjunto e `/api/approvals` na instância do agente);
  - a revisão das decisões mostra "agent", e a interface escreve "(agente)";
  - bancos antes da 0016 continuam lendo as decisões como humanas.
- **Dependências:**
  - o prompt mostra "O texto veio da leitura X; a leitura desta cena mudou (Y)" (`reading_notice`);
  - item de pacote de vídeo fica "desatualizado" quando o prompt mudou de revisão ou perdeu a aprovação
    (`stale_reason`, na Produção);
  - mudança de ficha ou aparência continua desatualizando o prompt (regra existente).
  - A fidelidade revisão aprovada → texto exportado foi conferida byte a byte.
- **Ensaio pela interface — cena 07 da novela, percurso completo** (instância do agente, delegação). Passos:
  1. **História:** "Propor prompts pelas leituras aceitas". Propostas para as cenas 01–08 (6 prompts novos;
     04/05 com proposta pendente sobre o prompt aprovado, que continua aprovado). 33 cenas sem leitura: nada
     proposto.
  2. **Biblioteca:** elenco da cena (Luna e Alba aprovadas, aparência "Moça" em rascunho; vassoura e balde em
     rascunho, vindos da 2.2).
  3. **Proposta da cena 07:** diferenças (3 campos), "Aceitar proposta".
  4. **Câmera e Estilo** preenchidos na tela. São **decisões de direção do agente** na delegação, não aceite
     artístico: as fichas da novela não têm aparência principal, então o Estilo do modelo vinha vazio.
  5. **Revisão em conjunto:** primeiro 5 itens (cena 07, duas aparências "Moça", vassoura e balde, uma imagem da
     sala); depois o prompt (1 item).
  6. **Produção:** pacote `9ef29c` (Omni) com B04, B05 e **B07**. O texto de `AL-9ef29c-B07.txt` é **byte a byte a
     revisão 4 aprovada**, `actor_kind = agent`.
  - **Intervenções fora da interface:** nenhuma escrita. Só leituras pela API para conferir (estado, fidelidade)
    e o início dos servidores. As leituras narrativas foram enviadas pelo MCP na 2.1/2.2, não nesta entrega.
  - O percurso parou duas vezes e virou correção: o Estilo vazio (aviso novo) e o "Próximo passo" que não
    recarregava o estado da cena (agora recarrega e aponta o conjunto).
  - Evidências em `pesquisa/leitura-novela/` (capturas 20–28, `flow-9ef29c.zip`, scripts `percurso_24*.cjs`).
- **Testes:**
  - backend **560 passaram** (4 novos em `test_prompts_pela_leitura.py`; a 2.2 atualizada para "Escolha…"), 1
    pulado, 1 xfail;
  - interface **145 passaram** (3 novos em `leitura24.test.tsx`), typecheck limpo;
  - `ruff`: 30 erros (os mesmos).
- **Pendências vistas no ensaio:**
  - **Cenário:** "Sala da casa (noite de chuva)" vale para todas as cenas; cenário ainda não tem aparência por
    cena.
  - **Continuidade:** o campo, gerado pelo modelo quando o prompt foi criado, conta as cenas por item, não por
    aparência (diz que "Moça" aparece onde ela é "Bebê"). Não é refeito pela proposta, por ser direção.
  - **Imagens:** as aparências "Moça" não têm imagem; Luna e Alba vão ao Flow só pelo texto (falta gerar).
  - **Duração:** o bloco 07 tem 10,2 s (o Flow gera 8 s).
  - **Títulos do storyboard:** ainda são a primeira fala; a leitura tem títulos melhores, mas mudar o bloco
    desatualiza o prompt.
  - **2.3** (pacote para o Claude sem MCP) segue pendente.
  - **Decisões antigas:** as feitas pela interface antes da 0016 continuam sem o tipo real.

### Pendências da 2.4 — correções antes da 2.3 (02/10/2026, noite)

Pedido do usuário: corrigir continuidade por aparência, duração por modelo, referências ausentes, cenário e títulos
antes da 2.3, sem gerar no Flow e sem mexer no piloto original. Os prompts originais do piloto
(`68186c8f…`, bloco 1 `6d8af485…` na revisão 3) não foram tocados.

#### Corrigido (código)

- **Continuidade por aparência** (modelo do prompt versão 2, `prompts/template.py`):
  - a continuidade usa os vínculos exatos de aparência de cada bloco (`blocks_by_entity_variant`);
  - "X (variante “Moça”) aparece assim também nos blocos …" só lista blocos com a mesma aparência;
  - as outras aparências viram "aparece com outra aparência (“Bebê”) nos blocos 01–05: não usar aquela aparência
    aqui";
  - o que fica igual depende do tipo: personagem "a identidade (cabeça, rosto, cores)", cenário "o lugar
    (arquitetura, móveis, cores)", objeto "o objeto (forma, cores)". A frase de "rosto" no cenário foi achada na
    conferência do pacote `68927f` e corrigida; o texto já exportado continua como foi aprovado;
  - a proposta pela leitura refaz a Continuidade só se o campo ainda é do modelo; se a direção editou, avisa
    "Continuidade foi editada pela direção…".
- **Duração por modelo e operação** (`production/duration.py`, `FlowCapability.clip_us`):
  - o clipe vem do perfil escolhido: Omni, Veo Fast e Veo Lite têm 8 s confirmados nas gerações reais (02/10);
    "não informado" fica "duração não confirmada", sem limite inventado;
  - quando a cena não cabe, duas opções explícitas:
    - **dividir** em cortes nas pausas entre falas (nenhuma fala é partida);
    - **adaptar o ritmo**, só oferecido como válido se as falas somadas cabem no clipe; senão diz "Adaptar o
      ritmo NÃO preserva as falas… Prefira dividir";
  - "Nada é cortado nem acelerado sozinho." Aparece no aviso da página Prompts, no item do pacote (Produção), em
    `prompts.txt` e no manifesto.
- **Referências de identidade ausentes** (`production/flow.py`): cada item do pacote diz
  - o modo: completo, parcial, só texto ou sem personagens;
  - quem vai só pelo texto e por quê, por exemplo "aparência “Moça”: sem imagem aprovada desta aparência";
  - "Consistência visual NÃO validada" sempre que falta imagem. Nada declara consistência validada.
- **Aparência do cenário por cena:** a leitura pode trazer `setting_appearance_label` (por exemplo "noite de
  chuva"). Na 2.2 isso vira aparência do cenário; a identidade do cenário fica neutra. Na Biblioteca, o "Onde
  aparece" escolhe a aparência por cena.
- **Títulos pela leitura** (`narrative/titles.py`, seção "Títulos pela leitura" na página História):
  - prévia atual × proposto, com caixa por cena e texto ajustável;
  - só o marcado é trocado: nova revisão da cena (volta para aprovação), título anterior na revisão e no
    histórico (`narrative_titles_applied`, com o tipo de ator).
- **Pacote antigo desatualizado:** o item fica "desatualizado" também quando o prompt ficou desatualizado sem
  mudar de revisão (mudou a cena, uma ficha ou uma aparência de que ele depende), além de revisão nova ou perda de
  aprovação.
- **Tipo de ator das decisões:**
  - toda decisão nova registra quem decidiu: `human` na instância da pessoa, `agent` na do agente;
  - decisões sem esse registro aparecem como **`not_recorded`**, na interface "(tipo de ator não registrado)".
    Antes eram mostradas como humanas por suposição.
  - Na novela: as aprovações de Coletex das 13:23–13:28 (blocos 04 e 05, prompts 04 e 05, Alba, Luna, Mãe, Pai)
    estão "não registrado". As da instância do agente depois da 0016 estão "agent".

#### Testado

- **Backend:** 566 passaram, 1 pulado, 1 xfail. Novos:
  - `test_pendencias_24.py` (6): duração por perfil, lacunas de identidade no pacote, títulos com revisão e
    aparência do cenário, pacote antigo desatualizado, continuidade de cenário sem "rosto", decisão sem registro
    → `not_recorded`;
  - regressão "Moça não aparece onde é Bebê" em `test_prompts_pela_leitura.py`.
- **Interface:** 148 passaram (títulos, modo de referência e duração na Produção, tipo de ator), typecheck e build
  limpos. `ruff`: 30 (os mesmos).
- **Pela interface, na novela de ensaio** (instância do agente, porta 8799, delegação; `percurso_pend24.cjs`):
  1. **História → Títulos pela leitura:** 6 títulos trocados (cenas 01–08 que tinham título melhor). As cenas
     voltaram para revisão.
  2. **Biblioteca → Sala:** nome "Sala da casa", identidade neutra (sem "noite de chuva"). Aparência "Noite de
     chuva" criada e escolhida só nas cenas 04 e 05 pelo "Onde aparece".
  3. **Prompts → cena 07:** "Usar as versões atuais e manter o texto". Aviso de duração: 10,22 s × clipe de 8 s
     (Omni, Veo Fast, Veo Lite), 2 cortes (0–6,18 s e 6,18–10,22 s); adaptar o ritmo inválido (falas somam
     10,04 s).
  4. **História:** nova proposta pela leitura (Continuidade e Identidade) aceita.
  5. **Revisão em conjunto da cena 07:** bloco 07 (revisão 2, título novo), Sala e prompt (revisão 6) aprovados
     pelo agente.
  6. **Produção:** pacote `68927f` (Omni), só B07, com 40 blocos de fora (B04/B05 com prompt desatualizado pela
     Sala e pelos títulos).
- **Conferência na instância do usuário (8742), só leitura** (`ver_producao.cjs`, `ver_ator.cjs`):
  - `68927f` mostra "referências PARCIAIS", Alba e Luna "Moça" sem imagem, "Consistência visual não validada" e
    as duas opções de duração;
  - os pacotes antigos `9ef29c` e `02bf58` marcam B04 e B05 "ficou desatualizado depois da exportação"; B07 de
    `9ef29c` marca "revisão 4 → 6";
  - fidelidade: `AL-68927f-B07.txt` é **byte a byte a revisão 6 aprovada** (autor: agente). A Continuidade
    exportada diz "Moça" só no bloco 08 e "Bebê" como outra aparência nos blocos 01–05;
  - Estúdio: bloco 04 "Aprovado… por Coletex (tipo de ator não registrado)", bloco 07 "… (agente)".
  - Capturas 30–36 em `pesquisa/leitura-novela/`, mais a pasta `pacote-68927f/`.
- **Intervenções fora da interface:** nenhuma escrita. Só leituras pela API (estado, pacote, fidelidade), início
  e reinício dos servidores, e testes automáticos em bancos temporários.

#### Pendente

- **Imagens "Moça" de Luna e Alba** não existem: a cena 07 vai ao Flow só pelo texto para elas. Consistência
  visual **não validada**.
- **Cena 07 com 10,22 s:** as opções foram apresentadas, nada foi dividido. Dividir (ou não) é decisão de
  direção.
- **Prompts 04 e 05** ficaram desatualizados (Sala e títulos): precisam de atualizar, revisar e aprovar. A
  aparência "Noite de chuva" da Sala está em rascunho.
- **Cenas com título novo** (01–03, 06, 08) voltaram para revisão; não foram aprovadas de novo.
- **Decisões antigas** ficam "não registrado": não há como saber, pelo banco, quem decidiu antes da 0016.
- **Bibliotecas e Prompts não mostram quem aprovou** (só o Estúdio mostra a frase da decisão). Não mudado agora.
- **Visto e não investigado:** ao trocar de bloco no Estúdio só pela mudança do endereço (`?bloco=`) na mesma
  aba, o script leu a frase de decisão do bloco anterior. Pode ser tempo de espera do script; não reproduzido à
  mão.
- **2.3** (pacote de leitura para o Claude sem MCP) — próxima entrega, depois desta.

### Entrega 2.3 — Pacote de análise para o Claude sem MCP — entregue (02/10/2026, noite)

Caminho sem MCP e sem API paga: **exportar → enviar ao Claude → importar → revisar**.

1. **Exportar:** na página História, seção "Pacote de análise para o Claude (sem MCP)", escolha as cenas (atalhos
   "com leitura", "sem leitura" e "nenhuma") e clique em "Montar pacote". O zip fica na lista, com download.
2. **Enviar ao Claude:** numa conversa do Claude, anexe o zip e peça "Siga INSTRUCOES-PARA-O-CLAUDE.md e devolva a
   leitura em JSON".
3. **Importar:** salve a resposta como .json e use "Importar leitura (.json)" na mesma página.
4. **Revisar:** a leitura aparece em "Leituras aguardando decisão", com o pacote, a cobertura e os avisos. Aceite
   só o que estiver certo.

#### O que foi feito

- **Pacote** (`narrative/analysis_package.py`, migração `0017_pacote_de_analise.sql`, aplicada com o backup
  `studio-v16-20261002T235905Z.sqlite3`). O zip tem:
  - `LEIA-ME.txt` (os 4 passos) e `INSTRUCOES-PARA-O-CLAUDE.md`;
  - `pacote.json`: projeto, versões e frames;
  - `blocos.json`: tempos, título atual, falas e frames de cada cena, e só o título da anterior e da seguinte;
  - `transcricao.txt` e `.json`: falas com tempos, id e locutor, e os sons à parte;
  - `frames/`: até 8 por cena, espaçados por igual;
  - `biblioteca.json`: os itens ligados às cenas, com aparências e cenas, e só os nomes dos demais;
  - `leituras-existentes.json` e `contexto.json`, com autor, quem aceitou e o tipo de ator;
  - `resposta-modelo.json`, já com `project_id` e `package_id`, e `esquema-resposta.json`.
- **Foto das versões:** o estúdio grava o que foi exportado e refaz o zip a partir dela, sempre igual. A foto
  guarda a revisão de cada cena e de cada fala, a leitura aceita de cada cena, o contexto aceito e a impressão da
  Biblioteca relevante.
- **Identificação:** a resposta traz `package_id`. O estúdio recusa, sem gravar nada:
  - outro projeto (`other_project`);
  - pacote desconhecido (`unknown_package`) ou de outro projeto (`package_other_project`);
  - cena que não estava no pacote (`block_not_in_package`);
  - frame ou fala de fora do pacote (`invalid_evidence`, "não estava no pacote L-…").
- **Cobertura explícita:** `skipped_blocks` (cena pulada, com motivo). A proposta mostra quantas cenas do pacote
  foram lidas, quais foram puladas com motivo e quais ficaram sem resposta. O total do projeto aparece à parte.
- **Não inventar:** as instruções pedem para deixar de fora o que não aparece nos frames nem nas falas. Só
  `block_id` e `title` são obrigatórios em cada cena lida.
- **Versão antiga:** ao importar, o estúdio compara a foto com o projeto atual. Cena com outra revisão, fala
  mudada ou removida, leitura aceita ou contexto trocados, ou Biblioteca das cenas mudada viram "Baseada em versão
  antiga: …". O aviso fica gravado com a proposta e no histórico. A lista de pacotes também mostra "Mudou desde a
  exportação".
- **Reimportar:** a mesma resposta não duplica (mesma impressão, "Esta leitura já tinha sido recebida"). Os
  documentos anteriores à 2.3 mantêm a mesma impressão: os campos novos só entram quando usados.
- **Autoria e histórico:**
  - `analysis_package_exported`, com quem exportou e o tipo de ator;
  - `narrative_proposal_received`, com pacote, cenas puladas e avisos de versão;
  - o agente da resposta fica como autor da proposta; aceitar continua sendo decisão registrada à parte (2.1).

#### Ajustes de clareza pedidos junto

- **Quem aprovou e o tipo de ator na Biblioteca e em Prompts:**
  - Biblioteca: no cartão de cada item e no cabeçalho do cadastro;
  - Prompts: no cabeçalho da cena, para o prompt e para a cena;
  - aprovação desatualizada também diz quem aprovou;
  - o tipo aparece como "(pessoa)", "(agente)" ou "(tipo de ator não registrado)".
- **Duração confirmada × máxima** (`FlowCapability.confirmed_clip_us` e `max_clip_us`):
  - os 8 s de Omni, Veo Fast e Veo Lite são a duração **confirmada** nas gerações reais; o **máximo** dos modelos
    **não é conhecido**;
  - cena acima de 8 s fica "A cena passa da duração confirmada… não está confirmado que caiba", não "não cabe";
  - as opções continuam explícitas: dividir nas pausas, adaptar o ritmo (inválido quando as falas não cabem) e
    "manter a cena inteira e conferir no Flow (não testado; gasta créditos — decisão sua)";
  - "não cabe" só quando houver máximo conhecido e a cena passar dele;
  - os pacotes já exportados (`68927f`) mantêm o texto gravado e ganham a ressalva "Registro anterior à distinção
    entre duração confirmada e máxima…".

#### Testado

- **Backend:** 571 passaram, 1 pulado, 1 xfail. Novos: `test_pacote_analise.py` (5) — conteúdo e zip refeito
  igual; proposta, cobertura e reimportação sem duplicar; recusas; versão antiga; impressão de documento antigo.
  `test_pendencias_24.py` atualizado para confirmado × máximo. `ruff`: 30 (os mesmos).
- **Interface:** 150 passaram (seção do pacote, cartão com pacote, cobertura e versão antiga, quem aprovou,
  ressalva de duração antiga). Typecheck e build limpos.
- **Pela interface, na novela de ensaio** (instância do agente, 8799; `percurso_23a.cjs`, `percurso_23b.cjs`):
  1. **Exportar:** "com leitura" escolheu as cenas 01–08. "Montar pacote" gerou `L-d0db5b` (33 frames, 26
     falas, por "Claude Code — agente (ensaio técnico) (agente)"), e o zip foi baixado.
  2. **Resposta do Claude:** escrita por mim (Claude, `claude-opus-5-5`) **só com os arquivos do zip**: os 33
     frames vistos um a um, a transcrição, a Biblioteca e as leituras do pacote. Sem MCP, sem API do estúdio e sem
     outra fonte. Ela traz 8 cenas, nenhuma pulada, e o contexto deixado em `null`: o contexto aceito usa falas de
     fora do pacote, e um contexto só destas cenas o substituiria. O que a leitura nova traz em relação à aceita:
     - a figura de vassoura na cena 06 como Luna, com certeza média;
     - a Mãe presente na cena 08 (a Biblioteca não liga a Mãe a essa cena);
     - o frame de 37,73 s ainda é o plano da cena 06;
     - falas com locutor deixado vazio quando os frames não mostram quem fala.
     Arquivos: `pesquisa/leitura-novela/pacote-23/resposta-L-d0db5b.json` e o script `montar_resposta.py`, que
     só monta os ids a partir do `pacote.json`.
  3. **Importar:** "Leitura recebida". O cartão mostra "por arquivo, resposta ao pacote L-d0db5b · 8 bloco(s)" e
     "Cobertura do pacote L-d0db5b: 8 de 8 cena(s) lida(s)", sem aviso de versão antiga, porque nada mudou entre
     exportar e importar.
  4. **Reimportar:** "Esta leitura já tinha sido recebida"; continua 1 leitura aguardando.
  5. **Referência inválida:** `teste-negativo-frame-fora-do-pacote.json` é a mesma resposta com um frame real da
     cena 09. Foi recusado: "frame 9c51bcf4… não estava no pacote L-d0db5b"; nada gravado. Este arquivo é de teste,
     não resposta do Claude. Para montá-lo li o id do frame pela API.
  6. **Revisar:** "Ver o que a leitura diz" mostra as 8 cenas com visto, dito, inferido e certeza. A lista do
     pacote mostra "1 resposta(s) importada(s)".
  7. **Biblioteca e Prompts:** Alba, Luna, Mãe e Pai "Aprovado… por Coletex (tipo de ator não registrado)"; Sala e
     Vassoura "… (agente)". Prompt 04: "Aprovação desatualizada; aprovado na revisão 4 por Coletex (tipo de ator
     não registrado)". Prompt e cena 07: "(agente)".
- **Conferência na instância do usuário (8742), só leitura** (`ver_23.cjs`, `ver_23b.cjs`):
  - a proposta aparece igual, e "Quem decide aqui: Coletex (usuário)";
  - o aviso da cena 07 diz "Omni, Veo Fast e Veo Lite: 8,00 s confirmados…; o máximo não é conhecido";
  - a Produção mostra "Duração confirmada: 8,0 s (gerações reais de 02/10/2026); máxima: não conhecida";
  - o pacote `68927f` continua com "referências PARCIAIS" e "Consistência visual não validada", e ganhou a ressalva
    de duração.
- Capturas 40–49 em `pesquisa/leitura-novela/`.
- **Intervenções fora da interface:**
  - leituras pela API: conferências e o id do frame do teste negativo;
  - início e reinício dos servidores;
  - extração do zip e escrita da resposta, que é o papel do Claude no percurso.
  Nenhuma escrita no banco fora da interface.

#### Preservado (nada fechado artificialmente)

- A leitura nova **não foi aceita**: fica para a sua revisão, porque aceitar substitui as leituras aceitas das
  cenas 01–08.
- A cena 07 **não foi dividida**.
- Nenhuma imagem foi gerada; "Moça" continua sem imagem e o pacote `68927f` segue "PARCIAL".
- Prompts 04/05 seguem desatualizados.
- As cenas com título novo seguem aguardando aprovação.

#### Limitações

- A resposta foi escrita por mim, não numa conversa nova do Claude no claude.ai. Os dados vieram só do zip, mas eu
  já conhecia o projeto pelas sessões anteriores. Falta o teste "às cegas": você enviar o zip a uma conversa nova
  e importar o que voltar.
- O tamanho do zip (33 frames, 2,3 MB) cabe nos anexos do claude.ai, mas não foi testado lá. Pacote com muitas
  cenas pode passar do limite de anexos: prefira lotes de cenas.
- A impressão da Biblioteca na foto cobre só os itens ligados às cenas do pacote; mudança em outro item não gera
  aviso de versão antiga.
- O pacote não leva imagens de referência da Biblioteca, de propósito: são da adaptação, não do vídeo.
- O MCP continua sem `skipped_blocks` (só o caminho por arquivo usa o pacote).

### Revisão integrada das entregas 2.1–2.4 (02–03/10/2026, noite)

Pedido do usuário: revisar 2.1–2.4 juntas antes de outra rodada, com prioridade para (1) contexto global × leitura
parcial, (2) versão antiga pela interface, (3) o frame da transição 06/07 e (4) o percurso História → Biblioteca →
proposta de prompt → revisão agrupada → pacote. **Os testes que mudam dados foram feitos numa cópia completa**
(`pesquisa/revisao-integrada/copia-dados`, instância do agente na porta 8797). Na instância real (8742) só houve
leitura. A leitura `L-d0db5b` continua pendente e nenhuma leitura aceita real foi substituída. Nada foi gerado no
Flow e o piloto original não foi tocado. Evidências e roteiros: `pesquisa/revisao-integrada/` (`LEIA-ME.md`).

#### 1. Contexto global × leitura parcial — defeito corrigido

- **Defeito encontrado:**
  - na página História, aceitar uma leitura que trazia contexto aceitava também o contexto, sem caixa para
    desmarcar;
  - o contexto aceito era trocado **inteiro**: um campo ausente na leitura nova (premissa, conflito…) sumia;
  - uma leitura de poucas cenas trocava a sinopse da história inteira por uma mais estreita.
- **Agora** (`narrative/context_merge.py`, migração `0018_contexto_por_mudanca.sql`; na cópia e no banco real, com
  backup automático `studio-v17-20261003T010408Z.sqlite3`):
  - campo ausente ou vazio na leitura = **não informado**: o contexto aceito fica;
  - **remover** só por pedido explícito da leitura (`context.remove`, `context.remove_characters`);
  - o aceite é **por mudança**:
    - acréscimos começam marcados;
    - substituições e remoções começam **desmarcadas**, com "Aceito hoje" × "Proposto no lugar";
    - personagens se juntam pelo nome; acontecimentos e dúvidas novos vão para o fim da lista;
  - o cartão diz se a leitura é **parcial** ("o pacote L-… cobre 2 de 41 cenas") e lista o que fica por não ser
    informado;
  - "Decidir o contexto junto com as cenas" pode ser desmarcado para deixar o contexto para depois;
  - se o contexto aceito mudou entre abrir e aceitar, nada é aplicado (409);
  - sem a lista de mudanças (chamada antiga ou MCP), o aceite aplica só os acréscimos;
  - o resultado gravado é o contexto **resultante**, com as mudanças aplicadas e recusadas e quem decidiu;
  - aceites antigos continuam valendo como antes ("contexto inteiro (antes da revisão por mudança)").
- **Instruções ao Claude:** a regra 10 do pacote e a descrição do MCP dizem que o contexto é da história inteira, que
  campo ausente = não informado e como propor remoção.

#### 2. Versão antiga pela interface — validado na cópia; conferida também no aceite

- **O que faltava:**
  - a versão só era conferida na importação, e o aceite não pedia nada;
  - mudança feita **depois** da importação não aparecia.
- **Agora:**
  - a conferência também acontece ao abrir e ao aceitar;
  - o aviso diz o campo que mudou ("a cena 07 mudou (revisão 2 → 3: início)");
  - a cena que mudou ganha a marca "mudou depois do pacote" e o link "ver a cena atual";
  - aceitá-la exige confirmação ("Aceitar mesmo assim"); sem ela, o backend recusa
    (`old_version_confirmation_required`);
  - o histórico registra a confirmação.
- **Percurso na cópia, só pela interface** (`r1b_baixar.cjs`, `r2_limite.cjs`, `r3_importar.cjs`):
  1. Pacote `L-ae80bf` (cenas 06 e 07) montado e baixado na História.
  2. Resposta montada antes da mudança (`resposta-teste-L-ae80bf.json`, arquivo de teste com contexto estreito de
     propósito; **não é leitura do Claude**).
  3. Estúdio: limite 06/07 levado ao corte (38,00 s) e salvo, só na cópia.
  4. A lista de pacotes mostrou "Mudou desde a exportação: a cena 07 mudou (revisão 2 → 3: início); a cena 06 mudou
     (revisão 2 → 3: fim)".
  5. Importar: "Baseada em versão antiga…" e marca nas duas cenas. Contexto: sinopse e a ficha da Mãe como
     substituição desmarcada; 1 acontecimento e 1 dúvida como acréscimo; premissa, conflito e estrutura "não
     informados (ficam)".
  6. Aceitar só a cena 07 abriu a confirmação. **Cancelar não mudou nada** (conferido pela API). "Aceitar mesmo
     assim" aceitou a cena 07.
  7. **Contexto depois do aceite:** sinopse, premissa, conflito e Mãe iguais; acontecimentos 6 → 7; dúvidas 3 → 4.
  8. **Histórico:** "contexto: 2 mudança(s) aplicada(s), 2 recusada(s); 1 bloco(s). Cena(s) que mudaram depois do
     pacote aceitas com confirmação."
  - Capturas 50–56.

#### 3. Frame da transição 06/07 — limite deslocado do corte, não erro de seleção nem transição gradual

- **Evidência:**
  - a análise detectou um **corte seco em 38,000 s** (pontuação 0,30); conferido com FFmpeg quadro a quadro:
    0,51 em 38,000 s e < 0,014 em todos os outros quadros de 37,3 a 38,4 s (`transicao-06-07/`);
  - como o corte cai dentro da fala "Anda logo." (37,78–38,78 s), a regra da análise levou o limite **0,40 s para
    antes**, ao intervalo entre falas (37,42–37,78 s): **37,60 s**;
  - o frame de 37,733 s fica nesse trecho e mostra o plano da caixa de presente (cena 06);
  - o áudio da cena 07 começa 0,22 s antes da imagem (corte em J).
- **É sistemático:** 14 das 41 cenas têm limite deslocado do próprio corte (03, 04, 06, 07, 08, 11, 14, 15, 19, 21,
  24, 29, 32, 40).
- **Feito, sem mover nada:**
  - **Estúdio → Ajustar início e fim:**
    - painel "Corte de imagem × limite": corte, deslocamento e motivo, frames do trecho, "Ir ao corte", "Ver o
      trecho" e "Usar o corte como limite (ainda não salva)";
    - na tira, o frame do trecho ganha a marca "plano do bloco 06";
    - salvar continua sendo o botão de sempre, com os efeitos (aprovação e prompt desatualizados, fala que passa a
      atravessar o limite).
  - **Pacote de análise:** `limites_e_cortes` e `frames_de_outro_plano` em `blocos.json`, `outro_plano` no frame
    (`pacote.json`) e a regra 11 das instruções.
  - Na instância real o bloco 07 continua na revisão 2, começando em 37,60 s (capturas 67–68, só leitura).
- **Decisão sua:**
  - **manter 37,60 s:** a fala fica inteira na 07, com 0,4 s de imagem da 06;
  - **ou levar a 38,00 s:** a imagem fica certa, mas "Anda logo." atravessa o limite e o prompt passa a mostrá-la em
    0,00–0,78 s, perdendo os 0,22 s iniciais.

#### 4. Percurso integrado (cópia, cena 07) — bloqueios, informação perdida, decisões

Percurso pela interface na cópia (`r4_percurso.cjs`, `r5_prompt_conjunto_pacote.cjs`,
`r6_atualizar_aprovar_pacote.cjs`):

1. História → Levar para a Biblioteca: bloqueado (B1).
2. Propor prompts pela leitura (cena 07).
3. Prompts: aceitar a proposta.
4. Revisão em conjunto: aprovou a cena; o prompt ficou de fora até "Usar as versões atuais e manter o texto".
5. Novo conjunto aprovou o prompt (revisão 8).
6. Produção: pacote `cfbc0e` (Omni). O texto de `AL-cfbc0e-B07.txt` traz a leitura nova, as referências
   PARCIAIS, "Consistência visual não validada" e o aviso de duração.

- **Bloqueios:**
  - **B1:** "Levar para a Biblioteca" fica com "Aplicar" desligado. A resposta usa **exatamente** os nomes da
    Biblioteca, como o pacote pede ("Luna (rosa negra)"), e mesmo assim 4 itens ficam em "Escolha…" (100% igual
    conta como "nome parecido"). A mesma personagem aparece duas vezes, uma por nome usado nas leituras ("rosa
    negra (Luna)" e "Luna (rosa negra)").
  - **B2:** mudar o limite exige três passos para o prompt voltar ao pacote: aceitar a proposta, "usar as versões
    atuais" e aprovar. É o esperado, mas o "Próximo passo" só mostra um passo por vez.
- **Informação perdida ou desalinhada:**
  - **I1 — corrigido:** a "duração planejada" do prompt (10,22 s, campo de direção) aparecia como "A cena tem
    10,22 s", mesmo com a cena em 9,82 s depois do limite. Prompts e pacote agora dizem: "10,22 s é a duração
    planejada neste prompt; a cena no Estúdio tem agora 9,82 s (o limite mudou depois)". O campo não é mudado
    sozinho.
  - **I2 — corrigido:** a Continuidade do prompt 07 manteve o texto antigo ("Sala da casa… a identidade (cabeça,
    rosto, cores)"). O estúdio tratava a Continuidade escrita pela **própria** proposta pela leitura como "editada
    pela direção" e nunca a refazia. Agora só edição humana ou proposta de agente congelam o campo (regressão em
    `test_prompts_pela_leitura.py`). O prompt 07 **real** ainda tem o texto antigo: a próxima "Propor prompts pelas
    leituras aceitas" o propõe de novo, sem aplicar sozinha.
  - **I3 — corrigido:** o aviso "Proponha de novo pela leitura" aparecia mesmo com a proposta pela leitura nova já
    pendente. Agora diz que ela está ali, aguardando decisão.
  - **I4 — aberto:** com o limite em 38,00 s, "Anda logo." vai ao prompt como 0,00–0,78 s; o começo 0,22 s antes da
    cena não aparece.
  - **I5 — aberto:** "Incertezas da leitura" leva ao texto do Flow notas que só servem para a análise ("o frame de
    37,73 s ainda é o plano…").
- **Decisões que pedem clareza na interface (suas):**
  - **D1:** nome **idêntico** ao da Biblioteca deve contar como "parecido" e exigir escolha?
  - **D2:** aprovar prompt com duração planejada diferente da cena deve ser bloqueado ou só avisado (hoje: aviso)?
  - **D3:** o que das incertezas da leitura vai ao texto do Flow?
  - **D4:** 17 propostas de prompt pendentes acumuladas nas cenas 01–08: decidir em lote ou descartar as antigas?
  - **D5:** o limite 06/07 (item 3).

#### Testado

- **Backend:** 578 passaram, 1 pulado, 1 xfail.
  - Novos: `test_contexto_por_mudanca.py` (3); em `test_pacote_analise.py`, versão conferida no aceite, mudança
    depois da importação e frame de outro plano; duração planejada × cena; aviso com proposta pendente; Continuidade
    da proposta do modelo.
  - Os 11 testes de CDP/assíncronos precisam do extra `dev`/`cdp`, que não está no venv. Rodaram com os pacotes numa
    pasta temporária (`PYTHONPATH`), sem mexer no venv.
  - `ruff`: 30 (os mesmos).
- **Interface:** 155 passaram (contexto por mudança, confirmação de versão antiga, evidência do corte e "plano do
  bloco"). Typecheck e build limpos.
- **Pela interface:** os itens 2 e 4 acima, na cópia. Conferência só de leitura na instância real.

#### Intervenções fora da interface

- **Cópia:**
  - cópia dos dados (API de backup do SQLite) e instância 8797;
  - o arquivo de resposta de teste foi montado por script a partir da resposta da 2.3;
  - leituras pela API para conferir.
- **Real:**
  - reinício das instâncias 8742 (`start.ps1 -SemNavegador`, que aplicou a 0018 com backup) e 8799 (agente), porque
    o `frontend/dist` novo já estava sendo servido;
  - depois, só leitura.

#### O que continua pendente (não fechado artificialmente)

- **Teste às cegas** numa conversa nova do Claude: **não feito**. As respostas desta sessão são minhas ou arquivos de
  teste.
- Revisão da leitura `L-d0db5b` (pendente).
- Limite 06/07 (decisão sua).
- B1 e D1–D4.
- Imagens "Moça", divisão da cena 07, prompts 04/05 e cenas com título novo (como antes).
- O pacote `L-ae80bf` e as aprovações da cópia **não existem** no banco real.

#### Roteiro curto para experimentar (instância 8742)

1. **Estúdio → cena 07 → Ajustar início e fim:**
   - leia "Corte de imagem × limite" e use "Ver o trecho";
   - decida manter 37,60 s ou "Usar o corte como limite" + "Salvar limites".
2. **História → Pacote de análise:**
   - monte um pacote com 2–3 cenas (por exemplo 06–08) e baixe;
   - em `blocos.json`, a cena 07 traz `limites_e_cortes`.
3. **Teste às cegas:**
   - conversa nova do Claude, anexe o zip e peça "Siga INSTRUCOES-PARA-O-CLAUDE.md e devolva a leitura em JSON";
   - importe a resposta e confira o cartão: cobertura, marcas de versão e, se vier contexto, "Contexto da história:
     o que esta leitura mudaria", com as substituições desmarcadas.
   - Para ver a confirmação de versão antiga, mude algo da cena (passo 1, por exemplo) **entre** exportar e
     importar.
4. **Leitura `L-d0db5b`:** aceite as cenas que estiverem certas, ou descarte. Ela não traz contexto: o contexto da
   história não muda.

### Bloqueios da revisão integrada — D1 a D5 (03/10/2026, madrugada)

Pedido: resolver os bloqueios da revisão integrada com as orientações D1–D5 do usuário.

Critério de conclusão:
- nenhuma informação de fala perdida;
- nenhuma nota técnica indevida no prompt;
- nenhuma escolha repetida para vínculos já confirmados.

Os testes que mudam dados foram feitos na **cópia de ensaio** (`pesquisa/revisao-integrada/copia-dados`, porta 8797,
instância do agente). No projeto real:
- só houve leitura e o reinício das instâncias;
- o limite 06/07 continua em 37,60 s e os 14 limites não foram movidos;
- a leitura `L-d0db5b` segue pendente;
- nada foi gerado no Flow;
- piloto e Colab não foram tocados.

Migração `0019_bloqueios_da_revisao.sql`: na cópia e no banco real, com backup automático
`studio-v18-20261003T015151Z.sqlite3`.

#### D1 — Biblioteca: vínculo confirmado sem escolha repetida

- **Reaproveitado sem pedir escolha:**
  - a ligação lembrada de uma aplicação anterior;
  - o item parecido que **já está vinculado à mesma cena** (vínculo confirmado antes, na aplicação ou no "Onde
    aparece"). Aparece como "vínculo já confirmado nesta cena".
- **Nome idêntico sozinho não basta:**
  - **único candidato** do mesmo tipo vem **pré-selecionado** na revisão em lote, com "pré-selecionado — confira" e o
    aviso de que nome parecido não prova identidade;
  - **dois ou mais** continuam em "Escolha…", e aplicar sem escolher é recusado.
- Fichas nunca são alteradas.
- **Na cópia, pela interface:** 0 de 16 itens em "Escolha…". Alba, Luna, Mãe e Pai (nomes iguais aos da Biblioteca)
  apareceram como "vínculo já confirmado". Aplicar: 14 reaproveitados, nada criado, nenhum vínculo novo e nenhuma
  ficha mudada.

#### D2 — Duração planejada × cena

- A duração planejada (direção) pode diferir da cena com **decisão explícita**:
  - "adaptar o ritmo" ou "dividir a cena" (a divisão é feita no Estúdio);
  - ou "Usar a duração da cena" (nova revisão, aprovar de novo).
- A decisão vale para os **dois valores exatos**: mudou um deles, pede decisão nova.
- Fica registrada com quem decidiu (`prompt_duration_decisions`, histórico).
- **Exportação:**
  - divergência sem decisão → nada é exportado (`duration_decision_required`);
  - a Produção lista as cenas e pede a estratégia de cada uma, ou "resolver em Prompts";
  - a estratégia confirmada vai para o item do pacote e para o manifesto.
- Nada é cortado nem acelerado, e a duração confirmada (8 s) não virou máximo.
- O aviso de duração passou de "A cena tem X s" para "A duração planejada é X s", e os valores da divergência
  aparecem em milésimos (10,225 × 9,825 s). Antes, a interface e o servidor arredondavam diferente.
- **Na cópia, pela interface (cena 07: planejada 10,225 s × cena 9,825 s):**
  - Prompts mostrou as três opções; o "Próximo passo" pediu "Decida a duração antes de exportar";
  - exportar sem decisão foi recusado sem criar pacote;
  - com "dividir": pacote `b51c73`, decisão registrada pelo agente;
  - a exportação seguinte (`7fd281`) não pediu de novo.

#### D3 — Só direção no texto de geração; dúvidas decididas antes de aprovar

- **A proposta pela leitura escreve Ação e Falas sem:**
  - a legenda "(visto = nos frames…)";
  - as marcas visto/dito/inferido e a certeza;
  - "Incertezas da leitura" e a nota de locutor.
  - A base de cada trecho continua na página História e no pacote de análise.
- **Dúvidas essenciais** (locutor ausente ou incerto, identidade ou ação com certeza baixa, dúvida livre da leitura):
  - aparecem em "Dúvidas da leitura" na página Prompts e **bloqueiam a aprovação** até "Resolvi no texto" ou "Assumir
    como está";
  - a decisão fica registrada com quem decidiu (`prompt_doubt_decisions`);
  - leitura nova pede decisão nova;
  - a dúvida livre que cita uma fala já com dúvida de locutor não pede decisão duas vezes.
- **Notas técnicas** (frames, cortes, análise, qualidade) ficam em "Notas técnicas da leitura (só revisão)".
- **Texto antigo com marcas da análise:**
  - não aprova (bloqueio "Notas da análise no texto");
  - a exportação deixa a cena de fora com o motivo;
  - o "Próximo passo" leva a "Propor de novo pela leitura".
- **Origem do frame na Composição** ("frame observado no vídeo original em 42,73 s (bloco 07)"):
  - o modelo novo diz só "use a imagem de enquadramento anexada só como referência de composição…";
  - nos prompts antigos, Prompts oferece "Tirar a origem do frame da Composição" (nova revisão, aprovar de novo);
  - nada muda sozinho.
- **Na cópia, cena 07:**
  - a proposta nova veio sem marcas;
  - 2 dúvidas (locutor de "Ela nasceu para servir.") assumidas pela tela;
  - origem tirada por um clique;
  - `AL-7fd281-B07.txt` sem nenhuma nota técnica nem de origem, e **byte a byte a revisão 10 aprovada**.

#### D4 — Propostas superadas

- Proposta pendente fica **superada** quando uma mais nova do mesmo prompt (pendente ou aceita) propõe todos os campos
  dela.
- Fica no histórico, marcada ("N proposta(s) anterior(es) superada(s) pela atual — sem decisão pendente"), e não pode
  ser aceita (`proposal_superseded`).
- A contagem e o aviso de Prompts mostram só a **proposta atual** de cada cena. Nada é aplicado sozinho.
- A 0019 marcou as antigas. **No projeto real:** de 14 pendentes da novela, 7 superadas, 7 atuais (uma por cena). O
  piloto não tinha propostas acumuladas.

#### D5 — Fala que atravessa o limite (corte 06/07 em 38,00 s, só na cópia)

- **Representação:**
  - o texto e o intervalo originais não mudam;
  - para gerar, a fala tem um bloco **dono**, o que tem a maior parte dela.
- **Prompt da cena dona:** fala inteira com o tempo na cena e a relação com o limite, por exemplo:
  `Pai (rosa vermelha): “Anda logo.” (0,00–0,78 s nesta cena; a voz entra 0,22 s antes do início desta cena, sobre o fim
  da cena 06)`.
- **Prompt da outra cena:** só a instrução `Sem fala gerada no fim desta cena (0,22 s): “Anda logo.” é gerada na cena
  07, onde fica a maior parte dela.`, para não sair duas vezes.
- **Montagem:**
  - legenda: uma vez só, no tempo original;
  - aviso por fala que atravessa o limite, com o texto completo e a parte em cada bloco;
  - falas que passam o limite por menos de 0,1 s (ajuste fino dos tempos) vão num aviso só.
- **Prévia de bloco isolado:** explica antes e depois de montar, por exemplo "A fala “Anda logo.” (37,78–38,78 s)
  começa 0,22 s antes deste trecho: com o áudio original, a prévia isolada a mostra cortada no começo".
- **Estúdio → Ajustar início e fim:** a fala diz para qual bloco vai na geração.
- **Na cópia, pela interface:**
  - proposta da cena 07 com "Anda logo." inteira e os 0,22 s;
  - proposta da cena 06 só com a instrução de não gerá-la;
  - prévia isolada do bloco 07 montada com FFmpeg real, com a explicação;
  - Montagem: 15 avisos de fala que atravessa o limite (≥ 0,1 s) e 1 aviso com as 8 de menos de 0,1 s.

#### Percurso História → Biblioteca → proposta → revisão agrupada → exportação (cópia)

Roteiros `r7_historia_biblioteca.cjs`, `r8_prompts_07.cjs`, `r9_conjunto_exportar_previa.cjs` e
`r10_origem_exportar.cjs` (saídas `r7`–`r10_saida.txt`; capturas 70–81):

1. Levar para a Biblioteca sem escolha repetida.
2. Propor prompts.
3. Proposta atual da cena 07 aceita.
4. Dúvidas decididas.
5. Revisão em conjunto.
6. Exportação: pediu a estratégia de duração.
7. Prévia isolada.
8. Origem tirada, nova aprovação, exportação sem pedir a decisão de novo.

Achados no percurso e corrigidos na hora:
- o painel de revisão em conjunto não recarregava depois de decidir as dúvidas;
- duração com arredondamento diferente entre interface e servidor;
- dúvida contada duas vezes;
- rótulo "continuity" sem tradução;
- avisos repetidos para falas que passam o limite por centésimos;
- concordância "o bloco 17, o bloco 19 não a gera".

#### Testado

- **Backend:** 583 passaram, 1 pulado, 1 xfail.
  - Novos: `test_bloqueios_revisao.py` (3); D1, D2 e D3 nos testes da leitura, da Biblioteca e de pendências.
  - Rodados com FFmpeg do Chocolatey e os extras `dev`/`cdp` numa pasta temporária. `ruff`: 30 (os mesmos).
- **Interface:** 162 passaram (`bloqueios.test.tsx`, 7 novos). Typecheck e build limpos.
- **Pela interface na cópia:** o percurso acima. **No projeto real:** só leitura.

#### Projeto real depois desta rodada (só leitura)

- **Prompts:** 7 propostas atuais (uma por cena 01–06, 08) e 7 superadas no histórico.
- **Prévia da Biblioteca:** 0 itens em "Escolha…".
- **Prompt 07 (revisão 6, aprovado):** acusa as marcas antigas no texto e 1 dúvida. Para voltar ao pacote: "Propor
  prompts pelas leituras aceitas", aceitar a proposta, decidir as dúvidas, tirar a origem do frame e aprovar.
- **Prompts com a origem do frame na Composição:** 01–03, 06, 07 e 08 (botão em Prompts).
- **Prompt 05:** planejado 8,00 s × cena 8,04 s, que pede decisão de duração na exportação.

#### Pendente

- **Teste às cegas** do pacote numa conversa nova do Claude (validação separada; não feita).
- **Decisões de direção na novela real:**
  - o limite 06/07 (manter 37,60 s ou levar a 38,00 s pelo Estúdio);
  - as propostas atuais por cena;
  - o prompt 07;
  - as imagens "Moça";
  - os prompts 04/05.
- **Prévia de trecho no modo adaptação:** a voz da fala dona entra no começo do clipe do dono, sem os 0,22 s de
  antecipação. A montagem não desloca o áudio gerado; o prompt e o aviso dizem isso.

### Teste às cegas da 2.3 — preparação (03/10/2026)

- **Pacote `L-b9aa53`** das cenas 06–08 da novela de ensaio, montado e baixado **pela interface** (página História,
  instância do agente): `pesquisa/teste-as-cegas/analise-novela-ensaio-tecnico-L-b9aa53.zip` (1,2 MB; 16 frames,
  15 falas).
- **Conferido no zip:**
  - 16 frames com SHA-256 iguais;
  - 15 falas com texto completo e intervalo original. "Ninguém jamais viu o novo rei." aparece ligada às cenas 07 e
    08; "Você acha que o rei vai gostar de mim?" traz o intervalo inteiro até 60,19 s, depois do fim da cena 08;
  - cada cena com `limites_e_cortes` (corte de imagem em 28,00, 38,00 e 48,00 s);
  - o frame de 37,73 s marcado `outro_plano` ("provavelmente ainda o plano da cena 06");
  - Biblioteca, leituras e contexto aceitos (`09f7887a`), instruções (regras 10 e 11), modelo e esquema da resposta.
- **Sem resposta:** nenhuma resposta foi produzida nesta sessão; nada importado nem aceito. Roteiro do usuário (mensagem
  para a conversa nova, onde salvar `resposta-L-b9aa53.json`, importar e conferir): `pesquisa/teste-as-cegas/ROTEIRO.md`.
- **Cenas 06–08 no projeto real:** revisão 2 cada, limite 06/07 em 37,60 s (a fala "Anda logo." cabe inteira na 07).
  Não mudar essas cenas entre exportar e importar.
- **Limitação registrada:**
  - a antecipação de áudio de 0,22 s (corte em J 06/07) é **conservada como informação** no prompt ("a voz entra 0,22 s
    antes do início desta cena"), mas **não é reproduzida no vídeo** no modo adaptação;
  - a montagem põe o áudio gerado no começo do clipe da cena dona, sem deslocá-lo para antes do corte;
  - conservar a informação não equivale a reproduzi-la. Reproduzir exigiria a montagem deslocar o áudio gerado sobre o
    fim da cena anterior (não implementado; decisão de produto pendente).
- Nenhuma mudança de produto, geração ou push nesta tarefa.

### Teste às cegas da 2.3 — resultado e correções (03/10/2026)

**Resultado do teste.**
- Resposta `resposta-L-b9aa53.json` (Claude, só com os arquivos do pacote) importada **pela interface** na instância
  do agente (8799): proposta `029c261c`, "por arquivo, resposta ao pacote L-b9aa53", **3 de 3 cenas**.
- Nenhum aviso de versão antiga; o contexto `null` preservou o contexto aceito. A cena 07 não usou o frame de 37,73 s,
  e os locutores ficaram todos como "inferido".
- Relatório e capturas: `pesquisa/teste-as-cegas/importacao-L-b9aa53/RESULTADO.md`.
- **Não aceita:** `029c261c` continua pendente no projeto real, assim como `6d1bf9e9` (`L-d0db5b`).

**Achados corrigidos.** Cada um foi reproduzido antes da correção: teste vermelho e percurso pela interface com o
código antigo (`e21768e`, worktree na 8796, cópia dos dados).

1. **Prévia da Biblioteca com grafias separadas.**
   - Antes: "Alba (rosa imperial branca)" e "rosa branca (Alba)" (o mesmo valia para Luna, Pai e Mãe) apareciam em
     duas linhas cada, embora apontassem para a mesma ficha. Eram 20 linhas na prévia.
   - Agora: grafias que apontam para a mesma ficha **por vínculo confirmado** (ligação lembrada ou ficha já vinculada à
     cena) viram **uma linha**. A seção "Lida como N grafias" mostra, por grafia, as cenas, as aparências e quantos
     frames. A prévia caiu para 16 linhas.
   - Ao aplicar, cada grafia fica lembrada na mesma ficha (`narrative_library_map` por chave), então repetir não separa
     as linhas nem duplica fichas.
   - O único candidato pré-selecionado e o "Escolha…" **não** são agrupados, para a dúvida não sumir dentro do grupo.
2. **Frame de outro plano sem aviso.**
   - Antes: uma resposta que usava como "visto" na cena 07 o frame de 37,73 s (marcado no pacote como "provavelmente
     ainda o plano da cena 06") era recebida sem nenhum sinal.
   - Agora: `other_shot_evidence` na proposta, calculado da foto do pacote, lista a afirmação, o campo como a tela
     mostra, a base, o frame, o instante e a marca.
   - O cartão mostra "Frame provavelmente de outro plano", e a miniatura vem marcada com "outro plano?".
   - **Aviso, não recusa:** o texto diz que a marca é provável, não certa, e que a afirmação pode estar certa se
     descrever a transição. Aceitar continua possível.
   - Vale também para propostas já importadas, porque o cálculo é feito na leitura e não na importação.
3. **Contador da História preso em "0 aguardando".**
   - Antes: contava só as cenas *sem* leitura aceita, então leituras novas de cenas já lidas não apareciam.
   - Agora: o cabeçalho diz "N leitura(s) aguardando decisão (cenas …)". A API ganhou `coverage.leituras_aguardando` e
     `coverage.blocos_aguardando`; `pendentes` mantém o sentido antigo.
   - Conferido pela interface na cópia:
     - 2 no início;
     - 3 depois de importar;
     - 2 depois de descartar;
     - 1 depois de aceitar.
   - No projeto real, só leitura: "2 leituras aguardando decisão (cenas 01–08)".
4. **"vassoura" pré-selecionada como "Vassoura e balde".**
   - Antes: era o único candidato do mesmo tipo e vinha pré-selecionado, o que poria na cena 06 um balde (e uma xícara
     de chá) que ela não mostra.
   - Agora: quando a ficha sugerida traz **no nome** algo que a leitura não cita, a linha fica em "Escolha…". A seção
     "Diferença para decidir" mostra "traz no nome “balde”…" e o que a identidade descreve a mais ("xícara, chá").
   - Aplicar sem escolher é recusado. A ficha aprovada nunca é alterada.
   - Nome igual ("balde de lata" × "Balde de lata") continua pré-selecionado.

**Testes.**
- Backend: `tests/test_achados_teste_cegas.py`, com 6 testes que falharam antes da correção.
- Interface: `tests/achados-cegas.test.tsx`, com 6 testes, 5 deles vermelhos antes da correção.
- Asserções antigas do contador ajustadas em `test_leitura_narrativa.py` e `story.test.tsx`.
- Suítes: backend **588 passaram**, com 1 falha de ambiente (Playwright Python ausente no venv; ver abaixo); interface
  **168 passaram**; `tsc --noEmit` e `vite build` sem erro.
- As 11 falhas por `pytest-asyncio` ausente no venv passam com o pacote instalado numa pasta temporária, como manda a
  regra de não instalar no venv.

**Validação pela interface (cópias dos dados).**
- Roteiro `pesquisa/teste-as-cegas/correcoes-L-b9aa53/validar.cjs`, as mesmas ações com o código antigo (8796) e o novo
  (8797).
- Resposta de ensaio: `resposta-ensaio-frame-outro-plano.json` usa de propósito o frame de 37,73 s.
- Só na cópia do código novo, a prévia foi aplicada com "vassoura" decidida como item novo:
  - 4 rascunhos (tiara, penteadeira, vaso de rosas, vassoura);
  - as 10 fichas existentes com nome, identidade, estado e revisão iguais;
  - "Vassoura e balde" ainda vinculada só à cena 07;
  - nenhum nome repetido.
- Logs `validar-antes.log`, `validar-depois.log` e `validar-aplicar.log`; capturas em `capturas/` (`antes-*`, `depois-*`
  e `real-contador-somente-leitura.png`).

**Projeto real.**
- Propostas, status, documentos, leituras aceitas, contexto e Biblioteca (10 fichas) iguais aos de antes das
  correções (comparação dos JSON).
- A 8799 foi reiniciada com o código novo, porque o `frontend/dist` foi reconstruído.

**Permanece pendente.**
- ~~O aviso só valia para respostas a pacote~~ — unificado pelo corte visual (pacote, MCP, arquivo e leitura
  aceita) na [conclusão da rodada](#conclusão-da-rodada-de-leitura-narrativa-03102026).
- A diferença de nome só pede decisão no caso do único candidato. Com dois ou mais candidatos, a linha já fica em
  "Escolha…", e a diferença aparece para o primeiro.
- ~~Decidir as leituras pendentes `029c261c` e `6d1bf9e9`~~ — feito na conclusão da rodada (aceite, revisão
  01–05 e descarte com motivo).
- ~~Ambiente: o venv não tem `pytest-asyncio` nem o Playwright para Python~~ — regularizado na
  [conclusão da rodada](#conclusão-da-rodada-de-leitura-narrativa-03102026) pelo `requirements-dev.lock`.

### Esteira por cena — História → Biblioteca → Prompts → Produção (03/10/2026) — ENTREGUE

**Situação: entregue** (`9791637`). O que foi e o que não foi validado:

| | Situação |
| --- | --- |
| Percurso pela interface, da leitura aceita ao pacote (cenas 06–08 do projeto de ensaio, agente por delegação) | **Validado pela interface** e conferido nos dados (títulos, vassoura, vínculos de aparências, duração planejada, texto exportado byte a byte, sem aprovação repetida, ator registrado) |
| Testes automatizados (backend 600, interface 175) | **Executados, passaram** |
| Etapa "vídeo gerado e validado" | **Não validada com mídia real**: só com dado simulado nos testes; nenhum vídeo deste projeto foi gerado |
| Geração no Flow das cenas 06–08 | **Não feita** (fora desta entrega; decisão e créditos do usuário) |
| Qualidade audiovisual (identidade, atuação e emoção, fala em português, sincronia, duração real do clipe, ruído) | **Não validada**: nada foi gerado |
| Referências de identidade das aparências "Menina", "Moça" e "Moça de vestido de gala" | **Ausentes**: os pacotes vão "parciais", só pelo texto; consistência visual não validada |
| Cenas acima de 8 s (9,81 s, 10,22 s, 10,18 s) | **Não confirmado que caibam** num clipe; dividir é decisão de direção |

**Dois pacotes para 06–08 (`815b43` + `797ed4`): consequência da execução, com impacto de uso.**
- `815b43` saiu completo (B06, B07, B08). A correção do Estilo depois da exportação deixou B06/B08 desatualizados
  nele, e a esteira reexportou só as cenas sem pacote atual (`797ed4`).
- **Não há risco de integridade:** vídeo gerado de item desatualizado é recusado na aprovação (`stale_result`).
- **Prejudica o uso:**
  - o trecho fica em dois zips;
  - o mais antigo ainda traz B06/B08 com o texto superado, o que pode gastar crédito à toa.
- **Correção proposta (pequena, junto da próxima entrega):** opção "um pacote só com as cenas do trecho" na exportação
  da esteira (reexporta também a cena que já tem pacote atual). Em Produção, o pacote cujos itens foram todos
  substituídos aparece como "substituído por …".

**O que é.** A página **Esteira** (`#/projeto/{id}/esteira`, primeira aba depois do Estúdio) é uma visão por cena das
seis etapas: Leitura, Título, Biblioteca, Prompt, Aprovação e Produção. Cada etapa aparece como em dia, pronta para
executar, falta escolher, bloqueada, fora do estúdio ou aguarda a etapa anterior. A cena mostra o bloqueio concreto e a
próxima ação. Também lista as referências ausentes, a duração acima da confirmada, frames de outro plano, dúvidas e
versões desatualizadas, cada etapa com link para a página que a faz à mão.
- **Lote:** executa a **próxima ação** das cenas marcadas e mostra antes o resumo do que vai aplicar. O servidor confere
  se a ação ainda é a do resumo; se mudou, a cena fica de fora com o motivo.
- **Uma ação por cena por execução:** nada é encadeado sem ser mostrado antes.
- **Mecanismos reaproveitados:** títulos pela leitura, prévia da Biblioteca (agora também **só nas cenas escolhidas**,
  com `block_ids`), proposta pela leitura (as propostas de leitura antiga da cena são descartadas como superadas),
  aceite de proposta, atualização para as versões atuais, decisões de dúvida e de duração, revisão em conjunto e
  exportação para o Flow. Tudo o que esses mecanismos recusam continua recusado.
- **Escolhas no próprio percurso:** item parecido na Biblioteca (com a diferença), campo de direção vazio, dúvida da
  leitura e duração. O **Estilo** vem sugerido quando há um só aprovado no projeto; com mais de um, aparecem todos, com
  as cenas de cada um, e a esteira não escolhe sozinha.
- **Sem aprovação repetida:** a revisão em conjunto lista só o que não está aprovado na revisão atual.
- **Registro:** cada execução vai para `pipeline_runs` (migração **0021**) e para o histórico, com quem executou
  (usuário ou agente), as escolhas e o resultado. As decisões em si continuam nos mecanismos de sempre (aprovações com
  tipo de ator, aplicação da Biblioteca, decisões de dúvida e de duração, exportação).
- **"Pacote pronto para gerar" ≠ "vídeo gerado e validado":**
  - "pacote pronto" é a exportação atual do prompt aprovado, com o aviso "vídeo ainda não gerado";
  - "vídeo validado" só existe com um resultado importado e aprovado para a revisão atual;
  - "pacote antigo desatualizado" e "vídeo aguardando revisão" aparecem à parte.
- **Página Prompts:** a dúvida da leitura passa a mostrar a nota registrada e ganha "Rever decisão" (com nova nota). A
  decisão mais nova vale, e a anterior fica no histórico.

**Percurso validado pela interface no projeto real (agente por delegação, 8799), cenas 06–08.** Cenas 01–05 ficaram fora
do lote. Backups automáticos: `studio-v20-20261003T040118Z` antes da migração 0021.
1. **Títulos da leitura aplicados** nas três cenas (os blocos voltam para revisão).
2. **Biblioteca, só 06–08:**
   - **vassoura:** a esteira pediu a escolha na própria cena e mostrou que "Vassoura e balde" traz balde e xícara, que
     a cena 06 não mostra. Escolhido: **item novo "vassoura"**, só na cena 06. "Vassoura e balde" segue aprovada, sem
     mudança, só na 07;
   - aparência nova "Menina" da Luna na 06; Mãe vinculada à 08;
   - rascunhos tiara, penteadeira com espelho dourado e vaso de rosas.
3. **Prompts atualizados** para as versões atuais e **propostos pela leitura atual**. Na 07 isso tirou as notas técnicas
   do texto; as propostas da leitura antiga de 06 e 08 foram descartadas como superadas.
4. **Propostas aceitas e decisões gravadas no percurso:**
   - Estilo e Câmera de 06 e 08; a Câmera foi descrita pelo enquadramento visto nos frames;
   - dúvidas de locutor **assumidas**, com os locutores mantidos como inferidos;
   - as outras dúvidas decididas com a justificativa própria.
5. **Aprovação em conjunto** só do pendente: blocos, fichas novas, aparências "Menina" e "Moça de vestido de gala" e os
   três prompts, tudo pelo agente.
6. **Pacotes:** `815b43` (B07, revisão 8) e `797ed4` (B06 e B08, revisão 5), Omni, reconstrução (padrão do último
   pacote do projeto). As três cenas estão em **"Pacote pronto para gerar — vídeo ainda não gerado"**.

**Correções feitas no meio do percurso (registradas).**
- O Estilo sugerido na 1ª passada era o das cenas 04/05 ("noite chuvosa"), que os frames de 06/08 não mostram. Foi
  trocado pelo da 07 (mesma sala, sem chuva) na página Prompts e reaprovado pela esteira: só os 2 prompts, sem repetir
  outra aprovação. O produto passou a mostrar a escolha quando há mais de um estilo aprovado.
- Quatro dúvidas que não são de locutor tinham ficado com a nota de locutor. Foram revistas pela página Prompts
  ("Rever decisão") com a justificativa certa:
  - Luna criança na borda: **resolvida**, conferida nos frames e com a aparência "Menina" vinculada;
  - passagem do tempo (06 e 07): assumida;
  - penteadeira / outro cômodo: assumida.
- Na 1ª passada, o resumo da Biblioteca dizia "Vincular “Vassoura e balde” à cena" antes da escolha. O vínculo **não**
  foi feito, mas o texto agora fica neutro até a escolha.

**Conferido** (`pesquisa/esteira/verificar.py` → `verificacao.txt`):
- títulos no Estúdio iguais aos da leitura;
- aparências vinculadas iguais às da leitura em cada cena;
- prompts sem notas técnicas e sem dúvida pendente;
- texto dos pacotes **byte a byte** igual à revisão aprovada (mais o fim de linha que o pacote grava);
- duração planejada = duração da cena, e o pacote avisa "acima de 8,00 s confirmados";
- nenhuma aprovação repetida nesta rodada;
- execuções e aprovações registradas como agente.

**Testes:**
- backend: `tests/test_esteira.py` (5) e o teste de Biblioteca por cena em `tests/test_conclusao_leitura.py`;
- interface: `tests/esteira.test.tsx` (4);
- suítes: backend **600 passaram**, 1 pulado, 1 xfail, **0 falhas**; interface **175 passaram**; `tsc` e `vite build`
  sem erro; `ruff check` com os mesmos 30 apontamentos antigos.
- Capturas e logs em `pesquisa/esteira/` (`capturas/01–09` 1ª passada, `20–33` correções, `40–43` estado final).
- Nas capturas `0N-lote-resultado` da 1ª passada, o quadro mostra o resultado da rodada anterior: o roteiro navegava
  para o mesmo endereço sem recarregar. Os resultados certos estão em "Execuções da esteira" e em `verificacao.txt`.

**Limitações restantes.**
- **Duração:** 9,81 s, 10,22 s e 10,18 s, acima dos 8 s confirmados (máximo desconhecido). Os pacotes avisam, nada é
  cortado. Dividir as cenas é **decisão de direção, sua**; não foi feita.
- **Referências ausentes:** Alba "Menina", "Moça" e "Moça de vestido de gala", e Luna "Menina" e "Moça" não têm
  imagem aprovada, então vão só pelo texto ("referências parciais"). Gerar essas imagens exige o Flow, fora desta
  rodada.
- **Dois pacotes:** 06–08 estão em `797ed4` + `815b43`. A esteira só exporta as cenas sem pacote atual; um pacote único
  das três pode ser montado em Produção.
- **Validação de vídeo:** nenhum vídeo gerado. A etapa "vídeo validado" só foi testada com dados simulados nos testes
  (sem resultado real).
- **Cenas 01–05:** têm próxima ação na esteira (prévia da Biblioteca com "noite de chuva" e "bicho na janela", prompts
  04/05 desatualizados). Ficaram fora desta validação.
- **Outras 33 cenas:** sem leitura; a esteira mostra "a esteira não inventa a cena".

### Quadro inicial da cena e fila de vídeo em Frames (03/10/2026) — SÓ FLOW SIMULADO

**Decisões do usuário nesta rodada:**
- **Custos:** imagem é grátis; vídeo é pago, sempre **720p** e x1, com custo por modelo e duração (tabela abaixo).
- **Estratégia:** o vídeo de cada cena parte de um **quadro inicial aprovado**, gerado como imagem pela fila de
  imagens. O vídeo é gerado em **Frames**, com esse quadro como Início (e o final como Fim, se a cena pedir).

**Feito nos dados reais** (pela 8799, como o agente, com autorização):
- **prompts das cenas 06, 07 e 08 (revisão 7) aprovados em conjunto**, com a nota “Decisão do usuário (03/10/2026),
  registrada pelo agente” (`pesquisa\tela-fila\10-aprovar-prompts-06-08.py`). A mensagem do histórico do conjunto
  agora traz a nota.
- **Nada mais:** a imagem R02 tentativa 2 da Alba ficou de fora, de propósito, para não virar uso provisório.

**Entregue:**
- **Quadro inicial da cena** = pacote de **imagem da cena** com `frame = inicio | fim` (migração `0029`). Não é um
  cadastro paralelo.
  - **O texto:** sai do roteiro de produção aprovado. O instante vem do campo Quadro inicial ou de “Começa:” (com
    aviso); “Termina:” serve o quadro final. Vão também o cenário, quem aparece (com as ações de cada um só no
    início) e o campo Câmera como “Enquadramento”. Sem falas nem duração.
  - **O apoio:** as imagens do elenco, até o limite da imagem (3).
  - **O resultado:** volta como resultado da cena, revisado e aprovado na tela da cena. Fica fora da regra “um
    aprovado por cena”, da montagem e da contagem da Esteira.
  - **Frame de composição:** não vai ao quadro na adaptação (contaminaria). Na reconstrução, ainda não é anexado
    (limitação).
- **Fila do Flow com três origens** (`asset_runs.source`):
  - **asset:** pacote de imagens da Biblioteca;
  - **scene_image:** quadros das cenas;
  - **scene_video:** vídeo das cenas. Em **Frames** (padrão), o quadro inicial aprovado vai como **Início** e o
    final aprovado como **Fim**; em Elementos, as imagens do elenco. Sem quadro inicial aprovado, o item fica
    bloqueado.
- **Vídeo:** modelo e duração escolhidos ao criar a fila; 720p e x1 fixos. **Custo pela tabela**, mostrado antes de
  criar:

  | Modelo | Duração | Créditos |
  | --- | --- | --- |
  | Omni 1.1 Flash | 4 / 6 / 8 / 10 s | 7 / 10 / 12 / 15 |
  | Veo 3.1 Lite | 8 s | 10 |
  | Veo 3.1 Fast | 8 s | 20 |
  | Veo 3.1 Quality | 8 s | 100 |

  O rótulo do Flow (“A geração vai usar N créditos”) é conferido em três momentos: antes de iniciar, ao anexar e na
  **conferência final antes do envio**. Para essa última, a extensão relê o menu, porque o gatilho não mostra o
  modelo. Diferente → **pausa sem enviar** e a caixa é limpa. Imagem com custo lido diferente de 0 também não
  confere.
- **Contrato do MP4** (ffprobe, na importação):
  - 720×1280 (9:16) ou 1280×720 (16:9);
  - duração dentro de ±0,3 s da escolhida;
  - áudio registrado.

  O resultado aparece na fila (“contrato confere: …”). Na montagem, o padrão do vídeo da fila é **o áudio original
  da cena** (o do vídeo fica registrado).
- **Extensão `1.5.3-alterlife.8`:**
  - lê Frames/Elementos, a resolução, a duração e o modelo de vídeo;
  - anexa Início e Fim na ordem, esperando a subida de cada um (ou escolhendo a mídia já no projeto pelo espaço);
  - lê o `<video>` do editor e baixa o MP4 (`/video/`, até 15 min de espera).
- **Interface:**
  - **Fila do Flow:** escolha da origem; modelo, duração (com o custo em cada opção), Frames/Elementos e formato;
    custo por envio e total; duração planejada × clipe por cena; cenas sem quadro aprovado desabilitadas; contrato
    nos resultados.
  - **Tela da cena:**
    - seção **“Quadro inicial da cena”** (montar o pacote, “Gerar quadro inicial no Flow”, texto do pacote, avisos,
      revisão; quadro final opcional);
    - **“Gerar vídeo no Flow (Frames)”** na seção do vídeo, quando há quadro inicial aprovado e pacote de vídeo
      atual;
    - os quadros não aparecem como vídeos da cena.
  - **Biblioteca:** “Gerar no Flow” pré-marca **só os itens sem imagem gerada e aprovada** (`itens=-` quando não há
    nenhum).
- **Pasta movida:** `extensao/alterlife-flow - Copia` → `pesquisa/alterlife-flow - Copia` (fora do repositório).
- **Propostas de texto do Quadro inicial para 06–08** (não aplicadas; pedem revisão 8):
  [`quadro-inicial-propostas-06-08-2026-10-03.md`](planejamento/quadro-inicial-propostas-06-08-2026-10-03.md).

**Duração planejada das cenas 06–08 contra cada opção** (nada é cortado nem acelerado sozinho):

| Cena | Planejada | Omni 10 s (15 cr.) | Omni 8 s (12) / Veo Lite 8 s (10) | Omni 6 s (10) |
| --- | --- | --- | --- | --- |
| 06 | 9,810 s | cabe (sobram 0,19 s: cortar na montagem) | faltam 1,81 s | faltam 3,81 s |
| 07 | 10,225 s | faltam 0,225 s: completar na montagem | faltam 2,225 s | faltam 4,225 s |
| 08 | 10,175 s | faltam 0,175 s: completar na montagem | faltam 2,175 s | faltam 4,175 s |

- **Completar** = segurar o último quadro ou desacelerar ~2%, mantendo o áudio original.
- **Faltas de 2 s ou mais:** pedem dividir a cena (dois clipes) ou adaptar o ritmo. É decisão de direção.
- **Recomendação:** Omni 1.1 Flash 10 s, **45 créditos** para as três.

**Testado:**
- **Flow simulado no Edge** (`pesquisa\fila-pacotes-edge\11-testar-quadro-e-video-no-edge.cjs`, cópia na 8797):
  - **quadros da cena 07:** quadro inicial e final gerados pela fila (custo lido “0 créditos”, 3 imagens de apoio)
    e aprovados na cópia;
  - **leitura do vídeo:** Frames, Omni 1.1 Flash, 720p, 10 s, “15 créditos”;
  - **rótulo trocado para 12:** pausa sem enviar, caixa limpa (texto e espaços vazios), 0 envios;
  - **de volta a 15:** **1 envio**, Início e Fim anexados (na 1ª tentativa por arraste, um de cada vez; na 2ª, pelo
    seletor do espaço), nenhum arraste durante a subida, nenhum envio sem Início;
  - **resultado:** MP4 **720×1280, 10,00 s, com áudio**, “contrato confere”, áudio na montagem “mute” (fica o
    original), quadro fora do resultado da cena.
- **Achado e corrigido nesta rodada:** a conferência final reaproveitava a leitura guardada do menu. Com o rótulo
  mudado depois da primeira leitura, a fila pausava de novo mesmo com o Flow certo. O risco real é o oposto: trocar
  o modelo sem mudar o gatilho passaria. Agora, no vídeo, a leitura final é sempre nova (teste jsdom novo).
- **Estúdio:** **641 passaram** (1 pulado, 1 xfail conhecido).
  - **Novo `test_fila_cenas.py`:** texto do quadro; quadro → resultado da cena fora da montagem; vídeo bloqueado sem
    quadro; custo errado recusado ao iniciar, ao anexar e ao enviar; contrato do MP4.
  - **`test_pendencias_24.py` atualizado:** o Omni agora tem máximo conhecido de 10 s.
- **Interface:** **227 passaram**.
  - **Novo `fila-video.test.tsx`:** custo da tabela, duração × clipe, leitura de vídeo que não confere, cena sem
    quadro desabilitada, criação com modelo/duração, rota `itens=-`.
  - **Novo caso em `extensao-direto.test.ts`:** leitura de vídeo e leitura nova antes do envio.
  - `tsc` e build ok.
- **Migração `0029`:** ensaiada numa cópia (linhas iguais, chaves estrangeiras e integridade ok).
- **Tela numa cópia** (`pesquisa\tela-fila\04-quadro-e-video.cjs`, Edge, sem erros no console):
  - **Biblioteca:** os 4 pacotes atuais abrem a fila sem itens marcados (todos já têm imagem aprovada);
  - **cena 07:** quadros aprovados (uso provisório da cópia) e “Gerar vídeo no Flow (Frames)”; 1 vídeo na seção do
    vídeo, sem os quadros;
  - **cena 06:** “Montar o pacote do quadro inicial” criou o pacote (na cópia) com o texto do roteiro e os avisos.
    “Gerar quadro inicial no Flow” abriu a fila na origem “Quadros das cenas” com a cena marcada;
  - **fila de vídeo:** custo 15 (Omni 10 s) e 10 (Veo Lite 8 s); durações com o custo de cada uma; “faltam 0,23 s”
    e “faltam 2,23 s” para a cena 07.
  - Capturas 8–13 em `pesquisa\tela-fila\capturas\`.

**Não validado:**
- **Nenhum vídeo nem quadro foi gerado no Flow real.** O Flow simulado foi montado pela descrição do usuário (print
  `v1.png`).
- **A conferir no Flow real:**
  - os espaços Início/Fim e o seletor que abrem;
  - soltar arquivo no espaço;
  - o `<video>` do editor e o endereço `/video/`;
  - o histórico do vídeo com o texto e os quadros;
  - o tempo de geração.

**Para usar:**
- **Reinicie a 8742** (`scripts\start.ps1`): a migração `0029` roda com backup automático.
- **Recarregue a extensão** no Edge (versão `.8`).
- A instância do agente (8799) também aplica a `0029` quando for reiniciada.

**Parado antes de qualquer envio real.** O primeiro teste real sugerido:
1. o quadro inicial da cena 07 (imagem, grátis);
2. depois de você aprovar o quadro, 1 vídeo da cena 07 em Frames (Omni 10 s = 15 créditos).

### Primeiro envio 100% automático no Flow real; fila num lugar próprio; proposta da fila de vídeo (03/10/2026)

**Envio real que funcionou** (fila `7253b692`, pacote `2ba76e`, R02, extensão `1.5.3-alterlife.7`, conta de teste):
- **Sem passo manual.**
- **Leitura da caixa:** Imagem, **Nano Banana Pro**, 9:16, x1, Agente desligado; custo indicado **“0 créditos”**
  (saldo não auditado).
- **Anexo:** **reaproveitado pelo nome** (`alterlife-alba-lichia-principal-fcfb71875b.jpg`, “já no projeto”).
- **Texto e envio:** texto conferido no ProseMirror; **Enter confiável** (`chrome.debugger`) **aceito em 0,1 s**.
- **Resultado:** primeiro bloco novo em 0,15 s; conferido no histórico (texto completo e anexo) em **26,3 s**.
- **Download e importação:** JPEG **768×1376** pelo endereço do editor, importado como
  **`AL-2ba76e-R02_tentativa2.jpg`**, “a revisar”.
- **Detalhes:** [`integracao-flow-pacotes-2026-10-03.md`](planejamento/integracao-flow-pacotes-2026-10-03.md),
  seção 9.

**Fila antiga `8f2009fd` encerrada** (pela 8799, como o agente, com autorização):
- já estava concluída, com o R02 pulado por você;
- recebeu a nota “o resultado do envio feito à mão depois do ‘não aceito’ não foi localizado pela fila; nada foi
  reenviado” (ação nova **“note”** do item: só anota na tentativa e no histórico, em qualquer estado);
- nada foi reenviado.

**Rodada de interface (entregue; validada pela tela numa cópia, Edge, `pesquisa\tela-fila\`):**
- **Página própria “Fila do Flow”** (`#/projeto/<id>/fila`, aba no projeto):
  - **conexão:** extensão, versão, projeto do Flow, último sinal, pedidos de vínculo, vínculo por código e o aviso da
    faixa de depuração;
  - **a fila atual**, que saiu do fim da Biblioteca;
  - **as filas anteriores**, recolhidas;
  - rotas novas `GET /api/projects/{id}/filas-pacote` e `GET /api/filas-pacote/{id}`.
- **Indicador fixo no topo:** Flow conectado / extensão desconectada / sem extensão vinculada, o projeto do Flow e a
  fila do projeto (estado e o item a caminho). Dentro de um projeto, leva à Fila do Flow.
- **“Gerar no Flow”:**
  - no cartão de cada pacote de imagens atual, abre a fila com o pacote e os itens não desatualizados escolhidos. Criar
    continua não enviando;
  - na tela da cena, no item do elenco que precisa de imagem, se existe pacote atual com ele; senão, link para montar
    o pacote na Biblioteca.
- **Biblioteca:** pacotes antigos, substituídos ou desatualizados (substituído, ou todos os itens desatualizados ou
  levados por pacote mais novo) **recolhidos**.
- **Tela da cena:**
  - **“N variações para revisar”** quando o resultado chega;
  - **o andamento da fila do item** (“Na fila do Flow: …”, ligando o item da fila ao elenco por `entity_id`/
    `variant_id`).
- **Validação pela tela (cópia):**
  - Biblioteca com 4 pacotes à vista e 3 recolhidos;
  - “Gerar no Flow” do `2ba76e` abriu a fila com o pacote escolhido;
  - criar a fila pela tela não enviou nada;
  - indicador “extensão desconectada · fila pronta”;
  - cena 07: Alba com “1 variação para revisar” e o andamento da fila;
  - cena 06: “Gerar no Flow” da Caixa de presente (pacote criado só na cópia) abriu a fila com o item;
  - filas anteriores listadas.
- **Ressalva:** “Gerar no Flow” do cartão marca todos os itens não desatualizados do pacote, inclusive os que já têm
  resultado. Desmarque antes de criar a fila.

**Proposta, sem implementar:** fila de VÍDEO pelo mesmo caminho —
[`fila-video-flow-proposta-2026-10-03.md`](planejamento/fila-video-flow-proposta-2026-10-03.md).
- **O que falta inspecionar:** modelos, durações além de 4 s, limite de referências, custo por duração e resolução,
  onde fica o MP4 e o áudio.
- **O que você decide antes:** aprovar os prompts das cenas 06–08 e exportar o pacote de vídeo; duração por cena,
  modo, resolução, áudio e orçamento.

**Testado:**
- **Estúdio:** suíte com **638 passaram**. Inclui a nota numa fila encerrada sem reenvio e o item da fila com
  `entity_id`.
- **Interface:** **221 passaram** (novo `fila-lugar-proprio.test.tsx`: rota, indicador nos três estados, painel
  pré-escolhido); `tsc` e build ok.

### Terceiro envio real: o Flow só aceita entrada de verdade; envio por chrome.debugger (03/10/2026) — SÓ FLOW SIMULADO

**O que aconteceu no envio real** (extensão `1.5.3-alterlife.6`, fila **`8f2009fd`**, R02):
- **O que estava certo:** configurações conferidas, anexo reaproveitado pelo nome, texto conferido no ProseMirror e
  “Iniciar geração” habilitado.
- **O que o Flow ignorou:** a sequência de clique e o Enter criados pela página. A trava marcou “não aceito, nada
  enviado” corretamente.
- **O Enter do usuário:** depois disso, o usuário apertou **Enter à mão** na caixa e a geração começou. Isso confirma
  que a preparação estava certa e que **o Flow só aceita eventos de verdade (`isTrusted`)**.
- **O id da fila:** o pedido falava em `8adf3516`, mas esse envio e o Enter manual foram na fila **`8f2009fd`**
  (tentativa `13f9eb84`); a `8adf3516` já estava parada, com o item pulado.

**Registro corrigido nos dados reais** (pela 8799, como o agente, com autorização):
- **A correção:** `13f9eb84` passou de “não aceito” para **“enviado à mão pelo usuário depois do ‘não aceito’”** —
  pode ter gastado, sem “Tentar de novo”, a fila só procura o resultado (`07-corrigir-enviado-a-mao.py`). A migração
  `0028` rodou com backup automático (`studio-v27-20261003T210345Z.sqlite3`).
- **Depois:** a extensão `.6` do usuário, ainda ligada, procurou por 6 min e terminou **“incerto: 0 bloco novo na
  grade”**. O bloco gerado à mão não apareceu como novo para a extensão.
- **Causa mais provável, não confirmada:** a aba do Flow estava na página da imagem (`/edit/…`) e não na grade.
- **Estado agora:** incerto, “pode ter gastado”, só “Procurar de novo” e “Pular”; nem “Tentar de novo” nem “Nada foi
  enviado”.

**Corrigido**
- **Extensão `1.5.3-alterlife.7`:** o envio é por **entrada confiável** (`chrome.debugger`, permissão “debugger”).
  - **Como funciona:** o service worker anexa à aba só no momento, manda **Enter** no campo do comando (keyDown e keyUp,
    com o campo focado) e solta.
  - **Se não aceitar:** sem aceite e com nada mudado, **um** clique (`Input.dispatchMouseEvent`) no centro de “Iniciar
    geração”. Ainda nada → olha de novo a caixa e a grade → “não aceito”.
  - **Fora daqui:** os eventos criados pela página saíram do envio, e o clique comum no botão de enviar é recusado. As
    peças herdadas (RPC, tokens, reCAPTCHA) não são usadas.
- **Limpeza automática:** depois de “não aceito”, a extensão apaga o que ela mesma colocou na caixa, por “Apagar
  comando”.
  - Só se a caixa tem exatamente o texto do pacote e os anexos.
  - Primeiro clique comum; se o Flow ignorar, entrada confiável. Confere que esvaziou.
- **Aviso no painel:** durante o envio, o Edge mostra a faixa “começou a depurar este navegador” — não cancelar.
- **Antes de enviar de novo (proteção contra duplicar):**
  - se a tentativa anterior do item ficou “não aceito”, a extensão confere a grade desde a linha de base dela e o
    histórico de cada bloco novo;
  - pedido achado (texto completo e anexos conferem) → foi enviado à mão: **nada é reenviado**, a fila importa o
    resultado;
  - bloco ainda gerando, ou grade fora de vista → espera;
  - o estúdio recusa “conferindo a caixa” enquanto essa conferência não acontecer.
- **Grade fora de vista:** na página da mídia ou sem blocos, a extensão avisa “volte para a grade”, e esse tempo não
  conta no limite de observação.
- **Estúdio:**
  - ação **“Foi enviado à mão (procurar o resultado)”** para tentativa “não aceito”;
  - “Nada foi enviado (confirmo)” não vale para o que foi enviado à mão;
  - rota `POST /api/ponte/pacotes/tentativas/{id}/conferencia-anterior`;
  - migração `0028`.

**Testado (sem envio real)**
- **Estúdio:** 14 testes em `test_fila_pacotes.py`; suíte completa com **637 passaram**.
- **Interface:** **218 passaram**; `tsc` e build ok.
- **Edge 154 real com o Flow simulado que só aceita `isTrusted`** (`08-testar-envio-confiavel-no-edge.cjs`):
  - **A, só Enter de verdade:** enviado pelo Enter do `chrome.debugger`;
  - **B, só clique de verdade:** o Enter não enviou, o clique do `chrome.debugger` enviou;
  - **C, nada aceito:** “não aceito”, sem gasto possível. A caixa foi limpa: o clique comum em “Apagar comando” foi
    ignorado e o de verdade limpou;
  - **D, envio à mão depois do “não aceito” e então Iniciar:** a fila achou o pedido na grade e importou. **Um único
    envio no Flow (o da pessoa)**, sem tentativa 2;
  - **E, “não aceito” sem envio à mão e então Iniciar:** a conferência não achou nada e a fila enviou;
  - em todas: zero eventos não confiáveis no envio, zero cliques proibidos e nenhum pedido para a rede.

**Não conferido no Flow real:** se o Flow aceita o Enter e o clique do `chrome.debugger` (o Enter manual foi aceito),
como o Edge mostra a faixa de depuração, e o motivo do “0 bloco novo” da busca da `8f2009fd`.

### Segundo envio real: subida ok, clique de enviar não aceito; envio corrigido (03/10/2026) — SÓ FLOW SIMULADO

**O que aconteceu no envio real** (conta de teste, fila `8adf3516`, R02):
- **O que funcionou:** a imagem de apoio subiu por **“soltar na caixa”** (arquivo e nome certos), e o texto entrou.
- **Onde parou:** o clique em “Iniciar geração” (20:25:58Z) não foi aceito. A caixa não esvaziou e não apareceu bloco
  novo (`14.png`).
- **Como a fila ficou:** “gerando”, com “pode ter gastado”; depois de 6 min de observação, “incerto”.
- **Causa provável:** `el.click()` simples. A ELTON FLOW original clicava com a sequência completa de ponteiro e mouse.
- **Por que você precisou criar outra fila:** na fila anterior, “Iniciar” foi clicado sem “Tentar de novo”. O único
  item estava “terminado”, a fila não achou nada para enviar e **se deu por concluída** (20:25:02). Depois, só dava
  para pular o item.
- **Relato do usuário:** a janela de configurações (`15.png`) abria sozinha. Era a leitura da caixa a cada 20 s: o
  gatilho não mostra formato, modo e custo, então o menu era aberto toda vez para ler.

**Corrigido**
- **Extensão `1.5.3-alterlife.6`, `direto.js`:**
  - **Clique:** o de enviar usa a sequência completa da original (pointerdown, mousedown, pointerup, mouseup e um
    click, no centro do botão).
  - **Sinais de aceite:** caixa vazia, bloco novo, progresso ou falha nova na grade.
  - **Enter:** em 8 s sem sinal e com nada mudado, Enter no campo **uma vez**.
  - **Não aceito:** se continuar nada mudado, a tentativa fica “não aceito pelo Flow (nada enviado)”.
  - **Texto:** conferido também no **estado do editor** (ProseMirror, lido no mundo da página pelo service worker);
    se só a tela tiver o texto, refaz por digitação uma vez. Exige “Iniciar geração” habilitado.
  - **Verificação sem clicar:** para um envio sem aceite, se a caixa ainda tem o pedido inteiro e a grade não mudou →
    não aceito.
  - **Linha de base:** inclui blocos cuja imagem ainda não carregou.
  - **Menu do gatilho:** abre só quando o gatilho, os anexos ou o Agente mudam (senão reaproveita a leitura) e confere
    que fechou. O modo “Imagem” vem do modelo (Nano Banana só gera imagem) quando a aba marcada não é legível.
- **Estúdio:**
  - **novo estado final “não aceito pelo Flow (nada enviado)”:** sem gasto possível; pausa com esse motivo e libera
    “Tentar de novo”. É recusado se o Flow já tinha aceitado ou se já apareceu bloco novo;
  - **“Iniciar”** devolve à fila os itens que pararam sem gasto possível (erro antes do envio, descartado, não aceito);
  - **ação “Nada foi enviado (confirmo)”:** a pessoa confirma, numa tentativa enviando, gerando ou incerta sem aceite,
    sem bloco novo e sem resultado, que nada foi enviado.

**Testado (sem envio real)**
- **Estúdio:** 12 testes em `test_fila_pacotes.py`; suíte completa com **635 passaram**.
- **Interface:** **217 passaram**; `tsc` e build ok.
- **Edge 154 com o Flow simulado** (`05-testar-envio-no-edge.cjs`; o botão do simulado segue o estado do editor, não
  a tela):
  - **botão que só responde a pointerdown/pointerup** (click puro ignorado) → enviado pela sequência;
  - **botão que não responde, só Enter** → enviado pelo Enter;
  - **nada responde** → “não aceito pelo Flow (nada enviado)”, pode ter gastado: não, 0 envios. Depois, caixa limpa e
    **Iniciar sem “Tentar de novo”** → o item voltou e foi enviado (tentativa 2, “confere”);
  - em todas: texto idêntico, 768×1376 “confere”, zero cliques proibidos, nenhum pedido para a rede;
  - **menu do gatilho aberto 2 vezes por carregamento da página** (sem anexo e com anexo), em vez de a cada 20 s.
- **Correção da tentativa real ensaiada numa cópia dos dados:** `06-corrigir-tentativa-nao-aceita.py` levou o R02 de
  “incerto” para “não aceito pelo Flow (nada enviado)”, com “Tentar de novo”.

**Não conferido no Flow real:** se o Flow aceita a sequência de ponteiro (ou o Enter) feita pela extensão, e se o
ProseMirror do Flow expõe o estado para a conferência.

### Primeiro envio real parado na subida da imagem de apoio; subida corrigida (03/10/2026) — SÓ FLOW SIMULADO

**O que aconteceu no envio real** (conta de teste no Edge, fila `2ba76e` só R02):
- **Leitura da caixa:** ok — Imagem, Nano Banana Pro, 9:16, x1, Agente desligado, custo indicado “0 créditos”.
- **Onde parou:** antes de “Iniciar geração”, com “não achei a entrada de arquivo do seletor de recursos”. Nada gasto.
- **Causa provável:** no Flow real o seletor não tem `input[type=file]` até clicar em “Enviar mídia”.
- **Dois defeitos à vista:**
  - a Biblioteca mostrava só “Erro na extensão. Veja o item.”;
  - o erro antes do envio contava como o envio do item, que ficava sem “Tentar de novo”.

**Corrigido**
- **Extensão `1.5.3-alterlife.5`, `direto.js`:**
  - primeiro procura a imagem no projeto pelo nome exato;
  - se não estiver lá, sobe tentando, nesta ordem: **(a)** soltar o arquivo na caixa (eventos de arraste com o
    arquivo; solta na área “Adicionar referência”, se ela aparecer), **(b)** colar o arquivo no campo, **(c)** “Enviar
    mídia” com a escolha de arquivo capturada;
  - cada método é conferido (+1 anexo, ou o nome exato no seletor) antes do seguinte. Depois de um método que não
    anexou, procura o nome no seletor antes de subir de novo;
  - no fim: exatamente +1 anexo, com a imagem carregada;
  - **como entrou fica registrado no item** (“soltar na caixa”, “colar no campo”, “Enviar mídia (entrada capturada)”
    ou “já no projeto”). Nenhum funcionou → para antes do envio, com o motivo de cada um.
- **Captura (c):**
  - o service worker arma por até 20 s, no mundo da página, a captura do input de arquivo que o Flow criar (`click()`,
    `showPicker()`, clique de rótulo) e de `showOpenFilePicker`, **sem abrir a janela do Windows**;
  - o arquivo vai à página por `postMessage`;
  - “Enviar mídia” só é clicável com a captura armada; fora disso continua proibido.
- **Estúdio:**
  - só conta como envio do item a tentativa que pode ter gastado;
  - erro antes do envio → **“Tentar de novo (nada foi gasto)”** no item, na mesma fila (depois, Iniciar);
  - a pausa diz o item e o motivo por extenso;
  - a tentativa mostra os anexos e como entraram.
- **Biblioteca:**
  - o aviso de pausa lista o motivo de cada item com problema;
  - a mensagem do item aparece em destaque;
  - botão “Tentar de novo (nada foi gasto)”.

**Testado (sem envio real)**
- **Estúdio:** 8 testes em `test_fila_pacotes.py`; suíte completa com **631 passaram**.
- **Interface:** **214 passaram**; `tsc` e build ok.
- **Edge 154 com o Flow simulado sem input de arquivo no seletor** (`04-testar-subida-no-edge.cjs`, cópia na
  8797), 4 variantes:
  - **só soltar:** entrou por “soltar na caixa”;
  - **só colar:** soltar falhou, depois entrou por “colar no campo”;
  - **só input criado no clique:** soltar e colar falharam, depois entrou por “Enviar mídia (entrada capturada)”;
  - **nenhum:** parou antes do envio (0 envios), com o motivo dos três, e ofereceu “Tentar de novo”.
  - Em todas: 1 arquivo recebido, texto idêntico ao do pacote, resultado 768×1376 com histórico “confere”, **zero
    janelas de arquivo do sistema**, zero cliques proibidos e nenhum pedido para a rede.
- **Ressalva:** depois do ensaio no Edge só mudou a pontuação da mensagem de erro (um ponto final).
- **Cópia dos dados reais:** a sua fila parada mostra agora “Tentar de novo” no R02.

**Não conferido no Flow real:**
- se ele aceita o arraste e o colar sintéticos;
- como “Enviar mídia” pede o arquivo;
- o nome que o recurso subido recebe.

**Anotado para a próxima rodada (pedido do usuário; não feito agora):**
- botão **“Gerar no Flow”** no cartão do pacote e na tela da cena;
- **indicador fixo da conexão com o Flow** no topo do Estúdio;
- **pacotes antigos ou desatualizados recolhidos**.

A fila e a conexão com a extensão hoje são difíceis de achar.

### Fila no Flow a partir dos pacotes de imagens — modo direto (03/10/2026) — IMPLEMENTADA, SEM ENVIO REAL

**Situação:**
- **Modo:** a fila usa agora o **modo direto** do Flow (caixa da grade, Agente desligado). O modo Agente saiu da
  extensão (decisão do usuário depois da investigação de outro agente no Flow real:
  `entrega-claude-flow\investigacao-flow-alterlife.md`).
- **Testes:** só com o **Flow simulado** do modo direto, no Edge real desta máquina, com uma cópia dos dados. Nenhum
  envio real, nada gerado, nenhum crédito gasto.
- **Commits locais, sem push:**
  - `6853386`: a versão do modo Agente, guardada antes da troca;
  - o commit desta rodada: o modo direto.
- **Detalhes:** [`integracao-flow-pacotes-2026-10-03.md`](planejamento/integracao-flow-pacotes-2026-10-03.md),
  seção 7 (reescrita para o modo direto).

**Decisões do usuário aplicadas:**
1. **Modo direto, um caminho só.** O texto vai direto ao gerador, e o histórico guarda o comando.
2. **Configurações:**
   - a extensão lê na caixa ativa: modo Imagem, modelo, 9:16, quantidade, se o Agente está ligado e o custo indicado;
   - se algo difere, a fila para e avisa;
   - a Biblioteca mostra o modelo e o custo **antes de iniciar**;
   - modelo padrão: **Nano Banana Pro**.
3. **Pertencimento:**
   - **o que conta:** a linha de base da grade antes do clique; depois, só os blocos novos;
   - **o que se confere:** cada bloco é aberto em `/edit/<id>`. O histórico precisa trazer o texto **completo** (sem
     aceitar prefixo) e os anexos na quantidade e na ordem;
   - **o que se registra:** projeto, id do editor, id do arquivo (`/image/<uuid>`) e SHA-256 dos bytes. O título não
     identifica nada.
4. **Download:**
   - pelo endereço assinado **efetivamente exibido** no editor, sem derivar nada da prévia `=s512-rw`;
   - o estúdio confere o id do arquivo, o tipo e as dimensões;
   - “Baixar mídia” (1K) não é clicado pela fila, porque grava na pasta Downloads. No piloto, compare com um 1K baixado
     à mão.
5. **Anexos, cada passo conferido:**
   - os passos: seleção, “Incluir no comando” se preciso, +1 anexo, imagem carregada;
   - **a subida pela entrada de arquivo não foi validada por ninguém: é o ponto a provar no piloto.**
6. **Erros:**
   - a conclusão é pelos sinais da investigação, sem espera fixa;
   - recusa, cota, falha ou alerta → pausa com o motivo, sem reenviar e sem clicar em “Tentar novamente”.
7. **Tempos** registrados por tentativa: clique, aceitação, primeiro bloco novo, conferência e download.
8. **Vídeo:** fica para depois, com contrato próprio (MP4, duração, áudio).
9. **`content.js`:**
   - não atrapalha: só age por mensagem, e a fila de pacotes não fala com ele;
   - o risco era a **fila de cenas** (caminho antigo: Slate e API antiga), que fica **desligada no painel da extensão**
     nesta versão;
   - o `content.js` segue carregado pelo batimento e pelas peças mantidas.

**O que entrou**
- **Estúdio:**
  - **migração:** `0027` (leitura da caixa, linha de base, tempos, editor, arquivo e dimensões);
  - **leitura da caixa:** rota `POST /api/ponte/pacotes/filas/{id}/leitura` (sem enviar). “Iniciar” exige uma leitura
    de até 2 min, do mesmo projeto, conferindo;
  - **custo:** o custo lido na hora do item e com os anexos na caixa precisa ser igual ao mostrado ao iniciar;
  - **resultados:** `POST …/tentativas/{id}/resultados` substitui `…/opcoes`. O arquivo é recebido com `X-Arquivo-Id`
    (id diferente → recusado).
- **Extensão `1.5.3-alterlife.4`:**
  - `direto.js` substitui `agent.js`: um único ponto de clique com travas, mais o fundo de menu ao fechar;
  - `FLOW_DIRECT_SELECTORS`;
  - o service worker baixa só de `https://flow-content.google/image/…` (nova permissão de site); a busca a partir da
    prévia saiu;
  - painel: leitura, envio, conferência e download; a fila de cenas está desligada.
- **Interface:** a Biblioteca mostra a leitura do Flow (modelo, formato, quantidade, Agente e custo) antes de
  “Iniciar”, que fica travado sem leitura ou com ela diferente. Mostra também os resultados (editor, arquivo, SHA-256,
  dimensões) e os tempos. A instrução fixa para o agente saiu.

**Testado**
- **Estúdio:** 7 testes em `test_fila_pacotes.py`; suíte completa com **630 passaram**, 1 pulado e 1 xfail (os
  conhecidos).
- **Interface:** **213 passaram** (`fila-pacote.test.tsx` refeito; `extensao-direto.test.ts` substitui
  `extensao-agente.test.ts`); `tsc` e `vite build` sem erro.
- **No Edge**, com o Flow simulado do modo direto (pacote `2ba76e`; cópia na 8797):
  - **início:**
    - modelo errado → início recusado;
    - Agente ligado → recusado;
    - certo → iniciou, com a leitura “2 créditos”;
  - **anexos:**
    - R02 **subiu** a imagem e precisou de “Incluir no comando”;
    - R03 **reaproveitou** pelo nome, e o primeiro clique anexou;
  - **resultados:**
    - 2 por envio, histórico “confere” com o texto completo;
    - 768×1376 pelo endereço assinado, com SHA-256, editor e arquivo registrados;
    - tempos registrados;
    - um bloco de falha antigo não contou;
  - **R04:** subiu com título automático; o Flow falhou e a fila pausou sem reenviar e sem “Tentar novamente”;
  - **contadores:** zero cliques proibidos e zero mudanças de configuração. Nenhum pedido saiu para a rede: tudo fora do
    estúdio e dos endereços simulados ficava bloqueado, e nada foi bloqueado.
  - Registro em `pesquisa\fila-pacotes-edge\03-testar-modo-direto-no-edge.log`; capturas em `capturas-direto\`.

**Não conferido no Flow real:**
- **Na caixa:**
  - clique sintético e colar aceitos;
  - texto e menu do “Gatilho de configurações”, e onde fica o custo;
  - sinal do Agente ligado.
- **Nos anexos:** **subida por arquivo**; nome do recurso subido; anexo que fica na caixa depois do envio.
- **Nos resultados:** progresso e falha no bloco; expandir o histórico; quais miniaturas do histórico são os anexos.
- **No download:** se o service worker busca o endereço assinado.

**Falta para um único envio real de teste** (conta de teste no Edge, 1 item com anexo, 1 envio): ver o relatório
desta rodada.
- **Preparo:**
  - reiniciar o estúdio 8742 (migrações `0026` e `0027`, com backup automático);
  - recarregar a extensão;
  - no Flow: Agente desligado; Imagem, Nano Banana Pro, 9:16, x1; caixa vazia.
- **Envio:**
  - criar a fila de 1 item e conferir a leitura e o custo na Biblioteca;
  - iniciar.

### Extensão no Edge e inspeção da tela do Flow (03/10/2026) — ENTREGUE

**Situação:** a inspeção está implementada e testada no Edge com um Flow simulado. O código está sem commit (o commit
desta rodada é só dos documentos e do STATUS). Nada foi gerado, nenhum crédito foi gasto e o Flow real não foi aberto
pelo agente.

**Decisão do usuário:** o CDP saiu, porque o Google recusa o login no perfil separado do Chrome. O caminho é a extensão
AlterLife Flow no **Microsoft Edge** do usuário. Proposta revista:
[`integracao-flow-pacotes-2026-10-03.md`](planejamento/integracao-flow-pacotes-2026-10-03.md).

**O que mudou**
- **Extensão `1.5.3-alterlife.2`:** botão **“Inspecionar a tela do Flow (não envia)”** no painel. Ele lê os elementos da
  página e anota, por 10 s, só o método e o caminho das chamadas de rede.
  - **O que lê:** campos (do campo de digitação, só o tamanho), botões (marcando os que parecem enviar), menus,
    imagens, vídeos, o menu à esquerda e o **texto visível da conversa**.
  - **Captura:** tira a captura da aba quando o Edge deixa (permissão `activeTab`).
  - **Travas:** nenhuma chamada de clique, foco, digitação ou anexo (um teste confere); fila parada.
  - **Arquivos:** `inspect.js` (novo), `service-worker.js`, `sidepanel.*` e `manifest.json`.
- **Estúdio:**
  - rotas `POST /api/ponte/inspecoes` (relatório) e `/api/ponte/inspecoes/{id}/captura` (PNG, até 12 MB), só para a
    extensão vinculada;
  - limpeza de novo no servidor: query string, chaves de credencial, data URL e textos longos (os textos da conversa e
    das mídias até 6000 caracteres);
  - grava em `pesquisa\inspecao-flow\` (`ALTERLIFE_INSPECTION_DIR` muda isso);
  - `GET /api/flow-inspecoes` alimenta a lista na Produção.
- **`extensao/LEIA-ME.md`:** passo a passo para o Edge, a inspeção e o CDP marcado como fora.

**Testado**
- **No Edge 154 desta máquina** (perfil temporário, Flow simulado respondido localmente, estúdio numa cópia, em
  `pesquisa\extensao-edge\`):
  - a extensão carrega sem ajuste;
  - o estúdio aceita a origem `chrome-extension://` do Edge;
  - vínculo com o código de conferência e batimento com a escuta ligada funcionam;
  - a inspeção salva no estúdio com zero ações na página e o campo do prompt intacto;
  - o “Criar” saiu marcado como “parece enviar”;
  - a rede ficou anotada sem query, e a conversa chegou inteira.
- **A captura não foi conferida:** no teste o painel não é aberto pelo ícone, então o Edge recusa. A mensagem do painel
  explica como fazer.
- **Backend:** 623 passaram, 1 pulado, 1 xfail.
- **Interface:** 204 passaram. São novos os testes da inspeção, num DOM simulado.

**Pendências e riscos**
- **Tela de conversa:** o Flow pode reescrever o texto enviado. A inspeção no projeto com as imagens de hoje deve
  mostrar isso. Até resolver, a fila automática não deve enviar.
- **Peças herdadas que contornam proteções do Google** (`hijack_bypass.js`, `AL_MINT_RECAPTCHA`, `AL_BATCH_RPC`, o
  token CSRF no batimento, `transports/experimental/bearer.py` e `fingerprint.py`): a proposta não as usa, e o
  agente recomenda retirá-las. A decisão é do usuário.

### Cena 07 com mídia real (03/10/2026) — EM ANDAMENTO

Primeira validação do retorno com mídia real: imagens geradas pelo usuário no Flow. Nos dados reais, pela instância do
agente (8799), registrado como agente, sempre com autorização explícita do usuário. Nada foi gerado pelo estúdio, e
nenhuma cena foi atualizada ou exportada. Registros em `C:\Users\Coletex\Desktop\AlterLife Studio\pesquisa\`:
`pacote-objetos-cena-07\`, `ficha-alba\`, `retorno-real-cena-07\` e `textos-2a-leva\`.

**Feito nos dados reais**
- **Pacote de imagens `6f2dbb`:** penteadeira e “Vassoura e balde”, sem exigência de resolução.
- **Alba, “Quem é” (revisão 2):** o rosto passou a ser desenhado na própria lichia, sem rosto humano e com corpo de
  bonequinho. A ficha foi aprovada; a redação foi aprovada pelo usuário. Antes, o texto (“alto aberto… como um
  penteado”, “pele clara”) gerava rosto humano dentro de um capuz de lichia.
- **Pacote de imagens `be9fc9`:** só a Alba principal. No `47c94d`, o R02 (Alba antiga) ficou “não gere por este
  item”.
- **Importação pela tela da cena 07:** 5 JPG 768×1376, cobrindo `47c94d` R03 (Mãe), R04 (Sala), `6f2dbb` R01/R02 e
  `be9fc9` R01 (Alba).
  - Todos ligados pelo prefixo; verificação técnica sem pendências.
  - Revisão concluída com os 4 critérios em OK. A avaliação visual foi do usuário, como a nota registra.
  - Os 3 arquivos da Alba antiga não foram importados.
- **Decisões por aparência** (do usuário, registradas pela tela da cena):
  - Mãe “Vestido rosado”: apoio de identidade;
  - Alba “Moça” e “Moça de vestido de gala”: preparar a imagem certa;
  - Alba “Menina” (cena 06): preparar (ver a 2ª leva abaixo).

**2ª leva (textos aprovados pelo usuário e aplicados; fichas aprovadas pelo agente)**
- **Decisões, registradas antes dos textos:**
  - Alba “Menina”: preparar a imagem certa;
  - Luna “Moça”: passou de apoio para preparar.
  - A ordem importa: depois que o “Quem é” muda, a Esteira não pergunta mais o uso da principal.
- **Alba “Quem é” (revisão 3):** saiu “braços e pernas roliços, mãos pequenas”, “simples e arredondado” e
  “proporções de pessoa de verdade”. As proporções agora ficam em cada aparência.
- **Aparências (revisão 2):**
  - Alba “Moça” e “Moça de vestido de gala”: alta e esguia, cabeça com cerca de 1/4 da altura;
  - Alba “Menina”: cabeça com cerca de 1/3 da altura;
  - Mãe “Vestido rosado”: igual à imagem;
  - Luna “Moça”: esguia, cabeça com cerca de 1/4 da altura.
- **Pacote de imagens `2ba76e`:** Alba “Menina”, “Moça”, “Gala” e Luna “Moça”, sem exigência de resolução.
  - Cada item leva a principal como “apoio de identidade”, sem prompt de edição.
  - Os prompts das cenas 06–08 continuam desatualizados, sem atualização nem exportação.
  - Ensaio prévio numa cópia em `textos-2a-leva\02-ensaio.log`.
- **Luna “Menina” (revisão 2, aprovada pelo usuário):** cabeça com cerca de 1/3 da altura, como a Alba “Menina”. A
  decisão “preparar” já valia desde a rodada 3.2.
  - Pacote de imagens `97c45e`, só com ela e sem exigência de resolução; a principal vai como apoio de identidade.
  - O `47c94d` R01 ficou “não gere por este item”.
- **2ª leva importada pela tela das cenas 06, 07 e 08 e revisada** (5 JPG; verificação técnica sem pendências):
  - `2ba76e` R01, R02 e R03 (tentativa 2): Alba “Menina”, “Moça” e “Gala”, com os 4 critérios em OK;
  - `2ba76e` R04: Luna “Moça”, com ressalva na identidade (“cabeça com ~36% da altura, acima dos ~25% pedidos”);
  - `97c45e` R01 (tentativa 2): Luna “Menina”, com ressalva na identidade (“talo mais alto que o da imagem
    principal”);
  - nota de todas: “Avaliação visual feita pelo usuário (03/10/2026)”;
  - ficaram fora, por ordem do usuário: `2ba76e` R03 tentativa 1 e `97c45e` R01 tentativa 1.
- **Prompts das cenas 06, 07 e 08 atualizados para a revisão 7**, pela tela de cada cena, sem aprovar nem exportar.
  - No texto, mudaram só a Identidade (fichas novas) e a linha de apoio: agora só a Mãe vai como apoio.
  - O próximo passo das três é “Aprovar em conjunto”.
  - Comparação em `pesquisa\retorno-real-2a-leva\04-diff.log`.
- **Achado: no máximo 4 imagens por cena** (escolha automática, `AUTO_SIZE = 4`). Nas três cenas vão Alba, Luna, Mãe e
  Pai; Sala, penteadeira e vassoura ficam só no texto. Para levá-las é preciso escolher à mão as imagens da cena, o
  que é uma decisão do usuário.
- **Proposta de integração automática com o Flow**, não implementada:
  [`integracao-flow-pacotes-2026-10-03.md`](planejamento/integracao-flow-pacotes-2026-10-03.md).

**Correções registradas para depois**
1. **Confirmação da importação some.** Na tela da cena, a lista de confirmação da importação (“✓ arquivo…”) desaparece
   porque a tela recarrega logo depois. As tentativas aparecem certas no elenco.
2. **Imagem aprovada vira “bloqueada” quando a ficha muda depois** (visto na cópia).
   - Ao editar o “Quem é” da Alba, o item do pacote que gerou a imagem principal fica desatualizado.
   - A tentativa importada passa a falhar em “Ligação à tarefa” (“verificação técnica bloqueia a aprovação”), mas
     continua “revisão concluída e aprovada”.
   - A Esteira passa a tratar a principal como bloqueada e deixa de perguntar o uso dela nas aparências, enquanto o
     prompt de imagem das aparências continua anexando-a como apoio.
   - Falta decidir a regra: uma imagem já aprovada deve continuar valendo quando a ficha muda depois? E a tela deve
     mostrar o motivo de forma coerente.

### Acabamento da tela da cena (03/10/2026) — ENTREGUE

**Situação: entregue (commit local, sem push), sobre `f702c93`, que o usuário aprovou.** Nada foi gerado. O Colab e o
Antigravity não foram tocados. Evidências em `C:\Users\Coletex\Desktop\AlterLife Studio\pesquisa\acabamento-tela-da-cena\`
(`02-percurso.cjs/.log`, `03-cartao.cjs`, `capturas\`, pacote baixado `pacote-791a19.zip`, `sinteticos\`).

**O que mudou**
1. **Textos que mandavam ao “em Produção”:**
   - A Esteira agora diz “Gerar no Flow (fora do estúdio) e importar o vídeo na tela da cena”, “Revisar o vídeo
     importado na tela da cena” e “…: conclua a revisão audiovisual na tela da cena”.
   - Na importação, a mensagem é “revise na tela da cena (ou em Produção)”.
   - A Produção continua funcionando.
2. **Resultado em uso provisório** (imagem ou vídeo; Esteira, tela da cena e Produção):
   - os critérios ficam recolhidos (“Critérios: N de M avaliados”) e o botão **“Concluir a revisão”** fica à vista;
   - o clique abre os critérios e a decisão; “Aprovar (revisão concluída)” continua exigindo todos os critérios.
3. **`review/sets.py`:** os comentários de `blocked` e de `attempts` voltaram para as linhas certas.
4. **Biblioteca:** o cartão do pacote de imagens mostra “Exigido: 720×1280 (fora disso, a imagem é não conforme)”
   quando há exigência gravada.

**Validado pela interface (cópia de ensaio `acabamento-tela-da-cena\copia`, 8797, agente; PNG sintéticos)**
- **Biblioteca, exigências:**
  - o pacote `791a19` (penteadeira; Vassoura e balde) foi montado com 720×1280; para imagem, não há campo de duração;
  - as exigências foram gravadas no pacote, no `manifesto.json` e numa linha do `prompts.txt`;
  - a imagem de 72×128 ficou “Resolução exigida (obrigatória): … não conforme”; a de 720×1280 passou.
- **Prompts, revisão em conjunto da cena 07:**
  - a imagem gerada aparece como “entra em **uso provisório**”;
  - a imagem não conforme ficou “Fora do conjunto”, com o motivo;
  - o botão fica desabilitado sem nota e habilitado com ela;
  - resultado: “1 item(ns); 1 imagem(ns) em uso provisório (revisão audiovisual não concluída)”.
- **Tela da cena 07:**
  - a tentativa provisória fica com os critérios recolhidos e “Concluir a revisão” à vista;
  - o clique abre 4 critérios, e “Aprovar (revisão concluída)” fica desabilitado até avaliá-los.
- **Cena 08:** “Gerar no Flow (fora do estúdio) e importar o vídeo na tela da cena”.

**Testes:** backend com 621 passando, 1 pulado e 1 xfail; interface com 200 passando (novos: critérios recolhidos e
“Concluir a revisão”; exigência no cartão do pacote). `tsc` limpo e `ruff` sem erro nos arquivos tocados.

**Cena 07 para o Flow:** ver
[`cena-07-imagens-para-o-flow-2026-10-03.md`](planejamento/cena-07-imagens-para-o-flow-2026-10-03.md). Levantamento só
por leitura, nos dados reais:
- **Pacote `47c94d`:** R02 (Alba, principal), R03 (Mãe, principal) e R04 (Sala) já cobrem a 1ª leva.
- **Alba “Moça” e Mãe “Vestido rosado”:** ainda sem pacote. São 2ª leva e dependem das principais aprovadas.
- **Penteadeira e “Vassoura e balde”:** sem pacote. O prompt está pronto, mas falta montar o pacote.

**Limitações**
- A legenda de toda imagem importada por pacote é “Gerada no Flow”, mesmo quando o executor é outro. A etiqueta do
  conjunto é cortada em 60 caracteres.
- As instâncias 8742 (sua) e 8799 só mostram os textos novos da Esteira depois de reiniciadas. A interface nova chega
  ao recarregar a página.

### Tela da cena (03/10/2026) — ENTREGUE

**Situação: entregue (commit local, sem push).** Implementa a proposta
[`tela-da-cena-2026-10-03.md`](planejamento/tela-da-cena-2026-10-03.md). Validada pela interface numa cópia de ensaio
(8797, agente), nas cenas 06–08, com arquivos sintéticos. Nada foi gerado. O Colab e os arquivos do Antigravity não
foram tocados. O banco real não foi alterado pelos ensaios (614 registros de histórico e 13 pacotes, antes e depois).
Evidências em `C:\Users\Coletex\Desktop\AlterLife Studio\pesquisa\tela-da-cena\`:
- `02-antes.cjs/.log` e `02-antes-contagem.json`: interface anterior;
- `03-depois.cjs/.log` e `03-depois-contagem.json`: tela da cena;
- `04-depois-conjunto.cjs/.log`: conjunto com imagem gerada;
- capturas `antes-*` e `depois-*`.

**O que mudou**
1. **Tela da cena** (`#/projeto/<id>/cena/<bloco>`; item “Cena” no menu; “Abrir a cena” em cada cartão da Esteira e
   “Abrir na tela da cena” em Prompts). Uma cena por vez, nesta ordem:
   - **Próximo passo:** uma ação principal, com as escolhas respondidas ali mesmo. É a mesma execução da Esteira, só
     com esta cena.
     - Ao exportar, as cenas vizinhas prontas podem ir **no mesmo pacote** (pacote único do trecho, como no lote).
     - Sem ação executável, mostra o bloqueio e um botão que leva ao bloco certo da tela.
   - **Roteiro de produção:** “É este texto que vai para a geração — prompt da cena, revisão N”, com o estado. Mostra
     ação, câmera, duração e falas; o texto completo do pacote fica recolhido.
   - **Leitura do original**, recolhida e separada: “referência, **não vai para a geração**”. Não é tratada como
     roteiro: sem prompt, a tela diz que ainda não há roteiro de produção. **Sem leitura** (ex.: cena 09), não há
     roteiro, e a tela leva à História.
   - **Quem aparece e as imagens desta cena.** Para cada item:
     - a aparência desta cena (nome e descrição);
     - a imagem que vai à geração e por quê: desta aparência, principal só como apoio, retirada, aguarda a imagem
       certa, ou referência ausente;
     - o selo “uso provisório”;
     - a decisão por aparência, revisável ali;
     - as tentativas importadas, com revisão e o recebido/verificação técnica recolhidos;
     - a ficha completa na Biblioteca, por link.
   - **Importar** imagem, vídeo ou recibo desta cena (o mesmo componente da Esteira, limitado à cena).
   - **Vídeo desta cena:** estado da produção, pacote (baixar), vídeos importados com revisão, política de áudio.
   - **Recolhidos:** detalhes técnicos (etapas da Esteira).
   - Nenhum cadastro novo: os dados vêm das visões existentes (Esteira, Prompts, História, Biblioteca, resultados,
     pacotes, montagem). Cada ação usa o serviço que já existia.
2. **Aprovação em conjunto com imagem gerada** (Prompts e Esteira/tela da cena):
   - cada imagem importada de pacote aparece como “entra em **uso provisório** (revisão audiovisual não feita no
     conjunto)”;
   - aprovar exige uma **nota**, que é gravada na tentativa como uso provisório, com quem decidiu;
   - a mensagem diz quantas imagens ficaram provisórias;
   - revisão já concluída não é rebaixada.
3. **Exigências de imagem no formulário da Biblioteca** (“Montar pacote de imagens”): largura e altura opcionais.
   Sem valor, nada é exigido.
4. **Selo do resultado:** vídeo ou imagem em uso provisório mostra “uso provisório”, não “aprovado” (também em
   Produção).

**Percurso antes × depois** (mesmas tarefas, mesmas contagens; ponto de partida: Esteira). As colunas são páginas
abertas / cliques / campos / procuras. Procura = a informação não estava na tela: foi preciso rolar uma lista longa
ou abrir outra página.

| Tarefa | Antes | Depois |
| --- | --- | --- |
| T1 entender a cena 07 (roteiro, original, elenco e aparências, imagens, falas) | 4 / 5 / 0 / 4 | 2 / 3 / 0 / 1 |
| T2 importar a imagem da Luna “Menina” (06) e autorizar uso provisório | 1 / 2 / 1 / 2 | 1 / 3 / 1 / 0 |
| T3 importar o vídeo B07 e autorizar uso provisório | 1 / 2 / 1 / 2 | 1 / 3 / 1 / 0 |
| T4 Luna “Moça” apoio → retirar; 06–08 de volta ao pacote | 1 / 26 (6 sem os desmarques) / 0 / 1 | 3 / 13 / 0 / 0 |
| T5 cena sem leitura, referência ausente, resultado provisório | 1 / 1 / 0 / 1 | 2 / 2 / 0 / 0 |
| **Total** | **8 / 36 (16) / 2 / 10** | **9 / 24 / 2 / 1** |

- **Áreas diferentes abertas:** 5 antes (Esteira, Prompts, Biblioteca, História, Produção) e 2 depois (Esteira,
  Cena). Depois, trocar de cena conta como página aberta.
- **Procuras:** de 10 para 1. A que fica é localizar o cartão da 07 na Esteira; o seletor “Ir para a cena” evita
  isso.
- **T4:** custa **mais** cliques na tela da cena do que o lote da Esteira contado de forma justa (13 × 6). São três
  passos por cena, mais trocar de cena. Os 20 desmarques do “antes” vêm de o lote marcar as cenas 01–05. **Para várias
  cenas, o lote da Esteira continua sendo o caminho curto**; a tela da cena é para uma cena.

**Conferências pela interface (cópia de ensaio)**
- **Cena sem leitura (09):** “Esta cena ainda não tem leitura aceita, então não tem roteiro de produção: o estúdio
  não inventa a cena”, com o link para a História.
- **Referências ausentes (07):** Alba “Moça”, Mãe, Sala, penteadeira e vassoura aparecem como “sem imagem — vai só
  pelo texto (referência ausente)”.
- **Versões desatualizadas:** depois de “retirar” na própria cena, o roteiro mostra “Aprovação desatualizada · usa
  versões antigas: o próximo passo atualiza”.
  - Atualizar e aprovar em 06, 07 e 08; ao exportar na 08, levar 06 e 07: pacote novo com 3 itens.
  - O vídeo B07 antigo aparece como “Desatualizado: o prompt mudou depois da exportação (revisão 6 → 7)”.
- **Resultado provisório:**
  - o vídeo B07 tem o selo “uso provisório” e o estado “Vídeo em uso provisório (revisão audiovisual não concluída)”;
  - o próximo passo é “Concluir a revisão audiovisual do vídeo”;
  - a imagem da Luna “Menina” aparece como “imagem desta aparência · uso provisório (revisão audiovisual não
    concluída)”.
- **Decisões ainda válidas não são pedidas de novo.** A decisão da Luna “Moça” aparece como escolha atual, e o
  conjunto da 06 só levou o prompt: a imagem já em uso provisório não voltou.
- **Conjunto com imagem gerada (T6, fora da comparação):**
  - a tentativa horizontal da Alba (R02, 1280×720) é bloqueada pela verificação técnica e **não** entra no conjunto;
    a tela aponta “Ver as imagens desta cena”, e a tentativa foi rejeitada ali;
  - uma tentativa válida foi importada: um PNG **sintético** 72×128 de cor lisa, de `05-png-sintetico.py`;
  - a Esteira pediu “Decidir o uso da imagem principal” (sugestão “preparar”, aceita), depois atualizou o prompt e
    chegou a “Aprovar em conjunto”;
  - no conjunto, a imagem está marcada como “entra em uso provisório”; o botão fica desabilitado sem a nota e é
    habilitado com ela;
  - resultado: “2 item(ns); 1 imagem(ns) em uso provisório (revisão audiovisual não concluída)”, e a tentativa
    aparece como “uso provisório autorizado por Claude Code — agente (ensaio técnico) (agente)”.

**Achados do ensaio, corrigidos antes do percurso final**
- O selo dizia “aprovado” num vídeo em uso provisório.
- As tentativas da imagem principal não apareciam sob o item que usa outra aparência.
- O botão do bloqueio apontava para o pacote quando o que travava era a imagem.
- O campo da nota aparecia como “Valor”.
- A miniatura da tentativa ocupava a coluna inteira.
- As cenas do mesmo pacote apareciam numa linha só.

O percurso final rodou numa **cópia nova**, com o código final. As execuções anteriores e as cópias delas estão em
`pesquisa\tela-da-cena\descartado\`.

**Testes executados**
- Backend: 621 passaram, 1 pulado, 1 xfail (os conhecidos). Novo: `test_conjunto_com_imagem_gerada_comunica_uso_provisorio`.
  O percurso da adaptação pela Esteira agora confere que as imagens aprovadas no conjunto ficaram provisórias.
- Interface: 199 passaram (`tests/tela-da-cena.test.tsx`, novo: roteiro × original, elenco, execução só desta cena,
  mesmo pacote com as vizinhas, cena sem leitura, conjunto com nota; Biblioteca com exigências; selo provisório em
  Produção). `tsc` limpo; `ruff` sem erro novo.

**Limitações**
- **Desvio da proposta:** a proposta previa um `GET /scenes/{bloco}`. A tela usa as 8 consultas existentes, sem
  endpoint novo. Funciona, mas carrega mais a cada troca de cena.
- **Exigências de imagem na Biblioteca:** cobertas por teste da interface (envio de 720×1280) e pela verificação do
  backend da rodada anterior. **Não percorridas pela interface nesta rodada.**
- **Nota do conjunto no lote da Esteira com várias cenas:** é o mesmo campo e a mesma execução validados pela tela da
  cena. O painel de conjunto em Prompts está coberto só por teste da interface.
- **Revisão aberta:** a tentativa ou o vídeo em uso provisório mantém o formulário de critérios aberto, para
  concluir a revisão; isso alonga a tela.
- **Textos que vêm da Esteira** ainda dizem “importar em Produção” ou “conclua a revisão em Produção”, embora isso
  já possa ser feito na tela da cena.
- **Qualidade audiovisual: não validada.** Só arquivos sintéticos; nenhuma mídia real.

**Instâncias:** a 8799 (agente, dados reais) foi reiniciada com este código; não há migração nesta rodada. A cópia da
8797 foi parada ao final (encerramento intencional).

### Situação em 03/10/2026 (fim do dia) — Antigravity encerrado; próxima etapa: simplificação do Estúdio

- **Retorno externo:** implementado (`cb68add` e `695a7b3`) e **validado só com arquivos sintéticos**, numa cópia de
  ensaio. Isso cobre importação, ligação manual, recibo, verificação técnica, exigências da tarefa, uso provisório ×
  revisão concluída e política de áudio.
- **Validação audiovisual real: pendente.** Nenhum resultado real foi importado, revisado ou montado pelo retorno
  externo.
- **Antigravity: atuação encerrada pelo usuário.** O resultado audiovisual não atendeu ao pedido. Os arquivos dele
  **não** são importados como entrega aprovada, e o experimento não é retomado.
- **Nesta etapa não há nova geração nem integração com o Colab.** O agente não assume o Colab.
- **Próxima etapa (proposta, não implementada):** uma tela por cena reunindo roteiro de produção, elenco e aparências,
  referências, falas e próximo passo, sobre História, Biblioteca, Prompts e Esteira. Ver
  [`docs/planejamento/tela-da-cena-2026-10-03.md`](planejamento/tela-da-cena-2026-10-03.md). **Implementada em
  seguida:** ver [Tela da cena](#tela-da-cena-03102026--entregue).

### Ajustes do retorno — uso provisório × revisão concluída e exigências da tarefa (03/10/2026) — ENCERRADA

**Situação: entregue (commit local, sem push).** Validado pela interface numa cópia de ensaio com arquivos
sintéticos. Nada foi gerado. O Colab e os arquivos do Antigravity não foram tocados. Evidências em
`C:\Users\Coletex\Desktop\AlterLife Studio\pesquisa\retorno-externo-r33\` (`02-percurso.cjs/.log`, 8 capturas,
`sinteticos\`).

**O que mudou**
1. **Uso provisório × revisão concluída.** A revisão audiovisual tem três decisões, todas com nome e tipo de quem
   decidiu (usuário ou agente):
   - **Aprovar (revisão concluída):** só com **todos** os critérios avaliados (OK ou ressalva com nota). Com algum
     pendente, a aprovação é recusada e a mensagem lista os critérios que faltam.
   - **Autorizar uso provisório:** exige **nota**. O resultado entra no uso (montagem; a imagem libera a Esteira), mas
     aparece como “uso provisório autorizado por … — revisão audiovisual não concluída”, com os critérios pendentes.
     A revisão pode ser concluída depois.
   - **Rejeitar.**
   - Na Esteira:
     - **“vídeo validado” só com a revisão concluída**;
     - uso provisório vira “Vídeo em uso provisório (revisão audiovisual não concluída)”, com os critérios pendentes e
       sem contar como validado;
     - aprovações anteriores sem critérios registrados também não contam como validadas.
   - O agente segue autônomo no projeto delegado: pode autorizar uso provisório (com nota) e concluir a revisão quando
     avaliar os critérios.
2. **Exigências da tarefa.**
   - **Onde se definem:** o pacote pode gravar exigências do arquivo — resolução exata e, no vídeo, duração máxima —
     pela Produção (formulário do pacote), pelo lote da Esteira e pela API.
   - **No pacote:** vão no manifesto e numa linha do `prompts.txt` (“Exigências do arquivo nesta tarefa: 720×1280, até
     10,00 s”). O texto aprovado do prompt não muda.
   - **Na verificação técnica:** fora delas o resultado é **não conforme** (exigência obrigatória). Isso vale mesmo que
     dê para montar com faixas: não aprova nem entra em uso provisório, e o motivo aparece.
   - **Sem exigência gravada** (todos os pacotes antigos, ou quando nada é informado), nada é exigido: a resolução é só
     informativa. Nenhum valor é imposto a todos os projetos.

**Validado pela interface (cópia de ensaio, 8797, agente)**

| Passo | O que a tela mostrou |
| --- | --- |
| Pacote `2ce0d8` pela Produção, com 720×1280 e até 10 s | Exigências no manifesto e no `prompts.txt`; o `73e425` (sem exigência) ficou substituído e continua sem exigência |
| B07 720×1280, 4 s | Resolução e duração máxima exigidas: ok. “Aprovar (revisão concluída)” desabilitado: “Avalie antes: Personagens…, Ação…, Fala…, Sincronia…, Continuidade…”. Uso provisório desabilitado sem nota; com nota → “uso provisório autorizado por Claude Code — agente (ensaio técnico) (agente) — revisão audiovisual não concluída” |
| B08 768×1344 (vertical, montável com faixas) | “Resolução exigida (obrigatória): falhou — a tarefa exige 720×1280; o arquivo tem 768×1344: não conforme (mesmo que dê para montar com faixas)”; aprovar e uso provisório bloqueados com o motivo |
| B08 720×1280, 12 s | “Duração máxima exigida (obrigatória): falhou — a tarefa exige até 10,00 s; o clipe tem 12,00 s: não conforme” |
| O mesmo arquivo de 12 s no pacote antigo `73e425` | “Resolução (informativa): a tarefa não exige resolução”; sem exigência inventada; verificação técnica sem pendências |
| Esteira | Cena 07: “Vídeo em uso provisório (revisão audiovisual não concluída)”, com bloqueio “conclua a revisão audiovisual em Produção”; contagem “0 vídeo(s) validado(s)”. A montagem usa o B07 provisório (com o áudio preservado por padrão) |

Os dados reais ficaram como estavam durante o ensaio (614 eventos no histórico, 2 resultados e 13 pacotes de vídeo).
Esta rodada não tem migração. A 8799 foi reiniciada com o código novo.

**Processos do servidor que “falharam”:** todas as notificações “failed (exit code 1)” desta sessão correspondem a
processos que o agente encerrou de propósito com `taskkill /F`. São eles:
- cópias na 8797: PIDs 23684, 42624, 35124 e 42264;
- instâncias na 8799: PIDs 11764, 8288, 28688 e 23052.

O encerramento forçado devolve o código 1. Os logs (`pesquisa\servidor-*.log`) não têm traceback nem resposta HTTP 500
e terminam em “Uvicorn running”. Não houve problema real.

**Coberto só por testes automatizados**
- A revisão concluída com todos os critérios virando “vídeo validado” na Esteira: no ensaio, o agente não marcou
  critérios em arquivos sintéticos, para não registrar como conferido o que não foi visto.
- As exigências pelo lote da Esteira.
- A rejeição do recibo e da nota ausente.
- Suítes: backend **620 passaram** (1 skip e 1 xfail conhecidos), interface **192 passaram**, tipos sem erro.

**Limitações**
- **Resolução exigida:** exata (largura e altura). Ainda não há tolerância nem “no mínimo”.
- **Imagens:** o pacote de imagens grava só a resolução, não a duração. O formulário da Biblioteca ainda não tem os
  campos; pela Esteira, o lote grava.
- **Aprovação em conjunto da Esteira:** aprova imagens sem critérios. Elas aparecem como uso provisório até alguém
  concluir a revisão.
- **Vídeos aprovados antes desta versão:** aparecem como provisórios (sem critérios registrados), não como validados.

### Retorno da geração externa — importar, verificar e revisar pela interface (03/10/2026) — ENTREGUE

> Ajustado na seção acima: aprovar exige a revisão concluída; o uso provisório (com nota) substitui a “aprovação com
> critérios pendentes” descrita aqui; e as exigências da tarefa passaram a ser conferidas quando gravadas no pacote.

**Situação: entregue (commit local, sem push).**
- **Validado pela interface:** só numa cópia de ensaio dos dados, com arquivos sintéticos.
- **Não validado:** a qualidade audiovisual de resultados reais. Fica para quando o Antigravity entregar os
  resultados.
- **Não feito:** Colab, sessões, runners e workflows não foram tocados; nada foi gerado; nenhum arquivo do
  Antigravity foi usado ou alterado.
- Proposta e entrega detalhadas em
  [`docs/planejamento/retorno-externo-2026-10-03.md`](planejamento/retorno-externo-2026-10-03.md).

**O que mudou** (pelos caminhos de sempre: pacotes, Biblioteca, Produção, Esteira e Montagem)
1. **Três estados por resultado** (imagem e vídeo):
   - **recebido:** arquivo e ligação ao pacote/item/aparência ou bloco e à revisão, o pedido pelo pacote e o recibo;
   - **verificação técnica:** contra o que aquela tarefa pediu; obrigatória bloqueia, com o motivo; recomendada é
     ressalva; a resolução é informativa e não há 720 × 1280 nem dez segundos universais;
   - **revisão audiovisual:** quem decidiu (nome e tipo) e os critérios.
2. **Recibo da execução real**, separado do pedido:
   - registra tentativa, executor, modelo/workflow efetivo, referências usadas, origem e tratamento do áudio;
   - desconhecido é aceito e aparece como desconhecido; o previsto só entra se a pessoa escolher;
   - o recibo em JSON (`alterlife.recibo-execucao/1`) é conferido contra projeto, pacote, item, revisão e SHA-256;
   - recibo que tenta aprovar é recusado.
3. **Autonomia:** o agente revisa e aprova no projeto delegado, e a aprovação aparece como do agente. Critério não
   avaliado fica pendente e aparece na Produção e na Esteira; ressalva exige nota.
4. **Imagens:**
   - imagem sem prefixo é ligada à mão;
   - cada importação é uma tentativa (`asset_results`), sem sobrescrever;
   - imagem de item desatualizado, ou com orientação oposta à pedida, não aprova: nem pela tentativa, nem pela
     aprovação da Biblioteca, nem pelo conjunto da Esteira;
   - a cena para com “rejeite esta tentativa… e importe outra”.
5. **Esteira:** importa imagens, vídeos e recibos; sem prefixo, escolhe-se o item.
6. **Montagem:**
   - resultado novo **preserva o áudio aprovado** no lugar do original naquele bloco (nativo ou TTS com lip-sync), sem
     sobrepor o original;
   - resultados anteriores continuam mudos, de modo que as montagens existentes não mudam;
   - a política aparece com o motivo, a origem e o tratamento, e pode ser trocada (preservar, mudo, somar ao original)
     ou voltar ao padrão.
7. **Migração 0025.**
   - Aplicada nos dados reais ao reiniciar a 8799 (backup automático `studio-v24-20261003T133810Z.sqlite3`): nenhum
     evento novo no histórico; os 2 resultados existentes ficaram sem padrão de áudio (mudo, como antes); as 5
     imagens geradas importadas antes viraram tentativas registradas.
   - Na cópia de ensaio: backup em `copia-dados\backups`.

**Validado pela interface — cópia de ensaio** (8797, agente; `pesquisa\retorno-externo\`: `02-percurso.cjs/.log`,
`03-imagem-que-nao-aprova.cjs/.log`, 17 capturas; arquivos sintéticos em `sinteticos\`)

| Passo | O que a tela mostrou |
| --- | --- |
| Importar pela Esteira (7 arquivos) | R01 e R02 pelo prefixo; B07 e B08 “recebido para o bloco”; recibo B07 aplicado (“não aprova”); `recibo-que-tenta-aprovar.json` recusado (“o recibo não aprova nem rejeita resultados”); `saida-antigravity-alba.png` sem prefixo → escolhido o R02 → “Ligada à mão ao item R02 do pacote 47c94d” |
| Imagem R01 (Luna “Menina”, 768×1344) | Pedido pelo pacote como sugestão; recibo pelo formulário (executor informado, tentativa, modelo, workflow e referências **desconhecidos**); aprovada pelo agente: “aprovado por Claude Code — agente (ensaio técnico) (agente)”, 4 critérios pendentes |
| Imagem R02 deitada (1280×720) | “Não aprova: Orientação: a tarefa pediu 9:16 (vertical); o arquivo é 1280×720 (horizontal)”, botão desabilitado; as cenas 06–08 pararam com o motivo, sem pergunta de uso; rejeitada pelo agente → as cenas seguiram |
| Imagem R02 ligada à mão | Rejeitada pelo agente com nota (fica no histórico) |
| Vídeo B07 (720×1280, 4 s, com tom) | Três estados; recibo do JSON (origem TTS, lip-sync); técnica “com ressalvas” (duração: a tarefa pediu 10,22 s); aprovado pelo agente com 5 critérios pendentes |
| Vídeo B08 deitado | “Aprovar” desabilitado: “Bloqueado: Orientação…” |
| Montagem, bloco 07 | “padrão: padrão para resultado novo: preservar o áudio aprovado do vídeo · origem: voz sintetizada fora (TTS) · tratamento: lip-sync aplicado”; mudo → “escolha: escolhido por … agente”; “Voltar ao padrão” → preservar |
| Ficha da Luna muda → R01 tentativa 2 | Importação avisa “item do pacote desatualizado… não pode ser aprovada”; técnica “bloqueia a aprovação” (Ligação à tarefa: o prompt de imagem mudou) |

Os dados reais ficaram como estavam durante o ensaio: 614 eventos no histórico, 2 resultados e 27 imagens, antes e
depois.

**Coberto só por testes automatizados**
- Recibo em JSON com revisão, projeto ou arquivo errados.
- Ressalva sem nota.
- Bloqueio pela aprovação genérica da Biblioteca e exclusão do conjunto da Esteira.
- Prévia renderizada com o original mudo no bloco “preservar” e de volta com “mudo”.
- Resultado anterior continua mudo.
- Suítes: backend **619 passaram** (1 skip e 1 xfail conhecidos), interface **190 passaram**, tipos sem erro.

**Pendente de mídia real (Antigravity, transferência manual)**
- Importar os arquivos reais com o recibo e revisar.
- A qualidade audiovisual, a identidade, a atuação, a fala pt-BR e a sincronia **não estão validadas**: os
  sintéticos só provam a importação e os bloqueios.
- O teste de um workflow reproduzível fica para uma cópia isolada, quando o Antigravity entregar.

**Limitações e ressalvas**
- **Orientação:** só a oposta (horizontal × vertical) bloqueia. Quadrada para 9:16 é ressalva: a montagem completa com
  faixas.
- **Proporção pedida da imagem:** vem do texto do prompt de imagem (“formato vertical 9:16”). Os pacotes de imagem
  não gravam outra proporção.
- **Recibo em JSON:** liga pelo SHA-256 de um arquivo já importado para o item. Importe a mídia antes; a Esteira faz
  isso quando os dois vêm juntos.
- **Imagem que não aprova:** continua na Biblioteca como rascunho até alguém rejeitá-la. O estúdio não decide sozinho.
- **Tipo do ator:** decisões anteriores sobre vídeo aparecem como “tipo não registrado”.

### Rodada 3.2 — idade da aparência e rever decisões pela Esteira (03/10/2026) — ENCERRADA

**Situação: entregue (commit local, sem push).** As duas pendências deixadas pela rodada 3.1 foram validadas pela
interface:
- a idade da Luna, nos dados reais do projeto derivado (8799, agente por delegação);
- rever a decisão, na cópia de ensaio (8797).

Nada foi gerado no Flow, nenhum crédito foi gasto e o Colab não foi tocado. O projeto de origem está igual ao instantâneo
de antes (leitura, Biblioteca, exportações, projeto e 189 arquivos), e as 3 imagens do derivado estão preservadas.
Evidências em `C:\Users\Coletex\Desktop\AlterLife Studio\pesquisa\rodada32\`: `02-ficha-e-esteira.cjs/.log` (e
`-parte1.log`), `03-pacotes-73e425-47c94d.json`, `05-rever-decisao.cjs/.log`, `06-copia-pacotes-f8f377.json`,
`01-instantaneo-antes/depois.json` e 50 capturas em `capturas\`.

**O que mudou**
1. **A idade é da aparência, não da identidade.**
   - **Contradição apontada, não reescrita:**
     - quando “Quem é” fixa uma idade (“Mulher adulta”) e a aparência pede outra (“Menina (uns 6 anos)”), o prompt de
       imagem dessa aparência não sai;
     - o prompt de vídeo da cena não aprova (bloqueio “Idade de …”);
     - a Esteira mostra “Corrigir a ficha: …” na cena.
     - O estúdio não reescreve a ficha. A classificação usa palavras de idade e “N anos”
       (`library/ages.py`); idades da mesma faixa (“Mulher adulta” × “Moça jovem”) não contam como conflito.
   - **Prompt de imagem gerado pela ficha** (“preparar a imagem certa”):
     - “Quem é (identidade, igual em todas as aparências)”, seguido da aparência;
     - a linha “Idade, estatura, proporções do corpo e roupa: as da aparência “Menina”, acima; de “Quem é” vêm só
       cabeça, rosto e cores.”
   - **Estilo do vídeo:**
     - a aparência principal (o Estilo da ficha quando descreve idade, corpo ou roupa) não entra no Estilo de quem está
       noutra aparência na cena; antes, “estatura baixa… corpo bem redondo… vestido de chita” ia junto com a “Moça”;
     - Estilo só de acabamento (“render 3D realista, luz quente”, como no Piloto) continua.
   - **“Atualizar o prompt” segue as fichas:**
     - Identidade e Estilo escritos só pelo modelo (nunca editados à mão) seguem as fichas atuais; antes o texto ficava
       com a ficha antiga;
     - o que a pessoa escreveu continua igual, e um campo nunca fica vazio por isso;
     - a revisão registra `from_fichas`.
   - **Pacote de imagens substituído** (migração **0024**, aplicada na 8799 com o backup automático
     `studio-v23-20261003T125004Z.sqlite3`):
     - cada item mostra “desatualizado” quando o prompt de imagem mudou depois do pacote (ficha, aparência ou decisão);
     - o pacote fica “substituído pelo pacote X — não use para gerar” quando todos os itens estão desatualizados ou
       foram levados, com o mesmo texto, por um pacote mais novo;
     - a exportação de imagens da Esteira leva de novo o que está num pacote anterior e ainda não foi gerado, para o
       antigo não valer pela metade;
     - nada é apagado, e a importação por um pacote substituído funciona, com aviso.
2. **Rever a decisão pela Esteira** (seção “Imagem principal por aparência (decisões)”).
   - Para cada aparência sem imagem própria com decisão, a seção mostra:
     - a escolha atual, quem decidiu, quando e a nota;
     - a imagem avaliada e as cenas que usam a aparência;
     - as decisões anteriores.
   - **“Rever decisão”:**
     - abre as três opções, com a atual marcada como “(escolha atual)”; ela não pode ser confirmada;
     - antes de confirmar, mostra o efeito da nova escolha nessas cenas e o que fica desatualizado: prompts que levam
       a imagem principal, o pacote de vídeo atual dessas cenas e o item do pacote de imagens.
   - A mudança passa pelo mesmo registro da decisão (histórico com a anterior). Depois, a Esteira atualiza, aprova e
     exporta pelos mecanismos de sempre, e o pacote antigo fica marcado como substituído.

**Validado pela interface — item 1, dados reais do derivado (8799):**
- **Antes** (capturas `A01–A03`):
  - a cena 06 mostrava “Corrigir a ficha: Luna (jabuticaba) [Menina] — “Quem é” … fixa a idade (“Mulher adulta, voz
    feminina”) …”;
  - o R02 do `f27150` aparecia “desatualizado”.
- **Biblioteca** (capturas `B01–B03`):
  - “Quem é” termina em “Voz feminina.”;
  - a aparência principal começa com “Mulher adulta.”;
  - “Menina” e “Moça” já declaram a idade delas.
- **Esteira** (rodadas 1–4, capturas `C01–C04`):
  1. prompts 06–08 atualizados (rev. 6, Identidade e Estilo das fichas);
  2. aprovação em conjunto (ficha da Luna e 3 prompts);
  3. pacote de imagens **`47c94d`** e pacote de vídeo **`73e425`**;
  4. nada mais a executar.

| Pacote | Conteúdo conferido no zip |
| --- | --- |
| Vídeo **`73e425`** (SHA-256 `62e34916…`, igual ao registrado) | B07 e B08 = revisão 6 aprovada, byte a byte. Sem “Mulher adulta” e sem o Estilo principal da Luna. Linha da Luna: “… Voz feminina. Variante “Moça”: Moça jovem e esguia …”. Luna como apoio de identidade (decisão no manifesto). Cena 06 fora do pacote, esperando a imagem certa. Substitui o `d68a9f` |
| Imagens **`47c94d`** (SHA-256 `7bd03479…`, igual ao registrado) | R01 Luna “Menina”: sem idade adulta; “Quem é (identidade…)”, aparência “Menina (uns 6 anos)” e a linha de idade e proporções; principal só como apoio. R02 Alba, R03 Mãe e R04 Sala levados de novo. Substitui o `f27150`; o `c8db81` continua (o R03 “Moça” ainda vale) com o R01 desatualizado e o R02 levado |

**Validado pela interface — item 2, cópia de ensaio (8797, `pesquisa\rodada32\copia-dados`):**

| Mudança | O que a tela mostrou e o que a Esteira fez |
| --- | --- |
| Luna “Menina”: preparar → apoio | Prévia: cena 06, prompt rev. 6 desatualiza; item R01 do `47c94d`. Depois: histórico com “preparar”; R01 “desatualizado”; 06 atualizada, aprovada e no pacote `19d1ca` com a imagem como apoio (o `73e425` fica substituído) |
| Luna “Moça”: apoio → retirar | Prévia: cenas 07 e 08, prompts e pacote `19d1ca`. Depois: 07 e 08 atualizadas, aprovadas e no pacote `f8f377` sem a imagem da Luna (só o Pai), decisão “remover” no manifesto |
| Luna “Menina”: de volta a preparar | Histórico com 2 decisões; R01 do `47c94d` volta a valer; a 06 volta a esperar a imagem certa; o B06 do `f8f377` fica “desatualizado” |

Os dados reais ficaram como estavam (614 eventos no histórico e 13 pacotes de vídeo, antes e depois do ensaio).

**Coberto só por testes automatizados**
- Contradição de idade no prompt de vídeo (bloqueio de aprovação).
- Classificação de idade e de aparência × acabamento.
- Pacote de imagens substituído pela API da Biblioteca.
- Ficha com idade corrigida num derivado de teste: pacote de vídeo e de imagens novos, antigos substituídos.
- Suítes: backend **615 passaram** (1 skip e 1 xfail conhecidos), interface **185 passaram**, tipos sem erro.

**Pendente de imagens e vídeo reais** (decisão e créditos do usuário):
- gerar R01–R04 do `47c94d`, importar e aprovar; depois, a 2ª leva (aparências de Alba e Mãe);
- B07 e B08 podem sair do `73e425`; o vídeo da cena 06 espera a imagem “Menina”;
- consistência visual, idade aparente e qualidade audiovisual **não validadas**.

**Limitações e ressalvas desta rodada**
- **Idade por palavras:** a classificação é por palavras e “N anos”. Idade escrita de outro jeito (“de seis anos”, “na
  terceira idade”) não é detectada, e uma palavra fora de contexto pode gerar um aviso indevido. O aviso só aponta: a
  correção é de quem cuida da ficha.
- **Estilo da ficha com dois usos:** a aparência principal sai do Estilo de quem está noutra aparência quando descreve
  idade, corpo ou roupa (por palavras). No Piloto, onde o Estilo é de acabamento, ele continua.
- **“Depois da transformação” (Luna):** não declara idade. Com a idade fora de “Quem é”, um vídeo nessa aparência não
  terá idade no texto. Ela não está nas cenas 06–08.
- **Pacote do trecho com cena que volta a esperar:** quando a decisão volta a “preparar”, o item dessa cena no pacote
  atual fica “desatualizado” até haver pacote novo. O texto em Produção diz “exporte de novo”, mas a cena espera a
  imagem.
- **`c8db81`:** continua sem marca de substituído, porque o R03 (edição da principal para a “Moça”) ainda vale como
  prompt. A Esteira não o oferece enquanto a “Moça” usa a principal como apoio.

### Rodada 3.1 — referência por aparência, dependências de imagens e títulos de produção (03/10/2026) — ENCERRADA

**Situação: entregue (commit local, sem push) e validada pela interface no projeto derivado de ensaio (cenas 06–08).**
Pedido: itens 1–3 da seção 3 do `entrega-claude/ALINHAMENTO-ESTUDIO-COLAB-E-SIMPLIFICACAO-2026-10-03.md` (bloco A da
seção 8). Feito pelos serviços existentes da Esteira, da Biblioteca, dos Prompts e da exportação, sem painel novo.
Nada foi gerado no Flow, nenhum crédito foi gasto e o Colab não foi tocado. Evidências em
`C:\Users\Coletex\Desktop\AlterLife Studio\pesquisa\rodada31\`: `05-percurso.cjs/.log`, `06-telas-finais.cjs/.log`,
`08-pacote-pela-producao.cjs/.log`, `07-pacotes.json`, `09-d68a9f.log`, `05-instantaneo-antes/depois.json` e 51
capturas em `capturas\`.

**O que mudou**
1. **Imagem da aparência × apoio de identidade.**
   - Cada imagem do elenco registra se é **da aparência** que a cena usa ou se é a **principal** de um item que, na
     cena, usa outra aparência.
   - Aparência sem imagem própria e com imagem principal pede uma **decisão por aparência**, que vale para todas as
     cenas que a usam:
     - usar como **apoio de identidade** (só rosto, cores e acabamento);
     - **retirar** (só pelo texto);
     - **preparar a imagem certa** (o vídeo da cena espera a imagem aprovada).
   - A escolha aparece na etapa “Imagens” da Esteira, com a imagem disponível, a aparência pedida e a diferença. A
     resposta numa cena vale nas outras do lote. Quando o prompt de imagem da aparência já pode sair, a esteira sugere
     “preparar”.
   - Sem decisão, o prompt não aprova e não exporta. Mudar a decisão desatualiza só os prompts que levam aquela imagem,
     e a Esteira atualiza, aprova em conjunto e exporta de novo.
   - No pacote:
     - a imagem vai como “Apoio de identidade: … — imagem da aparência principal, não da aparência “Moça” …”;
     - o texto ganha a linha “Imagem de apoio de …: use dela só rosto, cores e acabamento”;
     - o manifesto registra a decisão, quem decidiu, quando e a nota (`appearance_references`), além de
       `visual_consistency: nao_validada`.
   - A imagem da própria aparência passa na frente da principal na escolha automática.
   - Com “preparar”, o prompt de imagem da aparência deixa de ser edição da principal (que manteria altura e
     proporções): gera pela ficha, com a principal só como apoio de identidade.
   - Migração **0023** (`appearance_reference_decisions`), aplicada na 8799 com o backup automático
     `studio-v22-20261003T074332Z.sqlite3`.
2. **Dependências de imagens na Esteira.**
   - A etapa “Imagens” inclui a imagem **principal** de que uma aparência depende (“Pode gerar agora: Personagem: Alba
     (lichia) — dela depende a aparência “Menina””) e a exporta no pacote de imagens da própria Esteira.
   - A aparência aparece como “Aguarda referência aprovada” até a principal voltar aprovada. Depois, entra no pacote
     seguinte.
   - O cartão da cena lista, sem abrir detalhes: o que pode gerar agora, o que aguarda, o que está fora do estúdio e o
     que falta aprovar.
   - A exportação de imagens usa as chaves da etapa, não a comparação de textos.
   - Prompt de imagem que mudou depois de exportado volta como “Pode gerar agora … (o prompt mudou depois do pacote X)”.
3. **Títulos.**
   - A cena mostra o **título de produção** (o mesmo do texto de geração e do pacote) e, embaixo, “Título original
     (leitura): …”.
   - A aprovação em conjunto da cena da leitura mostra os dois. A leitura não muda.
4. **Pacote do trecho.**
   - Cena do trecho que espera a imagem certa vai no pacote como **fora do pacote**, com o motivo e a decisão, no
     manifesto e em `prompts.txt` (“Fora deste pacote: Bloco 06 — …: aguardando a imagem certa …”).
   - A cena mostra esse bloqueio na Esteira.

**Efeito nos outros projetos.** A regra vale para qualquer projeto, não só para adaptações. Conferido na 8799 depois da
migração: só os 3 prompts do derivado (cenas 06–08, Luna) estavam nessa situação. Novela, pilotos e demais projetos: 0.

#### Evidências

| | Resultado |
| --- | --- |
| Títulos | Cenas 06–08 mostram o título de produção e o original (capturas `306–308`, `706–708`); o pacote usa o mesmo (`7a4f90`, `d68a9f`) |
| Incompatibilidade mostrada | Escolha com imagem disponível (“… Personagem: Jabuticaba”), aparência pedida (“Menina pequena (uns 6 anos) …”) e aviso de idade e proporções (capturas `506–508`) |
| Decisões (agente) | Luna “Menina” → **preparar** (nota: a imagem é a jabuticaba adulta; a menina tem ~6 anos). Luna “Moça” → **apoio** (decidida na 07; a 08 já veio marcada) |
| Dependências | Antes: Alba e Mãe principais “pode gerar agora”; aparências delas “aguarda referência aprovada”. Pacote de imagens **`f27150`** pela Esteira |
| Atualização e aprovação | Prompts 06–08 desatualizados pela decisão → atualizados (rev. 5) → aprovados em conjunto (3 itens) |
| Pacote de vídeo pela Esteira | **`7a4f90`** (B07, B08); `daf801` substituído |
| Pacote de vídeo pela Produção | **`d68a9f`** (B07, B08, cena 06 registrada como fora do pacote); `7a4f90` substituído |
| Origem e imagens | Projeto de origem igual ao instantâneo de antes (leitura, Biblioteca, exportações, projeto, 189 arquivos); as 3 imagens do derivado e os arquivos preservados |

**Pacote `d68a9f`** (o atual):
- arquivo `C:\Users\Coletex\Desktop\AlterLife Studio\alterlife-studio\data\alterlife\projects\593c6c55-894d-410f-9588-a3f46455d7d8\flow\exportacoes\d68a9f.zip`;
- SHA-256 `f19cc1a7…ca887d`, igual ao registrado;
- B07 e B08 com o texto da revisão 5 aprovada, byte a byte;
- referências:
  - “Apoio de identidade: Luna (jabuticaba) — imagem da aparência principal, não da aparência “Moça” (use só rosto,
    cores e acabamento)” (`apoio_identidade`);
  - “Personagem: Pai (caju)” (`aparencia`);
- só pelo texto: Alba (Moça / Moça de vestido de gala) e Mãe (Vestido rosado);
- nenhum traço do original, frame ou arquivo do projeto original;
- cena 06 fora do pacote, aguardando a imagem certa de Luna “Menina”.

**Pacote de imagens `f27150`**: `…\593c6c55-…\biblioteca\pacotes\f27150.zip`, SHA-256 `796e54cc…bc4694`.

| Ordem | Item | O que gerar | Depende de | Libera |
| --- | --- | --- | --- | --- |
| 1ª leva | R01 | Alba (lichia), principal | nada | aparências “Menina”, “Moça”, “Moça de vestido de gala” (2ª leva) |
| 1ª leva | R02 | Luna (jabuticaba), “Menina”: gerada pela ficha; a principal vai só como apoio de identidade (`apoio/AL-f27150-R02/1-luna-jabuticaba-principal.jpg`) | principal da Luna (já aprovada) | vídeo da cena 06 |
| 1ª leva | R03 | Mãe (goiaba), principal | nada | aparência “Vestido rosado” (2ª leva) |
| já exportada | `c8db81` R02 | Sala da casa da família | nada | cenas 06–08 |

#### Resumo de conclusão

1. **Implementado e validado pela interface** (8799, agente por delegação, cenas 06–08):
   - títulos de produção e original na Esteira;
   - escolha da imagem principal com a incompatibilidade, decisão uma vez por aparência (sincronizada entre cenas);
   - principais de Alba e Mãe preparadas e exportadas pela Esteira;
   - lista do que pode gerar agora e do que aguarda;
   - prompts atualizados e aprovados em conjunto;
   - pacote do trecho pela Esteira (`7a4f90`) e pela Produção (`d68a9f`), conferidos no zip;
   - bloqueio da cena 06 visível;
   - origem e imagens preservadas.
2. **Coberto só por testes automatizados**:
   - “retirar a imagem” (pacote sem a imagem, motivo registrado);
   - mudar uma decisão depois (prompt desatualizado → pacote novo);
   - a 2ª leva de imagens (principal importada e aprovada → aparência no pacote seguinte);
   - prompt de imagem com “preparar” (geração, não edição);
   - título de produção na aprovação em conjunto das cenas da leitura (no percurso real elas já estavam aprovadas).
   - Suítes: backend **611 passaram** (1 skip e 1 xfail conhecidos), interface **182 passaram**, tipos sem erro.
3. **Pendente de imagens e vídeo reais** (decisão e créditos do usuário):
   - gerar R01–R03 do `f27150` (e R02 do `c8db81`, a sala), importar e aprovar;
   - depois, a 2ª leva (aparências de Alba e Mãe);
   - o vídeo da cena 06 espera a imagem “Menina”;
   - B07/B08 podem ser gerados pelo `d68a9f`, com a imagem da Luna só como apoio;
   - duração acima de 8 s;
   - consistência visual e qualidade audiovisual **não validadas**.

**Limitações e ressalvas desta rodada**
- **Ficha da Luna:** “Quem é (não pode mudar)” diz “Mulher adulta, voz feminina”, que contradiz a aparência “Menina (uns
  6 anos)” no mesmo prompt de imagem (R02 do `f27150`). Não alterei a ficha. Recomendação: tirar a idade da identidade e
  deixá-la nas aparências, antes de gerar R02.
- **Mudar a decisão depois:** existe na API (`POST /api/projects/{id}/appearance-references`) e é testado, mas a
  Esteira só pergunta quando falta decisão. Não há botão para rever uma decisão tomada.
- **Pacotes de imagens antigos:** o `c8db81` (R01 e R03, edição da Luna adulta) continua no histórico, sem marca de
  substituído. A Esteira não o oferece mais: a Menina saiu de novo no `f27150` e a Moça usa o apoio.
- **Títulos:** Estúdio e História continuam com o título da leitura (é a leitura). Esteira, aprovação em conjunto e
  pacotes usam o de produção, com o original de referência.
- **Antes da rodada,** a imagem principal ia como imagem da aparência em qualquer projeto. Agora pede decisão. Só o
  derivado de ensaio tinha prompts nessa situação.

A ficha da Luna, a revisão de decisão pela tela e a marca de substituído nos pacotes de imagens foram tratadas na
[rodada 3.2](#rodada-32--idade-da-aparência-e-rever-decisões-pela-esteira-03102026--encerrada). O `c8db81` continua sem
marca, porque um item dele ainda vale.


**Situação: entregue (commit local, sem push) e percorrida pela interface nas cenas 06–08 até o pacote único.
Imagens e vídeo reais não foram gerados; a qualidade audiovisual não está validada.** Projeto derivado “Novela —
adaptação frutas (ensaio)” (`593c6c55-894d-410f-9588-a3f46455d7d8`), origem “Novela — ensaio técnico”
(`c3ffa9f4-64e7-4e65-aee5-c4d0ad0d4124`), feito na instância do agente (8799, “Claude Code — agente (ensaio técnico)”,
`ALTERLIFE_REVIEWER_KIND=agent`). Registros, capturas e evidências em
`C:\Users\Coletex\Desktop\AlterLife Studio\pesquisa\adaptacao\`: `01-derivar.cjs`, `02-papeis.cjs/.log`,
`03-percurso.cjs/.log` e as evidências reproduzíveis em `04-evidencias.py` → `04-evidencias.json` (só leitura: API da
8799 e banco em modo somente leitura).

#### Evidências de conclusão

**A. Projeto derivado e leitura original preservada.**
- Derivado criado pela Esteira em 2026-10-03T05:49:54Z; `derived_from_project_id` = origem; `derived_json` guarda as
  revisões da origem (storyboard 12, transcrição 1, proposta de contexto e a proposta aceita de cada uma das 8 leituras).
- Origem idêntica ao instantâneo tirado logo antes da derivação (`origem-*-antes.json`): leitura narrativa, Biblioteca,
  exportações e projeto **iguais** (comparação dos JSON, 0 diferenças); **189 arquivos** da pasta do projeto iguais
  (caminho e tamanho); **nenhum evento** no histórico da origem desde a derivação.
- As 8 leituras foram copiadas **iguais** (comparadas sem os ids de bloco, frame e fala, que são do projeto novo).
- Mídia e 174 frames reaproveitados por vínculo, disponíveis e com o mesmo SHA-256.

**B. Itens copiados de outro projeto, com origem registrada e origem inalterada.**

| Cópia no derivado | Origem (projeto → item) | Revisão registrada = atual na origem | Imagens |
| --- | --- | --- | --- |
| Luna (jabuticaba) | Piloto — adaptação Jabuticaba (ensaio técnico) → Jabuticaba | 5 = 5 | 2 (principal `77132247…`, “Depois da transformação” `56e5d468…`) |
| Pai (caju) | Piloto — adaptação Jabuticaba (ensaio técnico) → Caju | 4 = 4 | 1 (principal `b20a8218…`) |
| Caixa de presente com coroa | Novela — ensaio técnico → mesmo nome | 1 = 1 | — |
| Vassoura e balde | Novela — ensaio técnico → mesmo nome | 1 = 1 | — |

- Cada cópia registra projeto, item e revisão de origem, quem copiou (agente) e quando (`library_entity_origins`).
- Nenhum evento nos itens de origem depois da cópia.
- As 3 imagens estão **na pasta do projeto derivado** (`…\projects\593c6c55…\library\<sha256>.jpg`), como **link
  físico** do arquivo de origem (2 links), e o SHA-256 do arquivo confere.
- Resto registrado: dois registros de imagem `linked` sem uso (`ad8f278f…`, `a263f756…`), deixados pelas cópias que
  falharam antes da correção da cópia atômica. Nenhuma ficha os usa; não foram apagados.

**C. Papéis e aparências; ações, emoções e função narrativa preservadas.**
- 11 papéis decididos pela Esteira, uma vez por papel, com justificativa e ator (agente):
  - Alba (rosa imperial branca) → **Alba (lichia)**, ficha nova: Menina → Menina, Moça → Moça, Moça de vestido de gala →
    Moça de vestido de gala;
  - Luna (rosa negra) → **Luna (jabuticaba)**, de outro projeto: Menina → Menina, Moça → Moça;
  - Mãe (rosa cor-de-rosa) → **Mãe (goiaba)**, ficha nova: Vestido de pétalas → Vestido rosado;
  - Pai (rosa vermelha) → **Pai (caju)**, de outro projeto: Colete vermelho → principal;
  - Sala da casa → **Sala da casa da família**, ficha nova: noite de chuva → Noite de chuva, sem rótulo → principal;
  - objetos: Caixa de presente com coroa e Vassoura e balde mantidos (cópias); tiara → tiara de pérolas; vassoura →
    vassoura de palha; penteadeira com espelho dourado (ficha nova); vaso de rosas → vaso de flores do quintal.
- Os traços que sustentam a história ficam registrados com o equivalente (ex.: “rosa cor-de-rosa: mãe gentil que
  defende a filha desprezada” → “goiaba madura, de polpa rosada: mãe gentil que defende a filha desprezada”).
  Glossário: 23 termos.
- Nas cenas 06–08, para os 12 personagens em cena: a aparência no elenco do prompt é **a mapeada** (12 de 12); a
  ação da leitura, adaptada pelo glossário, está no texto (3 de 3); os comportamentos estão no texto (12 de 12); as
  emoções estão no texto (11 de 11; a Luna da cena 06 não tem emoção na leitura). Falas com os locutores da adaptação
  (ex.: “Pai (caju): “Anda logo.””).
- **Função narrativa:** preservada na leitura copiada (idêntica à da origem). Não é um campo do texto de geração: chega
  ao vídeo pela ação, pela atuação e pelas falas.

**D. Pacote único `daf801` (cenas 06–08).**
- Arquivo: `C:\Users\Coletex\Desktop\AlterLife Studio\alterlife-studio\data\alterlife\projects\593c6c55-894d-410f-9588-a3f46455d7d8\flow\exportacoes\daf801.zip`
  (SHA-256 `f9411d2b…68fc4d`, igual ao registrado). Modo adaptação; modelo não informado.
- B06, B07 e B08: texto da **revisão 4 aprovada** (a atual), **byte a byte** igual em `prompts/AL-daf801-B0N.txt` e no
  manifesto. O `prompts.txt` usa os títulos adaptados.
- Nenhum material do original: sem frame de enquadramento, sem pasta `enquadramento/`, nenhuma referência é arquivo do
  projeto original, e o texto não manda usar imagem de enquadramento.
- **Referências parciais, explicitadas no manifesto e no `prompts.txt`** (modo de referência “parcial”):
  - enviadas: Luna (jabuticaba) e Pai (caju);
  - **só pelo texto**: Alba (lichia) (Menina na B06, Moça na B07, Moça de vestido de gala na B08) e Mãe (goiaba)
    (Vestido rosado), sem imagem aprovada;
  - a Sala e os objetos também vão só pelo texto (sem imagem aprovada).
- Duração: sem duração de clipe confirmada; planejadas 9,81 s, 10,22 s e 10,18 s.

**E. Pacote de imagens `c8db81`.**
- Arquivo: `C:\Users\Coletex\Desktop\AlterLife Studio\alterlife-studio\data\alterlife\projects\593c6c55-894d-410f-9588-a3f46455d7d8\biblioteca\pacotes\c8db81.zip`
  (SHA-256 `376dc6a7…456d61`, igual ao registrado), exportado pela Esteira pelo agente em 2026-10-03T06:40:35Z.

| Ordem | Item | O que gerar | Depende de | Libera no vídeo |
| --- | --- | --- | --- | --- |
| 1ª leva | R01 `AL-c8db81-R01` | Luna (jabuticaba), aparência “Menina” | imagem principal aprovada da Luna (vai em `apoio/AL-c8db81-R01/1-luna-jabuticaba-principal.jpg`) | B06 |
| 1ª leva | R02 `AL-c8db81-R02` | Sala da casa da família (principal) | nada | B06, B07, B08 |
| 1ª leva | R03 `AL-c8db81-R03` | Luna (jabuticaba), aparência “Moça” | imagem principal aprovada da Luna (vai em `apoio/AL-c8db81-R03/1-luna-jabuticaba-principal.jpg`) | B07, B08 |
| fora do pacote | Alba (lichia) e Mãe (goiaba), **principal** | ficha pronta para o prompt de imagem | nada | — (destrava a 2ª leva) |
| 2ª leva | Alba “Menina”, “Moça”, “Moça de vestido de gala”; Mãe “Vestido rosado” | aparências das cenas | imagem principal **aprovada** da Alba / da Mãe | B06–B08 |

- Os prompts ficam em `c8db81.zip!prompts/AL-c8db81-R0N.txt` (e todos em `prompts.txt`). Salvar como
  `AL-c8db81-R0N_tentativa1.png` e importar em Biblioteca → Importar imagens geradas. Depois de aprovar, a Esteira
  atualiza os prompts e o pacote novo substitui o `daf801` (isso está coberto só por teste automatizado).
- R01–R03 não dependem uns dos outros.
- **Lacuna de dependência:** a Esteira mostra que as aparências da Alba e da Mãe esperam a imagem principal, mas **não
  oferece exportar essas principais**, porque a etapa de imagens só olha a aparência que a cena usa. Hoje elas só saem
  pela Biblioteca, à mão (o prompt de imagem delas está pronto). Sem isso, a 2ª leva fica parada em “espera”.

#### Resumo de conclusão

1. **Implementado e validado pela interface** (cenas 06–08, dados reais, agente por delegação):
   - criar o projeto derivado pela Esteira;
   - decidir os 11 papéis (ficha nova, cópia de outro projeto com origem, manter) com aparências, traços e
     justificativa;
   - glossário;
   - aplicar a adaptação às cenas (21 vínculos);
   - propor os prompts pela leitura e aceitar;
   - atualizar os prompts quando o título mudou pelo glossário;
   - decisões de câmera, estilo e dúvidas;
   - aprovação em conjunto (25 itens);
   - exportar o pacote de imagens `c8db81` e o pacote único de vídeo `daf801`;
   - conferidos nos dados: origem intacta, cópias com origem, mapeamento, texto byte a byte e ausência de material e de
     traço do original no texto entregue.
2. **Coberto apenas por testes automatizados** (não exercitado no percurso real):
   - editar uma cópia sem mudar o item de origem;
   - cópia que falha não deixa ficha pela metade;
   - importar a imagem gerada pelo prefixo do pacote → aprovar → prompt atualizado → pacote novo, com o antigo marcado
     como substituído;
   - glossário mudado depois de aprovar → prompt desatualizado → “Atualizar” troca só os títulos;
   - recusa de rota repetida;
   - banco ainda não migrado.
   - Sem teste e sem percurso: a decisão “tirar da cena”.
   - Suítes completas: backend **608 passaram** (1 skip e 1 xfail já conhecidos), interface **179 passaram**,
     verificação de tipos limpa.
3. **Pendente de imagens e vídeo reais** (decisão e créditos do usuário; nada foi gerado nem enviado ao Flow, Colab não
   tocado):
   - gerar R01–R03 do `c8db81`, importar e aprovar;
   - gerar as imagens principais da Alba e da Mãe (pela Biblioteca), depois as aparências delas;
   - imagens dos objetos, se forem desejadas;
   - gerar o vídeo das cenas 06–08 a partir do pacote que substituir o `daf801`;
   - decidir a duração acima de 8 s;
   - a identidade, a atuação e a emoção, a fala em português, a sincronia e a qualidade audiovisual **não estão
     validadas**.

Defeitos achados no percurso e corrigidos (com teste):
- **Cópia pela metade:** uma cópia de outro projeto que falhava na imagem deixava ficha e aparências criadas
  (“Luna (jabuticaba)” ficou duplicada duas vezes). Agora as imagens são conferidas antes e a cópia é desfeita se um
  passo falhar. As duas sobras foram retiradas do projeto derivado (remoção normal, fica no histórico).
- **Título da cena com termo do original:** o título vem da leitura do original e ia cru para o cabeçalho do prompt
  (“Bloco 07 — O pai manda a rosa negra varrer…”), para as linhas de vizinho da Continuidade e para o `prompts.txt`.
  Agora, num projeto com adaptação, o título sai pelo glossário no texto de geração e no pacote (a leitura e o título
  da cena não mudam). Prompt feito antes, ou glossário mudado depois, aparece como desatualizado (“Título do bloco
  NN: pelo glossário da adaptação, passa a ser …”) e “Atualizar” troca só os títulos que o modelo escreveu.
- **Rota sombreada:** `GET /api/projects/{id}/adaptation` novo escondia o resumo por bloco de mesmo caminho (usado
  pelo editor de cortes do storyboard, em qualquer projeto). A visão da adaptação passou para
  `GET …/adaptation/roles`; um teste agora recusa rota repetida.
- **Banco antigo:** o resumo do projeto lia as colunas novas da 0022 e quebrava num banco ainda não migrado. O teste da
  migração 0002 passou a aceitar colunas acrescentadas no fim por migrações posteriores (as antigas, com os valores,
  continuam conferidas).

Ressalvas que ficam (não corrigidas nesta rodada):
- **Clareza dos títulos:** as telas (Esteira, aprovação em conjunto, Estúdio, Produção) ainda mostram os **títulos
  originais** da leitura (ex.: “Cena 07 — O pai manda a rosa negra varrer; a branca pede mais chá”), enquanto o texto de
  geração e o pacote usam os **adaptados** (“O pai manda a jabuticaba varrer; a lichia pede mais chá”). Isso é
  intencional (é a leitura do original que se aprova), mas confunde quem confere a tela contra o pacote. As dúvidas da
  leitura também citam os nomes do original.
- **Aparência sem imagem própria vai com a imagem principal:** no `daf801`, a referência “Luna (jabuticaba) (Menina)” da
  B06 e “(Moça)” da B07/B08 é a **imagem principal** da Luna (`77132247…`, a jabuticaba adulta do piloto). Ela não está
  listada como lacuna, porque a lacuna só é anotada quando o personagem não tem imagem nenhuma. Para a menina de uns 6
  anos da B06, o modelo pode puxar a idade da imagem.
- **Lacuna de dependência das imagens principais** (seção E acima).

As três ressalvas acima foram tratadas na [rodada 3.1](#rodada-31--referência-por-aparência-dependências-de-imagens-e-títulos-de-produção-03102026--encerrada).
Ficam como estavam:
- Estúdio e História mostram o título da leitura;
- as dúvidas da leitura citam os nomes do original.

### Conclusão da rodada de leitura narrativa (03/10/2026)

Feito pela interface na instância do agente (8799, "Claude Code — agente (ensaio técnico)", por delegação), nos dados
reais. O contexto aceito não foi tocado, e a Biblioteca e os prompts não mudaram (comparação dos JSON antes e depois).
Antes, a 8799 foi reiniciada com o código novo: migração **0020** (motivo do descarte), com o backup automático
`studio-v19-20261003T032447Z.sqlite3`.

1. **`029c261c` (resposta ao `L-b9aa53`, cenas 06–08): revisada e aceita sem correções.**
   - Sem aviso de versão antiga, de leitura anterior ou de frame de outro plano.
   - As afirmações vistas têm frame, e as 16 falas ficaram todas "inferido", com os locutores incertos em
     "não identificado".
2. **L-d0db5b (`6d1bf9e9`): comparada cena a cena com as leituras aceitas e descartada com motivo.**
   - **Cenas 06–08:** superada pela `029c261c`, mais completa; as duas concordam no essencial.
   - **Cenas 01–05:** trazia informação que faltava, e parte dela contradizia a leitura aceita. Conferido nos frames:
     - cena 01: a figura toca o que parece uma campainha, e a capa é esfarrapada;
     - cena 02: o bicho de orelhas grandes fica junto ao vaso, perto da janela (a aceita dizia "gatinho na grade");
     - cena 03: a gravata do pai é **verde** (a aceita dizia vermelha; nas cenas 04–05 ela é vermelha);
     - cenas 04–05: chuva na janela;
     - cena 05: a bebê negra dorme no fim.
   - Isso entrou numa **revisão das cenas 01–05** (`4de65967`, "Corrige a leitura 09f7887a"), aceita. Ela parte da
     leitura aceita, incorpora só o que os frames confirmam e mantém os nomes já aceitos (o contexto e a ligação com a
     Biblioteca não mudam). Os locutores continuam inferidos.
   - Depois a L-d0db5b foi descartada com o motivo, que fica gravado na proposta, no histórico e em "Leituras
     descartadas".
   - Resultado: cenas 01–08 com leitura aceita e **0 leituras aguardando decisão**.
3. **Aviso de frame de outro plano unificado.**
   - Um só cálculo pelo corte visual (`shot_mark`/`current_shot_marks` em `analysis_package.py`), usado pelo pacote e
     pela revisão de qualquer leitura: por pacote, pelo MCP, por arquivo e também na **leitura aceita** de cada cena.
   - Numa resposta a pacote, a marca que o pacote entregou continua valendo, mesmo que o limite mude depois.
   - O texto é o mesmo em todos os casos, e o aviso continua probabilístico ("provável, não certa"; aceitar continua
     possível).
   - Validado na cópia `pesquisa/teste-as-cegas/conclusao-leitura/copia` (8797):
     - leitura de ensaio proposta pelo **servidor MCP real** (`get_frame` + `propose_narrative_reading`) com o frame de
       37,73 s: cartão com aviso e miniatura marcada;
     - a leitura **aceita** `09f7887a` (pelo MCP) apareceu com o aviso na cena 07;
     - descarte com motivo.
   - No projeto real, antes do aceite, a cena 07 mostrava o aviso. Com a `029c261c` aceita, não mostra mais.
4. **Ambiente de testes regularizado pelo procedimento documentado** (README e revisão de `bf35a4a`):
   `pip install --require-hashes -r backend/requirements-dev.lock` no `backend/.venv`.
   - Só acrescentou greenlet, playwright 1.63.0, pyee e pytest-asyncio 1.4.0, sem trocar versão nenhuma.
   - A marca do `start.ps1` (`requirements.lock`) não mudou, então o seu início não reinstala nada.
   - A pasta temporária de extras foi apagada.
   - Os **12 testes antes impedidos** (11 de `test_transports_bearer`/`test_playwright_bridge` por `pytest-asyncio`, e
     `test_connect_fails_without_chrome` por falta do Playwright) **passam**.
   - **Separação:** nesta rodada, nenhuma falha de produto. As 12 falhas anteriores eram todas de ambiente. Continuam
     conhecidos o teste pulado (links simbólicos exigem privilégio no Windows) e o xfail do CPython no `accept`.
5. **Testes:**
   - backend **594 passaram**, 1 pulado, 1 xfail, **0 falhas**, já sem pasta temporária (5 testes novos em
     `tests/test_conclusao_leitura.py`);
   - interface **171 passaram** (3 novos em `tests/conclusao-leitura.test.tsx`);
   - `tsc` e `vite build` sem erro;
   - `ruff check`: os mesmos 30 apontamentos antigos, nenhum nos arquivos desta rodada; os arquivos desta rodada estão
     formatados.
   - Material: `pesquisa/teste-as-cegas/conclusao-leitura/` (comparação, revisão 01–05, roteiros, logs e capturas
     `copia-*` e `real-*`).

**Permanece pendente (decisão ou operação, não código desta rodada):**
- 33 de 41 cenas sem leitura.
- A prévia "Levar para a Biblioteca" das cenas 06–08 não foi aplicada. Ela pede a decisão da "vassoura" e traz a
  aparência "Menina" da Luna, os objetos novos e o vínculo da Mãe com a cena 08.
- Os títulos pela leitura não foram aplicados.
- Prompts 04/05 desatualizados; prompt 07 a propor de novo pela leitura.
- Imagens "Moça"; limite 06/07 (decisão de direção).

**Próxima entrega de desenvolvimento recomendada: esteira do projeto por cena.**
- **O que é:** uma vista única em que cada cena mostra o estado nas quatro etapas e o passo que a trava:
  - leitura aceita ou não;
  - fichas e aparências vinculadas, e se há prévia da Biblioteca por aplicar;
  - prompt aprovado, desatualizado ou com dúvida;
  - pacote ou geração.
- **Ações em lote seguras sobre o que já está decidido:** aplicar a prévia da Biblioteca às cenas lidas, propor prompts
  às cenas com elenco vinculado, abrir a revisão em conjunto da cena. Cada etapa continua com o seu aceite.
- **Por que destrava mais:** cada etapa já funciona sozinha, mas a passagem entre elas é manual e invisível. Hoje as
  cenas 06–08 estão lidas, mas a Biblioteca, os prompts 04/05/07 e os títulos esperam alguém lembrar de cada página.
  Sem essa vista, cada lote novo de leitura das 33 cenas restantes multiplica esse trabalho.
- **O que reaproveita:** a revisão em conjunto da cena, a prévia da Biblioteca, as propostas de prompt e a
  desatualização por dependência.

## Encerramento do ensaio do piloto — 02/10/2026

**Decisão de Coletex:** encerrar os testes do piloto e seguir com o desenvolvimento. O cartaz `b683f8` e um novo vídeo
foram **cancelados**: os pacotes ficam como registro, sem geração. Projetos, arquivos, pacotes e histórico foram
preservados: o piloto original, a novela e "Piloto — adaptação Jabuticaba (ensaio técnico)"
(`c6ef9f3d-e1f7-4618-988d-c13e73f47afe`, 117 eventos, todos do agente: 114 pela interface e 3 pelo MCP).

**O que este ensaio NÃO é:**
- não é arte final aprovada: as aprovações no projeto de ensaio são do agente, como ensaio técnico;
- não é um teste feito só pelo frontend: houve propostas de prompt pelo MCP, cálculos fora da interface (Identidade e
  Estilo pelo modelo do Estúdio, só leitura) e scripts de interface (Playwright) operados pelo agente.

### O que funcionou e foi realmente testado (com mídia real gerada por Coletex no Flow)

- **Pacote exportado fiel à revisão aprovada:** texto byte a byte igual ao da revisão, anexos com o SHA-256 das
  imagens aprovadas, sem frame do original no modo adaptação. Conferido nos pacotes de vídeo `024a32` e `211a4b`.
- **Itens essenciais:** o cartaz vai primeiro nas imagens e no começo do texto. No vídeo `211a4b`, o cartaz apareceu
  com a figura magra e o texto "PROCURA-SE / RECOMPENSA / R$ 500 MIL" em português.
- **Limite por modelo:** o Omni recebeu 4 imagens nos dois vídeos.
- **Imagens de referência pela Biblioteca:**
  - pacotes de imagem (11 montados); importação pelo prefixo, com modelo informado e marca "gerada";
  - dependência "antes → Depois → cartaz";
  - substituição das referências SVG pelas geradas.
  - Com as referências geradas, o Caju passou a manter castanha, bigode e calça bege no vídeo (comparação entre
    `024a32` e `211a4b`).
- **Fim da fala medido ao importar,** pela energia, conferido com transcrição em 6 vídeos reais. A montagem avisa
  quando a fala passaria do fim do bloco.
- **Rastreabilidade e autoria:** o histórico distingue o agente na interface do agente via MCP; nada foi atribuído a
  Coletex.

### Defeitos encontrados e corrigidos neste ensaio

- Limite global de 3 imagens; a imagem e o vídeo agora têm limites por operação e por modelo.
- Texto paralelo resumido que perdia o cartaz; agora o texto sai só do pacote exportado, com itens essenciais.
- `silencedetect` não funcionava com o ruído real; trocado por medição de energia.
- Referências SVG provisórias usadas como finais; agora os prompts de imagem saem das fichas, com pacote oficial e
  importação.
- **Contaminação no prompt de imagem:**
  - a "antes" descrevia a "Depois";
  - a variante transcrevia a principal;
  - o cenário mencionava o cartaz;
  - a lista genérica trazia "coroinha" e "as cores".
- **Proporções:** as fichas pediam "baixa" antes e "alta" depois; a frase "copie só cabeça, rosto e cor" liberava as
  proporções.
- **Prompts repetitivos e conflitantes:** agora a variante gera um **prompt de edição** (Alterar × Preservar) e o
  objeto com figura retratada gera um **prompt de retrato**.
- Modelo de geração não registrado: agora entra com a importação.
- Ator da interface sempre "Coletex": agora há a instância do agente com `ALTERLIFE_REVIEWER`.

### Limitações ainda abertas

- **Arte final não validada:** a "Depois" corrigida (`d30422`, tentativa2) foi aprovada só para o ensaio. O cartaz
  correspondente não foi gerado, e o vídeo atual (`211a4b`) ainda tem o retrato alongado.
- **Rastreabilidade:** a "Depois" aprovada foi gerada antes do pacote `d30422` existir, com um texto que não é o
  exportado.
- **`actor_kind`:** a decisão gravada pela interface fica "human" mesmo na instância do agente.
- **"Manter o texto":** quando as fichas mudam, Identidade e Estilo continuam os antigos; foi preciso proposta MCP.
- **Ação do "Preparar prompt":** em adaptação, ela copia a observação do vídeo original.
- **Áudio não ouvido por Claude:** só transcrição e medição. Fica pendente a escuta de Coletex (voz, ambiente de feira,
  sincronia labial, som vocal em 7,4–8,0 s).
- **Nano Banana Pro:** a tentativa2 do `12d57e` era idêntica à tentativa1; o arquivo do Pro não veio.
- **Ação de rejeitar:** sem nota; os resultados ficaram "a revisar".
- **Aprovações:** muitas, uma a uma (sem aprovação agrupada). A delegação ao agente não está gravada no projeto.
- **Defeito do CPython no `accept`:** continua monitorado, sem patch. Não se manifestou no uso normal do ensaio.
- **Push:** nove commits locais aguardando autorização (de `0750359` a `88bd958`), mais os desta entrega.

## Correções da revisão de bf35a4a — 02/10/2026

Rodada feita **na cópia local do Windows** (`C:\Users\Coletex\Desktop\AlterLife Studio\alterlife-studio`), sobre
`bf35a4a` (o remoto continuava em `bf35a4a` antes do commit; sem divergência). Base: `revisao-bf35a4a.md` (pasta
`pesquisa`) e o documento de continuidade de 02/10, com a **orientação revisada do usuário**: preservar a automação
existente do Flow, inclusive o trecho relacionado ao reCAPTCHA, nos caminhos extensão e CDP.
Nenhuma geração no Flow, nenhum crédito gasto, banco real e `alterlife.toml` não tocados (os testes usam pastas
temporárias; o servidor do usuário na porta 8742 não foi reiniciado).

### O que mudou

1. **`Server._detach()` (Python 3.12+), defeito novo do uso local.** O patch de `bf35a4a` copiava à mão o
   `_call_connection_lost` do asyncio na forma do Python ≤ 3.11 (`server._detach()` sem o transporte). Como o erro
   acontecia no `finally`, além do traceback o transporte nunca saía de `Server._clients` e o `wait_closed()` não
   terminava: **o servidor não encerrava com Ctrl+C**. Agora a proteção **delega ao método original da versão em
   uso** e só troca o socket por um invólucro cujo `shutdown()` ignora `ConnectionResetError` (WinError 10054);
   qualquer outro erro continua aparecendo. Regressões com **servidor e transporte reais** do asyncio
   (`tests/test_main.py`): conexões derrubadas liberam o servidor; reset no `shutdown()` completa a limpeza sem
   traceback; outro `OSError` continua chegando ao tratador; a proteção não contém `_detach`.
2. **Vínculo só com autorização (achado 1).** Sem código, a extensão só **pede** (`POST /api/ponte/pedidos`): recebe
   um segredo e um código de conferência; o pedido aparece em **Produção** com o **ID exato da extensão** e o código,
   e só vira token depois de **Autorizar esta extensão** na interface (rota `/api/flow-ponte/…`, que extensões e
   páginas não alcançam). O token é entregue **uma vez**, à mesma origem e com o segredo do pedido. Recusado,
   vencido, repetido, de outra origem ou com segredo errado: não vincula. O código digitado continua como
   alternativa (agora obrigatório em `/api/ponte/vincular`). Até 5 pedidos em aberto; um por origem. O painel não se
   vincula mais sozinho ao abrir nem depois de um 401. Migração `0010_pedidos_vinculo.sql` (só acrescenta).
   A sonda do revisor (`review_bridge_probe_test.py`) foi **invertida** em `test_outra_extensao_nao_se_vincula_sem_autorizacao`.
3. **Automação do Flow preservada (achado 2, escopo revisado pelo usuário).** O trecho relacionado ao reCAPTCHA
   (`hijack_bypass.js`, entrada `world: MAIN` do manifesto, `mintCleanRecaptcha`/`batchexecute`/captura do `at` no
   `content.js`, `_JS_HIJACK_BYPASS` no `playwright_bridge.py`) e o transporte experimental Bearer/fingerprint
   **ficaram como estavam, sem alteração nem validação**. Preservar não é funcionar comprovadamente: **nada disso
   foi testado no Flow real**. A retomada segura já existente foi conferida pelos testes: falha ou interrupção pausa
   a fila; o que pode ter sido enviado vira "incerto" e nunca é reenviado sozinho; **Procurar de novo** não gasta.
4. **Dependências declaradas (achado 3).** `pyproject.toml`: perfil opcional **`cdp`** (`playwright>=1.47,<2`) e
   `pytest-asyncio>=1.4,<2` no perfil **`dev`**, que inclui o `cdp` (a suíte completa testa o caminho CDP).
   Travas: `requirements.lock` **sem mudança** (o usuário sem CDP não reinstala nada), `requirements-dev.lock`
   (+ playwright 1.63.0, greenlet, pyee, pytest-asyncio 1.4.0), **novo `requirements-cdp.lock`** e `uv.lock`.
   `scripts\start.ps1 -ComCDP` instala pelo `requirements-cdp.lock`. `test_playwright_available` agora confere
   a flag contra a instalação (antes exigia o Playwright instalado).
5. **Transporte e projeto explícitos; worker CDP (achado 4).** Iniciar a fila exige **Quem envia** (extensão ou
   Chrome por CDP) e **Projeto do Flow** (a interface lista os projetos que cada um vê; nenhum é escolhido sozinho).
   Só o consumidor desse transporte, com esse projeto aberto, recebe envios; `sending` em outro projeto é recusado
   antes do clique (nada gasto, fila pausada). **A leitura de código revelou um risco maior que o relatado:**
   `next_action` entregava a tentativa em andamento (inclusive a que outra extensão estava anexando) a qualquer
   consumidor que perguntasse. Agora a tentativa fica com quem a pegou; outro consumidor só a assume por
   **Procurar de novo** (recuperação explícita, que libera a busca sem reenviar; o antigo dono não consegue mais
   relatar) ou, antes do envio, depois de 120 s parada (o antigo não consegue avisar o envio, então não clica).
   O worker CDP **não liga no startup** (só por **Iniciar worker**), atende só o projeto da fila (ou do envio a
   procurar) e não usa mais a primeira aba em nenhum caminho; o pseudo-vínculo do CDP não conta mais como
   "Extensão disponível". Migração `0011_fila_transporte_projeto.sql`: filas em andamento sem escolha ficam
   **pausadas** até a pessoa escolher (o que já foi enviado continua só sendo procurado).

### Testes executados nesta rodada (Windows 10, Python 3.14.4)

- **Instalação limpa pelo caminho do README:** venv novo com `py -3.14` e só
  `pip install --require-hashes -r backend\requirements-dev.lock` → playwright 1.63.0 e pytest-asyncio 1.4.0
  presentes, sem instalar nada à mão.
- **Backend completo nesse venv: 532 passaram, 1 pulado** (links simbólicos exigem privilégio no Windows); o gancho
  conferiu os hashes do `pacote/`. Observação de ambiente: o primeiro `ffmpeg` do PATH desta máquina
  (miniconda 8.0.1) **não tem libx264** e derruba 15 testes de mídia e 33 de preparo; a rodada válida usou, só na
  sessão, o FFmpeg do Chocolatey (o mesmo contorno da revisão da etapa 1). Depois dela entrou só a regressão xfail
  abaixo: `tests/test_main.py` → 7 passaram, 1 xfail.
- `tests/test_fila_flow.py`: 36 passaram (vínculo, dois consumidores, dois projetos, CDP × extensão, projeto
  errado, retomada de tentativa parada, fila antiga sem escolha, worker CDP com Flow simulado e duas abas).
- **Servidor real** (`python -m alterlife`, venv limpo, dados temporários) com 30 conexões derrubadas por RST
  depois de aceitas: código novo → 0 tracebacks, encerra no Ctrl+Break; **controle com `bf35a4a`** → 38
  tracebacks, 32 `TypeError` de `_detach` e **não encerrou em 15 s**. A mesma sonda de asyncio puro passou em
  3.14, 3.13 e 3.11 com a correção.
- Interface: `npm run check` → typecheck, **129 testes** e build.
- **E2E com a extensão real carregada no Chromium + estúdio real + Flow SIMULADO**
  (`e2e/fluxo-fila-flow.spec.ts`, atualizado: estava desatualizado desde `3eb72e6`): **passou** — painel não pede
  vínculo sozinho; pedido com código de conferência e ID; outra origem pede mas não recebe token; Autorizar;
  escolha de transporte e projeto; duas cenas com referências diferentes; imagens de volta "a revisar".
  Precisou de `npx playwright install chromium` (Chromium 1194 do @playwright/test 1.56.1, cache do usuário).
- `ruff`: os arquivos editados passam em `check` e `format`; o total do repositório continua com **32 erros, os
  mesmos de `bf35a4a`** (arquivos do Playwright/Bearer de `3eb72e6`, não tocados).
- **Caminho do usuário numa cópia limpa** (`git worktree` de `37f5bf7` em pasta temporária com espaço no nome,
  `powershell.exe` 5.1; o PowerShell 7 não está no PATH desta sessão): `scripts\start.ps1 -SomentePreparar` →
  código 0, instalou `requirements.lock` (sem Playwright) e compilou a interface com `npm ci`;
  `-SomentePreparar -ComCDP` → código 0, instalou `requirements-cdp.lock` (playwright 1.63.0, greenlet, pyee).
  Servidor dessa cópia com o perfil CDP: `/api/flow-playwright/status` → `worker_running: false` (não ligou
  sozinho), nenhum pseudo-vínculo listado, encerramento sem traceback.
- **Migrações numa cópia do banco real** (cópia online só leitura, pasta temporária): versão 9 → 11 com
  `0010` e `0011`, os 4 projetos presentes, `integrity_check` ok; o banco real manteve o mesmo SHA-256. Não há
  filas nem vínculos nele, então a pausa da `0011` não muda nada. Ao reiniciar o estúdio com esta versão, o
  próprio estúdio aplica as duas migrações com backup automático antes.

### Achado novo (não corrigido): `accept` do Proactor no Windows

Com **asyncio puro** (sem código do AlterLife), em **3.11, 3.13 e 3.14**: **3 conexões derrubadas com RST antes do
`accept`** fazem o laço Proactor receber `WinError 64` e **fechar o socket de escuta** (`proactor_events._start_serving`
chama `sock.close()`); o processo segue vivo, mas **o estúdio para de aceitar conexões**. Não estava no log do
usuário e não é regressão desta rodada. Não foi corrigido porque exigiria outro patch interno do asyncio (o padrão
que causou o `_detach`). Registrado em `test_servidor_continua_aceitando_depois_de_resets_antes_do_accept` (xfail no
Windows). Opções para o usuário decidir: (a) patch estreito em `IocpProactor.accept` que refaz o accept só para
`WinError 64`, com regressão por servidor real; (b) laço Selector quando o modo CDP não estiver em uso (o Playwright
assíncrono exige Proactor no Windows); (c) só monitorar.

### Entregue × executado × não validado

| Item | Situação |
| --- | --- |
| `_detach` / WinError 10054 | **corrigido e executado** no Windows com Python 3.14 (servidor real) |
| Vínculo autorizado | **executado** (API, interface e E2E com a extensão real no Chromium) |
| Transporte/projeto, dois consumidores, worker CDP | **executado** com Flow e CDP **simulados** |
| Dependências | **instalação limpa executada**: README/`requirements-dev.lock` e `start.ps1` padrão e `-ComCDP` numa cópia limpa |
| Trecho reCAPTCHA, Bearer/fingerprint | **preservados sem alteração; não validados** |
| Geração real no Flow (extensão ou CDP), Chrome real com `--remote-debugging-port` | **não validado** — rodada separada, com projeto e forma de automação escolhidos pelo usuário |
| Defeito do `accept` do CPython | **achado, não corrigido** (decisão do usuário) |
| `start.ps1` no PowerShell 7 | **não executado nesta sessão** (só 5.1); o usuário/Codex usa o 7 |

### Commits e branch

- `37f5bf7` — correções (sobre `bf35a4a`), branch `claude/brave-fermat-zuqffm`; seguido do commit deste registro.
  **Commits só locais até o usuário autorizar o envio ao GitHub.**

### Próximos passos sugeridos

1. Usuário: reiniciar o estúdio (Ctrl+C na janela; deve fechar sem travar) e rodar o roteiro curto do documento de
   continuidade; recarregar a extensão em `chrome://extensions` e vincular de novo por **Conectar ao Estúdio** →
   **Autorizar** (o vínculo antigo continua valendo; só vínculos novos passam pela autorização).
2. Usuário: decidir o defeito do `accept` (opções acima).
3. Rodada separada, com projeto e forma de automação escolhidos: geração real no Flow (extensão ou CDP) e
   registro do que foi efetivamente testado.

## Requisitos futuros: documento de continuidade

[`docs/planejamento/continuidade-2026-10-01.md`](planejamento/continuidade-2026-10-01.md) é o complemento aprovado
pelo usuário em 01/10/2026, registrado como foi entregue (bytes exatos, CRLF; SHA-256
`fae62bfcedfd04c3999d2a738b103db9058d0a9aa75f1aaea06b076e22197908`; `.gitattributes` mantém os bytes). É a
**atualização dos requisitos futuros**:

- **etapa 2** — "Próxima etapa prevista, ainda sem execução": arquivos, interfaces, tarefas e aceite da biblioteca
  de personagens e dos prompts revisáveis;
- **etapa 3** — "Plano futuro atualizado": jobs, adaptadores locais (vTower/TVideo), importação de arquivo e URL e
  os **incrementos de qualidade da extração 3A–3D** (áudio, idioma, transcrição e alinhamento; frames
  representativos; blocos editoriais e revisão orientada; OCR opcional), com a comparação de qualidade e o aceite.
  **Usado na etapa 3**: o que foi feito e o que ficou de fora está em
  [Etapa 3 × adendo de continuidade](#etapa-3--adendo-de-continuidade).

O plano original em `pacote/` continua preservado e é a base; o adendo o complementa. `pacote/` e
`pacote/manifesto-arquivos.json` não foram alterados (o gancho do pytest conferiu os 54 hashes em cada execução).

**Evolução futura da Biblioteca (só direção, não autorizada):**
[`docs/planejamento/ideia-biblioteca-imagem-reutilizacao-2026-10-01.md`](planejamento/ideia-biblioteca-imagem-reutilizacao-2026-10-01.md)
(bytes exatos; SHA-256 `c786278a39696098bc399954582657b0099b541bd36f0e0a4cfe5c9c098d9ed1`) — cadastro a partir de
uma imagem com proposta editável (sem salvar nem aprovar sozinho; só características visíveis), assets reutilizáveis
entre projetos com identidade separada de aparências, roupas, poses e transformações, sem que a mudança numa história
altere outra em silêncio, pacotes de exportação/importação com revisão de duplicatas e método de leitura de imagem e
custo a definir depois, sem serviço pago. Não é dependência da etapa 3. Índice de todos os documentos de planejamento:
[`docs/planejamento/LEIA-ME.md`](planejamento/LEIA-ME.md).

## Próxima ação

0. **Agora:** esteira **entregue**: percurso validado pela interface; geração e qualidade audiovisual **não validadas**.
   - **Próxima entrega proposta, não iniciada:** adaptação com elenco próprio ou reutilizado
     ([plano](planejamento/reconciliacao-plano-consolidado-2026-10-02.md#próxima-entrega--adaptação-com-elenco-próprio-ou-reutilizado-proposta-não-iniciada)).
     Aguardando as suas decisões antes de construir.
   Antes: [esteira por cena entregue](#esteira-por-cena--história--biblioteca--prompts--produção-03102026--entregue).
   - Cenas 06–08 passaram pela esteira até "pacote pronto para gerar" (`797ed4` + `815b43`), com vassoura, aparências,
     títulos, duração e texto conferidos.
   - Aguardando você:
     - dividir ou não as cenas acima de 8 s (direção);
     - gerar as imagens que faltam ("Menina", "Moça", "gala");
     - gerar os vídeos no Flow.
   Antes: [rodada de leitura narrativa concluída](#conclusão-da-rodada-de-leitura-narrativa-03102026).
   - Cenas 01–08 com leitura aceita: `029c261c` nas 06–08; revisão `4de65967` nas 01–05, com o que a L-d0db5b trazia
     e os frames confirmam. A L-d0db5b foi descartada com motivo; 0 leituras aguardando.
   - O aviso de frame de outro plano vale para pacote, MCP e leitura aceita.
   - Ambiente de testes regularizado: backend 594 passaram, 0 falhas.
   - **Próxima entrega de desenvolvimento recomendada:** esteira do projeto por cena (História → Biblioteca → Prompts
     → Produção).
   - Aguardando você: aplicar a Biblioteca das cenas 06–08 (decidir a "vassoura"), as decisões de direção e a leitura
     das 33 cenas restantes.
   Antes: [teste às cegas da 2.3 feito e achados corrigidos](#teste-às-cegas-da-23--resultado-e-correções-03102026).
   - A resposta `L-b9aa53` foi importada (3 de 3 cenas, `029c261c`, pendente).
   - Corrigidos: grafias da mesma ficha numa linha, aviso de frame de outro plano, contador de leituras aguardando e
     "vassoura" × "Vassoura e balde" com decisão.
   - Aguardando você: decidir as leituras `029c261c` e `L-d0db5b`, e as decisões de direção da novela.
   Antes: [teste às cegas da 2.3 preparado](#teste-às-cegas-da-23--preparação-03102026) (pacote `L-b9aa53`, cenas 06–08).
   Antes: [bloqueios D1–D5 resolvidos](#bloqueios-da-revisão-integrada--d1-a-d5-03102026-madrugada) (vínculo confirmado sem escolha repetida, estratégia de duração na exportação, só direção no texto de geração, propostas superadas, fala que atravessa o limite). Aguardando você: o teste às cegas (separado) e as decisões de direção da novela.
   Antes: [revisão integrada 2.1–2.4](#revisão-integrada-das-entregas-21-24-0203102026-noite) feita (contexto por mudança, versão antiga conferida no aceite, corte × limite no Estúdio e no pacote, três correções do percurso). Aguardando você: o roteiro curto, o teste às cegas, a leitura `L-d0db5b` e as decisões D1–D5.
   Antes: rodada 2 — 2.1, 2.2, 2.4, [pendências da 2.4](#pendências-da-24--correções-antes-da-23-02102026-noite) e **[2.3 entregues](#entrega-23--pacote-de-análise-para-o-claude-sem-mcp--entregue-02102026-noite)** (pacote de análise sem MCP; quem aprovou na Biblioteca/Prompts; duração confirmada × máxima). Aguardando você: o teste às cegas do pacote numa conversa nova do Claude e a revisão da leitura `L-d0db5b`. Pendentes de direção: imagens “Moça”, divisão da cena 07, prompts 04/05.
1. **Claude:** aguardando o usuário depois das [correções da revisão de `bf35a4a`](#correções-da-revisão-de-bf35a4a--02102026).
   Decisão pendente do usuário: o que fazer com o defeito do CPython no `accept` (achado novo, abaixo).
   Tudo o que depende do Windows está na [lista do final](#validações-no-windows-acumuladas-para-o-final).
2. **Usuário, só no final:** a [lista acumulada de validações no Windows](#validações-no-windows-acumuladas-para-o-final)
   (inclui o [roteiro curto da etapa 3](#roteiro-curto-de-validação-no-windows-fechamento-da-etapa-3)).
3. ~~Decidir a tabela B~~ — **decidido pelo usuário em 01/10/2026** ([decisões](#decisões-do-usuário-sobre-a-tabela-b-01102026)).
4. ~~Retomar a tarefa que falhou (Bebe tomate)~~ — **feito pelo usuário com `7ec44c6`** (concluiu).
5. ~~Experimentar o refino da etapa 2 no Windows~~ — **feito pelo usuário** (`b9a68c9`).
6. ~~Revisar a correção do código de saída no Windows~~ — **feito pelo usuário**: `tests\test_atualizador.py` →
   **38 passaram**, entre eles os 3 `test_cmd_*`.

### Ainda não validado no Windows (atualizador com a sua cópia real)

Os testes automatizados (item 7 abaixo) já passaram no seu Windows. Falta o uso real:

Atualizar a cópia real a partir do GitHub com a sua conta (login pelo Git Credential Manager ou GitHub CLI), o aviso
do SmartScreen no .bat baixado, estúdio aberto, sem internet e abrir o `iniciar.cmd` pelo .bat. Roteiro original:

1. **Atualizar a cópia atual** (`C:\Users\Coletex\Desktop\AlterLife Studio\alterlife-studio`): baixar o .bat
   (*Download raw file*; `docs/OPERACAO.md`, seção 1) para `C:\Users\Coletex\Desktop\AlterLife Studio\` — a
   pasta de cima, **não dentro da cópia** — e dar dois cliques. Esperado: reconhece a cópia ao lado, confere,
   lista os commits desta entrega, aplica por avanço e mostra pasta, branch e versão; `data\alterlife` e
   `alterlife.toml` intactos. Se a cópia não for um clone Git (ZIP) ou tiver outra origem, ele para e explica.
2. **Sem novidades**: rodar de novo (agora o .bat de dentro da cópia) → "A cópia já estava atualizada".
3. **Primeira vez em pasta com espaço**: copiar o .bat para uma pasta nova (ex.: `C:\Temp\Teste AlterLife\`), dois
   cliques, Enter → clone na branch da entrega; conferir o resultado; depois apagar essa pasta de teste.
4. **Estúdio aberto**: abrir `scripts\iniciar.cmd` e rodar o .bat → deve pedir para fechar (N cancela, código 1).
5. **Alteração local** (na cópia de teste do passo 3): mudar um arquivo do projeto → o .bat para e lista o arquivo.
6. **Sem internet**: desligar a rede e rodar → "Não consegui falar com o GitHub", código 2, janela aberta.
7. ~~**Testes automatizados no Windows**~~ — **feito: 38 passaram** (`powershell.exe` 5.1, o `cmd.exe` e o Git do
   computador, em pastas temporárias, sem tocar na sua cópia nem nos seus dados).

## Relatório comparativo e anotações de sons — entrega (01/10/2026)

### Pedido do usuário (resumo fiel)

"Vamos fechar a etapa 3 antes de iniciar a 4." Autorizou: (1) **relatório comparativo por vídeo**, registrando
método, cobertura, tempo, falhas e ajustes humanos, **diferenciando concordância com a referência de precisão
realmente verificada**; (2) **anotações revisáveis de sons**, separadas das falas e **sem inserção automática no
texto exportado**, com marcação manual; **qualquer sugestão automática deve indicar origem e incerteza**. Pediu que
a comparação do piloto **respeite o estado real das aprovações** (não exigir aprovação do que não foi revisado nem
chamar referência parcial de totalmente humana), que as evidências da revisão anterior no Windows fossem
incorporadas, entrega pela branch habitual, STATUS atualizado, roteiro curto de validação no Windows e parada para
revisão. **Não iniciar a etapa 4.**

### Decisões do usuário sobre a tabela B (01/10/2026)

| Item | Decisão |
| --- | --- |
| Relatório comparativo | **Autorizado e entregue** (abaixo) |
| Anotações de sons fora da fala exportada | **Autorizado e entregue** (abaixo) |
| Tradução sob pedido | **Adiada formalmente** |
| OCR (3D) | **Adiado formalmente** |
| Perfil preciso, tempos por palavra, dispositivo efetivo (CPU/GPU) | **Registrados como limitações da integração atual** (o TVideo instalado não recebe modelo nem `word_timestamps` e não informa o dispositivo); o relatório diz isso por extenso e não inventa números |
| Três vídeos distintos; arquivo local, cancelamento e reinício | **Validação no Windows** |
| Comparação do piloto | Deve **respeitar o estado real das aprovações**: sem exigir aprovação do que não foi revisado; referência parcial nunca chamada de humana |

### Evidências da revisão anterior no Windows (relato do usuário, não executado por mim)

- **Download real do piloto** pelo vTower com **`cookiefile` vazio explícito**: funcionou.
- **Transcrição completa** pelo TVideo real: funcionou.
- **Tamanho e data** do arquivo padrão de cookies do vTower (`%USERPROFILE%\vTower\.vtower\cookies.txt`)
  **permaneceram iguais naquela execução**. Isso **não comprova todas as execuções** nem a **integridade das pastas
  das ferramentas** (`vtower`, `Tvideo`), que continuam a conferir no Windows (roteiro, passo 7).

### O que foi entregue

**Relatório comparativo por vídeo** (`backend/src/alterlife/analysis/report.py`; API
`GET /api/projects/{id}/analysis-report` e `GET /api/projects/{id}/exports/relatorio-comparativo.md`; seção
*Relatório comparativo deste vídeo* no fim da página **Análise**, com *Baixar (Markdown)*):

- **Calculado na hora** a partir das análises gravadas e das **aprovações atuais**; nada é gravado nem aprovado.
- Por análise: **método** (perfil, ferramenta, modelo, função, idioma, se houve tempo por palavra; leitura de
  imagens pelo FFmpeg), **tempo** de cada passo e total, tempo da transcrição, **memória de pico** da transcrição;
  **dispositivo**: "não informado" (limitação), nunca estimado.
- **Cobertura**: blocos do projeto com frame nítido, bem exposto e fora de transição; frames escuros, pouco nítidos,
  em transição, grupos; quanto do vídeo as falas transcritas cobrem; pontos de atenção por tipo.
- **Concordância** (rótulo: "não é taxa de erro"): limites e palavras contra **todo o conteúdo atual** do projeto,
  aprovado ou não.
- **Precisão conferida**: a mesma medida **só no que está aprovado por humano na revisão atual** — falas aprovadas
  (para cada uma, as falas da análise cujo meio cai dentro dela; omissões contadas) e bordas internas dos blocos
  aprovados. **Sem nada aprovado: "Precisão não verificada"**, com o motivo. A referência é rotulada **humana** só
  com tudo aprovado; com parte aprovada, **parcial** ("o resto ainda é automático ou rascunho").
- **Ajustes humanos** (quando a análise criou o conteúdo do projeto): palavras corrigidas nas falas que ela criou
  (texto gravado × texto atual), falas excluídas, edições/divisões/uniões/limites movidos por tipo, limites atuais
  mantidos da sugestão (até 0,10 s), aprovações e rejeições depois da análise.
- **Falhas**: passos que não terminaram e tentativas da tarefa de cada análise; tarefas do projeto com falha,
  cancelamento, interrupção ou nova tentativa; limitações da execução.
- **Pontos de inspeção do piloto** (limite 02/03 e riso, como antes) e, agora, as **anotações de som perto de 16 s**.
- **Anotações de sons com avaliação separada**: marcadas à mão, sugestões confirmadas, descartadas e a conferir,
  conferidas por tipo.
- No fim: as **limitações da integração atual** e o que foi **adiado formalmente** (tradução, OCR).
- A **comparação gravada em cada proposta** (seção *Comparação* da análise) também ganhou a **precisão conferida**
  (só o aprovado) ao lado da concordância. Análises antigas continuam abrindo (os campos novos são opcionais).

**Anotações de sons** (migração `0004_anotacoes_sons.sql`, `domain/sounds.py`, `analysis/sounds.py`; API
`/api/projects/{id}/sounds`, `/api/sounds/{id}`, `/api/sounds/{id}/revisions`,
`/api/analyses/{run}/sounds/suggest`; aba **Sons** do Estúdio):

- Camada **própria** (tabela `sound_annotations`, com revisões imutáveis e histórico): **nunca vira fala**, não muda
  a transcrição nem a revisão dela.
- **Marcação manual** (riso, música, aplauso, ruído, outro som; início, fim e nota): entra **conferida**.
- **Sugestões da análise**, só quando a pessoa pede (*Trazer sugestões da última análise*), cada uma com **origem**
  e **incerteza**: "som sem fala transcrita" (volume acima do fundo do próprio vídeo; tipo **não identificado**) e
  "texto parecido com riso" na transcrição (só o texto sugere). Ficam **a conferir**; **confirmar exige escolher o
  tipo**; **descartar não apaga** (fica no histórico e no relatório); repetir não duplica.
- **Exportação**: o **SRT padrão não muda** (sem sons). O link *SRT com os sons conferidos* (ou
  `?include_sounds=true`) acrescenta **só os conferidos**, cada um como legenda própria entre colchetes (`[riso]`),
  sem tocar no texto de nenhuma fala. JSON e Markdown do storyboard (e o pacote de revisão) trazem os sons numa lista
  separada, com origem, situação, método e incerteza.
- A ajuda do *Acrescentar fala* deixou de sugerir "[risos]" como fala e aponta para a aba Sons.

**Seus dados:** a migração `0004` **só acrescenta tabelas**, com o backup `studio-v3-…` antes. Nada existente muda.

### Entregue × executado × não validado

| Item | Situação |
| --- | --- |
| Relatório comparativo, anotações de sons, interface, docs | **Entregue** |
| `pytest`: **391 passaram**, 35 não executados (32 precisam de PowerShell, 3 do `cmd.exe`); **388 coletados sem `test_atualizador.py`** (eram 383); 5 novos em `tests/test_relatorio_sons.py`; Ruff limpo; 54 hashes do `pacote/` conferidos pelo gancho | **Executado na nuvem, passou** (Python 3.11.15, FFmpeg 6.1.1) |
| Interface: `tsc`, **112 testes Vitest** (9 arquivos; 4 novos em `tests/sons-relatorio.test.tsx`) e build | **Executado na nuvem, passou** (Node 22.22.0) |
| E2E Playwright, **10 testes** (1 novo: relatório comparativo do piloto com aprovação parcial e o riso marcado na aba Sons; 2 ajustados para a aba nova), com auditoria axe nas telas novas; sem erros de página ou de console | **Executado na nuvem, passou** (Chromium 141; a primeira rodada achou só a contagem de abas antiga num teste da etapa 2, corrigida) |
| TVideo/vTower nos testes | **SIMULADOS** (o TVideo simulado devolve falas fixas). Nenhuma transcrição nem download real foi feito daqui |
| Relatório com o TVideo real no piloto e nos três vídeos; sons no piloto real; migração `0004` no seu banco | **Não validado** (roteiro abaixo) |

### Roteiro curto de validação no Windows (fechamento da etapa 3)

Feche o estúdio e atualize pela branch `claude/brave-fermat-zuqffm` (`baixar-ou-atualizar.bat` ou `git pull`). A
primeira abertura **migra o banco de 3 para 4** (só acrescenta tabelas), com o backup `studio-v3-….sqlite3` antes.

1. **Testes:** `cd backend` e `.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_atualizador.py` →
   esperado **388 coletados**, sem achar as suas ferramentas.
2. **Piloto com o TVideo real:** projeto do piloto › **Análise** › *perfil básico* › **Analisar**. No fim da página,
   **Relatório comparativo deste vídeo**: a referência deve dizer o **estado real** das suas aprovações (humana só se
   tudo estiver aprovado; senão parcial ou "sem referência humana"); **Precisão conferida** só sobre o que está
   aprovado (ou "não verificada"); **Concordância** sobre o resto. **Não é preciso aprovar mais nada antes.** Anote
   concordância, precisão conferida, tempo da transcrição, memória e os pontos de inspeção (16,5 s e riso).
   *Baixar (Markdown)*.
3. **Sons no piloto:** Estúdio › aba **Sons** › *Trazer sugestões da última análise* (confira origem e incerteza);
   ouça perto de 16 s e **marque o riso** (ou confirme a sugestão escolhendo o tipo). A aba Transcrição não muda;
   *Exportar › Transcrição SRT* sem `[riso]`; *SRT com os sons conferidos* (na aba Sons) com `[riso]`.
4. **Três vídeos distintos** pelo *Vídeo do computador* (fala clara; música/ruído com pouca fala; edição rápida com
   legendas), perfil básico; em cada um, *Baixar (Markdown)* do relatório. Revise algumas falas e veja os **ajustes
   humanos** aparecerem no relatório.
5. **Cancelar e retomar** uma análise; **fechar o estúdio no meio** de outra e abrir de novo; veja as tentativas e
   o passo interrompido em *Falhas e limitações* do relatório.
6. *(Se for usar link)* um link autorizado; anote **data e tamanho** de `%USERPROFILE%\vTower\.vtower\cookies.txt`
   antes e depois.
7. **Ferramentas intactas:** pastas `vtower` e `Tvideo` sem arquivos novos ou alterados (`git status` delas, se forem
   repositórios).
8. Mande os relatórios `.md`, os números do passo 2 e o que falhou ou confundiu.

### Commits

| Commit | O que é |
| --- | --- |
| `fefbc50` | Relatório comparativo por vídeo e anotações de sons fora das falas (backend, interface, testes) |
| commit deste STATUS | STATUS, OPERACAO, README; capturas refeitas e 48–49 novas |

## Aceite do fluxo testado no Windows — 7ec44c6 (01/10/2026)

**Relato do usuário (executado por ele no Windows, não por mim):** com a entrega `7ec44c6`, ele **retomou a tarefa
que tinha falhado** no projeto "Bebe tomate" (link público baixado pelo vTower real e transcrito pelo TVideo real, em
`885f8c4`), e ela **concluiu**: **40 blocos, 94 falas e 159 frames**. Conferiu o primeiro bloco, uma mudança de cena
no meio e o último bloco: imagem e fala combinam, o limite faz sentido e o vídeo e os frames aparecem até o final.
Algumas falas precisam de pequenas correções manuais; o resultado ficou bom.

**Aceite registrado:** o usuário **aceitou o fluxo testado** — link público → download pelo vTower real →
registro → transcrição pelo TVideo real → leitura das imagens → blocos → frames até o último quadro → revisão no
Estúdio — incluindo **retomar a mesma tarefa depois de uma falha**, num vídeo real de 378,2 s.

**O que este aceite NÃO é:**

- **não é aprovação** dos 40 blocos nem das 94 falas: eles continuam "Precisa revisar" até a aprovação de cada um no
  Estúdio (e algumas falas precisam de correção manual);
- **não valida os requisitos ainda pendentes** da etapa 3 (abaixo);
- **não encerra a etapa 3** nem autoriza a etapa 4.

Também observado a partir do relato (sem conferência específica): o banco real do usuário já está na versão 3 (a
tarefa está nele). Não foi relatado se a data de `%USERPROFILE%\vTower\.vtower\cookies.txt` ficou igual, nem se as
pastas `vtower` e `Tvideo` ficaram sem alteração.

## O que falta para encerrar a etapa 3

Situação conferida contra o plano do `pacote/` (etapa 3), o [adendo de continuidade](planejamento/continuidade-2026-10-01.md)
(3A–3D, comparação e aceite) e as pendências registradas nas rodadas anteriores.

### Já coberto

| Requisito | Onde |
| --- | --- |
| Jobs duráveis, worker único, lease, reconciliação, mesma chave reaproveita; cancelamento | Testes na nuvem; **retomada real validada no Windows** (Bebe tomate) |
| Diagnóstico e chamada do vTower/TVideo reais por subprocesso, sem modificá-los; contratos reais | Revisão de `7509e66` + correções; **download e transcrição reais no Windows** (Bebe tomate) |
| Link público com `cookiefile` vazio; login/bloqueio explicado sem contornar | Testes na nuvem (simulados); download real feito, sem conferência dos cookies |
| Fluxo visível, rascunho nunca aprovado, proposta para projeto com trabalho humano | Testes na nuvem; fluxo real aceito |
| 3B (frames representativos, até o último quadro) e 3C (blocos com evidência, falas nunca cortadas, pontos de atenção) | Testes na nuvem; **frames até o fim e limites conferidos no Windows** |
| Comparação com a referência do projeto (limites, frames, falas; pontos de inspeção do piloto) | Testes na nuvem; texto revisado em `1c861ec` |

### A. Validações no Windows (sem código novo)

1. **Piloto completo com o TVideo real** (perfil básico) e o **relatório comparativo** contra o **estado real das
   suas aprovações** no piloto (sem exigir aprovar o que não foi revisado; parcial não é chamada de humana): anotar
   concordância, precisão conferida, desvios de tempo e os dois pontos de inspeção (limite 02/03 e o riso). É o
   núcleo do aceite de qualidade do adendo. *(Corrigido em 01/10/2026: antes dizia "12 blocos e 31 falas
   aprovados", o que não corresponde ao estado real das aprovações.)*
2. **Vídeo do computador** (envio pelo navegador) com o TVideo real — até aqui o real foi pelo link.
3. **Cancelar, retomar e fechar o estúdio no meio** de uma análise (encerramento do processo no Windows).
4. **Ferramentas e cookies intactos:** pastas `vtower` e `Tvideo` sem arquivos novos ou alterados; data do
   `cookies.txt` padrão do vTower igual à de antes de um download. **Evidência parcial (relato do usuário):** numa
   execução, tamanho e data do `cookies.txt` ficaram iguais; não comprova todas as execuções nem as pastas.
5. *(Opcional)* testes do backend (383 sem o atualizador) e E2E no Edge com `7ec44c6`.

### B. Requisitos do adendo ainda não implementados — **decididos pelo usuário em 01/10/2026** ([decisões](#decisões-do-usuário-sobre-a-tabela-b-01102026))

| Requisito | Situação | Recomendação |
| --- | --- | --- |
| **Relatório comparativo** (precisão, cobertura visual, tempo, recursos, **ajustes humanos**, falhas) | Só a comparação por execução; não há relatório que junte execuções nem medida do esforço de correção | **Fazer** (pequeno): um relatório por projeto que use as comparações já gravadas e conte as revisões humanas feitas depois da análise |
| **Anotações de sons** (riso, música…) que não viram fala exportada | Há pontos "som sem fala", mas não uma camada de anotações | **Fazer** (pequeno/médio): anotação no Estúdio, fora do SRT por padrão |
| **Três vídeos de referência** (fala clara, música/ruído, edição rápida com legendas) | Depende de amostras suas e da transcrição real | **Fazer no Windows** com o relatório acima |
| **Tradução sob pedido** | Não implementada | **Adiar para depois da etapa 4**: sem tradutor local, o adendo pede proposta revisável sem API paga — o caminho natural é o agente pelo MCP |
| **OCR (3D)** | Adiado (opcional no adendo) | **Adiar formalmente** (precisa do Tesseract instalado; nenhuma amostra pediu até agora) |
| **Perfil preciso** e **tempos por palavra** | Indisponíveis com o TVideo instalado (a função não recebe modelo nem `word_timestamps`) | **Aceitar como limitação** do TVideo atual; o estúdio não altera o TVideo |
| **Dispositivo efetivo** (CPU/GPU) da transcrição | Não medido (o TVideo decide e não informa) | **Aceitar como limitação** |

**Situação após a decisão:** relatório comparativo e anotações de sons **entregues**; tradução e OCR **adiados
formalmente**; perfil preciso, tempos por palavra e dispositivo **registrados como limitações da integração atual**;
três vídeos distintos **no Windows**. **Para encerrar a etapa 3:** as validações A1–A4 e o
[roteiro curto](#roteiro-curto-de-validação-no-windows-fechamento-da-etapa-3).

## Revisão Windows de d988384 (etapa 4) e correções (02/10/2026)

Relato do usuário (revisão no Windows numa cópia isolada; **não executado por mim**): entrega implementada, com quatro
correções antes do aceite. Os quatro pontos foram reproduzidos aqui por testes que **falham no código de d988384** e
passam depois da correção.

| Achado | Correção | Regressão |
| --- | --- | --- |
| **P1** — tarefa de voz publicada antes de a nota existir; o worker podia falhar com "Nota de direção não encontrada" | Nota e tarefa gravadas na **mesma transação** (`jobs.enqueue_job_in`); o worker só vê a tarefa junto com a nota | `test_voz.py::test_tarefa_de_voz_so_aparece_junto_com_a_nota`: o worker real roda logo depois de **cada** transação gravada; antes falhava (`failed`), agora conclui |
| **P2** — frame de outro projeto aceito como evidência visual | A sessão guarda a evidência inteira (projeto, tipo, mídia, instante, SHA-256); a proposta é recusada (`frame_other_project`) se algum frame é de outro projeto e (`frame_changed`) se o frame mudou; a proveniência grava a evidência e o contexto do bloco (projeto, início, fim, revisão esperada) | `test_mcp.py::test_frame_de_outro_projeto_nao_vale_como_evidencia`: dois projetos do piloto com instantes iguais; recusado, nada gravado |
| **P2** — trocar de aba perdia a instrução não salva | A aba Direção informa ao Estúdio o texto digitado/editado e a gravação ainda não enviada; trocar de aba ou sair pede confirmação; "Continuar editando" mantém o texto; nada é salvo nem confirmado sozinho | `direcao.test.tsx` e `e2e/fluxo-etapa4.spec.ts` ("texto não salvo pede confirmação…"); o E2E falha sem a correção |
| **P2** — testes stdio dependiam do pacote instalado em modo editable (só existe na nuvem) | Os testes usam o ambiente documentado: `PYTHONPATH=backend\src`, `PYTHONUTF8=1`, outra pasta de trabalho e `python -S` (desliga o editable) | `test_mcp.py::test_processo_stdio_real`, `test_banco_ausente_recusado` e o controle `test_sem_bootstrap_o_modulo_nao_e_achado` |

Executado aqui (Linux): pytest 405 passaram e 35 pulados; Vitest 117; os dois E2E da etapa 4; ruff. **Não validado:**
cliente MCP e voz reais no Windows (continuam na [lista do final](#validações-no-windows-acumuladas-para-o-final)).

## Etapa 4 — MCP e direção por voz — entrega (02/10/2026)

**Autorização (relayed pelo coordenador, palavras do usuário):** "quero que prossiga em todas as etapas que nao
dependem da parte do windows, e deixe esta etapa apenas para o final, quando realmente necessario". Interpretação:
seguir com as etapas 4, 5 e 6 no que não depende do Windows, pela mesma branch e o mesmo método (fast-forward, sem
force push), e **acumular as validações Windows** em [Validações no Windows acumuladas](#validações-no-windows-acumuladas-para-o-final).

### Decisões padrão tomadas (o usuário pode mudar)

- O servidor MCP **chama os serviços direto** (mesmo banco, processo à parte), não a API HTTP: o estúdio não precisa
  estar aberto. Ele **não migra** o banco: se a versão não bater, recusa e pede para abrir o estúdio.
- Dependência nova: **SDK oficial `mcp` 2.2.0** (`mcp>=2.2,<2.3`), no `requirements.lock`/`requirements-dev.lock` com
  hash (gerados pelo `uv pip compile --universal --generate-hashes --python-version 3.11`; só acréscimos, entre eles
  `pywin32` só no Windows). O `start.ps1` reinstala sozinho porque o hash do lock mudou.
- **Primeiro cliente documentado: Claude Code** (o único conectado de verdade daqui). Codex e Claude Desktop têm o
  trecho de configuração, marcados como **não testados**.
- Proposta de bloco grava **nova revisão em rascunho** (o plano: "proposta gera nova revisão draft"); proposta de
  prompt usa o fluxo da etapa 2 (**pendente**, o usuário aceita campo a campo).
- Voz vira **nota de direção**: rascunho editável → o usuário confirma → instrução legível (interface e MCP). Nada
  executa a instrução; o agente a lê e propõe.

### O que foi entregue

- `backend/src/alterlife/mcp/` — `server.py` (13 ferramentas) e `__main__.py` (`python -m alterlife.mcp
  [--data-dir]`, stdio, logs no stderr). Leitura: `list_projects`, `get_project`, `get_storyboard`, `get_transcript`
  (sons à parte), `list_references`, `list_prompts`, `get_frame` (imagem + proveniência), `list_direction_notes`
  (só confirmadas), `get_job`, `list_jobs`. Propostas: `propose_storyboard_patch`, `propose_prompt_revision`.
  Exportação: `export_review_package` (zip em `data/alterlife/exports/<projeto>/`). **Sem ferramenta de aprovação.**
- Regras aplicadas pelo servidor: revisão esperada (conflito → nada gravado); visual observado só com frame **do
  bloco** recebido por `get_frame` na mesma sessão; proveniência (agente, justificativa, frames com instante, falas
  lidas) no histórico e na nota da revisão; aprovação anterior fica desatualizada; textos do projeto declarados como
  dados, não instruções. `update_block` ganhou `note`/`provenance` opcionais (sem mudar regra de domínio).
- **Voz:** migração `0005_notas_direcao.sql` (só acrescenta; revisões imutáveis), `direction/service.py`,
  `direction/jobs.py` (tarefa `transcribe_voice`: FFmpeg → WAV 16 kHz → TVideo perfil básico → rascunho), rotas
  `/api/projects/{id}/direction-notes[/voice]`, `/api/direction-notes/{id}[/confirm|/discard|/reopen|/audio|/revisions]`.
  Limites: 25 MB e 3 min. Sem FFmpeg/TVideo: nota sem texto com o motivo, dá para digitar. Texto da máquina guardado
  à parte; texto digitado durante a transcrição é mantido.
- Interface: aba **Direção** no Estúdio (gravar pelo microfone, ouvir, enviar; rascunho editável; confirmar só com o
  texto salvo e a transcrição terminada; descartar/reabrir; transcrição original visível quando editada).
- `scripts/mcp-config.ps1` (só imprime os comandos com os caminhos da pasta) e [`docs/MCP.md`](MCP.md).

### Entregue × executado × não validado

| Item | Situação |
| --- | --- |
| Contratos das 13 ferramentas (cliente MCP do SDK em processo) | **Executado:** `tests/test_mcp.py`, 7 testes passaram |
| Processo real por stdio (`python -m alterlife.mcp`), banco ausente recusado sem criar nada | **Executado** (mesmo arquivo) |
| **Cliente real: Claude Code 2.1.287** | **Executado (Linux):** `claude mcp add -s local ...` + `claude mcp list` → `alterlife-studio ... √ Connected` com o piloto importado. Só o aperto de mão e a listagem; **nenhum modelo chamou ferramentas** daqui |
| Voz: backend (gravação Opus real gerada pelo FFmpeg, TVideo SIMULADO) | **Executado:** `tests/test_voz.py`, 4 testes |
| Voz no navegador: microfone **falso** do Chromium → transcrição simulada → corrigir → confirmar; axe | **Executado:** `e2e/fluxo-etapa4.spec.ts` |
| Interface (Vitest) | **Executado:** `tests/direcao.test.tsx`, 4 testes |
| Codex, Claude Desktop | **Não testados** (só documentados) |
| `scripts/mcp-config.ps1` | **Não executado** (sem PowerShell aqui) |
| MCP, voz e TVideo real no Windows | **Não validado** → [lista acumulada](#validações-no-windows-acumuladas-para-o-final) |

## Imagens automáticas no Flow (ELTON FLOW 1.5.3 adaptada) — entrega (02/10/2026)

Pedido do usuário guardado em [`planejamento/integracao-flow-referencias-pedido.md`](planejamento/integracao-flow-referencias-pedido.md);
plano, implementação, testes simulados e validação pendente em
[`planejamento/integracao-flow-referencias.md`](planejamento/integracao-flow-referencias.md). Só imagens; vídeo é
um incremento posterior.

### O que foi entregue

- **Original preservado**: `extensao/original/ELTON-FLOW-v1.5.3/` (bytes exatos, SHA-256 por arquivo). **Adaptada em
  pasta separada**: `extensao/alterlife-flow/` (1.5.3-alterlife.1, crédito ao Elton Machado). Instalação e
  atualização: [`extensao/LEIA-ME.md`](../extensao/LEIA-ME.md) e `scripts/extensao-flow.ps1`.
- **Vínculo local**: código de uso único no estúdio → token na extensão (o estúdio guarda o hash), preso à origem
  `chrome-extension://<id>`; rotas só em `/api/ponte/`, todas POST; página qualquer recebe 403; extensão vinculada não
  alcança o resto da API. Host/Origin do resto da API não mudaram.
- **Fila no estúdio** (banco **versão 9**): conferência com miniaturas e motivos de bloqueio, fila criada sem enviar,
  **Iniciar com confirmação de gasto**, pausar, parar, uma fila por vez, até 20 cenas e 1–5 tentativas. Revalida
  prompt e referências antes de cada envio; nunca reenvia sozinho o que pode ter sido enviado; associação só
  comprovada (mídia nova, mesmo texto, depois do envio, um único pedido); resultados como "a revisar" pelos
  serviços da etapa 5 com o nome `AL-<código>-B<nn>_tentativa<n>`; nada é aprovado sozinho.
- **Página Produção → Imagens automáticas no Flow (extensão)** e painel da extensão em português.

### Entregue × executado × não validado

| | |
| --- | --- |
| **Executado aqui (Linux)** | pytest **446 passaram e 35 pulados** (20 novos em `test_fila_flow.py`, contrato com extensão e Flow simulados); Vitest **127**; typecheck e build; Playwright **15**, entre eles `fluxo-fila-flow.spec.ts`: **extensão carregada de verdade no Chromium**, estúdio real, **Flow simulado** servido pelo Playwright (nada sai para o Google), duas cenas consecutivas com referências diferentes, anexo que sobrou removido, 4 imagens de volta "a revisar"; ruff |
| **Achado no Windows (02/10, depois da entrega)** | 1) `backend/.venv` tinha entrado por engano no commit `a72c7ad` como link simbólico para a máquina da nuvem e quebrou a primeira subida no Windows: removido do repositório e o `.gitignore` passou a ignorar `.venv` e `node_modules` também como link. 2) **O Flow mudou para `flow.google.com/project/…`**, com tela em formato de conversa: a extensão reconhece agora os dois endereços, mas caixa do prompt, anexos, botão de enviar e a API de mídias (`/fx/api/trpc/...`) **não foram ajustados às cegas** — esperam a inspeção sem gerar (item 13) |
| **Não validado** | O **Flow real**: seletores e limite dos anexos, se o Flow guarda o texto enviado igual, quantas imagens por pedido, o clique em Criar. Chrome/Edge do usuário com a extensão instalada. Nenhuma geração real foi feita e nenhum crédito foi gasto |

## Revisão Windows de d936b4d e correções (02/10/2026)

Relato do usuário (cópia isolada `pesquisa/revisao-etapa6-d936b4d`; **não executado por mim**): as correções das
revisões de d988384 e 3caf25b foram confirmadas no Windows (backend 417 passaram e 2 falharam; interface 121; 4 E2E no
Edge; 54 hashes do pacote conferidos). Ficaram três pendências, corrigidas aqui com regressões que **falham no código
de d936b4d** e passam agora:

| Achado | Correção | Regressão |
| --- | --- | --- |
| **P2** — corrigir uma fala não invalidava o pacote CapCut antigo (hash e conferência ignoravam as falas; o `falas.srt` antigo ficava "igual") | A linha do tempo ganha `speech_items` e `speech_sha256` (texto e tempos de cada fala, na ordem do SRT). Pacote e final guardam esse hash e deixam de ser **atuais** quando as falas mudam (a interface diz "feito antes da última mudança"); a prévia MP4 não depende das falas e continua atual. O manifesto do pacote registra cada fala (ID, revisão, tempos, hash do texto) e a conferência diz qual fala mudou: texto, tempos, nova ou removida. Pacote antigo, sem esse registro, é apontado como tal | `tests/test_montagem.py::test_corrigir_fala_invalida_pacote_antigo` (texto e depois tempos da última fala; pacote novo volta a bater) |
| **P2** — conferência aceitava pacote sem `falas.srt` | O manifesto guarda o hash de `falas.srt`, `tempos.csv` e `LEIA-ME.txt`; a conferência exige os três e diz exatamente o que falta ("Falta no pacote: falas.srt.") ou mudou ("Arquivo alterado: tempos.csv."). Pacote antigo sem esses hashes não passa | `::test_conferencia_exige_arquivos_de_apoio_integros` (ausente e alterado, para cada um) |
| **P2** — `test_processo_stdio_real` e `test_banco_ausente_recusado` caíam no Windows com `No module named 'pywintypes'` (o `-S` desligava também o `pywin32.pth`) | O processo de teste continua com `-S`, mas aplica os `.pth` do site-packages (menos os do próprio aplicativo, o editable): as dependências inicializam como no uso documentado e o código do estúdio só vem do `PYTHONPATH` | `tests/test_mcp.py::test_bootstrap_aplica_pth_das_dependencias_e_ignora_o_editable` (site-packages de mentira que imita o pywin32: pasta relativa e `import pywin32_bootstrap`); controle `test_sem_bootstrap_o_modulo_nao_e_achado` |

Decisão: a identidade das falas compara **texto e tempos**, não a revisão. Aprovar uma fala sem mudar o texto não
deixa o pacote antigo desatualizado, porque o `falas.srt` continua o mesmo. A revisão fica gravada no manifesto para
rastreio. Pacotes e finais feitos antes desta versão aparecem como "feito antes da última mudança", porque não
registravam as falas.

Executado aqui (Linux): pytest **426 passaram e 35 pulados**; Vitest **121**; typecheck e build; Playwright **14**;
ruff. **Não validado:** os dois testes stdio **no Windows** com o pywin32 real (precisam ser rodados aí); geração
real no Flow, microfone real, cliente Claude/Codex, montagem no CapCut real e migração do banco habitual continuam
na [lista do final](#validações-no-windows-acumuladas-para-o-final). O pacote CapCut é para montagem manual, não
um draft nativo.

## Revisão da etapa 6 pedida na revisão de 3caf25b (02/10/2026)

Pedido do usuário: com a etapa 6 publicada, revisar o uso de **resultados desatualizados, arquivos ausentes e mídias
inválidas** na montagem e na exportação. O que foi achado e corrigido (dois testes novos que **falham no código
anterior** e passam agora):

| Caso | Antes | Agora |
| --- | --- | --- |
| Resultado aprovado e depois desatualizado (prompt mudou) | Com a correção da etapa 5, o bloco aparecia como "sem resultado aprovado", sem dizer por quê | Aparece como **resultado desatualizado** com o motivo; nunca entra na prévia nem no pacote |
| Arquivo aprovado apagado da pasta do projeto | O bloco aparecia **pronto**, a linha do tempo podia sair **completa** e a prévia saía com preto no lugar | Bloco **arquivo ausente ou inválido**, conflito `file_missing` ("importar de novo ou aprovar outro"); prévia incompleta, final recusado, fora do pacote. Se o arquivo some durante a montagem, ela para (`file_missing`) em vez de sair com o rótulo errado |
| Mídia inválida já aprovada (banco antigo) | Entrava na montagem e o FFmpeg falharia | Conflito `invalid_media` com o problema medido; fora da prévia e do pacote |
| Vídeo aprovado **não conferido** (ffprobe faltou na importação) | Entrava como pronto | Fica de fora até ser conferido; **Montar prévia** e **Montar pacote** conferem de novo antes: válido entra, inválido continua de fora |

Regressões: `tests/test_montagem.py::test_desatualizado_arquivo_ausente_e_midia_invalida_nao_entram_na_montagem`
(linha do tempo, final recusado, pacote CapCut com 9 mídias e conferido de volta) e
`::test_previa_exclui_invalido_e_reconfere` (prévia real pelo FFmpeg); interface em `tests/producao.test.tsx`.
Executado aqui (Linux): pytest **423 passaram e 35 pulados**; Vitest **121**; typecheck e build; Playwright **14**
(todos os fluxos); ruff. **Não validado:** nada disso foi rodado no Windows; testes com mídia simulada não
substituem geração e importação reais no Flow (continuam na [lista do final](#validações-no-windows-acumuladas-para-o-final)).

## Etapa 6 — montagem (linha do tempo, prévia e CapCut) — entrega (02/10/2026)

Parte da etapa 6 que não depende do Windows, pela mesma autorização. **Nada gera mídia por modelo, nada abre o
CapCut nem o Flow**: o estúdio só junta o que a pessoa aprovou na página Produção sobre o áudio original.

### Decisões padrão tomadas (o usuário pode mudar)

- A linha do tempo **não é guardada**: é calculada do estado atual (blocos, falas, resultados aprovados) e tem um
  hash. Fonte de fala: o **áudio original inteiro**, sem corte nem mudança de velocidade. Cada bloco usa o resultado
  aprovado dele, nos tempos do bloco no vídeo original.
- Vídeo **mais longo** que o bloco é cortado no fim do bloco. **Mais curto** deixa uma lacuna (preto na prévia): se
  uma fala continua dentro dela é **conflito** (a fala não é esticada), senão é **lacuna**. Diferença de até 40 ms
  (pouco mais de um quadro) é tratada como arredondamento. Imagem fica parada o bloco inteiro (só aviso).
- Bloco sem resultado aprovado, com resultado desatualizado, com arquivo ausente ou com mídia inválida/não conferida é
  **conflito** (cena faltando, cinza na prévia, fora do pacote).
- **Áudio do clip mudo por padrão**; a pessoa pode liberar por bloco (fica no histórico). Liberar num bloco com fala
  é conflito de **dupla voz**.
- Conflitos e lacunas tornam qualquer saída uma **“prévia incompleta”** (no nome do arquivo e na interface).
  **Marcar como final** exige tudo coberto, sem conflito, e **todas as falas aprovadas**; confere o hash da linha do
  tempo (mudou → nada é marcado).
- **Prévia MP4** pelo FFmpeg em segundo plano (tarefa `render_preview`): H.264/AAC, proporção do original com no
  máximo 960 de altura, 30 fps. A mesma linha do tempo reaproveita a prévia já feita.
- **Pacote CapCut** (zip): `midia/` na ordem (`01_B01_….mp4`), `audio/audio-original.m4a`, `falas.srt`,
  `tempos.csv`, `manifesto.json` (`alterlife.capcut_package/1`, `native_draft: false`, IDs, revisões e tempos em
  µs) e `LEIA-ME.txt` com a montagem manual num projeto **novo**. **Conferir pacote** lê o zip de volta e diz se IDs,
  revisões, tempos, decisões de áudio e arquivos ainda batem.
- Draft nativo do CapCut: **não feito**. Só depois de inspecionar a instalação real e um projeto descartável no
  Windows, e nunca sobrescrevendo projetos existentes.
- Migração `0008_montagem.sql` (só acrescenta: decisões de áudio por bloco e saídas); arquivos em
  `data/alterlife/projects/<id>/montagem/` (`previas/`, `capcut/`).

### O que foi entregue

- Backend: `domain/assembly.py`, `timeline/service.py` (linha do tempo), `timeline/outputs.py` (prévia, pacote,
  conferência, final), `timeline/jobs.py` (tarefa), `exports/ffmpeg.py` (prévia), `exports/capcut.py` (pacote e
  conferência). Rotas (tag "montagem"): `GET /api/projects/{id}/timeline`,
  `PUT /api/projects/{id}/timeline/blocks/{bloco}/audio`, `POST /api/projects/{id}/assembly/preview`,
  `POST /api/projects/{id}/assembly/capcut`, `POST /api/projects/{id}/assembly/capcut/verify`,
  `POST /api/projects/{id}/assembly/final`, `GET /api/assembly-outputs/{id}/file`.
- Interface: seção **3. Montagem** na página Produção (faixa por bloco, pendências com saídas editoriais, tabela com
  tempos e áudio do clip, prévia com player e download, pacote CapCut, conferir pacote, marcar como final).
- Selo: "Etapa 6 · montagem". Capturas `54-montagem-previa-incompleta.png` e `55-montagem-pacote-conferido.png`
  (52 e 53 refeitas com a seção nova).

### Entregue × executado × não validado

| Item | Situação |
| --- | --- |
| Piloto: duração 69,4 s do áudio original; tudo faltando; final recusado | **Executado:** `tests/test_montagem.py` |
| Clip menor que a fala → conflito; clip maior → cortado; áudio mudo por padrão; dupla voz | **Executado** (mesmo arquivo, vídeos sintéticos do FFmpeg) |
| Prévia real pelo FFmpeg: áudio e vídeo medidos com **69,4 s** (diferença < 50 ms), “prévia incompleta” | **Executado** (mesmo arquivo e `e2e/fluxo-etapa6.spec.ts`) |
| Pacote CapCut: IDs e tempos iguais à linha do tempo; conferido de volta; arquivo alterado detectado | **Executado** (idem) |
| Final só com tudo coberto e falas aprovadas; hash diferente → 409 | **Executado** (idem) |
| Interface (Vitest) e navegador real com axe | **Executado:** `tests/producao.test.tsx`, `e2e/fluxo-etapa6.spec.ts` |
| Suítes completas | **Executado:** pytest 413 passaram e 35 pulados; Vitest 118; Playwright 13 |
| Montar no **CapCut real** com o pacote; draft nativo | **Não validado** → [lista acumulada](#validações-no-windows-acumuladas-para-o-final) |
| Prévia no FFmpeg do Windows (precisa do libx264) | **Não validado** (idem) |

## Revisão Windows de 3caf25b (etapa 5) e correções (02/10/2026)

Relato do usuário (cópia isolada no Windows; **não executado por mim**): caminho básico funciona; três correções
antes do aceite. As três foram reproduzidas por testes que **falham no código de 3caf25b** e passam agora. Migração
nova `0007_resultados_por_item.sql` (recria só `generation_results`, copiando os dados).

| Achado | Correção | Regressão (`tests/test_flow.py`) |
| --- | --- | --- |
| Mesmos bytes com o prefixo de outro pacote voltavam ligados ao pacote antigo | Unicidade passa a ser por (projeto, hash, exportação, item): o arquivo é guardado uma vez, mas pode valer para itens diferentes; mesmo item (ou sem prefixo) continua sem duplicar; ligar à mão um item que já tem o mesmo arquivo é recusado (`already_linked`) | `test_mesmo_arquivo_com_prefixo_de_outro_pacote_cria_a_ligacao_nova` |
| `approved_results` (entrada da montagem) incluía resultado desatualizado | Resultado cujo prompt mudou ou perdeu a aprovação **não entra**; a nova versão precisa ser gerada e revisada | `test_resultado_desatualizado_nao_entra_na_selecao_da_montagem` |
| Arquivo com cabeçalho `ftypisom` sem vídeo válido podia ser aprovado | `media_check`: **ok**, **invalid** (arquivo comprovadamente inválido: aprovação recusada com `invalid_media`, a interface pede para substituir) e **unchecked** (o ffprobe faltou: a aprovação confere de novo antes e só passa se o vídeo for válido). Aprovação também recusa arquivo ausente da pasta (`file_missing`) | `test_video_invalido_nao_pode_ser_aprovado`, `test_video_sem_ferramenta_fica_por_conferir_e_e_conferido_ao_aprovar` (controle com vídeo válido), `test_arquivo_ausente_nao_pode_ser_aprovado` |

As correções da etapa 4 (revisão de d988384) entram nesta branch por merge de `claude/etapa-4`. **Não validado:**
migração 6 → 7 num banco real do Windows, geração real no Flow e formato da extensão ELTON-FLOW.

## Etapa 5 — Flow assistido — entrega (02/10/2026)

Parte da etapa 5 que não depende do Windows, pela mesma autorização da etapa 4. **Nada gera mídia, abre o Flow,
usa a extensão ou gasta créditos**: o estúdio monta o pacote, o usuário gera com a extensão dele e traz os arquivos.

### Decisões padrão tomadas (o usuário pode mudar)

- **Formato da extensão ELTON-FLOW ainda não inspecionado** (está no Windows): o pacote usa um formato próprio e
  neutro — `manifesto.json` (`alterlife.flow_export/1`, `generated: false`), `prompts.txt` (todos, na ordem),
  `prompts/<prefixo>.txt` (um por item), `referencias/<item>/` (imagens aprovadas da Biblioteca),
  `enquadramento/<item>.*` (frame do original como guia, quando houver) e `LEIA-ME.txt` ("NADA FOI GERADO").
  Adaptar ao formato real da extensão fica para depois da inspeção no Windows.
- Entra **só prompt aprovado na revisão atual**; os outros blocos aparecem como "de fora" com o motivo (sem prompt,
  ainda não aprovado, aprovação desatualizada). Sem nenhum aprovado, recusa (`nothing_approved`).
- Cada item tem um **prefixo de arquivo** `AL-<código da exportação>-B<nn>`: o arquivo gerado que voltar com esse
  prefixo no nome se liga sozinho ao item; sem prefixo (ou de outro projeto) fica **sem item** até a pessoa escolher.
- Resultado importado começa **a revisar**; só a pessoa aprova ou rejeita. Rejeitado **não some**. Um segundo
  aprovado para o mesmo bloco **pede confirmação** e o anterior fica **substituído** (continua na lista). Se o prompt
  mudar ou perder a aprovação depois da exportação, o resultado fica **desatualizado** e não pode ser aprovado.
- Mesmo arquivo importado duas vezes (SHA-256) não duplica. Vídeo é medido pelo ffprobe (duração, tamanho, áudio) e
  comparado com a duração planejada; o áudio gerado vai **mudo** na montagem (etapa 6). Limite de 500 MB por arquivo.
- Dados em `data/alterlife/projects/<id>/flow/exportacoes/` e `flow/resultados/`; migração `0006_flow_resultados.sql`
  (só acrescenta tabelas).

### O que foi entregue

- Backend: `domain/production.py`, `production/flow.py`, migração 0006 e rotas (tag "produção"):
  `GET/POST /api/projects/{id}/flow/exports`, `GET /api/flow-exports/{id}/package.zip`,
  `GET/POST /api/projects/{id}/flow/results` (corpo bruto + `X-Nome-Arquivo`),
  `POST /api/flow-results/{id}/assign`, `POST /api/flow-results/{id}/decision`, `GET /api/flow-results/{id}/content`.
  Eventos no histórico do projeto (exportação, importação, ligação, decisão).
- Interface: nova página **Produção** do projeto (`#/projeto/<id>/producao`): montar e baixar o pacote; importar os
  arquivos gerados; resultados agrupados por bloco, com aviso quando há mais de um, vídeo mais curto que o planejado
  e resultado desatualizado; escolher o item, aprovar, rejeitar e trocar o aprovado com confirmação.
- Selo da barra superior: "Etapa 5 · Flow assistido". Capturas `52-producao-resultados-para-escolher.png` e
  `53-producao-resultado-aprovado.png` em `docs/capturas/`.

### Entregue × executado × não validado

| Item | Situação |
| --- | --- |
| Exportação, manifesto, zip, recusa sem aprovados; importação, prefixo, escolha, troca, rejeição, desatualizado; vídeo real (FFmpeg) | **Executado:** `tests/test_flow.py`, 5 testes |
| Página Produção (Vitest) | **Executado:** `tests/producao.test.tsx` |
| Navegador real: pacote → download → dois PNGs feitos pelo teste (não pelo Flow) → ligar, aprovar, rejeitar; axe | **Executado:** `e2e/fluxo-etapa5.spec.ts` |
| Suítes completas | **Executado:** pytest 407 passaram e 35 pulados; Vitest 117; Playwright 12 |
| Formato da extensão ELTON-FLOW, geração real no Flow, arquivos reais de volta | **Não validado** → [lista acumulada](#validações-no-windows-acumuladas-para-o-final) |

## Validações no Windows acumuladas para o final

Por decisão do usuário (02/10/2026), as validações que dependem do Windows ficam para o fim, só quando necessárias.
Da etapa 3: o [roteiro curto](#roteiro-curto-de-validação-no-windows-fechamento-da-etapa-3) (A1–A4). Da etapa 4:

1. `scripts\start.ps1` reinstala as dependências (lock mudou: SDK MCP) e o estúdio abre; banco migra para a versão 5
   com backup.
2. `scripts\mcp-config.ps1` imprime os comandos; `claude mcp add ...` + `claude mcp list` → **Connected**.
3. Num agente real (Claude Code): ler o piloto, ver um frame, propor o visual de um bloco → nova revisão em rascunho
   no Estúdio, com o autor `agente via MCP (...)` no histórico; propor um prompt → aparece pendente na aba Prompts.
4. Aba **Direção**: gravar 5–10 s pelo microfone do Edge, transcrição pelo **TVideo real**, corrigir, confirmar;
   conferir que nenhuma tarefa nova além da transcrição apareceu. (Permissão de microfone para 127.0.0.1.)
5. *(Opcional)* Codex ou Claude Desktop, se você usar.
   Rodar também `test_processo_stdio_real` e `test_banco_ausente_recusado` (`tests/test_mcp.py`) com o pywin32 real
   (correção do isolamento stdio da revisão de d936b4d).

Da etapa 5:

6. Banco migra para a versão 7 com backup (a 7 é a correção dos resultados por item); a página **Produção** abre no piloto.
7. **Inspecionar a extensão ELTON-FLOW** (o formato que ela lê, como nomeia os arquivos que salva) para ajustar o
   pacote; enquanto isso, conferir que o pacote atual (`prompts.txt`, referências) é usável à mão no Flow.
8. Gerar 1–2 itens no Flow **com os seus créditos, quando decidir**, salvar com o prefixo `AL-…-B..`, importar e
   aprovar; conferir a duração medida e o aviso de mais curto que o planejado.

Da etapa 6:

9. Banco migra para a versão 8; na página Produção, **Montar prévia** termina e o player toca com a fala original
   inteira (69,4 s no piloto); conferir que o FFmpeg instalado tem `libx264`.
10. **Montar pacote CapCut**, abrir o zip e montar à mão num projeto **novo** do CapCut seguindo o `LEIA-ME.txt`
    (áudio original em 0 s, mídia nos tempos de `tempos.csv`, legendas do `falas.srt` se a versão aceitar); dizer o
    que foi difícil, para decidir sobre o draft nativo.
11. *(Depois, se você autorizar)* inspecionar a instalação do CapCut e um projeto descartável para estudar o draft
    nativo; nada é escrito em projetos existentes.

Das imagens automáticas no Flow (extensão AlterLife Flow) — gasta créditos **só quando você decidir**:

12. `scripts\extensao-flow.ps1`; carregar `extensao\alterlife-flow` em `chrome://extensions` (ou `edge://extensions`)
    com o Modo do desenvolvedor; desativar a ELTON FLOW original enquanto usa a fila. O banco migra para a versão 9
    com backup. Vincular pelo código (Produção → Imagens automáticas no Flow) e ligar *Conectar à fila do estúdio*:
    o estúdio mostra "Extensão disponível" e "Flow aberto".
13. **Inspeção sem gerar** (agora em `flow.google.com`, tela de conversa): num projeto do Flow, colar à mão 2–3 imagens na caixa do prompt e anotar se as miniaturas
    ficam dentro da caixa, se cada uma tem botão de remover e qual o limite de imagens (os seletores ficam em
    `extensao\alterlife-flow\selectors.js`).
14. **Primeiro aceite real: UMA cena** com uma referência: criar a fila só com ela, *Iniciar*, conferir no Flow a
    referência certa e o texto inteiro, e no estúdio a imagem "a revisar" com `AL-…-B<nn>_tentativa1…`. Relatar o que
    foi enviado, recebido e comprovado.
15. Depois, **duas cenas com referências diferentes** (blocos 01 e 02 do piloto): a segunda não pode levar anexos da
    primeira. Se algo ficar "incerto", *Procurar de novo* antes de qualquer nova tentativa.

## Falha do frame final em 885f8c4 e correções (01/10/2026)

Relatório do usuário guardado em bytes exatos:
[`falha-frame-final-885f8c4.md`](planejamento/falha-frame-final-885f8c4.md) (SHA-256
`fbf712b356a9df5275d14b89f3fe1c5ad3dbb3433ffafd49fc3db01b3c6fcdbb`). **A etapa 3 continua não aceita.** A etapa 4 não
foi iniciada.

### Relato do usuário (Windows, não executado por mim)

Projeto "Bebe tomate" (`339ac3ee-…`), tarefa `50f2b890-…`: download, registro, áudio, transcrição, leitura das imagens
e blocos concluídos; **frames falhou** com "O FFmpeg não extraiu o frame de 378.200 s." Vídeo H.264, início 0, 30 fps,
378,200000 s, 11346 quadros (o último em 378,166667 s); áudio de 378,181950 s. A seleção pedia `378199999` µs
("depois da mudança em 378,10 s", limitada a `duração − 1`), e o arredondamento ao quadro mais próximo dava
`378200000` µs — **o fim exclusivo**, onde não há quadro. Com `-ss 378.166667`, o mesmo comando gera o JPEG. Também:
`jobs.project_id` vazio nessa tarefa, embora o passo "register" tenha o `project_id`.

### O que mudou

- **Linha do tempo dos quadros** (`visual.FrameTimeline` / `video_timeline`): o primeiro e o **último quadro
  decodificável** da trilha de vídeo. O último vem do ffprobe **decodificando os segundos finais** (3 s; se nada, 30 s);
  só se isso falhar, dos metadados da trilha (início, duração, nº de quadros) e, por último, da duração do contêiner.
  A duração do contêiner (que pode incluir áudio depois da imagem) **não é mais tratada como lugar de quadro**.
- **Seleção** (`frames.select_frames(..., last_frame_us=…)`): nenhum candidato passa do último quadro — amostra
  regular, antes/depois de cada mudança e representativo do bloco. Quando um pedido cai depois dele, o candidato vai
  para o último quadro e ganha o motivo **"último quadro do vídeo"** (além do motivo original). A linha do tempo fica
  registrada nos parâmetros da seleção (`frame_timeline`).
- **Extração** (`extract_frames(..., timeline=…)`): cada instante vai ao início do quadro mais próximo **dentro** do
  intervalo; o instante gravado é o do quadro extraído (o mesmo arredondamento na seleção, na extração e no
  registro). Se um quadro **dentro** do vídeo não decodificar, a falha é dita como tal (`frame_not_decoded`, com o
  último quadro conhecido e a origem dessa informação) e **nenhuma outra imagem é usada no lugar**.
- **Taxas NTSC**: "29.97", "23.976", "59.94"… viram 30000/1001, 24000/1001, 60000/1001 (antes, 2997/100: o quadro
  certo era extraído, mas o instante registrado ficava 2 µs fora).
- **Retomar a mesma tarefa**: a linha do tempo é calculada no passo de frames (não no preparo), e nenhum formato de
  saída dos passos anteriores mudou; então **Retomar** a tarefa que falhou reaproveita download, registro, áudio,
  transcrição, leitura das imagens e blocos, e refaz só frames em diante.
- **Tarefa de link ↔ projeto**: o vínculo é gravado assim que o passo "register" termina (ou é reaproveitado ao
  retomar). Para tarefas antigas sem o vínculo, a visão e a lista por projeto o leem do resultado do "register"
  (**só leitura**: nada é regravado ao abrir o estúdio). Assim a tarefa que falhou aparece na página **Análise** do
  projeto, com **Retomar**.

### Pendências enviadas antes (interpretação)

As descrições de "isolamento do cache de modelos" e "texto da comparação de falas" **não chegaram a esta sessão** (só
a menção na mensagem). Tratei pelo que o código e a revisão anterior indicam; **se era outra coisa, reenvie**:

- **Isolamento do cache de modelos**: os testes ainda procuravam modelos em `~/.cache/whisper` e no cache do Hugging
  Face de quem os roda (no seu Windows, o cache real do TVideo mudaria as listas e as verificações de modelo
  ausente). Agora a fixture dos testes não olha caches do usuário (`model_cache_dirs=()`); chave nova
  `[ferramentas] procurar_modelos_nos_caches` (padrão `true`; o E2E usa `false`). Teste com uma pasta pessoal falsa
  que tem `small` e `medium` nos caches: os testes não os veem; o estúdio, com o padrão, vê.
- **Texto da comparação de falas**: (a) diz o que foi comparado (ferramenta e modelo, inclusive "configuração do
  TVideo") e contra quê (as suas falas aprovadas, ou as atuais do projeto, nem todas aprovadas); (b) diz o que a
  diferença mede ("palavras trocadas, a mais ou a menos", texto inteiro em minúsculas e sem pontuação); (c) "N **de M**
  falas da referência" pareadas; (d) **sem fala pareada não mostra mais "0,00 s"**, diz que o desvio não foi medido;
  (e) com as falas mantidas, não sugere mais o "perfil preciso" (indisponível com o seu TVideo); (f) o ponto de
  inspeção do limite 02/03 mostrava o nome interno `visual_change`; agora "mudança visual".

### Commits

| Commit | O que é |
| --- | --- |
| `1c861ec` | Último quadro decodificável, seleção e extração limitadas, NTSC exato, retomada e vínculo da tarefa de link, isolamento dos caches de modelos, texto da comparação de falas |
| commit deste STATUS | Relatório da falha (bytes exatos), STATUS, OPERACAO, exemplo de configuração, captura 46 (texto novo da comparação) |

### Entregue × executado × não validado

| Item | Situação |
| --- | --- |
| Correções acima | **Entregue** |
| **Regressões falhando no código entregue (`885f8c4`)**, numa cópia separada: os 7 testes de `test_frames_fim_do_video.py` (fim exclusivo, linha do tempo, áudio mais longo que a imagem, NTSC, vídeo de um quadro, falha real explícita, seleção limitada) e os 2 de `test_retomar_tarefa.py`. A tarefa inteira com corte de cena perto do fim falhou ali com **"O FFmpeg não extraiu o frame de 2.200 s."** — o mesmo padrão do relato | **Executado na nuvem**: falharam antes da correção e passam depois |
| `pytest`: **386 passaram**, 35 não executados (32 precisam de PowerShell, 3 do `cmd.exe`); **383 sem `test_atualizador.py`** (eram 373); Ruff (`check` e `format --check`) limpo; 54 hashes do `pacote/` conferidos | **Executado na nuvem, passou** (Python 3.11.15, FFmpeg 6.1.1) |
| Retomar a mesma tarefa de link depois de uma falha em frames: mesma tarefa (tentativa 2), **vTower e TVideo chamados uma vez só**, os passos anteriores com o mesmo `finished_at`, projeto com as falas e o último quadro | **Executado na nuvem, passou** (`test_retomar_a_mesma_tarefa_sem_baixar_nem_transcrever_de_novo`, falha simulada no passo de frames) |
| Interface: `tsc`, **108 testes Vitest** e build | **Executado na nuvem, passou** |
| E2E Playwright, 9 testes | **Executado na nuvem, passou** (9 testes; 28 auditorias axe, 0 violações; rodado 2 vezes, a última com o código final) |
| **A sua tarefa `50f2b890-…` retomada no seu banco** | **Não validado** (só no seu Windows; ver roteiro) |
| Vídeo real de 378,2 s | **Não executado aqui** (não tenho o arquivo); o caso foi reproduzido em escala com vídeos sintéticos |

### Roteiro de retomada no Windows

1. Feche o estúdio e atualize pela branch `claude/brave-fermat-zuqffm`. **Não apague nem recrie a tarefa.**
2. Testes (opcional): `backend\.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_atualizador.py` →
   **383 coletados**, sem achar as suas ferramentas nem os seus modelos.
3. Abra o estúdio → projeto **Bebe tomate** → **Análise**: a tarefa que falhou aparece ali (antes não aparecia, por
   falta do vínculo). Clique em **Retomar**.
4. Esperado: os passos até "Sugerir blocos" aparecem como já feitos (sem download nem transcrição de novo); o passo
   "Escolher e extrair os frames" roda (mostra "Conferindo o último quadro do vídeo…" no começo) e a tarefa termina. Em **Frames observados**, o último frame fica em **378,17 s** (não 378,20 s), com os motivos
   "depois da mudança em 378,10 s" e "último quadro do vídeo".
5. Se falhar de novo, mande a mensagem inteira do passo (agora diz o último quadro conhecido e de onde veio).

## Revisão Windows de 7509e66 e correções (01/10/2026)

Relatório do usuário guardado em bytes exatos:
[`revisao-windows-7509e66.md`](planejamento/revisao-windows-7509e66.md) (SHA-256
`aad97d182000fb9097e5983ba9070969a682e2e27e8bc65459d6690ff208d15d`). **A etapa 3 não está aceita.** A etapa 4 não
foi iniciada.

### Relato do usuário (executado por ele no Windows, não por mim)

- Atualização real pelo `baixar-ou-atualizar.bat` (via `cmd.exe`), `b9a68c9` → `7509e66`, retorno 0; arquivos de
  dados e `alterlife.toml` com hashes iguais antes e depois; árvore Git limpa.
- Backend sem `test_atualizador.py`, com o FFmpeg do Chocolatey: **358 passaram, 2 falharam, 1 pulado** (link
  simbólico). Ruff passou. Interface: 103 testes, tipos e build. E2E no Edge: 9 fluxos (vTower/TVideo simulados).
- Migração 2 → 3 numa **cópia** do banco: as 21 tabelas anteriores preservadas e o backup igual ao banco de
  partida. O banco real continua na versão 2.
- Diagnóstico real: vTower e TVideo disponíveis. **Transcrição real offline** dos primeiros 12 s do piloto pelo
  adaptador do estúdio: 4 falas, idioma `en`, ~2,09 s de chamada (não comprova a qualidade da transcrição completa).

### Achados e correções

| Achado da revisão | O que mudou | Prova executada na nuvem |
| --- | --- | --- |
| **P1 — vTower real exige `destino: Path` do arquivo final**; o estúdio mandava texto de pasta e falhava antes da rede (`AttributeError: 'str' object has no attribute 'parent'`) | O script de apoio separa os papéis *destino-arquivo* (`destino`, …) e *destino-pasta* (`pasta`, `output_dir`, …) e converte caminhos para `Path` quando a anotação do parâmetro pede. O adaptador passa `<pasta da tarefa>\video.mp4`. Como o vTower renomeia o que baixou para esse nome, a extensão guardada passa a sair do **conteúdo** (ffprobe: MP4, Matroska, WebM…) | **Falha reproduzida antes da correção**, numa cópia de `7509e66`, com a regressão nova: `O vTower falhou: AttributeError 'str' object has no attribute 'parent'`. Depois: `test_download_com_o_contrato_real_do_vtower` (vTower simulado com a assinatura relatada: `destino.parent.mkdir`, `cookiefile` só por palavra-chave, produzido renomeado para o destino) e `test_extensao_vem_do_conteudo_quando_o_nome_nao_corresponde` passam |
| **P1 — cookies**: sem `cookiefile` (ou `None`), o vTower usa `~/vTower/.vtower/cookies.txt`, que existe no seu computador | O estúdio **sempre** passa um `cookiefile` **vazio** (só o cabeçalho do formato Netscape), criado numa pasta temporária dele e apagado ao fim; o arquivo padrão não é lido, copiado, alterado nem apagado. Se a função não tiver parâmetro de cookies, o estúdio **não a chama** (`cookies_not_controllable`). O Ambiente diz isso | `test_download_nunca_usa_os_cookies_padrao_do_vtower`: pasta pessoal falsa (`HOME`/`USERPROFILE` do teste) **com o arquivo padrão presente**; o vTower simulado registra que recebeu o arquivo vazio do estúdio (0 cookies) e o padrão fica byte a byte igual. Controle: `test_o_vtower_simulado_reproduz_o_fallback_real_de_cookies` (sem `cookiefile`, o simulado usa o padrão, como o real). `test_vtower_sem_parametro_de_cookies_nao_e_chamado` |
| **P2 — testes acham as ferramentas reais**: `test_link_sem_vtower_configurado…` esperava 503 e recebeu 202 porque achou o seu vTower | A fixture `settings` não procura na Área de Trabalho (`tool_search_dirs=()`). Chave nova `[ferramentas] procurar_na_area_de_trabalho` (padrão `true`); o E2E usa `false` | `test_testes_nunca_procuram_as_ferramentas_reais`. **Não reproduzido aqui** (não há vTower real na nuvem) |
| **P2 — UTF-8 da saída do processo**: `ol�` em vez de `olá` | Contrato escrito no executor (`jobs/process.py`): a saída é lida como UTF-8 e quem chama faz o filho escrever em UTF-8. O teste passou a rodar o filho com `-X utf8`, como o script de apoio das ferramentas; a resposta delas vem por arquivo JSON (não depende disso) | `test_subprocesso_com_argumentos_separados_e_saida`; reprodução em qualquer sistema (`print(chr(0xE1))` em latin-1 → `U+FFFD`): `test_saida_fora_de_utf8_vira_caractere_de_substituicao`; `test_ferramentas_rodam_com_utf8_explicito` confere `-B -X utf8` e `PYTHONUTF8`/`PYTHONIOENCODING` |
| **P2 — TVideo real**: `transcribe_audio(audio_path, language=None)`, modelo na configuração dele, sem `model`/`word_timestamps`; lista de modelos com ChromaDB/ONNX; GPU concluída pelo torch | **Capacidades** lidas da assinatura (modelo, idioma, tempos por palavra). Com o TVideo atual: o modelo usado é o da **configuração dele** (`config.whisper_model`, só lido); perfil básico = esse modelo; **perfil preciso indisponível** com o motivo; tempos por palavra **não pedidos**, com o motivo registrado e um ponto de atenção. O registro separa **solicitado × aplicado** (`model_requested`, `model`, `model_source`, `word_timestamps_requested`, `word_timestamps_unavailable`). Lista só de modelos **Whisper** (`<nome>.pt`, `ggml-<nome>.bin`, pastas `*whisper-<nome>` do Hugging Face/CTranslate2). GPU vira **detecção** (CTranslate2; torch só com openai-whisper instalado) e nunca "o dispositivo usado"; `device` fica `null` ("não medido") | `test_tvideo_real_capacidades_perfis_e_modelos` (com `.bin` de ChromaDB e `.onnx` de embeddings na pasta: ficam de fora), `test_tvideo_real_transcreve_com_o_modelo_dele_e_sem_palavras`, `test_tvideo_real_perfil_preciso_nao_e_chamado`, `test_deteccao_de_dispositivo_nunca_afirma_o_dispositivo_usado`, `test_tvideo_com_o_contrato_real_registra_o_modelo_dele_e_a_falta_de_palavras` (job inteiro) e Vitest/E2E do Ambiente e das opções |

O vTower e o TVideo simulados (backend e E2E) agora reproduzem **as assinaturas relatadas**; continuam simulados.

### Pendências da etapa 3 (atualizadas após o aceite do fluxo)

| Requisito | Situação |
| --- | --- |
| Download real pelo vTower com o `cookiefile` vazio; o yt-dlp real recebendo esse arquivo; extensão real do baixado | **Download real feito pelo usuário** (Bebe tomate, com `885f8c4`; e o **piloto**, com `cookiefile` vazio explícito) e fluxo aceito com `7ec44c6`. **Numa execução, tamanho e data do `cookies.txt` padrão ficaram iguais** (relato do usuário); isso não comprova todas as execuções nem a integridade das pastas |
| Transcrição completa do piloto pelo TVideo real e **comparação** contra o estado real das suas aprovações | **Transcrição completa do piloto pelo TVideo real: funcionou** (relato do usuário). **Relatório comparativo com essa transcrição: pendente no Windows** (roteiro, passo 2) |
| Perfil preciso (comparar um modelo maior com o base) | **Limitação da integração atual** (decisão do usuário, 01/10/2026): o TVideo instalado não recebe o modelo |
| Tempos por palavra (alinhamento) | **Limitação da integração atual** (decisão do usuário); nenhum alinhador separado avaliado |
| Dispositivo efetivo (CPU/GPU) da transcrição | **Limitação da integração atual** (decisão do usuário): o TVideo não informa; o relatório diz "não informado" |
| OCR (3D) | **Adiado formalmente** (decisão do usuário) |
| Tradução sob pedido | **Adiada formalmente** (decisão do usuário) |
| Anotações de sons fora da fala exportada | **Entregue** (aba Sons; testado na nuvem); validação no Windows pendente |
| Relatório comparativo | **Entregue** (página Análise; testado na nuvem); validação no Windows pendente |
| Três vídeos de referência distintos | **Pendente no Windows** (roteiro, passo 4) |
| Etapa 3 inteira no Windows (Edge, caminhos com espaço e acentos, `taskkill` no cancelamento, migração do banco real) | **Não validado** (a migração foi validada por você numa cópia) |
| Retomar a tarefa real que falhou no frame final (Bebe tomate, `50f2b890-…`) | **Validado pelo usuário com `7ec44c6`**: concluiu com 40 blocos, 94 falas e 159 frames, conferidos no início, no meio e no fim |

### Commits

| Commit | O que é |
| --- | --- |
| `f568816` | Contratos reais do vTower e do TVideo, cookies explícitos, extensão pelo conteúdo, testes isolados e UTF-8 |
| commit deste STATUS | Relatório da revisão (bytes exatos), STATUS, OPERACAO, exemplo de configuração, capturas 01–47 refeitas |

### Entregue × executado × não validado (esta rodada)

| Item | Situação |
| --- | --- |
| Correções acima, docs e capturas | **Entregue** |
| `pytest`: **376 passaram**, 35 não executados (32 precisam de PowerShell, 3 do `cmd.exe`); **373 sem `test_atualizador.py`** (eram 361 na sua rodada); 105 são da etapa 3; Ruff (`check` e `format --check`) limpo; 54 hashes do `pacote/` conferidos pelo gancho | **Executado na nuvem, passou** (Python 3.11.15, FFmpeg 6.1.1) |
| Interface: `tsc`, **105 testes Vitest** (8 arquivos; 22 da etapa 3) e build | **Executado na nuvem, passou** (Node 22.22.0) |
| E2E Playwright, **9 testes**, com vTower/TVideo simulados nos contratos reais; 28 auditorias axe, 0 violações; sem erros de página ou de console | **Executado na nuvem, passou** (Chromium 141; rodado 2 vezes nesta rodada, a última com o código final) |
| Conferência visual (capturas 41 e 47; corrigido: a linha "TVideo disponível…" longa descia para baixo do ícone) | **Feita** |
| Seu vTower, seu TVideo, download real, transcrição completa | **Não validado** (ver pendências) |

### Roteiro de validação no Windows (etapa 3)

Feche o estúdio e atualize pela branch `claude/brave-fermat-zuqffm` (`baixar-ou-atualizar.bat` ou `git pull`). **A
primeira abertura do estúdio migra o seu banco real de 2 para 3**, com o backup `studio-v2-….sqlite3` antes (você já
validou numa cópia); se preferir, copie antes a pasta `data\alterlife` inteira.

1. **Testes:** `cd backend` e `.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_atualizador.py`. Esperado:
   **383 coletados** (eram 373 antes da correção do frame final), incluindo os 2 que falharam (`test_link_sem_vtower_configurado_e_indisponivel_e_nada_entra_na_fila`
   e `test_subprocesso_com_argumentos_separados_e_saida`), sem achar as suas ferramentas.
2. Abra `scripts\iniciar.cmd`. **Projetos**: o piloto e os outros projetos como estavam.
3. **Ambiente › Ferramentas locais › Verificar as ferramentas.** Esperado:
   - vTower — *Aceita*: "destino: arquivo final (Path) · cookies: o estúdio passa um arquivo vazio".
   - TVideo — *Aceita*: "modelo escolhido pelo estúdio: não · idioma: sim · tempos por palavra: não"; *Modelo usado*:
     o da configuração do TVideo; *Modelos*: só os de transcrição (sem ChromaDB/ONNX); *Perfis*: básico com o modelo
     dele, preciso indisponível; *GPU (detecção)*: o que o CTranslate2 vê, dito como detecção.
   Anote o que vier diferente.
4. **Vídeo local primeiro:** *Novo projeto › Vídeo do computador* → um vídeo curto seu → *perfil básico* →
   **Enviar e analisar**. Na **Análise**: "TVideo · Whisper <modelo> (configuração do TVideo) … sem tempo por palavra
   (a ferramenta não oferece)" e o ponto "Tempos por palavra indisponíveis".
5. **Piloto completo com o TVideo real:** projeto do piloto › **Análise** → *perfil básico* → **Analisar**. Esperado:
   *Proposta para comparar*, o Estúdio sem mudança e a comparação contra a sua **referência humana** (diferença de
   palavras e de tempos, os dois pontos de inspeção). Anote os números e o tempo da transcrição.
6. **Cancelar e retomar** uma análise; **fechar o estúdio no meio** de outra e abrir de novo.
7. **Só então, um link autorizado:** *Novo projeto › Link público* → **Baixar e analisar**. Esperado: o download
   termina e o projeto aparece; se a plataforma pedir login, a tarefa para e explica. Para conferir os cookies sem
   abrir o arquivo: a data de modificação de `%USERPROFILE%\vTower\.vtower\cookies.txt` igual à de antes.
8. **Ferramentas intactas:** as pastas `vtower` e `Tvideo` sem arquivos novos ou alterados (`git status` delas, se
   forem repositórios).
9. *(Opcional)* E2E no Edge: `cd frontend`, `npm run build`, `$env:ALTERLIFE_E2E_CHANNEL = "msedge"`,
   `npx playwright test` (9 testes, ferramentas simuladas).
10. Mande o resultado: textos do Ambiente, números do piloto, tempos e o que falhou ou confundiu.

## Etapa 3 — entrega (01/10/2026)

> **Entrega original (`7509e66`).** A revisão no Windows achou contratos diferentes nas ferramentas reais; onde esta
> seção e a [revisão de 7509e66](#revisão-windows-de-7509e66-e-correções-01102026) divergem, vale a revisão (ex.: o
> vTower recebe o arquivo final e um `cookiefile` vazio; com o TVideo instalado não há perfil preciso nem tempos por
> palavra).

Autorizada pelo usuário depois de a revisão de `b9a68c9` passar no Windows: "importação de vídeo local ou por URL,
análise e transcrição, sugestão de blocos e referências visuais revisáveis", preservando a comparação com o piloto e
a separação entre limites visuais, tempos das falas e frames de referência. Base: o plano do `pacote/` e o
[adendo de continuidade](planejamento/continuidade-2026-10-01.md) (jobs, ferramentas, 3A–3D, comparação). Direção
registrada **antes de codificar**: [`docs/design/etapa3.md`](design/etapa3.md). **A etapa 4 não foi iniciada.**

### O que foi entregue

- **Tarefas duráveis (jobs) em SQLite**, com worker único no próprio servidor: fila, passos com progresso, saída e
  erro, *lease* renovado enquanto o passo roda, cancelamento que encerra o processo filho (e os netos), nova
  tentativa que reaproveita os passos já feitos com a mesma entrada (hash), mesma chave → mesmo job. Na partida,
  tarefas com *lease* vencido são reconciliadas: passo local volta sozinho para a fila; passo de rede fica
  **Interrompido** e espera o usuário (*Retomar*).
- **Ferramentas locais** (`integrations/local_tools.py`): o vTower e o TVideo rodam como **processos separados, no
  Python do ambiente virtual deles**, por um script de apoio só com biblioteca padrão (sintaxe do Python 3.8),
  argumentos separados, tempo limite e troca por JSON; o estúdio inspeciona a função e a **assinatura** e só chama
  se reconhecer os parâmetros. Pastas detectadas na Área de Trabalho (também a do OneDrive) ou configuradas em
  `[ferramentas]`. **Nada é gravado nas pastas delas** (testado com fotografia da pasta antes e depois). Login ou
  cookies pedidos pela plataforma → a tarefa para e explica; não contorna. **Modelos não são baixados**: o estúdio
  procura o arquivo do modelo antes de chamar o TVideo (o `openai-whisper` baixaria sozinho um modelo ausente; o
  modo offline do Hugging Face não o impede) e, sem ele, diz o tamanho e onde procurou; o diagnóstico mostra o
  modelo de cada perfil (configurado? no computador?) e a interface desabilita, com o motivo, o perfil que não pode
  rodar.
- **Vídeo novo**: arquivo do computador **enviado pelo navegador** (o servidor nunca recebe caminho; limite de 4 GB
  configurável; corpo recusado em fluxo se passar do limite) ou **link público** pelo vTower (só `http(s)` público,
  sem usuário/senha, sem endereço local). O original é guardado com SHA-256, duração, imagem, codecs, rotação e
  **todas as trilhas de áudio**; o mesmo vídeo não duplica o projeto sem pedido.
- **Análise** (só FFmpeg/ffprobe e Python puro; nenhuma dependência nova):
  - **3A** — trilha escolhida extraída em WAV 16 kHz; envelope de volume; **pausas relativas ao próprio áudio** e
    **som sem fala transcrita**; transcrição pelo TVideo (perfil básico = Whisper `base`, linha de base do piloto;
    perfil preciso = modelo de `tvideo_modelo_preciso`, só se já estiver no computador; ou sem transcrição; ou, em
    projeto com falas, *manter as falas atuais*), com tempos por palavra quando a função aceita; falas conferidas
    (vazias, fora da duração, fora de ordem, palavras incoerentes) e cada correção dita em nota. Ferramenta,
    função, modelo, idioma, versões, tempo e memória de pico ficam registrados (a GPU aparece no diagnóstico).
  - **3B** — leitura das imagens em escala reduzida (até 4 quadros/s): mudança entre quadros, exposição, contraste,
    nitidez; picos **relativos ao vídeo** (mediana + 6·MAD) relidos na taxa original para separar **corte** de
    **transição gradual** (com a janela). Frames: amostra regular, antes e depois de cada mudança (fora da
    janela de transição) e um **representativo por bloco** (nítido, bem exposto, fora de transição); parecidos ficam
    no mesmo grupo sem perder o instante.
  - **3C** — blocos por programação dinâmica (mínimo/alvo/máximo) sobre mudanças visuais, pausas e intervalos
    entre falas; um limite que cai numa fala vai para o intervalo vizinho (≤ 0,8 s), senão fica e a fala é marcada
    como **atravessando**; trecho longo sem pista recebe divisão regular **dita como tal**; cobertura contínua de 0
    à duração. Cada limite guarda o método e as evidências. **Pontos de atenção** com motivo: fala duvidosa (quando
    a ferramenta informa), palavra sem tempo, fala atravessando limite, transição ambígua, bloco sem frame nítido,
    som sem fala.
  - **3D (OCR)** — **adiado** (opcional no adendo, fora do pedido de início; sem Tesseract aqui para validar).
- **Gravação revisável**: projeto novo recebe blocos, falas e frames como **"Precisa revisar"** numa transação só
  (nada aprovado). Projeto com trabalho humano recebe uma **proposta**: só as camadas da análise; blocos, falas,
  revisões e aprovações não mudam; frames podem ser **adotados um a um**.
- **Comparação** (nas propostas): limites da referência × sugerido mais perto (distância e método), blocos sem
  frame nítido, frames escuros/pouco nítidos/em transição e, quando a análise transcreveu, diferença de palavras e
  de tempos contra as falas do projeto. A referência é rotulada **humana** (tudo aprovado), **parcial** ou
  **automática** ("não é referência humana"). No piloto, os **pontos de inspeção** do limite 02/03 (16,5 s) e do
  riso (~16 s). "Manter as falas" não compara as falas com elas mesmas.
- **Interface**: *Novo projeto* com **Vídeo do computador** e **Link público** (opções de falas, idioma da fala,
  trilha); progresso por passo com cancelar e retomar; **Projetos › Tarefas em andamento**; página **Análise** do
  projeto (resumo, limitações, pontos com *Ir ao trecho*, limites com evidência, frames com medidas e *Mostrar
  todos*, falas, comparação; *Analisar de novo*); Estúdio de projeto sem blocos mostra a análise em andamento;
  **Ambiente › Ferramentas locais**.

**Seus dados:** a migração `0003` **só acrescenta tabelas** (tarefas, passos, execuções da análise, falas, frames,
limites e pontos da análise), com o backup `studio-v2-…` antes. Nenhuma tabela existente muda; nada é regravado ao
abrir. Nenhum dado real foi acessado daqui.

### Commits

| Commit | O que é |
| --- | --- |
| `16f6ab3` | Planejamento: evolução futura da Biblioteca (imagem e reutilização), sem implementar |
| `360d200` | Direção da etapa 3 (antes de codificar) |
| `eea6b84` | Jobs duráveis em SQLite com worker único |
| `e44fd61` | Diagnóstico e execução do vTower e do TVideo por subprocesso |
| `10eb675` | Vídeo novo por arquivo enviado ou link público (vTower) |
| `a6129b4` | 3A/3B: leitura das imagens e do áudio, relativa ao próprio vídeo |
| `1345862` | Correção de lint (ruff B023) que escapou num commit anterior |
| `f1f1ed5` | 3B/3C: blocos candidatos com evidência, frames e pontos de atenção |
| `00e69de` | Análise de ponta a ponta pelo job, gravação revisável e comparação |
| `6b1a432` | Interface: vídeo do computador, link, tarefas e página Análise |
| `e105e1e` | Revisão visual, modelo conferido antes da transcrição, comparação sem "falas contra elas mesmas", E2E |
| commit deste STATUS | `OPERACAO.md`, `README.md`, exemplo de configuração, capturas 01–47, STATUS |

### Entregue × executado × não validado

| Item | Situação |
| --- | --- |
| Etapa 3 (backend, interface, testes, docs) | **Entregue** |
| `pytest`: **364 passaram**, 35 não executados (32 precisam de PowerShell, 3 do `cmd.exe`); Ruff (`check` e `format --check`) limpo; 54 hashes do `pacote/` conferidos pelo gancho | **Executado na nuvem, passou** (Python 3.11.15, FFmpeg 6.1.1) |
| Desses, **93 são da etapa 3**: jobs (15), ferramentas locais (22), importação (19), mídia e áudio (12), blocos/frames/pontos/comparação (19), ponta a ponta pelo job (6) — com vídeos sintéticos gerados pelo FFmpeg (cortes secos, dissolução, cena escura, cena desfocada, vídeo parado, sem áudio, duas trilhas, pausas, som sem fala) | **Executado na nuvem, passou** |
| Interface: `tsc`, **103 testes Vitest** (8 arquivos; 20 da etapa 3) e build Vite | **Executado na nuvem, passou** (Node 22.22.0) |
| E2E Playwright, **9 testes** (4 da etapa 3: vídeo do computador, link pelo vTower, reanálise do piloto, Ambiente) — servidor real, FFmpeg real, piloto real | **Executado na nuvem, passou** (Chromium 141, Playwright 1.56.1; suíte em ~1,9 min; rodada 5 vezes, todas passaram; depois da última só mudou a busca de modelo por id `org/nome` do Hugging Face, coberta pelo pytest) |
| Axe-core (WCAG 2.2 A/AA): **28 auditorias** (7 novas), 0 violações; nenhum erro de página ou de console nos 9 E2E | **Executado, passou** |
| Conferência visual: capturas 41–47 novas (`docs/capturas/`); 01–40 refeitas (cabeçalho "Etapa 3", Novo projeto com quatro origens, Ambiente com as ferramentas locais). Corrigido depois dela: texto das opções espremido, decimal com vírgula na mensagem do vídeo, painel da tarefa centralizado, "torch não instalado" (vira silêncio: sem torch não se sabe se há GPU), "desfocado" → "pouco nítido" (a nitidez é relativa: pode ser só uma cena lisa), tempos fora da ordem, proposta com a comparação no fim, frames pretos na captura de página inteira, perfil preciso selecionável sem estar configurado (agora desabilitado com o motivo), modelo pequeno mostrado como "0 MB" | **Feita** |
| **vTower e TVideo nos testes** | **SIMULADOS** — na entrega original, com assinaturas inferidas do piloto (`baixar(url, destino)` com pasta; `transcribe_audio(audio_path, model, language, word_timestamps)`), que **não eram as reais**; corrigido na revisão |
| Transcrição real com Whisper (qualquer perfil) | **Não executada**: o TVideo não existe aqui e os modelos Whisper não podem ser baixados (403 pelo proxy) |
| Download real de link (vTower/yt-dlp) | **Não executado** (o vTower não existe aqui; nenhum download de plataforma foi feito) |
| Seu vTower e seu TVideo: pastas, `.venv`, **assinaturas reais**, versões, modelos, GPU | Na entrega original, **não validado**; a revisão Windows mostrou os contratos reais (ver a revisão) |
| Etapa 3 no Windows (Edge, caminhos com espaço e acentos, `taskkill` no cancelamento, migração `0003` no seu banco) | **Não validado** |

### Reanálise do piloto na nuvem (inspeção, não aceite)

Projeto do piloto importado (12 blocos e 31 falas **automáticos**, nada aprovado) → *Analisar* com *manter as falas*
(sem transcrever: aqui não há Whisper). Medido pelo E2E e pelo teste do backend, com o vídeo HEVC original:

- **Leitura:** 278 quadros a 4 por segundo; **0 cortes secos e 9 transições graduais** (dissoluções de ~0,33 s);
  10 limites sugeridos; 58 frames em 38 grupos (2 escuros, 0 pouco nítidos, 2 em transição); 12 de 12 blocos da
  referência com pelo menos um frame nítido, bem exposto e fora de transição. Tempos: preparar 0,3 s, imagens
  ~5 s, frames ~2 s, o resto abaixo de 0,1 s (4 CPUs, sem GPU; variam pouco entre rodadas).
- **Limites × referência automática:** 7 de 11 com um sugerido a até 0,5 s (mediana 0,26 s). Os outros 4: 25,00 s
  (sugerido 26,40 s), e 31,00/36,70/38,50 s, onde não há pista visual nem pausa e a análise fez uma **divisão
  regular dita como tal** (33,92 s). **A referência é automática**: distância não é erro.
- **Pontos de inspeção:** limite 02/03 → sugerido 16,53 s (transição gradual de 16,37 a 16,70 s), 0,03 s da
  referência de 16,50 s; a análise não decide sozinha onde o bloco começa. **Riso (~16 s): não marcado** — o som de
  fundo é contínuo e não há pausa nem "som sem fala" ali; nada foi acrescentado à transcrição.
- **Falas:** não comparadas (mantidas). A comparação de transcrição contra a **sua** referência humana só pode ser
  feita no Windows, com o TVideo real.

### Etapa 3 × adendo de continuidade

Atualizada depois da revisão de `7509e66`. **Nada aqui é aceite**: a etapa 3 não está aceita.

| Item do adendo | Situação |
| --- | --- |
| Jobs (tentativa, progresso, lease, outputs, erro), worker único, reconciliação, mesma chave reaproveita | Entregue e testado |
| Diagnóstico configurável do vTower/TVideo sem copiar ambientes; subprocessos isolados; falta de cv2 não bloqueia (FFmpeg) | Entregue; testado com ferramentas simuladas; **não validado com as reais** |
| Arquivo local e URL pública; bloqueio de login explicado sem contornar | Entregue; download real não executado |
| Fluxo visível com progresso por passo, cancelamento, indisponibilidade e próxima ação; rascunho nunca aprovado | Entregue e testado |
| Testes com adaptadores simulados: indisponível, tempo esgotado, arquivo ausente, cancelamento, retomada | Entregue e testado |
| 3A: mídia/trilhas/hash preservados; trilhas expostas; idioma da fala ≠ do projeto ≠ de tradução | Entregue (o idioma da fala é escolhido antes; o detectado entra no projeto só se ele estava "indefinido") |
| 3A: perfil preciso comparado ao base, com modelo, tempo e memória | **Indisponível com o TVideo instalado** (ele não recebe o modelo); registro de modelo/tempo/memória entregue |
| 3A: alinhamento por palavra | **Indisponível com o TVideo instalado** (não aceita `word_timestamps`; o motivo fica registrado); com uma função que aceite, o estúdio pede e confere; **nenhum alinhador separado foi avaliado** |
| 3A: risos/sons/fala duvidosa para revisão, sem inventar palavras | Pontos "som sem fala" e "fala duvidosa"; **anotações de sons fora da fala exportada: entregues em 01/10/2026** (aba Sons; sugestões com origem e incerteza) |
| 3A: tradução sob pedido | **Adiada formalmente** (decisão do usuário, 01/10/2026) |
| 3B e 3C | Entregues e testados (verificações do adendo cobertas pelos vídeos sintéticos; dividir/unir/ajustar já existiam) |
| 3D: OCR opcional | **Adiado formalmente** (decisão do usuário, 01/10/2026) |
| Referência humana no mesmo arquivo do piloto; comparação base × nova | Comparação entregue; **a comparação humana real completa está pendente** (a referência é a sua revisão no Windows; na nuvem só houve falas mantidas ou simuladas) |
| Três referências distintas (fala clara, música/ruído, edição rápida com legendas) e relatório comparativo | **Relatório entregue em 01/10/2026**; os três vídeos ficam para o Windows; o perfil padrão continua o básico (o preciso é limitação da integração atual) |
| Interfaces `enqueue_job`, `get_job`, `cancel_job`, `probe_local_tools` | Com esses nomes |
| `analyze_local_media(source_id)` e `import_public_url(project_id, url)` | Como `enqueue_analysis(project_id, media_id, …)` e `enqueue_url_import(url, …)`; o link cria um **projeto novo** (o plano do pacote começa por vídeo novo) |

### Roteiro original (substituído)

O roteiro desta entrega foi seguido em parte pelo usuário na revisão de `7509e66`; o roteiro atual está em
[Roteiro de validação no Windows (etapa 3)](#roteiro-de-validação-no-windows-etapa-3).

## Refino da etapa 2 (01/10/2026)

Pedido do usuário depois de experimentar `a7beead`: [`refino-etapa2-2026-10-01.md`](planejamento/refino-etapa2-2026-10-01.md)
(bytes exatos; SHA-256 `baeea4b1723eb2b0bd0d39f1730e7639b40440c91d3bde67c13323020c07a15d`). Direção registrada
**antes de codificar**: [`docs/design/refino-etapa2.md`](design/refino-etapa2.md).

> **Revisado pelo usuário no Windows** (relato de 01/10/2026, não executado por mim): `b9a68c9` passou com 267
> testes do backend, 83 da interface e os cinco fluxos completos no Edge, incluindo a auditoria de contraste; os
> dados dele foram preservados.

### O que mudou (entregue)

- **Páginas próprias do projeto: Estúdio · Biblioteca · Prompts.** Endereços `#/projeto/<id>` (com `?bloco=`),
  `…/biblioteca`, `…/biblioteca/<item>?passo=…`, `…/biblioteca/novo?tipo=…`, `…/prompts/<cena>`; o nome do projeto e
  a navegação com contadores aparecem nas três; a cena passa entre Estúdio e Prompts pelo endereço; "sair sem
  salvar" protege as três. O Estúdio fica com Storyboard, Transcrição e Histórico.
- **Biblioteca:** cartões com imagem, estado, *Falta aprovar: …* e **Próximo passo**; filtros por tipo. Dois
  caminhos: **Criar meu personagem** (e *Novo cenário*, *Novo objeto*) e **Usar o exemplo do piloto** — só no
  projeto do piloto (reconhecido pelo vídeo de origem, nunca pelo nome) e fechado até ser escolhido. **Entenda este
  exemplo** mostra os frames de 40 s (`frame_021_040.000.jpg`) e 52 s (`frame_027_052.000.jpg`) pela rota de
  assets, rotulados como frames da referência; frame ausente é dito como ausente.
- **Cadastro guiado em 5 passos:** Quem é → Como aparece (uma aparência basta; outra é opcional; cenários e objetos
  não falam em transformação) → Imagens de referência (opcional) → Onde aparece → Conferir. Salvar não aprova; o
  mesmo item, as mesmas revisões e o mesmo histórico de antes.
- **Prompts guiados:** Escolher cena → Conferir personagens e referências (cada pendência com link: *Abrir no
  Estúdio* ou *Resolver na Biblioteca*) → Preparar texto (**Preparar prompt**) → Revisar. Texto legível primeiro;
  campos em três seções que abrem e fecham (abertas quando falta campo obrigatório); agente, pacote e proposta numa
  seção à parte, fechada. Nenhum botão de gerar ou de Flow.
- **Ajustar início e fim** de um bloco (Estúdio › Intervalo): vizinhos; frames e falas perto de cada limite;
  ±1 s, ±0,1 s, ±1 quadro, *Ir ao limite*, *Ouvir em volta (±1,5 s)*, **Usar este instante** em milésimos e campo
  manual; extremos travados; antes de salvar, o efeito (o que o vizinho ganha ou perde, aprovações de bloco e de
  prompt que ficam desatualizadas); falas com *"Pelos tempos registrados, esta fala passa do limite de X s em Y s"*
  e link direto *Revisar início e fim desta fala*. **Frame de referência** (antes "Frame candidato") separado do
  limite.
- **Tocar bloco:** fim exclusivo. Ao terminar, o vídeo volta ~0,04 s para o último quadro de dentro do bloco e a
  leitura diz *"Fim da prévia: Bloco 07 (36,70–38,50 s). O vídeo parou em 38,507 s e voltou para 38,460 s…"*, em vez
  de mostrar o bloco seguinte; o tempo editorial não muda.
- **Quadro exibido:** com `requestVideoFrameCallback` (Chrome/Edge), o painel mostra o tempo do quadro que o
  navegador de fato pôs na tela, ao lado do tempo pedido. Defeito achado pelo E2E e corrigido: o Chromium às vezes
  desenha o quadro buscado **antes** do evento `seeked` (sonda: `rvfc mediaTime=5.8 seeking=true` antes de
  `seeked ct=5.8`), e o pedido feito só no `seeked` perdia esse quadro; agora o pedido fica sempre armado.

**Seus dados, revisões e aprovações:** o refino **não tem migração** (o banco continua no esquema `0002` da etapa 2)
e não regrava nada ao abrir. As páginas usam a mesma API; a única mudança do backend é somente leitura (o exemplo do
piloto nas sugestões). Itens, aparências, imagens, cenas, prompts, propostas e decisões existentes aparecem nas
páginas novas como estão. Nenhum dado real foi acessado daqui.

### Commits

| Commit | O que é |
| --- | --- |
| `91063c7` | Testes de imagem com IDs curtos + guarda no `conftest.py` (pendência 1) |
| `a8716a5` | E2E: auditoria axe sobre a tela estável e evidência de contraste anexada (pendência 2) |
| `f9f6c20` | Direção do refino (antes de codificar) |
| `8cef192` | Biblioteca: exemplo do piloto com os frames de 40 s e 52 s (backend + 3 testes) |
| `437f711` | Pedido de refino e relatório da revisão Windows, em bytes exatos |
| `9d63ab1` | Páginas Biblioteca e Prompts, cadastro guiado, Prompts guiados (Vitest reescritos) |
| `152be72` | "Ajustar início e fim" e fim exclusivo de "Tocar bloco" |
| `d8b69f1` | E2E do refino, quadro exibido corrigido, capturas 01–20 refeitas e 31–40 novas |
| commit deste STATUS | E2E de limites toca o original quando o navegador consegue; `OPERACAO.md`, `README.md`, STATUS |

### Entregue × executado × não validado

| Item | Situação |
| --- | --- |
| Refino (interface, rotas, backend do exemplo do piloto, docs) | **Entregue** |
| `pytest`: **271 passaram**, 35 não executados (32 precisam de PowerShell, 3 do `cmd.exe`); Ruff (`check` e `format --check`) limpo; 54 hashes do `pacote/` conferidos pelo gancho | **Executado na nuvem, passou** (Python 3.11.15) |
| Interface: `tsc`, **83 testes Vitest** (7 arquivos) e build Vite | **Executado na nuvem, passou** (Node 22.22.0) |
| E2E Playwright, **5 testes**: etapa 1 (2), etapa 2 no piloto e num projeto novo (2) e limites (1) — servidor real, piloto real | **Executado na nuvem, passou** (Chromium 141.0.7390.37, Playwright 1.56.1; suíte inteira em 1,3–1,5 min; rodada 2 vezes, a última depois da última mudança) |
| Axe-core (WCAG 2.2 A/AA): **21 auditorias** (12 da etapa 1, 8 da etapa 2, 1 do ajuste de limites), escuro e claro, 1366, 1280×720 e celular | **Executado: 0 violações de qualquer gravidade**. O contraste que o axe não decide sozinho (texto sobre degradê, sobre imagem, com pseudo-elemento) agora sai contado por motivo nas anotações |
| Nenhum erro de página ou de console nos 5 E2E | **Executado, passou** (o teste falha se houver) |
| Quadro exibido × quadros do arquivo: depois de buscar 5,50 s e 5,80 s, o quadro informado pelo navegador é o quadro do arquivo (ffprobe) que contém o instante | **Executado na nuvem, passou** (4 rodadas isoladas e 2 da suíte completa, todas): `5.5 s = quadro do arquivo em 5.5 s (+0.033 s)`, idem 5,8 s — **com a cópia VP9/Opus**, porque o Chromium daqui não toca HEVC. Os dois instantes caem no começo de um quadro (30 fps) |
| Prévia "Tocar bloco 07": parou entre 38,500 e 38,516 s (7 rodadas) e voltou para 38,460 s; a legenda continua "Bloco 07" | **Executado na nuvem, passou** |
| Mover o início do bloco 02 de 5,50 para 5,80 s pelo vídeo: bloco 01 ganha 0,30 s, sem lacuna; "Skinnier than me." passa a terminar 0,04 s antes do limite, continua uma fala só (32 entradas no SRT, a fala uma vez) | **Executado na nuvem, passou** |
| Conferência visual: capturas 31–40 (`docs/capturas/`), escuro e claro, 1366 e 1280×720, página inteira nas telas longas; 01–20 refeitas (cabeçalho do projeto novo) | **Feita**. As antigas 21–30 mostravam as abas e saíram (continuam no histórico do Git) |
| Refino no Windows: Edge, fontes, sua tela, seus dados da etapa 2 nas páginas novas | **Não validado** |
| Quadro exibido com o **original HEVC** no Edge (o E2E de limites usa o original quando o navegador o toca; aqui só exercitou o caminho da cópia) | **Não validado** |
| Uso real do pacote com um agente e upload de imagens reais suas | **Não validado** (como antes) |

### Roteiro para experimentar no Windows

Feche o estúdio, atualize pela branch `claude/brave-fermat-zuqffm` (`baixar-ou-atualizar.bat` ou `git pull`) e abra
`scripts\iniciar.cmd` (ele recompila a interface). Se o seu banco ainda estiver na versão 1, a primeira abertura
aplica a migração `0002` com backup antes (`data\alterlife\backups\studio-v1-…sqlite3`), como na entrega anterior.

1. **Projetos** → piloto → **Abrir estúdio**. Abaixo do nome: **Estúdio · Biblioteca · Prompts**.
2. **Biblioteca** → *Por onde começar*: **Ver o exemplo do piloto** → leia *Entenda este exemplo* (frames de 40 s e
   52 s). Acrescente o que quiser como rascunho, ou feche o exemplo.
3. **Criar meu personagem**: passe pelos 5 passos — nome, identidade e estilo; *"Não, uma aparência basta"*; uma
   imagem sua em *Carregar imagens…* (opcional); as cenas em que aparece; em *Conferir*, aprove o cadastro e a
   imagem. Repare que salvar não aprovou nada.
4. **Prompts** → escolha uma cena com o personagem → leia *Conferir personagens e referências* (use os links se algo
   faltar) → **Preparar prompt** → leia o texto → em *4. Revisar*, abra a seção *A cena: enquadramento, ação, câmera e
   duração*, escreva a câmera → Ctrl+S → aprove.
5. **Estúdio** → bloco 02 → **Tocar bloco 02**: no fim, o vídeo para dentro do bloco e a leitura diz onde parou.
6. **Intervalo › Ajustar início e fim**: *Ir ao limite*, *Avançar 0,1 segundo* algumas vezes, veja "Vídeo em … ·
   quadro exibido em …", as falas perto do limite e o quadro *Ao salvar:*. **Descartar** se não quiser mudar; ou
   **Salvar limites** e veja o vizinho e a aprovação dele.
7. Conte o que estranhou: textos, layout na sua tela, o que ficou confuso.

### Para conferir a auditoria de contraste no Edge

```powershell
cd frontend
npm run build
$env:ALTERLIFE_E2E_CHANNEL = "msedge"
npx playwright test
```

Se a auditoria falhar, a mensagem já traz as cores medidas (`texto #… sobre #…: N:1`) e a pasta
`test-results\…` guarda `contraste-<tela>.json` (cores, cadeia de estilos, animações, hover/foco, tema, escala,
navegador) e a captura do instante. O E2E de limites usa o FFmpeg só se o Edge não tocar o original.

## Revisão Windows de a7beead: relato externo × o que foi reproduzido aqui

### Relato externo (revisão independente no Windows, fora do repositório)

Registrado em bytes exatos em [`revisao-windows-a7beead.md`](planejamento/revisao-windows-a7beead.md) (SHA-256
`9fc6a0f25afb5415918a7ffc57b712b40a219a038bf5f262426ca7fd894fb8b3`). **Não foi executado por mim**; resumo:

- Atualização da cópia de `b9a3d9e` para `a7beead` pelo próprio `baixar-ou-atualizar.bat`, via `cmd.exe`, retorno 0;
  44 arquivos de `data\` e `alterlife.toml` com hashes iguais antes e depois. Sem login interativo novo, sem teste de
  SmartScreen e sem abrir o app pelo atualizador.
- Interface: 66 testes, tipos e build passaram; Ruff passou.
- Backend (sem `test_atualizador.py`, já verificado em 38 casos): 263 passaram, 1 ignorado (link simbólico) e **2
  erros**: os IDs automáticos dos parâmetros incluíam os bytes do JPEG, e `PYTEST_CURRENT_TEST` passava de 32 767
  caracteres (`ValueError` no setup/teardown). Com IDs encurtados por um plugin em memória, os 5 casos passaram.
- E2E no Edge: 2 passaram, **1 falhou** — o fluxo da etapa 1, logo na primeira auditoria (Projetos vazio):
  `color-contrast (serious): .btn--primary > span`. Repetido isolado, falhou de novo; duas auditorias
  diagnósticas separadas (via Node e via fixture do Playwright) **não reproduziram** (0 violações antes e depois de
  esperar as fontes e 400 ms). O fluxo da etapa 2 passou (44,5 s).
- Migração de uma cópia do banco real: versão 1 → 2, dez tabelas originais idênticas e backup idêntico ao banco de
  partida. O banco real continua na versão 1 até o app abrir.

### Pendência 1 — IDs dos testes de imagem (corrigida; `91063c7`)

- **Reproduzido aqui (medida, não o erro do Windows):** o maior nome de caso coletado tinha **411 097 caracteres**
  (`test_imagem_reconhecida_pelo_conteudo_com_dimensoes[…bytes do JPEG…]`). O `ValueError` em si é do Windows (limite
  de variável de ambiente) e não acontece no Linux.
- **Correção:** `ids=` curtos e descritivos nos dois parâmetros (`png-7x5`, `jpeg-do-piloto-576x1024`,
  `webp-vp8x-640x360`, `webp-vp8l-300x533`, `webp-vp8-1080x1920`; `vazio`, `svg-com-script`, `html`, `texto`,
  `png-truncado`, `jpeg-sem-quadro`, `gif`). Os bytes, os IDs dos assets, os nomes das imagens e a cobertura são os
  mesmos. Maior nome de caso agora: **143 caracteres**.
- **Guarda:** `conftest.py` recusa a coleta se algum nome de caso passar de 1 000 caracteres, dizendo qual.
  **Executado:** falhou sobre o arquivo antigo e passa com a correção.
- **Não executado no Windows.**

### Pendência 2 — auditoria de contraste no Edge (investigada; causa não confirmada)

O que **reproduzi na nuvem** (Chromium 141 headless; não tenho o Edge do Windows):

- A primeira auditoria de Projetos vazio, em 8 instantes por rodada, com CPU normal e 6× mais lenta: **0
  violações**, 0 animações em curso; o texto do botão principal mede `#0b1220` sobre `#7aa7ff` (contraste alto).
- **Uma classe de falso positivo existe:** o axe mede as cores no instante. Auditando no meio de uma transição de
  cor (logo depois de trocar o tema), ele acusou 2,29:1 e 1,02:1; com a tela parada, 0. Os botões têm transição de
  cor de 120 ms (fundo, borda e texto).
- **O seletor sugere outro estado da tela:** nesta tela há dois botões principais com `<span>` ("Importar o piloto"
  e "Novo projeto"); com os dois presentes, o axe gera `a[href="#/novo?pacote=…"] > span` e `.btn--sm > span`, nunca
  `.btn--primary > span` — esse seletor só sai quando há **um** botão principal com `<span>`. Se o seletor do relato
  foi copiado como saiu, no Windows a tela auditada estava em outro estado (ex.: antes de o cartão do piloto
  terminar de aparecer, ou no meio de uma troca). Isso é inferência, não reprodução.

O que **mudou** (`a8716a5`), sem relaxar a regra (continua WCAG 2.2 A/AA, falha em séria/crítica):

- antes de cada auditoria, `settle()` espera as fontes (`document.fonts.ready`) e o fim de transições/animações
  finitas (até 5 s) e mais dois quadros de pintura;
- se houver violação de contraste, a falha mostra as cores e a razão medidas e anexa `contraste-<tela>.json` (cores
  do axe, cadeia de estilos, animações em curso, hover/foco, posição, tema, escala, janela, navegador) e a captura.

**Atualização (relato do usuário sobre `b9a68c9`):** os cinco fluxos completos passaram no Edge, **incluindo a
auditoria de contraste**. A causa original continua não confirmada; a falha não voltou.

**Não confirmado:** a causa no Edge do Windows. Se foi transição, a espera resolve; se a falha voltar, a evidência
anexada diz o que o axe viu ([como rodar](#para-conferir-a-auditoria-de-contraste-no-edge)). **As cores não foram
alteradas** e não há sinal de defeito permanente nelas.

## Etapa 2 — entrega (01/10/2026)

Requisitos: [`continuidade-2026-10-01.md`](planejamento/continuidade-2026-10-01.md), seção "Etapa 2". Plano de
retomada usado nesta sessão: [`continuacao-etapa2.md`](planejamento/continuacao-etapa2.md) (concluído).

### Commits

| Commit | O que é |
| --- | --- |
| `71d3882` | Migração `0002` e biblioteca (itens, variantes, imagens, elenco dos blocos) |
| `f621080` | Prompts por bloco, propostas de agente, pacote para o agente, API |
| `d921d99` | Resumo leve da adaptação (`GET /api/projects/{id}/adaptation/overview`) |
| `744a394` | Interface: abas Biblioteca e Prompts, cliente da API, `ReviewCard`, 15 testes Vitest |
| `abbb6f5` | STATUS e plano de continuação (interrupção para a nuvem) |
| `c622fdd` | E2E da etapa 2 e correções achadas no navegador |
| `c333ced` | Abas do estúdio cabem em 1100–1920 px; aviso no LEIA-ME do pacote para o agente |
| `b46c017` | `OPERACAO.md`, `README.md` e capturas 21–30 |

### Defeitos achados pelo E2E e pela conferência visual (corrigidos)

Para os quatro primeiros, o teste foi ajustado ou escrito antes e **falhou antes da correção** (executado):

1. **Aviso de mudança sem o nome**: o prompt desatualizado mostrava só "mudou da revisão 1 para a 2". O servidor
   manda o nome em `label` e o verbo em `message`; a interface mostrava só `message` (o teste unitário simulava uma
   mensagem com o nome). Agora: "Personagem “6 verde”: mudou da revisão 1 para a 2"; fixture alinhada ao servidor.
2. **Sugestões do piloto não se atualizavam**: o item acrescentado continuava na lista para escolher (e a contagem
   não mudava). Agora a lista recarrega depois de acrescentar.
3. **Frase da aprovação desatualizada** de um prompt cuja dependência mudou dizia "a revisão 2 foi aprovada, mas o
   conteúdo agora está na revisão 2". Agora: "…mas algo que ela usa mudou depois." (blocos e falas não são afetados).
4. **LEIA-ME do pacote para o agente**: o `proposta-modelo.json` traz todos os prompts com `fields` vazio, e um item
   vazio faz o estúdio recusar o arquivo inteiro; o guia não dizia para tirar os prompts sem mudança. Agora diz.
5. **Cartão da imagem da adaptação** cortava o seletor, a legenda e a revisão na borda direita, e imagem em
   retrato esticava o quadro. Corrigido no CSS (visto nas capturas antes e depois).
6. **Comparação da proposta em tela estreita** (< 720 px) empilhava atual e proposto sem dizer qual era qual. Agora
   cada valor tem o rótulo "Atual (rev N)" ou "Proposto" (captura 25b).
7. **Faixa de abas transbordava** a partir de 1440 px (medido: 1076 px de conteúdo para 942 disponíveis em 1366).
   Agora cabe de 1100 a 1920 px (medido): espaçamento menor, "Histórico" com ícone, propostas como ícone + número e,
   abaixo de 1440 px, contadores só com o número. Os nomes acessíveis continuam completos ("Storyboard 11
   pendentes", "Histórico do projeto") e ficaram com espaços certos (antes "2desatualizado(s)2 propostas").

### Entregue × testado × não validado

| Item | Situação |
| --- | --- |
| Backend da etapa 2 (migração `0002`, biblioteca, imagens, elenco, prompts, propostas, pacote, resumo, API) | **Entregue** |
| `pytest`: 268 passaram, 35 não executados (32 precisam de PowerShell, ausente neste contêiner; 3 precisam do `cmd.exe`); Ruff limpo; 54 hashes do `pacote/` conferidos | **Executado na nuvem, passou** (Python 3.11.15, FFmpeg 6.1.1) |
| Atualizador (`test_atualizador.py`) nesta sessão | **Não executado** (sem PowerShell aqui); o atualizador não mudou desde a última rodada |
| Interface: `tsc`, 66 testes Vitest (6 arquivos) e build Vite | **Executado na nuvem, passou** (Node 22.22.0) |
| E2E Playwright, 3 testes: etapa 1 (2) e **etapa 2** (`fluxo-etapa2.spec.ts`), servidor real e piloto real | **Executado na nuvem, passou** (Chromium 141.0.7390.37, Playwright 1.56.1) |
| Axe-core (WCAG 2.2 A/AA) no E2E da etapa 2: 8 auditorias (sugestões, item, prompt aprovado, proposta em 1366 e 700 px, biblioteca e prompts no tema claro, prompts em 900 px) | **Executado: 0 violações de qualquer gravidade**; etapa 1: 12 auditorias, 0 violações |
| Nenhum erro de página ou de console no E2E da etapa 2 | **Executado, passou** (o teste falha se houver) |
| Conferência visual: 11 capturas reais (`docs/capturas/21`–`30` e `25b`, hoje só no histórico do Git), escuro e claro, 1366, 900 e 700 px; página inteira nas telas longas | **Feita** (defeitos 5–7 acima vieram dela). Substituídas pelas 31–40 do refino |
| Etapa 2 no Windows (navegador, fontes, Windows PowerShell, `start.ps1` com a migração `0002` sobre o seu banco da etapa 1) | **Não validado** |
| Uso real do pacote com um agente (Claude ou outro) e importação da proposta devolvida por ele | **Não validado**: o E2E importa uma proposta escrita pelo teste no formato documentado |
| Upload de imagens reais suas (JPEG/WebP grandes, fotos do celular) | **Não validado**: o E2E usa um PNG gerado no teste; os testes do backend cobrem PNG, JPEG, WebP e recusas |

### Aceite da etapa 2 (documento de continuidade) × onde está coberto

| Critério | Coberto por |
| --- | --- |
| O mesmo personagem tem variantes | `test_biblioteca.py`; E2E: sugestão "6 verde" com 2 variantes, aprovação da variante usada no bloco 01 |
| O prompt referencia versões exatas | `test_prompts.py`, `test_api_etapa2.py`; Vitest; E2E: "Versões usadas nesta revisão" (item, variante e imagem rev 1) |
| Alterar a referência torna o prompt dependente desatualizado | `test_prompts.py`; Vitest; E2E: mudar a identidade → "Aprovação desatualizada" com o motivo; atualizar só por escolha e nova decisão exigida |
| Importar proposta não aprova nem substitui silenciosamente | `test_propostas.py`; Vitest; E2E: importar não muda o prompt (revisão 3 continua), aceitar só a Câmera → revisão 4 em rascunho, Ação inalterada |

### Para experimentar no Windows

Substituído pelo [roteiro do refino](#roteiro-para-experimentar-no-windows): as abas Biblioteca e Prompts desta
entrega viraram páginas próprias.

## Revisão de `e13beb2` no Windows e correção do código de saída (01/10/2026)

**O que o usuário executou no Windows (relato):** os 34 testes do atualizador passaram no Windows PowerShell 5.1.
O .bat, executado pelo `cmd.exe` em repositório descartável com espaço e acento no caminho: clone inicial,
atualização, sem novidades e preservação de `data/alterlife`, `alterlife.toml` e alterações rastreadas funcionaram.
O documento de planejamento está idêntico ao enviado (SHA-256 conferido).

**Defeito — o trecho de lote perdia o código de saída.** Com arquivo rastreado alterado, o PowerShell parava
certo e mostrava "Não concluído (código 1)", mas `subprocess.run(['cmd.exe', '/d', '/c', str(bat)])` devolvia
**0**; o `-Command` extraído, chamado direto, devolvia 1. Causa: a linha do `powershell.exe` terminava em
`& exit /b`, sem número; executado por `cmd /c`, o .bat devolve o código de retorno do último comando — o próprio
`exit /b` —, não o ERRORLEVEL deixado pelo PowerShell. Os testes da nuvem executavam só o `-Command` extraído e não
passavam pelo trecho de lote.

**Correção** (commit seguinte a `b98a408`; só o trecho de lote mudou, 6 linhas):

- a linha do `powershell.exe` termina em **`& exit /b !ERRORLEVEL!`**: o código vai explícito no `exit` e é lido só
  depois que o PowerShell termina (expansão atrasada), na mesma linha — sem `%ERRORLEVEL%`, que seria expandido
  antes de o PowerShell rodar, e sem o `cmd` ler mais nada do arquivo, que a atualização pode substituir;
- `setlocal EnableDelayedExpansion` vem logo antes dessa linha, **depois** de guardar o caminho do .bat (um `!` no
  caminho não se perde); o `-Command` não tem `!` e não muda;
- `set "ERRORLEVEL="` impede que uma variável de ambiente com esse nome esconda o código de verdade;
- a parte PowerShell — conferências, proteção dos dados e mensagens — é a mesma (o `-Command` extraído é idêntico).

**Regressões (`b98a408`, escritas antes da correção):**

- teste estático, que roda em qualquer sistema: **falhou sobre `e13beb2`** (a linha terminava em `" & exit /b`) e
  passa com a correção;
- 3 testes que executam o .bat inteiro por `cmd.exe /d /c`, **só no Windows** (nos outros sistemas ficam pulados:
  "não executado: precisa do cmd.exe do Windows"): sucesso = 0 numa atualização que troca o próprio .bat (a versão
  nova traz, exatamente onde o `cmd` continuaria a ler, uma linha que sairia com 99); recusa por alteração local = 1;
  Git sem alcançar o repositório = 2. Também conferem que "Não concluído (código N)" bate com o código devolvido e
  que a cópia e o arquivo alterado ficam como estavam.

**Executado na nuvem:** `tests/test_atualizador.py` com PowerShell 7.4.6 — **35 passaram, 3 não executados** (os de
`cmd.exe`); Ruff limpo. Não repeti a suíte ampla, a interface, o E2E nem as mutações: só o trecho de lote mudou.

**Não executado na nuvem (depende do Windows):** os 3 testes pelo `cmd.exe`; não há `cmd.exe` aqui.

**Verificado depois pelo usuário no Windows:** `tests\test_atualizador.py` → **38 passaram**, inclusive os 3 pelo
`cmd.exe` (relato do usuário em 01/10/2026).

## Atualizador `baixar-ou-atualizar.bat` (01/10/2026)

Pedido no documento de continuidade (não constava de `f501e94`). **Um arquivo só** na raiz: o começo é lote
(`cmd`), o resto é PowerShell. O trecho de lote (só ASCII, CRLF, sem BOM) define a branch, guarda o caminho do
próprio .bat e chama o `powershell.exe`, que lê o mesmo arquivo como UTF-8 e executa a parte de baixo. Por isso
funciona baixado sozinho do GitHub, sem depender de outro arquivo, e a atualização pode trocar o próprio .bat (o
`cmd` não lê mais nada dele depois do PowerShell: tudo está na mesma linha, `... & exit /b !ERRORLEVEL!`, que também
devolve o código de saída do PowerShell).

- **Branch**: `set "ALTERLIFE_BRANCH=claude/brave-fermat-zuqffm"`, no começo do arquivo. Branch inexistente →
  para (`ls-remote --exit-code`), sem procurar outra. Cópia em outra branch → só troca com confirmação (padrão N).
- **Primeira vez** (fora de uma cópia): reconhece a cópia Git do projeto ao lado do .bat (não baixa outra); senão
  pergunta a pasta (sugere `<pasta do .bat>\alterlife-studio`) e faz `git clone --branch <branch>`. Pasta não vazia,
  outro repositório, projeto sem Git (ZIP) ou cópia com outra origem → para e explica.
- **Atualização** (dentro da cópia): confere, nesta ordem, estúdio aberto (`/api/health` na porta do
  `alterlife.toml`/`ALTERLIFE_PORT`/8742 **e** processos Python de `backend\.venv` da cópia), operação do Git pela
  metade, arquivos rastreados alterados ou em conflito, HEAD solto, branch remota; então `git fetch` só da branch,
  troca de branch (com confirmação), commits locais (divergência → para; só locais → avisa), colisão de arquivos
  novos com arquivos fora do Git (**inclusive ignorados**), confirmação, `git merge --ff-only` e conferência do
  resultado. Mostra pasta, branch, commit/data/assunto e versão do estúdio; oferece abrir `scripts\iniciar.cmd`.
- **Nunca**: `reset --hard`, `clean`, `stash`, rebase, `push`, força, `Remove-Item`, instalar programas, guardar ou
  mostrar credenciais (endereços com usuário/senha aparecem como `***@`). Preserva `data\alterlife`, `alterlife.toml`
  e tudo o que está fora do Git.
- **Janela e código de saída**: pausa no fim também em falha; última linha "Concluído." ou "Não concluído (código
  N)". 0 concluído; 1 parou antes de alterar; 2 falha do Git, da rede ou de acesso; 3 Git ausente; 4 sem
  `powershell.exe` (trecho de lote). O .bat devolve esse mesmo código a quem o chamou (`cmd /c`) — corrigido depois
  da revisão de `e13beb2`.
- **Mensagens**: em português, com o que fazer; para classificar a falha o Git roda com mensagens em inglês
  (`LC_ALL=C`) e as últimas linhas dele aparecem como detalhe.

Arquivos: `baixar-ou-atualizar.bat`, `.gitattributes` (`baixar-ou-atualizar.bat -text`, `docs/planejamento/** -text`),
`backend/tests/test_atualizador.py`, `README.md`, `docs/OPERACAO.md` (seção 1 nova; as outras foram renumeradas),
`docs/planejamento/continuidade-2026-10-01.md`, este arquivo.

### Executado na nuvem (Linux, PowerShell 7.4.6, Git 2.43.0)

A parte PowerShell é executada exatamente como o trecho de lote faz (o `-Command` é lido do próprio .bat), em
**repositórios temporários**: um repositório "GitHub" local (bare) com a forma do projeto, cópias em pastas com
espaços e acentos, Git isolado (sem configuração do usuário/sistema, sem proxy, sem login). Nunca na cópia real.

| Cenário (`backend/tests/test_atualizador.py`) | Resultado |
|---|---|
| Formato: lote ASCII + CRLF sem BOM, uma única linha chama o PowerShell e sai; sem comandos destrutivos nem sintaxe só do PowerShell 7 | passou |
| Primeira vez: pasta sugerida em `Área de Trabalho\AlterLife Studio`; pasta escolhida; cópia ao lado reconhecida sem baixar outra | passou |
| Primeira vez recusada: pasta ocupada; outro repositório; projeto sem Git (ZIP) como destino; branch inexistente (nada baixado) | passou |
| .bat dentro do projeto sem Git (ZIP) ou de cópia com outra origem / sem `origin`: para, sem baixar cópia aninhada | passou |
| Atualização só por avanço preservando `data/alterlife/studio.sqlite3`, `alterlife.toml` e arquivo não rastreado | passou |
| Sem novidades; commit local sem novidades (só avisa); commits divergentes (para); arquivo rastreado alterado (para) | passou |
| Arquivo não rastreado **e** arquivo ignorado (`alterlife.toml`) que a versão nova traria: para e preserva | passou |
| .bat baixado salvo dentro da cópia antiga: para e preserva; movido para a pasta de cima, atualiza | passou |
| Atualização que troca o próprio .bat | passou |
| Cópia em outra branch: recusa sem confirmação; troca com confirmação; branch local mais antiga avança; branch local divergente para **antes** de trocar; cancelar depois da troca diz o que mudou | passou |
| .bat da cópia editado para outra branch: para e explica o caminho; versão recebida que indica a branch seguinte: avisa, e a troca pede confirmação | passou |
| Estúdio aberto (servidor `/api/health` falso) e Python de um `backend/.venv` real da cópia em execução: pede para fechar | passou |
| Sem rede (primeira vez e atualização): código 2, nada alterado | passou |
| Conexão que cai depois do acesso confirmado (servidor Git falso: lista as branches, 502 ao transferir): código 2, sem "Concluído", clone incompleto apagado | passou |
| Acesso negado (401): explica o login, **não mostra a senha da URL**, código 2 | passou |
| Sem Git no PATH: código 3, explica como instalar | passou |

- **34 testes do atualizador passaram** (2 de formato + 32 executando o .bat); com eles a suíte do backend tem
  **200 testes, todos passaram** (`ruff check` e `ruff format --check` limpos). Sem PowerShell no computador,
  os 32 dinâmicos são pulados (conferido).
- **Mutações**: 20 alterações propositais no .bat (ex.: tirar a conferência de colisões, de divergência, do estúdio
  aberto, da falha do `fetch`; mostrar credenciais; trocar de branch sem perguntar), uma de cada vez numa cópia —
  **todas fizeram algum teste falhar**; o .bat foi restaurado e conferido byte a byte.
- **Comportamento do Git verificado antes de decidir**: num fast-forward, o Git recusa sobrescrever arquivo não
  rastreado, mas **sobrescreve arquivo ignorado sem avisar** (era o caso do `alterlife.toml`); por isso a
  conferência própria de colisões.
- **Compatibilidade com o Windows PowerShell 5.1 (análise estática)**: PSScriptAnalyzer 1.23.0 (baixado só para o
  diretório temporário da sessão) com o perfil "Windows 10 Pro, PowerShell 5.1.17763, .NET Framework 4.x":
  **0 achados** de sintaxe, comandos ou tipos incompatíveis. Controle positivo: o mesmo analisador acusou as
  construções exclusivas do PowerShell 7 inseridas de propósito (`??`, `&&`, ternário, `-Parallel`, `Get-Error`,
  `System.Text.Json`).

**Contra o GitHub real** (depois do push de `e3f728f`; com a autenticação desta sessão na nuvem, não a sua), numa
pasta temporária `Área de Trabalho/AlterLife Studio/`, executando a parte PowerShell como o .bat faz:

1. **Primeira vez** com o .bat avulso, Enter na pasta sugerida → clonou `alterlife-studio` na branch
   `claude/brave-fermat-zuqffm`, commit `e3f728f`; o .bat clonado é idêntico ao do repositório (bytes). Código 0.
2. **Sem novidades** com o .bat de dentro da cópia → "A cópia já estava atualizada". Código 0.
3. **O seu caso**: a cópia voltada para `f501e94` (sem o .bat dentro), com `data/alterlife/studio.sqlite3` e
   `alterlife.toml` simulados, e o .bat avulso na pasta de cima → reconheceu a cópia ao lado, listou os 2 commits
   desta entrega, avançou para `e3f728f`; os dois arquivos de dados ficaram idênticos (SHA-256 conferido). Código 0.

Também rodaram de novo, sem mudanças na interface: **51 testes Vitest + `tsc` + build** e os **2 E2E** (Chromium,
com axe): passaram.

### Depende de validação no Windows (não executado)

- ~~O trecho de lote no `cmd.exe` e o código de saída~~ e ~~o Windows PowerShell 5.1~~: cobertos pelos 38 testes que
  passaram no seu Windows. Continuam sem validação: acentos no console e leitura das respostas digitadas no uso
  interativo.
- Login no repositório privado pelo Git Credential Manager ou pelo GitHub CLI; conta errada salva.
- Aviso do SmartScreen/"arquivo da internet" e o download pelo botão *Download raw file*.
- Abrir `scripts\iniciar.cmd` pelo .bat; a detecção do estúdio aberto pelo processo Python no Windows.
- Clone e atualização a partir do GitHub com a sua conta e a sua cópia real (`C:\Users\Coletex\Desktop\AlterLife Studio`).

## Verificação de `f501e94` no Windows (relato do usuário, 01/10/2026)

No Windows, com Python 3.14.4, a revisão independente executou **165 testes de backend (1 ignorado por privilégio
de link simbólico), Ruff e 51 testes da interface, tipos e build: passaram**. Reproduções pela API do piloto, em
banco temporário, confirmaram **422 `partition_edge` nos dois extremos** e **422 `validation_error`** em
`source_start_us = null` e `text = null`, preservando os dados. **Essa revisão não repetiu o E2E no Windows** —
não confundir com o E2E executado antes no Windows (sobre `ec99491`) nem com o E2E da nuvem.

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
| Correções dos dois defeitos (`f501e94`) no Windows do usuário: 165 pytest (1 ignorado: link simbólico), Ruff, 51 Vitest, tipos/build e reproduções pela API (422 `partition_edge` nos dois extremos; 422 `validation_error` com null) | **Validado pelo usuário** (relato, Python 3.14.4). **O E2E não foi repetido no Windows nessa revisão** |
| `baixar-ou-atualizar.bat`, `tests/test_atualizador.py`, documentação (README, OPERACAO seção 1) e `docs/planejamento/continuidade-2026-10-01.md` | **Entregue** nesta rodada |
| 34 testes do atualizador (parte PowerShell executada como o .bat faz, em repositórios temporários; PowerShell 7.4.6 e Git 2.43.0 no Linux) | **Executado na nuvem, passou**; 20 mutações do .bat, **todas detectadas** |
| Suíte completa do backend com o atualizador: 200 testes + ruff, em Python 3.11.15 e 3.14.7 | **Executado na nuvem, passou** |
| Compatibilidade da parte PowerShell com o Windows PowerShell 5.1 (PSScriptAnalyzer 1.23.0, perfil Windows 10 / .NET Framework 4.x) | **Análise estática executada: 0 achados** (com controle positivo); não substitui a execução |
| Atualizador contra o GitHub real (autenticação da sessão na nuvem): primeira vez em pasta com espaços e acentos; sem novidades; `f501e94` → `e3f728f` com dados simulados preservados | **Executado na nuvem, passou** |
| Atualizador `e13beb2` no Windows: 34 testes no Windows PowerShell 5.1; o .bat pelo `cmd.exe` em repositório descartável com espaço e acento (clone, atualização, sem novidades, preservação de `data/alterlife`, `alterlife.toml` e alterações rastreadas); SHA-256 do documento de planejamento | **Validado pelo usuário** (relato) |
| Código de saída pelo `cmd.exe /d /c`: devolvia 0 com o PowerShell saindo com 1 | **Reproduzido pelo usuário no Windows**; corrigido no commit seguinte a `b98a408`; o teste estático falhou antes e passa depois (nuvem) |
| 3 testes do .bat inteiro pelo `cmd.exe` (0, 1 e 2; atualização que troca o próprio .bat) | **Não executado na nuvem** (sem `cmd.exe`); **validado pelo usuário no Windows**: os 38 testes do atualizador passaram, inclusive esses 3 (relato) |
| Atualizador com a sua conta e a sua cópia real: login do GitHub (Git Credential Manager/GitHub CLI), SmartScreen, estúdio aberto, sem internet, abertura do `iniciar.cmd` | **Não validado** (não informado na revisão) |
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
# atualizador (rodada de 01/10/2026): PowerShell 7.4.6 baixado para o diretório temporário da sessão
cd backend && ALTERLIFE_POWERSHELL=<pwsh> .venv/bin/python -m pytest -q    # 200 passed (34 do atualizador)
cd backend && ALTERLIFE_POWERSHELL=<pwsh> .venv/bin/python -m pytest -q tests/test_atualizador.py   # 34 passed
# correção do código de saída: 35 passed, 3 skipped (os de cmd.exe só rodam no Windows)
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
8. **Cópia de compatibilidade fora das tarefas**: continua rodando na requisição, com tempo limite e arquivo
   temporário (se o servidor cair no meio, nada é registrado). As tarefas da etapa 3 cobrem importação e análise;
   a cópia não foi migrada para elas, para não ampliar o pedido.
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
18. **Atualizador num arquivo só** (lote + PowerShell) em vez de .bat + script de apoio: o .bat avulso não depende
    de nada que ainda não foi baixado, e a lógica não precisa de cópia. A parte PowerShell é escrita para o
    Windows PowerShell 5.1 (o que vem no Windows); não exige o PowerShell 7.
19. **Colisão com arquivo ignorado**: verificado que o fast-forward do Git sobrescreve arquivo ignorado sem avisar
    (ex.: um `alterlife.toml` que passasse a ser versionado). O atualizador confere antes todos os arquivos que a
    versão nova acrescenta e para se algum já existir fora do Git.
20. **Estúdio aberto** detectado por dois sinais: `/api/health` na porta configurada e processos Python de
    `backend\.venv` da própria cópia (cobre `iniciar.cmd -Porta`).
21. **Troca de branch só com confirmação** (padrão "não"); a branch inexistente para, sem procurar outra.
22. **Pasta sem Git (ZIP) ou cópia com outra origem**: o atualizador para e explica; não baixa uma cópia dentro da
    outra nem copia dados sozinho (a migração de `data\alterlife`/`alterlife.toml` é manual e descrita).
23. **Branch editada no .bat de dentro da cópia**: vira arquivo do projeto alterado, então o atualizador para e
    explica o caminho (editar o .bat da pasta de cima). Para entregas futuras em outra branch, basta o .bat da
    branch atual apontar para a seguinte: depois da atualização ele avisa e a troca pede confirmação.
    **Ao mudar a branch de entrega**: atualize a linha `ALTERLIFE_BRANCH` do .bat na branch nova e, se possível,
    também na branch anterior.
24. `ALTERLIFE_REPO_URL` e `ALTERLIFE_SEM_PAUSA` existem só para os testes automatizados; o endereço oficial fica
    fixo no .bat. `docs/planejamento/**` guarda bytes exatos (como `pacote/`).
25. **Código de saída do .bat**: executado por `cmd /c`, um `exit /b` sem número devolve o código do próprio `exit`
    (0). A linha do `powershell.exe` termina em `& exit /b !ERRORLEVEL!` (expansão atrasada ligada só depois de
    guardar o caminho do .bat; `ERRORLEVEL` limpa), na mesma linha, para o `cmd` não reler o arquivo.

26. **Análise sem dependência nova** (etapa 3): FFmpeg/ffprobe (já usados) e Python puro sobre imagens reduzidas;
    sem numpy, OpenCV ou PyAV. O lockfile e a instalação no Windows não mudam.
27. **Worker no próprio servidor**: uma thread, uma tarefa por vez (o "worker único" do adendo); sem processo nem
    serviço separado. Fechar o estúdio interrompe a tarefa, que é reconciliada na próxima abertura.
28. **Ferramentas por um script de apoio** que roda no Python delas (só biblioteca padrão, sintaxe do Python 3.8,
    `-B` e `PYTHONDONTWRITEBYTECODE`, para não criar `__pycache__` nas pastas delas), com troca por arquivos JSON
    numa pasta temporária. Os parâmetros são reconhecidos por papel (link, destino, áudio, modelo, idioma, tempos
    por palavra); assinatura não reconhecida → não chama.
29. **Modelo conferido antes da transcrição** (`find_model`): o `openai-whisper` baixaria sozinho um modelo ausente.
    Pastas: a do TVideo, os caches do openai-whisper e do Hugging Face (inclusive por variável de ambiente) e
    `tvideo_pasta_modelos`. Perfil sem modelo fica desabilitado na interface.
30. **Link cria projeto novo** (`enqueue_url_import`), em vez de `import_public_url(project_id, url)`: o plano do
    pacote começa por vídeo novo, e trocar o vídeo de um projeto existente mexeria em trabalho revisado.
31. **Proposta quando há qualquer bloco ou fala** no projeto (mesmo sem aprovação): a análise nunca sobrescreve
    nada; só um projeto sem blocos e sem falas recebe o rascunho.
32. **"Pouco nítido" em vez de "desfocado"**: a nitidez é medida em relação à mediana do próprio vídeo; uma cena lisa
    (degradê, parede) mede baixo sem estar desfocada.
33. **OCR (3D) adiado e tradução fora**: opcionais/fora do pedido de início; registrados no design e no adendo.
34. **Cookies desligados por um `cookiefile` vazio** (revisão de `7509e66`): o único jeito, pelo contrato do vTower,
    de impedir o fallback para o arquivo padrão sem tocar nele nem no vTower. Trocar `HOME`/`USERPROFILE` do processo
    foi descartado (implícito e com efeitos em outras configurações). Função sem `cookiefile` → não é chamada.
35. **Perfis conforme a assinatura do TVideo**: o estúdio não finge escolher o modelo quando a função não o recebe;
    o modelo da configuração do TVideo é só lido (`config.whisper_model`) e registrado como "configuração do TVideo".
36. **Extensão pelo conteúdo** no registro do vídeo: o vTower renomeia o baixado para o nome pedido.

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
- **Etapa 3 (não aceita)**: as correções para os contratos reais do vTower e do TVideo foram testadas só com
  ferramentas simuladas que reproduzem as assinaturas relatadas; download real e transcrição completa não foram
  validados. Com o TVideo instalado não há perfil preciso nem tempos por palavra. O riso
  do piloto (~16 s) não é detectado (fundo sonoro contínuo); trechos sem pista visual nem pausa recebem divisão
  regular (dita como tal). Uma tarefa por vez. Os frames de cada análise ficam em
  `projects\<id>\analysis\<tarefa>\` (sem apagar análises pela interface). OCR e tradução não existem.
- **Atualizador**: não mostra o progresso do `git clone` (a saída do Git é guardada para o diagnóstico), então
  a primeira vez pode parecer parada por alguns minutos. Precisa do Git para Windows no PATH (o do GitHub Desktop
  não serve). A detecção do estúdio aberto por processo só reconhece o Python de `backend\.venv` da cópia.
  Nada dele foi executado no Windows ainda.

## Ambiente da nuvem (etapa 0, resumido)

Python 3.11/3.12/3.13 (+3.14.7 instalado via uv para teste), Node 22.22.0, FFmpeg 6.1.1, Chromium 141
headless (Playwright 1.56.1; sem HEVC/H.264/AAC), PowerShell 7.4.6 baixado só para checar o `start.ps1` e o
atualizador, Git 2.43.0. PSScriptAnalyzer 1.23.0 (release do GitHub; a PowerShell Gallery é bloqueada aqui)
baixado para o diretório temporário da sessão, só para a análise de compatibilidade.
Sem acesso ao Windows do usuário. Pacote: 54/54 hashes conferem. Etapa 3 (medido): 4 CPUs, sem GPU; **modelos
Whisper não podem ser baixados** (Hugging Face e o servidor de modelos da OpenAI respondem 403 pelo proxy); vTower e
TVideo não existem aqui.
