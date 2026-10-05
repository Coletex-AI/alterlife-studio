# Aplicar a ficha dramática ao estúdio principal — procedimento (04/10/2026)

> **Revisão AP1 (parecer do Codex `REVISAO-APLICACAO-FICHA-ea9c348`):**
> - a conferência final (03) passou a FALHAR se faltar qualquer resultado esperado;
> - a transferência (02) distingue recusa inicial (“NADA GRAVADO”) de falha tardia (“APLICAÇÃO PARCIAL”);
> - há um backup v32 logo antes da transferência;
> - o STATUS é conciliado à mão no merge.
>
> **Aguarda autorização de Coletex.** Nada abaixo foi executado no principal. O procedimento foi **ensaiado** numa
> cópia nova dos dados reais (`pesquisa/ficha-dramatica-2026-10-04/aplicacao/ensaio-dados`), com o mesmo código e
> os mesmos scripts. Durante o ensaio, o banco real continuou na versão 31, com 1671 linhas de histórico.

## O que esta etapa leva ao principal

- **Código:** ramo `claude/ficha-dramatica`, com:
  - migração 0032 (`character_profiles`, tabela nova, nada existente muda);
  - serviço, REST, MCP (leitura, proposta, sem aprovar);
  - seção “Ficha dramática” na Biblioteca;
  - proteção FD1/FD2;
  - testes.
- **Dados:** as seis fichas aprovadas por Coletex na cópia:
  - Luna, Alba, Rei, Pai e Rainha na revisão 2;
  - Mãe na revisão 3, com “Contradição” na redação de Coletex.
- **Não leva:** geração, Flow, pacotes, publicação, push; D3, laboratório e Shorts.

## Como as fichas entram no banco real

Pelo caminho oficial, **sem copiar linhas** (`aplicacao/02-transferir-fichas.py`):
1. **Leitura:** lê no principal, pelo MCP, as fontes de agora de cada personagem.
2. **Recusa, sem gravar nada,** se:
   - o banco não estiver na versão 32;
   - um dos seis personagens já tiver ficha;
   - **alguma fonte diferir da revisão aprovada na cópia** (tipo, id, revisão, estado ou decisão). O conteúdo
     aprovado se apoiou exatamente naquelas fontes. Exemplo: se o roteiro da cena 08 for corrigido ou aprovado antes
     da transferência, ela para, e as fichas afetadas voltam para confirmação.
3. **Proposta:** propõe pelo MCP (autor “agente via MCP (Claude Code)”) o mesmo texto, as mesmas notas de campo
   (incluindo “Interpretação de Claude” e a redação de Coletex na Mãe) e os campos sem informação. A nota de
   procedência cita a revisão da cópia.
4. **Aprovação:** registra a aprovação de Coletex pelo agente (tipo “agent”), pelo mesmo serviço da interface, que
   confere as fontes de novo.

**Numeração:** no principal, cada ficha começa na **revisão 1**. O histórico completo da cópia fica como evidência
em `pesquisa/ficha-dramatica-2026-10-04/`: revisão 1 com a nota errada, revisão 2 corrigida, revisão 3 da Mãe, e
as aprovações.

**Resultado do ensaio:**
- seis fichas na revisão 1, aprovadas e em dia;
- campos, notas de campo e fontes idênticos aos aprovados na cópia;
- as 18 tabelas protegidas idênticas, e 12 linhas de histórico a mais;
- repetir a transferência foi recusado, sem gravar.

## Passos (executor: Claude, se Coletex autorizar)

