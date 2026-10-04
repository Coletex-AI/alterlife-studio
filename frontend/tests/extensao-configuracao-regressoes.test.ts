// Modo direto do Flow (extensao/alterlife-flow/direto.js): um único ponto de clique, com as travas; leitura das
// configurações sem escolher nada; Agente ligado recusa; blocos novos x linha de base (falha antiga não conta).
// Roda o script num DOM simulado (jsdom).
// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

const DIR = resolve(process.cwd(), "../extensao/alterlife-flow");
const DIRETO = readFileSync(resolve(DIR, "direto.js"), "utf-8");
const SELECTORS = readFileSync(resolve(DIR, "selectors.js"), "utf-8");
const CODE = DIRETO.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");

type Listener = (m: unknown, s: { id: string }, r: (x: any) => void) => unknown;
function load(): Listener {
  let listener: Listener | null = null;
  delete (globalThis as Record<string, unknown>).__alterlifeDireto;
  new Function(SELECTORS)();
  new Function("chrome", CODE)({ runtime: { id: "ext", onMessage: { addListener: (fn: Listener) => (listener = fn) } } });
  return listener!;
}
const call = (l: Listener, message: unknown) => new Promise<any>((done) => {
  if (l(message, { id: "ext" }, done) !== true) done({ ok: false, error: "mensagem sem resposta" });
});

const BOX = `
  <main><flow-image-tile><img src="https://flow.google.com/asb/antigo=s512-rw"></flow-image-tile>
    <flow-image-tile><div>Não foi possível gerar. <button>Tentar novamente</button></div></flow-image-tile></main>
  <flow-base-prompt-box>
    <flow-rich-text-editor><div contenteditable="true"></div></flow-rich-text-editor>
    <button aria-label="Agente" aria-pressed="false">Agente</button>
    <button aria-label="Gatilho de configurações">🍌 Nano Banana Pro x2</button>
    <flow-generate-icon-button><button aria-label="Iniciar geração">→</button></flow-generate-icon-button>
  </flow-base-prompt-box>`;

const original = Element.prototype.getBoundingClientRect;

// Estado independente do script: o menu se reconstrói a cada troca, como os overlays do Flow.
function adjustableMenu({ unavailable = "", ignore = "", dropdown = true } = {}) {
  const state: Record<string, any> = { mode: "Imagem", video_mode: "Elementos", model: "Nano Banana Pro", aspect: "16:9", count: 2, resolution: "720p", duration_s: 8 };
  const old = document.querySelector("button[aria-label='Gatilho de configurações']")!;
  const trigger = old.cloneNode(false) as HTMLButtonElement;
  old.replaceWith(trigger);
  const update = () => { trigger.textContent = state.mode === "Imagem" ? `${state.model} x${state.count}` : `Vídeo 720p ${state.duration_s}s x${state.count}`; };
  let clicks = 0;
  const render = () => {
    document.querySelectorAll(".cdk-overlay-container").forEach((c) => c.remove());
    const container = document.createElement("div");
    container.className = "cdk-overlay-container";
    container.innerHTML = '<div class="cdk-overlay-pane"><div role="dialog"></div></div>';
    const menu = container.querySelector("[role=dialog]")!;
    const options = (key: string, values: any[]) => {
      values.forEach((value) => {
        const b = document.createElement("button");
        b.setAttribute("role", "radio");
        b.setAttribute("aria-checked", String(state[key] === value));
        b.innerHTML = `<mat-icon>${key === "video_mode" ? "crop_free" : "tune"}</mat-icon> ${key === "count" ? `x${value}` : key === "duration_s" ? `${value}s` : value}`;
        b.disabled = String(value) === unavailable;
        b.addEventListener("click", () => { clicks++; if (String(value) !== ignore) { state[key] = value; if (key === "mode") state.model = value === "Vídeo" ? "Veo 3.1 Lite" : "Nano Banana Pro"; } update(); render(); });
        menu.appendChild(b);
      });
    };
    options("mode", ["Imagem", "Vídeo"]);
    options("aspect", ["16:9", "9:16"]);
    options("count", [1, 2]);
    const models = state.mode === "Imagem" ? ["Nano Banana Pro", "Nano Banana 2"] : ["Omni 1.1 Flash", "Veo 3.1 Lite"];
    if (!dropdown) options("model", models);
    else {
      const selector = document.createElement("button");
      selector.setAttribute("aria-haspopup", "menu");
      selector.textContent = state.model;
      selector.addEventListener("click", () => {
        const sub = document.createElement("div");
        sub.className = "cdk-overlay-pane";
        sub.setAttribute("role", "menu");
        for (const model of models) {
          const option = document.createElement("button");
          option.setAttribute("role", "menuitem");
          option.innerHTML = `<mat-icon>movie</mat-icon> ${model}`;
          option.addEventListener("click", () => { state.model = model; sub.remove(); update(); render(); });
          sub.appendChild(option);
        }
        document.body.appendChild(sub);
      });
      menu.appendChild(selector);
    }
    if (state.mode === "Vídeo") {
      options("video_mode", ["Frames", "Elementos"]);
      options("resolution", ["720p", "1080p"]);
      options("duration_s", [8, 10]);
    }
    menu.insertAdjacentHTML("beforeend", `<div>A geração vai usar ${state.mode === "Imagem" ? 0 : state.model === "Omni 1.1 Flash" ? 15 : 12} créditos</div>`);
    document.body.appendChild(container);
  };
  update();
  trigger.addEventListener("click", render);
  return { state, render, sync: update, clicks: () => clicks };
}

