# Fase 2 — montagem da obra autoral, validade das saídas e MP4 final 720p — plano revisado (05/10/2026)

> **Para quem executar:** use `superpowers:executing-plans` tarefa por tarefa, num worktree criado com
> `superpowers:using-git-worktrees`. Os passos usam caixas (`- [ ]`).

**Estado:** só estudo e documento. **Não implementado e sem autorização de execução.** Não há ramo, migração, serviço,
geração nem Flow.

**Revisão 2 (05/10/2026):** ajustes MF1–MF4 da revisão do Codex
(`entrega-claude/REVISAO-PLANO-FASE2-0fa4254-2026-10-05.md`). A direção da revisão 1 se mantém:
- **MF1:** ordem fixa na classificação do áudio (Contrato 2, Tarefa 2);
- **MF2:** pedido velho é recusado sem gerar arquivo; os insumos ficam congelados na tarefa; cada fronteira de passo
  tem retomada definida (Contratos 3 e 5, Tarefas 4 e 6);
- **MF3:** marcação antiga, marcação nova e MP4 novo seguem regras separadas; D-F2-4 ganha alcance exato;
- **MF4:** cada decisão fica presa às versões exatas dos insumos e vira histórica quando eles mudam (Contrato 1,
  migração, Tarefa 3).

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

### Validade das decisões por bloco (MF4)

Cada decisão (`fill_freeze`, `fill_black`, `not_speech_after`, `speech_checked`) grava a **impressão dos insumos** de
quando foi tomada:

| Campo | O que fixa |
|---|---|
| `result_id`, `result_revision`, `result_sha256` | o clipe exato (o mesmo id revisado ou aprovado de novo conta como outro insumo) |
| `review_state` | o estado da revisão audiovisual do resultado (aprovado ou uso provisório) |
| `block_duration_us` | a duração do bloco, relativa (a duração planejada), não a posição na obra |
| `clip_duration_us` | a duração do clipe |
| `measure_sha256` | hash do `speech_measure_json` usado (MF1) |
| `content_sha256` | o conteúdo relevante da cena: na obra autoral, o hash da cena do roteiro aprovado sem a posição (`PlannedScene.content()`), com as falas e seus tempos relativos |
| `params_json` | parâmetros da decisão (`value_us` e o tipo) |

**Na leitura,** a decisão só vale se **todos** esses campos forem iguais aos de agora.
- Se algum mudou, ela vira **histórica**, com o motivo (“o clipe mudou”, “a duração mudou”, “a medição mudou”, “a cena
  mudou”).
- O aviso ou conflito volta e pede decisão nova.
- Nada é apagado, e nada é reaplicado sozinho ao estado novo.

**Mudar só a posição absoluta** (cena deslocada, `retimed`, com clipe, duração e conteúdo iguais) **preserva** a
decisão, porque nenhum campo acima depende da posição. As emendas novas seguem a regra própria (confirmação no
“Marcar como final”), presas aos dois resultados e às revisões deles.

**Limites conferidos na escrita e na leitura:**
- **`not_speech_after`:** `value_us` em microssegundos, relativo ao **início do clipe**.
  - Faixa: 0 ≤ X ≤ `clip_duration_us`. Arredondado para 10 ms; a tela mostra segundos com duas casas.
  - Só se aplica com medição `som_ate` ou `continuo`.
  - Libera o `speech_cut` só se X ≤ duração do bloco.
  - Nota obrigatória (1 a 500 caracteres, sem só espaços).
- **`fill_freeze` / `fill_black`:** sem X. Só se aplicam a clipe mais curto sem fala planejada depois do fim do
  clipe; em qualquer outro caso, `decision_not_applicable`. Nota opcional.
- **`speech_checked`:** sem X; só com medição `continuo` ou `nao_medido` e fala planejada. Nota obrigatória.
- **Duas decisões incompatíveis vigentes** no mesmo bloco (congelar e preto) não convivem: a nova supera a anterior
  com `superseded_at`.

## Contrato 2 — áudio do clipe aprovado

- **Política padrão na obra autoral:**
  - `preserve`, o áudio do próprio clipe aprovado, que nunca é substituído por outra voz;
  - `mute`, só por decisão explícita;
  - `generated` (somar ao original) não existe na obra autoral; pedir é recusado com `policy_not_available`.
- **Medição** (`speech_measure_json`, gravada **ao lado** de `speech_end_us`, que não muda; MF1).
  - `classify_sound(...)` usa as janelas RMS de 50 ms do mesmo `envelope` de hoje e aplica as regras **nesta ordem**.
    A primeira que valer decide, e a mesma entrada dá sempre o mesmo resultado:

