# Montagem fina autoral — corte de entrada/saída e ganho por cena — registro do método

**Estado (06/10/2026):** **aplicada ao principal (Tarefa 11): main `cb2dcff`, banco v35. Primeiro uso real: a
montagem alternativa do piloto (59,67 s), escolhida por Coletex, é a final atual (U1–U2).** Antes: Tarefas 0–10 executadas em worktree e cópia. Ramo
`claude/montagem-fina` (base `main` `a160daa`), worktree `worktrees/montagem-fina`. Parado antes da Tarefa 11: nada
integrado, banco principal na v34. Relatório: `pesquisa/montagem-fina-2026-10-06/RELATORIO.md`.

**Fontes:** encaminhamento `entrega-claude/RETOMADA-CLAUDE-TERMINAL-MONTAGEM-FINA-2026-10-06.md`; plano
`docs/planejamento/plano-montagem-fina-autoral-2026-10-06.md`; sequência em
`docs/planejamento/proxima-entrega-pos-piloto-2026-10-06.md`.

## Etapas

06/10/2026 — Codex: revisão final do complemento **628defa**, diff conferido sobre f628840. MF-P3-C aceito; nenhuma pendência documental restante. Parecer `entrega-claude/REVISAO-PLANO-MONTAGEM-FINA-628defa-2026-10-06.md`. Execução Tarefas 0–10 encaminhada em texto para cópia/worktree, seguindo o pedido prévio de Coletex; aplicação ao principal (11) permanece separada. Não repetir a prova anterior de metadados nem suítes do produto para alteração documental. Implementação ainda não validada nesta revisão. O custo da releitura e a proteção do conteúdo realmente entregue continuam verificações da execução.

| # | Etapa | Commit | Observação de método |
|---|---|---|---|
| P | Desenho e plano (documental) | este commit | Código lido antes de desenhar; dados do piloto conferidos só em leitura (`GET` na 8742 e SQLite `mode=ro`). O plano fixa as referências de ouro do piloto (`6b50c577…`/`7efeb751…`) para provar que, sem ajuste, nada muda |
| R | Revisão independente do plano pelo Codex | posterior a 84412ff; somente documentos | Conferiu o plano contra o código; pediu identidade da proposta/consentimentos, caminho independente de restauração, validade ao retornar ao padrão e alcance do ganho medido. Seis intervalos sintéticos com quadros/hashes corretos; SQL em memória; caminho autoral `mute` conferido via `montage_mode`. HTML: 24 conferências, 65 pedidos atuais e 48 históricos preservados |
| P1 | Revisão 1 do plano (MF-P1–MF-P4) | este commit (sobre `3040dc0`) | Só documentos. Antes de escrever a regra de validade, o código foi relido (`export_eligibility`, `output_view`, `TimelineView.final`), e daí saíram R-MF-9 e R-MF-10. Mantidos R-MF-1–R-MF-8 (R-MF-8 só reescrito) e as 12 tarefas; 32 testes nomeados novos (3 renomeados) e 3 passos de ensaio (8a–8c) acrescentados |
| P1-C | Complemento MF-P3-C (R-MF-10) | este commit (sobre `f628840`) | Só documentos. Saiu o cache por (tamanho, `mtime_ns`). Os bytes são relidos ao selecionar como atual (só nas saídas compatíveis) e ao entregar; erro de leitura não libera; a F2-I1 fica igual. 7 testes novos, 1 removido (o do cache) e o passo de ensaio 8d; nos controles do 8c, o MP4 apagado não derruba a marcação e a prévia intactas |

