/** F2-37: edição do MP4; um upload por vez, texto exato, um único clique de geração. */
(function () {
  "use strict";
  if (globalThis.__alterlifeVideoEdit) return;
  globalThis.__alterlifeVideoEdit = true;
  const S = globalThis.FLOW_VIDEO_EDIT_SELECTORS;
  const D = globalThis.ALDirectVideoSupport;
  const plain = (el) => el?.value ?? el?.innerText ?? el?.textContent ?? "";
  function unique(selector, root = document, visible = true) {
    const all = Array.from(root.querySelectorAll(selector)).filter(e => !visible || D.visivel(e));
    if (all.length !== 1) throw new Error(`Edição de vídeo: ${selector}: ${all.length} candidatos; inspecione a tela.`);
    return all[0];
  }
  const box = () => unique(S.box);
  const editor = () => unique(S.editor, box());
  function attachments() {
    return Array.from(box().querySelectorAll(`${S.source}, ${S.reference}`)).map((chip, position) => {
      const media = chip.querySelector(S.media);
      const url = media?.currentSrc || media?.src || "";
      return { position, kind: chip.matches(S.source) ? "video" : "image",
        file_id: (url.match(/\/(?:image|video)\/([0-9a-f-]{8,})/i) || [])[1] || null,
        loaded: !!media && (media.tagName === "VIDEO" ? media.readyState >= 1 : media.complete && media.naturalWidth > 0) };
    });
  }
  async function upload(ref, kind, root) {
    const blob = await (await fetch(ref.dataUrl)).blob();
    if (kind === "video" ? blob.type !== "video/mp4" : !blob.type.startsWith("image/")) throw new Error("Tipo do arquivo não confere.");
    const file = new File([blob], ref.name, { type: blob.type });
    const dt = new DataTransfer();
    dt.items.add(file);
    const inputs = Array.from(root.querySelectorAll(kind === "video" ? S.upload : S.imageUpload));
    if (inputs.length > 1) throw new Error("Envio de arquivo ambíguo; inspecione a tela.");
    if (inputs.length === 1) {
      inputs[0].files = dt.files;
      inputs[0].dispatchEvent(new Event("change", { bubbles: true }));
    } else {
      const target = kind === "video" ? unique(S.drop, root) : editor();
      for (const type of ["dragenter", "dragover", "drop"]) target.dispatchEvent(new DragEvent(type, {
        bubbles: true, cancelable: true, composed: true, dataTransfer: dt,
      }));
    }
  }
  async function configure(duration) {
    const trigger = unique(S.settings, box());
    const open = async () => {
      const found = Array.from(document.querySelectorAll(S.menu)).filter(D.visivel);
      if (!found.length) D.clicar(trigger, "abrir configurações da edição de vídeo");
      const menu = await D.esperar(() => Array.from(document.querySelectorAll(S.menu)).find(D.visivel), 4000);
      if (!menu) throw new Error("Menu de edição não abriu.");
      return menu;
    };
    const choose = async (re, model = false) => {
      const menu = await open();
      let options = Array.from(menu.querySelectorAll(S.options)).filter(D.visivel).filter(e => re.test(D.textoSemIcone(e)));
      if (model && !options.length) {
        D.clicar(unique(S.model, menu), "abrir modelos da edição");
        await D.esperar(() => Array.from(document.querySelectorAll(S.modelOptions)).some(e => re.test(D.textoSemIcone(e))), 4000);
        options = Array.from(document.querySelectorAll(S.modelOptions)).filter(D.visivel).filter(e => re.test(D.textoSemIcone(e)));
      }
      // Componentes wrappers não contam duas vezes.
      options = options.filter(e => !options.some(other => e !== other && e.contains(other)));
      if (options.length !== 1 || !D.habilitado(options[0])) throw new Error(`Configuração indisponível/ambígua: ${re.source}`);
      if (!D.selecionado(options[0])) D.clicar(options[0], "escolher configuração da edição");
    };
    try {
      await choose(/^Omni\s+1\.1\s+Flash$/i, true);
      await choose(/^720p$/i);
      await choose(new RegExp(`^${duration}\\s?s$`, "i"));
      await choose(/^[×x]1$/i);
      const menu = await open();
      const selected = Array.from(menu.querySelectorAll(S.options)).filter(D.selecionado).map(D.textoSemIcone);
      const modelText = Array.from(menu.querySelectorAll(S.model)).map(D.textoSemIcone).join(" ");
      if (!/Omni\s+1\.1\s+Flash/i.test([...selected, modelText].join(" ")) || !selected.some(t => /^720p$/i.test(t)) ||
          !selected.some(t => new RegExp(`^${duration}\\s?s$`, "i").test(t)) || !selected.some(t => /^[×x]1$/i.test(t))) {
        throw new Error("Não confirmei modelo, 720p, duração e ×1 selecionados.");
      }
      // Não concatenar ×2 + “20 créditos” em “220 créditos” (textContent sem espaços entre irmãos).
      const labels = [menu, box()].flatMap(root => [root, ...root.querySelectorAll("*")])
        .flatMap(el => [...Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent),
          el.getAttribute("aria-label") || "", el.children.length === 0 ? plain(el) : ""]);
      const costs = [...new Set(labels.map(t => String(t).trim().match(/^(\d+)\s*(?:cr[ée]ditos?|credits?)$/i))
        .filter(Boolean).map(m => Number(m[1])))];
      if (costs.length !== 1) throw new Error("Créditos não indicados ou ambíguos; nada enviado.");
      return { model: "Omni 1.1 Flash", resolution: "720p", duration_s: duration, count: 1, cost_credits: costs[0] };
    } finally { D.fecharMenu(); }
  }
  async function prepare(m) {
    if (!m.source || !Array.isArray(m.refs) || !m.text || !(m.duration_s > 0 && m.duration_s <= 10)) throw new Error("Pacote inválido.");
    const existing = Array.from(document.querySelectorAll(S.box)).filter(D.visivel);
    if (existing.length || D.estado().texto_tamanho || D.estado().anexos || D.estado().agente_ligado !== false) {
      throw new Error("Abra a grade vazia, Agente desligado; preservei a edição/comando existente.");
    }
    await upload(m.source, "video", document);
    if (!await D.esperar(() => Array.from(document.querySelectorAll(S.box)).filter(D.visivel).length === 1, 90000)) throw new Error("Envio do vídeo não abriu a edição.");
    if (!await D.esperar(() => attachments().length === 1 && attachments()[0].kind === "video" && attachments()[0].loaded, 90000)) throw new Error("Vídeo de origem não confirmado.");
    for (const [i, ref] of m.refs.entries()) {
      if (attachments().length !== i + 1) throw new Error("Anexos mudaram durante a subida.");
      await upload(ref, "image", box());
      if (!await D.esperar(() => attachments().length === i + 2 && attachments().every(a => a.loaded && a.file_id), 90000)) throw new Error("Imagem não confirmada; não subi a próxima.");
      if (attachments()[i + 1].kind !== "image") throw new Error("Ordem dos anexos mudou.");
    }
    const settings = await configure(m.duration_s);
    const ed = editor();
    if (plain(ed)) throw new Error("Campo já contém texto; preservei o comando.");
    ed.focus();
    const dt = new DataTransfer();
    dt.setData("text/plain", m.text);
    ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    if (!await D.esperar(() => plain(ed).replace(/\r\n/g, "\n") === m.text, 3000)) throw new Error("Prompt diferente do pacote; nada enviado.");
    const attached = attachments().map((a, i) => ({ ...a, sha256: (i ? m.refs[i - 1] : m.source).sha256 }));
    if (!attached.every(a => a.loaded && a.file_id)) throw new Error("Anexos ilegíveis.");
    return { ok: true, settings, attached, baseline: D.estado().blocos };
  }
  async function send(m) {
    if (plain(editor()).replace(/\r\n/g, "\n") !== m.text) throw new Error("Prompt mudou antes do envio.");
    const read = attachments();
    if (read.length !== m.attached.length || read.some((a, i) => !a.loaded || a.file_id !== m.attached[i].file_id || a.kind !== m.attached[i].kind)) throw new Error("Anexos mudaram antes do envio.");
    const settings = await configure(m.duration_s);
    if (settings.cost_credits !== m.cost_credits) throw new Error("Créditos mudaram; nada enviado.");
    const result = await D.confiavel("clique", unique(S.generate, box()), "enviar");
    // Nunca Enter + clique, retry ou nova submissão automática; mesmo sem recibo só procurar.
    return { ok: true, uncertain: !result.ok };
  }
  chrome.runtime.onMessage.addListener((m, sender, response) => {
    if (sender.id !== chrome.runtime.id || !["AL_VIDEO_PREPARE", "AL_VIDEO_SEND"].includes(m?.type)) return;
    (m.type === "AL_VIDEO_PREPARE" ? prepare(m) : send(m)).then(response).catch(e => response({ ok: false, error: String(e.message) }));
    return true;
  });
})();