| # | Regra | Valor | Rótulo na tela | Na obra autoral, com fala planejada no bloco |
|---|---|---|---|---|
| 1 | O `ffprobe` não acha faixa de áudio | `sem_trilha` | “o arquivo não tem áudio” | `no_audio` (conflito) |
| 2 | Sem FFmpeg, falha da extração ou da decodificação, ou envelope vazio | `nao_medido` (com o motivo) | “não deu para medir: …” | `speech_unmeasured` (aviso) |
| 3 | **Silêncio por regra absoluta:** a janela mais alta fica abaixo de `SILENCE_ABS_DB = −60 dBFS`. Inclui o silêncio digital, que tem p90−p10 = 0 | `muda` | “trilha muda (nada acima de −60 dBFS)” | `no_audio` (conflito, “a trilha está muda”) |
| 4 | **Sem dinâmica:** p90−p10 < 12 dB, com alguma janela a −60 dBFS ou mais. Inclui som constante audível e sinal baixo constante | `continuo` | “som contínuo (música, ruído ou tom): não dá para separar fala de fundo” | `speech_unmeasured` (aviso: exige “conferido: a fala cabe” ou “o som depois de X não é fala”) |
| 5 | Com dinâmica: limiar = min(−40 dBFS, p90 − 24 dB); última sequência de pelo menos 2 janelas (100 ms) acima dele | `som_ate` (com `end_us`) | “**som** detectado até X s (energia; não reconhece fala)” | regra de `speech_cut` |
| 6 | Com dinâmica, mas sem nenhuma sequência de 100 ms (só estalos isolados) | `muda` (motivo `so_estalos`) | “só estalos isolados, sem som sustentado” | `no_audio` (conflito) |

  - O valor técnico se chama `som_ate`, não `fala`: a energia não reconhece fala.
  - `classify_sound` guarda no JSON:
    - `version: 1`, `status`, `end_us`, `reason`;
    - `peak_db`, `p10_db`, `p90_db`, `threshold_db`;
    - `window_us`, o piso do envelope e o motor (`ffmpeg` com a versão).
  - Na regra 5, `end_us` vem de `last_sound_us` **sem mudar** essa função, e é sempre igual ao `speech_end_us`
    calculado hoje para a mesma entrada.
  - O piso das janelas sem amostra não nula vem do `analysis/audio.envelope` atual. A Tarefa 2 o lê e o fixa no teste;
    a revisão do Codex mediu −120 dB, em `revisao-plano-fase2-0fa4254-2026-10-05/audio-em-memoria.json`.
- **Resultados legados:** `speech_end_us` e `last_sound_us` continuam como estão.
  - Linhas antigas ficam com `speech_measure_json` nulo, mostrado como “não medido (resultado anterior)”.
  - A nova medição só é gravada na importação nova ou quando alguém pede “Medir o áudio de novo” na montagem. Isso
    grava só `speech_measure_json`; o `speech_end_us` antigo nunca é reescrito.
- **Limites que a tela mostra:** o fim é do som, medido por energia, não do reconhecimento de fala.
  - Música, ruído ou respiração alta contam como som.
  - Fala abaixo de −60 dBFS é tratada como trilha muda.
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

**Três tipos de saída final, com regras separadas (MF3):**

| Tipo | O que é | Como aparece | Libera MP4 novo? |
|---|---|---|---|
| **Marcação antiga** | `kind = 'final'` gravada antes da 0034 (`snapshot_sha256` nulo), em qualquer projeto | linha e rótulo preservados, pela regra de hoje (hash da linha do tempo e das falas); a tela diz “marcação anterior à conferência completa” | **Não.** Para exportar, é preciso marcar de novo |
| **Marcação nova** | `kind = 'final'` gravada depois da 0034, em **qualquer** projeto, com `snapshot_sha256` e o modo de áudio | atual só se o snapshot for igual ao de agora; retirar uma aprovação, trocar um clipe, mudar política, ordem, duração ou decisão a desatualiza | sim, se for atual |
| **MP4 novo** | `kind = 'final_mp4'` | atual só se o snapshot efetivamente usado for igual ao de agora | — |

**Elegibilidade para exportar o MP4,** conferida no pedido **e** de novo no passo `prepare`, em todo projeto:
1. existe uma marcação **nova** cujo `snapshot_sha256` é igual ao de agora;
2. `final_blockers` está vazio agora, com todas as falas aprovadas, sem conflito nem aviso pendente e com as decisões
   vigentes válidas (MF4);
3. o modo de áudio pedido é o da marcação;
4. todos os resultados usados estão aprovados agora (estão no snapshot).

Falhou qualquer item: recusa sem arquivo (`final_mark_legacy`, `not_final`, `stale_snapshot`,
`audio_mode_mismatch`). Uma marcação antiga que ainda aparece “atual” pela regra de hoje **não** libera exportação:
preservar o rótulo antigo não preserva a falha numa operação nova.

