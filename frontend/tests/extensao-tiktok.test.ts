/// <reference lib="es2024.promise" />
// @vitest-environment jsdom
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { createHash, webcrypto } from 'node:crypto';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const dir = resolve(process.cwd(), '../extensao/dramatika-tiktok');
const bytes = Buffer.from('MP4 sintetico isolado');
const sha256 = createHash('sha256').update(bytes).digest('hex');
const data = () => ({ status: 'pronto_para_postar', caption: 'A coroa entregou o disfarce.',
  tags: ['#historias', '#frutas', '#drama', '#serie', '#familia'], date: '2026-10-15', time: '19:00',
  file: { available: true, path: 'teste.mp4', sha256 } });
interface Inspection {
  controls: { type: string | null; labels: string[] }[];
  aiLabelPresent: boolean;
  schedulingPresent: boolean;
}
interface Assistant {
  inspect(): Inspection;
  fill(data: unknown, base64: string): Promise<{ checks: Record<string, boolean> }>;
  verify(data: unknown): Promise<{ checks: Record<string, boolean> }>;
}
let assistant: Assistant;
let clicks: number;
let inputEvents: number;
const countInput = () => inputEvents++;

beforeEach(() => {
  const html = readFileSync(resolve(dir, 'tests/tiktok-simulado.html'), 'utf8');
  document.body.innerHTML = new DOMParser().parseFromString(html, 'text/html').body.innerHTML;
  vi.stubGlobal('crypto', webcrypto);
  // jsdom não implementa DataTransfer/File.arrayBuffer. Só a fronteira do arquivo é adaptada; DOM/eventos reais.
  vi.stubGlobal('DataTransfer', class {
    files: File[] = [];
    items = { add: (file: File) => this.files.push(file) };
  });
  Object.defineProperty(File.prototype, 'arrayBuffer', { configurable: true, value() {
    const { promise, resolve, reject } = Promise.withResolvers<ArrayBuffer>();
    const reader = new FileReader();
    reader.onload = () => {
      if (reader.result instanceof ArrayBuffer) resolve(reader.result);
      else reject(new Error('FileReader não devolveu bytes.'));
    };
    reader.onerror = reject;
    reader.readAsArrayBuffer(this);
    return promise;
  } });
  const upload = document.querySelector('input[type=file]')!;
  let files: File[] = [];
  Object.defineProperty(upload, 'files', { configurable: true, get: () => files, set: value => { files = value; } });
  new Function(readFileSync(resolve(dir, 'selectors.js'), 'utf8'))();
  new Function(readFileSync(resolve(dir, 'assistant.js'), 'utf8'))();
  // Exportação interna carregada imediatamente acima; não é dado de rede.
  const runtime = globalThis as unknown as { DTTAssistant: Assistant };
  assistant = runtime.DTTAssistant;
  clicks = inputEvents = 0;
  document.querySelectorAll('button').forEach(b => b.addEventListener('click', () => clicks++));
  document.addEventListener('input', countInput);
});
afterEach(() => {
  document.removeEventListener('input', countInput);
  document.cookie = 'segredo=; max-age=0';
  vi.unstubAllGlobals();
  Reflect.deleteProperty(File.prototype, 'arrayBuffer');
});

it('inspeciona sem valores, rótulos pessoais, IDs, classes, cookies, título, URL ou eventos', () => {
  document.title = 'Nome pessoal';
  document.cookie = 'segredo=COOKIE-PRIVADO';
  document.body.innerHTML += '<label for="conta-privada">pessoa@example.com</label><input id="conta-privada" value="VALOR-PRIVADO" class="nome-pessoal" aria-label="Nome pessoal">';
  document.querySelector('[contenteditable]')!.textContent = 'LEGENDA-PRIVADA';
  const before = document.body.innerHTML;
  const snapshot = assistant.inspect();
  const serialized = JSON.stringify(snapshot);
  for (const privateText of ['pessoa@example.com', 'VALOR-PRIVADO', 'LEGENDA-PRIVADA', 'COOKIE-PRIVADO', 'conta-privada', 'nome-pessoal', 'Nome pessoal']) expect(serialized).not.toContain(privateText);
  expect(snapshot.aiLabelPresent).toBe(true);
  expect(snapshot.schedulingPresent).toBe(true);
  expect(snapshot.controls.find(c => c.type === 'date')?.labels).toEqual(['date']);
  expect(document.body.innerHTML).toBe(before);
  expect(clicks).toBe(0); expect(inputEvents).toBe(0);
});

