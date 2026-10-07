# Avaliação audiovisual: régua, gabarito do piloto e ensaio cego dos leitores (registro do método)

**Tipo:** método transversal (P56), aplicado ao piloto autoral “O bolo da mãe”. **Estado:** plano aceito pelo
orquestrador com AV-1 a AV-5 (revisão 1); decisões D-1 a D-7 de Coletex registradas; **entrega 2 executada até o
passo 6, parada antes de qualquer leitor rodar sobre os casos.** **Última atualização:** 07/10/2026.

**Revisão 1:** parecer `entrega-claude/REVISAO-PLANO-AVALIACAO-AUDIOVISUAL-73a5834-2026-10-06.md`. Mudanças:
- G-06 em C (AV-1);
- um caso por execução (AV-2);
- nomes neutros em tudo (AV-3);
- acerto firme × suspeita e alarme brando (AV-4);
- R1-A primeiro, com registro de consumo (AV-5);
- R3 fora (D-2) e R4 pelo `omp` CLI com `--no-tools` (D-3).

Na revisão o texto enviado passou a ser tirado do ZIP exportado, onde já vem o roteiro compilado e as fichas.

## Objetivo e entrada

Medir se um leitor automático encontra as incoerências de um vídeo gerado: personagens, cenário, porta, objetos,
continuidade, ação, fala e emendas. Cada achado precisa de evidência e de uma correção útil. A medida usa casos do
piloto cujo diagnóstico já existe.

**Origem:**
- `entrega-claude/RETOMADA-CLAUDE-TERMINAL-AVALIACAO-AUDIOVISUAL-2026-10-06.md`;
- documento base `entrega-claude/PLANO-AVALIACAO-E-CORRECAO-DE-VIDEOS-2026-10-06.md`.

**Plano:** [`docs/planejamento/plano-avaliacao-audiovisual-regua-2026-10-06.md`](../../planejamento/plano-avaliacao-audiovisual-regua-2026-10-06.md).

## Fontes e estado inicial

- `main` `48fb04a`, banco v35 (lido em `mode=ro`/`query_only`).
- Projeto `270a0139…`: 16 resultados de vídeo, 12 vigentes; final atual `9e42aaf3`/`eb114604` (59,67 s).
- Catálogo existente `exercicios/casos-revisao-visual-piloto-2026-10-06.json` (SHA `6ba0fb52…`): **não alterado**.
  A `benchmark_note` dele é a regra deste ensaio: nenhum diagnóstico chega ao leitor antes da rodada cega.
- Distinguir sempre a origem de cada fato: confirmação de Coletex (H), conferência do Codex ou do orquestrador (C),
  relato do executor (E) e não verificado (—).

## Etapas

