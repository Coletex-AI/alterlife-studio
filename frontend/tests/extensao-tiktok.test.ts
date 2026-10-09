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
  file: { available: true, path: 'teste.mp4', sha256 }, fileMeta: { name: 'teste.mp4', size: bytes.length } });
interface Inspection {
  controls: { type: string | null; labels: string[]; role: string | null; attributes: Record<string, string | null> }[];
  labels: { text: string }[];
  sections: { text: string }[];
  aiLabelPresent: boolean;
  schedulingPresent: boolean;
}
interface Assistant {
  inspect(): Inspection;
  fill(data: unknown, base64: string): Promise<{ checks: Record<string, boolean>; fileEvidence: { method: string; sizeVerifiedAutomatically: boolean } }>;
  verify(data: unknown): Promise<{ checks: Record<string, boolean> }>;
}
let assistant: Assistant;
let clicks: number;
let inputEvents: number;
const countInput = () => inputEvents++;

beforeEach(() => {
  const html = readFileSync(resolve(dir, 'tests/tiktok-simulado.html'), 'utf8');
  document.body.innerHTML = new DOMParser().parseFromString(html, 'text/html').body.innerHTML;
  // Os testes de preenchimento começam na etapa pós-upload do simulado.
  document.body.appendChild(document.querySelector<HTMLTemplateElement>('#upload-fields')!.content.cloneNode(true));
  document.documentElement.lang = 'pt-BR';
  document.querySelector<HTMLDivElement>('#more-settings')!.hidden = false;
  document.querySelector('[data-e2e="schedule_container"]')!.appendChild(document.querySelector<HTMLTemplateElement>('#schedule-fields')!.content.cloneNode(true));
  // jsdom também não implementa execCommand. Adapta só edição da seleção; aceitação de input nativo é provada no smoke Chromium.
  Object.defineProperty(document, 'execCommand', { configurable: true, value: (command: string, _showUI: boolean, text: string) => {
    const selection = window.getSelection()!;
    const range = selection.getRangeAt(0);
    const node = document.createTextNode(command === 'insertLineBreak' ? '\n' : text);
    range.deleteContents(); range.insertNode(node); range.setStartAfter(node); range.collapse(true);
    selection.removeAllRanges(); selection.addRange(range);
    return true;
  } });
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
  Reflect.deleteProperty(document, 'execCommand');
});

it('preserva textos UI, atributos e títulos sem valores digitados nem identidade', () => {
  document.cookie = 'segredo=COOKIE-PRIVADO';
  document.body.insertAdjacentHTML('beforeend', `
    <h2>Capa do vídeo</h2><h3>Privacidade</h3><button data-e2e="publish-button" aria-label="Postar">Postar</button>
    <textarea placeholder="Adicione uma descrição" aria-label="Descrição" data-e2e="caption-input">LEGENDA-PRIVADA</textarea>
    <div data-e2e="user-info"><span>Marina Teste</span><span>@marina_teste</span></div>
    <button aria-label="Conta: Marina Teste (@marina_teste)">Marina Teste</button>
    <button aria-label="Ajuda pessoa@example.com">Ajuda pessoa@example.com</button>
    <button data-e2e="item-1234567890123456789">Identificador 1234567890123456789</button>
    <button>Meu episódio privado.mp4</button><h2>${'x'.repeat(81)}</h2>`);
  const fileInput = document.querySelector('input[type=file]')!;
  Object.defineProperty(fileInput, 'files', { value: [new File(['video'], 'Meu episódio privado.mp4')] });
  const before = document.body.innerHTML;
  const snapshot = assistant.inspect();
  const serialized = JSON.stringify(snapshot);
  for (const secret of ['LEGENDA-PRIVADA', 'Marina Teste', '@marina_teste', 'pessoa@example.com',
    '1234567890123456789', 'Meu episódio privado.mp4', 'x'.repeat(81), 'COOKIE-PRIVADO']) expect(serialized).not.toContain(secret);
  const publish = snapshot.controls.find(c => c.attributes['data-e2e'] === 'publish-button');
  expect(publish?.labels).toContain('Postar');
  expect(publish?.attributes['aria-label']).toBe('Postar');
  const caption = snapshot.controls.find(c => c.attributes['data-e2e'] === 'caption-input');
  expect(caption?.attributes.placeholder).toBe('Adicione uma descrição');
  expect(caption?.attributes['aria-label']).toBe('Descrição');
  expect(snapshot.sections.map(s => s.text)).toContain('Privacidade');
  expect(snapshot.sections.map(s => s.text)).toContain('Capa do vídeo');
  expect(snapshot.controls.find(c => c.role === 'combobox')?.attributes.role).toBe('combobox');
  expect(snapshot.controls.some(c => c.labels.includes('Programar'))).toBe(true);
  expect(snapshot.aiLabelPresent).toBe(true); expect(snapshot.schedulingPresent).toBe(true);
  expect(document.body.innerHTML).toBe(before);
  expect(clicks).toBe(0); expect(inputEvents).toBe(0);
});

