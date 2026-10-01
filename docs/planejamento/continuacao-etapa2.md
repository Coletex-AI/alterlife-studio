# Continuação da etapa 2 — biblioteca e prompts revisáveis

> **Concluído em 01/10/2026 (14h50)** na branch `claude/determined-hopper-cx0yy3` (avanço direto de `abbb6f5`):
> E2E da etapa 2 (`frontend/e2e/fluxo-etapa2.spec.ts`), conferência visual, correções, `OPERACAO.md`, `README.md` e
> STATUS. Resultado, números e o que falta validar no Windows: [`docs/STATUS.md`](../STATUS.md), seção "Etapa 2 —
> entrega". Desvio do roteiro abaixo: o arquivo do E2E se chama `fluxo-etapa2.spec.ts` (e não `etapa2.spec.ts`) para
> rodar depois de `fluxo-critico.spec.ts`, que precisa começar com o estúdio vazio (o Playwright segue a ordem
> alfabética, com um servidor só).

Plano de retomada escrito em 01/10/2026 (14h15, horário de Brasília), quando a sessão foi interrompida a pedido do
usuário para continuar no Claude Code na nuvem. Branch: `claude/brave-fermat-zuqffm`. Requisitos da etapa 2:
[`continuidade-2026-10-01.md`](continuidade-2026-10-01.md), seção "Etapa 2".

## Como retomar (primeiros minutos)

```bash
git fetch origin claude/brave-fermat-zuqffm && git checkout claude/brave-fermat-zuqffm
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.lock && .venv/bin/pip install -e . --no-deps
.venv/bin/pytest -q            # esperado: 268 passed, 35 skipped (PowerShell/cmd.exe ausentes no Linux)
.venv/bin/ruff check . && .venv/bin/ruff format --check .
cd ../frontend && npm ci && npm run check   # typecheck + 66 testes vitest + build
npx playwright test            # E2E da etapa 1: 2 passed (navegadores em /opt/pw-browsers)
```

Se algum desses números não bater, investigar antes de seguir.

## Estado em commits

| Commit | O que é | Testado |
| --- | --- | --- |
| `71d3882` | Migração 0002 + biblioteca (itens, variantes, imagens, elenco dos blocos) | sim (pytest) |
| `f621080` | Prompts por bloco, propostas de agente, pacote para o agente, API | sim (pytest) |
| `d921d99` | Resumo leve da adaptação: `GET /api/projects/{id}/adaptation/overview` | sim (pytest, 1 teste novo) |
| `744a394` | Interface: abas Biblioteca e Prompts, cliente da API, `ReviewCard`, estilos, 15 testes vitest | vitest + typecheck + build; **não conferido visualmente no navegador** |

## Feito na interface (`744a394`)

- `src/api/types.ts` e `src/api/client.ts`: tipos e chamadas de toda a API da etapa 2 (upload e proposta como corpo
  bruto, com `X-Nome-Arquivo`).
- `src/pages/Workbench.tsx`: abas **Biblioteca** e **Prompts** entre Transcrição e Histórico; contadores vindos do
  resumo (pendências da biblioteca, prompts pendentes, desatualizados, propostas); eventos novos no histórico.
  Selo do topo em `App.tsx`: "Etapa 2 · biblioteca e prompts".
- `src/pages/Library.tsx`: lista agrupada por tipo; criar item; editar identidade/estilo/notas (aviso de que
  prompts aprovados ficam desatualizados); variantes com revisão própria; imagens da adaptação (upload PNG/JPEG/WebP
  até 25 MB, legenda, variante, trocar, desligar, revisão); blocos em que aparece (com variante por bloco);
  sugestões do piloto só por escolha; histórico; remover.
- `src/pages/Prompts.tsx`: lista por bloco (sincronizada com o bloco selecionado no estúdio); elenco editável;
  guias visuais separando **frame do vídeo original** (só enquadramento) de **imagens da adaptação**; criar rascunho
  determinístico; aviso de dependências que mudaram com atualização **só por escolha** (manter texto ou refazer pelo
  modelo, com confirmação); 8 campos com validação da duração; texto final copiável; versões exatas usadas;
  histórico; pacote `.zip` para o agente; importar `proposta.json` (erros listados, "nada foi gravado");
  comparação campo a campo e aceite parcial (nova revisão em rascunho, nunca aprovada); prompts órfãos só leitura.
- `src/components/ReviewStatus.tsx`: `ReviewCard` genérico (aprovar/rejeitar/retirar sobre a revisão exata, com
  bloqueios). `src/lib/dirty.ts`: proteção de alterações não salvas para telas com vários formulários.
