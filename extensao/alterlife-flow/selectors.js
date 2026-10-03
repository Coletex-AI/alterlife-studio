/**
 * Seletores do Flow. Base: selectors.js da ELTON FLOW 1.5.3 (Elton Machado). Acrescentados os seletores dos
 * anexos de referência — AINDA NÃO CONFERIDOS NO FLOW REAL (roteiro Windows, passo de inspeção). Se o Flow mudar,
 * é aqui que se ajusta. A extensão nunca envia se não conseguir confirmar os anexos com estes seletores.
 */
globalThis.FLOW_BATCH_DEFAULT_SELECTORS = {
  promptInput: [
    'div[role="textbox"][data-slate-editor="true"][contenteditable="true"]',
    'div[contenteditable="true"][data-slate-editor="true"]',
    'div[contenteditable="true"][aria-multiline="true"][role="textbox"]',
    '[data-testid*="prompt" i]',
    "textarea",
  ],

  submitButton: ['button[aria-label="Create"]', 'button[aria-label*="Create" i]', 'button[type="submit"]'],

  dismissOverlays: ['button[aria-label="Close"]', 'button[aria-label="Dismiss"]'],

  // Anexos (miniaturas das imagens de referência na caixa do prompt) e o botão de remover de cada um.
  attachmentImage: ["img"],
  attachmentRemove: [
    'button[aria-label*="remove" i]',
    'button[aria-label*="remover" i]',
    'button[aria-label*="excluir" i]',
    'button[aria-label*="delete" i]',
    'button[aria-label*="close" i]',
    'button[aria-label*="fechar" i]',
  ],
  attachmentRemoveIcons: ["close", "cancel", "clear", "delete", "remove"],
};

/**
 * Tela de CONVERSA do Flow (flow.google.com/project/…, agente). Conferidos na inspeção real de 03/10/2026 (marcados
 * “visto”) ou tirados dos prints do usuário (marcados “print”, ainda sem o DOM): ajuste aqui depois da próxima
 * inspeção com o painel aberto.
 */
globalThis.FLOW_AGENT_SELECTORS = {
  // visto: flow-creative-agent-prompt-box > flow-base-prompt-box > … > flow-rich-text-editor > div.ProseMirror
  editor: ["flow-creative-agent-prompt-box .ProseMirror[contenteditable='true']", "flow-rich-text-editor [contenteditable='true']"],
  promptBox: ["flow-creative-agent-prompt-box", "flow-base-prompt-box"],
  // visto: botão “Iniciar geração” (ícone arrow_forward) em flow-generate-icon-button
  generateButton: ["flow-generate-icon-button button", "button[aria-label='Iniciar geração']"],
  // visto: “Adicionar elementos à caixa de comando” (flow-add-menu)
  addButton: ["flow-add-menu button", "button[aria-label='Adicionar elementos à caixa de comando']"],
  // visto: “Configurações” (ícone tune)
  settingsButton: ["button[aria-label='Configurações']"],
  // visto: anexos incluídos na caixa e na mensagem enviada
  ingredientChip: ["flow-image-ingredient-chip"],
  // visto: bolhas da conversa; a da pessoa traz flow-structured-prompt-text
  bubble: ["flow-chat-bubble"],
  userText: ["flow-structured-prompt-text"],
  // visto: opções de imagem na resposta do agente (prévia …=s512-rw, alt “Option N”)
  optionImage: ["flow-a2ui-image-option img"],
  agentText: ["flow-a2ui-text", "flow-markdown-content"],
  // visto: barra de ações (gostei/não gostei/copiar/reportar) aparece quando a resposta termina
  replyDone: ["flow-chat-message-action-bar"],
  // print: painel “Configurações do agente”, seletor de recursos e confirmação “Sempre” (DOM ainda não conferido)
  settingsTitle: /configura[cç][õo]es do agente/i,
  imageSection: /padr[ãa]o da gera[cç][ãa]o de imagens/i,
  videoSection: /padr[ãa]o para gera[cç][ãa]o de v[ií]deo/i,
  pickerSearch: ["input[placeholder*='Pesquisar recursos' i]", "input[aria-label*='Pesquisar recursos' i]"],
  includeButton: /^incluir no comando$/i,
  closeLabels: /^(fechar|close|voltar|back)$/i,
  confirmButton: /^(gerar|confirmar|generate|confirm|continuar|sim|criar)\b/i,
  // nunca clicados pela fila
  neverClick: /^(salvar|save|enviar m[ií]dia|upload)/i,
};
