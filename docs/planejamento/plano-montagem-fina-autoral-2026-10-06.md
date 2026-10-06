# Montagem fina autoral — corte de entrada/saída e ganho por cena — plano (06/10/2026)

> **Para quem executar:** use `superpowers:executing-plans` (ou `superpowers:subagent-driven-development`) tarefa por
> tarefa, num worktree criado com `superpowers:using-git-worktrees`. Os passos usam caixas (`- [ ]`). TDD: cada teste
> nomeado é escrito antes do código e visto falhando.

**Estado:** só desenho e plano. **Não implementado e sem autorização de execução.** Não há ramo, worktree, migração,
serviço, render, geração nem Flow. Aguarda a revisão do Codex.

**Revisão 1 (06/10/2026):** ajustes MF-P1 a MF-P4 do parecer do Codex
(`entrega-claude/REVISAO-PLANO-MONTAGEM-FINA-84412ff-2026-10-06.md`). R-MF-1 a R-MF-8 e as 12 tarefas se mantêm:
- **MF-P1:** a conferência e as confirmações de risco ficam presas à proposta exata e aos insumos vistos
  (`proposal_sha256`). Uma resposta atrasada ou um corte alterado nunca reaproveita a confirmação de outro corte
  (Contratos 3, 4 e 8; Tarefas 5 e 9).
- **MF-P2:** `restore` tem caminho próprio, sem exigir vídeo utilizável, arquivo, FFmpeg nem medição. Continuam valendo
  a autoria, o bloco, o ajuste-base e a concorrência (Contrato 3; Tarefa 5).
- **MF-P3:** regra única de validade. Uma saída é atual quando o snapshot de agora é o dela e as verificações
  passam, inclusive o arquivo íntegro. Restaurar exatamente uma montagem anterior pode reativar as saídas dela;
  montagem diferente nunca vira atual (Contrato 7, R-MF-9 e R-MF-10; Tarefas 6 e 10; aceite 4).
- **MF-P4:** o teto vale só para **aumentar** o ganho. Corte com 0 dB e atenuação são aceitos, com aviso, mesmo em
  fonte já acima do teto. O limite é “pelo pico de amostra medido”, sem prometer pico real nem ausência de saturação
  depois do AAC (Contrato 5, R-MF-8 e riscos).

**Base:** `main` em `1bc1483` (registro documental da retomada sobre `b381423`); revisão 1 sobre `3040dc0`. Banco
principal na v34. Piloto “O bolo da mãe” (`270a0139…`) entregue e aceito no geral; preservado.

**Origem:** `entrega-claude/RETOMADA-CLAUDE-TERMINAL-MONTAGEM-FINA-2026-10-06.md` (8 pontos e ensaio) e
`docs/planejamento/proxima-entrega-pos-piloto-2026-10-06.md` (sequência pós-piloto, item 1).

**Objetivo:** em cada cena de vídeo de uma obra autoral, escolher a entrada, a saída e o ganho do áudio. A prévia, a
marcação final, o MP4 final e o pacote CapCut saem com essas escolhas, reaproveitando os clipes aprovados, sem Flow e
sem geração. Os projetos com vídeo de origem continuam exatamente como hoje.

**Arquitetura (resumo):**
- **Ajuste de montagem** é uma linha nova, com histórico, numa tabela própria (`timeline_clip_edits`). Fica presa à
  cena estável (bloco), ao resultado exato (id, revisão, hash) e ao conteúdo da cena. Não toca roteiro, falas, prompts,
  resultados nem aprovações.
- **A linha do tempo autoral** passa a posicionar as cenas pela **duração montada** (o trecho escolhido). Mostra lado
  a lado três durações: planejada, da fonte e montada. Reaproveita `source_in_us`, `source_out_us` e `trimmed_us`, que
  já existem; não há segunda linha do tempo.
- **Um único filtro do FFmpeg** (`montage_args`) aplica o corte (vídeo e áudio, mesmo intervalo, grade de 30 quadros
  por segundo) e o ganho (`volume=…dB`). Prévia e MP4 final mudam só o perfil, como hoje.
- **Validade:** o ajuste aplicado entra no hash da linha do tempo e no snapshot **só quando existe**. Sem ajuste, os
  hashes, o snapshot e os argumentos do FFmpeg ficam idênticos aos de hoje, e o MP4 aceito do piloto continua atual.
- **Migração 0035:** necessária (tabela nova e coluna `cut_key` nas decisões por bloco).

**Tecnologia:** Python 3.14, FastAPI, SQLite e FFmpeg/FFprobe (Gyan 8.1, Chocolatey); React 19 e Vitest; SDK MCP;
Playwright 1.63 no ensaio.

## Restrições globais

- Interface em português do Brasil, identidade Dramatika, temas claro e escuro, 1440 px e 390 px.
- **Projetos com vídeo de origem idênticos:** mesmo hash da linha do tempo, mesmos conflitos, mesmos argumentos da
  prévia (`tests/dados/previa_argumentos_ouro.json`) e mesma regra de “atual”. Neles, o ajuste é recusado
  (`not_authored`).
- **Obra autoral sem ajuste idêntica:** mesmo `timeline_sha256`, mesmo snapshot e mesmos argumentos. No piloto:
  `6b50c577…a5b042` e `7efeb751…ba23e6da`, com a marcação `ee641eec` e o MP4 `e0b2e05d` atuais.
- **Ajuste ≠ roteiro.** Duração planejada, falas, prompts, resultados e aprovações não mudam. Encurtar o trecho
  exibido não invalida a aprovação da geração.
- **Nenhum corte automático.** O estúdio mede, avisa e grava o que alguém escolheu, com autoria. Energia não reconhece
  fala; silêncio não quer dizer sobra.
- **Sem voz nova, trilha, normalização automática, limitador ou tratamento externo** nesta entrega.
- **Pacote CapCut continua “pacote”, não draft.** Sem integração nova com Elton ou CapCut.
- **Sem geração, Flow, API paga ou publicação.** Ensaio com clipes sintéticos do FFmpeg, numa cópia nova na 8797.
- **Nada sintético no principal.** O worktree nunca abre o banco real: o servidor do ensaio sobe com
  `ALTERLIFE_DATA_DIR` apontando para a cópia, nunca pelo `start.ps1` (a aplicação migra o banco ao abrir:
  `api/app.py:382`, `db.migrate`).