it('redige identidade sem marcador pelo @ e valores repetidos em atributos da interface', () => {
  document.body.insertAdjacentHTML('beforeend', `
    <div><span>Bruno Sintético</span><span>@bruno_sintetico</span></div>
    <button aria-label="Abrir Bruno Sintético">Perfil de Bruno Sintético</button>
    <input aria-label="Descrição" value="frase pessoal digitada">
    <button placeholder="frase pessoal digitada" data-e2e="frase pessoal digitada">frase pessoal digitada</button>`);
  const serialized = JSON.stringify(assistant.inspect());
  for (const secret of ['Bruno Sintético', '@bruno_sintetico', 'frase pessoal digitada']) expect(serialized).not.toContain(secret);
  expect(serialized).toContain('Descrição');
  expect(clicks).toBe(0); expect(inputEvents).toBe(0);
});

it('preserva texto UI de 80 caracteres e redige acima do limite', () => {
  document.body.insertAdjacentHTML('beforeend', `<button aria-label="${'a'.repeat(80)}">${'a'.repeat(80)}</button><button placeholder="${'b'.repeat(81)}">${'b'.repeat(81)}</button>`);
  const serialized = JSON.stringify(assistant.inspect());
  expect(serialized).toContain('a'.repeat(80));
  expect(serialized).not.toContain('b'.repeat(81));
});

it('não vaza texto longo por fragmentos de spans', () => {
  document.body.insertAdjacentHTML('beforeend', `<button><span>${'c'.repeat(45)}</span><span>${'d'.repeat(45)}</span></button>`);
  const serialized = JSON.stringify(assistant.inspect());
  expect(serialized).not.toContain('c'.repeat(45));
  expect(serialized).not.toContain('d'.repeat(45));
});

it('preserva marcadores estáticos da conta enquanto redige nome e @ unidos', () => {
  document.body.insertAdjacentHTML('beforeend', '<a href="/@lucia_teste" role="link" data-e2e="profile-link">Lucia Teste @lucia_teste</a><button aria-label="Abrir Lucia Teste">Abrir perfil</button>');
  const snapshot = assistant.inspect();
  expect(JSON.stringify(snapshot)).not.toContain('Lucia Teste');
  expect(JSON.stringify(snapshot)).not.toContain('@lucia_teste');
  const profile = snapshot.controls.find(c => c.attributes['data-e2e'] === 'profile-link');
  expect(profile?.role).toBe('link');
  expect(profile?.attributes.role).toBe('link');
});

it('e-mail não transforma texto UI vizinho em nome da conta', () => {
  document.body.insertAdjacentHTML('beforeend', '<div><span>Ajuda e suporte</span><span>pessoa@example.com</span></div>');
  const serialized = JSON.stringify(assistant.inspect());
  expect(serialized).toContain('Ajuda e suporte');
  expect(serialized).not.toContain('pessoa@example.com');
});

it('mantém ações de interface no menu da conta sem expor o nome', () => {
  document.body.insertAdjacentHTML('beforeend', '<div data-e2e="user-info"><span>Marina Teste</span><span>@marina</span><button aria-label="Sair">Sair</button></div>');
  const snapshot = assistant.inspect();
  expect(JSON.stringify(snapshot)).not.toContain('Marina Teste');
  expect(JSON.stringify(snapshot)).not.toContain('@marina');
  expect(snapshot.controls.find(c => c.attributes['aria-label'] === 'Sair')?.labels).toContain('Sair');
});