| 0 | Base, linha de base congelada, cópia nova, ouro | `46a4bba` | 1 | Linha de base 979/1/1 e 347. Ouro do piloto e dos projetos com o código da `main` sobre a cópia, inclusive **integridade dos arquivos pelos bytes** (8 saídas, todas íntegras). Ouro autoral normalizado (ids e datas mudam a cada execução) + fórmula anterior do hash congelada. **Falha de ambiente:** o PATH achava o FFmpeg do miniconda (sem libx264); linha de base refeita com o do Chocolatey |
| 1 | Migração 0035 | `7f45159` | 25 | TDD (falharam antes). Semeadura com `ignore_check_constraints` só para linhas mínimas de referência. O teste da 0034 passou a migrar só até a 0034 |
| 2 | Quadros, limites, ganho, riscos, impressão | `6463e82` | 20 | TDD. O teste acusou aviso com maiúscula (o negativo passaria por engano) |
| 3 | Medição do trecho | `1b917e9` | 3 | **Falha de método:** código antes dos testes; mitigado com mutação (quebrar pico e som retirado → os testes falham) |
| 4 | Linha do tempo com corte e ganho | `648cbbd` | 21 | TDD (20 falharam antes). Duas correções de teste: conteúdo mudado deixa o vídeo desatualizado antes; chave retirada não volta (cena nova) |
| 5 | Conferir e gravar (REST) | `533e55d` | 33 | TDD. Expectativas ajustadas ao medido (pico AAC ≈ −5,9 dBFS → teto +4,5); falha de medição simulada (silêncio mede −91 dBFS) |
| 6–7 | Render, validade (MF-P3/MF-P3-C), entrega conferida; CapCut | `e3420c7` | 20 + 3 | TDD. Entrega por cópia privada conferida (o que sai em `Range`/`HEAD`/condicional são os bytes conferidos). Tom mono atenuado ≈ 3 dB (achado A-2, anterior); fonte sintética passou a estéreo. **Heredoc com `\n`** quebrou um patch (a asserção parou antes de gravar); refeito por arquivo |
| 8 | MCP `check_clip_edit` | `5c009bf` | 3 | **Falha de método:** testes escritos antes, mas não rodados para ver falhar |
| 9 | Interface | `b5dbc87` | 17 (front) | **Falha de método:** código antes dos testes. Brecha achada ao revisar: voltar a valores já vistos reativaria confirmações; corrigido antes do commit |
| 10 | Ensaio em cópia, preservação, relatório | `1fd1295` + este | 1 (front) | Suíte final 1108/1/1 e 364. 64/64 + 5/5 + 21/21; preservação ok; ouro dos 9 projetos idêntico. Achado A-3 (painel largo em 390 px) só apareceu nas **capturas**, não nas conferências: olhar as imagens é parte do ensaio |
| R2 | Correções MF-I1–MF-I4 da revisão do Codex sobre `1d6a68b` | `190552f`, `362a71e` + este | 24 (back) + 4 (front) | Regressões escritas antes e **vistas falhando** na ponta revisada (14 + 2), com os controles passando; só então a correção. Reproduções do Codex rodadas sem alteração (hash conferido); a de evidência do frontend passou a falhar porque o defeito sumiu. Falha: rodar só os testes focados escondeu que um teste antigo (faixa no `normalize`) dependia do comportamento mudado — a suíte completa pegou. Suíte final 1132/1/1 e 368 |
| 11 | Aplicação ao principal | `cb2dcff` (merge) + este | — | Autorização específica pedida a Coletex antes de tocar no principal (o aceite do Codex não basta). Merge simulado com `git merge-tree` antes; `--no-ff` porque a main tinha documentos próprios; STATUS resolvido mantendo os dois lados e conferido por contagem de linhas. Suítes na main com o banco ainda na v34; só então `start.ps1`. Conferência estrita 23/23 comparando colunas antigas (o esquema mudou) e aceitando só campos novos na API. **Falha:** `sed` com `\U` estragou um caminho (nada aberto nem criado); scripts por arquivo, não por `sed`, quando há barra invertida |
| U1 | Primeiro uso: montagem alternativa do piloto numa cópia (proposta do agente) | — (dados; `pesquisa/montagem-alternativa-piloto-2026-10-06/`) | — | Candidatos do plano tratados como ponto de partida, conferidos por quadros (o agente não ouve): C02 recusado (reação e sorriso depois do som), C03 e C06 mais longos que o candidato, C10 mantido; C04 levada à mediana pelo teto do Estúdio. Tudo pela API nativa (conferir → gravar com a impressão), sem edição externa. **Falha:** o primeiro relatório trazia títulos de cena e descrições de quadros de memória; conferido contra `medicao.json` antes de entregar e corrigido |
| U2 | Escolha de Coletex levada ao principal | este commit | — | Antes de gravar, ler o que entra no hash: o id sorteado de cada ajuste entra, então “hash igual ao da cópia” era impossível por construção. Perguntar **antes** de gravar, e não gravar para depois parar com o principal pela metade. Conferência equivalente: conteúdo campo a campo + hash recalculado num rascunho com os ids trocados (igual). MP4 com bytes diferentes, mas fluxos idênticos (`streamhash`); só o comentário com o hash muda. Na preservação, `sqlite_sequence` é contador (só cresce), não linha fixa |

## Ferramentas e skills

- Modelo da sessão: `claude-opus-5-5` (Claude Code, Claude Terminal). Skills invocadas: `superpowers:using-superpowers`
  (início da sessão) e `superpowers:writing-plans` (plugin superpowers 6.1.1). O formato da skill foi adaptado ao dos
  planos do projeto (contratos, tarefas, testes nomeados), com código só nos pontos críticos (migração, modelos,
  quadros e cadeia do FFmpeg).
- Sem subagentes (regra do projeto: trabalho sequencial). Na execução: `superpowers:executing-plans` e
  `superpowers:using-git-worktrees` invocadas; TDD praticado sem invocar a skill de TDD (falhas acima).
- Ferramentas da execução: Python 3.14 (venv do principal, `PYTHONPATH` do worktree), pytest, ruff (só arquivos tocados;
  `domain/assembly.py`, `service.py`, `outputs.py` e `mcp/server.py` já não estavam formatados na `main` e não foram
  reformatados por inteiro), Node/Vitest, FFmpeg/FFprobe 8.1 (Chocolatey), Playwright 1.63 (Python), httpx2, MCP em
  processo, API de backup do SQLite. Servidor do ensaio por `servidor-ensaio.ps1` (com BOM: o PowerShell 5.1 lê sem BOM
  como ANSI), PID gravado; só ele foi encerrado.