**Regras:**
1. Toda marcação nova e todo MP4 gravam `snapshot_sha256`. O documento do snapshot inteiro fica no `manifest_json`.
2. **Alcance da regra de hoje (D-F2-4):**
   - as linhas que já existem antes da 0034 (prévias, pacotes e marcações de qualquer projeto);
   - as **prévias e pacotes CapCut novos dos projetos com vídeo**.
   - Para estes, “atual” continua sendo o hash da linha do tempo (+ falas). A prévia desses projetos continua usando
     a linha do tempo da hora da montagem (comportamento de hoje), o que fica anotado como limite conhecido.
   - Todo o resto usa o snapshot: saídas da obra autoral, marcações novas e MP4.
3. **Pedido velho antes de começar (MF2):** no passo `prepare`, se o snapshot de agora for diferente do pedido, a
   tarefa termina com `stale_snapshot`, **sem renderizar nem gravar arquivo**, e a tela pede para pedir de novo.
4. **Insumos congelados (MF2):** o `prepare` congela, e grava na saída do passo:
   - o documento do snapshot e o hash;
   - por bloco: o resultado, o caminho e o `sha256` do arquivo, a entrada e saída, o preenchimento e a política;
   - as decisões vigentes com a impressão de cada uma;
   - o modo de áudio, o perfil e o tamanho.

   O `render` usa **só** esses insumos e confere o `sha256` de cada arquivo antes de usar (`input_changed` falha sem
   arquivo). Nenhum passo reconstrói a montagem atual.
5. **Mudança durante a montagem:** os insumos já estão congelados, então o arquivo é feito deles.
   - Se ele passar na conferência, entra no **histórico** com o `snapshot_sha256` **efetivamente usado**, com o pedido
     e o estado da hora do registro anotados à parte (`changed_during_render = true`).
   - Rótulo: “mudou durante a montagem”. Nunca é atual e nunca é entrega.
   - Nenhum arquivo é atribuído a um snapshot que não foi o renderizado.
6. **Histórico:** todas as saídas registradas ficam listadas e baixáveis, com o rótulo (atual; desatualizada; mudou
   durante a montagem; marcação anterior; prévia incompleta).
   - A **prévia incompleta**, verificada e com cenas faltando, é baixável.
   - O **arquivo de montagem interrompida** (parcial) nunca é registrado nem baixável.
   - O botão **“Baixar a entrega atual”** só aparece para o MP4 atual.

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

- **Tarefa `render_final`**, em cinco passos. Cada um grava a sua saída em `job_steps.output_json` antes de terminar
  (MF2):

| Passo | Faz | Grava | Interrompido aqui → ao **Retomar** (sempre pedido pela pessoa ou pelo agente; nunca sozinho) |
|---|---|---|---|
| `prepare` | confere a elegibilidade e congela os insumos (Contrato 3, regras 3–4) | insumos congelados | refaz o `prepare`; se o snapshot mudou: `stale_snapshot`, sem arquivo |
| `render` | FFmpeg com os insumos congelados, num parcial `montagem/finais/.<job>.parcial.mp4` | caminho do parcial | apaga o parcial; confere de novo os insumos (o snapshot congelado tem de ser o de agora, senão `stale_snapshot`) e monta de novo, avisando “montagem refeita do começo” |
| `verify` | `ffprobe` (Contrato 4) e `sha256` do parcial | resultado da conferência e hash | confere o hash do parcial; igual → refaz só a conferência; diferente ou ausente → volta ao `render` com aviso |
| `publish` | renomeia o parcial para o nome final | caminho final e hash | se o arquivo final existe com o hash verificado, segue; se só o parcial existe com o hash verificado, renomeia; senão volta ao `render` com aviso |
| `register` | grava a linha em `assembly_outputs`, com `job_id` | id da saída | **idempotente pelo `job_id`**: se a linha já existe, devolve a mesma, sem registrar duas vezes |

- Nenhum passo renderiza escondido: o `register` não remonta e o download nunca serve parcial.
- Um arquivo publicado e ainda não registrado (interrupção depois do rename) não é oferecido até o `register`.
- **Progresso:** o FFmpeg roda com `-progress <arquivo>` (ao lado do parcial), lido no mesmo laço que confere o
  cancelamento; o tempo lido vira fração. *(Harmonizado na execução: `run_process` não lê a saída em fluxo.)*
- **Cancelar:** o FFmpeg é encerrado (`run_process(cancel=...)` já existe), o parcial é apagado e não fica saída.
- **Falha:** a mensagem do FFmpeg (fim do stderr) fica na tarefa e nada é registrado.
- **Interrupção** (estúdio fechado no meio): **todos** os passos de `render_final` são tratados como “não repetir
  sozinho”.
  - `network_of` devolve verdadeiro para eles, reaproveitando o caminho de passo de rede.
  - A tarefa fica `interrupted` e pede **Retomar**, que segue a tabela acima.
