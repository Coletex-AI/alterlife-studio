# F2-33 — conta do Flow e espera humana de direitos de imagem

## Base e isolamento

- Ramo `codex/extensao-conta`, worktree próprio `worktrees/extensao-conta`, sem junções, criado em `5be655d` (`claude/fila-global-flow`).
- Commit de implementação/evidências: `0de5eac` — `feat(F2-33): informar conta do Flow e esperar aceite humano de direitos`. Este fechamento documental registra o resultado recebido depois do commit.
- A base continha a extensão .28. Histórico .27–.31 lido: a .27 veio dentro de `ee667ab`; .29/.30/.31 foram trazidas com cherry-pick dos commits `da66782`, `c38d051`, `d1be901` (no ramo: `11e6039`, `8cffe4e`, `ce50643`). O aceite automático da .30 foi removido na .32; a autorização histórica não foi usada.
- Sem subagentes, Flow real, contas reais, geração real, banco real, portas 8742/8797/8799, instalação/recarga no perfil de Coletex, mouse/teclado do sistema, merge ou push.
- Dependências instaladas apenas no worktree: frontend via `npm ci`; backend em `.venv` própria, pelo `requirements-dev.lock` com hashes.

## Contrato implementado

- `conta_flow = {indice, email_mascarado}`. O índice vem de `/u/N/`; em `flow.google.com` sem `/u/`, conta 0. Na página antiga `labs.google`, sem esse índice, é desconhecido. E-mail somente se a identidade visível o fornecer; mascarado antes de sair do script da página, por exemplo `n***@gmail.com`. Não abre o seletor da conta, não lê senha/cookie e não transmite o e-mail completo.
- Toda resposta direta de leitura/preparo/envio/resultado carrega a conta. O painel inclui a conta nos batimentos, leituras sem envio, eventos e relatórios de resultados. Backend expõe na fila, no item e na tentativa; UI mostra na conexão, topo, leitura e detalhes da tentativa.
- Persistência sem migração: `asset_runs.turn_json` guarda a conta escolhida/espera; `flow_seen_json` guarda a leitura; `asset_run_items.recovery_json` e `asset_attempts.settings_seen_json` guardam a conta observada. A sequência da base termina na 0039; não foram criadas migrações vazias 0040/0041 nem tomada a 0042.
- Na vez, conta diferente com o mesmo projeto também produz `flow_project_changed`. Sem `allow_copy`, nada é enviado e o motivo identifica ambas as contas. Com `allow_copy`, usa a conta aberta e não reusa anexos comprovados só na outra conta.
- Direitos: diálogo visível + texto de direitos + botão de concordar. Nenhum clique de aceite/cancelamento. Pedido antigo `AL_DIR_RIGHTS` com `concordar:true` só lê. A espera é ortogonal ao status da fila: impede nova tarefa/envio, preserva a vez global e a mesma tentativa, e aparece como **espera humano: aceite de direitos de imagem na conta N** na Fila do Flow/topo/painel. O sumiço do diálogo libera essa espera, não uma pausa/parada manual. A subida em curso é conferida antes de outro método.
- Grade: leitura inicial + até 3 novas tentativas, 400 ms entre elas, com registro `[AlterLife] caixa da grade: nova tentativa N/3` no console da aba. Falha de grade não reinicia o contador pelo ajuste. O retorno do editor conserva seu próprio fluxo de voltar à grade.
- Manifesto `1.5.3.32` / `1.5.3-alterlife.32`; `extensao/LEIA-ME.md` contém mudanças e recarga curta, condicionada à liberação de Claude e ao Flow parado.

## Verificação

