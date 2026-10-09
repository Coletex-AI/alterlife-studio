window.simulated = { publicationClicks: 0, fieldEvents: 0 };
document.addEventListener('input', () => { window.simulated.fieldEvents++; });
document.addEventListener('change', () => { window.simulated.fieldEvents++; });
document.getElementById('final').addEventListener('click', () => {
  window.simulated.publicationClicks++;
  document.getElementById('result').textContent = 'Agendado no simulado por clique humano de teste.';
});
