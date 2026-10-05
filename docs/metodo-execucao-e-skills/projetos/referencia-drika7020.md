# Referência drika7020 — leitura com evidências — registro do método

**Tipo:** por referência (leitura de um vídeo de terceiros, como repertório do piloto autoral).

**Estado:** leitura proposta pelo MCP e **pendente** (R-1). Há dois ensaios de outros executores (Antigravity, só
imagens; Gemini, vídeo pela API), guardados sem conferência independente.

**Última atualização:** 05/10/2026. Esta é uma reconstrução a partir dos registros citados.

## Objetivo e entrada

- **Objetivo:** ler a construção de uma novelinha curta de referência (personagens, ações, falas, ritmo) para
  aprender métodos, sem copiar o conteúdo, e propor um piloto autoral.
- **Fonte do pedido:** `entrega-claude/referencia-drika7020-2026-10-04/` e o documento
  `docs/planejamento/referencia-drika7020-e-piloto-autoral-2026-10-05.md`.
- O briefing completo dessa direção **não foi relido** nesta reconstrução.

## Fontes e estado inicial

- **Projeto:** “Referência — drika7020 — piloto curto” (`9f5f5dc1-9ba8-4df7-93be-ebf752f7cafc`), importado pelo
  **Codex pela interface**.
  - Vídeo: 95,97 s, 576×1024, 30 fps.
  - Análise do estúdio: 20 blocos sugeridos, 38 segmentos da transcrição automática (whisper base) e 108 frames.
- **Pacote de análise L-5eade3:** 105 frames, com cópias em `pesquisa/referencia-drika7020-2026-10-04/pacote/` e em
  `entrega-claude/referencia-drika7020-2026-10-04/analise-referencia-drika7020-piloto-curto-L-5eade3/`.
- **Natureza do material:** o vídeo é original de terceiros. A transcrição é automática, com erros prováveis. Os frames
  são observação. Tudo o que Claude escreveu é proposta.

## Etapas (reconstruídas dos scripts e do documento)

| # | Etapa | Estado | Via | Entrada → saída | Evidência |
|---|---|---|---|---|---|
| 1 | Importar e analisar o vídeo | real (no principal) | interface (Codex) | link → projeto, blocos, falas, frames | documento §0 |
| 2 | Folhas de contato dos 105 frames | real | script | pacote → `folhas/folha-01..05.jpg` | `01-folhas-de-contato.py` |
| 3 | 2ª transcrição independente | real | script | áudio do projeto → JSON | `02-segunda-transcricao.py` (faster-whisper base, pt, VAD, palavras, beam 5, sem condicionar) |
| 4 | 3ª transcrição com modelo maior | real | script | áudio → JSON | `03-transcricao-small.py` (faster-whisper small, baixado do Hugging Face) |
| 5 | Leitura narrativa proposta | real, **pendente** | MCP em processo, apontado para o principal | 66 frames recebidos por `get_frame` na mesma sessão → proposta `eb442242-e481-45da-a2a3-18a1e2a5594f` (20 cenas, 47 ligações de fala) | `04-propor-leitura-pelo-mcp.py`; `leitura-proposta-pelo-mcp.json` (sha256 `df657864…`) |
| 6 | Piloto autoral derivado | proposta | documento | ver `obra-autoral-piloto.md` | `09b3a89`, `15aabe2` |
| 7 | Ensaio Antigravity, só imagens | resposta incompleta guardada | Antigravity (por Coletex) | frames do pacote → relatório | ver abaixo |
| 8 | Ensaio Gemini, vídeo pela API | saída guardada | Colab + API Gemini (por Coletex) | MP4 → relatório | ver abaixo |
| 9 | Decisão sobre a leitura (R-1) | não iniciada | página História (Coletex) | — | — |

## Prompts, ferramentas e skills

