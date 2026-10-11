/** F2-37: caixa normal do Flow; mídia sequencial, prompt exato e um único clique, sem retry. */
(function () {
  "use strict";
  if (globalThis.__alterlifeVideoEdit) return;
  globalThis.__alterlifeVideoEdit = true;
  const S = globalThis.FLOW_VIDEO_EDIT_SELECTORS;
  const D = globalThis.ALDirectVideoSupport;
  const plain = (el) => el?.innerText ?? el?.textContent ?? "";
  let envioDisponivel = false;
  function unique(selector, root = document) {
    const all = Array.from(root.querySelectorAll(selector)).filter(D.visivel);
    if (all.length !== 1) throw new Error(`Edição de vídeo: ${selector}: ${all.length} candidatos; inspecione a tela.`);
    return all[0];
  }
  const box = () => unique(S.box);
  const editor = () => unique(S.editor, box());
  function attachments(expected) {
    const actual = D.lerMidias();
    if (actual.length !== expected.length || new Set(actual.map(a => a.file_id)).size !== actual.length ||
        actual.some(a => !a.loaded || !a.file_id) || expected.filter(a => a.kind === "video").length !== 1) {
      throw new Error("Anexos ausentes, duplicados ou ilegíveis; nada enviado.");
    }
    // O Flow pode agrupar ou ordenar os tipos. O recibo segue o pacote, vinculado pelos ids e tipos lidos.
    return expected.map((e, position) => {
      const found = actual.find(a => a.file_id === e.file_id && a.kind === e.kind);
      if (!found) throw new Error("Anexos mudaram por tipo/id; nada enviado.");
      return { ...found, position, sha256: e.sha256 };
    });
  }
  async function settings(duration) {
    const read = await D.lerConfiguracoes(true);
    const value = read.settings;
    if (value?.duration_s !== duration) throw new Error("Duração do vídeo-fonte no gatilho difere do pacote; nada enviado.");
    if (!read.ok || read.message || read.agent_on !== false || value?.mode !== "Vídeo" ||
        value.model !== "Omni 1.1 Flash" || value.resolution !== "720p" ||
        value.count !== 1 || !Number.isInteger(read.cost_credits) || read.cost_credits < 0) {
      throw new Error("Não confirmei Omni 1.1 Flash, 720p, duração, ×1 e créditos; nada enviado.");
    }
    return { model: value.model, resolution: value.resolution, duration_s: value.duration_s,
      count: value.count, cost_credits: read.cost_credits };
  }
  async function prepare(m) {
    envioDisponivel = false;
    if (!m.source || !Array.isArray(m.refs) || !m.text || !(m.duration_s > 0 && m.duration_s <= 10)) throw new Error("Pacote inválido.");
    const state = D.estado();
    if (!state.caixa || state.texto_tamanho || state.anexos || state.agente_ligado !== false) {
      throw new Error("Abra a grade vazia, Agente desligado; preservei o comando e os anexos existentes.");
    }
    await D.concordarComDireitos();
    const confirmed = [];
    for (const [position, ref] of [m.source, ...m.refs].entries()) {
      if (D.lerMidias().length !== position) throw new Error("Anexos mudaram durante a subida.");
      const kind = position === 0 ? "video" : "image";
      const uploaded = await D.anexar(ref, { semBuscaPorNome: true, tipo: kind, apenasEnvioCapturado: true });
      confirmed.push({ kind, file_id: uploaded.file_id, sha256: ref.sha256 });
      attachments(confirmed);
    }
    const adjusted = await D.ajustarConfiguracoes({ mode: "Vídeo", model: "Omni 1.1 Flash",
      resolution: "720p", duration_s: m.duration_s, count: 1 }, confirmed);
    if (!adjusted.ok) throw new Error(adjusted.error || "Configuração indisponível.");
    const configured = await settings(m.duration_s);
    const ed = editor();
    if (plain(ed)) throw new Error("Campo já contém texto; preservei o comando.");
    ed.focus();
    const dt = new DataTransfer();
    dt.setData("text/plain", m.text);
    ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    if (!await D.esperar(() => plain(ed).replace(/\r\n/g, "\n") === m.text, 3000)) throw new Error("Prompt diferente do pacote; nada enviado.");
    const attached = attachments(confirmed);
    envioDisponivel = true;
    return { ok: true, settings: configured, attached, baseline: D.estado().blocos };
  }
  async function send(m) {
    if (!envioDisponivel) throw new Error("Envio já tentado ou preparo ausente; nenhum retry.");
    envioDisponivel = false;
    if (plain(editor()).replace(/\r\n/g, "\n") !== m.text) throw new Error("Prompt mudou antes do envio.");
    attachments(m.attached);
    const configured = await settings(m.duration_s);
    if (configured.cost_credits !== m.cost_credits) throw new Error("Créditos mudaram; nada enviado.");
    // A leitura do menu é assíncrona; reler texto/anexos imediatamente antes do único clique.
    if (plain(editor()).replace(/\r\n/g, "\n") !== m.text) throw new Error("Prompt mudou durante a conferência.");
    attachments(m.attached);
    const result = await D.confiavel("clique", unique(S.generate, box()), "enviar");
    return { ok: true, uncertain: !result.ok };
  }
  chrome.runtime.onMessage.addListener((m, sender, response) => {
    if (sender.id !== chrome.runtime.id || !["AL_VIDEO_PREPARE", "AL_VIDEO_SEND"].includes(m?.type)) return;
    (m.type === "AL_VIDEO_PREPARE" ? prepare(m) : send(m)).then(response).catch(e => response({ ok: false, error: String(e.message) }));
    return true;
  });
})();
