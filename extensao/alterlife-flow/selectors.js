/**
 * Seletores do Flow. Base: selectors.js da ELTON FLOW 1.5.3 (Elton Machado).
 * Os comentários identificam inspeções reais e pontos ainda não conferidos. Se o Flow mudar, ajustar aqui.
 * A extensão nunca envia sem confirmar prompt, anexos e configuração.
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
 * MODO DIRETO do Flow (flow.google.com/project/…, Agente DESLIGADO): caixa da grade, “Gatilho de configurações” e
 * “Iniciar geração”. Fonte: investigação no Flow real (entrega-claude-flow/investigacao-flow-alterlife.md, tabela
 * “Elementos candidatos a seletores estáveis”) — marcados “real”; os demais, “a conferir” no piloto. Componentes e
 * aria-label em português; não usar classes Angular geradas nem posição fixa.
 */
globalThis.FLOW_DIRECT_SELECTORS = {
  // real: caixa da grade, inclusive vídeo anexado para editar (não Agente/editor de imagem)
  promptBox: "flow-base-prompt-box",
  agentBox: "flow-creative-agent-prompt-box",
  editBox: "flow-edit-image-prompt-box",
  editor: "flow-rich-text-editor [contenteditable='true']",
  addButton: "flow-add-menu button[aria-label='Adicionar elementos à caixa de comando']",
  pickerContent: "flow-add-menu-popover-content",
  pickerSearch: "input[aria-label='Pesquisar recursos']",
  pickerOption: "button[role='option']",
  pickerDetail: "flow-add-menu-detail-pane",
  includeText: /^incluir no comando$/i,
  chip: "flow-image-ingredient-chip",
  // real (inspeção Edge 10/10/2026): ambos usam img /image/<id>; o tipo vem do componente, não da URL/posição.
  videoChip: "flow-video-ingredient-chip",
  mediaChip: "flow-image-ingredient-chip, flow-video-ingredient-chip",
  settingsTrigger: "button[aria-label='Gatilho de configurações']",
  // real (4ª inspeção, 11/10/2026): duração vem do gatilho quando há vídeo-fonte, não de uma opção do menu.
  settingsPanel: "flow-prompt-box-settings",
  modelFamily: "button[aria-label='Selecionar família de modelos']",
  generateButton: "flow-generate-icon-button button[aria-label='Iniciar geração']",
  // real (investigação): apagar o comando e os anexos da caixa — só depois de envio não aceito
  clearButton: "button[aria-label='Apagar comando']",
  // a conferir: botão “Agente” na caixa (ligado/desligado)
  agentToggle: /^agente$/i,
  // real (inspeção Edge 10/10/2026): preferir o aceite persistente; nunca Cancelar.
  // Botão ausente/inutilizável ou diálogo persistente fica em espera humana.
  rightsDialog: "flow-upload-consent-dialog, [role='dialog'], [role='alertdialog'], mat-dialog-container",
  rightsAgreePreferred: /^concordo,\s*n[ãa]o mostrar essa mensagem de novo$/i,
  rightsAgree: /^(eu )?(concordo|aceito)$|^(i )?(agree|accept)$/i,
  rightsText: /direitos|rights/i,
  // real: grade e editor da mídia
  tile: "flow-image-tile",
  // real (investigação): bloco de vídeo na grade (miniatura “Miniatura do vídeo gerada”)
  videoTile: "flow-video-tile",
  // a conferir: vídeo no editor da mídia
  mainVideo: "flow-editor-page video",
  // real (inspeção 04/10/2026): em Frames, a barra de ingredientes tem [Início] [trocar] [Fim]; vazio = botão
  // .empty-chip com o rótulo; preenchido = flow-image-ingredient-chip (“Elemento de imagem”) com a miniatura.
  ingredientBar: "flow-ingredient-bar",
  frameSwap: "button[aria-label='Trocar o primeiro e o último frame']",
  frameEmpty: "button.empty-chip",
  frameStart: /^in[ií]cio$/i,
  frameEnd: /^fim$/i,
  // real: o editor da imagem é flow-editor-page; o do VÍDEO é flow-scene-builder (inspeção 04/10/2026; não existe na grade)
  editorPage: "flow-editor-page, flow-scene-builder",
  // real (inspeção 04/10/2026): botão “Voltar” do cabeçalho do editor (flow-navigation-header > nav > button)
  navBack: "flow-navigation-header nav button",
  historyPanel: "flow-editor-history-panel",
  historyStep: "flow-editor-history-step-image, flow-editor-history-step-video, flow-editor-history-step",
  historyPrompt: "flow-expandable-prompt",
  mainImage: "flow-image-editor img",
  downloadButton: "flow-editor-header button[aria-label='Baixar mídia']",
  // real (inspeção 04/10/2026): menu de vídeo — 270p GIF animado · 720p Tamanho original · 1080p/4K Aprimorada
  download720: /^720p\b.*tamanho original/i,
  // a conferir: progresso e falha num bloco novo; expandir o comando no histórico
  progress: /(\d{1,3}\s*%|gerando|generating|processando|na fila)/i,
  // Palavras inteiras: o texto do bloco inclui o título do pedido, e “ferro”/“terror”/“cotovelo” no prompt marcavam
  // falha (ep. 5, 08/10/2026).
  failure: /(\bfalh|\berro\b|\bn[ãa]o foi poss[íi]vel|\brecusad|\bpol[íi]tica\b|\bcota\b|\blimite de|\bsem cr[ée]ditos|\btentar novamente|\btry again|\bfailed\b|\berror\b)/i,
  expandLabels: /(expandir|ampliar|mostrar mais|ver mais|expand|show more|expand_more)/i,
  credits: /(\d+)\s*cr[ée]ditos?/i,
  // nunca clicados pela fila
  neverClick: /^(salvar|save|enviar m[ií]dia|upload|tentar novamente|try again|retry|apagar|excluir|delete|agente)/i,
};

// F2-37 retomada 2: compositor/anexos conferidos nas inspeções Edge -192935 e -193137 (10/10/2026).
// Menu/grupos/família/custo/lista conferidos nas inspeções -011235 e -021951 (11/10/2026); automação não conferida.
globalThis.FLOW_VIDEO_EDIT_SELECTORS = {
  status: "compositor, anexos, menu e lista de modelos conferidos; automação não conferida",
  box: globalThis.FLOW_DIRECT_SELECTORS.promptBox,
  editor: globalThis.FLOW_DIRECT_SELECTORS.editor,
  source: globalThis.FLOW_DIRECT_SELECTORS.videoChip,
  reference: globalThis.FLOW_DIRECT_SELECTORS.chip,
  media: "img",
  add: globalThis.FLOW_DIRECT_SELECTORS.addButton,
  generate: globalThis.FLOW_DIRECT_SELECTORS.generateButton,
};
