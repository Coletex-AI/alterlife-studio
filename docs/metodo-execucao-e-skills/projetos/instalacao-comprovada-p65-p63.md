# P65/P63 — instalação e método do executor (11/10/2026)

**Tipo:** instalação/contrato em dados novos. **Base:** INT10 `b078dea`; INT9 em produção não operada. **Ramo:** `codex/instalacao-comprovada`, worktree `worktrees/instalacao-comprovada`. Evidências fora do app: `entrega-claude/frentes/codex-omp/resultados/P65-P63-INSTALACAO-E-SKILLS/`.

## Entrada e autorização

P65: clonar a integração numa pasta temporária, instalar pelo guia, criar projeto/Biblioteca/fila sem envio em 8797/8796; corrigir instalação e preparar cinco linhas para privado. P63: inventariar skills e completar quatro percursos. Proibições preservadas: banco real, 8742/8799, `start.ps1`, Flow/gasto, merge na main, push e remoto novo.

## Execução e evidências

| Etapa | Estado | Entrada → saída | Evidência / limite |
|---|---|---|---|
| Clone | Real, código apenas | `git clone --no-local --single-branch --branch claude/integracao-1110b` do repo local → `%LOCALAPPDATA%/Temp/dramatika-p65-1110` | Clone não copiou ambientes/configurações/dados não versionados; não é download GitHub nem outra máquina |
| Dependências | Real | Python 3.13.12: venv novo + `pip install --require-hashes -r backend/requirements.lock`; `pip check` sem dependências quebradas | Cache de downloads existente foi usado pelo pip, não venv copiada. Node 24.14.1/npm 11.11.0: `npm ci`, 115 pacotes, build Vite 8.3.2 concluído |
| Guia | Corrigido | Antes só bootstrap pelo inicializador proibido; §4.1 agora contém sequência manual PowerShell/isolamento/portas | Nenhuma falha de dependência observada. Primeira invocação de executável relativo pelo harness falhou; chamada PowerShell do mesmo venv funcionou, não erro do app |
| TCP 8797/8796 | **Não executado: serviços alheios** | Escuta observada nos dois endpoints por ensaio INT9, PIDs 35992/32724 | `PORTAS-OCUPADAS.json`; não parar processos nem usar dados da outra frente. Broadcast sem pares acessíveis |
| Projeto/Biblioteca/fila na tela | Real na cópia; **transporte ASGI** | Chromium 1440×1000, frontend compilado, API real TestClient; cria projeto e personagem adulto, revisões 1→2, recarrega, lê pela instância agente, abre fila | `smoke-asgi.json` e 01–03 PNG; projetos iniciais `[]`, Biblioteca persistida, nenhuma extensão/filas/resultados, zero erros JS/HTTP 5xx. Interceptação encaminha todas as requisições à API real; não há respostas mockadas, mas não abre socket TCP |
| Skill pedidos/ficha | Real no banco temporário | SDK MCP real: listar/reservar/ler/propor/concluir; segundo pedido cancelado recusa conclusão | `smoke-skills-mcp.json`: ficha rev. 1 `draft`, sem aprovada/decisão, Biblioteca inalterada pelo executor. Sem OMP/modelo/atendente |
| Criar fila local | Real na cópia; **ASGI** | Cadastro sintético aprovado pela instância humana → pacote local → fila ×1 pronta | `smoke-fila-criada.json`: `ready`, zero tentativas/resultados, nenhuma ação de iniciar/ponte; ficha MCP permanece sem aprovação. Não certifica socket ou Flow |
| Troca Flow/atualizador | Auditoria em leitura | Contratos atuais e restrições escritos em skills | Sem movimento/fichas aprovadas para trocar; sem Flow/gasto. Atualizador externo de produção não executado |
| GitHub privado | Documental | Cinco linhas entregues em `docs/INSTALACAO-GITHUB-PRIVADO.md` | Nenhum destino, conta, convite, autenticação, publicação ou push |

## Método / skills usadas

Executor seguiu o ciclo de `atender-pedidos` e `ficha-influencer-automatica` da coleção versionada nesta entrega por script descartável e SDK MCP; isso **não** prova carregamento de skill pelo Antigravity. Ficha sintética escrita deterministicamente para exercitar contrato, não saída observada de modelo criativo. Modelo desta sessão: informado pelo harness; não certifica modelo de qualquer atendente. Sem prompt enviado ao OMP, sem consumo de provedor.

## Falha, correção e limite

Primeiro smoke de tela usou seletor histórico `bridge-status`; INT10 U04 usa `flow-connection` com “Nenhuma extensão vinculada”. Corrigido o script descartável, não o produto; segundo smoke passou em novos dados. Nenhum teste permanente incidental adicionado. Scripts descartáveis removidos depois da prova; JSON/capturas preservados.

Proposta de P65: aceitar instalação básica e guias, **não** marcar smoke TCP concluído; fechar o pedido integral apenas como encerramento com limitações se o dono aceitar não certificar nesta rodada outra máquina/perfil completo/remoto/contas. Ocupação das portas impede a prova exigida, não equivale a defeito de instalação. Proposta de P63: aceitar inventário/método/quatro skills, sem alegar executor externo/galeria certificados. Plano e pedidos originais permanecem inalterados.
