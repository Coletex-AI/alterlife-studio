# Fase 2 — montagem autoral e MP4 final 720p — registro do método

**Estado (05/10/2026):** **aplicada ao principal** (Tarefa 11): main `cd26f7f` (avanço direto de `c1c304b`), banco
v34, conferência estrita OK. Ramo `claude/fase2-montagem` encerrado; código na etiqueta `archive/fase2-montagem-aceita`;
evidências em `pesquisa/fase2-montagem-2026-10-05/` (execução e ensaio) e `pesquisa/fase2-aplicacao-2026-10-05/`
(aplicação).

**Fontes:** plano `docs/planejamento/plano-fase2-montagem-autoral-2026-10-05.md` (revisão 2, `c6a3c40`), autorização
`entrega-claude/AUTORIZACAO-FASE2-MONTAGEM-2026-10-05.md`, parecer `REVISAO-PLANO-FASE2-ead5fac-2026-10-05.md`,
decisões D-F2-1 a D-F2-5 (no STATUS). Evidências: `pesquisa/fase2-montagem-2026-10-05/`.

## Etapas

| # | Tarefa | Commit | Testes novos | Observação de método |
|---|---|---|---|---|
| 0 | Base: worktree, linha de base congelada (831/1/1; 335), cópia nova, ouro | — (pesquisa) | — | `git archive` da HEAD para linha de base; ouro com o código da `main` |
| 1 | Migração 0034 | `6861f76` | 7 | TDD |
| 2 | Medição do som (MF1) | `90ffc15` | 18 | TDD |
| 3 | Linha do tempo autoral e decisões (MF4) | `e7cab6d` | 24 | **Falha de método:** código antes dos testes; mitigado rodando os testes numa árvore congelada da base (24 falharam) |
| 4 | Snapshot e marcação nova (MF3) | `6533c95` | 12 | TDD |
| 5 | Perfis da montagem | `cc25f42`, `27c7b3e` | 11 | Ouro dos argumentos gravado ANTES de refatorar. **Falha de método:** código antes dos testes; os testes acharam 2 defeitos reais |
| 6 | `render_final` em 5 passos | `52ca6c1` | 24 | TDD (falharam por import); interrupções simuladas com exceção que escapa do worker + lease vencido |
| 7 | Prévia e CapCut autorais | `0caa178` | 7 + 1 | O teste do bloco mudo no MP4 final (escrito depois) achou o defeito do modo de áudio |
| 8 | MCP `get_assembly` e autoria nas rotas | `958d122` | 3 | TDD |
| 9 | Interface | `d4c6e61` | 12 (front) | TDD. **Falha:** Prettier reformatou arquivos inteiros (o front não usa Prettier); revertido e reaplicado só o diff |
| 10 | Ensaio em cópia | `f93868d`, `7c922cc` | 1 | Dois achados corrigidos no ramo (FFmpeg órfão no Windows; poluição visual) |
| F2-I1 | Revisão do Codex: arquivo trocado antes do prepare | `531e53d` | 5 | Regressões escritas antes da correção (falharam como a reprodução; o controle passou). Ensaio na cópia: 15 conferências |
| 11 | Aplicação ao principal | ff para `cd26f7f` | — | Procedimento coordenado: antes pela main antiga, backup, etiquetas, suítes na main (944/1/1; 347), `start.ps1` migrando v33→v34 com backup automático, conferência estrita (OK), interface só leitura |

## Ferramentas e skills

- Modelo observado na sessão: `claude-opus-5-5` (Claude Code). Skills invocadas: `superpowers:executing-plans` e
  `superpowers:using-git-worktrees` (plugin superpowers 6.1.1), no início da execução. TDD praticado sem a skill de TDD
  invocada; falhas registradas acima.
- FFmpeg/FFprobe (Chocolatey) para clipes sintéticos, render e conferência; Playwright 1.63 para a interface;
  MCP em processo (cliente real) apontado para a cópia; httpx2 para a instância de agente (REST, revisor
  “Claude Code — agente (ensaio técnico)”, tipo agente).
- Servidor do ensaio: `pesquisa/fase2-montagem-2026-10-05/servidor-ensaio.ps1` (variáveis de ambiente, nunca
  `start.ps1`), com PID gravado; só os processos do ensaio foram encerrados.

## Falhas e aprendizados (para skills futuras)

- **Python do venv no Windows é um lançador:** o processo real do servidor é FILHO dele. Para interromper “o estúdio”,
  encerrar o filho (o PID que o uvicorn imprime), não o lançador.
- **`| tail` em comando que sobe servidor em segundo plano trava:** o servidor herda o pipe. Redirecionar para arquivo.
- **Console cp1252:** scripts de ensaio com ✔/✘ exigem `PYTHONIOENCODING=utf-8`.
- **Heredoc do Bash perde `\n` em strings Python:** usar arquivo escrito com Write (já estava na memória; repetiu).
- **Tom sintético do `sine` sai em ~−27 dBFS** (amplitude padrão 1/8 × 0,5): limites de nível em testes de ensaio
  devem comparar com o silêncio (~−91 dBFS), não com −20 dB.
- **Achado de produto:** sem Job Object, um FFmpeg filho continua escrevendo depois que o estúdio morre no Windows.
- **F2-I1 (achado do Codex):** “congelar os insumos” não basta. É preciso conferir a **identidade** do arquivo (hash
  aprovado) antes de congelar, e não só a presença. O executor testou a troca **durante** o render, mas não **antes**
  do prepare. Para skills de exportação: listar todas as janelas de troca (antes do pedido, entre o pedido e o
  prepare, durante, depois) e testar cada uma.

- **Aplicação:** a medição de rolagem lateral achou 35 px na Produção a 390 px. Antes de atribuir à entrega, o código
  antigo foi servido numa pasta temporária (worktree em `%TEMP%`, junção do `node_modules`, cópia do backup, porta 8796)
  e mostrou o mesmo valor: o achado é anterior. Comparar com o código antigo antes de culpar a entrega.

## Ponto de retomada

Fase 2 encerrada e aplicada. Próximo recorte: o que Coletex e o Codex definirem no roadmap. A rolagem lateral do
cartão de resultado a 390 px (anterior à Fase 2) fica registrada para correção futura.