- Prompts de Coletex desta execução: “execute as Tarefas 0–10 em cópia e worktree separados. Reapresente os resultados
  ao Codex. Pare antes da Tarefa 11” (encaminhamento `RETOMADA-CLAUDE-TERMINAL-IMPLEMENTACAO-MONTAGEM-FINA-2026-10-06.md`).

## Revisão do Codex — evidências e limites

- [Parecer MF-P1–MF-P4](../../../../entrega-claude/REVISAO-PLANO-MONTAGEM-FINA-84412ff-2026-10-06.md).
- [Evidência das provas locais](../../../../entrega-claude/revisao-montagem-fina-84412ff-2026-10-06/conferencia.json).
- Ferramentas: leitura de código/documentos e histórico Git, Python do ambiente instalado, FFmpeg com fonte sintética
  em memória, SQLite em memória, navegador automatizado apenas sobre o HTML documental local. Skills lidas nesta
  retomada da revisão: `superpowers:using-superpowers` e `superpowers:verification-before-completion` (6.4.1).
- A hipótese inicial de diferença nos quadros pelo arredondamento foi testada e descartada em seis casos. Não
  afirmar que um defeito existe antes da reprodução.
- Uma conferência do helper de áudio isolado sugeriu problema com `mute`; a leitura do chamador mostrou que o
  caminho autoral converte o modo antes do render. A prova foi corrigida para usar esse caminho e passou. Não
  confundir comportamento de helper isolado com o produto completo.
- O SQL foi composto com as migrações existentes e aplicado com sucesso, mas as tabelas anteriores estavam vazias.
  Não chamar isso de prova de preservação de linhas reais. Essa prova continua no ensaio da implementação.
- As quatro correções pedidas são lacunas/contradições do plano, não reproduções de um recurso já implementado.
  As recomendações de ganho neutro e validade ao restaurar precisam ficar explícitas no documento reapresentado.
- Nenhuma escrita em dados reais, decisão de produção, render do piloto, Flow, crédito ou reinício de serviço.
  Nenhuma skill criada, instalada ou validada por esta revisão.

## Lições candidatas a procedimento

- Revisão 1: [parecer](../../../../entrega-claude/REVISAO-PLANO-MONTAGEM-FINA-2a91e98-2026-10-06.md) e
  [prova de cache](../../../../entrega-claude/revisao-montagem-fina-2a91e98-2026-10-06/cache-conferencia.json).
  Metadados podem permanecer iguais após mudança de bytes: uma otimização de cache não é prova nova de integridade.
  Conferências usadas: diff documental, código dos chamadores, SQL em memória, seis intervalos sintéticos e fixture
  de arquivo do mesmo tamanho com data preservada. Nenhuma skill criada ou dados reais escritos.

- Antes de pôr um campo novo num documento de validade versionado, conferir se subir a versão desatualiza saídas já
  aceitas. Aqui, subir `SNAPSHOT_VERSION` marcaria o MP4 aceito do piloto como desatualizado: daí os campos
  condicionais com teste por campo (R-MF-6).
- Somar durações cortadas em µs fracionários deriva imagem e som; a grade de quadros da saída precisa ser a unidade
  guardada.
- (Revisão 1) Uma confirmação de risco precisa ser presa à proposta exata, não só à chave do risco: chaves iguais
  podem descrever cortes diferentes.
- (Revisão 1) A operação de desfazer não pode herdar as pré-condições da operação de fazer: restaurar não depende do
  insumo que pode ter sumido.
- (Revisão 1) Afirmações absolutas (“nunca volta a ser atual”) precisam ser testadas contra o ciclo A → B → A antes de
  entrar num plano.
- (MF-P3-C) Num plano, uma otimização (cache) não pode ser a prova de uma garantia (integridade). Onde a garantia
  decide algo, como “atual” ou a entrega, a prova é refeita; o cache, quando houver, serve só para o que não decide.
- (Execução) Rodar a suíte completa enquanto se edita o código dá falso negativo (o MCP real relido do disco no meio).
  Rodar a suíte final só com a árvore parada.
- (Execução) O ouro de um projeto sintético não pode ser o hash bruto (ids e datas mudam): normalizar a estrutura e
  congelar a fórmula anterior; o ouro com ids fixos é o do piloto na cópia.
- (Execução) Captura de tela pega o que a conferência por número não pega (A-3).
- (Revisão) Ausência de medição tem de ser tratada como ausência, nunca como zero: `None` em contadores de som virou “sem
  som retirado”. Conferir cada `or 0` e `?? 0` que transforme “não sei” em “nada”.
- (Revisão) Componente reutilizado para outro item precisa de identidade (`key`), senão o rascunho de um vai para o outro.