- Formatar com ruff só os arquivos tocados; no frontend, não rodar Prettier em arquivo inteiro. Python com `\` vai por
  Edit/Write, nunca por heredoc.
- Registrar o método em `docs/metodo-execucao-e-skills/projetos/montagem-fina-autoral.md`.

## O que o código já tem (lido em `1bc1483`)

| Peça | Hoje | O que reaproveita / o que falta |
|---|---|---|
| `domain/assembly.py` `TimelineClip` | `source_in_us` (sempre 0), `source_out_us`, `fill_us`, `trimmed_us`, `fill_mode`, `audio_policy`, `decisions` | Reaproveita os campos. Faltam: duração planejada e montada, ganho, ajuste aplicado e histórico |
| `timeline/authored.py` `build_authored_timeline` | Posição = `block.source_start_us` (planejada). `used = min(clipe, planejada)`. Curto pede preencher; longo corta no fim com `trimmed`; som além do fim é `speech_cut` | Posição passa a ser a soma das durações montadas. Ramo novo para cena com corte. O ramo sem corte fica igual |
| `timeline/decisions.py` | Decisões presas a `DecisionInputs` (MF4), nunca apagadas | Falta a identidade do corte (`cut_key`) nos insumos |
| `timeline/snapshot.py` | Documento canônico; `SNAPSHOT_VERSION = 1` entra na regra de “atual” | **Subir a versão desatualizaria o MP4 aceito do piloto.** Por isso, campos condicionais (R-MF-6) |
| `exports/ffmpeg.py` `montage_args` | Vídeo: `trim=end=out` antes do `fit` (que tem `fps=30`). Áudio: `atrim=end=out`. Não há início nem `volume` | Para cena com ajuste: `fit` → `trim=start:end`; `atrim=start:end`; `volume=…dB`. Sem ajuste, a mesma string de hoje |
| `timeline/outputs.py`, `final_export.py`, `jobs.py` | Prévia e MP4 autorais pelo snapshot; `prepare` congela e confere hashes (F2-I1); cinco passos com Retomar | Nada novo no mecanismo. O snapshot carrega o ajuste, e o resto segue |
| `exports/capcut.py` | `tempos.csv` com início, fim e “usar até”; manifesto já tem `source_in_us`; `check_package` compara `source_out_us` | Faltam entrada e ganho no CSV e na conferência; `falas.srt` nos tempos montados |
| `mcp/server.py` | `get_assembly` só lê; não há ferramenta para gravar na montagem | Ferramenta nova só de leitura `check_clip_edit`; gravar continua na interface ou na instância de agente |
| `AssemblySection.tsx` (777 linhas) | `AuthoredClipRow` e `BlockDecisions` | Painel novo em arquivo próprio (`ClipEditPanel.tsx`) |
| `authored/materialize.py` | Reordenar = `retimed` (mesmo bloco); retirar = `deleted`; a mesma chave reaparecendo vira **bloco novo** | Remover e reinserir não traz o ajuste antigo; reordenar o preserva |
| `production/audio_measure.py`, `analysis/audio.py` | `SoundMeasure` guarda só o fim do som (`som_ate`); `extract_wav` e `envelope` (janelas de 50 ms) | Medição do trecho (início e fim retirados e pico) feita na conferência do ajuste, sem mudar `SoundMeasure` |

## Evidência do piloto (só leitura, sem escrita)

Fontes: `GET /api/projects/270a0139…/timeline` na 8742 e `studio.sqlite3` aberto com `mode=ro`. `user_version` = 34.
Nenhuma decisão por bloco (`timeline_block_decisions` vazio), nenhuma escolha de áudio, marcação `ee641eec` e MP4
`e0b2e05d` com o snapshot `7efeb751…`, ambos atuais.

| Cena | Planejada | Clipe | Usado | Som medido (energia) | Revisão |
|---|---|---|---|---|---|
| C01 | 6,0 s | 6,016 s | 6,0 s | até 5,75 s | provisória |
| C02 | 6,0 s | 6,016 s | 6,0 s | até 4,75 s | concluída |
| C03 | 4,0 s | 4,01 s | 4,0 s | até 2,25 s | concluída |
| C04 | 4,0 s | 4,01 s | 4,0 s | até 4,00 s (nível −27,7 LUFS na avaliação) | concluída |
| C05 | 4,0 s | 4,01 s | 4,0 s | contínuo (sem fala planejada) | concluída |
| C06 | 6,0 s | 6,016 s | 6,0 s | até 4,95 s | provisória |
| C07 | 6,0 s | 6,016 s | 6,0 s | até 5,95 s | concluída |
| C08–C09 | 4,0 s | 4,01 s | 4,0 s | até 4,00 s | concluída |
| C10 | 6,0 s | 6,016 s | 6,0 s | até 4,45 s | concluída |
| C11 | 6,0 s | 6,016 s | 6,0 s | até 6,00 s | provisória |
| C12 | 6,0 s | 6,016 s | 6,0 s | até 5,25 s | provisória |

Leitura: hoje a montagem nunca encurta uma cena. As sobras que Coletex notou só saem com um corte escolhido. O fim do
som medido não é o fim da fala nem da ação (em C11, por exemplo, o abraço vem depois da fala).

## Desenho

### Contrato 1 — três durações e as posições da montagem

- **Planejada** (`planned_duration_us`): do roteiro autoral aprovado (`block.source_end_us − source_start_us`). Não muda.
- **Da fonte** (`clip_duration_us`): do resultado aprovado. Não muda.
- **Montada** (`montage_duration_us`):
  - **sem corte:** a de hoje, igual à planejada (cobre preenchimento e sobra);
  - **com corte:** `source_out_us − source_in_us`, sem preenchimento. Cortar uma pausa é escolha editorial: o estúdio
    não completa até a duração planejada.
- **Posições:** `timeline_start_us` de cada cena = soma das durações montadas das anteriores, na ordem do roteiro.
  `TimelineView.duration_us` = soma das montadas. Também passam a existir `TimelineView.planned_duration_us` e, por
  clipe, `planned_start_us` e `planned_duration_us`. A checagem de cobertura (`coverage`) continua nos tempos
  planejados.
- Sem nenhum corte, as posições ficam iguais às planejadas, o que mantém hash e snapshot de hoje.
- **Emendas:** são calculadas na ordem da montagem. Um corte que muda o fim de A ou o começo de B torna a passagem
  A>B uma **emenda alterada pelo corte**: entra em `new_junctions` (`reason = "corte"`) e é confirmada no “Marcar como
  final”, como as emendas novas de hoje (R-MF-5).
- **Falas na montagem:** cada fala planejada da cena é levada para o tempo montado:
  `início_montado = início_da_cena_montada + (início_relativo − source_in_us)`, limitado ao trecho. Fala inteira fora
  do trecho sai do `falas.srt`, e a ficha do ajuste diz isso. O segmento no banco (texto, tempos planejados e
  aprovação) não muda.

### Contrato 2 — o corte: unidade, quadros e limites

- **Unidade:** a API recebe e devolve µs (como o resto do estúdio). O banco guarda **quadros inteiros a 30 fps**
  (`in_frame`, `out_frame`, `frame_rate = 30`), que é a grade da saída (`FPS = 30`). Assim, a imagem e o som cortam no
  mesmo instante exato, e as durações somam sem deriva.
- **Arredondamento:** para o quadro mais próximo; meio quadro arredonda para cima.

  ```python
  FRAME_RATE = 30

  def frame_of(us: int) -> int:
      return (us * FRAME_RATE + 500_000) // 1_000_000

  def us_of(frame: int) -> int:
      return (frame * 1_000_000 + FRAME_RATE // 2) // FRAME_RATE

  def max_frame(clip_us: int) -> int:  # último quadro inteiro do clipe
      return clip_us * FRAME_RATE // 1_000_000
  ```

  Exemplo do ensaio: 0,4 s → quadro 12 → 400 000 µs; 4,7 s → quadro 141 → 4 700 000 µs; trecho de 129 quadros, 4,3 s.
- **Limites:** valem para o valor recebido **e** para o arredondado, como no X das decisões (−1 µs não pode virar 0 e
  passar):
  - `0 ≤ in`;
  - `out ≤ duração do clipe`, e `out_frame ≤ max_frame(clipe)`;
  - `out_frame − in_frame ≥ 15` (0,5 s);
  - só um dos dois informado → o outro assume o padrão (`in` = 0; `out` = o fim usado hoje);
  - nenhum dos dois → ajuste só de ganho, com o intervalo padrão (preenchimento e decisões continuam como hoje).
- Recusas com `edit_invalid`: vazio, invertido, curto demais, fora do arquivo, valor negativo, imagem (cena de imagem
  não tem corte) e cena sem vídeo aprovado utilizável (`edit_not_applicable`).
- **Velocidade e sincronia:** o mesmo intervalo vale para imagem e som; não há `setpts` de escala nem `atempo`.
- **Clipe curto, congelar e preto:** o corte nunca passa do fim do clipe. Com corte, não há preenchimento. A decisão de
  preencher que já existir **deixa de se aplicar** enquanto o corte vigorar (o `cut_key` mudou). Voltar ao padrão a
  faz valer de novo, porque os insumos voltam a ser os mesmos (Contrato 3).

### Contrato 3 — persistência, histórico, validade e concorrência

- **Tabela `timeline_clip_edits`** (só cresce; nunca apaga; só supera, uma vez). Cada linha guarda:
  - `action`: `set` ou `restore`;
  - quadros, ganho e nota;
  - riscos confirmados e a medição do trecho;
  - autoria (`actor` e `actor_kind`), `created_at`, `superseded_at` e `base_edit_id` (o ajuste que a pessoa viu);
  - impressão dos insumos: `result_id`, `result_revision`, `result_sha256`, `clip_duration_us`, `block_duration_us`
    e `content_sha256` (o mesmo `content_sha256` das decisões, com as falas e os tempos relativos).
- **Ajuste vigente da cena** = a linha mais recente não superada.
  - `restore` → sem ajuste.
  - `set` → só se aplica se **todos** os insumos forem iguais aos de agora, o resultado estiver utilizável, os limites
    valerem e os riscos recalculados forem exatamente os confirmados.
  - Senão, fica **não aplicado**, com o motivo, e a cena usa o padrão. Aparece um aviso informativo
    `edit_not_applied` com o botão “Usar estes valores no vídeo de agora”, que conferiria e gravaria um ajuste novo.
- **Efeitos:**

  | Mudança | Efeito no ajuste |
  |---|---|
  | Trocar o resultado aprovado | Não aplicado (“era de outro vídeo”). Um ajuste velho nunca se aplica sozinho ao arquivo novo |
  | Aprovar ou revisar de novo o mesmo resultado | Não aplicado (a revisão mudou), como nas decisões (MF4) |
  | Arquivo mudou no disco | Recusa na escrita (`input_changed`). No `prepare`, a F2-I1 recusa sem montar |
  | Editar a cena ou uma fala no roteiro | Não aplicado (`content_sha256`) |
  | Reordenar (retimed puro) | Continua valendo; as posições são recalculadas; as emendas mudam |
  | Retirar a cena e reinserir a mesma chave | O materializador cria **bloco novo**: o ajuste antigo fica na história do bloco retirado |
  | Mudar a política de áudio para mudo | O corte vale; o ganho fica gravado, mas “sem efeito: áudio do clipe mudo” (`gain_applied = false`) |

- **Restaurar o padrão** (MF-P2) grava uma linha `restore`, com autoria, que supera a vigente.
  - Se nada mais mudou desde o ajuste, a montagem volta exatamente à de antes (mesmo hash e mesmo snapshot). Se
    outra coisa mudou (fala, decisão, resultado), volta ao padrão de agora.
  - Reaplicar um ajuste antigo = carregar os valores dele no painel e gravar uma linha `set` nova, com conferência
    nova.
- **Dois caminhos de escrita** (MF-P2):

  | Confere | `set` | `restore` |
  |---|---|---|
  | Autoria (`actor` não vazio e tipo) | sim | sim |
  | Obra autoral (`not_authored`) | sim | sim |
  | Bloco do projeto, não retirado (`NotFound` / `block_removed`) | sim | sim |
  | `expected_timeline_sha256` e `base_edit_id` iguais aos de agora (`RevisionConflict`) | sim | sim |
  | Existe ajuste vigente `set` (senão `no_change`) | — | sim |
  | Vídeo aprovado utilizável (`edit_not_applicable`) | sim | **não** |
  | Hash do arquivo no disco = o aprovado (`input_changed`, F2-I1) | sim | **não** |
  | FFmpeg e medição do trecho (`ffmpeg_missing`) | sim | **não** |
  | Limites, ganho, riscos e `expected_proposal_sha256` (MF-P1) | sim | **não** |

  - Restaurar não cria intervalo nem aumenta volume. Por isso funciona com a aprovação retirada, com o arquivo
    ausente e sem FFmpeg.
  - A linha `restore` guarda os campos do resultado nulos (permitido pela migração). Não toca resultado, aprovação,
    arquivo nem decisão.
  - “Sem corte e 0 dB” recebido como `set` vai pelo caminho de `restore` (Contrato 5).
- **Concorrência (como `decide_block`):**
  - os dois caminhos recebem `expected_timeline_sha256` e `base_edit_id`; dentro da transação, refazem a linha do
    tempo e conferem os dois (`RevisionConflict`, nada gravado);
  - só no `set`: antes da transação, confere o hash do arquivo aprovado no disco (o da F2-I1) e mede o trecho; dentro
    dela, confirma que o resultado medido ainda é o aprovado e que a proposta é a conferida (MF-P1).
- **Proposta conferida** (MF-P1): `proposal_sha256` = SHA-256 do JSON canônico com:
  - a proposta normalizada: `in_frame`, `out_frame` (ou nulos) e `gain_tenths_db`;
  - os insumos vistos: `block_id`, `result_id`, `result_revision`, `result_sha256`, `content_sha256`,
    `timeline_sha256` e `base_edit_id`;
  - `file_sha256` e o resumo da medição (pico e som retirado do começo e do fim).

  O `check` devolve esse valor com os riscos. O `set` exige `expected_proposal_sha256` igual ao que o servidor
  recalcula, com os valores recebidos e os insumos de agora. Senão: `proposal_mismatch`, com o valor atual e os riscos
  atuais, e nada é gravado. A impressão fica na linha gravada (`proposal_sha256`) para auditoria. Não é outra
  aprovação: é a identidade do que foi conferido e confirmado.
- **Decisões por bloco (`DecisionInputs`):** ganham `cut_key` (`"12-141"` ou nulo). As linhas antigas ficam com nulo,
  igual ao “sem corte” de agora, e continuam valendo. Com corte:
  - `fill_freeze`, `fill_black` e `not_speech_after` não se aplicam (escrita recusada com `decision_not_applicable`:
    o som retirado é confirmado no próprio corte);
  - `speech_checked` continua o mecanismo para som contínuo ou não medido com fala planejada, mas **precisa ser
    renovada** quando o corte muda (R-MF-4);
  - o ganho não entra no `cut_key`: ajustar só o volume não renova decisão nenhuma.

### Contrato 4 — proteção de fala e ação

A conferência (`check`) e a escrita calculam, a partir do ajuste proposto:
- **tempo usado:** entrada, saída, montada, retirado do começo e do fim;
- **riscos que exigem confirmação** (chave exata + nota obrigatória de 1 a 500 caracteres):
  - `fala:<line_key>` — uma fala **planejada** da cena (tempo relativo do roteiro) começa antes da entrada ou termina
    depois da saída. A mensagem diz que o tempo é planejado e que o clipe pode não segui-lo;
  - `som:inicio` / `som:fim` — **som medido por energia** (trechos de pelo menos 100 ms acima do limiar da medição do
    clipe) dentro da parte retirada. Só para clipe com medição `som_ate`. Com `continuo`, `nao_medido`, `muda` ou
    `sem_trilha`, a energia não diz nada útil; nesses casos vale o Contrato 3 (`speech_checked` renovada).
- **avisos sem confirmação:**
  - fala planejada a menos de 200 ms de uma borda;
  - “ações e reações não são medidas: assista à cena na prévia antes de gravar”, sempre que algo é retirado.
- A escrita exige `acknowledged_risks` **igual** à lista calculada; senão, `risks_not_confirmed` com a lista, e nada é
  gravado. Ajuste sem risco não pede confirmação: não há microaprovação além da escolha do próprio corte.
- **A confirmação vale para uma proposta só** (MF-P1). A chave do risco sozinha não basta: mover a saída dentro da
  mesma fala continua dando `fala:<line_key>`. Por isso:
  - a escrita confere `acknowledged_risks` **e** `expected_proposal_sha256` (Contrato 3). Uma confirmação dada ao
    corte A nunca autoriza o corte B, mesmo com as mesmas chaves;
  - a mensagem do risco traz a borda e o quanto a fala atravessa (“a fala termina em 4,90 s; a saída em 4,70 s corta
    0,20 s”). A pessoa confirma o que de fato vê;
  - o servidor sempre recalcula os riscos e recusa insumo velho; não confia na lista que o cliente manda.
- **Continua valendo:** `no_audio`, `speech_unmeasured`, `new_junction` (ordem), `image_still` e as decisões de
  cenas sem corte.
- **Não se aplica com corte:** `short`, `filled`, `speech_uncovered`, `speech_cut`, `sound_declared` e `trimmed`.
  Ficam no lugar `edited` (informativo: trecho, durações, riscos confirmados com nota e autoria) e, quando a passagem
  muda, a emenda alterada pelo corte.
- Nenhum texto diz que a análise comprova fala inteira. Testes sintéticos validam o mecanismo, não arte nem lip sync.

### Contrato 5 — ganho de áudio reversível

- **Unidade e faixa:** dB, de −24 a +12, em passos de 0,5 dB. Fica guardado em décimos (`gain_tenths_db`, de −240 a
  120, múltiplo de 5), para não haver ponto flutuante nos hashes. Justificativa:
  - +12 dB cobre a C04 (−27,7 LUFS) até a faixa usual de fala no celular, sem levantar demais o ruído de fundo;
  - −24 dB atenua um clipe alto; abaixo disso, use mudo;
  - 0,5 dB fica abaixo da menor diferença perceptível (cerca de 1 dB).
- **Neutro:** 0 dB não emite filtro nenhum. Gravar “sem corte e 0 dB” equivale ao padrão: o servidor grava como
  `restore` se houver ajuste vigente; senão, não grava nada (`no_change`).
- **Limite pelo pico medido** (MF-P4):
  - **Medição:** pico de **amostra** do trecho (`volumedetect`, `max_volume`). Não mede o pico real entre amostras
    (*true peak*) nem garante a ausência de saturação depois da codificação AAC. A folga de −1 dBFS é conservadora,
    não uma prova. A interface diz “limite pelo pico medido”, nunca “sem saturar”.
  - **Ganho positivo:** o teto é o maior múltiplo de 0,5 dB com `pico + ganho ≤ −1,0 dBFS`, limitado a +12 (campo
    `gain_max_by_peak_db`). Acima dele, a escrita é recusada (`gain_clips`), com o teto na mensagem. Sem medição
    (FFmpeg ausente ou falha), ganho positivo é recusado (`gain_unmeasured`).
  - **Ganho 0 e atenuação:** sempre aceitos, com corte ou sem, mesmo quando a fonte já passa do teto. Corte e
    atenuação não aumentam o volume. Se o pico medido do trecho já passa de −1 dBFS, aparece o aviso “a fonte já passa
    do limite pelo pico medido (pico X dBFS); o estúdio não corrige: considere atenuar”, sem bloquear. O teto,
    negativo nesse caso, não se aplica a 0 dB nem a atenuação.
  - **Sem medição, ganho 0 ou negativo:** aceito, sem nenhuma afirmação sobre o nível. A ficha diz “nível não
    medido”.
  - Não há limitador, normalização nem tratamento de voz; isso fica fora desta entrega.
- **Ganho e política:** só tem efeito com `preserve` e clipe com áudio. A escrita recusa ganho ≠ 0 em clipe sem
  trilha ou com `mute` (`gain_not_applicable`). `generated` não existe na obra autoral. Nos projetos com vídeo, nada
  disso entra nesta entrega.

### Contrato 6 — uma montagem de referência

- **A mesma linha do tempo** (ordem, intervalos, ganho e duração) alimenta a prévia, o trecho de prévia por cena, a
  marcação final (snapshot), o MP4 final e o pacote CapCut. Não existe cálculo paralelo na interface: o painel lê os
  números do servidor.
- **FFmpeg, só para cena com ajuste aplicado** (sem ajuste, a mesma string de hoje):

  ```python
  # vídeo: CFR 30 fps primeiro (fit inclui fps=30), depois o corte por tempo, que cai exatamente num quadro
  f"[{index}:v]{fit},trim=start={_sec(clip.source_in_us)}:end={_sec(clip.source_out_us)},"
  f"setpts=PTS-STARTPTS,trim=duration={_sec(length)}[v{index}]"
  # áudio: o mesmo intervalo; o ganho só quando aplicado e diferente de zero
  gain = f",volume={clip.gain_db:.1f}dB" if clip.gain_applied and clip.gain_db else ""
  f"[{index}:a:0]atrim=start={_sec(clip.source_in_us)}:end={_sec(clip.source_out_us)},asetpts=PTS-STARTPTS,"
  f"aresample=48000,aformat=channel_layouts=stereo{gain},adelay=delays={delay}:all=1[g{index}]"
  ```

  O ajuste só de ganho (sem corte) mantém a cadeia de vídeo de hoje e acrescenta `volume` ao áudio.
- **Pacote CapCut** (continua pacote, não draft):
  - com algum ajuste vigente, `tempos.csv` ganha as colunas `entrada_do_clip_s` e `ganho_db`, e o LEIA-ME ganha o
    passo “corte o clip entre `entrada_do_clip_s` e `usar_do_clip_s`; aplique `ganho_db` no volume do clip”;
  - os arquivos de mídia continuam os aprovados, inteiros (o hash bate com o resultado);
  - `falas.srt` sai nos tempos montados; o manifesto ganha `gain_tenths_db` e `edit_id` por clipe;
  - `check_package` passa a comparar também `source_in_us` e o ganho (“o trecho usado do clip mudou”, “o ganho do clip
    mudou”). Ajuste diferente nunca sai em silêncio;
  - sem ajuste, o pacote é o de hoje.

### Contrato 7 — validade e retomada

- **Hash da linha do tempo autoral** (`authored._hash`): a lista `extra` de cada clipe ganha
  `["edit", edit.id, in_us, out_us, gain_tenths_db, gain_applied]` **só quando há ajuste aplicado**.
- **Snapshot:** o bloco ganha `"edit": {id, in_us, out_us, gain_tenths_db, gain_applied, acknowledged_risks}` **só
  quando há ajuste aplicado**. As posições (`start_us`/`end_us`) e `duration_us` já são as montadas.
  `SNAPSHOT_VERSION` continua 1 (R-MF-6). As emendas alteradas pelo corte entram em `junctions`.
- **Regra única de “atual”** (MF-P3), para toda saída com `snapshot_sha256` (a regra antiga D-F2-4 das saídas sem
  snapshot não muda). Uma saída é atual se, e somente se:
  1. o snapshot de agora, no modo de áudio dela, é **igual** ao dela (a mesma montagem e os mesmos insumos: ordem,
     intervalos, ganho, resultados, aprovações, falas, decisões e emendas);
  2. a mesma `snapshot_version`;
  3. não foi feita durante uma mudança (`changed_during_render`; essa saída nunca volta a ser atual, porque o
     registro diz que a montagem mudou durante o render);
  4. **se tem arquivo, ele existe e está íntegro:** o tamanho é igual a `size_bytes` e o SHA-256 **dos bytes lidos
     agora** é igual a `sha256` (R-MF-10, MF-P3-C).
     - Tamanho e `mtime_ns` iguais não provam bytes iguais: um arquivo pode ser trocado por outro do mesmo tamanho com
       a data anterior restaurada. Por isso **não há cache por metadados** na decisão de “atual”.
     - Arquivo ausente, alterado ou com erro de leitura → não atual, com o motivo “arquivo ausente”, “arquivo
       alterado” ou “arquivo ilegível”. Erro de leitura nunca libera a saída.
- **Onde os bytes são lidos** (MF-P3-C), sempre por inteiro, contra o `sha256` registrado, mesmo com tamanho e data
  iguais:
  - **Ao selecionar como atual** (`output_view`, inclusive ao reativar no A → B → A): só nas saídas que passam nos
    itens 1–3, as compatíveis com o snapshot de agora. As históricas incompatíveis não são relidas (já não são
    atuais), e o histórico continua sem varredura: para elas basta `stat` (“arquivo ausente” ou nada). A releitura vale
    por uma construção da linha do tempo; na próxima, lê de novo.
  - **Ao liberar a exportação** (`export_eligibility`, R-MF-9): a marcação não tem arquivo, então a escolha da
    marcação compatível não lê bytes de saída. A exportação continua conferindo os **insumos** pela F2-I1, sem
    mudança.
  - **Ao entregar o arquivo** (`output_file`, rota `GET`/`HEAD /api/assembly-outputs/{id}/file`, com ou sem `Range`,
    para baixar ou tocar): saída com snapshot só é servida depois de reler os bytes e conferir o SHA-256. Se não
    bater, `file_changed` (409); se não der para ler, `file_unreadable` (409). Em nenhum dos dois casos sai byte algum.
    As saídas sem snapshot (D-F2-4) são entregues como hoje.
  - **Custo:** uma leitura por saída compatível a cada construção da linha do tempo e a cada pedido do arquivo (no
    piloto, a prévia `32b41864` e o MP4 `e0b2e05d`, de dezenas de MB). O ensaio mede o tempo do `GET /timeline` e do
    pedido do arquivo; isso não muda a regra.
- **Consequências:**
  - mudar o ajuste muda o snapshot: as saídas de antes ficam “desatualizadas”, no histórico e baixáveis. Uma saída de
    outra montagem nunca é rebatizada como atual;
  - **restaurar exatamente** uma montagem anterior (A → B → A, sem outra mudança) torna o snapshot de agora igual ao
    de A. As saídas de A voltam a ser atuais se passarem nos itens 1–4. Não se exige render novo só porque a saída é
    antiga;
  - se outra fonte mudou entretanto (fala, aprovação, decisão, resultado), o snapshot difere e nada de A volta a ser
    atual;
  - pedido velho → `stale_snapshot` sem arquivo;
  - mudança durante o render → “mudou durante a montagem”, registrada com os insumos congelados;
  - o arquivo aceito (`fc6ef3fa…`) nunca é substituído: cada MP4 tem nome pelo snapshot, e o registro é idempotente
    pela tarefa.
- **Marcação de final compatível** (R-MF-9). Hoje `export_eligibility` e `TimelineView.final` usam só a marcação
  **mais recente**. Depois de A → B (marcado) → A, a marcação de B fica desatualizada, e a de A, mais antiga, volta a
  valer pela regra acima. Passa a valer:
  - `export_eligibility` escolhe a marcação nova (com snapshot) **mais recente cujo snapshot é o de agora, no modo
    pedido**. Se não houver, responde como hoje, pela mais recente (`stale_snapshot`, `final_mark_legacy`,
    `audio_mode_mismatch` e `not_final`). Os bloqueios de agora (`final_blockers`) continuam conferidos, e a marcação
    antiga sem snapshot nunca libera;
  - `TimelineView.final` = essa marcação compatível, se houver; senão, a mais recente. A interface mostra “a marcação
    de <data> voltou a valer: a montagem de agora é a mesma” quando ela não é a mais nova;
  - o `prepare` do MP4 final continua conferindo tudo de novo (elegibilidade, snapshot e hashes dos arquivos
    aprovados). A igualdade do snapshot não pula nenhuma condição de exportação;
  - nos projetos com vídeo, isso só muda o resultado no mesmo ciclo A → B → A (por exemplo, trocar a política de
    áudio e voltar). A saída e a marcação daquela montagem já aparecem como atuais pela regra de hoje; a mudança só
    alinha a exportação com o que a tela já mostra. A Tarefa 0 registra o estado das saídas para provar que nada
    muda sem o ciclo.
- **F2-I1:** o `prepare` continua conferindo o hash de cada arquivo aprovado antes de congelar. Os quadros e o ganho
  vêm do snapshot congelado.
- **Tarefas, interrupção, parcial e retomada:** sem mudança de mecanismo. Os testes de hoje continuam e ganham casos
  com corte.

### Contrato 8 — interface e agente

- **Interface (Produção → Montagem, identidade de hoje):** na linha da cena autoral, o botão “Ajustar corte e volume”
  abre o painel `ClipEditPanel` logo abaixo (largura total; em 390 px, empilhado). O painel tem:
  - **Durações:** “Planejada 4,00 s · Clipe 4,01 s · Montada 3,20 s”.
  - **Player do clipe aprovado** (`get_generation_result_content`) com “Marcar entrada aqui”, “Marcar saída aqui”,
    “−1 quadro” e “+1 quadro”, campos em segundos com quadro, “Tocar o trecho” (entrada → saída, em laço) e “Tocar o
    padrão” para comparar antes e depois.
  - **Ganho:** seletor de −24 a +12 dB, com “limite pelo pico medido: +X dB (pico de amostra; não garante ausência
    de saturação depois da codificação)” vindo do `check`. Mostra o aviso de fonte acima do teto quando houver. A
    escuta no navegador usa Web Audio (`GainNode`) e é rotulada “aproximação; a referência é a prévia”.
  - **Riscos** do `check`: uma caixa por risco, com nota obrigatória, e avisos de ação e reação.
  - **Conferência da proposta de agora** (MF-P1):
    - o painel calcula uma impressão local da proposta: quadros e ganho normalizados por `frames.ts`, mais `block_id`,
      `result_id`, `result_revision`, `timeline_sha256` e `base_edit_id` vistos;
    - cada pedido de `check` sai marcado com essa impressão. A resposta só é usada se a impressão ainda for a de
      agora; resposta atrasada de uma proposta anterior é descartada;
    - mudar entrada, saída ou ganho (inclusive para um valor que dá a mesma chave de fala), ou receber uma linha do
      tempo nova com outro resultado, revisão, hash ou ajuste-base, **limpa as confirmações** e pede nova
      conferência. A nota fica como rascunho;
    - “Salvar o ajuste” só habilita com a resposta do `check` da proposta de agora e todos os riscos dela marcados.
      Envia o `proposal_sha256` daquela resposta. O servidor confere de novo e recusa o que estiver velho (Contrato 3).
  - **Botões:** “Salvar o ajuste” e “Voltar ao padrão”.
  - **Depois de salvar:** “Prévia desta cena com as vizinhas” (`start_preview` com `block_ids` = anterior, esta e
    próxima), a referência real.
  - **Histórico de ajustes** com autoria, “vale / substituído / não aplicado: motivo” e “Usar estes valores”.
  - A faixa da linha do tempo já cresce pela duração montada.
  - Nada disso aparece em projeto com vídeo.
- **Agente:**

  | Ação | Interface | Instância de agente (REST, 8799, `actor_kind = agent`) | MCP (stdio) |
  |---|---|---|---|
  | Ler cortes, durações, validade, autoria | Painel | `GET /timeline` | `get_assembly` (já devolve o `TimelineView`) |
  | Conferir uma proposta sem gravar | Painel (`check`) | `POST …/edit/check` | **`check_clip_edit`** (nova, só leitura) |
  | Gravar ou restaurar | “Salvar” e “Voltar ao padrão” | `POST …/edit` | **não existe** |
  | Prévia | Botões de prévia | `POST …/assembly/preview` | não existe |

  - **Autoria efetiva:** `actor` = `ALTERLIFE_REVIEWER` da instância e `actor_kind` = tipo dela, gravados na linha e
    no histórico; a interface mostra “(agente)”.
  - O REST da instância de agente não é apresentado como MCP. O MCP continua sem escrita na montagem e sem permissão
    nova.
  - **Delegação:** o agente grava ajustes em cópias durante esta entrega. No piloto real, a escolha dos cortes é de
    Coletex, ou de uma delegação nova e explícita. A delegação de conclusão do piloto não cobre recortar o vídeo
    aceito.
  - O agente segue as mesmas regras de risco da pessoa, sem aprovações extras.

### Escolhas técnicas recomendadas (para a revisão do Codex)

- **R-MF-1:** com corte, a cena dura o trecho escolhido, e as seguintes andam. Não há preenchimento até a planejada.
- **R-MF-2:** quadros inteiros a 30 fps no banco; µs na API; meio quadro arredonda para cima.
- **R-MF-3:** mínimo de 0,5 s (15 quadros) por trecho.
- **R-MF-4:** com corte, as decisões de preencher e “não é fala” não se aplicam. `speech_checked` se renova a cada
  corte novo. O ganho não renova decisões.
- **R-MF-5:** a emenda alterada por corte é confirmada no “Marcar como final”, na mesma lista das emendas novas.
- **R-MF-6:** campos condicionais no hash e no snapshot, sem subir `SNAPSHOT_VERSION`. Subir a versão marcaria
  como desatualizadas todas as saídas existentes, o MP4 aceito incluído, sem nada ter mudado. **Custo:** um campo
  condicional esquecido é mais difícil de notar; por isso há teste parametrizado por campo (Tarefa 4).
- **R-MF-7:** ajuste não aplicado é aviso informativo, não bloqueio. A cena usa o padrão, visível na linha e no
  `get_assembly`.
- **R-MF-8:** em vez de limitar, recusa o **aumento** de ganho que passaria de −1 dBFS pelo pico de amostra medido.
  0 dB e atenuação são sempre aceitos (com aviso se a fonte já passa do teto). O limite não promete *true peak* nem
  ausência de saturação depois do AAC (MF-P4).
- **R-MF-9:** a exportação usa a marcação compatível mais recente (snapshot igual ao de agora), não só a mais nova,
  para que A → B → A não exija marcar de novo uma montagem idêntica (MF-P3).
- **R-MF-10:** ser atual exige o arquivo íntegro: o tamanho e o SHA-256 dos bytes lidos agora, sem cache por
  metadados. Assim, restaurar não reativa uma saída cujo arquivo sumiu ou mudou (MF-P3). A releitura é feita só nas
  saídas compatíveis com o snapshot e na entrega do arquivo (MF-P3-C).

**Decisões de Coletex:** nenhuma nova nesta etapa. A escolha artística dos cortes do piloto é dele, depois do aceite
técnico (seção final).

## Interfaces e dados

### Migração `0035_montagem_fina.sql`

```sql
-- AlterLife Studio — migração 0035 (montagem fina autoral: corte de entrada/saída e ganho por cena).
-- Plano: docs/planejamento/plano-montagem-fina-autoral-2026-10-06.md.
-- timeline_clip_edits é nova (só cresce; superar uma vez). timeline_block_decisions ganha cut_key (nulo nas linhas
-- antigas = sem corte), e o gatilho de “só superar” é recriado incluindo a coluna. Nenhuma linha antiga muda.

CREATE TABLE timeline_clip_edits (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),
    action TEXT NOT NULL CHECK (action IN ('set', 'restore')),
    frame_rate INTEGER NOT NULL DEFAULT 30 CHECK (frame_rate = 30),
    in_frame INTEGER,
    out_frame INTEGER,
    gain_tenths_db INTEGER,
    note TEXT,
    acknowledged_risks_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(acknowledged_risks_json)),
    measure_json TEXT CHECK (measure_json IS NULL OR json_valid(measure_json)),
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL,
    superseded_at TEXT,
    base_edit_id TEXT REFERENCES timeline_clip_edits (id),
    -- impressão dos insumos (como MF4): o ajuste só se aplica enquanto todos forem iguais aos de agora
    result_id TEXT REFERENCES generation_results (id),
    result_revision INTEGER,
    result_sha256 TEXT,
    clip_duration_us INTEGER,
    block_duration_us INTEGER,
    content_sha256 TEXT,
    proposal_sha256 TEXT,                   -- MF-P1: a proposta conferida e confirmada (só em set)
    CHECK ((in_frame IS NULL) = (out_frame IS NULL)),
    CHECK (action = 'restore' OR (gain_tenths_db IS NOT NULL AND result_id IS NOT NULL AND result_revision IS NOT NULL
           AND result_sha256 IS NOT NULL AND clip_duration_us IS NOT NULL AND block_duration_us IS NOT NULL
           AND content_sha256 IS NOT NULL AND proposal_sha256 IS NOT NULL)),
    CHECK (action = 'set' OR (in_frame IS NULL AND gain_tenths_db IS NULL AND proposal_sha256 IS NULL)),
    CHECK (in_frame IS NULL OR (in_frame >= 0 AND out_frame - in_frame >= 15)),
    CHECK (gain_tenths_db IS NULL OR (gain_tenths_db BETWEEN -240 AND 120 AND gain_tenths_db % 5 = 0)),
    CHECK (acknowledged_risks_json = '[]' OR (note IS NOT NULL AND length(trim(note)) BETWEEN 1 AND 500)),
    CHECK (note IS NULL OR length(note) <= 500)
);
CREATE INDEX timeline_clip_edits_by_block ON timeline_clip_edits (project_id, block_id, superseded_at);