- **Parcial órfão:** no início de cada tarefa de montagem e no `reconcile`, são apagados os `.parcial.mp4` que não
  pertencem a nenhuma tarefa não terminada.
  - O parcial de uma tarefa `interrupted` fica até ela ser retomada ou cancelada.
  - Arquivo preso (Windows: FFmpeg órfão) fica registrado e é tentado de novo no ciclo seguinte.
  - Arquivo publicado de tarefa não terminada nunca é apagado pela limpeza.
- **A prévia da obra autoral** usa o mesmo padrão (`prepare` com insumos congelados, `stale_snapshot`, `register`
  idempotente). A dos projetos com vídeo fica como hoje (Contrato 3, regra 2).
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
| D-F2-2 | Permitir declarar “o som depois de X não é fala” (música, ruído) | **Sim**, com nota obrigatória e quem decidiu; vale só para aquele clipe, naquela versão (MF4); X relativo ao início do clipe | A medição por energia não reconhece fala; sem isso, música no fim bloquearia para sempre |
| D-F2-3 | MP4 final com blocos em uso provisório (revisão audiovisual não concluída) | **Permitir e rotular** na tela e no manifesto (“contém uso provisório nos blocos …”) | Coerente com a Esteira: o provisório entra na montagem, mas não conta como validado |
| D-F2-4 | Até onde vai a regra de “atual” de hoje (MF3) | **Só para mostrar** as linhas que já existem (prévias, pacotes e marcações anteriores à 0034, de qualquer projeto) e as prévias e pacotes novos dos projetos com vídeo. **Marcações novas, MP4 e tudo da obra autoral** usam o snapshot. **Nenhum MP4 sai de uma marcação antiga:** é preciso marcar de novo, com as aprovações conferidas | Preserva o que a novela mostra hoje, sem deixar que um rótulo antigo, que não vê aprovação retirada, autorize uma exportação nova |
| D-F2-5 | Quem marca final e exporta o MP4 final | **Pessoa ou agente delegado, sempre registrado** (`actor_kind`); a entrega mostra “marcado por …” | Mesmo padrão da Esteira; o MCP continua só lendo |

O perfil 720p (Contrato 4) vem do plano anterior e não é decisão nova.

## Migração 0034 (`0034_montagem_autoral.sql`)

1. **`assembly_outputs` reconstruída**, no padrão `_copia` da 0029/0033:
   - `kind IN ('preview','capcut','final','final_mp4')`;
   - coluna nova `snapshot_sha256 TEXT` (nula nas linhas antigas);
   - CHECK: `final_mp4` exige arquivo.
   - Todas as linhas preservadas com ids e colunas.
2. **`generation_results`:** coluna nova `speech_measure_json TEXT`, com CHECK `json_valid`, nula nas antigas (MF1).
   O status fica dentro do JSON: `sem_trilha`, `nao_medido`, `muda`, `continuo` ou `som_ate`. O `speech_end_us` não
   muda.
3. **Tabela nova `timeline_block_decisions`:**
   - colunas: `id`, `project_id`, `block_id`, `kind`
     (`fill_freeze` | `fill_black` | `not_speech_after` | `speech_checked`), `value_us`, `note`, `actor`,
     `actor_kind`, `created_at`, `superseded_at`;
   - **impressão dos insumos (MF4):** `result_id`, `result_revision`, `result_sha256`, `review_state`,
     `block_duration_us`, `clip_duration_us`, `measure_sha256`, `content_sha256`, `params_json`;
   - CHECKs: `value_us` só em `not_speech_after` e ≥ 0; nota obrigatória em `not_speech_after` e `speech_checked`;
   - nunca apaga: uma decisão nova supera a anterior;
   - índice `(project_id, block_id, superseded_at)`.
4. **`assembly_outputs`:** índice único **parcial** em `job_id`, só para as saídas novas com snapshot
   (`WHERE snapshot_sha256 IS NOT NULL AND job_id IS NOT NULL`), para o `register` idempotente (MF2). As linhas antigas
   ficam fora, porque podem repetir `job_id` (prévia salva de novo numa nova tentativa); o teste da migração confere
   que a 0034 não falha com elas.

Nenhuma linha antiga muda de valor. As colunas novas vão no fim (o `test_migracao_etapa2` confere a ordem).

## Mapa de arquivos

*Harmonizado com a execução (Tarefas 5–10, 05/10/2026).*

