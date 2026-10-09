window.simulated = { publicationClicks: 0, fieldEvents: 0, acceptedCaption: '', nativeEditorInputs: 0, suggestionClicks: 0 };
document.addEventListener('input', () => { window.simulated.fieldEvents++; });
document.addEventListener('change', () => { window.simulated.fieldEvents++; });
const english = { description: 'Description', hashtags: 'Hashtags', mention: 'Mention', when: 'When to post', now: 'Now', schedule: 'Schedule', date: 'Date', time: 'Time', expand: 'See more', ai: 'AI-generated content', publish: 'Publish', draft: 'Save draft', discard: 'Discard' };
window.simulatedLanguage = lang => {
  document.documentElement.lang = lang;
  if (lang === 'en') {
    document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = english[el.dataset.i18n]; });
    const date = document.getElementById('schedule-date');
    if (date) date.placeholder = 'MM/DD/YYYY';
  }
};
document.querySelector('input[type=file]').addEventListener('change', event => {
  const file = event.target.files[0];
  if (!file) return;
  document.querySelector('[data-e2e="upload_status_container"]').hidden = false;
  document.getElementById('uploaded-name').textContent = file.name;
  document.getElementById('uploaded-status').textContent = `Enviado (${file.size} bytes)`;
  if (document.getElementById('final')) return;
  document.body.appendChild(document.getElementById('upload-fields').content.cloneNode(true));
  const editor = document.getElementById('description');
  // Recusa textContent + dispatchEvent: estado aceito só por input nativo do Chromium.
  editor.addEventListener('input', event => {
    if (event.isTrusted && event instanceof InputEvent) {
      window.simulated.acceptedCaption = editor.innerText;
      window.simulated.nativeEditorInputs++;
    } else editor.innerText = window.simulated.acceptedCaption;
  });
  document.querySelectorAll('[data-i18n="hashtags"], [data-i18n="mention"]').forEach(el => el.addEventListener('click', () => window.simulated.suggestionClicks++));
  document.getElementById('expand').addEventListener('click', () => { document.getElementById('more-settings').hidden = false; });
  document.getElementById('schedule').addEventListener('change', event => {
    if (!event.target.checked || document.getElementById('schedule-date')) return;
    setTimeout(() => {
      document.querySelector('[data-e2e="schedule_container"]').appendChild(document.getElementById('schedule-fields').content.cloneNode(true));
      window.simulatedLanguage(document.documentElement.lang);
    }, 40);
  });
  document.getElementById('final').addEventListener('click', () => {
    window.simulated.publicationClicks++;
    document.getElementById('result').textContent = 'Agendado no simulado por clique humano de teste.';
  });
});
