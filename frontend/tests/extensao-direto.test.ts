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
const call = (l: Listener, message: unknown) => new Promise<any>((done) => l(message, { id: "ext" }, done));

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
  it("espera as duas referências do vídeo carregarem depois do texto do histórico", async () => {
    document.body.innerHTML = `<flow-video-tile><img src="https://flow-content.google/image/video"></flow-video-tile>`;
    document.querySelector("img")!.addEventListener("click", () => {
      window.history.pushState({}, "", "/project/teste/edit/0aa34dcc-e690-4a4c-92b8-a85b9196be35");
      document.body.innerHTML = `<flow-scene-builder><flow-editor-history-panel><flow-editor-history-step-video><flow-video-tile><img alt="Miniatura do vídeo gerada"></flow-video-tile><flow-expandable-prompt>pedido completo</flow-expandable-prompt><flow-ingredient-bar></flow-ingredient-bar></flow-editor-history-step-video></flow-editor-history-panel></flow-scene-builder>`;
      setTimeout(() => { document.querySelector("flow-ingredient-bar")!.innerHTML = `<flow-image-ingredient-chip><img alt="Imagem do elemento" src="https://flow-content.google/image/56d966c9-d473-49da-89b5-db750b151fd1"></flow-image-ingredient-chip><flow-image-ingredient-chip><img alt="Imagem do elemento" src="https://flow-content.google/image/ef63e553-e56e-4ce3-9cc6-00771a96915a"></flow-image-ingredient-chip>`; }, 50);
    });
    const result = await call(load(), { type: "AL_DIR_DETAILS", key: "https://flow-content.google/image/video", expected_ref_count: 2 });
    expect(result.history_ref_count).toBe(2);
    expect(result.history_ref_ids).toEqual(["56d966c9-d473-49da-89b5-db750b151fd1", "ef63e553-e56e-4ce3-9cc6-00771a96915a"]);
    window.history.pushState({}, "", "/");
  });
  it("busca de vídeo ignora imagens antigas que mudaram de endereço e não confunde sua carga com progresso do vídeo", async () => {
    document.body.innerHTML = `<flow-image-tile><img src="https://flow-content.google/image/imagem-antiga"></flow-image-tile><flow-image-tile><span>Processando</span></flow-image-tile><flow-video-tile><img src="https://flow-content.google/image/video-novo"></flow-video-tile>`;
    document.querySelectorAll("img").forEach(img => {
      Object.defineProperty(img, "complete", { value: true });
      Object.defineProperty(img, "naturalWidth", { value: 720 });
    });
    const l = load();
    const r = await call(l, { type: "AL_DIR_RESULTS", baseline: ["endereco-antigo"], media: "video" });
    expect(r.novos).toHaveLength(1);
    expect(r.carregados).toEqual(["https://flow-content.google/image/video-novo"]);
    expect(r.em_progresso).toBe(0);
    expect(r.grade_visivel).toBe(true);
  });
  it("só dois cliques no código: o ponto de clique com as travas e o fundo de menu ao fechar", () => {
    expect(CODE.match(/\.click\(\)/g)).toHaveLength(2);
    expect(CODE).toMatch(/function clicar\(el, motivo\)/);
    expect(CODE).toMatch(/fundo\.click\(\)/);
    expect(SELECTORS).toMatch(/neverClick: \/\^\(salvar\|save\|enviar m\[ií\]dia\|upload\|tentar novamente/);
    // Enviar: só pela entrada confiável — Enter no campo uma vez e, sem aceite, um clique em “Iniciar geração”.
    expect(CODE.match(/confiavel\("enter", ed, "enviar"\)/g)).toHaveLength(1);
    expect(CODE.match(/confiavel\("clique", enviarBotao\(caixa\(\)\), "enviar"\)/g)).toHaveLength(1);
    expect(CODE).toMatch(/if \(ehEnviar\) throw new Error/);
    expect(CODE).not.toMatch(/sequenciaDeClique|enterNoCampo|key: "Enter"/);
  });

  it("verificação sem clicar: caixa com o pedido inteiro e grade igual = não aceito; caixa vazia = não afirma", async () => {
    const l = load();
    const antes = await call(l, { type: "AL_DIR_STATE" });
    document.querySelector("[contenteditable]")!.textContent = "Imagem de referência — x";
    const pedido = { type: "AL_DIR_UNSENT", text: "Imagem de referência — x", refs: 0, baseline: antes.blocos };
    expect((await call(l, { ...pedido, esperados: [] })).intacto).toBe(true); // anexos conferidos (nenhum, neste pedido)
    // Sem a conferência dos anexos (ids, posições, funções), a quantidade não basta para afirmar “não aceito”.
    expect((await call(l, pedido)).intacto).toBe(false);
    document.querySelector("[contenteditable]")!.textContent = "";
    expect((await call(l, { ...pedido, esperados: [] })).intacto).toBe(false);
  });

  it("lê modo, formato, quantidade, modelo e custo sem escolher nada, e fecha o menu", async () => {
    const lido = await call(load(), { type: "AL_DIR_SETTINGS" });
    expect(lido.settings).toEqual({ mode: "Imagem", aspect: "9:16", count: 2, model: "Nano Banana Pro" });
    expect(lido.agent_on).toBe(false);
    expect(lido.cost_credits).toBe(2);
    expect(lido.cost_text).toBe("2 créditos");
    expect(counts.opcoes).toBe(0);
    expect(document.querySelector(".cdk-overlay-container")).toBeNull();
  });

  it("o menu do gatilho abre uma vez: a leitura seguinte, com o gatilho igual, não abre de novo", async () => {
    let aberturas = 0;
    document.querySelector("button[aria-label='Gatilho de configurações']")!.addEventListener("click", () => aberturas++);
    const l = load();
    const primeira = await call(l, { type: "AL_DIR_SETTINGS" });
    const segunda = await call(l, { type: "AL_DIR_SETTINGS" });
    expect(aberturas).toBe(1);
    expect(segunda.settings).toEqual(primeira.settings);
    expect(segunda.cost_text).toBe("2 créditos");
    expect(segunda.fonte).toMatch(/última leitura do menu/);
    // O gatilho mudou (outra quantidade): lê de novo.
    document.querySelector("button[aria-label='Gatilho de configurações']")!.textContent = "🍌 Nano Banana Pro x1";
    await call(l, { type: "AL_DIR_SETTINGS" });
    expect(aberturas).toBe(2);
  });

  it("vídeo: lê Frames, modelo, 720p, duração e o rótulo do custo; a conferência final (fresh) abre o menu de novo", async () => {
    // Gatilho de vídeo como o Flow mostra (“Vídeo · 720p · 10s ▯ x1”): sem o modelo. O menu tem Frames/Elementos,
    // o modelo, a resolução, a duração e “A geração vai usar N créditos”.
    const velho = document.querySelector("button[aria-label='Gatilho de configurações']")!;
    const gatilho = velho.cloneNode(false) as HTMLButtonElement;
    gatilho.textContent = "Vídeo · 720p · 10s ▯ x1";
    velho.replaceWith(gatilho);
    let custo = 15;
    let aberturas = 0;
    gatilho.addEventListener("click", () => {
      aberturas++;
      const c = document.createElement("div");
      c.className = "cdk-overlay-container";
      c.innerHTML = `<div class="cdk-overlay-pane"><div role="dialog">
        <button role="tab" aria-selected="false">Imagem</button><button role="tab" aria-selected="true">Vídeo</button>
        <button role="tab" aria-selected="true">Frames</button><button role="tab" aria-selected="false">Elementos</button>
        <button role="radio" aria-checked="false">16:9</button><button role="radio" aria-checked="true">9:16</button>
        <button role="radio" aria-checked="true">x1</button>
        <button>Omni 1.1 Flash</button>
        <button role="radio" aria-checked="true">720p</button>
        <button role="radio" aria-checked="false">8s</button><button role="radio" aria-checked="true">10s</button>
        <div>A geração vai usar ${custo} créditos</div></div></div>`;
      document.body.appendChild(c);
    });
    const l = load();
    const lido = await call(l, { type: "AL_DIR_SETTINGS" });
    expect(lido.settings).toEqual({ mode: "Vídeo", aspect: "9:16", count: 1, model: "Omni 1.1 Flash", video_mode: "Frames", resolution: "720p", duration_s: 10 });
    expect(lido.cost_credits).toBe(15);
    // Sem “fresh”, o gatilho igual reaproveita a leitura; com “fresh” (antes de enviar um vídeo), lê o menu de novo.
    custo = 12;
    expect((await call(l, { type: "AL_DIR_SETTINGS" })).cost_credits).toBe(15);
    expect(aberturas).toBe(1);
    const final = await call(l, { type: "AL_DIR_SETTINGS", fresh: true });
    expect(aberturas).toBe(2);
    expect(final.cost_credits).toBe(12);
    expect(document.querySelector(".cdk-overlay-container")).toBeNull();
  });

  it("ajusta a caixa pelo menu (ícones por ligadura, lista de modelos) e a leitura nova confere; nada é enviado", async () => {
    // Como no Flow real: o texto dos botões traz o nome do ícone (“crop_free Frames”). O menu reage aos cliques.
    const velho = document.querySelector("button[aria-label='Gatilho de configurações']")!;
    const gatilho = velho.cloneNode(false) as HTMLButtonElement;
    velho.replaceWith(gatilho);
    const st = { mode: "Imagem", vmode: "Frames", aspect: "9:16", model: "Nano Banana Pro", res: "360p", dur: "4s", count: "x1" };
    const custo = () => (st.mode === "Imagem" ? 0 : ({ "4s": 7, "6s": 10, "8s": 12, "10s": 15 } as Record<string, number>)[st.dur]);
    const ic = (nome: string) => `<mat-icon class="google-symbols">${nome}</mat-icon>`;
    const opt = (grupo: keyof typeof st, valor: string, icone = "") =>
      `<button role="radio" data-g="${grupo}" data-v="${valor}" aria-checked="${st[grupo] === valor}">${icone ? ic(icone) : ""}${valor}</button>`;
    const pintarGatilho = () => {
      gatilho.textContent = st.mode === "Imagem" ? `${st.model} ${st.count}` : `Vídeo · ${st.res} · ${st.dur} ${st.count}`;
    };
    const pintar = () => {
      document.querySelector(".cdk-overlay-container")?.remove();
      const c = document.createElement("div");
      c.className = "cdk-overlay-container";
      c.innerHTML = `<div class="cdk-overlay-pane"><div role="dialog">
        ${opt("mode", "Imagem", "image")}${opt("mode", "Vídeo", "videocam")}
        ${st.mode === "Vídeo" ? opt("vmode", "Frames", "crop_free") + opt("vmode", "Elementos", "category") : ""}
        ${opt("aspect", "16:9", "crop_16_9")}${opt("aspect", "9:16", "crop_portrait")}
        <button aria-haspopup="listbox" id="modelo">${st.model}${ic("arrow_drop_down")}</button>
        ${st.mode === "Vídeo" ? opt("res", "360p", "info") + opt("res", "720p") + ["4s", "6s", "8s", "10s"].map((d) => opt("dur", d)).join("") : ""}
        ${opt("count", "x1")}${opt("count", "x2")}
        <div>A geração vai usar ${custo()} créditos</div></div></div>`;
      c.querySelectorAll<HTMLElement>("[data-g]").forEach((b) =>
        b.addEventListener("click", () => {
          (st as Record<string, string>)[b.dataset.g!] = b.dataset.v!;
          if (b.dataset.g === "mode") st.model = b.dataset.v === "Vídeo" ? "Veo 3.1 Fast" : "Nano Banana Pro";
          pintarGatilho();
          pintar();
        }),
      );
      c.querySelector("#modelo")!.addEventListener("click", () => {
        const lista = document.createElement("div");
        lista.className = "cdk-overlay-pane";
        const nomes = st.mode === "Vídeo" ? ["Omni 1.1 Flash", "Veo 3.1 Lite", "Veo 3.1 Fast", "Veo 3.1 Quality"] : ["Nano Banana 2", "Nano Banana Pro"];
        lista.innerHTML = `<div role="listbox">${nomes.map((n) => `<div role="option">${n}</div>`).join("")}</div>`;
        lista.querySelectorAll<HTMLElement>("[role='option']").forEach((o) =>
          o.addEventListener("click", () => {
            st.model = o.textContent!;
            lista.remove();
            pintar();
          }),
        );
        c.appendChild(lista);
      });
      document.body.appendChild(c);
    };
    pintarGatilho();
    gatilho.addEventListener("click", pintar);
    const enviar = document.querySelector("flow-generate-icon-button button")!;
    let enviados = 0;
    enviar.addEventListener("click", () => enviados++);

    const l = load();
    const ajuste = await call(l, {
      type: "AL_DIR_ADJUST",
      expected: { mode: "Vídeo", video_mode: "Frames", aspect: "9:16", count: 1, model: "Omni 1.1 Flash", resolution: "720p", duration_s: 10 },
    });
    expect(ajuste.ok).toBe(true);
    expect(ajuste.passos).toEqual(["modo: escolhido", "modelo: escolhido", "resolução: escolhido", "duração: escolhido"]);
    expect(st).toEqual({ mode: "Vídeo", vmode: "Frames", aspect: "9:16", model: "Omni 1.1 Flash", res: "720p", dur: "10s", count: "x1" });
    expect(document.querySelector(".cdk-overlay-container")).toBeNull();
    // A leitura nova lê Frames apesar do ícone no texto (antes, “crop_free Frames” não era reconhecido).
    const lido = await call(l, { type: "AL_DIR_SETTINGS", fresh: true });
    expect(lido.settings).toEqual({ mode: "Vídeo", aspect: "9:16", count: 1, model: "Omni 1.1 Flash", video_mode: "Frames", resolution: "720p", duration_s: 10 });
    expect(lido.cost_credits).toBe(15);
    // Já como a fila pede: o ajuste não muda nada.
    expect((await call(l, { type: "AL_DIR_ADJUST", expected: { mode: "Vídeo", video_mode: "Frames", aspect: "9:16", count: 1, model: "Omni 1.1 Flash", resolution: "720p", duration_s: 10 } })).passos).toEqual([]);
    expect(enviados).toBe(0);
  });

  it("Frames real: o Início cheio vira chip sem rótulo (achado pela posição, contado uma vez); a caixa é esvaziada antes do item", async () => {
    // Barra como na inspeção de 04/10/2026: [chip “Elemento de imagem” com a miniatura] [trocar] [botão vazio “Fim”].
    const box = document.querySelector("flow-base-prompt-box")!;
    box.insertAdjacentHTML(
      "afterbegin",
      `<flow-ingredient-bar><div>
        <div><flow-image-ingredient-chip><button aria-label="Elemento de imagem" class="chip-container"><div>
          <img alt="Imagem do elemento" src="https://flow-content.google/image/56d966c9-d473-49da-89b5-db750b151fd1"></div>
          <mat-icon>cancel</mat-icon></button></flow-image-ingredient-chip></div>
        <button aria-label="Trocar o primeiro e o último frame"><mat-icon>swap_horiz</mat-icon></button>
        <div><button class="empty-chip">Fim</button></div>
      </div></flow-ingredient-bar>
      <button aria-label="Apagar comando" class="clear-button"><mat-icon>close</mat-icon></button>`,
    );
    document.querySelector("[contenteditable]")!.textContent = "sobra de um teste à mão";
    let apagou = 0;
    document.querySelector("button[aria-label='Apagar comando']")!.addEventListener("click", () => {
      apagou++;
      document.querySelector("[contenteditable]")!.textContent = "";
      document.querySelector("flow-image-ingredient-chip")!.outerHTML = `<button class="empty-chip">Início</button>`;
    });
    const l = load();
    expect((await call(l, { type: "AL_DIR_STATE" })).anexos).toBe(1); // o espaço cheio (chip sem rótulo) conta uma vez
    const limpa = await call(l, { type: "AL_DIR_RESET" });
    expect(limpa).toEqual({ ok: true, limpou: true, antes: { texto: 23, anexos: 1 } });
    expect(apagou).toBe(1);
    const depois = await call(l, { type: "AL_DIR_STATE" });
    expect(depois.anexos).toBe(0);
    expect(depois.texto_tamanho).toBe(0);
    // Já vazia: não clica em nada.
    expect(await call(l, { type: "AL_DIR_RESET" })).toEqual({ ok: true, limpou: false });
    expect(apagou).toBe(1);
    expect(counts.enviar).toBe(0);
  });

  it("editor de VÍDEO (sem player): lê o histórico e baixa por “720p Tamanho original”, nunca “Aprimorada” nem GIF", async () => {
    window.history.pushState({}, "", "/project/5a878cfb/edit/0aa34dcc-e690-4a4c-92b8-a85b9196be35");
    // Como no Flow real (inspeção 04/10/2026): o editor de vídeo é flow-scene-builder, sem flow-editor-page nem player.
    document.body.innerHTML = `
      <flow-project-shell><flow-editor-dispatcher><flow-scene-builder>
        <flow-editor-header><header><button aria-label="Baixar mídia" aria-haspopup="menu"><mat-icon>download</mat-icon></button></header></flow-editor-header>
        <flow-thumbnail-strip><img src="data:image/png;base64,AA"></flow-thumbnail-strip>
        <flow-editor-history-panel><div class="editor-history-content">
          <flow-editor-history-step-video>
            <flow-video-tile><div><img alt="Miniatura do vídeo gerada" src="https://flow-content.google/image/c47f072f-09af-4e66-bca6-95679b384607"></div></flow-video-tile>
            <flow-expandable-prompt>Bloco 07 — O pai manda a jabuticaba varrer<button>expand_more</button></flow-expandable-prompt>
            <flow-ingredient-bar>
              <img alt="Imagem do elemento" src="https://flow-content.google/image/56d966c9-d473-49da-89b5-db750b151fd1">
              <img alt="Imagem do elemento" src="https://flow-content.google/image/ef63e553-e56e-4ce3-9cc6-00771a96915a">
            </flow-ingredient-bar>
          </flow-editor-history-step-video>
        </div></flow-editor-history-panel>
      </flow-scene-builder></flow-editor-dispatcher></flow-project-shell>`;
    const escolhidas: string[] = [];
    document.querySelector("button[aria-label='Baixar mídia']")!.addEventListener("click", () => {
      const c = document.createElement("div");
      c.className = "cdk-overlay-container";
      c.innerHTML = `<div class="cdk-overlay-pane"><div role="menu">
        ${["270p GIF animado", "720p Tamanho original", "1080p Aprimorada", "4K Aprimorada"]
          .map((t) => `<button role="menuitem"${t.startsWith("4K") ? ' disabled' : ""}><span>${t.split(" ")[0]}</span> <span>${t.split(" ").slice(1).join(" ")}</span></button>`)
          .join("")}</div></div>`;
      c.querySelectorAll("[role='menuitem']").forEach((b) => b.addEventListener("click", () => {
        escolhidas.push(b.textContent!.replace(/\s+/g, " ").trim());
        c.remove();
      }));
      document.body.appendChild(c);
    });
    const l = load();
    // A miniatura no histórico do editor não é bloco da grade.
    expect((await call(l, { type: "AL_DIR_STATE" })).blocos).toEqual(["falhas-antes:0"]);
    const diag = await call(l, { type: "AL_DIR_EDITOR_DIAG" });
    expect(diag.editor_de_video).toBe(true);
    expect(diag.leitura).toMatchObject({ ok: true, midia: "video", url: null, history_ref_count: 2, baixar_disponivel: true,
      history_ref_ids: ["56d966c9-d473-49da-89b5-db750b151fd1", "ef63e553-e56e-4ce3-9cc6-00771a96915a"] });
    expect(diag.leitura.texto_inicio).toBe("Bloco 07 — O pai manda a jabuticaba varrer");
    expect(diag.menu_baixar.opcoes.map((o: any) => o.texto)).toEqual(["270p GIF animado", "720p Tamanho original", "1080p Aprimorada", "4K Aprimorada"]);
    expect(escolhidas).toEqual([]); // o diagnóstico só lê o menu
    const baixou = await call(l, { type: "AL_DIR_DOWNLOAD_VIDEO", key: "x" });
    expect(baixou).toEqual({ ok: true, opcao: "720p Tamanho original" });
    expect(escolhidas).toEqual(["720p Tamanho original"]);
    window.history.pushState({}, "", "/");
  });

  it("antes do item, a aba parada no editor volta à grade (o “voltar” do navegador não bastou: botão Voltar do Flow)", async () => {
    const grade = document.body.innerHTML;
    window.history.pushState({}, "", "/project/5a878cfb/edit/0aa34dcc-e690-4a4c-92b8-a85b9196be35");
    document.body.innerHTML = `<header><flow-navigation-header><nav><button aria-label="Botão Voltar">arrow_back</button></nav></flow-navigation-header></header>
      <flow-scene-builder><flow-base-prompt-box><flow-rich-text-editor><div contenteditable="true"></div></flow-rich-text-editor></flow-base-prompt-box></flow-scene-builder>`;
    document.querySelector("flow-navigation-header button")!.addEventListener("click", () => {
      window.history.pushState({}, "", "/project/5a878cfb");
      document.body.innerHTML = grade;
    });
    const back = window.history.back;
    window.history.back = () => {}; // o “voltar” do navegador não sai do editor
    try {
      const limpa = await call(load(), { type: "AL_DIR_RESET" });
      expect(limpa).toEqual({ ok: true, limpou: false });
      expect(window.location.pathname).toBe("/project/5a878cfb");
    } finally {
      window.history.back = back;
      window.history.pushState({}, "", "/");
    }
  }, 15000);

  it("bloco sem miniatura FORA da tela não é geração em andamento (grade preguiçosa); à vista, é", async () => {
    document.querySelector("main")!.insertAdjacentHTML("beforeend", `<flow-image-tile id="longe"></flow-image-tile><flow-image-tile id="perto"></flow-image-tile>`);
    const longe = document.getElementById("longe")!;
    longe.getBoundingClientRect = () => ({ left: 0, top: 5000, right: 10, bottom: 5010, width: 10, height: 10, x: 0, y: 5000, toJSON() {} }) as DOMRect;
    const l = load();
    expect((await call(l, { type: "AL_DIR_STATE" })).blocos_em_progresso).toBe(1); // só o de perto
    document.getElementById("perto")!.remove();
    expect((await call(l, { type: "AL_DIR_STATE" })).blocos_em_progresso).toBe(0);
  });

  it("caixa vazia ou diferente: o passo “enviar” recusa e nada é clicado", async () => {
    const envio = await call(load(), { type: "AL_DIR_SEND", text: "Imagem de referência — x", refs: 0 });
    expect(envio.ok).toBe(false);
    expect(counts.enviar).toBe(0);
  });

  it("Agente ligado: não prepara nada", async () => {
    document.body.insertAdjacentHTML("beforeend", "<flow-creative-agent-prompt-box></flow-creative-agent-prompt-box>");
    const l = load();
    expect((await call(l, { type: "AL_DIR_STATE" })).agente_ligado).toBe(true);
    const preparo = await call(l, { type: "AL_DIR_PREPARE", text: "x", refs: [] });
    expect(preparo.ok).toBe(false);
    expect(preparo.error).toMatch(/Agente está ligado/);
  });

  it("linha de base guarda os blocos e as falhas antigas; só a falha nova conta, sem “Tentar novamente”", async () => {
    const l = load();
    const antes = await call(l, { type: "AL_DIR_STATE" });
    expect(antes.blocos).toContain("falhas-antes:1");
    expect(antes.blocos_em_progresso).toBe(0);
    expect((await call(l, { type: "AL_DIR_RESULTS", baseline: antes.blocos })).falha).toBeNull();
    document.querySelector("main")!.insertAdjacentHTML("afterbegin", "<flow-image-tile><div>Não foi possível gerar. Política de conteúdo</div></flow-image-tile>");
    const depois = await call(l, { type: "AL_DIR_RESULTS", baseline: antes.blocos });
    expect(depois.falha).toMatch(/Política de conteúdo/);
    expect(counts.tentar).toBe(0);
  });
});