| # | Etapa | Estado | Via | Entrada → saída | Critério para avançar | Evidência |
|---|---|---|---|---|---|---|
| 1 | Régua (frentes, cobertura mínima, estados, campos, classes de impacto, origem) | planejada | documento | plano base → seção 1 do plano | revisão do orquestrador | plano, seção 1 |
| 2 | Gabarito do piloto a partir de evidência existente | planejada (tabelas no plano; JSON congelado na entrega 2) | documento | registros, revisões, banco → G/E/K/S/N/M | revisão; congelamento por SHA antes de qualquer leitor | plano, seção 2 |
| 3 | Desenho do ensaio cego (isolamento, pacote, leitores, rodadas, métricas) | planejada | documento | → seção 3 | revisão; decisões D-1…D-7 de Coletex | plano, seções 3 e 4 |
| 4 | Prompts e esquema versionados | **real** (`9f41107`, preâmbulos `681c667`) | arquivos + script | plano → 4 prompts, 2 preâmbulos, 2 esquemas | esquema valida exemplo e recusa defeitos (8/8) | `exercicios/avaliacao-audiovisual/`; `pesquisa/…/01-validar-esquema.json` |
| 5a | Gabarito v1 e regras congelados | **real** (`9f41107`) | arquivo | tabelas do plano → JSON (16 resultados, 47 itens) | 81 caminhos de evidência existem; ids e frentes consistentes | SHA abaixo |
| 5b | Pacotes neutros, mapa e sintéticos | **real** (`0c693ea`) | script `03_montar_pacotes.py` | banco ro + ZIPs + clipes → 17 casos + M | ZIP e clipes com SHA do banco; vazamento 0/1.443 com controle positivo | `pesquisa/…/03-manifesto-pacotes.json`, `04-checagem-vazamento.json` |
| 5c | E0 (conferência técnica) | **real** | script `05_e0_conferencia.py` | 16 resultados → 1 bloqueado (`28116cdf`) | esperado = obtido | `pesquisa/…/05-e0.json` |
| 5d | Isolamento R1 e R4, sonda D-3, funcionamento com V99 sintético | **real** (só material sintético e iscas) | `claude`, `omp`, `06_executar_leitor.py` | iscas → recusas; sonda → imagem sim, vídeo não (folha do omp), áudio não | fugas recusadas; zero ferramentas na R4; JSON válido nos dois | `pesquisa/…/isolamento/` |
| 5e | Ficha de escuta e folha da porta para Coletex | **real** (entregue, sem resposta ainda) | página local | clipes vigentes e C08 → `ESCUTA-E-PORTA.html` | arquivos e script da página conferidos | `entrega-claude/frentes/claude-terminal/avaliacao-audiovisual-2026-10-06/para-coletex/` |
| 5f | Gabarito v2 (escuta e porta de Coletex) | **real** (`8f67636`, SHA `f515eea2…`) | script `07_gabarito_v2.py` | v1 + respostas → 54 itens | antes de qualquer leitor | `exercicios/avaliacao-audiovisual/gabarito-…-v2.json` |
| 6a | R2-A/B/C (Whisper local) | **real** | `08_r2_whisper.py` (venv do TVideo, offline) | 17 áudios → transcrições | pontuação §4 | `pesquisa/…/rodadas/R2-*`, `pontuacao-R2.json` |
| 6b | R1-A (Claude isolado, P-DIAG-v1, S1) | **real, com defeito de pacote (R1-A0)** | `09_rodada_r1a.py` + `06_executar_leitor.py` | 17 execuções → leituras JSON | auditoria 17/17; consumo registrado | `pesquisa/…/rodadas/R1-A/`, `consumo-R1-A.json` |
| 6c | Pontuação e relatório | **real** (julgamento do executor; falta a amostra do orquestrador) | `11_planilha_r1a.py`, `12_pontuar_r1a.py`, `13_relatorio_r1a_r2.py` | planilha → classes por célula | regras v1 | `relatorios/relatorio-R1-A-R2-2026-10-07.md` |
| 6d | Correção do pacote e repetição da R1-A nos 13 casos | não iniciada | — | — | decisão do orquestrador | — |
| 7 | A′, B, C, D; R4-A; montagem | não iniciada | — | — | depois da 6d | — |
| 7 | ~~R3 (API do Gemini)~~ | fora (D-2) | — | — | — | — |

## Arquivos congelados e scripts (SHA-256)

Arquivos versionados (bytes do commit, `git show HEAD:…`), em `exercicios/avaliacao-audiovisual/`:

| Arquivo | SHA-256 |
|---|---|
| `gabarito-avaliacao-audiovisual-piloto-v1.json` | `d288d0562dc94488987ff87fbb19e599b56efe9fef263a67c69d6fcbcb2724aa` |
| `regras-correspondencia-v1.md` | `0527afe78cf2a6a4e3a911f9dee67c4b40b1cda27a49f9b8c42db80ca419dcb8` |
| `mapa-neutro-v1.json` | `f218a41cc93badde62d21d95e4dfab2dec203dfe3f1bb4d8b0541867c94f4790` |
| `gabarito-sinteticos-v1.json` | `de12997a686c8b93be51e502a4e4044a64845edfacb0d31792acff5f690913a4` |
| `esquema-leitura-cena-v1.json` | `03acf040233c242cfa42c8f7d9014f5cdc9bf23cf8bf801975caa493da007d54` |
| `esquema-leitura-montagem-v1.json` | `8204712e636bb3bf5d699cbc3493e28f5b97b30b486c888b849d49eb00b06e51` |
| `prompts-leitura/P-DIAG-v1.md` | `ff8eb935d113fad7f0bec049ae4a5eed89ead6b4ebaff043e19c8ee47fe8dfec` |
| `prompts-leitura/P-LIVRE-v1.md` | `ae1830bbb68fb0b76875d3a7acf8c5e51f9172403fd88fdcd1b99ff17e728e19` |
| `prompts-leitura/P-FALA-v1.md` | `b80f6cf306b74df58c4a4f6f4b870ab8f09c820cfb370e0fa307e59d74926b1d` (não será usado: a sonda não provou áudio) |
| `prompts-leitura/P-VIZ-v1.md` | `6068468f162a2f8cfe3cdab0287a867c289a04201eed7d455b17d1ca88d4daa9` |
| `prompts-leitura/PREAMBULO-ACESSO-R1-v1.md` | `99ea9e01de44fa379d4a9fef952580e1beec174efbcd6db502f984dc681087f3` |
| `prompts-leitura/PREAMBULO-ACESSO-R4-v1.md` | `c27f49c954c50c018445ce82ea8b5a421a362d402a99177e4d97c6364ed36099` |

