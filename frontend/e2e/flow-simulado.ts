// Flow SIMULADO para o teste da extensão: uma página em https://labs.google/fx/... servida pelo próprio Playwright
// (nenhuma requisição sai para o Google). Imita só o que a extensão usa: caixa de prompt no estilo Slate, colar
// imagem vira miniatura com botão de remover, botão Criar com o ícone arrow_forward, a API projectInitialData com
// nome/texto/pedido/horário de cada mídia e o endereço que devolve os bytes. NÃO é o Flow real: os seletores e
// limites do Flow real continuam por conferir no Windows.
import { createHash, randomUUID } from "node:crypto";
import type { BrowserContext } from "@playwright/test";
import { png } from "./producao-apoio";

export interface FlowSubmission {
  text: string;
  attachments: string[];
  workflowId: string;
}

interface FakeMedia {
  name: string;
  prompt: string;
  createTime: string;
  workflowId: string;
  bytes: Buffer;
}

const PAGE = `<!doctype html>
<html><head><meta charset="utf-8"><title>Flow (simulado)</title>
<style>
  body { font-family: sans-serif; margin: 24px; }
  #composer { border: 1px solid #999; padding: 12px; width: 640px; }
  #chips { display: flex; gap: 8px; min-height: 8px; }
  .chip { position: relative; }
  .chip img { width: 48px; height: 48px; display: block; }
  [data-slate-editor] { min-height: 80px; border: 1px dashed #bbb; margin: 8px 0; padding: 4px; white-space: pre-wrap; }
  [data-slate-placeholder] { color: #999; pointer-events: none; user-select: none; }
  .avatar { width: 32px; height: 32px; }
</style></head>
<body>
  <img class="avatar" alt="conta" src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='32' height='32'/%3E">
  <div id="composer">
    <div id="chips"></div>
    <div id="editor" role="textbox" aria-multiline="true" data-slate-editor="true" contenteditable="true"></div>
    <button id="create" type="button"><i class="google-symbols">arrow_forward</i><span>Create</span></button>
  </div>
<script>
  const editor = document.getElementById("editor");
  const chips = document.getElementById("chips");
  let text = "";
  function render() {
    if (!text) editor.innerHTML = '<span data-slate-placeholder="true" contenteditable="false">What do you want to create?</span>';
    else editor.innerHTML = text.split("\\n").map((l) => "<p>" + l.replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</p>").join("");
  }
  function typed() {
    const clone = editor.cloneNode(true);
    clone.querySelectorAll("[data-slate-placeholder]").forEach((p) => p.remove());
    return clone.textContent.trim();
  }
  async function sha(file) {
    const d = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
    return Array.from(new Uint8Array(d)).map((b) => b.toString(16).padStart(2, "0")).join("");
  }
  function addChip(url, digest) {
    const chip = document.createElement("div");
    chip.className = "chip";
    chip.dataset.sha = digest;
    chip.innerHTML = '<img alt=""><button type="button" aria-label="Remove image">close</button>';
    chip.querySelector("img").src = url;
    chip.querySelector("button").addEventListener("click", () => setTimeout(() => chip.remove(), 150));
    chips.appendChild(chip);
  }
  window.__addChip = addChip;
  editor.addEventListener("input", () => { if (!typed()) { text = ""; render(); } });
  // Como o Slate: texto entra por beforeinput (insertText); o que não passa por ele não conta.
  editor.addEventListener("beforeinput", (ev) => {
    if (ev.inputType === "insertText" && ev.data) {
      ev.preventDefault();
      text += ev.data;
      render();
    }
  });
  editor.addEventListener("paste", (ev) => {
    ev.preventDefault();
    if (!ev.clipboardData) return;
    const files = Array.from(ev.clipboardData.files || []);
    if (files.length) {
      for (const file of files) {
        sha(file).then((digest) => setTimeout(() => addChip(URL.createObjectURL(file), digest), 300));
      }
      return;
    }
    text = ev.clipboardData.getData("text/plain");
    render();
  });
  document.getElementById("create").addEventListener("click", async () => {
    if (!text) return;
    const body = { text, attachments: Array.from(chips.children).map((c) => c.dataset.sha) };
    text = "";
    render();
    await fetch("/fx/__simulado/enviar", { method: "POST", body: JSON.stringify(body) });
  });
  render();
</script>
</body></html>`;

/** Instala o Flow simulado no contexto. Cada envio gera ``perRequest`` imagens do mesmo pedido, ``delayMs`` depois. */
export async function installFakeFlow(context: BrowserContext, { perRequest = 2, delayMs = 1500 } = {}) {
  const projectId = randomUUID();
  const submissions: FlowSubmission[] = [];
  const media: FakeMedia[] = [];
  const blocked: string[] = [];

  await context.route("https://labs.google/**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.startsWith("/fx/tools/flow/project/")) {
      return route.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: PAGE });
    }
    if (url.pathname === "/fx/__simulado/enviar") {
      const body = JSON.parse(route.request().postData() ?? "{}") as { text: string; attachments: string[] };
      const workflowId = randomUUID();
      submissions.push({ text: body.text, attachments: body.attachments, workflowId });
      const createTime = new Date().toISOString();
      setTimeout(() => {
        for (let i = 0; i < perRequest; i++) {
          const shade = (media.length * 40) % 255;
          media.push({ name: randomUUID(), prompt: body.text, createTime, workflowId, bytes: png(48, 84, [shade, 120, 200 - (shade % 200)]) });
        }
      }, delayMs);
      return route.fulfill({ status: 200, contentType: "application/json", body: "{}" });
    }
    if (url.pathname === "/fx/api/trpc/flow.projectInitialData") {
      const json = {
        projectContents: {
          media: media.map((m) => ({
            name: m.name,
            workflowId: m.workflowId,
            image: { generatedImage: { prompt: m.prompt } },
            mediaMetadata: { createTime: m.createTime, requestData: { imageGenerationRequestData: {} } },
          })),
        },
      };
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ result: { data: { json } } }) });
    }
    if (url.pathname === "/fx/api/trpc/media.getMediaUrlRedirect") {
      const found = media.find((m) => m.name === url.searchParams.get("name"));
      if (!found) return route.fulfill({ status: 404, body: "" });
      return route.fulfill({ status: 200, contentType: "image/png", body: found.bytes });
    }
    blocked.push(url.href);
    return route.fulfill({ status: 404, body: "" });
  });

  return {
    projectId,
    url: `https://labs.google/fx/tools/flow/project/${projectId}`,
    submissions,
    media,
    blocked,
  };
}

export function sha256(data: Buffer): string {
  return createHash("sha256").update(data).digest("hex");
}