| Arquivo | Mudança | Responsabilidade |
|---|---|---|
| `backend/src/alterlife/storage/migrations/0034_montagem_autoral.sql` | criar | Contrato da migração |
| `backend/src/alterlife/production/audio_measure.py` | criar | `classify_sound` e `measure_sound -> SoundMeasure` (regras 1–6, na ordem); não muda `last_sound_us` |
| `backend/src/alterlife/production/flow.py` | modificar | A importação nova e “Medir o áudio de novo” gravam `speech_measure_json`; `speech_end_us` como hoje |
| `backend/src/alterlife/timeline/authored.py` | criar | Ramo autoral: duração, política, conflitos novos, emendas novas, decisões |
| `backend/src/alterlife/timeline/decisions.py` | criar | Ler e gravar `timeline_block_decisions` (superar, nunca apagar) |
| `backend/src/alterlife/timeline/snapshot.py` | criar | `assembly_snapshot(conn, ws, *, clips, duration_us, origin_kind, script_revision, junction_keys, audio_mode) -> tuple[str, dict]`, `snapshot_of(conn, ws, timeline, audio_mode)`, `provisional_blocks(doc)` |
| `backend/src/alterlife/timeline/service.py` | modificar | Desvia para o ramo autoral sem tocar no caminho com vídeo |
| `backend/src/alterlife/timeline/outputs.py` | modificar | Snapshot nas saídas, finalize com emendas, `export_eligibility`, prévia autoral desviada, CapCut autoral, download `video/mp4` do `final_mp4` |
| `backend/src/alterlife/timeline/final_export.py` | criar | Tarefa `render_final` em cinco passos (prepare, render, verify, publish, register), prévia autoral no mesmo padrão (prepare, render, register), `montage_mode`, limpeza de parciais órfãos |
| `backend/src/alterlife/timeline/jobs.py` | modificar | Registra `render_final` e desvia a prévia autoral para `final_export`; `housekeeping` (parciais órfãos) |
| `backend/src/alterlife/exports/ffmpeg.py` | modificar | `montage_args(profile)` (prévia = argumentos de antes), congelar quadro, `final_size`, `render_montage` com progresso, `verify_final`, `upscaled_results` |
| `backend/src/alterlife/exports/capcut.py` | modificar (pouco) | Obra autoral: sem áudio original, nota, LEIA-ME passos 2/4/5, rótulo “usar o áudio do clip” |
| `backend/src/alterlife/jobs/worker.py`, `jobs/service.py` | modificar | `Step.manual_resume`: tarefa toda manual (todos os passos do `render_final`, também entre um passo e outro) fica `interrupted` pedindo Retomar, com mensagem própria; `housekeeping` |
| `backend/src/alterlife/jobs/process.py`, `analysis/visual.py` | modificar | Achado do ensaio: no Windows, cada ferramenta entra no Job Object do estúdio (encerrar ao fechar) e não fica órfã |
| `backend/src/alterlife/domain/assembly.py` | modificar | Tipos novos (medição, decisões, snapshot, saída `final_mp4`, pedido de exportação) |
| `backend/src/alterlife/api/app.py` | modificar | Decisão por bloco, finalize com emendas, exportar MP4 final, medir o som de novo (`/api/flow-results/{id}/measure-sound`), autoria e tipo nas rotas |
| `backend/src/alterlife/mcp/server.py` | modificar | `get_assembly` (leitura) |
| `frontend/src/api/types.ts`, `client.ts` | modificar | Tipos e chamadas |
| `frontend/src/pages/production/AssemblySection.tsx`, `components/JobProgress.tsx`, `styles/project-pages.css` | modificar | Ramo autoral, decisões, emendas, MP4 final com progresso (passos do `render_final`), histórico |
| `backend/tests/test_migracao_0034.py`, `test_medicao_audio.py`, `test_montagem_autoral.py`, `test_saidas_snapshot.py`, `test_montagem_perfis.py`, `test_exportacao_final.py`, `test_previa_autoral.py`, `test_mcp_montagem.py`, `test_processo_orfao.py`; `frontend/tests/montagem-autoral.test.tsx` | criar | Testes nomeados abaixo |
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
- `test_0034_speech_measure_json_recusa_json_invalido_e_aceita_nulo`.
- `test_0034_decisoes_nunca_apagam`: superar grava `superseded_at`; a linha antiga continua.
- `test_0034_checks_das_decisoes`: `value_us` negativo ou num tipo errado e nota faltando são recusados.
- `test_0034_job_id_repetido_antigo_nao_quebra_e_novo_e_unico`: banco v33 com duas prévias do mesmo `job_id` migra;
  duas saídas novas com o mesmo `job_id` são recusadas.
- `test_0034_colunas_novas_no_fim` (mesmo cuidado do `test_migracao_etapa2`).

**Feito quando:** os testes de migração e os de `test_migracao_*` existentes passam. Commit.

### Tarefa 2: medição do áudio com o tipo (MF1)

