# Novela — adaptação “frutas” — registro do método (reconstruído)

**Tipo:** por referência. Adaptação de uma novela de origem (`exemplo-novela.mp4`) para personagens-fruta.

**Estado:** em pausa desde 04/10/2026. Estão preparadas as 41 cenas, entregue o piloto 06–08, aplicadas as fichas
dramáticas, e o estudo D3 está só no documento.

**Última atualização:** 05/10/2026.

**Tudo aqui é reconstruído de registro**, anterior ao início da captura do método. Cada linha cita a fonte. O que as
fontes não dizem está como “não registrado”.

## Objetivo e entrada

- **Objetivo:** adaptar a novela inteira mantendo o áudio original, decisão de Coletex, com elenco e visual próprios.
- **Briefing e direções:** em `pacote/` e nas direções de `entrega-claude/`. Aqui não estão listadas uma a uma.
- **Fonte geral:** `docs/STATUS.md`, seções de 02 a 04/10.

## Etapas

| # | Etapa | Estado | Via | Evidência |
|---|---|---|---|---|
| 1 | Importação, análise, blocos, falas, frames | real | interface | STATUS, etapas 2–3 (01–02/10) |
| 2 | Leitura narrativa (História) e Biblioteca a partir da leitura | real | MCP e pacote de análise | STATUS, “Rodada 2” e entregas 2.1–2.4; `pesquisa/leitura-novela/` |
| 3 | Teste às cegas do pacote de análise | real, com correções | pacote sem MCP | STATUS, “Teste às cegas da 2.3”; `pesquisa/teste-as-cegas/` |
| 4 | Piloto 06–08 no Flow real e montagem 720p | real, entregue; aprovações do **agente**, com a autonomia dada | fila + extensão .19; montagem por script | `entrega-piloto-06-08/LEIA-ME.md`; `pesquisa/piloto-06-08/` |
| 5 | Novela inteira preparada (41 cenas lidas e aceitas, 38 roteiros aprovados em conjunto) | real; vídeos parados a pedido | MCP, scripts e interface | STATUS, “Novela inteira”; `pesquisa/novela-inteira/` |
| 6 | Aprendizados (20) | documento | — | `docs/planejamento/aprendizados-novela-inteira-2026-10-04.md` |
| 7 | Pesquisa de métodos de roteiro | documento | estudo | `pesquisa/roteiro-metodos-2026-10-04/` |
| 8 | Ficha dramática (D2): seis fichas | real no principal (v32) | ramo + cópia 8797, propostas pelo MCP, aprovação de Coletex, aplicação com backup | `pesquisa/ficha-dramatica-2026-10-04/`; `docs/planejamento/aplicacao-ficha-dramatica-ao-principal-2026-10-04.md`; `50d5014` |
| 9 | Divisão em partes (D3): recomenda 5 | só documento | leitura por GET | `docs/planejamento/estudo-partes-d3-2026-10-04.md`; `pesquisa/partes-d3-2026-10-04/` |

## Prompts, ferramentas e skills

- **Textos enviados ao Flow:** os exatos estão em `entrega-piloto-06-08/cenas/cena-NN/texto-*.txt`, tirados dos
  pacotes exportados.
  - Regra: o texto do Flow sai só do pacote, sem paráfrase.
  - Ressalva da cena 07: o quadro inicial foi corrigido por Coletex no Flow depois da tentativa 1. O pedido de
    correção está no LEIA-ME.
- **Modelos do Flow no piloto:**
  - Nano Banana Pro para os quadros;
  - Omni 1.1 Flash, Frames, 720p, 10 s, para os vídeos.
  - Esses são os rótulos registrados na entrega.
- **Instruções do pacote de análise da leitura:** `pesquisa/leitura-novela/pacote-23/extraido/INSTRUCOES-PARA-O-CLAUDE.md`.
- **Fichas dramáticas:** o conteúdo proposto está em `pesquisa/ficha-dramatica-2026-10-04/propostas-pelo-mcp.json` e
  nas revisões 2 e 3. Não houve prompt para outro modelo: Claude escreveu e enviou pelo MCP.
- **Skills invocadas** em qualquer etapa: **não registrado**.
  - A pesquisa de 04/10 **avaliou** skills (correspondência instrução ↔ comportamento ↔ evidência em
    `01-ESTUDO.md`).
  - Avaliar não é usar.
- **Modelo de Claude nas sessões:** não registrado nos documentos.

## Decisões (amostra com fonte)

| Decisão | Quem | Fonte |
|---|---|---|
| Áudio original na montagem; nenhuma voz gerada | Coletex | LEIA-ME do piloto |
| Autonomia para completar o piloto, aprovando como agente | Coletex (delegação) | STATUS, piloto 06–08 |
| Glossário com 37 trocas; o áudio continua dizendo “rosa” | Coletex | STATUS, novela inteira |
| Parar os vídeos (“gera 1 pelo menos, quero dormir”) | Coletex | STATUS, novela inteira |
| Seis fichas aprovadas (cinco na rev. 2, Mãe na rev. 3) | Coletex | `ea9c348`; `aprovacoes-registradas.json` |

## Qualidade, falhas e correções (amostra)

- **Cenário muda entre as cenas 06, 07 e 08:** o “Onde” de cada cena vem da leitura do original. Pede continuidade de
  cenário, que está nos aprendizados com prioridade A.
- **Fala e sincronia labial não conferidas no piloto:** os vídeos foram gerados sem a fala original.
- **Cena 01 recusada pelo Flow** por política de menores (bebês), sem cobrança. Está nos aprendizados.
- **Extensão:** versões .11 a .21 corrigiram envio, download e fila. Cada falha e correção está no STATUS.

## Continuidade e retomada

- **Para retomar a novela:** quadros e vídeos das cenas 04–05 e 10–41, sem bebês primeiro, ~390 créditos estimados
  (STATUS). Está **pausada**: os vídeos foram parados a pedido de Coletex, e o trabalho atual é o piloto autoral.
- **Ponto aberto do D3:** S5 (Amora) aparece descrita de forma errada nas cenas 40–41.

## Autorização

- **Fechado:** o piloto 06–08 e a aplicação das fichas tiveram autorização própria (STATUS).
- **Sem autorização:** retomar a geração da novela.
