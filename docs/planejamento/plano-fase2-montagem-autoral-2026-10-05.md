# Fase 2 — montagem da obra autoral, validade das saídas e MP4 final 720p — plano revisado (05/10/2026)

> **Para quem executar:** use `superpowers:executing-plans` tarefa por tarefa, num worktree criado com
> `superpowers:using-git-worktrees`. Os passos usam caixas (`- [ ]`).

**Estado:** só estudo e documento. **Não implementado e sem autorização de execução.** Não há ramo, migração, serviço,
geração nem Flow.

**Base:** `main` em `6a1ac93`, que já tem a Fase 1 autoral (com AF1/AF2/AF2-F), a Esteira autoral (Tarefas 1–6 e
EA3) e a instalação limpa A–D. Banco principal na v33.

**Origem:**
- substitui as Tarefas 9–13 de `docs/planejamento/plano-autoral-nativo-2026-10-05.md` (que fica preservado, com um
  cabeçalho de estado);
- atende aos 7 pontos de `entrega-claude/RETOMADA-CLAUDE-TERMINAL-PLANO-FASE2-2026-10-05.md`.

**Objetivo:**
- a obra autoral sai do estúdio como MP4 final 720p com o áudio dos vídeos gerados aprovados;
- duração, áudio e validade das saídas ficam visíveis e decididos, sem corte nem deslocamento silencioso de fala;
- os projetos com vídeo continuam com os modos e os hashes de hoje.

**Arquitetura:**
- **Linha do tempo:** `build_timeline` ganha um ramo para a origem planejada; não exige vídeo original.
- **Decisões por bloco:** preencher, “não é fala” e emenda conferida ficam numa tabela nova, com histórico.
- **Medição do áudio:** passa a guardar o tipo do resultado (sem trilha, muda, contínua, fala, não medido), além do fim.
- **Validade das saídas:** um snapshot completo (cenas, resultados, aprovações, ordem, duração, áudio, decisões) define
  se uma saída é atual.
- **Saídas:** a prévia, o pacote CapCut e o MP4 final saem do mesmo filtro do FFmpeg, mudando só o perfil.
- **MP4 final:** é uma tarefa nova, que não se repete sozinha depois de uma interrupção.
- **Migração:** a 0034 é necessária.

**Tecnologia:** Python 3.14, FastAPI, SQLite e FFmpeg/FFprobe (Gyan 8.1 do Chocolatey); React 19 e Vitest; SDK MCP;
Playwright 1.63 no ensaio.

## Restrições globais

- Interface em português do Brasil, identidade Dramatika, temas claro e escuro, computador e celular.
- **Projetos com vídeo idênticos:**
  - mesma linha do tempo (hash), mesmos conflitos, mesmos argumentos da prévia;
  - mesma regra de “atual” para as saídas que já existem (D-F2-4);
  - a novela e as demais montagens não mudam.
- **Nenhuma fala é cortada ou deslocada em silêncio.** O que não cabe vira conflito, ou decisão explícita registrada
  com quem decidiu.
- **Não se exige vídeo original inexistente** na obra autoral.
- **Medição do áudio:** a energia não reconhece fala, e a interface diz isso. Os testes sintéticos validam o fluxo
  técnico; não provam diálogo inteiro nem sincronia labial.
- **Saídas:** “marcar como final” é diferente de “renderizar o MP4 final”. Nenhuma saída vira final atual sozinha;
  arquivo incompleto nunca é oferecido.
- **MCP:** as ferramentas de leitura não aprovam, não renderizam e não marcam final. Nenhuma permissão nova no MCP.
- Exportar em 720p não melhora fonte menor: o manifesto e a tela dizem quando um clipe foi ampliado.
- **Sem geração, sem Flow, sem API paga e sem publicação.** O ensaio usa clipes sintéticos do FFmpeg, importados pelo
  retorno externo que já existe.
- **Onde se trabalha e se integra:**
  - worktree próprio a partir da `main`; cópia nova dos dados na 8797;
  - integração e aplicação coordenadas, porque a migração 0034 entra e o `start.ps1` migra sozinho;
  - nada de projeto sintético no principal.