const VIDEO = { mode: "Vídeo", video_mode: "Frames", model: "Omni 1.1 Flash", aspect: "9:16", count: 1, resolution: "720p", duration_s: 10, cost_credits: 15 };
const counts = { enviar: 0, opcoes: 0, tentar: 0 };
beforeEach(() => {
  const rect = { left: 0, top: 0, right: 10, bottom: 10, width: 10, height: 10, x: 0, y: 0, toJSON() {} };
  Element.prototype.getBoundingClientRect = () => rect as DOMRect;
  Object.assign(counts, { enviar: 0, opcoes: 0, tentar: 0 });
  document.body.innerHTML = BOX;
  document.querySelector("flow-generate-icon-button button")!.addEventListener("click", () => counts.enviar++);
  document.querySelector("flow-image-tile button")!.addEventListener("click", () => counts.tentar++);
  // Menu do gatilho, como overlay: formato, quantidade e custo; Esc fecha.
  document.querySelector("button[aria-label='Gatilho de configurações']")!.addEventListener("click", () => {
    const c = document.createElement("div");
    c.className = "cdk-overlay-container";
    c.innerHTML = `<div class="cdk-overlay-pane"><div role="dialog">
      <button role="tab" aria-selected="true">Imagem</button><button role="tab" aria-selected="false">Vídeo</button>
      <button role="radio" aria-checked="false">16:9</button><button role="radio" aria-checked="true">9:16</button>
      <button role="radio" aria-checked="false">x1</button><button role="radio" aria-checked="true">x2</button>
      <div>Esta geração usará 2 créditos</div></div></div>`;
    c.querySelectorAll("[role='radio'], [role='tab']").forEach((b) => b.addEventListener("click", () => counts.opcoes++));
    document.body.appendChild(c);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") document.querySelectorAll(".cdk-overlay-container").forEach((c) => c.remove());
  });
});
afterEach(() => {
  Element.prototype.getBoundingClientRect = original;
});

