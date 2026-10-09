/* Hipóteses de DOM, NÃO conferidas na página real. Ajustar só após inspeção humana.
 * Fontes de formato (não de seletores):
 * https://ads.tiktok.com/business/en-US/blog/introducing-video-scheduler-now-you-can-plan-tiktoks-in-advance
 * https://newsroom.tiktok.com/en-us/new-labels-for-disclosing-ai-generated-content
 * https://newsroom.tiktok.com/en-us/helping-creators-bring-creativity-to-life-with-tiktok-studio
 */
(() => {
  const labels = {
    upload: /^(upload video|select video|selecionar vídeo|carregar vídeo)$/i,
    caption: /^(caption|description|descrição|legenda)$/i,
    ai: /^(ai-generated content|ai generated content|conteúdo gerado por ia)$/i,
    schedule: /^(schedule|agendar)$/i,
    date: /^(date|data|schedule date|data de agendamento)$/i,
    time: /^(time|hora|schedule time|hora de agendamento)$/i,
    publish: /^(post|publish|postar|publicar)$/i,
  };
  globalThis.DTTSelectors = Object.freeze({
    version: 'hypothesis-2', verifiedReal: false,
    warning: 'Seletores não conferidos na página real.', labels,
    fields: {
      upload: 'input[type="file"][accept*="video"], input[type="file"][accept*=".mp4"]',
      caption: 'textarea, [contenteditable="true"], [role="textbox"]',
      ai: 'input[type="checkbox"], [role="switch"], [role="checkbox"]',
      schedule: 'input[type="radio"], [role="radio"]',
      date: 'input[type="date"], input[role="combobox"]',
      time: 'input[type="time"], input[role="combobox"]',
      final: 'button, [role="button"], input[type="submit"]',
    },
    inspection: 'input, textarea, select, [contenteditable="true"], button, [aria-label], [placeholder], [role], [data-e2e]',
    // Identidade conhecida por marcadores semânticos; textos/atributos desses nós nunca são exportados.
    account: 'a[href*="/@"], [data-e2e*="nickname"], [data-e2e*="username"], [data-e2e*="user-name"], [data-e2e*="user-info"], [data-e2e*="account"], [data-e2e*="profile"], [class*="nickname" i], [class*="username" i], [class*="user-name" i], [class*="user-info" i], [class*="account-info" i], [class*="profile-info" i], [aria-label*="account:" i], [aria-label*="conta:" i]',
    userContent: 'input:not([type="checkbox"]):not([type="radio"]):not([type="button"]):not([type="submit"]):not([type="file"]), textarea, [contenteditable], [role="textbox"]',
  });
})();