- `npm run check`: **49 arquivos / 438 testes aprovados**, incluindo os oito `extensao-*.test.ts`; `tsc --noEmit` e build Vite aprovados. Avisos observados: `Window.scrollTo` não implementado pelo jsdom (4 ocorrências) e bundle minificado acima de 500 kB; não foram suprimidos.
- Após o ajuste final do corpo de leitura com erro, todos os oito testes `extensao-*.test.ts` rodaram de novo: **74 aprovados**. `node --check` aprovou `direto.js` e `sidepanel.js`.
- Ruff nos cinco módulos backend alterados e no teste novo: **All checks passed**.
- Backend: `.venv/Scripts/python.exe -m pytest tests -q`, uma execução da suíte completa com `C:\ProgramData\chocolatey\bin` no início do PATH. FFmpeg observado: **8.1**. A guarda de espera é aplicada antes da resposta idempotente de `sending`, preservando a repetição do relatório sem nova tentativa.
- Resultado literal da única suíte completa: **1280 passed, 1 failed, 1 skipped, 1 xfailed**, em **1136,87 s**, exit code 1. A única falha foi `test_conta_trocada_na_vez_mesmo_projeto[True]`, da fixture de IDs já corrigida enquanto a suíte estava em curso; o pytest havia carregado sua versão anterior. A correção passou depois nos **81 testes backend tocados**, incluindo esse caso. Não foi repetida a suíte completa, conforme a exigência de uma execução; não se afirma execução completa verde após a correção.
- Skip: criação de links simbólicos exige privilégio no Windows. Xfail existente: defeito CPython/Proactor no Windows após RST antes de `accept` (`test_servidor_continua_aceitando_depois_de_resets_antes_do_accept`), fora do escopo.
- Testes permanentes cobrem conta trocada com o mesmo projeto, com/sem `allow_copy`; persistência no item/tentativa; espera legal sem gasto mantendo a vez/tentativa; prevalência da pausa manual; ausência/presença do e-mail mascarado; diálogos em português/inglês e falsos positivos; grade tardia/no limite/ausente. Os testes executam o script original, sem remover comentários por regex (isso quebrava regex de URLs); foi removida uma asserção antiga sobre o texto/quantidade de cliques no código.
- A verificação backend tocada encontrou uma falha do teste de cópia entre contas: o helper de subida simulava a nova mídia com o mesmo `file_id` da conta anterior. Corrigido o helper para admitir ID distinto na nova subida; a identidade global do ID e a preservação da origem não foram relaxadas no produto.
- Após a correção da fixture, backend tocado: **81 aprovados** (`test_conta_flow_direitos.py`, `test_vez_global_flow.py`, `test_fila_pacotes.py`, `test_flow_media.py`, `test_fila_flow.py`), com FFmpeg do Chocolatey primeiro no PATH. Ruff também aprovou os dois arquivos de testes envolvidos.
- Smoke em navegador Edge headless com perfil temporário, páginas Flow/painel falsas e aplicativo real em banco temporário, porta **60262**: conta `3 / n***@gmail.com`, **0 cliques legais**, **1 subida**, **0 gerações**, **1 tentativa**; diálogo pausou a operação e o monitor real do painel registrou a espera no backend. Depois da remoção humana simulada, a mesma preparação concluiu e a fila voltou a `running`.
- UI compilada exercitada, com CSP preservada, em **1366 px desktop**. A primeira captura revelou que os dados da conta escondiam o aviso no topo; a correção dá prioridade ao texto da espera. Conferência de limites geométricos e captura final confirmam o aviso inteiro no topo e na Fila do Flow. Nenhuma adaptação móvel foi feita.
- Grade falsa aparecendo após 950 ms: sucesso na terceira nova tentativa; grade permanentemente ausente: falha após a terceira. Os seis registros estão em [`smoke.json`](smoke.json). Capturas: [`espera-humano.png`](espera-humano.png) e [`retomada.png`](retomada.png).

## Pontos para revisão de Claude

- Não integrar nem recarregar antes da revisão; o ramo contém os três commits preparatórios da extensão além do commit da F2-33.
- O índice N identifica a posição da conta naquela sessão do navegador, não a pessoa permanentemente. Troca da ordem de logins com o mesmo N não é comprovada pelo índice; e-mail nem sempre aparece.
- Metadados históricos sem conta não permitem provar retrospectivamente em qual conta a mídia estava. A seleção para conta conhecida é conservadora; revisar esse histórico antes de autorizar uploads reais de pacotes antigos.
- Seletores da identidade e do diálogo foram exercitados em páginas falsas. O DOM real e o aviso real ficam para conferência humana autorizada, sem aceite automático.
- Espera legal segura a vez global por projeto; pausa/parada explícita da pessoa continua prevalecendo. Conta/projeto trocados durante um envio já aceito exigem abrir a origem para recuperar, não reenviar.

## Recarga para Coletex

Somente quando Claude disser, com Flow parado e sem envio/resultado pendente:
1. Claude disponibiliza a .32 no caminho já instalado e atualiza o Estúdio.
2. `edge://extensions` → AlterLife Flow → **Recarregar**.
3. F5 na aba do Flow → painel lateral → conferir **1.5.3-alterlife.32**.
4. Conferir conta e projeto antes de Iniciar; vínculo deve permanecer.
5. Se aparecer o aviso legal, ler/decidir à mão no Flow; a extensão espera e não precisa de novo envio.