Caminhos relativos a `C:\Users\Coletex\Desktop\AlterLife Studio\`. Use o Python do estúdio:
`alterlife-studio\backend\.venv\Scripts\python.exe` (abaixo, `PY`).

1. **Janela sem uso:** fechar o estúdio 8742 e a instância do agente 8799. A cópia 8797 pode continuar ou ser
   fechada.
2. **Backup completo e impressão** (não altera a origem e não sobrescreve):
   ```
   py -3 pesquisa\ficha-dramatica-2026-10-04\aplicacao\01-backup-e-impressao.py --origem alterlife-studio\data\alterlife --destino pesquisa\ficha-dramatica-2026-10-04\aplicacao\backup-principal-AAAAMMDD-HHMM
   ```
   O banco é copiado pela API de backup do SQLite, junto com `projects/` e `impressao-antes.json`.
3. **Código:** em `alterlife-studio` (ramo `claude/brave-fermat-zuqffm`):
   ```
   git merge --no-ff claude/ficha-dramatica
   ```
   - O único conflito previsto é `docs/STATUS.md`, porque o principal tem a entrada-ponteiro para o ramo.
   - **Conciliar à mão, preservando os registros dos dois lados:**
     - todas as entradas do ramo sobre a ficha;
     - a entrada-ponteiro do principal, sem apagá-la;
     - todo o restante do arquivo, que é igual nos dois.
   - Não escolher o arquivo inteiro de um lado. Conferir com `git diff` contra os dois pais que nenhuma entrada
     sumiu.
   - Acrescentar a entrada “aplicado ao principal” só depois do passo 7. Sem push.
4. **Interface e testes no principal:**
   - `npm run build` em `alterlife-studio\frontend` (o principal serve `frontend\dist`);
   - suíte do backend (esperado: 733 aprovados, 1 pulado, 1 falha esperada);
   - `npm run check` (esperado: 305).
5. **Abrir o estúdio:** `scripts\start.ps1 -SemNavegador`.
   - Ele aplica a migração 31 → 32 **com backup automático** (`data\alterlife\backups\studio-v31-*.sqlite3`).
   - Conferir no log a linha “Backup anterior à migração”.
5b. **Fechar o 8742 depois de conferir o log** e fazer o backup v32 numa pasta nova. A transferência e a conferência
   (passos 6 e 7) rodam com o estúdio fechado; ele só reabre no passo 8.
   ```
   py -3 pesquisa\ficha-dramatica-2026-10-04\aplicacao\01-backup-e-impressao.py --origem alterlife-studio\data\alterlife --destino pesquisa\ficha-dramatica-2026-10-04\aplicacao\backup-principal-v32-AAAAMMDD-HHMM
   ```
   É o ponto de recuperação se a transferência falhar no meio.
6. **Transferir as fichas:**
   - primeiro a conferência, que não grava:
     ```
     set PYTHONPATH=alterlife-studio\backend\src
     PY pesquisa\ficha-dramatica-2026-10-04\aplicacao\02-transferir-fichas.py --destino alterlife-studio\data\alterlife
     ```
   - se aparecer “Conferência OK”, repetir com `--executar`;
   - **“NADA GRAVADO”:** recusa antes de gravar; o banco não mudou;
   - **“APLICAÇÃO PARCIAL”:** a falha veio depois de começar a gravar (várias transações).
     - **Não repetir** o script.
     - Fechar o 8742 e o 8799 e restaurar o backup do passo 5b.
     - Conferir que o banco voltou ao estado sem fichas, e só então repetir.
7. **Conferir depois:**
   ```
   py -3 pesquisa\ficha-dramatica-2026-10-04\aplicacao\03-conferir-depois.py --dados alterlife-studio\data\alterlife --antes <backup do passo 2>\impressao-antes.json
   ```
   **Falha (código 1) se faltar qualquer critério:**
   - versão 32;
   - as 18 tabelas protegidas idênticas;
   - histórico exatamente +12 (seis propostas e seis decisões);
   - exatamente os seis personagens, cada um só com a revisão 1, aprovada, e nenhuma outra ficha;
   - campos, notas por campo e fontes (com estado e decisão) iguais aos aprovados na cópia;
   - autoria, decisão e procedência registradas.

   Testado com dados descartáveis em `aplicacao/test_conferir_depois.py`: 15 casos, entre eles:
   - aplicação completa;
   - v32 sem fichas;
   - ficha faltando;
   - aplicação parcial;
   - decisão pendente;
   - revisão a mais;
   - ficha inesperada;
   - campo, nota ou fonte divergente;
   - procedência divergente;
   - tabela protegida alterada;
   - versão errada;
   - ponta a ponta (02 + 03) com repetição recusada.
8. **Reabrir** o 8742 (`scripts\start.ps1 -SemNavegador`; já na versão 32, sem migração) e a 8799 com o código
   novo (ela usa o mesmo banco). Acrescentar no STATUS a entrada “aplicado ao principal”.
9. **Conferência visual no 8742:** Biblioteca → Luna, Mãe → Conferir. Os campos aparecem com as notas, as fontes
   com estado, e a aprovação “por Claude Code — agente (agente)” com a nota de Coletex.

## Se algo falhar

- **Até o passo 4:** os dados não mudaram. Basta não seguir (e, se o merge já foi feito, `git revert -m 1 <merge>`).
- **Depois do passo 5b,** se o 03 falhar ou o 02 indicar “APLICAÇÃO PARCIAL”: restaurar o backup do passo 5b
  (v32, sem fichas) e investigar antes de repetir.
- **Do passo 5 em diante, para desfazer tudo:**
  - fechar o 8742 e o 8799;
  - restaurar `data\alterlife\studio.sqlite3` a partir do backup do passo 2 (ou do automático da migração);
  - voltar o código com `git revert -m 1 <merge>`; o histórico Git é preservado.
  - A pasta `projects/` não é alterada por esta etapa.
- **Recusa no passo 6, com fontes diferentes:** nada é gravado. O principal fica na versão 32, sem fichas. As
  fichas afetadas voltam a Coletex com as fontes atuais, antes de qualquer aprovação.