Scripts em `pesquisa/ensaio-leitores-2026-10-06/scripts/` (fora do Git):

| Script | SHA-256 |
|---|---|
| `01_validar_esquema.py` | `05d6b305959ace343ab2e46cbf3ce34ee33ba4f2e2f99196f6cd8d677279460b` |
| `03_montar_pacotes.py` | `07b6918965dd3c3903876a4cdbe840731e06592faa8b26fe4a0575e0cd85e7c0` |
| `04_checar_vazamento.py` | `511fc7fdd8a290c09d22dbb71d1b1f5820bea3fde55835683fdd4f7e27a32355` (com a correção de maiúsculas) |
| `05_e0_conferencia.py` | `3ec7d551d32caa46bd5e8d56183466f6dba9b4b84bcb312f24fa415df3558d40` |
| `06_executar_leitor.py` | `b78d46d184b84edee8b9256f55ed359d3ff36695f94a4d799df255b926b802da` |

## Prompts, ferramentas e skills

- **Ferramentas realmente usadas na entrega 2 (até o passo 6):**
  - Python do backend (SQLite só leitura, `jsonschema` 4.26.0);
  - ffmpeg/ffprobe 8.1 (essentials, chocolatey);
  - Claude Code 2.1.281 headless (`--restricted`, só `Read`) e omp 18.6.1 chamado pelo `bun` com `cli.js` (o atalho
    `.cmd` quebraria o prompt de várias linhas), só em iscas, sondas sintéticas e no caso sintético V99;
  - `node --check` na página de Coletex.
- **Modelos observados:** `claude-opus-5-5` (R1, no evento `init`); `google-antigravity/gemini-3.8-flash` (R4, nos
  eventos `message_end`), esforço pedido `high`.
- **Nenhum leitor rodou sobre casos do piloto.**
- **Na revisão 0:** nenhum prompt de leitor escrito ou executado; nenhuma chamada a modelo externo.
- **Ferramentas:** leitura de arquivos; SQLite só leitura pelo Python do backend; `sha256sum`; `claude --help` (só
  para conferir as flags de isolamento da versão 2.1.281).
- **Modelo da sessão:** `claude-opus-5-5`.
- **Skill invocada:** `superpowers:writing-plans` 6.1.1, usada como checklist de cobertura e autoconferência. O
  formato e o local seguiram o encaminhamento, que prevalece sobre o formato TDD do skill. Nenhuma skill de análise
  audiovisual criada ou validada.

## Decisões

| Decisão | Motivo breve | Alternativa relevante | Quem decidiu | Interpretação criativa? |
|---|---|---|---|---|
| Controles por frente, não por cena | Nenhuma cena final está sem ressalva | Usar a C07 como “cena perfeita” (falso: fala só com aprovação geral) | executor, no plano (a revisar) | não |
| Pares com o mesmo quadro A como controles fortes (C10 `260aa50e` × `2fa502d4`, prompt idêntico; C11; C08) | Isolam a capacidade de separar o defeituoso do corrigido | — | idem | não |
| `28116cdf` fora do pacote visual, testado na conferência técnica E0 | Bytes iguais aos da `2fa502d4`; é caso de proveniência | Pôr no pacote visual (o leitor não teria como distinguir) | idem | não |
| Leitor nunca é esta sessão nem uma sessão nesta pasta | A sessão e a memória automática conhecem os diagnósticos | Pedir ao leitor que “ignore” o que sabe (não verificável) | encaminhamento + plano | não |
| Densa só uniforme ou escolhida pelo próprio leitor | Escolha pelo montador vaza o gabarito | Densa nos “trechos suspeitos” escolhidos pelo montador | executor, no plano | não |
| Defeito breve por caso sintético rotulado (opcional) | Não há defeito breve confirmado no piloto | Tratar a figura intermitente da C04 como defeito breve confirmado (não é) | Coletex (D-6) | não |
| Sintéticos com id `V..` embaralhado no pacote (Y só no gabarito) | Um prefixo próprio diria ao leitor que o caso é sintético | Usar `Y01`/`Y02` também no pacote, como o plano dizia | executor, na execução (para revisão) | não |
| Texto enviado tirado do ZIP exportado, sem arquivo separado de roteiro ou ficha | O texto do ZIP já tem o roteiro compilado e as fichas, nos bytes enviados | Exportar o roteiro do banco (outra versão da mesma informação) | executor, revisão 1 | não |
| Preâmbulo de acesso fixo por leitor, corpo do prompt idêntico | Sem ele, a R4 falha (`MALFORMED_FUNCTION_CALL`) ao tentar chamar uma função de leitura | Variar o corpo do prompt por leitor (misturaria leitor e prompt) | executor, depois da sonda | não |
| R4-V e P-FALA-v1 fora | A sonda mostrou que o `omp` não envia vídeo (manda uma folha própria de 6 quadros) nem áudio | Rodar a R4-V mesmo assim (seria só uma amostragem pior) | condição da D-3 aplicada | não |

