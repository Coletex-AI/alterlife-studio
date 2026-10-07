# Avaliação audiovisual: régua, gabarito do piloto e ensaio cego dos leitores (registro do método)

**Tipo:** método transversal (P56), aplicado ao piloto autoral “O bolo da mãe”. **Estado:** plano aceito pelo
orquestrador com AV-1 a AV-5 (revisão 1); decisões D-1 a D-7 de Coletex registradas; entrega 2 em preparação.
**Última atualização:** 06/10/2026 (revisão 1 do plano).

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
| 4 | Prompts e esquema versionados | não iniciada | — | — | plano aprovado | — |
| 5 | Pacotes neutros, rodada E0 e teste de fuga | não iniciada | — | — | — | — |
| 6 | Rodadas locais (R1, R2, sintéticos) | não iniciada | — | — | D-1, D-6 | — |
| 7 | Rodadas autorizadas (R3 Gemini API, R4 Gemini 3.8 OMP) | não iniciada | — | — | D-2, D-3 | — |

## Prompts, ferramentas e skills

- **Nesta etapa:** nenhum prompt de leitor escrito ou executado; nenhuma chamada a modelo externo.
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

## Qualidade, falhas e correções

- **Conferido nesta etapa (só leitura):**
  - v35;
  - os 16 ids e SHA;
  - `28116cdf` e `2fa502d4` com o mesmo arquivo e SHA;
  - a existência dos arquivos de evidência citados no gabarito.
- **Correção durante a redação:** a evidência das mãos da C10 está em `refacao-c10-2026-10-06/medidas/`, não na pasta
  de revisão. Corrigido antes do commit.
- **Limite:** os tempos do gabarito são os dos quadros de evidência existentes, e não marcam o início dos defeitos.

## Continuidade e retomada

**Ponto de retomada:** revisão deste plano pelo orquestrador (e pelo Codex, quando tiver cota), e as decisões D-1 a
D-7 de Coletex. Depois, a seção 6 do plano, passos 1 a 8.

Nada no piloto foi alterado:
- aprovações e ressalvas preservadas;
- C10 `2fa502d4` continua sem decisão;
- C01, C06, C11 e C12 seguem provisórias;
- 132 créditos conservadores.

## Autorização

- Esta etapa: só plano e commit documental local.
- Sem implementação, chamada de API, geração, Flow, gasto ou push.
- Rodadas R1 a R4 e casos sintéticos dependem das decisões listadas.
