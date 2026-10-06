# Montagem fina autoral — corte de entrada/saída e ganho por cena — registro do método

**Estado (06/10/2026):** **plano preparado, não implementado.** Aguarda a revisão do Codex. Nenhum ramo, worktree,
migração, serviço ou render.

**Fontes:** encaminhamento `entrega-claude/RETOMADA-CLAUDE-TERMINAL-MONTAGEM-FINA-2026-10-06.md`; plano
`docs/planejamento/plano-montagem-fina-autoral-2026-10-06.md`; sequência em
`docs/planejamento/proxima-entrega-pos-piloto-2026-10-06.md`.

## Etapas

| # | Etapa | Commit | Observação de método |
|---|---|---|---|
| P | Desenho e plano (documental) | este commit | Código lido antes de desenhar; dados do piloto conferidos só em leitura (`GET` na 8742 e SQLite `mode=ro`). O plano fixa as referências de ouro do piloto (`6b50c577…`/`7efeb751…`) para provar que, sem ajuste, nada muda |

## Ferramentas e skills

- Modelo da sessão: `claude-opus-5-5` (Claude Code, Claude Terminal). Skills invocadas: `superpowers:using-superpowers`
  (início da sessão) e `superpowers:writing-plans` (plugin superpowers 6.1.1). O formato da skill foi adaptado ao dos
  planos do projeto (contratos, tarefas, testes nomeados), com código só nos pontos críticos (migração, modelos,
  quadros e cadeia do FFmpeg).
- Sem subagentes. Suítes de produto não rodadas, porque a alteração é só documental.

## Lições candidatas a procedimento

- Antes de pôr um campo novo num documento de validade versionado, conferir se subir a versão desatualiza saídas já
  aceitas. Aqui, subir `SNAPSHOT_VERSION` marcaria o MP4 aceito do piloto como desatualizado: daí os campos
  condicionais com teste por campo (R-MF-6).
- Somar durações cortadas em µs fracionários deriva imagem e som; a grade de quadros da saída precisa ser a unidade
  guardada.