- `src/styles/adaptation.css` (importado em `main.tsx`), só com tokens existentes, temas claro e escuro.
- `tests/adaptation.test.tsx`: 15 testes (abas, criar item, bloqueio sem identidade, aprovação da revisão exata,
  sugestões escolhidas, recusa de SVG, criar rascunho com versões exatas, frame × adaptação, desatualizado e
  atualização explícita, refazer com confirmação, salvar só campos alterados, aceite parcial de proposta sem aprovar,
  proposta inválida, mudar elenco).

## Próximos passos, em ordem

1. **E2E da etapa 2** — criar `frontend/e2e/etapa2.spec.ts` no mesmo padrão de `fluxo-critico.spec.ts` (servidor
   real, piloto real, `audit()` com axe nos dois temas, `shot()` com `ALTERLIFE_CAPTURAS`). Roteiro:
   1. Importar o piloto pela API (`POST /api/imports/pilot`, modo `link`) e aprovar o bloco 1 pela API.
   2. Aba Biblioteca → abrir "Sugestões do piloto" → marcar "6 verde" → acrescentar; aprovar o item.
   3. Carregar uma imagem PNG (gerar o buffer no teste) em `.reference-upload input[type=file]`; aprovar a imagem.
   4. Aba Prompts → bloco 01 → "Criar rascunho do prompt"; preencher Câmera; Ctrl+S; aprovar.
   5. Voltar à Biblioteca, mudar a identidade, salvar → em Prompts o aviso de mudança aparece e o prompt fica
      "Aprovação desatualizada"; "Usar as versões atuais e manter o texto" → sem aviso, ainda pede nova decisão.
   6. Baixar o pacote (`GET .../exports/prompt-package.zip` → 200, zip).
   7. Importar uma `proposta.json` (formato `alterlife.prompt_proposal/1`, `prompt_id` e `base_revision` lidos de
      `GET /api/projects/{id}/prompts`) → cartão da proposta; aceitar só Câmera → aviso "em rascunho".
   8. Auditoria axe nas duas abas, tema escuro e claro; nenhum erro no console.
2. **Conferência visual** com as capturas do E2E (larguras 1366 e ~900 px; tema claro e escuro). Pontos a olhar:
   alinhamento da barra `.aggregate` com os botões de pacote/proposta; grade de imagens em `.reference-grid`;
   tabela da proposta em telas estreitas; cartões `ReviewCard` compactos dentro das variantes; lista de blocos de
   Prompts sem miniatura (`.block-item--prompt`).
3. **Ajustes que podem aparecer**: o `useResource` zera os dados quando a chave muda (evitar chave instável);
   a aba Histórico recarrega ao abrir (ok). Os testes antigos do estúdio não simulam `adaptationOverview`; a
   chamada falha em silêncio e os contadores somem — se incomodar, simular nos testes.
4. **Documentação**: `docs/OPERACAO.md`, seção 4 "Usar" — acrescentar Biblioteca e Prompts (cadastrar itens,
   imagens, elenco, rascunho, aprovação, desatualização, pacote para o agente e importação de proposta, lembrando
   que nada gera mídia nem usa APIs pagas). `README.md`: etapa atual.
5. **`docs/STATUS.md`**: marcar a etapa 2 como entregue, com commits, testes executados (números reais) e o que
   ficou sem validação no Windows; depois **parar e aguardar o usuário experimentar** (regra do `CLAUDE.md`).
6. Commit e push na mesma branch, com as linhas de coautoria.

## Aceite da etapa 2 (do documento de continuidade) × onde está coberto

| Critério | Backend | Interface |
| --- | --- | --- |
| Mesmo personagem tem variantes | `test_biblioteca.py` | Library: Variantes; E2E pendente |
| Prompt referencia versões exatas | `test_prompts.py`, `test_api_etapa2.py` | "Versões usadas nesta revisão"; teste de criação |
| Alterar referência torna prompt dependente stale | `test_prompts.py` | aviso de mudanças + teste; E2E pendente |
| Importar proposta não aprova nem substitui silenciosamente | `test_propostas.py` | comparação campo a campo + teste |

## Regras que continuam valendo

- Interface em português; sem APIs pagas, credenciais, serviços externos ou geração no Flow.
- Trabalhar em sequência, sem equipes de agentes paralelos.
- Distinguir entregue × testado × não validado; nunca dizer que um teste passou sem rodá-lo.
- `pacote/` é somente leitura (hashes em `pacote/manifesto-arquivos.json`).
- Ao terminar a etapa 2: parar e aguardar o usuário. Etapa 3 só com nova autorização.
