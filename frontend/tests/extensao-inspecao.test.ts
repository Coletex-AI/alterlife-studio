// Inspeção da tela do Flow pela extensão (extensao/alterlife-flow/inspect.js): só leitura. Roda o script num DOM
// simulado (jsdom) com um chrome.runtime falso e confere as travas: nenhuma chamada de ação no código, o texto do
// prompt não sai, botões de enviar/criar/gerar só são marcados, endereços sem query string.
// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const FILE = resolve(process.cwd(), "../extensao/alterlife-flow/inspect.js");
const SOURCE = readFileSync(FILE, "utf-8");
const CODE = SOURCE.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, ""); // sem comentários

type Listener = (message: unknown, sender: { id: string }, reply: (r: unknown) => void) => unknown;

function load(): Listener {
  let listener: Listener | null = null;
  const chromeStub = { runtime: { id: "ext", onMessage: { addListener: (fn: Listener) => (listener = fn) } } };
  delete (globalThis as Record<string, unknown>).__alterlifeInspect;
  new Function("chrome", CODE)(chromeStub);
  if (!listener) throw new Error("inspect.js não registrou o ouvinte");
  return listener;
}

function inspect(listener: Listener): Record<string, any> {
  let answer: any = null;
  listener({ type: "AL_INSPECT" }, { id: "ext" }, (r) => (answer = r));
  return answer;
}

describe("inspeção da tela do Flow (só leitura)", () => {
  it("o código não tem nenhuma chamada de ação", () => {
    for (const forbidden of [
      /\.click\s*\(/, /\.focus\s*\(/, /dispatchEvent/, /execCommand/, /\.value\s*=[^=]/, /insertText/,
      /\.submit\s*\(/, /setInputFiles|DataTransfer/, /innerHTML\s*=/, /textContent\s*=[^=]/, /fetch\s*\(/,
      /sendMessage/, /document\.cookie/, /localStorage|sessionStorage/,
    ]) {
      expect(CODE, String(forbidden)).not.toMatch(forbidden);
    }
  });

  it("lê campos, botões, menus e imagens; marca o botão de enviar; não leva o texto do prompt nem query string", () => {
    document.body.innerHTML = `
      <main>
        <div role="textbox" contenteditable="true" data-slate-editor="true" aria-label="Prompt" data-session="abc123">segredo do prompt</div>
        <input type="file" accept="image/*" multiple />
        <button aria-label="Criar">→</button>
        <button type="submit">Enviar</button>
        <button aria-haspopup="menu" aria-label="Modelo">Nano Banana Pro</button>
        <div role="listbox" aria-label="Proporção"><div role="option">9:16</div><div role="option">16:9</div></div>
        <img src="https://lh3.googleusercontent.com/abc=w768?sig=XYZ" width="300" height="500" />
        <button aria-label="Baixar">baixar</button>
      </main>`;
    // jsdom não calcula tamanho de imagem: simula a imagem gerada (768×1376) como no Flow.
    Object.defineProperty(HTMLImageElement.prototype, "naturalWidth", { configurable: true, get: () => 768 });
    Object.defineProperty(HTMLImageElement.prototype, "naturalHeight", { configurable: true, get: () => 1376 });
    const out = inspect(load());
    expect(out.ok).toBe(true);
    const r = out.relatorio;
    const json = JSON.stringify(r);
    expect(json).not.toContain("segredo do prompt");
    expect(json).not.toContain("abc123");
    expect(json).not.toContain("sig=XYZ");
    const campo = r.elementos.campos_de_texto[0];
    expect(campo).toMatchObject({ role: "textbox", aria_label: "Prompt", slate: true, texto_tamanho: 17 });
    expect(campo.data_attrs).toEqual(["data-slate-editor", "data-session"]);
    expect(r.elementos.entradas_de_arquivo[0]).toMatchObject({ accept: "image/*", multiple: true });
    const botoes = Object.fromEntries(r.elementos.botoes.map((b: any) => [b.rotulo, b.parece_enviar]));
    expect(botoes).toMatchObject({ Criar: true, Enviar: true, Modelo: false, Baixar: false });
    const menus = r.elementos.menus_e_seletores.map((m: any) => m.rotulo);
    expect(menus).toEqual(expect.arrayContaining(["Modelo", "Proporção"]));
    expect(r.elementos.menus_e_seletores.find((m: any) => m.rotulo === "Proporção").opcoes_visiveis).toEqual(["9:16", "16:9"]);
    expect(r.elementos.imagens[0].src).toBe("https://lh3.googleusercontent.com/abc=w768");
    expect(r.travas.length).toBeGreaterThan(0);
  });

  it("tela de conversa: lê o texto visível das mensagens (para comparar com o pacote), não o campo de digitação", () => {
    const enviado = "Imagem de referência — Personagem: Alba (lichia)\nDireção de arte: Animação 3D cinematográfica.";
    document.body.innerHTML = `
      <nav><a aria-selected="true">Todas as mídias</a><a>Personagens</a><a>Cenas</a></nav>
      <main><img alt="Alba (lichia), personagem 3D com cabeça de lichia, vestido creme" src="/m/1.jpg"></main>
      <aside id="painel">
        <h2>Sessão sem título</h2>
        <div class="msg-usuario"><p>${enviado}</p></div>
        <div class="msg-assistente"><p>Vou criar uma imagem de uma personagem com cabeça de lichia em estilo 3D.</p></div>
        <div role="textbox" contenteditable="true" aria-label="O que você quer criar?">rascunho não enviado do usuário</div>
      </aside>`;
    // jsdom não tem layout: o painel ocupa a altura da janela e tudo está visível.
    const rect = { left: 0, top: 0, right: 300, bottom: 900, width: 300, height: 900, x: 0, y: 0, toJSON() {} };
    const original = Element.prototype.getBoundingClientRect;
    Element.prototype.getBoundingClientRect = () => rect as DOMRect;
    try {
      const r = inspect(load()).relatorio;
      const textos = r.conversa.blocos.map((b: any) => b.texto_longo);
      expect(r.conversa.achado).toBe(true);
      expect(r.conversa.titulo).toBe("Sessão sem título");
      expect(textos).toEqual(expect.arrayContaining([enviado, "Vou criar uma imagem de uma personagem com cabeça de lichia em estilo 3D."]));
      expect(JSON.stringify(r)).not.toContain("rascunho não enviado");
      expect(r.navegacao.itens.map((i: any) => i.rotulo)).toEqual(expect.arrayContaining(["Todas as mídias", "Personagens", "Cenas"]));
      expect(r.navegacao.textos_de_midia[0].alt).toContain("cabeça de lichia");
    } finally {
      Element.prototype.getBoundingClientRect = original;
    }
  });

  it("ignora mensagens de fora da extensão e de outro tipo", () => {
    const listener = load();
    let answered = false;
    listener({ type: "AL_INSPECT" }, { id: "outra" }, () => (answered = true));
    listener({ type: "AL_SUBMIT" }, { id: "ext" }, () => (answered = true));
    expect(answered).toBe(false);
  });
});