CREATE TRIGGER timeline_clip_edits_never_delete BEFORE DELETE ON timeline_clip_edits
BEGIN
    SELECT RAISE (ABORT, 'ajustes da montagem nunca são apagados: supere com um novo');
END;
CREATE TRIGGER timeline_clip_edits_only_supersede BEFORE UPDATE ON timeline_clip_edits
WHEN OLD.superseded_at IS NOT NULL OR NEW.superseded_at IS NULL
     OR NEW.id IS NOT OLD.id OR NEW.project_id IS NOT OLD.project_id OR NEW.block_id IS NOT OLD.block_id
     OR NEW.action IS NOT OLD.action OR NEW.frame_rate IS NOT OLD.frame_rate
     OR NEW.in_frame IS NOT OLD.in_frame OR NEW.out_frame IS NOT OLD.out_frame
     OR NEW.gain_tenths_db IS NOT OLD.gain_tenths_db OR NEW.note IS NOT OLD.note
     OR NEW.acknowledged_risks_json IS NOT OLD.acknowledged_risks_json OR NEW.measure_json IS NOT OLD.measure_json
     OR NEW.actor IS NOT OLD.actor OR NEW.actor_kind IS NOT OLD.actor_kind OR NEW.created_at IS NOT OLD.created_at
     OR NEW.base_edit_id IS NOT OLD.base_edit_id OR NEW.result_id IS NOT OLD.result_id
     OR NEW.result_revision IS NOT OLD.result_revision OR NEW.result_sha256 IS NOT OLD.result_sha256
     OR NEW.clip_duration_us IS NOT OLD.clip_duration_us OR NEW.block_duration_us IS NOT OLD.block_duration_us
     OR NEW.content_sha256 IS NOT OLD.content_sha256 OR NEW.proposal_sha256 IS NOT OLD.proposal_sha256
