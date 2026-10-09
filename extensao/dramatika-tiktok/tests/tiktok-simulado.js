window.simulated = { publicationClicks: 0, fieldEvents: 0 };
document.addEventListener('input', () => { window.simulated.fieldEvents++; });
document.addEventListener('change', () => { window.simulated.fieldEvents++; });
document.querySelector('input[type=file]').addEventListener('change', event => {
  if (!event.target.files.length || document.getElementById('final')) return;
  document.body.appendChild(document.getElementById('upload-fields').content.cloneNode(true));
  document.getElementById('final').addEventListener('click', () => {
    window.simulated.publicationClicks++;
    document.getElementById('result').textContent = 'Agendado no simulado por clique humano de teste.';
  });
});
