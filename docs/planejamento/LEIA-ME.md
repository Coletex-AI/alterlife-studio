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

## Prioridade de 02/10/2026 — ensaio curto com o MCP e, depois, leitura narrativa

Dois documentos de Coletex/Codex, copiados byte a byte de `entrega-claude/`:

- [`ensaio-mcp-dois-blocos-pt-br-2026-10-02.md`](ensaio-mcp-dois-blocos-pt-br-2026-10-02.md)
  (SHA-256 `24812c2c9f22b5932d0bdbb764f95b01eae13b47811f3e2ab4fb960421368067`) — **prioridade atual**: usar o MCP
  de verdade e fechar um ciclo real de 1–2 blocos do piloto em português (contexto, elenco, cenário, ações,
  referências reais, prompts de imagem e vídeo, falas pt-BR), gerar à mão no Flow, importar e montar uma prévia
  reproduzível com áudio em português; depois repetir com um bloco de `exemplo-novela.mp4`. O ciclo só fecha com mídia
  real importada e trecho reproduzível.
- [`leitura-narrativa-e-biblioteca-2026-10-02.md`](leitura-narrativa-e-biblioteca-2026-10-02.md)
  (SHA-256 `817e2f8cfb5c3ee65b65fcbaf8ec1b4a20fddd22a47f12dd06fb6772adaeabe9`) — **evolução seguinte, em
  incrementos**: sinopse e trama, análise visual/narrativa por bloco, Biblioteca preenchida automaticamente em
  rascunho (aprovação humana), identidade × aparências, roteiro adaptado/enriquecido em camada separada, reutilização
  de assets e acervo de aprendizagem com futura exportação ao Notion. Atualiza a ideia anterior da Biblioteca
  (criação automática de rascunhos agora é autorizada). Não bloqueia o ensaio curto.

**Sequência combinada em 02/10/2026** (bloco 01 do piloto → segundo piloto com `exemplo-novela.mp4` até o pacote do
Flow → geração por Coletex → prévia; até 3 imagens por geração; Notion e reutilização depois da primeira entrega real):
[`sequencia-ensaio-2026-10-02.md`](sequencia-ensaio-2026-10-02.md).