// ── Reuso das mídias já no projeto do Flow (04/10/2026) ──────────────────────────────────────────────────────────
// O seletor “+” não mostra o id (só título e miniatura opaca): a extensão busca pelo título, inclui, lê o id do ANEXO
// e só aceita id do grupo. Aqui o seletor é refeito a cada abertura e a cada termo (como o Flow), e “Apagar comando”
// esvazia a caixa: elementos de um seletor fechado não podem ser reaproveitados (C3).

type Linha = { titulo: string; id: string };
const ID = (n: number) => `aaaaaaaa-0000-0000-0000-${String(n).padStart(12, "0")}`;

function flowComSeletor(linhas: Linha[], opts: { aoApagar?: () => void } = {}) {
  document.body.innerHTML = BOX;
  const box = document.querySelector("flow-base-prompt-box")!;
  box.insertAdjacentHTML(
    "afterbegin",
    `<flow-add-menu><button aria-label="Adicionar elementos à caixa de comando">+</button></flow-add-menu><div class="chips"></div>`,
  );
  box.insertAdjacentHTML("beforeend", `<button aria-label="Apagar comando">x</button>`);
  const ed = document.querySelector<HTMLElement>("[contenteditable]")!;
  ed.addEventListener("paste", (e: any) => (ed.textContent = e.clipboardData.getData("text/plain")));
  const estado = { aberturas: 0, apagou: 0, linhas: [...linhas] };
  const chips = box.querySelector(".chips")!;
  const listar = (lista: Element, termo: string) => {
    // Cada busca refaz as linhas (elementos novos), filtradas pelo título.
    lista.innerHTML = estado.linhas
      .map((l, n) => ({ l, n }))
      .filter(({ l }) => !termo || l.titulo.toLowerCase().includes(termo.toLowerCase()))
      .map(({ l, n }) => `<button role="option" data-n="${n}"><flow-add-menu-asset-item><div><img src="https://flow.google.com/asb/tok${n}=s512-rw"></div>${l.titulo} Imagem</flow-add-menu-asset-item></button>`)
      .join("");
    lista.querySelectorAll("button[role='option']").forEach((b) =>
      b.addEventListener("click", () => {
        const l = estado.linhas[Number((b as HTMLElement).dataset.n)]!;
        chips.insertAdjacentHTML("beforeend", `<flow-image-ingredient-chip><img src="https://flow-content.google/image/${l.id}"></flow-image-ingredient-chip>`);
        // A miniatura do anexo carrega (como no Flow).
        const img = chips.lastElementChild!.querySelector("img")!;
        Object.defineProperty(img, "complete", { value: true, configurable: true });
        Object.defineProperty(img, "naturalWidth", { value: 768, configurable: true });
      }),
    );
  };
  box.querySelector("[aria-label='Adicionar elementos à caixa de comando']")!.addEventListener("click", () => {
    if (document.querySelector("flow-add-menu-popover-content")) return;
    estado.aberturas++;
    document.body.insertAdjacentHTML(
      "beforeend",
      `<div class="cdk-overlay-container"><flow-add-menu-popover-content><input aria-label="Pesquisar recursos"><flow-add-menu-asset-list></flow-add-menu-asset-list>
        <flow-add-menu-detail-pane><button>Incluir no comando</button></flow-add-menu-detail-pane></flow-add-menu-popover-content></div>`,
    );
    const lista = document.querySelector("flow-add-menu-asset-list")!;
    listar(lista, "");
    document.querySelector("input[aria-label='Pesquisar recursos']")!.addEventListener("input", (e) => listar(lista, (e.target as HTMLInputElement).value));
  });
  box.querySelector("[aria-label='Apagar comando']")!.addEventListener("click", () => {
    estado.apagou++;
    chips.innerHTML = "";
    ed.textContent = "";
    opts.aoApagar?.();
  });
  return estado;
}

