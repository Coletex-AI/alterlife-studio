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