it('inspeções repetidas captam a transição manual antes/depois do vídeo sem provocar eventos', () => {
  const html = readFileSync(resolve(dir, 'tests/tiktok-simulado.html'), 'utf8');
  document.body.innerHTML = new DOMParser().parseFromString(html, 'text/html').body.innerHTML;
  const before = assistant.inspect();
  expect(before.aiLabelPresent).toBe(false); expect(before.schedulingPresent).toBe(false);
  const upload = document.querySelector<HTMLInputElement>('input[type=file]')!;
  Object.defineProperty(upload, 'files', { value: [new File(['mp4'], 'privado.mp4')] });
  upload.dispatchEvent(new Event('change', { bubbles: true })); // pessoa simulada
  // Fixture da etapa pós-upload; o comportamento nativo de upload é exercitado pelo smoke.
  document.body.appendChild(document.querySelector<HTMLTemplateElement>('#upload-fields')!.content.cloneNode(true));
  const htmlAfterUpload = document.body.innerHTML;
  const after = assistant.inspect();
  expect(after.aiLabelPresent).toBe(true); expect(after.schedulingPresent).toBe(true);
  expect(after.sections.map(s => s.text)).toContain('Privacidade');
  expect(JSON.stringify(after)).not.toContain('privado.mp4');
  expect(assistant.inspect()).toEqual(after);
  expect(document.body.innerHTML).toBe(htmlAfterUpload);
  expect(inputEvents).toBe(0); expect(clicks).toBe(0);
});

it('detecta rótulo IA solto, mas não confunde legenda existente com declaração IA', () => {
  document.querySelector('[data-e2e="aigc_container"]')!.remove();
  document.querySelector('[contenteditable]')!.textContent = 'AI-generated content';
  expect(assistant.inspect().aiLabelPresent).toBe(false);
  document.body.insertAdjacentHTML('beforeend', '<span>AI-generated content</span><span>pessoa@example.com</span>');
  expect(assistant.inspect().aiLabelPresent).toBe(true);
  expect(JSON.stringify(assistant.inspect())).not.toContain('pessoa@example.com');
  expect(inputEvents).toBe(0); expect(clicks).toBe(0);
});

it.each(['Programar', 'Publicar', 'Schedule', 'Publish'])('preenche, confere e destaca %s sem clicar ou submeter', async text => {
  const final = document.getElementById('final')!; final.textContent = text;
  const result = await assistant.fill(data(), bytes.toString('base64'));
  expect(document.querySelector('[contenteditable]')!.textContent).toBe(data().caption + '\n\n' + data().tags.join(' '));
  expect(document.querySelector<HTMLInputElement>('#ai')!.checked).toBe(true);
  expect(document.querySelector<HTMLInputElement>('#schedule')!.checked).toBe(true);
  expect(document.querySelector<HTMLInputElement>('#now')!.checked).toBe(false);
  expect(document.querySelector<HTMLInputElement>('#schedule-date')!.value).toBe('15/10/2026');
  expect(document.querySelector<HTMLInputElement>('#schedule-time')!.value).toBe('19:00');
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
  if (field === 'ai') document.querySelector<HTMLInputElement>('#ai')!.checked = false;
  if (field === 'date') document.querySelector<HTMLInputElement>('#schedule-date')!.value = '16/10/2026';
  if (field === 'time') document.querySelector<HTMLInputElement>('#schedule-time')!.value = '18:59';
  if (field === 'file') Object.defineProperty(document.querySelector('input[type=file]')!, 'files', { value: [new File(['alterado'], 'outro.mp4')] });
  await expect(assistant.verify(data())).rejects.toThrow(`Conferência falhou: ${field}`);
  expect(clicks).toBe(0);
});
it('ambiguidade de descrição não escreve em campos nem publica', async () => {
  document.querySelector('[data-e2e="caption_container"]')!.insertAdjacentHTML('beforeend', '<textarea aria-label="Description"></textarea>');
  await expect(assistant.fill(data(), bytes.toString('base64'))).rejects.toThrow('2 candidatos');
  expect(document.querySelector('[contenteditable]')!.textContent).toBe(''); expect(clicks).toBe(0);
});
it.each(['type="submit"', ''])('submit disfarçado de switch (%s) não recebe clique', async type => {
  document.querySelector('[data-e2e="aigc_container"]')!.innerHTML = `<button ${type} role="switch" aria-label="AI-generated content" aria-checked="false"></button>`;
  await expect(assistant.fill(data(), bytes.toString('base64'))).rejects.toThrow('Controle inseguro');
  expect(clicks).toBe(0);
});