**Interfaces:**
- **Produz:**
  - `SoundMeasure(version: int, status: Literal["sem_trilha","nao_medido","muda","continuo","som_ate"],
    end_us: int | None, reason: str | None, peak_db: float | None, p10_db: float | None, p90_db: float | None,
    threshold_db: float | None)`;
  - `classify_sound(db_values: list[float] | None, window_us: int, has_audio: bool, error: str | None) -> SoundMeasure`,
    que aplica as regras 1–6 do Contrato 2, na ordem, e chama `last_sound_us` **sem mudá-lo**;
  - `measure_sound(target: Path, settings: Settings, duration_us: int, has_audio: bool) -> SoundMeasure`.
- **Importação nova** e **“Medir o áudio de novo”** (`production/flow.py`): gravam só `speech_measure_json`. O
  `speech_end_us` continua sendo calculado e gravado como hoje na importação, e nunca é reescrito nas linhas antigas.

**Testes de unidade** (`classify_sound` com janelas em memória, sem mídia; resultado exato):
- `test_sem_trilha_vem_antes_de_tudo`: `has_audio=False` vira `sem_trilha`, mesmo com janelas.
- `test_erro_de_extracao_e_nao_medido_com_motivo`: `error="extract_failed"` vira `nao_medido`, `reason` igual.
- `test_silencio_digital_e_muda_e_nao_continuo`: 120 janelas no piso (−120 dB, p90−p10 = 0) viram `muda`.
- `test_som_constante_audivel_e_continuo`: 120 janelas a −20 dB viram `continuo`.
- `test_sinal_baixo_constante_e_continuo`: 120 janelas a −52 dB (acima de −60) viram `continuo`.
- `test_sinal_abaixo_de_menos_60_e_muda`: 120 janelas a −65 dB viram `muda` (limite documentado).
- `test_tom_com_pausas_e_som_ate_o_fim_do_ultimo_trecho`: 30 janelas no piso, 20 a −20 dB, 70 no piso: `som_ate`,
  com `end_us` = 2 500 000 (50 × 50 ms), igual a `last_sound_us` para a mesma lista.
- `test_tom_baixo_com_pausas_e_som_ate`: o mesmo desenho a −52 dB vira `som_ate` (limiar = p90 − 24).
- `test_so_estalos_isolados_e_muda_por_estalos`: 120 janelas alternadas (piso, −20 dB, piso, −20 dB…), nunca 2
  seguidas acima do limiar. Dá p90 = −20 dB e faixa de 100 dB, então chega à regra 6: `muda`, motivo `so_estalos`.
- `test_estalos_raros_sao_continuo`: um estalo a −20 dB a cada 10 janelas dá p90 no piso e faixa 0. Vira `continuo`
  (regra 4), e o teste fixa esse resultado como limite documentado.
- `test_reproduz_a_evidencia_da_revisao`: as entradas de `audio-em-memoria.json` (60 a −120 e 60 a −20 dB; tom com
  pausas) dão classes distintas e definidas.

**Testes com arquivo** (clipes sintéticos do FFmpeg, gerados no teste):
- `test_arquivo_sem_faixa_tom_com_pausa_silencio_e_ruido`: `sem_trilha`, `som_ate` (≈ fim do tom, ±50 ms), `muda`
  (`anullsrc`) e `continuo` (`anoisesrc` constante).
- `test_sem_ffmpeg_e_nao_medido`.

**Testes de legado:**
- `test_last_sound_us_inalterado`: as entradas dos testes de hoje (`test_fim_da_fala*`) dão os mesmos valores.
- `test_speech_end_us_das_linhas_antigas_nao_e_reescrito`: “Medir o áudio de novo” grava `speech_measure_json` e deixa
  `speech_end_us` igual.

**Commit.**

### Tarefa 3: linha do tempo da obra autoral

**Interfaces:**
- **Consome:** `timeline_duration_us(conn, project_id)` (`authored/origin.py`); `approved_results(...)`;
  `SoundMeasure`/`speech_measure_json` da Tarefa 2; `active_decisions(conn, project_id, current: dict[str,
  DecisionInputs]) -> dict[str, list[BlockDecision]]`, que devolve cada decisão como vigente ou histórica (com o
  motivo), comparando a impressão gravada com `DecisionInputs` de agora (MF4)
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
- **Validade das decisões (MF4)**, parametrizado: com uma decisão vigente de cada tipo, cada mudança abaixo deixa a
  decisão **histórica**, com o motivo, e o aviso ou conflito volta. Nada é apagado, e nada é reaplicado:
  - `test_decisao_perde_validade_ao_trocar_o_resultado`;
  - `test_decisao_perde_validade_ao_revisar_ou_aprovar_de_novo_o_mesmo_id` (`result_revision` ou `review_state`
    muda);
  - `test_decisao_perde_validade_se_o_arquivo_muda` (`result_sha256`);
  - `test_decisao_perde_validade_ao_mudar_a_duracao_do_bloco`;
  - `test_decisao_perde_validade_ao_mudar_a_medicao` (“Medir de novo” com outro `speech_measure_json`);
  - `test_decisao_perde_validade_ao_mudar_a_cena_ou_uma_fala_no_roteiro`.