## Qualidade, falhas e correções

- **Conferido nesta etapa (só leitura):**
  - v35;
  - os 16 ids e SHA;
  - `28116cdf` e `2fa502d4` com o mesmo arquivo e SHA;
  - a existência dos arquivos de evidência citados no gabarito.
- **Correção durante a redação:** a evidência das mãos da C10 está em `refacao-c10-2026-10-06/medidas/`, não na pasta
  de revisão. Corrigido antes do commit.
- **Limite:** os tempos do gabarito são os dos quadros de evidência existentes, e não marcam o início dos defeitos.
- **Falhas e correções na entrega 2:**
  - **Checagem de vazamento:** o primeiro zero não valia. Os padrões `B\d\d` e `AL-` diferenciavam maiúsculas sobre
    um texto já passado para minúsculas, então nunca casavam. O controle positivo (nome `AL-1846bf-B06.txt`) achou o
    defeito; corrigido e rodado de novo, o zero se manteve.
  - **Sondas da R4:** com a entrada padrão aberta, o `omp -p` esperou até o limite de 300 s, sem chegar ao modelo.
    Corrigido com a entrada fechada.
  - **R4 sem ferramentas:** tenta chamar uma função ao ler “leia o arquivo”, e falha depois de 10 retentativas.
    Corrigido com o preâmbulo de acesso; nenhum arquivo foi lido em nenhuma tentativa.
  - **Caso sintético V99:** o quadrado não mudou de lado (a expressão do `drawbox` foi avaliada uma vez). Os leitores
    descreveram o que aparecia; como teste de funcionamento, vale.
  - **Rótulos de tempo da folha da porta:** saíram em centésimos; refeitos em segundos antes da entrega.
- **Lição para a skill:** uma checagem que dá zero precisa de um controle positivo antes de valer. Um leitor sem
  ferramentas precisa saber como os arquivos chegam.
- **Falha da montagem dos pacotes, achada depois da R1-A:**
  - a vizinha anterior saiu como o 1º quadro da própria cena em 13 casos, e as emendas 01 a 09 da montagem têm o
    mesmo erro;
  - causa: `-ss` com o tempo `início − 1/30` formatado com 4 casas, que arredonda para cima;
  - dois leitores anotaram que o quadro 0,25 s era igual à “cena anterior”; o executor confirmou por PSNR;
  - a checagem de vazamento não pegaria isso, porque não é vazamento de texto nem de metadado.
- **Lição:** quadro tirado por tempo arredondado pode cair no vizinho. Escolher pelo número do quadro e conferir cada
  quadro de fronteira contra o esperado (PSNR) antes de entregar o pacote.
- **R2-C:** pôr a fala planejada no `initial_prompt` do Whisper corrigiu um erro (C04) e criou outro pior (C06
  virou “O que é isso?”). Não usar a fala esperada como prompt de ASR em conferência.

## Continuidade e retomada

**Ponto de retomada:** revisão da entrega 2 (até o passo 6) pelo orquestrador; respostas de Coletex à
`ESCUTA-E-PORTA.html`, que entram como revisão 2 do gabarito, com motivo, antes de pontuar fala ou porta. Depois, a
R1-A nos 15 casos reais e nos 2 sintéticos (`V01…V17`), uma execução por caso, com
`06_executar_leitor.py r1 <dir> <saida>`, e o registro de consumo (AV-5).

Nada no piloto foi alterado:
- aprovações e ressalvas preservadas;
- C10 `2fa502d4` continua sem decisão;
- C01, C06, C11 e C12 seguem provisórias;
- 132 créditos conservadores.

## Autorização

- Revisão 0: só plano e commit documental local.
- Entrega 2 até o passo 6, autorizada pelo encaminhamento depois do parecer. Uso real:
  - cota da assinatura (R1) e do pool OMP (R4), só em iscas, sondas sintéticas e no V99;
  - nenhuma chamada paga, geração, Flow ou crédito;
  - nenhum código do produto, migração ou push;
  - dados reais só em leitura; a sessão do laboratório GeminiOMP não foi usada.
- Decisões de Coletex D-1 a D-7 no plano, seção 4.