BEGIN
    SELECT RAISE (ABORT, 'ajuste da montagem: só é possível marcar como superado, uma vez');
END;

ALTER TABLE timeline_block_decisions ADD COLUMN cut_key TEXT;  -- "in-out" em quadros; NULL = sem corte
DROP TRIGGER timeline_block_decisions_only_supersede;
CREATE TRIGGER timeline_block_decisions_only_supersede BEFORE UPDATE ON timeline_block_decisions
WHEN OLD.superseded_at IS NOT NULL
     OR NEW.superseded_at IS NULL
     OR NEW.id IS NOT OLD.id OR NEW.project_id IS NOT OLD.project_id OR NEW.block_id IS NOT OLD.block_id
     OR NEW.kind IS NOT OLD.kind OR NEW.value_us IS NOT OLD.value_us OR NEW.note IS NOT OLD.note
     OR NEW.actor IS NOT OLD.actor OR NEW.actor_kind IS NOT OLD.actor_kind OR NEW.created_at IS NOT OLD.created_at
     OR NEW.result_id IS NOT OLD.result_id OR NEW.result_revision IS NOT OLD.result_revision
     OR NEW.result_sha256 IS NOT OLD.result_sha256 OR NEW.review_state IS NOT OLD.review_state
     OR NEW.block_duration_us IS NOT OLD.block_duration_us OR NEW.clip_duration_us IS NOT OLD.clip_duration_us
     OR NEW.measure_sha256 IS NOT OLD.measure_sha256 OR NEW.content_sha256 IS NOT OLD.content_sha256
     OR NEW.params_json IS NOT OLD.params_json OR NEW.cut_key IS NOT OLD.cut_key
BEGIN
    SELECT RAISE (ABORT, 'decisão da montagem: só é possível marcar como superada, uma vez');