- `test_retimed_puro_preserva_as_decisoes_locais`: a cena só muda de posição (outra cena antes dela foi alongada) e
  as decisões continuam válidas. Uma emenda nova, se surgir, pede confirmação própria.
- `test_limites_de_x_na_escrita`: X negativo, X maior que o clipe e X fora do passo de 10 ms (arredondado) são
  conferidos; `not_speech_after` sem nota e com medição `muda` é recusado (`decision_not_applicable`).
- `test_decisao_incompativel_e_recusada`: congelar num clipe que não é curto, ou com fala planejada depois do fim.
- `test_leitura_confere_os_limites_tambem`: uma linha gravada fora das regras (por SQL, simulando dado corrompido)
  aparece como inválida, não como vigente.
- **Preservação** (`test_montagem.py`, os 13 existentes sem mudança, mais):
  `test_linha_do_tempo_dos_projetos_com_video_igual_a_referencia_de_ouro`, comparando hash e lista de conflitos com a
  Tarefa 0, num banco de teste montado com o fixture `piloto`.

**Commit.**

### Tarefa 4: snapshot e validade das saídas

**Interfaces:**
- **Produz:**
  - `assembly_snapshot(conn, ws, timeline, audio_mode) -> tuple[str, dict]`;
  - `output_view(row, current_sha, current_speech_sha, current_snapshot=None)`: regra do snapshot se
    `snapshot_sha256` existir; senão, a de hoje (alcance do Contrato 3, regra 2);
  - `final_kind(row) -> Literal["marcacao_antiga", "marcacao_nova", "mp4"]`;
  - `export_eligibility(conn, ws, timeline, audio_mode) -> Eligibility(ok: bool, code: str | None, blockers:
    list[str])`, com as condições 1–4 do Contrato 3.
- **`finalize`,** em **todo** projeto: grava o snapshot e o modo de áudio. Na obra autoral, recebe
  `acknowledged_junctions: list[str]` e recusa se não for igual à lista atual (`junctions_not_confirmed`).