describe("modo direto do Flow pela fila", () => {
  it("lê rótulos com ícones sem confundir Frames com o nome crop_free", async () => {
    const menu = adjustableMenu();
    Object.assign(menu.state, VIDEO); menu.sync();
    const result = await call(load(), { type: "AL_DIR_SETTINGS", fresh: true });
    expect(result.settings.video_mode).toBe("Frames");
    expect(result.settings.model).toBe("Omni 1.1 Flash");
    expect(menu.clicks()).toBe(0);
  });

  it("configura imagem → vídeo antes do envio e confirma cada opção mesmo com menu reconstruído", async () => {
    const menu = adjustableMenu();
    const l = load();
    expect((await call(l, { type: "AL_DIR_ADJUST", expected: VIDEO })).ok).toBe(true);
    const result = await call(l, { type: "AL_DIR_SETTINGS", fresh: true });
    expect(result.settings).toEqual({ mode: "Vídeo", video_mode: "Frames", model: "Omni 1.1 Flash", aspect: "9:16", count: 1, resolution: "720p", duration_s: 10 });
    expect(result.cost_credits).toBe(15);
    expect(menu.state).toMatchObject({ mode: "Vídeo", video_mode: "Frames", model: "Omni 1.1 Flash", aspect: "9:16", count: 1, resolution: "720p", duration_s: 10 });
    expect(counts.enviar).toBe(0);
    expect(counts.tentar).toBe(0);
    expect(document.querySelector(".cdk-overlay-container")).toBeNull();
  });

  it("configura vídeo → imagem e não mantém leitura antiga do modelo", async () => {
    const menu = adjustableMenu();
    Object.assign(menu.state, VIDEO); menu.sync();
    const l = load();
    await call(l, { type: "AL_DIR_SETTINGS", fresh: true });
    const expected = { mode: "Imagem", model: "Nano Banana 2", aspect: "9:16", count: 1, cost_credits: 0 };
    expect((await call(l, { type: "AL_DIR_ADJUST", expected })).ok).toBe(true);
    const result = await call(l, { type: "AL_DIR_SETTINGS", fresh: true });
    expect(result.settings).toEqual({ mode: "Imagem", model: "Nano Banana 2", aspect: "9:16", count: 1 });
    expect(result.cost_credits).toBe(0);
    expect(counts.enviar).toBe(0);
  });

  it("seleciona modelo num submenu e confere o modelo exibido quando o submenu fecha", async () => {
    adjustableMenu({ dropdown: true });
    const l = load();
    expect((await call(l, { type: "AL_DIR_ADJUST", expected: VIDEO })).ok).toBe(true);
    const result = await call(l, { type: "AL_DIR_SETTINGS", fresh: true });
    expect(result.settings.model).toBe("Omni 1.1 Flash");
    expect(result.cost_credits).toBe(15);
    expect(counts.enviar).toBe(0);
    expect(document.querySelector("[role=menu]")).toBeNull();
  });

  it("informa custo real divergente sem fabricar o custo esperado nem gerar", async () => {
    const menu = adjustableMenu();
    Object.assign(menu.state, VIDEO, { model: "Veo 3.1 Lite" }); menu.sync();
    const l = load();
    expect((await call(l, { type: "AL_DIR_ADJUST", expected: { ...VIDEO, model: "Veo 3.1 Lite", cost_credits: 15 } })).ok).toBe(true);
    const result = await call(l, { type: "AL_DIR_SETTINGS", fresh: true });
    expect(result.ok).toBe(true);
    expect(result.cost_credits).toBe(12);
    expect(counts.enviar).toBe(0);
  });

  it("não reaplica opções quando a caixa já está configurada corretamente", async () => {
    const menu = adjustableMenu();
    Object.assign(menu.state, VIDEO); menu.sync();
    const result = await call(load(), { type: "AL_DIR_ADJUST", expected: VIDEO });
    expect(result.ok).toBe(true);
    expect(menu.clicks()).toBe(0);
    expect(counts.enviar).toBe(0);
  });

  it("preserva referência que já estava anexada antes da preparação", async () => {
    const menu = adjustableMenu();
    document.querySelector("flow-base-prompt-box")!.insertAdjacentHTML("beforeend", '<flow-image-ingredient-chip><img src="https://example.com/ref.png"></flow-image-ingredient-chip>');
    const result = await call(load(), { type: "AL_DIR_ADJUST", expected: VIDEO });
    expect(result.ok).toBe(false);
    expect(result.error).toMatch(/caixa não está vazia/);
    expect(menu.clicks()).toBe(0);
    expect(document.querySelector("flow-image-ingredient-chip")).not.toBeNull();
  });

  it("recusa configurações simultâneas enquanto aguarda confirmação de uma opção", async () => {
    adjustableMenu({ ignore: "Frames" });
    const l = load();
    const first = call(l, { type: "AL_DIR_ADJUST", expected: VIDEO });
    await new Promise((r) => setTimeout(r, 10));
    expect((await call(l, { type: "AL_DIR_ADJUST", expected: VIDEO })).error).toMatch(/já estou ajustando/);
    expect((await first).ok).toBe(false);
    expect(counts.enviar).toBe(0);
  });

  it("fresh também invalida a leitura de imagem quando o menu muda sem mudar o gatilho", async () => {
    const menu = adjustableMenu();
    const l = load();
    await call(l, { type: "AL_DIR_SETTINGS" });
    menu.state.aspect = "9:16";
    expect((await call(l, { type: "AL_DIR_SETTINGS", fresh: true })).settings.aspect).toBe("9:16");
  });

  it("recusa opção indisponível e fecha o menu sem enviar", async () => {
    adjustableMenu({ unavailable: "Frames" });
    const result = await call(load(), { type: "AL_DIR_ADJUST", expected: VIDEO });
    expect(result.ok).toBe(false);
    expect(result.error).toMatch(/Frames/);
    expect(counts.enviar).toBe(0);
    expect(document.querySelector(".cdk-overlay-container")).toBeNull();
  });

  it("não aceita clique ignorado como configuração aplicada", async () => {
    adjustableMenu({ ignore: "Frames" });
    const result = await call(load(), { type: "AL_DIR_ADJUST", expected: VIDEO });
    expect(result.ok).toBe(false);
    expect(result.error).toMatch(/Frames/);
    expect(counts.enviar).toBe(0);
  });

  it("preserva comando do usuário e não muda opções com a caixa ocupada", async () => {
    const menu = adjustableMenu();
    document.querySelector("[contenteditable]")!.textContent = "Meu comando";
    const result = await call(load(), { type: "AL_DIR_ADJUST", expected: VIDEO });
    expect(result.ok).toBe(false);
    expect(result.error).toMatch(/caixa não está vazia/);
    expect(menu.clicks()).toBe(0);
    expect(document.querySelector("[contenteditable]")!.textContent).toBe("Meu comando");
  });

  it("recusa configurar com Agente ligado ou parâmetros ausentes", async () => {
    const menu = adjustableMenu();
    const l = load();
    expect((await call(l, { type: "AL_DIR_ADJUST" })).error).toMatch(/parâmetros/);
    document.body.insertAdjacentHTML("beforeend", "<flow-creative-agent-prompt-box></flow-creative-agent-prompt-box>");
    expect((await call(l, { type: "AL_DIR_ADJUST", expected: VIDEO })).error).toMatch(/Agente/);
    expect(menu.clicks()).toBe(0);
  });
});