const refConhecida = (index: number, sha: string, conhecidas: { id: string; titulo: string | null }[], extra: object = {}) => ({
  index, sha256: sha.repeat(64).slice(0, 64), name: `alterlife-x-${index}.jpg`, slot: null, dataUrl: "data:,",
  known_media: conhecidas.map((c, n) => ({ file_id: c.id, title: c.titulo, origin: "gerada", preferred: n === 0 })),
  search_terms: [], copy_allowed: false, manual_pick: false, ...extra,
}); // prettier-ignore

describe("reuso das mídias do Flow pelo id do anexo", { timeout: 60000 }, () => {
  const original = { DataTransfer: (globalThis as any).DataTransfer, ClipboardEvent: (globalThis as any).ClipboardEvent };
  beforeEach(() => {
    // O jsdom não tem DataTransfer nem ClipboardEvent (o colar do texto do pedido): substitutos mínimos.
    (globalThis as any).DataTransfer = class {
      d: Record<string, string> = {};
      items = { add: () => {} };
      setData(k: string, v: string) { this.d[k] = v; }
      getData(k: string) { return this.d[k] ?? ""; }
    }; // prettier-ignore
    (globalThis as any).ClipboardEvent = class extends Event {
      clipboardData: unknown;
      constructor(t: string, init: any) { super(t, init); this.clipboardData = init.clipboardData; }
    }; // prettier-ignore
  });
  afterEach(() => Object.assign(globalThis, original));

  it("reusa a mídia: busca pelo título, inclui e aceita o id do grupo — nada sobe", async () => {
    const f = flowComSeletor([{ titulo: "Figure leaves babies at doorstep", id: ID(1) }]);
    const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [refConhecida(0, "a", [{ id: ID(1), titulo: "Figure leaves babies at doorstep" }])] });
    expect(r.ok).toBe(true);
    expect(r.attached).toEqual([expect.objectContaining({ index: 0, como: "reusada", file_id: ID(1), posicao: 0, slot: null })]);
    expect(f.apagou).toBe(0);
    expect(document.querySelectorAll("flow-image-ingredient-chip")).toHaveLength(1);
  });

  it("C3: 1ª candidata errada e 2ª certa, com o mesmo título — a 2ª vem do seletor NOVO (o antigo foi removido)", async () => {
    const titulo = "Couple finds babies at door";
    const f = flowComSeletor([{ titulo, id: ID(9) }, { titulo, id: ID(2) }]);
    const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [refConhecida(0, "b", [{ id: ID(2), titulo }])] });
    expect(r.ok).toBe(true);
    expect(r.attached[0]).toMatchObject({ como: "reusada", file_id: ID(2) });
    expect(f.apagou).toBe(1); // a candidata errada saiu da caixa
    expect(f.aberturas).toBeGreaterThanOrEqual(2); // o seletor foi fechado e aberto de novo
    expect(document.querySelectorAll("flow-image-ingredient-chip")).toHaveLength(1);
  });

  it("C3: candidata errada na 2ª imagem — a caixa é refeita e a 1ª é recolocada e conferida pelo id", async () => {
    const f = flowComSeletor([
      { titulo: "Quadro inicial da cena", id: ID(1) },
      { titulo: "Luna moça", id: ID(7) },
      { titulo: "Luna moça", id: ID(8) },
    ]);
    const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [
      refConhecida(0, "c", [{ id: ID(1), titulo: "Quadro inicial da cena" }]),
      refConhecida(1, "d", [{ id: ID(8), titulo: "Luna moça" }]),
    ] }); // prettier-ignore
    expect(r.ok).toBe(true);
    expect(r.attached.map((a: any) => [a.index, a.file_id, a.posicao])).toEqual([[0, ID(1), 0], [1, ID(8), 1]]);
    expect(f.apagou).toBe(1);
    const ids = Array.from(document.querySelectorAll("flow-image-ingredient-chip img")).map((i) => (i as HTMLImageElement).src.split("/").pop());
    expect(ids).toEqual([ID(1), ID(8)]); // ordem e ids conferidos depois da reconstrução
  });

  it("C3: reconstrução sem sucesso — pausa por falha de leitura, caixa vazia, nada sobe", async () => {
    const f = flowComSeletor(
      [{ titulo: "Quadro inicial da cena", id: ID(1) }, { titulo: "Luna moça", id: ID(7) }, { titulo: "Luna moça", id: ID(8) }],
      { aoApagar: () => { f.linhas = f.linhas.filter((l) => l.id !== ID(1)); } }, // a 1ª some do seletor após apagar
    ); // prettier-ignore
    const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [
      refConhecida(0, "c", [{ id: ID(1), titulo: "Quadro inicial da cena" }]),
      refConhecida(1, "d", [{ id: ID(8), titulo: "Luna moça" }]),
    ] }); // prettier-ignore
    expect(r.ok).toBe(false);
    expect(r.nao_localizada).toMatchObject({ index: 1, reason: "falha_de_leitura" });
    expect(r.attached.map((a: any) => a.file_id)).toEqual([ID(1)]); // o que já tinha entrado vai para o registro
    expect(document.querySelectorAll("flow-image-ingredient-chip")).toHaveLength(0);
  });

  it("5 candidatas erradas: “não localizada” por limite, com as 5 conferidas; caixa vazia", async () => {
    const titulo = "Couple finds babies at door";
    flowComSeletor(Array.from({ length: 7 }, (_, n) => ({ titulo, id: ID(10 + n) })));
    const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [refConhecida(0, "e", [{ id: ID(99), titulo }])] });
    expect(r.ok).toBe(false);
    expect(r.nao_localizada).toMatchObject({ index: 0, reason: "limite", terms: [titulo] });
    expect(r.nao_localizada.candidates.map((c: any) => c.file_id)).toEqual([10, 11, 12, 13, 14].map(ID));
    expect(document.querySelectorAll("flow-image-ingredient-chip")).toHaveLength(0);
  });

  it("candidatas erradas antes de 5 e sem outras: “nenhuma_confere”; sem título conhecido: “sem_titulo”", async () => {
    flowComSeletor([{ titulo: "Babies waiting in rain", id: ID(3) }]);
    const errada = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [refConhecida(0, "f", [{ id: ID(4), titulo: "Babies waiting" }])] });
    expect(errada.nao_localizada).toMatchObject({ reason: "nenhuma_confere" });
    flowComSeletor([]);
    const semTitulo = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [refConhecida(0, "g", [{ id: ID(5), titulo: null }])] });
    expect(semTitulo.nao_localizada).toMatchObject({ reason: "sem_titulo" });
  });

  it("termo digitado pela pessoa vem antes dos títulos (mídia renomeada no Flow)", async () => {
    flowComSeletor([{ titulo: "Hooded figure renamed", id: ID(6) }]);
    const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [
      refConhecida(0, "h", [{ id: ID(6), titulo: "Figure leaves babies" }], { search_terms: ["Hooded figure"] }),
    ] }); // prettier-ignore
    expect(r.ok).toBe(true);
    expect(r.attached[0].metodo).toMatch(/Hooded figure/);
  });

  it("escolha manual: a pessoa inclui, o id é conferido; id fora do grupo → “escolha_manual_errada”", async () => {
    flowComSeletor([]);
    const box = document.querySelector("flow-base-prompt-box .chips")!;
    setTimeout(() => box.insertAdjacentHTML("beforeend", `<flow-image-ingredient-chip><img src="https://flow-content.google/image/${ID(77)}"></flow-image-ingredient-chip>`), 50);
    const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [refConhecida(0, "i", [{ id: ID(5), titulo: "X" }], { manual_pick: true })] });
    expect(r.nao_localizada).toMatchObject({ reason: "escolha_manual_errada", candidates: [{ file_id: ID(77) }] });
  });

  it("título do bloco da grade vem do rodapé, sem o ícone por ligadura", async () => {
    document.body.innerHTML = `<main><flow-image-tile><img src="https://flow.google.com/asb/novo=s512-rw"><flow-tile-hover-footer><div role="button"><mat-icon>image</mat-icon>Figure leaves babies at doorstep</div></flow-tile-hover-footer></flow-image-tile></main>`;
    const out = await call(load(), { type: "AL_DIR_RESULTS", baseline: [] });
    expect(out.novos[0].titulo).toBe("Figure leaves babies at doorstep");
  });
});