**Testes** (`test_saidas_snapshot.py`):
- `test_retirar_aprovacao_de_fala_desatualiza_o_final_autoral`.
- `test_trocar_politica_ordem_duracao_ou_decisao_desatualiza`, parametrizado.
- `test_marcar_final_exige_confirmar_as_emendas_novas`.
- **MF3, nos projetos com vídeo** (fixture `piloto`):
  - `test_marcacao_antiga_aparece_como_hoje_e_nao_libera_mp4`: linha `final` sem snapshot, aprovação de fala retirada
    depois. O rótulo antigo é preservado (regra de hoje), mas `export_eligibility` dá `final_mark_legacy` e não há
    arquivo.
  - `test_marcacao_nova_e_desatualizada_ao_retirar_aprovacao`: marcar de novo grava o snapshot; retirar a aprovação a
    deixa desatualizada, e a exportação é recusada (`stale_snapshot`).
  - `test_controle_sem_mudancas_libera_exportacao`: marcação nova sem mudança depois e elegibilidade `ok`.
  - `test_modo_de_audio_diferente_da_marcacao_e_recusado`.
  - `test_argumentos_e_hash_antigos_preservados_nao_liberam_operacao_nova`: o hash da linha do tempo é igual ao da
    referência de ouro e, mesmo assim, a marcação antiga não autoriza o MP4.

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
audio_mode)) -> PreviewStarted`.
- Chama `export_eligibility` (Tarefa 4) no pedido e de novo no `prepare`; recusa com `final_mark_legacy`, `not_final`,
  `stale_snapshot` ou `audio_mode_mismatch`.
- Rota `POST /api/projects/{project_id}/assembly/final-mp4`.
- O download usa `/api/assembly-outputs/{id}/file` com mime `video/mp4` para `final_mp4` e só serve linhas
  registradas.
- O handler tem os passos `prepare`, `render`, `verify`, `publish` e `register` (Contrato 5); `network_of` devolve
  verdadeiro para todos.

**Testes** (`test_exportacao_final.py`):
- `test_recusa_sem_final_marcado_com_marcacao_antiga_e_com_snapshot_velho`.
- `test_exporta_confere_e_registra_com_hash_tamanho_e_insumos_congelados`.
- **MF2, pedido e insumos:**
  - `test_trocar_resultado_antes_de_comecar_nao_gera_arquivo`: muda o resultado de um bloco entre o pedido e o
    `prepare`. Dá `stale_snapshot`, nenhum arquivo em `montagem/finais/` e nenhuma linha nova.
  - `test_trocar_politica_antes_de_comecar_nao_gera_arquivo`: o mesmo, com a política de áudio.
  - `test_mudanca_durante_o_render_vai_para_o_historico_com_os_insumos_usados`: muda uma decisão durante o `render`.
    O arquivo verificado é registrado com o `snapshot_sha256` **congelado**, com `changed_during_render = true`, e
    não é atual. O documento do snapshot no manifesto é o que foi renderizado.
  - `test_arquivo_trocado_no_disco_durante_o_render_falha_sem_arquivo` (`input_changed`).
  - `test_register_nunca_remonta`: sem a saída do `prepare`, o `register` falha pedindo Retomar e não chama o FFmpeg.
- **MF2, fronteiras de interrupção** (lease vencido + `reconcile` em cada ponto; depois **Retomar**):
  - `test_interrompido_em_qualquer_passo_pede_retomar_e_nao_repete_sozinho`;
  - `test_interrupcao_no_render_apaga_o_parcial_e_monta_de_novo_com_aviso`;
  - `test_interrupcao_entre_render_e_verify_reconfere_pelo_hash`;
  - `test_interrupcao_entre_verify_e_publish_so_renomeia`;
  - `test_interrupcao_depois_do_rename_e_antes_do_registro_registra_uma_vez` (idempotência pelo `job_id`);
  - `test_retomar_com_snapshot_mudado_da_stale_snapshot_sem_novo_arquivo`.
- **Arquivos e download:**
  - `test_parcial_nunca_listado_nem_baixado`;
  - `test_publicado_e_nao_registrado_nao_e_oferecido`;
  - `test_previa_incompleta_verificada_e_baixavel_e_parcial_interrompido_nao`;
  - `test_limpeza_nao_apaga_parcial_de_tarefa_interrompida_nem_publicado`.
- `test_cancelar_encerra_o_ffmpeg_apaga_o_parcial_e_nao_registra`.
- `test_falha_do_ffmpeg_ou_da_conferencia_nao_registra_saida`.
- `test_mesmo_pedido_reaproveita_e_pedido_diferente_espera_na_fila`.

**Commit.**

### Tarefa 7: prévia e CapCut da obra autoral

**Testes:**
- `test_previa_autoral_usa_o_audio_dos_clipes_e_rotulo`: volume diferente de silêncio no tom; silêncio onde a política
  é `mute`.
- `test_capcut_autoral_sem_audio_original_e_nota_e_confere_de_volta`.
- `test_previa_autoral_pedido_velho_e_recusado_sem_arquivo` (mesmo `prepare` do Contrato 5; MF2).
- `test_previa_autoral_mudanca_durante_vai_para_o_historico_com_os_insumos_usados`.
- `test_previa_dos_projetos_com_video_continua_como_hoje` (alcance do D-F2-4).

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
- `histórico com os rótulos atual, desatualizada, mudou durante a montagem, marcação anterior e prévia incompleta`.
- `decisão histórica mostra o motivo (clipe, duração, medição ou cena mudou) e pede decisão nova` (MF4).
- `medição mostra “som detectado até X s (energia; não reconhece fala)” e “trilha muda” separados` (MF1).
- `com marcação anterior, exportar mostra “marque como final de novo” em vez do botão` (MF3).
- `pedido recusado por montagem mudada explica e oferece pedir de novo, sem arquivo` (MF2).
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
| Exportação repetida em silêncio depois de reiniciar | Todos os passos de `render_final` pedem Retomar; teste de cada fronteira; `register` idempotente; ensaio real no Windows |
| A classificação do áudio confunde silêncio com som contínuo (MF1) | Ordem fixa das regras; silêncio por limite absoluto antes da dinâmica; testes com resultado exato |
| Um arquivo atribuído a um snapshot que não foi o renderizado (MF2) | Pedido velho recusado sem arquivo; insumos congelados no `prepare`; registro com o snapshot efetivamente usado |
| Uma marcação antiga autoriza um MP4 com aprovação retirada (MF3) | Elegibilidade conferida no pedido e no `prepare`; marcação antiga nunca libera exportação |
| Uma decisão reaplicada a outro clipe ou a outra duração (MF4) | Impressão dos insumos na decisão; conferida na leitura; mudança a deixa histórica |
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
| **MF1** ordem e limites determinísticos; legado intacto; nada de “reconhecer fala” | Contrato 2 (regras 1–6, `som_ate`); Tarefa 2 (testes com resultado exato e de legado) |
| **MF2** pedido velho recusado; insumos congelados; fronteiras de interrupção; sem render escondido; parcial nunca oferecido | Contrato 3 (regras 3–6); Contrato 5 (tabela de passos); Tarefas 6–7 |
| **MF3** marcação antiga × nova × MP4; elegibilidade revalidada; alcance do D-F2-4 | Contrato 3 (tabela e elegibilidade); D-F2-4; Tarefa 4 |
| **MF4** decisões presas aos insumos; históricas quando mudam; retimed preserva; limites de X | Contrato 1 (validade); migração (impressão); Tarefa 3 |
