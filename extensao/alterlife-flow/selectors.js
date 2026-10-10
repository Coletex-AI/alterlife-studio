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
 * MODO DIRETO do Flow (flow.google.com/project/…, Agente DESLIGADO): caixa da grade, “Gatilho de configurações” e
 * “Iniciar geração”. Fonte: investigação no Flow real (entrega-claude-flow/investigacao-flow-alterlife.md, tabela
 * “Elementos candidatos a seletores estáveis”) — marcados “real”; os demais, “a conferir” no piloto. Componentes e
 * aria-label em português; não usar classes Angular geradas nem posição fixa.
 */
globalThis.FLOW_DIRECT_SELECTORS = {
  // real: caixa da grade (não a do Agente, não a de edição)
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
  settingsTrigger: "button[aria-label='Gatilho de configurações']",
  generateButton: "flow-generate-icon-button button[aria-label='Iniciar geração']",
  // real (investigação): apagar o comando e os anexos da caixa — só depois de envio não aceito
  clearButton: "button[aria-label='Apagar comando']",
  // a conferir: botão “Agente” na caixa (ligado/desligado)
  agentToggle: /^agente$/i,
  // Direitos de imagem: Coletex autorizou Concordo na .30. Exige diálogo + texto de direitos;
  // botão ausente/inutilizável ou diálogo persistente depois do clique fica em espera humana.
  rightsDialog: "[role='dialog'], [role='alertdialog'], mat-dialog-container",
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

// F2-37: edição Omni — NÃO CONFERIDOS na página real. Ausência/ambiguidade impede envio.
globalThis.FLOW_VIDEO_EDIT_SELECTORS = {
  status: "não conferidos",
  box: "flow-edit-video-prompt-box, flow-video-edit-prompt-box",
  editor: '[contenteditable="true"], textarea[placeholder="Describe how to edit this video…"]',
  placeholder: /describe how to edit this video|descreva.*editar.*v[ií]deo/i,
  upload: 'input[type="file"][accept*="video"], input[type="file"][accept*="mp4"]',
  imageUpload: 'input[type="file"][accept*="image"]',
  drop: "flow-base-prompt-box, flow-edit-video-prompt-box, flow-video-edit-prompt-box",
  source: "flow-video-ingredient-chip, flow-source-video-chip",
  reference: "flow-image-ingredient-chip",
  media: "img, video",
  settings: "button[aria-label='Gatilho de configurações']",
  menu: ".cdk-overlay-pane [role='dialog'], .cdk-overlay-pane mat-menu-content, .cdk-overlay-pane .settings",
  options: "button, [role='option'], [role='radio'], [role='tab'], mat-button-toggle",
  model: "[role='combobox'], button[aria-haspopup='listbox']",
  modelOptions: ".cdk-overlay-pane [role='option'], .cdk-overlay-pane [role='menuitem']",
  generate: "flow-generate-icon-button button[aria-label='Iniciar geração']",
  policy: /\bpol[ií]tica\b|content.?policy|safety.?filter|generation.?rejected|\brecusad/i,
};
