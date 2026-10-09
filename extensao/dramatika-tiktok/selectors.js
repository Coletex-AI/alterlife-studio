/* real-1: contêineres e ações conferidos no retrato humano 2 (Chrome, PT-BR).
 * Editor interno, EN, upload e campos pós-Programar ainda exigem conferência no site.
 * Nenhum seletor autoriza clicar em ação final.
 */
(() => {
  const labels = {
    upload: /^(upload video|select video|selecionar vídeo|carregar vídeo|carregar)$/i,
    uploaded: /^(enviado|uploaded)(?:\s|[（(]|$)/i,
    caption: /^(caption|description|descrição|legenda)$/i,
    ai: /^(ai-generated content|ai generated content|conteúdo gerado por ia)$/i,
    schedule: /^(schedule|programar|agendar)$/i,
    date: /^(date|data|schedule date|data de agendamento|data de publicação)$/i,
    time: /^(time|hora|schedule time|hora de agendamento|hora de publicação)$/i,
    publish: /^(post|publish|postar|publicar)$/i,
  };
  globalThis.DTTSelectors = Object.freeze({
    version: 'real-1', verifiedReal: true,
    warning: 'Contêineres conferidos no retrato 2; editor, EN e campos pós-Programar não exercitados no site.', labels,
    containers: {
      caption: '[data-e2e="caption_container"]',
      ai: '[data-e2e="aigc_container"]',
      schedule: '[data-e2e="schedule_container"]',
      uploadStatus: '[data-e2e="upload_status_container"]',
    },
    fields: {
      upload: 'input[type="file"][accept*="video"], input[type="file"][accept*=".mp4"]',
      uploadComplete: '[data-e2e="upload_status_container"] span',
      caption: 'textarea, [contenteditable]:not([contenteditable="false"])',
      ai: 'input[type="checkbox"], [role="switch"], [role="checkbox"]',
      schedule: 'input[type="radio"], [role="radio"]',
      date: 'input[type="date"], input[type="text"], input:not([type])',
      time: 'input[type="time"], input[type="text"], input:not([type])',
      final: 'button[data-e2e="post_video_button"], button, [role="button"], input[type="submit"]',
      finalAction: '[data-e2e="post_video_button"]',
    },
    inspection: 'input, textarea, select, [contenteditable], button, [aria-label], [placeholder], [role], [data-e2e]',
    // Identidade conhecida por marcadores semânticos; textos/atributos desses nós nunca são exportados.
    account: 'a[href*="/@"], [data-e2e*="nickname"], [data-e2e*="username"], [data-e2e*="user-name"], [data-e2e*="user-info"], [data-e2e*="account"], [data-e2e*="profile"], [class*="nickname" i], [class*="username" i], [class*="user-name" i], [class*="user-info" i], [class*="account-info" i], [class*="profile-info" i], [aria-label*="account:" i], [aria-label*="conta:" i]',
    userContent: 'input:not([type="checkbox"]):not([type="radio"]):not([type="button"]):not([type="submit"]):not([type="file"]), textarea, [contenteditable], [role="textbox"]',
  });
})();