- Formatar com ruff e prettier só os arquivos tocados (há arquivos sem formatação na `main`). Código Python com `\` vai
  por Edit/Write.
- Registrar o método em `docs/metodo-execucao-e-skills/projetos/obra-autoral-piloto.md`.

## O que o código já tem (lido em `6a1ac93`)

| Peça | Hoje | Consequência para a Fase 2 |
|---|---|---|
| `timeline/service.py` `build_timeline` | Chama `original_media(ws)`, que levanta `no_media` sem vídeo; a duração é a do original | Obra autoral recebe 422: a tela da cena registra o erro no console (pendência anotada na Esteira) |
| Conflitos | `coverage`, `speech_crosses`, `missing`, `stale`, `file_missing`, `invalid_media`, `image_still`, `speech_uncovered`, `short`, `speech_cut`, `double_voice` | Reaproveitar; os novos ficam só no ramo autoral |
| Clipe mais longo que o bloco | Cortado no fim, **sem aviso** (só `speech_cut`, se a fala medida passa do fim) | Aviso `trimmed` no ramo autoral |
| Políticas de áudio | `mute`, `preserve`, `generated` (somar ao original) | Na obra autoral não há original: `generated` não se aplica |
| `production/flow.py` `speech_end_us` / `last_sound_us` | Energia RMS em janelas de 50 ms; `None` quando: sem FFmpeg, falha, faixa contínua (p90−p10 < 12 dB), sem trecho acima do limiar | Ausente, muda, contínua e não medida ficam indistinguíveis |
| `timeline/outputs.py` | Prévia (tarefa), CapCut (síncrono), final = **marcação sem arquivo**. “Atual” = mesmo hash da linha do tempo (+ falas para CapCut e final) | O hash não inclui aprovações: retirar a aprovação de uma fala depois de marcar não desatualiza o final |
| Prévia em tarefa | A chave de idempotência usa o hash do pedido; a montagem usa a linha do tempo da hora da montagem, sem comparar | A prévia pode sair de uma linha do tempo diferente da pedida, sem aviso |
| Arquivo parcial | `.<uuid>.parcial.mp4`, renomeado no fim; apagado em `finally` | Se o processo morre, o parcial fica órfão (não é listado nem baixado, mas ocupa disco) |
| `jobs/service.py` `reconcile` | Passo local interrompido volta sozinho para a fila; passo de rede espera “Retomar” | Uma exportação final se repetiria sozinha depois de fechar o estúdio |
| `assembly_outputs` | `kind IN ('preview','capcut','final')` (CHECK) | O MP4 final exige migração (reconstruir a tabela) |
| MCP | `get_job`, `list_jobs`; não há leitura da montagem | `get_assembly` novo, só leitura |
| Interface | `AssemblySection.tsx` (416 linhas): prévia, CapCut, “Marcar como final” | Ramo autoral, decisões por bloco, MP4 final e histórico |

## Contrato 1 — duração planejada × clipe real (só no ramo autoral)

Na obra autoral, a duração do bloco é a planejada no roteiro autoral aprovado (D-P3). O clipe é o vídeo aprovado da
cena.

| Situação | Tipo | Bloqueia o final? | Saídas (o estúdio nunca escolhe sozinho) |
|---|---|---|---|
| Clipe mais curto, nenhuma fala planejada depois do fim do clipe | `short` (aviso) | sim, até decidir | **Congelar o último quadro** ou **deixar preto**, por decisão registrada (D-F2-1); ou trocar o clipe; ou ajustar a duração no Roteiro autoral (revisão nova) |
| Clipe mais curto, com fala planejada depois do fim do clipe | `speech_uncovered` (conflito, já existe) | sim | Trocar o clipe ou ajustar a cena e as falas no Roteiro autoral. Congelar não resolve, porque a voz acaba com o clipe |
| Clipe mais longo, som medido termina dentro do bloco | `trimmed` (informação, novo) | não | Mostra “cortados X s no fim (sem som medido nesse trecho)” |
| Clipe mais longo, som medido passa do fim | `speech_cut` (conflito, já existe) | sim | Ajustar a duração no Roteiro autoral; trocar o clipe; ou declarar “o som depois de X não é fala” (D-F2-2), com nota |
| Lacuna ou sobreposição entre blocos | `coverage` (já existe) | sim | Na obra autoral não acontece por construção (materialização). O conflito fica como guarda |
| Reordenação: dois clipes passam a ser vizinhos sem nunca terem sido aprovados vizinhos | `new_junction` (aviso, novo) | sim, até a conferência no “Marcar como final” | A lista das emendas novas aparece no diálogo de marcar final; marcar exige confirmar essa lista, que fica gravada |

**Definição de emenda nova:** para cada par vizinho (A, B) na revisão aprovada do roteiro autoral, procura-se a
revisão aprovada mais recente cuja decisão é anterior ou igual à última aprovação entre os resultados de A e de B. Se
nessa revisão A e B não eram vizinhos, a emenda é nova. Assim, só reordenar depois de aprovar os vídeos gera aviso.

**Ajustar a duração** sempre passa pelo Roteiro autoral, com proposta, decisão e materialização (D-P3). A montagem
nunca muda a duração planejada nem move uma fala.

## Contrato 2 — áudio do clipe aprovado

- **Política padrão na obra autoral:**
  - `preserve`, o áudio do próprio clipe aprovado, que nunca é substituído por outra voz;
  - `mute`, só por decisão explícita;
  - `generated` (somar ao original) não existe na obra autoral; pedir é recusado com `policy_not_available`.
- **Medição** (`speech_measure`, gravada junto de `speech_end_us`):

| Valor | Quando | Na obra autoral, com fala planejada no bloco |
|---|---|---|
| `sem_trilha` | o arquivo não tem faixa de áudio | `no_audio` (conflito) |
| `muda` | a faixa existe, mas nenhuma janela passa do limiar e a faixa não é contínua | `no_audio` (conflito, “a trilha está muda”) |
| `continua` | p90−p10 < 12 dB: música, ruído ou som contínuo; não dá para separar fala de fundo | `speech_unmeasured` (aviso: conferir ouvindo; exige a decisão “conferido: a fala cabe” ou “o som depois de X não é fala”) |
| `fala` | trecho de pelo menos 100 ms acima do limiar; `speech_end_us` = fim desse trecho | regra de `speech_cut` |
| `nao_medido` | sem FFmpeg, falha da extração, ou resultado antigo sem o registro | `speech_unmeasured` (aviso); preparar a montagem mede de novo |

- **Limites que a tela mostra:** o fim é do som, medido por energia, não do reconhecimento de fala.
  - Música, ruído ou respiração alta contam como som.
  - Fala muito baixa pode ser lida como `muda` ou terminar antes.
  - O silêncio final não prova que a fala acabou na frase certa.
  - Sincronia labial e diálogo inteiro são da revisão audiovisual.
- **Projetos com vídeo:** os conflitos e o hash não mudam. A medição nova só aparece como informação no recibo.

## Contrato 3 — validade das saídas (snapshot)

`assembly_snapshot` é um documento canônico, com `snapshot_version` (começa em 1; um campo novo sobe a versão, e
snapshot de versão diferente nunca é atual). O hash dele (`snapshot_sha256`) inclui:
- a duração total e a ordem dos blocos;
- por bloco: id, revisão, entrada e saída, preenchimento, política de áudio, decisões de bloco vigentes;
- por resultado: id, revisão, `sha256`, status, `decided_at` e estado da revisão audiovisual (aprovado ou uso
  provisório);
- as falas (id, tempos, hash do texto) e a decisão de aprovação vigente de cada uma;
- o modo de áudio da saída;
- na obra autoral, a revisão aprovada do roteiro autoral e as emendas confirmadas.

**Regras:**
1. Toda saída nova da obra autoral e todo MP4 final, de qualquer projeto, gravam `snapshot_sha256`. É **atual** só se
   o snapshot for igual ao de agora.
2. As saídas antigas, e as novas prévias e pacotes dos projetos com vídeo, mantêm a regra de hoje (D-F2-4).
3. **Mudança depois do preparo:** a tarefa leva o snapshot pedido; a montagem calcula o de agora.
   - Se o pedido já não era o atual, a saída é salva como histórico, com o rótulo “desatualizada desde o pedido”.
   - Se mudou durante a montagem (o snapshot de antes de salvar é diferente do usado), o rótulo é “mudou durante a
     montagem”.
   - Nenhuma das duas é marcada atual, e nenhuma vira final.
4. **Marcar como final** grava o snapshot. Retirar uma aprovação, trocar um clipe, mudar a política, a ordem, a
   duração ou uma decisão desatualiza o final, e a tela pede para marcar de novo.
5. **Histórico:** todas as saídas ficam listadas e baixáveis, com o rótulo (atual, desatualizada, mudou durante a
   montagem, incompleta). O botão **“Baixar a entrega atual”** só aparece para o MP4 final atual.

## Contrato 4 — prévia, CapCut e MP4 720p

- **Mesmo filtro:** `montage_args(..., profile)` gera os argumentos de todas as saídas de vídeo.
  - O perfil `preview` produz **exatamente** os argumentos de hoje, conferido por teste de igualdade com a novela e
    com a referência.
  - O perfil `final` muda só tamanho, qualidade e trilha:
    - lado menor 720, pares: 9:16 vira 720×1280; 30 fps;
    - `libx264 -profile:v high -preset medium -crf 18 -pix_fmt yuv420p`;
    - AAC 192 kbps, 48 kHz, estéreo; `+faststart`.
- **Obra autoral:**
  - base de silêncio (`anullsrc`) com o áudio de cada clipe na política `preserve`;
  - preenchimento por decisão: `tpad=stop_mode=clone` para congelar, preto para “deixar preto”.
- **Projeto com vídeo:** o MP4 final usa o modo escolhido hoje na prévia (`original` ou `adaptation`).
- **Conferência de cada MP4 final por `ffprobe`**, antes de registrar:
  - dimensões, fps e codecs (h264 High, aac);
  - duração de vídeo e de áudio iguais à da linha do tempo, com tolerância de 1 quadro (34 ms);
  - faixa de áudio presente;
  - `moov` antes de `mdat`.
- **Ampliação:** clipe com lado menor abaixo de 720 entra no manifesto como `ampliados`, e a tela diz “ampliado, sem
  ganho de detalhe”.
- **CapCut na obra autoral:** não há áudio original para extrair. O pacote leva os clipes com o próprio áudio, e o
  manifesto diz “áudio nos próprios clipes (obra autoral)”. A conferência de volta (`check_package`) segue igual.

## Contrato 5 — tarefas, falha, cancelamento e retomada

- **Tarefa `render_final`**, em três passos:
  1. `render` grava num parcial em `montagem/finais/.<uuid>.parcial.mp4`;
  2. `verify` faz a conferência por `ffprobe`; se falhar, apaga o parcial e não registra saída;
  3. `save` confere o snapshot de novo, renomeia e registra.
- **Progresso:** o FFmpeg roda com `-progress pipe:1`, e o tempo lido vira fração.
- **Cancelar:** o FFmpeg é encerrado (`run_process(cancel=...)` já existe), o parcial é apagado e não fica saída.
- **Falha:** a mensagem do FFmpeg (fim do stderr) fica na tarefa e nada é registrado.
- **Interrupção** (estúdio fechado no meio): o passo `render` de `render_final` é tratado como “não repetir sozinho”.
  - `network_of` devolve verdadeiro para ele, reaproveitando o caminho de passo de rede.
  - A tarefa fica `interrupted` e pede **Retomar**. Retomar monta de novo do começo; nada de arquivo pela metade.
- **Parcial órfão:** no início de cada tarefa de montagem e no `reconcile`, os parciais sem tarefa em execução são
  apagados. Se o arquivo estiver preso (Windows: FFmpeg órfão), fica registrado e é tentado de novo no ciclo seguinte.
- **Concorrência:** o worker já roda uma tarefa por vez. A chave de idempotência é snapshot + perfil + modo: o mesmo
  pedido reaproveita, e um pedido diferente entra na fila e confere o snapshot quando rodar.
- **Validação:** os testes simulam a interrupção com o lease vencido. A **interrupção real no Windows** (encerrar o
  servidor durante a renderização, FFmpeg filho) só entra no ensaio da Tarefa 10 e fica registrada como ainda não
  validada até lá.

## Contrato 6 — interface e agente

- **Montagem** (`AssemblySection.tsx`), reaproveitando a organização e a marca aprovadas:
  - rótulo da origem: “Áudio dos vídeos gerados (obra autoral, sem vídeo original)”;
  - por bloco: medição, aviso e decisões (congelar ou preto; “o som depois de X não é fala”; “conferido: a fala
    cabe”), com nota;
  - diálogo de marcar final com a lista das emendas novas;
  - botão “Exportar MP4 final (720p)”, com progresso, conferência e download;
  - histórico com os rótulos de validade.
- **MCP `get_assembly(project_id)`** (só leitura): linha do tempo, conflitos, medições, decisões, snapshot atual e
  saídas com a validade e o rótulo de origem. Não renderiza, não decide e não marca.
- **Limite de autonomia, registrado para a auditoria do MCP:** decidir por bloco, marcar final e exportar exigem a
  interface ou a instância de agente (REST, `actor_kind = agent`). O MCP só lê. Esta implementação não amplia
  permissões.

## Contrato 7 — ensaio e aplicação

- **Ensaio:**
  - cópia nova na 8797;
  - clipes sintéticos importados pelo retorno externo; decisões como “agente, ensaio técnico”;
  - conferência de preservação de **todos** os projetos: impressão linha a linha, hash da linha do tempo e
    argumentos da prévia dos projetos com vídeo.
- **Migração 0034:** necessária (abaixo).
- **Integração e aplicação:** coordenadas, só depois do aceite, pelo procedimento já usado: backup, impressão,
  avanço direto, suítes, `start.ps1` migrando com backup, conferência estrita. Nenhum projeto sintético vai para o
  principal.

## Decisões realmente novas para Coletex

| # | Decisão | Recomendação | Por quê |
|---|---|---|---|
| D-F2-1 | Clipe mais curto sem fala no fim: o que preenche | **Sem padrão:** a pessoa (ou o agente delegado) decide por bloco entre congelar o último quadro e deixar preto; o final fica bloqueado até decidir | Preto e congelado mudam a cena; não é escolha técnica |
| D-F2-2 | Permitir declarar “o som depois de X não é fala” (música, ruído) | **Sim**, com nota obrigatória e quem decidiu, só para aquele resultado | A medição por energia não reconhece fala; sem isso, música no fim bloquearia para sempre |
| D-F2-3 | MP4 final com blocos em uso provisório (revisão audiovisual não concluída) | **Permitir e rotular** na tela e no manifesto (“contém uso provisório nos blocos …”) | Coerente com a Esteira: o provisório entra na montagem, mas não conta como validado |
| D-F2-4 | Regra de “atual” das saídas dos projetos com vídeo | **Manter a regra de hoje** para prévia, CapCut e final dos projetos com vídeo; snapshot só no MP4 final novo e na obra autoral | Mudar marcaria finais existentes como desatualizados (a novela) |
| D-F2-5 | Quem marca final e exporta o MP4 final | **Pessoa ou agente delegado, sempre registrado** (`actor_kind`); a entrega mostra “marcado por …” | Mesmo padrão da Esteira; o MCP continua só lendo |

O perfil 720p (Contrato 4) vem do plano anterior e não é decisão nova.

## Migração 0034 (`0034_montagem_autoral.sql`)

1. **`assembly_outputs` reconstruída**, no padrão `_copia` da 0029/0033:
   - `kind IN ('preview','capcut','final','final_mp4')`;
   - coluna nova `snapshot_sha256 TEXT` (nula nas linhas antigas);
   - CHECK: `final_mp4` exige arquivo.
   - Todas as linhas preservadas com ids e colunas.
2. **`generation_results`:** coluna nova `speech_measure TEXT`, com CHECK
   `IN ('sem_trilha','muda','continua','fala','nao_medido')`, nula nas antigas.
3. **Tabela nova `timeline_block_decisions`:**
   - colunas: `id`, `project_id`, `block_id`, `result_id`, `kind`
     (`fill_freeze` | `fill_black` | `not_speech_after` | `speech_checked`), `value_us`, `note`, `actor`,
     `actor_kind`, `created_at`, `superseded_at`;
   - nunca apaga: uma decisão nova supera a anterior;
   - índice `(project_id, block_id, superseded_at)`.

Nenhuma linha antiga muda de valor. As colunas novas vão no fim (o `test_migracao_etapa2` confere a ordem).

## Mapa de arquivos

| Arquivo | Mudança | Responsabilidade |
|---|---|---|
| `backend/src/alterlife/storage/migrations/0034_montagem_autoral.sql` | criar | Contrato da migração |
| `backend/src/alterlife/production/audio_measure.py` | criar | `measure_speech(path, settings, duration_us) -> SpeechMeasure`; classificação sem mudar `last_sound_us` |
| `backend/src/alterlife/production/flow.py` | modificar | Importação e reconferência gravam `speech_measure` |
| `backend/src/alterlife/timeline/authored.py` | criar | Ramo autoral: duração, política, conflitos novos, emendas novas, decisões |
| `backend/src/alterlife/timeline/decisions.py` | criar | Ler e gravar `timeline_block_decisions` (superar, nunca apagar) |
| `backend/src/alterlife/timeline/snapshot.py` | criar | `assembly_snapshot(conn, ws, timeline, audio_mode) -> tuple[str, dict]` |
| `backend/src/alterlife/timeline/service.py` | modificar | Desvia para o ramo autoral sem tocar no caminho com vídeo |
| `backend/src/alterlife/timeline/outputs.py` | modificar | Snapshot nas saídas, finalize com emendas, MP4 final, parciais órfãos |
| `backend/src/alterlife/timeline/jobs.py` | modificar | Handler `render_final` (render, verify, save) |
| `backend/src/alterlife/exports/ffmpeg.py` | modificar | `montage_args(profile)`, `final_size`, conferência `verify_final` |
| `backend/src/alterlife/exports/capcut.py` | modificar (pouco) | Nota de áudio da obra autoral |
| `backend/src/alterlife/jobs/worker.py` | modificar | `network_of` trata `render_final/render` como “não repetir sozinho” |
| `backend/src/alterlife/domain/assembly.py` | modificar | Tipos novos (medição, decisões, snapshot, saída `final_mp4`, pedido de exportação) |
| `backend/src/alterlife/api/app.py` | modificar | Decisão por bloco, finalize com emendas, exportar MP4 final |
| `backend/src/alterlife/mcp/server.py` | modificar | `get_assembly` (leitura) |
| `frontend/src/api/types.ts`, `client.ts` | modificar | Tipos e chamadas |
| `frontend/src/pages/production/AssemblySection.tsx` | modificar | Ramo autoral, decisões, MP4 final, histórico |
| `backend/tests/test_migracao_0034.py`, `test_medicao_audio.py`, `test_montagem_autoral.py`, `test_saidas_snapshot.py`, `test_montagem_perfis.py`, `test_exportacao_final.py`, `test_mcp_montagem.py`; `frontend/tests/montagem-autoral.test.tsx` | criar | Testes nomeados abaixo |
| `pesquisa/fase2-montagem-<data>/` | criar | Clipes sintéticos, cópia, ensaio, preservação, relatório |

---

### Tarefa 0: base

- [ ] Worktree `worktrees/fase2-montagem`, ramo `claude/fase2-montagem`, a partir da `main` (`6a1ac93` ou a mais nova
  aceita), com `superpowers:using-git-worktrees`. Conferir antes que não há outra entrega aceita esperando integração.
- [ ] Linha de base numa árvore congelada (`git archive --output=<tar>` e depois `tar -xf`): backend 831 (1 pulado, 1
  xfail), frontend 335, gravados em `pesquisa/fase2-montagem-<data>/linha-de-base-*.txt`.
- [ ] **Referências de ouro, antes de mudar código**, com o código da `main` sobre a cópia, gravadas em
  `pesquisa/.../ouro/`:
  - hash da linha do tempo e lista de conflitos de cada projeto com vídeo;
  - argumentos da prévia (`preview_args`) da novela e da referência, nos modos `original` e `adaptation`.

### Tarefa 1: migração 0034

**Arquivos:** `0034_montagem_autoral.sql`; `tests/test_migracao_0034.py`.

**Testes (escrever antes, ver falhar):**
- `test_0034_preserva_todas_as_linhas_e_ids`: banco de teste na v33 com saídas `preview`, `capcut` e `final`;
  impressão linha a linha igual depois, só com as colunas novas nulas; `PRAGMA foreign_key_check` vazio.
- `test_0034_aceita_final_mp4_com_arquivo_e_recusa_sem`.
- `test_0034_speech_measure_aceita_so_os_cinco_valores`.
- `test_0034_decisoes_nunca_apagam`: superar grava `superseded_at`; a linha antiga continua.
- `test_0034_colunas_novas_no_fim` (mesmo cuidado do `test_migracao_etapa2`).

**Feito quando:** os testes de migração e os de `test_migracao_*` existentes passam. Commit.

### Tarefa 2: medição do áudio com o tipo

**Interfaces:**
- **Produz:**
  - `SpeechMeasure(status: Literal["sem_trilha","muda","continua","fala","nao_medido"], end_us: int | None)`;
  - `measure_speech(target: Path, settings: Settings, duration_us: int, has_audio: bool) -> SpeechMeasure`;
  - `classify(db_values: list[float], window_us: int) -> SpeechMeasure`, que chama `last_sound_us` **sem mudá-lo**.
- **Importação e reconferência** (`production/flow.py`): gravam `speech_measure` e `speech_end_us` (que continua com
  o mesmo valor de hoje).

**Testes** (clipes sintéticos do FFmpeg, gerados no teste):
- `test_medicao_tom_com_silencio_final_e_fala_ate_o_fim_do_tom`: tom de 1 kHz de 0,5 a 1,5 s num clipe de 3 s vira
  `fala`, com `end_us` ≈ 1,5 s (±50 ms).
- `test_medicao_sem_faixa_e_sem_trilha`.
- `test_medicao_faixa_muda_e_muda`: `anullsrc` de 3 s.
- `test_medicao_ruido_rosa_continuo_e_continua`: `anoisesrc` constante; documenta que música ou ruído não é medível.
- `test_medicao_fala_baixa_documenta_o_limite`: tom a −52 dBFS sobre silêncio digital. Confere o comportamento atual
  e o registra no teste como limite (pode virar `fala` ou `muda`, dependendo do p90), sem fingir reconhecimento.
- `test_medicao_sem_ffmpeg_e_nao_medido`.
- `test_last_sound_us_inalterado`: as mesmas entradas dos testes de hoje (`test_fim_da_fala*`) dão os mesmos valores.

**Commit.**

### Tarefa 3: linha do tempo da obra autoral

**Interfaces:**
- **Consome:** `timeline_duration_us(conn, project_id)` (`authored/origin.py`); `approved_results(...)`;
  `measure`/`speech_measure` da Tarefa 2; `active_decisions(conn, project_id) -> dict[str, list[BlockDecision]]`
  (`timeline/decisions.py`).
- **Produz:**
  - `build_authored_timeline(conn, ws, store) -> TimelineView`, com `audio_source = {"kind": "generated", "label":
    "Áudio dos vídeos gerados (obra autoral, sem vídeo original)", "duration_us": ...}`;
  - conflitos novos (`IssueKind`): `no_audio`, `speech_unmeasured`, `trimmed`, `new_junction`;
  - `decide_block(db, store, project_id, block_id, BlockDecisionIn, actor, actor_kind) -> TimelineView`, que confere
    `expected_timeline_sha256` e recusa decisão que não se aplica (`decision_not_applicable`);
  - `set_audio_choice` recusa `generated` na obra autoral (`policy_not_available`).
- **`build_timeline`:** `if project_origin(conn, project_id) == "autoral": return build_authored_timeline(...)`, antes
  de `original_media`. O caminho com vídeo **não muda**.

**Testes** (`test_montagem_autoral.py`):
- `test_duracao_e_a_soma_planejada_sem_video_original`: a rota `/timeline` responde 200, não 422.
- `test_clipe_curto_sem_fala_pede_decisao_e_congelar_libera`.
- `test_clipe_curto_com_fala_planejada_e_conflito_e_congelar_nao_se_aplica`.
- `test_clipe_longo_sem_som_no_fim_mostra_corte_informativo`.
- `test_clipe_longo_com_som_alem_do_fim_e_speech_cut_e_declaracao_libera_com_nota`.
- `test_sem_trilha_e_trilha_muda_com_fala_planejada_sao_no_audio`.
- `test_continua_ou_nao_medido_com_fala_planejada_pede_conferencia`.
- `test_reordenar_depois_de_aprovar_cria_emenda_nova_e_antes_nao`.
- `test_generated_recusado_na_obra_autoral`.
- `test_decisao_com_linha_do_tempo_velha_e_recusada`.
- `test_decisao_nova_supera_a_anterior_e_o_historico_fica`.
- **Preservação** (`test_montagem.py`, os 13 existentes sem mudança, mais):
  `test_linha_do_tempo_dos_projetos_com_video_igual_a_referencia_de_ouro`, comparando hash e lista de conflitos com a
  Tarefa 0, num banco de teste montado com o fixture `piloto`.

**Commit.**

### Tarefa 4: snapshot e validade das saídas

**Interfaces:**
- **Produz:** `assembly_snapshot(conn, ws, timeline, audio_mode) -> tuple[str, dict]`;
  `output_view(row, current_sha, current_speech_sha, current_snapshot=None)` (regra 1 se `snapshot_sha256` existir,
  senão a de hoje); `save_output(..., snapshot_sha256=..., requested_snapshot=...)` com o rótulo de mudança.
- **`finalize`:** grava o snapshot. Na obra autoral, recebe `acknowledged_junctions: list[str]` e recusa se não for
  igual à lista atual (`junctions_not_confirmed`).

**Testes** (`test_saidas_snapshot.py`):
- `test_retirar_aprovacao_de_fala_desatualiza_o_final_autoral`.
- `test_trocar_politica_ordem_duracao_ou_decisao_desatualiza`, parametrizado.
- `test_saida_pedida_com_snapshot_velho_e_historico_desatualizado`.
- `test_mudanca_durante_a_montagem_e_rotulada_e_nao_vira_atual`: muda uma decisão entre os passos `render` e `save`.
- `test_final_dos_projetos_com_video_mantem_a_regra_de_hoje` (D-F2-4).
- `test_marcar_final_exige_confirmar_as_emendas_novas`.

**Commit.**

### Tarefa 5: perfis da montagem (prévia igual, MP4 final 720p)

**Interfaces:**
- `montage_args(ffmpeg, timeline, sources, clip_files, profile: Literal["preview","final"], out, *, audio_mode,
  source_offset_us, fills)`;
- `final_size(width, height) -> tuple[int, int]`;
- `verify_final(ffprobe, path, expected_us, size) -> FinalCheck`.

`preview_args` passa a chamar `montage_args(profile="preview")`.

**Testes** (`test_montagem_perfis.py`):
- `test_argumentos_da_previa_iguais_a_referencia_de_ouro`: novela e referência, nos dois modos, lista de argumentos
  idêntica, com os caminhos normalizados.
- `test_final_size_9x16_e_720x1280_e_outras_proporcoes_lado_menor_720`.
- `test_final_autoral_sintetico_confere_por_ffprobe`: 2 clipes sintéticos de 540×960 com tom; MP4 de 720×1280,
  30 fps, h264 High, aac 48 kHz, duração ±34 ms, `moov` antes de `mdat`, volume no tom diferente de silêncio,
  `ampliados` com os 2.
- `test_congelar_repete_o_ultimo_quadro_e_preto_e_preto`: amostra de quadro no fim do bloco.
- `test_final_do_projeto_com_video_usa_o_modo_escolhido`.

**Commit.**

### Tarefa 6: tarefa `render_final`, cancelamento, falha e interrupção

**Interfaces:** `start_final_export(db, store, project_id, actor, actor_kind, FinalExportRequest(expected_snapshot_sha256,
audio_mode)) -> PreviewStarted`, que recusa sem final atual (`not_final`) ou com snapshot velho (`stale_snapshot`); rota
`POST /api/projects/{project_id}/assembly/final-mp4`. O download usa `/api/assembly-outputs/{id}/file` com mime
`video/mp4` para `final_mp4`.

**Testes** (`test_exportacao_final.py`):
- `test_recusa_sem_final_marcado_e_com_snapshot_velho`.
- `test_exporta_confere_e_registra_com_hash_e_tamanho`.
- `test_cancelar_encerra_o_ffmpeg_apaga_o_parcial_e_nao_registra`.
- `test_falha_do_ffmpeg_ou_da_conferencia_nao_registra_saida`.
- `test_interrompido_pede_retomar_e_nao_repete_sozinho`: lease vencido mais `reconcile` deixa `interrupted` e
  `needs_confirmation`.
- `test_retomar_monta_de_novo_do_comeco`.
- `test_parcial_orfao_e_limpo_e_nunca_listado_nem_baixado`.
- `test_mesmo_pedido_reaproveita_e_pedido_diferente_espera_na_fila`.

**Commit.**

### Tarefa 7: prévia e CapCut da obra autoral

**Testes:**
- `test_previa_autoral_usa_o_audio_dos_clipes_e_rotulo`: volume diferente de silêncio no tom; silêncio onde a política
  é `mute`.
- `test_capcut_autoral_sem_audio_original_e_nota_e_confere_de_volta`.

**Commit.**

### Tarefa 8: API e MCP de leitura

**Testes** (`test_mcp_montagem.py`, mais as rotas):
- `test_get_assembly_le_linha_do_tempo_medicoes_decisoes_e_saidas_com_rotulos`.
- `test_mcp_nao_tem_ferramenta_que_renderiza_decide_ou_marca_final`: confere `TOOL_NAMES`.
- `test_rotas_de_decisao_e_exportacao_registram_quem_e_o_tipo`.
- Guarda: `test_rotas_get_e_leituras_do_mcp_nao_quebram_nem_abrem_midia` (Fase 1), que passa a esperar 200 em
  `/timeline` na obra autoral.

**Commit.**

### Tarefa 9: interface da montagem

**Testes** (`frontend/tests/montagem-autoral.test.tsx`):
- `mostra a origem “áudio dos vídeos gerados” e não oferece somar ao original`.
- `decisão por bloco: congelar ou preto, e “o som depois de X não é fala” com nota obrigatória`.
- `medição contínua ou não medida mostra o limite da energia e pede conferência`.
- `marcar final lista as emendas novas e só envia com a confirmação`.
- `exportar MP4 final só com final atual; progresso; conferência; baixar a entrega atual`.
- `histórico com os rótulos atual, desatualizada, mudou durante a montagem e incompleta`.
- `projeto com vídeo: a montagem de hoje sem mudança` (controle).

Inclui a tela da cena: na obra autoral, a consulta de `/timeline` passa a responder 200, e o 422 conhecido some.

**Commit.**

### Tarefa 10: ensaio em cópia e relatório

- [ ] **Cópia nova** pela API de backup, só leitura do real; servidor na 8797 com o código do worktree e revisor
  agente. A 0034 migra só a cópia, com backup.
- [ ] **Clipes sintéticos** (FFmpeg, 540×960 e 720×1280; cor e tom de 1 kHz no lugar de cada fala planejada), num
  projeto autoral de ensaio criado como na Esteira:
  - um clipe certo;
  - um curto sem fala no fim;
  - um curto com fala planejada no fim;
  - um longo com tom além do fim;
  - um sem faixa de áudio;
  - um com ruído rosa contínuo;
  - um de 540×960 (ampliado).
- [ ] **Importar** pelo retorno externo e aprovar como “agente, ensaio técnico”. Conferir pela tela e pelo
  `get_assembly` que cada conflito, aviso e decisão aparece como no Contrato 1.
- [ ] **Decidir**, trocar o necessário, reordenar duas cenas depois de aprovar (emenda nova), marcar final
  confirmando as emendas e exportar o MP4 final. Conferir por `ffprobe` e por amostras: quadros em 0, meio e fim;
  nível de áudio.
- [ ] **Validade:** retirar a aprovação de uma fala; o final e o MP4 ficam desatualizados e o histórico, baixável.
  Marcar de novo e exportar de novo.
- [ ] **Interrupção real no Windows:** durante um `render_final`, encerrar o servidor da 8797 (`taskkill`); reabrir.
  Conferir:
  - tarefa `interrupted` pedindo Retomar;
  - nenhum arquivo parcial oferecido;
  - FFmpeg filho encerrado, ou o parcial preso registrado e limpo depois.
  - Registrar o resultado real. Se o FFmpeg órfão continuar escrevendo, é achado a corrigir antes do aceite.
- [ ] **Preservação:**
  - impressão linha a linha de todas as tabelas da cópia (só linhas novas nos projetos de ensaio, e só as colunas
    novas nulas nas antigas);
  - hash da linha do tempo, conflitos e argumentos da prévia de cada projeto com vídeo iguais às referências de ouro;
  - banco real igual ao início.
- [ ] **Relatório** com critérios, testes realmente rodados, tabela de canais (MCP só lê) e limites; registro do
  método; STATUS. Parar para avaliação.

**Aceite da Fase 2:**
1. A obra autoral de ensaio sai como MP4 final 720p conferido, com o áudio dos clipes aprovados.
2. Nenhuma fala é cortada ou deslocada sem conflito ou decisão registrada; os limites da medição ficam visíveis.
3. A saída feita com dados velhos, ou mudados durante a montagem, nunca aparece como entrega atual; o histórico é
   baixável.
4. Cancelar, falhar ou interromper não deixa arquivo oferecido pela metade e não repete a exportação sozinho.
5. Os projetos com vídeo ficam idênticos: hash, conflitos, argumentos da prévia e regra de “atual”.
6. O MCP só lê; decisões, final e exportação registram quem decidiu e o tipo.
7. Suítes verdes; ensaio e preservação registrados.

### Tarefa 11: integração e aplicação (só depois do aceite, com a 0034)

Procedimento coordenado, igual ao da Fase 1:
1. Parar a 8742 e a 8799.
2. Estado de antes: impressão, contagens, workspaces e caminhos. Backup.
3. Etiquetas; avanço direto da `main`; suítes.
4. `start.ps1` migra 33 → 34 com o backup automático.
5. Conferência estrita:
   - linhas antigas idênticas, colunas novas nulas;
   - nenhuma decisão de bloco, nem saída nova, sem pedido;
   - linhas do tempo dos projetos com vídeo iguais;
   - 8742 servindo a `main`.
6. Reabrir; encerrar o ramo e o worktree.

Falha: restaurar o backup e relatar antes de tentar de novo.

## Riscos e respostas

| Risco | Resposta |
|---|---|
| Refatorar `preview_args` muda a prévia da novela | Referência de ouro dos argumentos (Tarefa 0) e teste de igualdade (Tarefa 5) |
| O ramo autoral vaza para projeto com vídeo | Desvio só por `project_origin`; teste de ouro do hash e dos conflitos; os 13 testes de `test_montagem.py` sem mudança |
| A medição por energia engana (música, ruído, fala baixa) | Tipo da medição exposto, aviso de limite, decisões explícitas com nota; nenhum teste afirma reconhecer fala |
| O snapshot esquece um campo e a saída fica “atual” errada | Teste parametrizado por campo (Tarefa 4); documento canônico versionado (`snapshot_version`) |
| Exportação repetida em silêncio depois de reiniciar | `render_final` é “não repetir sozinho”; teste de interrupção; ensaio real no Windows |
| FFmpeg órfão no Windows segura o parcial | Limpeza no ciclo seguinte, registrada; ensaio real; achado bloqueia o aceite se persistir |
| A 0034 perde linhas de `assembly_outputs` | Padrão `_copia`, impressão linha a linha, `foreign_key_check`, ensaio na cópia real, backup automático do `start.ps1` |
| 720p promete qualidade que a fonte não tem | `ampliados` no manifesto e na tela |
| A história do exemplo vira decisão por acaso | Dados rotulados como ensaio; nada sintético no principal; R-2 aberta |

## Autoavaliação contra o pedido

| Ponto do pedido | Onde |
|---|---|
| 1. Duração × clipe, lacuna, congelar, cortar, ajustar, reordenar, emendas; o que bloqueia e o que pede decisão | Contrato 1; Tarefa 3 |
| 2. Áudio preservado; limites da energia; ausente × silêncio × risco de corte; o que os testes sintéticos não provam | Contrato 2; Tarefas 2–3 |
| 3. Snapshot; mudança depois do preparo e durante a montagem; histórico; bloqueio da entrega atual | Contrato 3; Tarefa 4 |
| 4. Mesma montagem; conferência por `ffprobe`; final ≠ renderizar; modos dos projetos com vídeo; hash da novela; sem prometer resolução | Contrato 4; Tarefas 5 e 7 |
| 5. Progresso, falha, cancelamento, parcial, concorrência, interrupção; simulação × real no Windows | Contrato 5; Tarefas 6 e 10 |
| 6. Interface e agente; MCP só leitura; limite de autonomia registrado | Contrato 6; Tarefas 8–9 |
| 7. Ensaio, preservação, migração, integração sem projeto sintético | Contrato 7; Tarefas 10–11 |