END;
```

**Relação com o `start.ps1`:**
- A aplicação migra ao abrir (`db.migrate`, com backup automático em `data/alterlife/backups`).
- Abrir o principal com o código novo migra o banco real de 34 para 35. Por isso, a integração é coordenada (Tarefa
  11) e o worktree só abre cópias.
- A 0035 não reconstrói tabela nenhuma: só cria e acrescenta coluna. O risco de perder linhas é baixo e, mesmo
  assim, é conferido linha a linha.

### Modelos (`domain/assembly.py`)

```python
FRAME_RATE = 30
MIN_EDIT_FRAMES = 15                 # 0,5 s
GAIN_MIN_TENTHS_DB, GAIN_MAX_TENTHS_DB, GAIN_STEP_TENTHS_DB = -240, 120, 5
HEADROOM_DBFS = -1.0
NEAR_EDGE_US = 200_000
EDIT_LABELS = {"set": "corte/volume escolhido", "restore": "volta ao padrão"}
# IssueKind ganha: "edited", "edit_not_applied"

class ClipEditProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_in_us: int | None = None   # ausente = 0 (ou sem corte, se os dois faltarem)
    source_out_us: int | None = None  # ausente = fim usado hoje
    gain_db: float = 0.0              # múltiplo de 0,5, de −24 a +12

class ClipEditIn(ClipEditProposal):
    action: Literal["set", "restore"] = "set"
    note: str | None = Field(default=None, max_length=500)
    acknowledged_risks: list[str] = Field(default_factory=list, max_length=100)
    expected_timeline_sha256: str = Field(min_length=64, max_length=64)
    base_edit_id: str | None = None   # o ajuste vigente que a pessoa viu (None = nenhum)
    expected_proposal_sha256: str | None = Field(default=None, min_length=64, max_length=64)
    # MF-P1: obrigatório em set (o proposal_sha256 do check da proposta de agora); ignorado em restore

class EditRisk(BaseModel):
    key: str                          # "fala:<line_key>", "som:inicio", "som:fim"
    kind: Literal["speech_planned", "sound_removed"]
    message: str

class IntervalMeasure(BaseModel):
    version: int = 1
    file_sha256: str
    in_us: int
    out_us: int
    peak_dbfs: float | None           # pico de amostra no trecho (volumedetect)
    head_sound_us: int | None         # som (energia) retirado do começo
    tail_sound_us: int | None         # som (energia) retirado do fim
    reason: str | None = None         # por que não mediu

class ClipEditCheck(BaseModel):
    ok: bool
    proposal_sha256: str              # MF-P1: proposta normalizada + insumos vistos + medição (Contrato 3)
    timeline_sha256: str              # a linha do tempo em que a conferência foi feita
    base_edit_id: str | None
    problems: list[str]               # o que impede gravar (limites, ganho)
    in_frame: int | None
    out_frame: int | None
    source_in_us: int
    source_out_us: int
    planned_duration_us: int
    source_duration_us: int
    montage_duration_us: int
    removed_head_us: int
    removed_tail_us: int
    gain_tenths_db: int
    gain_max_by_peak_db: float | None # teto para AUMENTAR, pelo pico de amostra medido (MF-P4); None = não medido
    peak_dbfs: float | None           # pico de amostra (não é true peak)
    source_above_ceiling: bool        # o trecho já passa de −1 dBFS: 0 dB e atenuação aceitos, com aviso
    risks: list[EditRisk]             # exigem confirmação exata + nota, para ESTA proposta
    notices: list[str]                # perto da borda; ação/reação não medidas; fonte acima do teto; nível não medido
    measure: IntervalMeasure | None

class ClipEditView(BaseModel):
    id: str
    block_id: str
    action: Literal["set", "restore"]
    in_frame: int | None
    out_frame: int | None
    source_in_us: int | None
    source_out_us: int | None
    gain_db: float | None
    note: str | None
    acknowledged_risks: list[str]
    actor: str
    actor_kind: str
    created_at: str
    superseded_at: str | None
    applied: bool                     # é o vigente e se aplica agora
    not_applied_reason: str | None
    result_id: str | None
    result_revision: int | None

