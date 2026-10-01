# AlterLife Studio

Estúdio pessoal de criação de vídeos. O briefing completo está em `pacote/` — comece por `pacote/LEIA-ME.md`.

## Retomada

Antes de qualquer trabalho, leia `docs/STATUS.md` (se existir). Ele é a fonte da verdade sobre etapa atual, testes executados e próxima ação. Atualize-o ao final de cada sessão.

## Layout

- `pacote/` — briefing, especificação, plano e piloto. **Somente leitura.** Os hashes em `pacote/manifesto-arquivos.json` devem continuar válidos.
- `backend/`, `frontend/`, `scripts/` — o produto, conforme a estrutura do plano (`pacote/2026-10-01-alterlife-studio-claude.md`).
- `docs/STATUS.md` — estado para retomada.

## Regras

- Interface em português brasileiro.
- Não configurar APIs pagas, credenciais ou serviços externos; não gerar mídia no Flow. O usuário decide como usar os créditos.
- O ambiente de execução é a nuvem (Linux). O usuário roda o app no Windows: entregar `scripts/start.ps1` e instruções Windows.
- Distinguir arquivo entregue, teste executado e integração não validada. Nunca afirmar que um teste passou sem executá-lo.
- Trabalhar sequencialmente, sem equipes de agentes paralelos.
- Ao concluir a etapa em andamento, parar e aguardar o usuário experimentar.
