# Planejamento — índice

Documentos do usuário guardados como foram entregues (bytes exatos; `.gitattributes`: `docs/planejamento/** -text`).
O plano base continua em `pacote/2026-10-01-alterlife-studio-claude.md` (somente leitura). A situação de cada etapa
está em [`docs/STATUS.md`](../STATUS.md).

| Documento | O que é | Situação |
| --- | --- | --- |
| [`continuidade-2026-10-01.md`](continuidade-2026-10-01.md) | Atualizador Windows, requisitos da etapa 2 e **plano atualizado da etapa 3** (jobs, ferramentas locais, incrementos 3A–3D, comparação com o piloto) | Etapa 2 entregue; **etapa 3: fluxo testado aceito no Windows (`7ec44c6`), etapa ainda não encerrada** |
| [`continuacao-etapa2.md`](continuacao-etapa2.md) | Plano de retomada da etapa 2 depois de uma interrupção | Concluído |
| [`refino-etapa2-2026-10-01.md`](refino-etapa2-2026-10-01.md) | Refino de apresentação da etapa 2 e ajuste manual dos limites | Entregue (`b9a68c9`) e validado no Windows |
| [`revisao-windows-a7beead.md`](revisao-windows-a7beead.md) | Relato externo da revisão no Windows de `a7beead` | Pendências tratadas no refino |
| [`revisao-windows-7509e66.md`](revisao-windows-7509e66.md) | Revisão no Windows da etapa 3 (`7509e66`): contratos reais do vTower e do TVideo, cookies padrão do vTower, testes que dependiam do computador | **Etapa 3 não aceita**; correções na entrega seguinte |
| [`falha-frame-final-885f8c4.md`](falha-frame-final-885f8c4.md) | Falha real no Windows com `885f8c4`: o último frame pedido no fim exclusivo do vídeo (378,2 s) | Corrigida em `1c861ec`; tarefa real retomada e concluída pelo usuário com `7ec44c6` |
| [`integracao-flow-referencias-pedido.md`](integracao-flow-referencias-pedido.md) | Pedido do usuário (02/10/2026): automatizar imagens no Flow com a ELTON FLOW 1.5.3 adaptada, com referências, vínculo local e fila | Guardado como entregue |
| [`integracao-flow-referencias.md`](integracao-flow-referencias.md) | Plano, implementação, testes simulados e validação real pendente desse complemento da etapa 5 | **Implementado e testado só com Flow simulado; integração real não validada** |
| [`ideia-biblioteca-imagem-reutilizacao-2026-10-01.md`](ideia-biblioteca-imagem-reutilizacao-2026-10-01.md) | **Evolução futura da Biblioteca**: cadastro a partir de imagem e reutilização de assets entre projetos | **Só direção registrada; não autorizada para implementação** |

## Evolução futura da Biblioteca — imagem e reutilização

Pedido do usuário em 01/10/2026, registrado sem implementar. A direção completa está em
[`ideia-biblioteca-imagem-reutilizacao-2026-10-01.md`](ideia-biblioteca-imagem-reutilizacao-2026-10-01.md). Pontos
pedidos:

- Enviar uma imagem de personagem, cenário ou objeto e receber uma sugestão de preenchimento dos campos.
- Mostrar uma revisão editável antes de confirmar o cadastro; não salvar nem aprovar automaticamente.
- Descrever características visíveis, deixando nome, personalidade e história para o usuário.
- Salvar assets para reutilização em diferentes projetos, separando identidade de aparências, roupas, poses e
  transformações.
- Evitar que alterações numa história modifiquem silenciosamente outras.
- Permitir exportar e importar pacotes com imagens, descrições e aparências, com revisão de possíveis duplicatas.
- Definir posteriormente o método de leitura de imagem e seus custos, sem ativar serviços pagos agora.

Sequência proposta no documento: primeiro reutilização e portabilidade da Biblioteca; depois o preenchimento assistido
por leitura de imagem, quando a integração de visão estiver definida. **Não é dependência da etapa 3** (importação e
análise de vídeo) e não entra nela. Ficam para o desenho detalhado: armazenamento global ou por coleção, vínculo ou
cópia ao reutilizar, formato portátil e método de visão e custo — sem escolher provedor nem prometer processamento
local antes de validar a viabilidade.