it('detecta rótulo IA solto, mas não confunde legenda existente com declaração IA', () => {
  document.querySelector('input[type=checkbox]')!.parentElement!.remove();
  document.querySelector('[contenteditable]')!.textContent = 'AI-generated content';
  expect(assistant.inspect().aiLabelPresent).toBe(false);
  document.body.insertAdjacentHTML('beforeend', '<span>AI-generated content</span><span>pessoa@example.com</span>');
  expect(assistant.inspect().aiLabelPresent).toBe(true);
  expect(JSON.stringify(assistant.inspect())).not.toContain('pessoa@example.com');
  expect(inputEvents).toBe(0); expect(clicks).toBe(0);
});

it.each(['Schedule', 'Post', 'Agendar', 'Postar'])('preenche, confere e destaca %s sem clicar ou submeter', async text => {
  const final = document.getElementById('final')!; final.textContent = text;
  const result = await assistant.fill(data(), bytes.toString('base64'));
  expect(document.querySelector('[contenteditable]')!.textContent).toBe(data().caption + '\n\n' + data().tags.join(' '));
  expect((document.querySelector('input[type=checkbox]') as HTMLInputElement).checked).toBe(true);
  expect((document.querySelector('input[type=radio]') as HTMLInputElement).checked).toBe(true);
  expect((document.querySelector('input[type=date]') as HTMLInputElement).value).toBe('2026-10-15');
  expect((document.querySelector('input[type=time]') as HTMLInputElement).value).toBe('19:00');
  expect(result.checks).toEqual({ file: true, caption: true, ai: true, schedule: true, date: true, time: true });
  expect(final.style.outline).toContain('4px'); expect(clicks).toBe(0);
});

it('recusa ficha sem arquivo antes de qualquer mutação', async () => {
  const before = document.body.innerHTML;
  await expect(assistant.fill({ ...data(), file: null }, bytes.toString('base64'))).rejects.toThrow('Ficha sem MP4');
  expect(document.body.innerHTML).toBe(before); expect(clicks).toBe(0); expect(inputEvents).toBe(0);
});
it('recusa rascunho e arquivo com hash diferente antes de anexar', async () => {
  await expect(assistant.fill({ ...data(), status: 'rascunho' }, bytes.toString('base64'))).rejects.toThrow('Só ficha pronta');
  await expect(assistant.fill(data(), Buffer.from('outro MP4').toString('base64'))).rejects.toThrow('difere da ficha');
  expect((document.querySelector('input[type=file]') as HTMLInputElement).files!.length).toBe(0);
  expect(clicks).toBe(0);
});
it.each(['caption', 'ai', 'date', 'time', 'file'])('conferência acusa adulteração de %s', async field => {
  await assistant.fill(data(), bytes.toString('base64'));
  if (field === 'caption') document.querySelector('[contenteditable]')!.textContent = 'Texto alterado';
  if (field === 'ai') (document.querySelector('input[type=checkbox]') as HTMLInputElement).checked = false;
  if (field === 'date') (document.querySelector('input[type=date]') as HTMLInputElement).value = '2026-10-16';
  if (field === 'time') (document.querySelector('input[type=time]') as HTMLInputElement).value = '18:59';
  if (field === 'file') Object.defineProperty(document.querySelector('input[type=file]')!, 'files', { value: [new File(['alterado'], 'outro.mp4')] });
  await expect(assistant.verify(data())).rejects.toThrow(`Conferência falhou: ${field}`);
  expect(clicks).toBe(0);
});
it('ambiguidade de descrição não escreve em campos nem publica', async () => {
  document.body.insertAdjacentHTML('beforeend', '<textarea aria-label="Description"></textarea>');
  await expect(assistant.fill(data(), bytes.toString('base64'))).rejects.toThrow('2 candidatos');
  expect(document.querySelector('[contenteditable]')!.textContent).toBe(''); expect(clicks).toBe(0);
});
it.each(['type="submit"', ''])('submit disfarçado de switch (%s) não recebe clique', async type => {
  document.querySelector('input[type=checkbox]')!.parentElement!.outerHTML = `<button ${type} role="switch" aria-label="AI-generated content" aria-checked="false"></button>`;
  await expect(assistant.fill(data(), bytes.toString('base64'))).rejects.toThrow('Controle inseguro');
  expect(clicks).toBe(0);
});

it('altera switches ARIA de IA e modo sem clicar na ação final', async () => {
  document.querySelector('input[type=checkbox]')!.parentElement!.outerHTML = '<button type="button" role="switch" aria-label="AI-generated content" aria-checked="false"></button>';
  document.querySelector('input[type=radio]')!.parentElement!.outerHTML = '<button type="button" role="radio" aria-label="Schedule" aria-checked="false"></button>';
  for (const el of document.querySelectorAll('[aria-checked]')) el.addEventListener('click', () => el.setAttribute('aria-checked', 'true'));
  const result = await assistant.fill(data(), bytes.toString('base64'));
  expect(result.checks.ai).toBe(true);
  expect(result.checks.schedule).toBe(true);
  expect(clicks).toBe(0); // contador instalado no botão final original, não nos controles adicionados
});