// ── R1 (revisão Codex de 5b4060c): a conferência final lê a caixa de NOVO ───────────────────────────────────────────
// Os ids, as posições e as funções efetivos são relidos depois de colar o texto e imediatamente antes do Enter; troca de
// imagem, inversão, Início/Fim trocados ou id ilegível recusam ANTES de qualquer entrada que possa enviar.

describe("R1: leitura final dos anexos", { timeout: 60000 }, () => {
  const original = { DataTransfer: (globalThis as any).DataTransfer, ClipboardEvent: (globalThis as any).ClipboardEvent };
  beforeEach(() => {
    (globalThis as any).DataTransfer = class {
      d: Record<string, string> = {};
      items = { add: () => {} };
      setData(k: string, v: string) { this.d[k] = v; }
      getData(k: string) { return this.d[k] ?? ""; }
    }; // prettier-ignore
    (globalThis as any).ClipboardEvent = class extends Event {
      clipboardData: unknown;
      constructor(t: string, init: any) { super(t, init); this.clipboardData = init.clipboardData; }
    }; // prettier-ignore
  });
  afterEach(() => Object.assign(globalThis, original));

  const carregar = () =>
    document.querySelectorAll(".chips img").forEach((img) => {
      Object.defineProperty(img, "complete", { value: true, configurable: true });
      Object.defineProperty(img, "naturalWidth", { value: 768, configurable: true });
    });
  const refs = () => [refConhecida(0, "a", [{ id: ID(1), titulo: "Quadro A" }]), refConhecida(1, "b", [{ id: ID(2), titulo: "Elenco" }])];
  const esperados = [{ index: 0, posicao: 0, slot: null, ids: [ID(1)] }, { index: 1, posicao: 1, slot: null, ids: [ID(2)] }];

  for (const [tipo, mexer, motivo] of [
    ["troca de imagem", (chips: Element) => ((chips.querySelector("img") as HTMLImageElement).src = `https://flow-content.google/image/${ID(99)}`), /outra mídia/],
    ["inversão da ordem", (chips: Element) => chips.appendChild(chips.firstElementChild!), /outra mídia/],
  ] as const) {
    it(`${tipo} enquanto o texto é colado: o preparo NÃO confere (lê a caixa de novo) e guarda o que já foi registrado`, async () => {
      flowComSeletor([{ titulo: "Quadro A", id: ID(1) }, { titulo: "Elenco", id: ID(2) }]);
      document.querySelector("[contenteditable]")!.addEventListener("paste", () => { mexer(document.querySelector(".chips")!); carregar(); });
      const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: refs() });
      expect(r.ok).toBe(false);
      expect(r.divergencias.join(" ")).toMatch(motivo);
      expect(r.attached.map((a: any) => a.file_id)).toEqual([ID(1), ID(2)]); // o que foi conferido vai para o registro
    });
  }

  it("caixa intacta: o preparo confere pela leitura atual e a conferência final não acusa nada", async () => {
    flowComSeletor([{ titulo: "Quadro A", id: ID(1) }, { titulo: "Elenco", id: ID(2) }]);
    const l = load();
    const r = await call(l, { type: "AL_DIR_PREPARE", text: "pedido", refs: refs() });
    expect(r.ok).toBe(true);
    expect(r.lidos.map((x: any) => [x.posicao, x.file_id])).toEqual([[0, ID(1)], [1, ID(2)]]);
    carregar();
    expect((await call(l, { type: "AL_DIR_CHECK_ATTACHED", esperados })).divergencias).toEqual([]);
  });

  it("troca durante a espera pela grade: a conferência final acusa e o envio recusa ANTES do Enter", async () => {
    flowComSeletor([{ titulo: "Quadro A", id: ID(1) }, { titulo: "Elenco", id: ID(2) }]);
    const l = load();
    expect((await call(l, { type: "AL_DIR_PREPARE", text: "pedido", refs: refs() })).ok).toBe(true);
    const chips = document.querySelector(".chips")!;
    chips.appendChild(chips.firstElementChild!); // a ordem mudou depois do preparo
    carregar();
    expect((await call(l, { type: "AL_DIR_CHECK_ATTACHED", esperados })).divergencias.length).toBeGreaterThan(0);
    const envio = await call(l, { type: "AL_DIR_SEND", text: "pedido", refs: 2, esperados });
    expect(envio).toMatchObject({ ok: false, antes_de_enviar: true });
    expect(envio.error).toMatch(/nada foi enviado/);
    expect(counts.enviar).toBe(0);
  });

  it("id ilegível no anexo: recusa antes do Enter", async () => {
    flowComSeletor([{ titulo: "Quadro A", id: ID(1) }, { titulo: "Elenco", id: ID(2) }]);
    const l = load();
    expect((await call(l, { type: "AL_DIR_PREPARE", text: "pedido", refs: refs() })).ok).toBe(true);
    (document.querySelector(".chips img") as HTMLImageElement).src = "https://flow.google.com/asb/opaco=s512-rw";
    carregar();
    const envio = await call(l, { type: "AL_DIR_SEND", text: "pedido", refs: 2, esperados });
    expect(envio).toMatchObject({ ok: false, antes_de_enviar: true });
    expect(envio.divergencias.join(" ")).toMatch(/ilegível/);
    expect(counts.enviar).toBe(0);
  });

  it("envio sem a conferência dos anexos é recusado (não basta a quantidade)", async () => {
    flowComSeletor([{ titulo: "Quadro A", id: ID(1) }]);
    const l = load();
    await call(l, { type: "AL_DIR_PREPARE", text: "pedido", refs: [refConhecida(0, "a", [{ id: ID(1), titulo: "Quadro A" }])] });
    const envio = await call(l, { type: "AL_DIR_SEND", text: "pedido", refs: 1 });
    expect(envio.ok).toBe(false);
    expect(envio.error).toMatch(/faltou a conferência dos anexos/);
    expect(counts.enviar).toBe(0);
  });

  it("Frames: Início e Fim trocados acusam a função", async () => {
    document.body.innerHTML = BOX;
    document.querySelector("flow-base-prompt-box")!.insertAdjacentHTML(
      "afterbegin",
      `<flow-ingredient-bar><div>
        <div><flow-image-ingredient-chip><button aria-label="Elemento de imagem"><img src="https://flow-content.google/image/${ID(1)}"></button></flow-image-ingredient-chip></div>
        <button aria-label="Trocar o primeiro e o último frame">⇄</button>
        <div><flow-image-ingredient-chip><button aria-label="Elemento de imagem"><img src="https://flow-content.google/image/${ID(2)}"></button></flow-image-ingredient-chip></div>
      </div></flow-ingredient-bar>`,
    );
    document.querySelectorAll("flow-image-ingredient-chip img").forEach((img) => {
      Object.defineProperty(img, "complete", { value: true });
      Object.defineProperty(img, "naturalWidth", { value: 768 });
    });
    const l = load();
    const certo = [{ index: 0, posicao: 0, slot: "inicio", ids: [ID(1)] }, { index: 1, posicao: 1, slot: "fim", ids: [ID(2)] }];
    expect((await call(l, { type: "AL_DIR_CHECK_ATTACHED", esperados: certo })).divergencias).toEqual([]);
    const trocado = [{ index: 0, posicao: 0, slot: "fim", ids: [ID(1)] }, { index: 1, posicao: 1, slot: "inicio", ids: [ID(2)] }];
    const out = await call(l, { type: "AL_DIR_CHECK_ATTACHED", esperados: trocado });
    expect(out.divergencias.filter((d: string) => /função/.test(d))).toHaveLength(2);
  });
});