it.each(['Programar', 'Schedule'])('detecta agendamento %s sem campos de data/hora', text => {
  document.querySelector('#schedule-date')!.parentElement!.remove();
  document.querySelector('#schedule-time')!.parentElement!.remove();
  document.querySelector('[data-i18n="schedule"]')!.textContent = text;
  expect(assistant.inspect().schedulingPresent).toBe(true);
  expect(clicks).toBe(0); expect(inputEvents).toBe(0);
});

it('recusa editor sem edição nativa sem substituir o DOM por textContent', async () => {
  Reflect.deleteProperty(document, 'execCommand');
  const before = document.querySelector('#description')!.innerHTML;
  await expect(assistant.fill(data(), bytes.toString('base64'))).rejects.toThrow('edição nativa');
  expect(document.querySelector('#description')!.innerHTML).toBe(before);
  expect(clicks).toBe(0);
});

it.each(['name', 'size'])('recusa DataTransfer que não preserva %s', async field => {
  const upload = document.querySelector<HTMLInputElement>('input[type=file]')!;
  Object.defineProperty(upload, 'files', { configurable: true, get: () => [new File([field === 'size' ? 'menor' : bytes], field === 'name' ? 'outro.mp4' : 'teste.mp4')], set: () => undefined });
  await expect(assistant.fill(data(), bytes.toString('base64'))).rejects.toThrow('nome/tamanho');
  expect(document.querySelector('#description')!.textContent).toBe(''); expect(clicks).toBe(0);
});

it('usa MP4 manual sem input apenas com confirmação humana e status/nome correspondentes', async () => {
  document.querySelector('input[type=file]')!.remove();
  const status = document.querySelector<HTMLElement>('[data-e2e="upload_status_container"]')!;
  status.hidden = false; status.innerHTML = '<span>teste.mp4</span><span>Enviado (19.83MB)</span>';
  const manual = { ...data(), uploadMode: 'manual', manualFileConfirmed: true };
  const before = document.body.innerHTML;
  await expect(assistant.fill({ ...manual, manualFileConfirmed: false }, bytes.toString('base64'))).rejects.toThrow('confirme nome/tamanho');
  expect(document.body.innerHTML).toBe(before);
  const result = await assistant.fill(manual, bytes.toString('base64'));
  expect(result.fileEvidence).toMatchObject({ method: 'manual-human', sizeVerifiedAutomatically: false });
  status.querySelector('span')!.textContent = 'outro.mp4';
  await expect(assistant.verify(manual)).rejects.toThrow('Conferência falhou: file');
  status.querySelector('span')!.textContent = 'prefixo_teste.mp4';
  await expect(assistant.verify(manual)).rejects.toThrow('Conferência falhou: file');
  expect(clicks).toBe(0);
});

it('recusa DataTransfer ausente e pede escolha manual', async () => {
  document.querySelector('input[type=file]')!.remove();
  await expect(assistant.fill(data(), bytes.toString('base64'))).rejects.toThrow('use o modo manual');
  expect(document.querySelector('#description')!.textContent).toBe('');
});

it('preenche data EN e ignora campo de busca fora do contêiner de agendamento', async () => {
  document.documentElement.lang = 'en';
  document.querySelector('[data-i18n="schedule"]')!.textContent = 'Schedule';
  document.querySelector<HTMLInputElement>('#schedule-date')!.placeholder = 'MM/DD/YYYY';
  document.querySelector('[data-e2e="aigc_container"] span')!.textContent = 'AI-generated content';
  const search = document.querySelector<HTMLInputElement>('input[placeholder="Buscar locais"]')!;
  search.value = 'Não alterar';
  await assistant.fill(data(), bytes.toString('base64'));
  expect(document.querySelector<HTMLInputElement>('#schedule-date')!.value).toBe('10/15/2026');
  expect(search.value).toBe('Não alterar'); expect(clicks).toBe(0);
});

it('não clica ação final mesmo disfarçada de radio Programar', async () => {
  document.querySelector('#schedule')!.parentElement!.outerHTML = '<button type="button" role="radio" aria-label="Programar" data-e2e="post_video_button" aria-checked="false"></button>';
  const trap = document.querySelector('[role="radio"]')!;
  trap.addEventListener('click', () => clicks++);
  await expect(assistant.fill(data(), bytes.toString('base64'))).rejects.toThrow('Controle inseguro');
  expect(clicks).toBe(0);
});