# TimelineClip ganha (com padrão; o ramo com vídeo não os preenche):
#   planned_start_us: int | None = None; planned_duration_us: int | None = None
#   montage_duration_us: int | None = None; gain_db: float = 0.0; gain_applied: bool = False
#   edit: ClipEditView | None = None; edits: list[ClipEditView] = []; edit_limits: dict[str, Any] = {}
# TimelineView ganha: planned_duration_us: int | None = None
# JunctionView ganha: reason: Literal["ordem", "corte"] = "ordem"
# DecisionInputs ganha: cut_key: str | None = None   (REASONS: "o corte de montagem da cena mudou")
```

### Rotas REST (`api/app.py`, tag `montagem`)

- `POST /api/projects/{project_id}/timeline/blocks/{block_id}/edit/check` → `ClipEditCheck` (`check_timeline_clip_edit`;
  não grava).
- `POST /api/projects/{project_id}/timeline/blocks/{block_id}/edit` → `TimelineView` (`edit_timeline_clip`; `actor`
  e `settings.reviewer_kind`).
- Erros: 409 `RevisionConflict`. 422 com os códigos `not_authored`, `block_removed`, `edit_not_applicable`,
  `edit_invalid`, `gain_clips`, `gain_unmeasured`, `gain_not_applicable`, `risks_not_confirmed` (com `risks`),
  `proposal_mismatch` (com `proposal_sha256` e `risks` atuais), `input_changed`, `ffmpeg_missing` e `no_change`.
  Os únicos possíveis em `restore` são `RevisionConflict`, `not_authored`, `block_removed`, `NotFound` e `no_change`.
- `AssemblyOutputView` ganha `file_state: Literal["ok", "ausente", "alterado", "ilegivel"] | None` (só nas saídas com
  arquivo e snapshot; `ok`, `alterado` e `ilegivel` só nas compatíveis, que são as relidas); `current` passa a incluir
  essa conferência (R-MF-10).
- `GET`/`HEAD /api/assembly-outputs/{id}/file`: em saída com snapshot, relê e confere os bytes antes de servir. Erros
  `file_changed` e `file_unreadable` (409), além do `file_missing` de hoje (MF-P3-C).

### MCP

`check_clip_edit(project_id, block_id, source_in_us?, source_out_us?, gain_db?)`:
- só leitura, `READ_ONLY`; chama o mesmo `check` do serviço;
- a descrição e as `INSTRUCTIONS` dizem: “confere sem gravar; gravar fica na interface ou na instância de agente”;
- o texto `limits` de `get_assembly` ganha a frase sobre corte e ganho.

## Arquivos

| Caminho | Ação | Responsabilidade |
|---|---|---|
| `backend/src/alterlife/storage/migrations/0035_montagem_fina.sql` | criar | Migração acima |
| `backend/src/alterlife/domain/assembly.py` | modificar | Constantes e modelos do corte; campos novos com padrão |
| `backend/src/alterlife/timeline/edits.py` | criar | Puro: quadros, limites, `load_edits`, `view`/validade, riscos, `record_edit`, falas montadas |
| `backend/src/alterlife/timeline/edit_measure.py` | criar | FFmpeg: `measure_interval` (pico por `volumedetect`; som retirado pelo `envelope`) |
| `backend/src/alterlife/timeline/edit_service.py` | criar | `check_clip_edit` e `edit_clip` (confere, mede, transação, histórico) |
| `backend/src/alterlife/timeline/authored.py` | modificar | Posições montadas, ramo com corte, ganho, `cut_key`, emendas por corte, hash condicional |
| `backend/src/alterlife/timeline/decisions.py` | modificar | `cut_key` em `_inputs`, `REASONS` e `record_decision` |
| `backend/src/alterlife/timeline/service.py` | modificar | `decide_block`: aplicabilidade com corte; `speech_items` aceita falas montadas; `output_view` com arquivo íntegro (R-MF-10); `final` = marcação compatível (R-MF-9) |
| `backend/src/alterlife/timeline/outputs.py` | modificar | `export_eligibility` escolhe a marcação compatível mais recente (R-MF-9) |
| `backend/src/alterlife/timeline/file_integrity.py` | criar | `file_state(path, size, sha256)`: releitura integral dos bytes, sem cache; `ausente`/`alterado`/`ilegivel` |
| `backend/src/alterlife/timeline/outputs.py` (`output_file`) e `api/app.py` (rota do arquivo) | modificar | Entrega só depois de conferir os bytes (MF-P3-C) |
| `backend/src/alterlife/timeline/snapshot.py` | modificar | Bloco `edit` condicional |
| `backend/src/alterlife/exports/ffmpeg.py` | modificar | Cadeias de vídeo e áudio com corte e `volume` |
| `backend/src/alterlife/exports/capcut.py`, `timeline/outputs.py` | modificar | Colunas, LEIA-ME, manifesto, `check_package`, SRT montado |
| `backend/src/alterlife/api/app.py` | modificar | Duas rotas |
| `backend/src/alterlife/mcp/server.py` | modificar | `check_clip_edit`; textos |
| `backend/tests/test_migracao_0035.py`, `test_corte_fino.py`, `test_corte_fino_render.py` | criar | Testes nomeados abaixo |
| `backend/tests/montagem_autoral_apoio.py` | modificar | `ajustar(...)`, `conferir_ajuste(...)`, clipe com marcador |
| `backend/tests/dados/montagem_autoral_ouro.json` | criar | Ouro da obra autoral sem ajuste (hash, snapshot, argumentos) com o código da `main` |
| `backend/tests/test_mcp_montagem.py`, `test_mcp.py` | modificar | Ferramenta nova; lista de ferramentas |
| `frontend/src/api/types.ts`, `frontend/src/api/client.ts` | modificar | Tipos e `checkClipEdit` / `editTimelineClip` |
| `frontend/src/lib/frames.ts` | criar | `frameOf`, `usOf` e formatação “4,30 s · q. 129”, iguais ao backend |
| `frontend/src/pages/production/ClipEditPanel.tsx` | criar | Painel do corte e do volume |
| `frontend/src/pages/production/AssemblySection.tsx` | modificar | Botão e linha expandida; três durações |
| `frontend/tests/montagem-fina.test.tsx` | criar | Testes da interface |
| `docs/metodo-execucao-e-skills/projetos/montagem-fina-autoral.md` | modificar | Etapas reais da execução |
| `pesquisa/montagem-fina-<data>/` (fora do repositório) | criar | Cópia, clipes sintéticos, ensaio, capturas, relatório |

## Tarefas

### Tarefa 0: base e ouro

- [ ] Conferir que não há outra entrega aceita esperando integração e que a `main` é a revisada. Criar o worktree
  `worktrees/montagem-fina` e o ramo `claude/montagem-fina` com `superpowers:using-git-worktrees`. Não abrir o
  servidor do worktree contra `data/alterlife`.
- [ ] Linha de base numa árvore congelada (`git archive` da HEAD e `tar -xf`): contagens do backend e do frontend
  gravadas em `pesquisa/montagem-fina-<data>/linha-de-base-*.txt`.
- [ ] Cópia nova pela API de backup (só leitura do real) e servidor da 8797 com o código da **`main`**:
  - gravar o `GET /timeline` do piloto e de cada projeto com vídeo (hash, snapshot, conflitos, saídas e `current`);
  - gravar os argumentos da prévia (`montage_args`) do piloto, nos perfis `preview` e `final`;
  - gravar, para cada saída com snapshot de todos os projetos, se o arquivo existe e se tamanho e SHA-256 (dos bytes
    lidos) batem. Com R-MF-10, uma saída cujo arquivo já esteja ausente ou alterado hoje mudaria de rótulo, ou deixaria
    de ser entregue: o caso é relatado antes de implementar, nunca descoberto depois.
- [ ] `tests/dados/montagem_autoral_ouro.json`, gerado com o código da `main`: obra autoral sintética de três cenas
  (certa, curta com congelar, longa) → `timeline_sha256`, snapshot e argumentos. **Commit** só do ouro.

### Tarefa 1: migração 0035

**Testes (antes):**
- `test_0035_preserva_todas_as_linhas_e_ids`: banco v34 com decisões e saídas; impressão linha a linha igual, só
  `cut_key` nulo; `foreign_key_check` vazio.
- `test_0035_ajustes_nunca_apagam_e_so_superam_uma_vez`.
- `test_0035_checks_do_ajuste` (parametrizado): 14 quadros, `in` negativo, só um dos quadros, ganho 7 (não múltiplo
  de 5), −245, 125, risco sem nota, `restore` com quadros ou com `proposal_sha256`, `set` sem impressão ou sem
  `proposal_sha256` → recusados; casos válidos aceitos.
- `test_0035_gatilho_das_decisoes_protege_cut_key`.

**Commit.**

### Tarefa 2: quadros, limites e riscos (puro)

**Arquivos:** `domain/assembly.py`, `timeline/edits.py`.

**Testes (antes), em `test_corte_fino.py`:**
- `test_quadros_arredondam_para_o_mais_proximo_a_30_fps`: 0 → 0; 16 666 → 0; 16 667 → 1; 400 000 → 12;
  4 700 000 → 141; `us_of(141)` = 4 700 000; `max_frame(6_016_000)` = 180.
- `test_limites_valem_para_o_recebido_e_para_o_arredondado`: −1 µs; `out` = duração + 1; trecho de 14 quadros;
  invertido; vazio.
- `test_um_lado_so_assume_o_padrao_do_outro`.
- `test_riscos_de_fala_planejada_pela_borda` e `test_fala_perto_da_borda_so_avisa`.
- `test_risco_de_som_retirado_so_com_medicao_som_ate`.
- `test_teto_de_ganho_pelo_pico_medido` (pico −8,3 dBFS → +7,0 dB; −0,5 → recusa positivo e aceita 0 e negativo;
  sem medição → recusa positivo e aceita 0 e negativo, sem afirmar nível).
- `test_impressao_da_proposta_muda_com_cada_valor_e_insumo` (parametrizado: entrada, saída, ganho, bloco, resultado,
  revisão, hash do arquivo, conteúdo, linha do tempo, ajuste-base e medição). Mover a saída dentro da mesma fala
  mantém a chave `fala:<line_key>` e muda a impressão.
- `test_falas_montadas_deslocam_e_saem_quando_fora_do_trecho`.

**Commit.**

### Tarefa 3: medição do trecho

**Arquivo:** `timeline/edit_measure.py` — `measure_interval(settings, path, in_us, out_us, threshold_db) ->
IntervalMeasure`. Faz um `extract_wav` e um `envelope` do clipe para o som retirado (trechos ≥ 100 ms acima do
limiar). O pico vem de `atrim` + `volumedetect`, com saída lida do stderr e tempo-limite de 60 s.

**Testes (antes):**
- `test_mede_pico_de_tom_sintetico_a_menos_20_dbfs` (± 0,5).
- `test_mede_som_retirado_no_comeco_e_no_fim` (tons em 0–0,5 s e 5,5–6 s).
- `test_sem_trilha_ou_sem_ffmpeg_diz_o_motivo`.

**Commit.**

### Tarefa 4: linha do tempo autoral com corte e ganho

**Arquivos:** `timeline/authored.py`, `decisions.py`, `service.py`, `snapshot.py`.

Mudanças no laço de `build_authored_timeline`:
- carregar os ajustes por bloco (`edits.load_edits`);
- calcular os insumos de agora (os mesmos de `DecisionInputs` mais o `cut_key`) e o ajuste aplicado;
- `cursor` montado: `timeline_start_us = cursor`; `cursor += montada`;
- cena com corte aplicado:
  - `source_in_us` e `source_out_us` = `us_of` dos quadros; `fill_us = 0`; `trimmed_us = clipe − out`;
  - nada de `short`, `filled`, `speech_uncovered`, `speech_cut`, `sound_declared` nem `trimmed`; no lugar, `edited`;
- ganho aplicado = `policy == "preserve" and has_audio and gain != 0`;
- `edit_not_applied` para um vigente não aplicado;
- `_junctions` ganha as passagens alteradas pelo corte;
- `extra` e snapshot ganham o ajuste só quando aplicado;
- falas montadas alimentam `speech_items`;
- `decide_block`: aplicabilidade com corte (Contrato 3) e `cut_key` gravado.

**Testes (antes):**
- `test_sem_ajuste_hash_snapshot_e_conflitos_iguais_ao_ouro`.
- `test_corte_0_4_a_4_7_num_clipe_de_6_s_monta_4_3_s_e_desloca_as_seguintes`.
- `test_tres_duracoes_aparecem_por_cena`.
- `test_restaurar_o_padrao_volta_ao_hash_e_snapshot_de_antes` (sem outra mudança no meio).
- `test_restaurar_depois_de_outra_mudanca_volta_ao_padrao_de_agora` (controle: outra fonte mudou; o snapshot não é o
  de antes).
- `test_ajuste_so_de_ganho_mantem_preenchimento_e_decisoes`.
- `test_corte_suspende_o_preenchimento_e_restaurar_o_devolve` (decisão antiga de congelar).
- `test_com_corte_nao_e_fala_e_preencher_nao_se_aplicam`.
- `test_conferido_a_fala_cabe_precisa_ser_renovado_a_cada_corte`.
- `test_trocar_resultado_nao_aplica_o_corte_antigo_e_avisa`.
- `test_aprovar_de_novo_o_mesmo_resultado_nao_reaplica`.
- `test_mudar_cena_ou_fala_no_roteiro_deixa_o_corte_nao_aplicado`.
- `test_reordenar_preserva_o_corte_e_recalcula_posicoes_e_emendas`.
- `test_retirar_e_reinserir_a_cena_nao_traz_o_corte`.
- `test_emenda_alterada_pelo_corte_entra_na_confirmacao_do_final`.
- `test_ganho_sem_efeito_com_audio_mudo`.
- `test_snapshot_muda_com_cada_campo_do_ajuste` (parametrizado: entrada, saída, ganho, aplicado, riscos).
- `test_projeto_com_video_nao_tem_ajuste_e_continua_igual`.

**Commit.**

### Tarefa 5: conferir e gravar (serviço e REST)

**Arquivos:** `timeline/edit_service.py`, `api/app.py`.

`check_clip_edit`:
1. Lê a linha do tempo.
2. Exige obra autoral e vídeo utilizável.
3. Confere o hash do arquivo.
4. Mede o trecho.
5. Calcula limites, teto de ganho, riscos e avisos.
6. Devolve `proposal_sha256` (Contrato 3). Não grava nada.

`edit_clip` tem dois caminhos (MF-P2):
- **`set`:**
  1. Confere a autoria.
  2. Lê a linha do tempo.
  3. Exige obra autoral, bloco não retirado e vídeo utilizável.
  4. Confere o hash do arquivo no disco igual ao aprovado.
  5. Mede o trecho.
  6. Na transação:
     - refaz a linha do tempo;
     - confere `expected_timeline_sha256`, `base_edit_id` e o resultado medido;
     - recalcula a impressão e exige `expected_proposal_sha256` igual (`proposal_mismatch`);
     - recalcula os riscos e exige a confirmação exata;
     - supera o vigente e grava `set` com `proposal_sha256`;
     - registra `timeline_clip_edited` no histórico, com os insumos.
- **`restore`** (também “sem corte e 0 dB”):
  1. Confere a autoria.
  2. Exige obra autoral e bloco do projeto não retirado.
  3. Na transação:
     - refaz a linha do tempo;
     - confere `expected_timeline_sha256` e `base_edit_id`;
     - exige um vigente `set` (senão `no_change`);
     - supera-o e grava `restore` com os campos do resultado nulos;
     - registra `timeline_clip_restored`.

  Não lê o arquivo, não chama o FFmpeg e não exige resultado utilizável.

**Testes (antes):**
- `test_check_nao_grava_nada` (contagem de linhas e histórico iguais).
- `test_intervalo_vazio_invertido_ou_fora_do_arquivo_e_recusado` (parametrizado, `edit_invalid`).
- `test_imagem_ou_cena_sem_video_nao_tem_corte`.
- `test_clipe_sem_audio_aceita_corte_e_recusa_ganho`.
- `test_ganho_acima_do_teto_pelo_pico_e_recusado_com_o_teto`.
- `test_ganho_positivo_sem_medicao_e_recusado`.
- `test_fonte_acima_do_teto_aceita_corte_com_0_db_e_avisa` (MF-P4).
- `test_fonte_acima_do_teto_aceita_atenuacao_e_avisa` (MF-P4).
- `test_fonte_acima_do_teto_recusa_ganho_positivo` (MF-P4).
- `test_sem_medicao_aceita_0_db_e_atenuacao_sem_afirmar_nivel` (MF-P4).
- `test_confirmacao_de_outra_proposta_e_recusada_mesmo_com_a_mesma_chave_de_fala` (MF-P1): conferir A, confirmar
  `fala:L`, gravar B (saída movida dentro da mesma fala) com a impressão de A → `proposal_mismatch`, nada gravado.
- `test_proposta_conferida_antes_de_trocar_o_resultado_e_recusada` (MF-P1): `check`, troca do resultado aprovado,
  `set` com a impressão antiga → recusado.
- `test_proposta_conferida_antes_de_outro_ajuste_gravado_e_recusada` (MF-P1): o ajuste-base mudou entre o `check` e o
  `set`.
- `test_controle_sem_mudancas_mantem_a_confirmacao_e_grava` (MF-P1).
- `test_restaurar_ajuste_nao_aplicado_com_resultado_indisponivel` (MF-P2: aprovação retirada).
- `test_restaurar_com_arquivo_ausente` (MF-P2).
- `test_restaurar_sem_ffmpeg` (MF-P2: `find_ffmpeg` devolve `None`; nenhuma chamada a processo).
- `test_restaurar_com_ajuste_base_antigo_e_recusado` (MF-P2: 409, nada gravado).
- `test_restaurar_sem_ajuste_vigente_e_no_change`.
- `test_restaurar_cena_retirada_e_recusado` (`block_removed`).
- `test_restaurar_nao_altera_resultado_aprovacao_arquivo_nem_decisoes` (MF-P2: linhas e hash do arquivo iguais).
- `test_fala_planejada_cortada_exige_confirmacao_exata_e_nota`.
- `test_som_medido_no_trecho_retirado_exige_confirmacao`.
- `test_acao_e_reacao_sempre_avisadas_sem_bloquear`.
- `test_linha_do_tempo_velha_ou_base_diferente_e_recusada` (409, nada gravado).
- `test_arquivo_trocado_no_disco_recusa_o_ajuste` (`input_changed`; hash e aprovação do resultado intactos).
- `test_sem_corte_e_zero_db_equivale_ao_padrao`.
- `test_autoria_e_tipo_do_agente_gravados` (cliente com `reviewer_kind = agent`).
- `test_projeto_com_video_recusa_ajuste` (`not_authored`).

**Commit.**

### Tarefa 6: render com corte e ganho; validade das saídas

**Arquivos:** `exports/ffmpeg.py`; `timeline/file_integrity.py`, `service.py` (`output_view`, `final`) e
`outputs.py` (`export_eligibility`), para MF-P3.

**Testes (antes), em `test_corte_fino_render.py`:**
- `test_argumentos_sem_ajuste_iguais_aos_ouros` (`previa_argumentos_ouro.json` e `montagem_autoral_ouro.json`).
- `test_previa_com_corte_alinha_video_e_audio`. O clipe sintético de 6 s tem um quadro branco e um bipe de 1 kHz
  juntos em 1,0 s, 2,5 s e 4,0 s. Com o corte de 0,4 a 4,7 s, a saída tem 4,3 s ± 1 quadro, e os quadros brancos e os
  bipes aparecem em 0,6, 2,1 e 3,6 s, com diferença de até 1 quadro entre vídeo e áudio. Medição com `blackframe` (ou
  sinal invertido) e `silencedetect`.
- `test_ganho_mais_6_db_medido_em_fonte_sintetica`: tom de −20 dBFS, sem saturação prévia, sai a −14 dBFS ± 0,5 (RMS
  por `astats`) no trecho da cena. Ganho de 0 dB sai igual à fonte.
- `test_mp4_final_com_corte_tem_a_duracao_montada_e_passa_na_conferencia`.
- `test_corte_antes_do_prepare_do_final_da_stale_snapshot_sem_arquivo`.
- `test_corte_durante_a_previa_vai_para_o_historico_com_os_insumos_usados`.
- `test_corte_durante_o_mp4_final_nao_vira_atual_e_o_anterior_continua_baixavel`.
- `test_ciclo_a_b_a_reativa_as_saidas_da_montagem_a` (MF-P3). Estado explícito das saídas em cada passo:
  - A: prévia, marcação e MP4 de A atuais;
  - B (corte): as de A desatualizadas; prévia e marcação de B atuais;
  - restaurar A: as de A atuais de novo, com `TimelineView.final` = marcação de A; as de B desatualizadas;
  - `export_eligibility` libera pela marcação de A (R-MF-9), e o `prepare` confere de novo.
- `test_restaurar_nao_reativa_saida_com_arquivo_ausente_ou_alterado` (MF-P3, R-MF-10: apagar o MP4 de A, ou mudar um
  byte sem mudar o tamanho, com a data nova, antes de restaurar). Controle com data diferente.
- `test_ciclo_a_b_a_nao_reativa_saida_trocada_com_mesmo_tamanho_e_data` (MF-P3-C):
  1. em A, construir a linha do tempo (as saídas de A são relidas e ficam atuais);
  2. em B, sobrescrever o MP4 de A com bytes diferentes do mesmo tamanho e devolver o `mtime_ns` anterior
     (`os.utime(..., ns=...)`), conferindo que tamanho e data são os de antes;
  3. restaurar A: o MP4 de A não é atual (`file_state = "alterado"`), e a prévia e a marcação intactas de A voltam a
     valer;
  4. devolver os bytes originais: o MP4 volta a ser atual (controle intacto).
- `test_entrega_recusa_bytes_trocados_com_mesmo_tamanho_e_data` (MF-P3-C): depois de uma entrega bem-sucedida, o
  arquivo é trocado como acima. `GET` com e sem `download`, com `Range` e `HEAD` → 409 `file_changed`, nenhum byte
  servido. Controles: intacto → 200; ausente → `file_missing`; alterado com data diferente → `file_changed`.
- `test_erro_de_leitura_nao_libera_a_saida` (MF-P3-C: a leitura do arquivo falha com `OSError`) → não atual
  (`ilegivel`) e entrega recusada com `file_unreadable`.
- `test_so_saidas_compativeis_sao_relidas` (MF-P3-C: com um contador de leituras, as saídas históricas incompatíveis
  não são lidas; as compatíveis são lidas a cada construção).
- `test_saida_sem_snapshot_e_entregue_como_hoje` (D-F2-4 inalterada).
- `test_f2_i1_dos_insumos_continua_igual` (controle: os testes atuais de `input_changed` antes do `prepare` e durante
  o render passam sem mudança).
- `test_restaurar_nao_reativa_quando_outra_fonte_mudou` (MF-P3: retirar a aprovação de uma fala durante B).
- `test_saida_mudou_durante_a_montagem_nunca_volta_a_ser_atual` (MF-P3, item 3).
- `test_elegibilidade_sem_marcacao_compativel_responde_como_hoje` (R-MF-9: mesmos códigos e mensagens de hoje).
- `test_projetos_com_video_mesmas_saidas_atuais_sem_o_ciclo` (R-MF-9 e R-MF-10 não mudam nada fora do ciclo).

**Commit.**

### Tarefa 7: pacote CapCut e falas

**Testes (antes):**
- `test_capcut_sem_ajuste_igual_ao_de_hoje` (CSV, LEIA-ME e manifesto, salvo a data).
- `test_capcut_com_ajuste_leva_entrada_saida_e_ganho_e_srt_montado`.
- `test_conferir_pacote_acusa_entrada_ou_ganho_diferentes`.

**Commit.**

### Tarefa 8: MCP

**Testes (antes):**
- `test_check_clip_edit_so_le_e_nao_grava`.
- `test_get_assembly_mostra_ajustes_validade_e_autoria`.
- `test_mcp_continua_sem_ferramenta_de_gravar_na_montagem`.
- Atualizar a lista de ferramentas em `test_mcp.py`.

**Commit.**

### Tarefa 9: interface

**Arquivos:** `ClipEditPanel.tsx`, `AssemblySection.tsx`, `frames.ts`, `types.ts`, `client.ts`.

**Testes (antes), em `frontend/tests/montagem-fina.test.tsx`:**
- `mostra planejada, clipe e montada em cada cena autoral`.
- `marcar entrada e saída arredonda ao quadro e mostra o trecho`.
- `riscos exigem confirmação e nota antes de salvar`.
- `ganho acima do teto pelo pico medido desabilita salvar e explica o limite da medição` (MF-P4).
- `fonte acima do teto mostra aviso e aceita 0 dB e atenuação` (MF-P4).
- `resposta da conferência A chegando depois da proposta B é descartada` (MF-P1: duas respostas simuladas fora de
  ordem; só a de B é usada).
- `mudar o corte depois de confirmar limpa as confirmações e mantém a nota como rascunho` (MF-P1, inclusive quando a
  chave da fala é a mesma).
- `linha do tempo nova com outro resultado ou ajuste-base com o painel aberto invalida a conferência` (MF-P1).
- `sem mudanças a confirmação continua e salvar envia o proposal_sha256 da conferência` (MF-P1, controle).
- `voltar ao padrão funciona com o vídeo indisponível` (MF-P2: botão habilitado com o clipe `unusable` ou `missing`).
- `marcação anterior que voltou a valer aparece com a data` (MF-P3).
- `saída com arquivo alterado ou ilegível aparece com o motivo e sem oferecer o arquivo como atual` (MF-P3-C).
- `voltar ao padrão envia restore com o ajuste visto`.
- `ajuste não aplicado aparece com o motivo e usar estes valores carrega o painel`.
- `conflito 409 recarrega sem gravar e avisa`.
- `projeto com vídeo não mostra o painel`.
- `agente aparece como autor no histórico`.

**Commit.**

### Tarefa 10: ensaio em cópia e relatório

- [ ] **Cópia nova** pela API de backup (só leitura do real). Servidor da 8797 com o código do worktree e revisor
  agente “Claude Code — agente (ensaio técnico)”. A 0035 migra só a cópia, com backup.
- [ ] **Obra autoral de ensaio** criada como na Esteira. Clipes sintéticos do FFmpeg importados pelo retorno externo
  e aprovados como “agente, ensaio técnico”:
  - um de 6 s com marcadores (quadro branco + bipe);
  - um com tom de −20 dBFS;
  - um sem trilha;
  - um curto com decisão de congelar;
  - um com som contínuo;
  - um com tom além do fim.
- [ ] **Roteiro do ensaio** (interface pelo Playwright e agente pelo REST da 8799 da cópia; MCP apontado para a cópia):
  1. Montagem sem ajuste: hash e snapshot iguais aos gravados antes da migração.
  2. Corte de 0,4 a 4,7 s com prévia da cena e das vizinhas; medir o alinhamento na saída.
  3. +6 dB e medição; ganho acima do teto recusado; clipe com pico acima de −1 dBFS: corte com 0 dB e atenuação
     aceitos, com aviso; restaurar o padrão.
  4. Intervalo vazio, invertido e fora do arquivo; bordas de arredondamento; fonte sem áudio.
  5. Clipe curto com a decisão antiga de congelar: suspensa com o corte, de volta ao restaurar.
  6. Fala e ação perto do corte: risco, confirmação e nota.
  7. Encurtar e depois reordenar: emendas na confirmação do final.
  8. Trocar o resultado; alterar o ajuste durante a prévia e durante o MP4 final: as saídas feitas durante a mudança
     ficam históricas, baixáveis e nunca atuais.
  8a. **Proposta conferida** (MF-P1): conferir A com risco de fala, confirmar, mover a saída dentro da mesma fala
     (B): as confirmações somem e o salvar volta a pedir conferência. Pelo REST do agente, gravar B com a impressão
     de A → `proposal_mismatch`.
  8b. **Restaurar sem vídeo** (MF-P2): numa cena com ajuste, retirar a aprovação do resultado e renomear o arquivo,
     e depois, em outra cena, subir o servidor sem FFmpeg (`ALTERLIFE_FFMPEG` inválido). “Voltar ao padrão” funciona
     nos dois casos, com autoria e sem mexer no resultado.
  8c. **A → B → A** (MF-P3): A com prévia, marcação e MP4; corte B com prévia e marcação; restaurar A. Registrar o
     estado de cada saída em cada passo. Exportar pela marcação de A, que voltou a valer. Controles:
     - repetir com o MP4 de A apagado: ele não volta a valer, e a marcação e a prévia intactas de A, sim;
     - repetir com uma fala desaprovada durante B: nada de A volta a valer.
  8d. **Mesmo tamanho e mesma data** (MF-P3-C):
     1. em A, abrir a Montagem para que as saídas de A sejam lidas e fiquem atuais, e baixar o MP4 uma vez;
     2. em B, trocar o MP4 de A por outro arquivo do mesmo tamanho e devolver o `mtime_ns` anterior; registrar
        tamanho, data e SHA de antes e de depois;
     3. restaurar A: o MP4 de A aparece com “arquivo alterado” e não atual;
     4. baixar e tocar pela interface, e pedir pelo REST com `Range`: tudo recusado com `file_changed`, sem bytes;
     5. devolver o original: ele volta a valer e é entregue;
     6. controles registrados: intacto, ausente e alterado com data diferente.
  9. Marcar como final e exportar o MP4; `ffprobe` com a duração montada.
  10. Pacote CapCut: conferir de volta.
- [ ] **Telas:** claro e escuro, 1440 e 390, capturas em `pesquisa/…/capturas/`.
- [ ] **Preservação na cópia:**
  - impressão linha a linha de todas as tabelas: só linhas novas no projeto de ensaio; `cut_key` nulo nas antigas;
    `timeline_clip_edits` vazio fora do ensaio;
  - piloto com `6b50c577…`, `7efeb751…`, marcação e MP4 atuais e o arquivo `fc6ef3fa…` intacto;
  - projetos com vídeo iguais ao ouro;
  - banco real igual ao início.
- [ ] **Relatório** em `pesquisa/montagem-fina-<data>/RELATORIO.md`: critérios, testes realmente rodados, tabela de
  canais e limites (sintético valida mecanismo, não arte nem lip sync). Atualizar o registro do método e o STATUS.
  **Parar para a avaliação do Codex e de Coletex.**

**Aceite:**
1. Corte e ganho por cena autoral escolhidos pela interface e pelo agente, com autoria, histórico e restauração.
2. Prévia, marcação, MP4 final e pacote usam o mesmo intervalo, ganho, ordem e duração; o vídeo e o áudio ficam
   alinhados a ±1 quadro no ensaio; +6 dB medido a ±0,5 dB.
3. Nenhum corte automático. Risco de fala ou som retirado só se grava confirmado com nota, **para a proposta exata
   conferida** (MF-P1). Aumento de ganho acima do teto pelo pico medido é recusado; 0 dB e atenuação são aceitos, com
   aviso quando a fonte já passa do teto. Nada promete *true peak* nem ausência de saturação depois do AAC (MF-P4).
4. Ajuste velho nunca se aplica a outro arquivo, revisão ou conteúdo. Uma saída só é atual quando o snapshot de agora
   é o dela e o arquivo, se houver, está íntegro. Saída de outra montagem nunca vira atual; restaurar exatamente uma
   montagem anterior reativa as saídas dela que passam nas verificações (MF-P3). O histórico continua baixável; o MP4
   aceito não é substituído.
4a. Voltar ao padrão funciona sem vídeo utilizável, sem arquivo e sem FFmpeg, com autoria e concorrência (MF-P2).
5. Sem ajuste, tudo fica idêntico: obra autoral (piloto), projetos com vídeo, argumentos e regra de “atual”.
6. O MCP só lê. Gravar é pela interface ou pela instância de agente, com o tipo de autor registrado.
7. Suítes verdes; ensaio e preservação registrados.

### Tarefa 11: integração e aplicação (só depois do aceite)

Procedimento coordenado, igual ao da Fase 2:
1. Parar a 8742 e a 8799.
2. Registrar o estado de antes pela `main` antiga: impressão das tabelas, contagens e o `GET /timeline` do piloto e
   dos projetos com vídeo. Fazer o backup.
3. Etiquetas `antes-montagem-fina` e `archive/montagem-fina-aceita`; avanço direto da `main`; suítes na `main`.
4. `start.ps1` migra de 34 para 35 com o backup automático.
5. Conferência estrita:
   - linhas antigas idênticas; `cut_key` nulo; `timeline_clip_edits` vazio;
   - nenhuma decisão, ajuste ou saída nova sem pedido;
   - piloto com `6b50c577…`/`7efeb751…`, `ee641eec` e `e0b2e05d` atuais e o MP4 `fc6ef3fa…` intacto;
   - projetos com vídeo iguais;
   - campos voláteis excluídos da comparação, como na conferência da F2-09.
6. Reabrir a 8742 com a `main` e a 8799. Encerrar o ramo e o worktree, conferindo o lock do worktree.

**Recuperação:** se qualquer conferência falhar, parar a 8742 e restaurar o backup automático da 0035 (ou o manual
do passo 2). Voltar a `main` para a etiqueta `antes-montagem-fina`. Conferir de novo o piloto e relatar antes de
tentar outra vez. A 0035 só cria tabela e coluna; o código antigo não lê `cut_key`. Mesmo assim, a volta é sempre
pelo backup, nunca editando o banco à mão.

## Depois do aceite: conferência de uma montagem alternativa do piloto (proposta, outra autorização)

Fora desta entrega. Proposta para quando a montagem fina estiver no principal:
1. Cópia nova; nada no principal.
2. Medir a sonoridade integrada (EBU R128) de cada clipe do piloto, só leitura.
3. O agente grava na cópia ajustes **candidatos**, rotulados “proposta do agente para conferência”. Regra explícita:
   só o fim, só onde a sobra depois do som medido passa de 0,8 s, saída = fim do som + 0,5 s arredondado ao quadro,
   nunca cortando som. Pela medição atual, isso daria C02 → ~5,27 s, C03 → ~2,77 s, C06 → ~5,47 s e C10 → ~4,97 s
   (fim do som + 0,5 s, arredondado ao quadro), e 62,0 s viraria cerca de 58,5 s. Ganho da C04 em direção à mediana
   dos outros, limitado pelo teto pelo pico medido.
4. MP4 alternativo na cópia, ao lado do aceito. Tabela por cena: planejada, montada, retirado e som medido, com o
   aviso de que fim do som ≠ fim da fala ou da ação (C11, C01).
5. Coletex assiste e escolhe. Os pontos de corte são dele; os candidatos são só material de conferência, não escolhas
   já feitas. Gravar no piloto real é um passo próprio, com a autoria de quem escolheu.

## Riscos e respostas

| Risco | Resposta |
|---|---|
| Campo condicional esquecido deixa uma saída “atual” errada (R-MF-6) | Teste parametrizado por campo do ajuste; ouro sem ajuste; conferência do piloto na cópia |
| Deriva entre imagem e som ao somar durações fracionárias | Grade de 30 fps no banco; vídeo em CFR antes do corte; teste com marcadores |
| `start_time` diferente de zero no clipe ou no áudio | Corte por tempo nos dois; teste com fonte sintética; ensaio confere marcadores |
| Interface mostra um trecho, e o servidor monta outro | O painel só exibe os quadros devolvidos pelo `check`; “Prévia desta cena” é a referência |
| Pessoa ou agente corta fala sem perceber | Riscos de fala planejada e som retirado com confirmação exata e nota; aviso de ação sempre; nada automático |
| Ajuste some sem aviso depois de trocar o vídeo | `edit_not_applied` visível na linha, no `get_assembly` e no histórico; “Usar estes valores” |
| Aumento de ganho satura (inclusive entre amostras ou depois do AAC) | Teto de −1 dBFS pelo pico de **amostra** medido, só para aumento. **Limite declarado:** não mede *true peak* nem garante ausência de saturação depois do AAC; a interface diz “limite pelo pico medido”. Sem limitador nem normalização nesta entrega |
| Fonte já acima do teto bloqueia um corte que não aumenta o volume | 0 dB e atenuação sempre aceitos, com aviso (MF-P4) |
| Confirmação de um corte vale para outro (resposta atrasada; mesma chave de fala) | `proposal_sha256` exigido na escrita; resposta antiga descartada no painel; confirmações limpas a cada mudança (MF-P1) |
| “Voltar ao padrão” indisponível justo quando o vídeo some | Caminho `restore` sem arquivo, FFmpeg nem medição (MF-P2) |
| Restaurar reativa uma saída cujo arquivo sumiu ou mudou | Ser atual exige arquivo íntegro (R-MF-10); controles no ensaio A → B → A (MF-P3) |
| Arquivo trocado com o mesmo tamanho e a mesma data passa por íntegro | Sem cache por metadados: os bytes são relidos ao selecionar como atual e ao entregar; erro de leitura não libera (MF-P3-C); ensaio 8d |
| Releitura deixa a Montagem lenta | Só as saídas compatíveis são relidas; o tempo é medido no ensaio. Se pesar, isso vira achado a apresentar, sem afrouxar a regra |
| Exportação pela marcação compatível muda o comportamento de hoje | Só muda no ciclo A → B → A; fora dele, códigos e mensagens iguais; teste de controle nos projetos com vídeo (R-MF-9) |
| A 0035 abre o banco real pelo worktree | Servidor do ensaio só com `ALTERLIFE_DATA_DIR` da cópia; nunca `start.ps1` no worktree |
| O pacote CapCut diverge da prévia | Colunas e conferência de entrada e ganho; SRT montado; arquivo inteiro com hash do aprovado |
| A medição sintética é tomada por qualidade | Relatório e STATUS dizem: mecanismo, não arte nem lip sync |
| Candidatos do agente no piloto parecem escolha de Coletex | Rótulo “proposta do agente”, só na cópia, com outra autorização |

## Autoavaliação contra o encaminhamento

| Ponto | Onde |
|---|---|
| 1. Edição separada da história; três durações; emendas pela montagem; aprovações intactas | Contrato 1; Restrições; Tarefa 4 |
| 2. Persistência, revisões, hash, autoria, histórico, restauração; trocar, remover, reinserir, reordenar, editar; ajuste velho; conferir antes de gravar | Contrato 3; migração; Tarefas 1, 4 e 5 |
| 3. Corte conjunto; unidade; quadro; limites; curto, congelar e preto; pausa editorial | Contrato 2; Contrato 6 (FFmpeg); Tarefas 2 e 6 |
| 4. Fala e ação; energia ≠ fala; sem corte automático; o que continua e o que se renova | Contrato 4; Contrato 3 (decisões); Tarefas 2, 4 e 5 |
| 5. Ganho: unidade, faixa, neutro, saturação, sem áudio, políticas; sem voz, trilha ou normalização | Contrato 5; Tarefas 2, 3, 5 e 6 |
| 6. Uma montagem de referência; pacote CapCut sem divergência silenciosa; sem Elton | Contrato 6; Tarefa 7 |
| 7. Snapshot, durante e depois do render, histórico, F2-I1, jobs e retomada | Contrato 7; Tarefa 6 |
| 8. Interface, temas, 1440 e 390, agente, autoria, REST ≠ MCP, sem microaprovações | Contrato 8; Tarefas 8, 9 e 10 |
| Ensaio pedido (0,4–4,7 s; +6 dB; padrão; bordas; riscos; troca; durante o render; interface; preservação) | Tarefas 6 e 10 |
| Montagem alternativa do piloto sem editar o principal e sem inventar escolha | Seção “Depois do aceite” |
| Migração e `start.ps1` | Migração 0035; Tarefa 11 |
| **MF-P1** conferência e confirmações presas à proposta exata e aos insumos; resposta atrasada; mudança após confirmar | Contrato 3 (proposta conferida); Contrato 4; Contrato 8; migração (`proposal_sha256`); Tarefas 2, 5, 9 e 10 (8a) |
| **MF-P2** `restore` sem vídeo, arquivo ou FFmpeg; autoria, bloco, base e concorrência | Contrato 3 (dois caminhos); Tarefa 5; Tarefa 9; Tarefa 10 (8b); aceite 4a |
| **MF-P3** regra única de validade; A → B → A; controle com arquivo ou outra fonte alterada; aceite sem contradizer R-MF-6 | Contrato 7; R-MF-9 e R-MF-10; Tarefas 0, 4, 6 e 10 (8c); aceite 4 |
| **MF-P4** ganho neutro e atenuação em fonte acima do teto; alcance do pico de amostra; sem limitador | Contrato 5; R-MF-8; Contrato 8; Tarefas 2, 5, 9 e 10; riscos |
| **MF-P3-C** tamanho e data iguais não provam bytes; releitura ao selecionar como atual e ao entregar; erro de leitura não libera; F2-I1 igual | Contrato 7 (item 4 e “Onde os bytes são lidos”); R-MF-10; rotas; Tarefas 0, 6, 9 e 10 (8d); riscos |

## Método, ferramentas e evidências desta preparação

- **Base:** antes `1bc1483` (main); depois, o commit documental deste plano.
- **Skills:** `superpowers:using-superpowers` (início da sessão) e `superpowers:writing-plans`, com o formato adaptado
  ao dos planos do projeto (contratos, tarefas e testes nomeados, sem código completo de cada passo).
- **Ferramentas:** leitura de código e documentos; `git log/status/worktree`; uma leitura `GET /timeline` do piloto na
  8742; uma consulta SQLite com `mode=ro` (versão, decisões, escolhas, saídas). Nenhuma escrita, render, migração,
  serviço reiniciado, `start.ps1`, Flow ou crédito. Suítes de produto não rodadas (alteração só documental).
- **Evidências consultadas:**
  - documentos: o encaminhamento; `STATUS.md`; `proxima-entrega-pos-piloto-2026-10-06.md`;
    `plano-fase2-montagem-autoral-2026-10-05.md`; o registro `fase2-montagem-autoral.md`;
  - código: `domain/assembly.py`, `timeline/{authored,service,decisions,snapshot,outputs,jobs,final_export}.py`,
    `exports/{ffmpeg,capcut}.py`, `authored/{origin,materialize}.py`, `production/audio_measure.py`, rotas de
    montagem em `api/app.py`, `mcp/server.py`, `AssemblySection.tsx`;
  - migração e testes: `0034_montagem_autoral.sql`, `tests/montagem_autoral_apoio.py` e os nomes dos testes de
    montagem existentes.
- **Revisão 1 (MF-P1–MF-P4):** sobre `3040dc0`, só documentos.
  - Lidos: o encaminhamento de ajustes, o parecer do Codex e o STATUS.
  - Para MF-P3, conferidos de novo no código `export_eligibility` (usa só a marcação mais recente), `output_view`
    (snapshot igual, mesma versão e sem `changed_during_render`; não confere o arquivo) e `TimelineView.final` (a
    mais recente).
  - As provas independentes do Codex (seis intervalos, SQL em memória, `mute` via `montage_mode`) foram aceitas como
    estão e não foram tratadas como defeitos.
  - Nenhum código, banco, render, serviço, Flow ou crédito; nenhuma suíte rodada.
- **Complemento MF-P3-C:** sobre `f628840`, só documentos.
  - Lidos: o encaminhamento do cache e o parecer `REVISAO-PLANO-MONTAGEM-FINA-2a91e98-2026-10-06.md`, cuja prova
    sintética mostra mesmo tamanho e mesmo `mtime_ns` com bytes diferentes.
  - O cache por metadados saiu da regra de “atual” e da entrega.
  - Os demais ajustes, R-MF-1–R-MF-9 e as 12 tarefas ficaram iguais.