// ── R1-F (revisão Codex de 4157cce): o clique de fallback depois de um Enter sem efeito ────────────────────────────
// O clique também pode enviar: antes dele, os anexos (ids, posições, funções) são relidos. Mudaram depois do Enter →
// sem clique; como o Enter já foi tentado, o resultado é INCERTO (nem aceito, nem “nada enviado”). Caixa intacta e sem
// sinal de aceite → o clique de fallback continua; aceite logo depois do Enter → nenhum clique (não reenvia).

describe("R1-F: clique de fallback só com os anexos conferidos de novo", { timeout: 60000 }, () => {
  type Entrada = { tipo: string; ids: string[] };
  const carregado = (img: Element) => {
    Object.defineProperty(img, "complete", { value: true, configurable: true });
    Object.defineProperty(img, "naturalWidth", { value: 768, configurable: true });
  };
  const idsNaCaixa = () => Array.from(document.querySelectorAll("flow-image-ingredient-chip img")).map((i) => (i as HTMLImageElement).src.split("/").pop()!);

  /** Caixa com o texto do pedido e os anexos; a “entrada confiável” é simulada: `aoEnter`/`aoClique` mexem na página. */
  function montar(chips: string, aoEnter: () => void, aoClique: () => void) {
    const ed = document.querySelector("[contenteditable]") as HTMLElement;
    Object.defineProperty(ed, "isContentEditable", { value: true, configurable: true });
    ed.textContent = "pedido";
    document.querySelector("flow-base-prompt-box")!.insertAdjacentHTML("afterbegin", chips);
    document.querySelectorAll("flow-image-ingredient-chip img").forEach(carregado);
    const entradas: Entrada[] = [];
    let listener: Listener | null = null;
    delete (globalThis as Record<string, unknown>).__alterlifeDireto;
    new Function(SELECTORS)();
    new Function("chrome", CODE)({
      runtime: {
        id: "ext",
        onMessage: { addListener: (fn: Listener) => (listener = fn) },
        sendMessage: async (m: any) => {
          if (m.type === "AL_TRUSTED_INPUT") {
            entradas.push({ tipo: m.tipo, ids: idsNaCaixa() });
            if (m.tipo === "enter") aoEnter();
            else if (m.tipo === "clique") aoClique();
          }
          return { ok: true };
        },
      },
    });
    return { listener: listener!, entradas, ed };
  }
  const chip = (id: string) => `<flow-image-ingredient-chip><img src="https://flow-content.google/image/${id}"></flow-image-ingredient-chip>`;
  const dois = [{ index: 0, posicao: 0, slot: null, ids: [ID(1)] }, { index: 1, posicao: 1, slot: null, ids: [ID(2)] }];

  it("troca de id durante a espera depois do Enter: nenhum clique; resultado incerto (não “nada enviado”)", async () => {
    const { listener, entradas } = montar(`<div class="chips">${chip(ID(1))}</div>`, () => {
      const img = document.querySelector("flow-image-ingredient-chip img") as HTMLImageElement;
      img.src = `https://flow-content.google/image/${ID(9)}`;
      carregado(img);
    }, () => {});
    const r = await call(listener, { type: "AL_DIR_SEND", text: "pedido", refs: 1, esperados: [dois[0]] });
    expect(entradas.map((e) => e.tipo)).toEqual(["enter"]);
    expect(r).toMatchObject({ ok: true, aceito: false, nao_aceito: false, incerto: true });
    expect(r.divergencias.join(" ")).toMatch(/outra mídia/);
    expect(r.motivo).toMatch(/não cliquei.*efeito é incerto/);
  });

  it("inversão dos anexos depois do Enter: nenhum clique", async () => {
    const { listener, entradas } = montar(`<div class="chips">${chip(ID(1))}${chip(ID(2))}</div>`, () => {
      const chips = document.querySelector(".chips")!;
      chips.appendChild(chips.firstElementChild!);
    }, () => {});
    const r = await call(listener, { type: "AL_DIR_SEND", text: "pedido", refs: 2, esperados: dois });
    expect(entradas.map((e) => e.tipo)).toEqual(["enter"]);
    expect(r).toMatchObject({ aceito: false, nao_aceito: false, incerto: true });
  });

  it("Frames: Início e Fim trocados depois do Enter: nenhum clique", async () => {
    const barra = `<flow-ingredient-bar><div>
        <div><flow-image-ingredient-chip><button aria-label="Elemento de imagem"><img src="https://flow-content.google/image/${ID(1)}"></button></flow-image-ingredient-chip></div>
        <button aria-label="Trocar o primeiro e o último frame">⇄</button>
        <div><flow-image-ingredient-chip><button aria-label="Elemento de imagem"><img src="https://flow-content.google/image/${ID(2)}"></button></flow-image-ingredient-chip></div>
      </div></flow-ingredient-bar>`;
    const { listener, entradas } = montar(barra, () => {
      const [a, b] = Array.from(document.querySelectorAll("flow-image-ingredient-chip img")) as HTMLImageElement[];
      const fonte = a!.src;
      a!.src = b!.src;
      b!.src = fonte;
    }, () => {});
    const frames = [{ index: 0, posicao: 0, slot: "inicio", ids: [ID(1)] }, { index: 1, posicao: 1, slot: "fim", ids: [ID(2)] }];
    const r = await call(listener, { type: "AL_DIR_SEND", text: "pedido", refs: 2, esperados: frames });
    expect(entradas.map((e) => e.tipo)).toEqual(["enter"]);
    expect(r).toMatchObject({ aceito: false, incerto: true });
  });

  it("caixa intacta e Enter sem efeito: o clique de fallback continua, com os anexos conferidos", async () => {
    const { listener, entradas, ed } = montar(`<div class="chips">${chip(ID(1))}</div>`, () => {}, () => {
      ed.textContent = ""; // o clique foi aceito: a caixa esvazia
      document.querySelector(".chips")!.innerHTML = "";
    });
    const r = await call(listener, { type: "AL_DIR_SEND", text: "pedido", refs: 1, esperados: [dois[0]] });
    expect(entradas.map((e) => e.tipo)).toEqual(["enter", "clique"]);
    expect(entradas[1]!.ids).toEqual([ID(1)]); // clicou com a imagem conferida na caixa
    expect(r).toMatchObject({ ok: true, aceito: true });
    expect(r.como).toMatch(/clique/);
  });

  it("aceite logo depois do Enter: nenhum clique (não reenvia)", async () => {
    const { listener, entradas, ed } = montar(`<div class="chips">${chip(ID(1))}</div>`, () => {
      ed.textContent = "";
      document.querySelector(".chips")!.innerHTML = "";
    }, () => {});
    const r = await call(listener, { type: "AL_DIR_SEND", text: "pedido", refs: 1, esperados: [dois[0]] });
    expect(entradas.map((e) => e.tipo)).toEqual(["enter"]);
    expect(r).toMatchObject({ ok: true, aceito: true });
  });
});