- **Instruções que o estúdio deu a Claude:** `pacote/INSTRUCOES-PARA-O-CLAUDE.md`, sha256 `13c972b2…`, gerado pelo
  pacote de análise.
  - Define as bases `observado`, `dito`, `inferido` e `proposto`.
  - Regra 2: “uma imagem não prova movimento, parentesco nem quem fala”.
- **Prompt de Claude para outro modelo:** nenhum. A leitura foi escrita por Claude e enviada pelo MCP.
- **Modelo de Claude naquela sessão:** não registrado no documento.
- **Skills invocadas:** não registrado.
- **Escuta:** Claude não ouve áudio. As falas foram conferidas por três transcrições automáticas, e os locutores
  atribuídos pela boca aberta nos frames e pelo contexto (`inferido`).

## Outros executores (para comparação; nenhum conferido nos frames ou no áudio)

### Antigravity, leitura só por imagens

- **Cópia preservada:** `entrega-claude/metodo-skills-2026-10-05/relatorio-antigravity-frames.txt` (sha256
  `ef1166e1…`).
- **Prompt usado, modelo efetivo e configuração:** **não registrados**.
- **Frames vistos:** o trecho guardado do registro de execução mostra 17 visualizações, uma por bloco (C04–C20), de 105
  frames. C01–C03 aparecem no relatório sem visualização no trecho guardado. Isso não prova que não foram vistos, porque o
  registro pode estar incompleto. A cobertura real é **desconhecida**.
- **A primeira resposta foi interrompida** por um filtro de conteúdo do provedor. A causa específica não está
  comprovada. A segunda resposta se diz “puramente descritiva”, mas mantém interpretações (ver o exercício E1).
- **Avaliação e plano de melhoria:** `../exercicios/E1-leitura-por-frame-drika7020.md`.

### Gemini, vídeo e áudio pela API

- **Avaliação:** `entrega-claude/AVALIACAO-LEITURA-VIDEO-GEMINI-2026-10-05.md`.
- **Plano:** `entrega-claude/PLANO-INVESTIGACAO-LEITURA-AUDIOVISUAL-2026-10-05.md`.
- **Cópia do notebook:** `entrega-claude/leitura-gemini-colab-2026-10-05/notebook-leitura.ipynb`, sha256
  `04334a9f…`. O prompt está na célula 7 (cinco tópicos: estilo, personagens, cenário, “transcrição fiel”, enredo).
- **Modelo:** o código pede `gemini-3.5-flash`, mas a saída guardada não identifica o modelo que a produziu. Não há
  esquema, temperatura nem amostragem configurados.
- **Divergências abertas com as transcrições:** “Liz”/“Alice”, “Irmã”/“Mana”. Não são correções confirmadas.

## Decisões

| Decisão | Motivo | Quem |
|---|---|---|
| Registrar a leitura como **proposta** pelo MCP, sem aceitar | a decisão é de Coletex | Claude, pelas regras do estúdio |
| Conferir as falas com 2ª e 3ª transcrições, em vez de afirmar “fiel” | não há escuta humana | Claude |
| Locutor por boca aberta e contexto, marcado `inferido` | a imagem não prova quem fala | Claude (regra 2 das instruções) |

## Qualidade, falhas e correções

- **Aviso do estúdio na proposta:** na cena 03, a aparência da tia cita um frame da cena 05. A descrição está certa,
  mas o frame é de fora do bloco. **Sem correção registrada.** A proposta segue pendente como está.
- Os frames de outro plano das cenas 02, 12 e 19 não foram usados (documento §1).

## Continuidade e retomada

**Ponto de retomada:**
1. Coletex decide R-1 (página História).
2. O exercício E1 pode ser preparado em paralelo, só com materiais existentes.
3. Comparações com a leitura audiovisual seguem o plano da investigação e não exigem chamada nova agora.

## Autorização

- **Feito:** leitura e proposta. Nada foi aprovado ou aplicado.
- **Sem autorização para:**
  - novas chamadas à API;
  - geração;
  - Flow;
  - aceitar a leitura.
