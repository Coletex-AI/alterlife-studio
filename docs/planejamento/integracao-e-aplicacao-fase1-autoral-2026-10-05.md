# Fase 1 autoral — integração e aplicação ao principal, coordenadas (05/10/2026)

**Situação: EXECUTADO em 05/10/2026, com conferência estrita OK.** A `main` foi de `b41944a` para `ba5ed71` e o
banco principal migrou de 32 para 33. Registro no STATUS; evidências em `pesquisa/autoral-nativo-2026-10-05/aplicacao/`.

## Por que integrar e aplicar juntos

`scripts/start.ps1` usa o checkout atual e migra sozinho o banco para a versão mais nova que o código conhece, com
backup automático. Por isso, **colocar a 0033 na `main` do principal já é, na prática, autorizar a migração**: a
próxima abertura habitual (o 8742, ou a instância de agente 8799, que usam a mesma pasta e os mesmos dados) migraria o
banco real.

Logo, não há “integrar agora e aplicar quando decidir”. As duas coisas acontecem **na mesma sessão supervisionada**, com
backup e conferência, ou não acontecem. Não proponho criar agora uma barreira de migração no código. Se Coletex
preferir separar no tempo integração e aplicação, essa barreira seria um recorte próprio, com ensaio.

## Pré-requisitos

1. Aceite técnico de Coletex sobre a cópia reapresentada.
2. Autorização explícita da **aplicação ao banco principal**, separada do aceite.
3. Nenhuma outra entrega aceita esperando integração (política de 05/10).
4. Janela em que Coletex não esteja usando o estúdio.

## Procedimento, numa sessão só

Mesmo padrão da aplicação da ficha dramática, já executado com sucesso.

1. **Fechar tudo o que usa os dados reais:** o 8742, a 8799, e o MCP do principal se estiver aberto num cliente.
   - Conferir por `/api/health` e pelos processos Python de `backend\.venv`.
2. **Estado antes:**
   - impressão linha a linha de todas as tabelas do banco real (`impressao.py` desta fase);
   - workspaces de todos os projetos calculados pelo código da `main` atual, sem migrar;
   - versão 32 e hash do arquivo.
3. **Backup completo:** banco (API de backup do SQLite) e `projects/`, numa pasta com data, mais as tags Git de
   recuperação: `archive/main-antes-autoral` em `b41944a` e `archive/autoral-aceito` na ponta do ramo.
4. **Integração:**
   - fast-forward (ou merge sem conflito) do ramo na `main` local, com o STATUS conciliado à mão;
   - suítes completas na `main`: backend e `npm run check`.
   - Se algo falhar, **parar aqui**: o banco ainda não migrou; volta-se a `main` para a tag e nada foi aplicado.
5. **Aplicação**, pelo caminho normal: `start.ps1`, que migra de 32 para 33 com backup automático em
   `data\alterlife\backups\studio-v32-*.sqlite3`.
   - Fechar o estúdio logo depois da migração, para conferir sem uso concorrente.
6. **Conferência estrita**, pelo mesmo critério do ensaio:
   - versão 33;
   - nenhuma linha antiga alterada nas colunas antigas (só a `sqlite_sequence` pode mudar, se houver gravação);
   - nenhum projeto existente com linha nova;
   - workspaces de todos os projetos iguais aos de antes, exceto `origin_kind` e as chaves vazias;
   - nenhuma obra autoral criada.
7. **Reabrir** o 8742 (e a 8799, se for usada) e **registrar** no STATUS: commits, backups, conferência e versão.
8. **Encerrar o ramo** integrado e o worktree `worktrees/autoral-nativo`. As cópias e as evidências ficam em
   `pesquisa/`.

## Se falhar

- **Falha na migração ou na conferência:** fechar o estúdio, restaurar o banco do backup do passo 3 (ou o automático
  da v32) e voltar a `main` para `archive/main-antes-autoral`. Avisar antes de qualquer nova tentativa.
- **Nada é corrigido no banco real à mão.**

## O que não muda com a aplicação

- Fase 2, a Esteira autoral, R-1 e R-2 seguem como pendências próprias.
- Os projetos existentes, as aprovações e os roteiros não são tocados.
- O push privado continua uma etapa separada, de instalação limpa e publicação.
