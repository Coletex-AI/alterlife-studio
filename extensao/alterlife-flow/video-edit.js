/** F2-37: caixa normal do Flow; mídia sequencial, prompt exato e um único clique, sem retry. */
(function () {
  "use strict";
  if (globalThis.__alterlifeVideoEdit) return;
  globalThis.__alterlifeVideoEdit = true;
  const S = globalThis.FLOW_VIDEO_EDIT_SELECTORS;
  const D = globalThis.ALDirectVideoSupport;
  const plain = (el) => el?.innerText ?? el?.textContent ?? "";
  // T46: a caixa vazia do Flow tem uma quebra de linha invisível no innerText (teste real 11/10 21:33: "campo já
  // contém texto" com a caixa vazia). Compara sem \r e sem quebras finais; vazio = só espaços.
  const semFinal = (s) => String(s).replace(/\r\n/g, "\n").replace(/\n+$/, "");
  const texto = (el) => semFinal(plain(el));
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
      // T49: diz o que foi lido, para o Monitor mostrar qual condição falhou.
      const lido = actual.map(a => `${a.kind}:${a.file_id || "sem id"}:${a.loaded ? "carregado" : "não carregado"}`).join(", ") || "nenhum";
      let html = "";
      try { html = (D.resumoAnexos?.() || []).join(" | ").slice(0, 600); } catch { /* diagnóstico nunca impede o erro */ }
      throw new Error(`Anexos ausentes, duplicados ou ilegíveis; nada enviado. Lido: ${lido}; esperado: ${expected.length}. ${html}`);
    }
    // O Flow pode agrupar ou ordenar os tipos. O recibo segue o pacote, vinculado pelos ids e tipos lidos.
    return expected.map((e, position) => {
      const found = actual.find(a => a.file_id === e.file_id && a.kind === e.kind);
      if (!found) throw new Error("Anexos mudaram por tipo/id; nada enviado.");
      return { ...found, position, sha256: e.sha256, ...(e.como ? { como: e.como } : {}) };
    });
  }
  async function settings(duration) {
    const read = await D.lerConfiguracoes(true);
    const value = read.settings;
    // O Flow mostra a duração arredondada (“7s”); o pacote traz a exata (7,041667 s).
    if (!(Number.isFinite(value?.duration_s) && Math.abs(value.duration_s - duration) <= 0.5)) {
      throw new Error("Duração do vídeo-fonte no gatilho difere do pacote; nada enviado.");
    }
    if (!read.ok || read.message || read.agent_on !== false || value?.mode !== "Vídeo" ||
        value.model !== "Omni 1.1 Flash" || value.resolution !== "720p" ||
        value.count !== 1 || !Number.isInteger(read.cost_credits) || read.cost_credits < 0) {
      throw new Error("Não confirmei Omni 1.1 Flash, 720p, duração, ×1 e créditos; nada enviado.");
    }
    return { model: value.model, resolution: value.resolution, duration_s: value.duration_s,
      count: value.count, cost_credits: read.cost_credits };
  }
  /** T44 correção 1: cada passo vai ao painel (Monitor, com horário) enquanto acontece; falha sem resposta não para. */
  const aviso = (texto) => { try { Promise.resolve(chrome.runtime.sendMessage({ type: "AL_VIDEO_PASSO", texto })).catch(() => {}); } catch { /* painel fechado */ } };
  /** T44: todo erro diz em que passo parou; o painel e o Estúdio mostram esta frase. */
  async function passo(n, total, nome, fn) {
    const rotulo = `Passo ${n} de ${total} (${nome})`;
    aviso(`${rotulo}: começou`);
    try {
      const resultado = await fn();
      aviso(`${rotulo}: ok`);
      return resultado;
    } catch (e) {
      throw new Error(`${rotulo}: ${String(e?.message || e)}`);
    }
  }
  async function prepare(m) {
    envioDisponivel = false;
    if (!m.source || !Array.isArray(m.refs) || !m.text || !(m.duration_s > 0 && m.duration_s <= 10)) throw new Error("Pacote inválido.");
    const files = [m.source, ...m.refs];
    const total = files.length + 3;
    await passo(1, total, "conferir a grade vazia", async () => {
      const state = D.estado();
      if (!state.caixa || state.texto_tamanho || state.anexos || state.agente_ligado !== false) {
        throw new Error("abra a grade vazia, Agente desligado; preservei o comando e os anexos existentes.");
      }
      await D.concordarComDireitos();
    });
    const confirmed = [];
    for (const [position, ref] of files.entries()) {
      const kind = position === 0 ? "video" : "image";
      const nome = position === 0 ? `anexar o vídeo-fonte ${ref.name}` : `anexar a referência ${position} ${ref.name}`;
      await passo(position + 2, total, nome, async () => {
        if (D.lerMidias().length !== position) throw new Error("anexos mudaram durante a subida.");
        // O nome leva o hash do conteúdo: já no projeto do Flow, reaproveita (esperando a subida acabar); senão, sobe.
        const uploaded = await D.anexar(ref, { tipo: kind, apenasEnvioCapturado: true, aviso: (t) => aviso(`Passo ${position + 2} de ${total}: ${t}`) });
        confirmed.push({ kind, file_id: uploaded.file_id, sha256: ref.sha256, como: uploaded.subiu ? "enviada" : "reaproveitada" });
        attachments(confirmed);
      });
    }
    const configured = await passo(total - 1, total, "ajustar Omni 1.1 Flash, 720p, duração e ×1", async () => {
      const adjusted = await D.ajustarConfiguracoes({ mode: "Vídeo", model: "Omni 1.1 Flash",
        resolution: "720p", duration_s: m.duration_s, count: 1 }, confirmed);
      if (!adjusted.ok) throw new Error(adjusted.error || "configuração indisponível.");
      return settings(m.duration_s);
    });
    const attached = await passo(total, total, "colar o comando", async () => {
      const ed = editor();
      if (texto(ed).trim()) throw new Error("campo já contém texto; preservei o comando.");
      ed.focus();
      const dt = new DataTransfer();
      dt.setData("text/plain", m.text);
      ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
      if (!await D.esperar(() => texto(ed) === semFinal(m.text), 3000)) throw new Error("prompt diferente do pacote; nada enviado.");
      return attachments(confirmed);
    });
    envioDisponivel = true;
    return { ok: true, settings: configured, attached, baseline: D.estado().blocos };
  }
  async function send(m) {
    if (!envioDisponivel) throw new Error("Envio já tentado ou preparo ausente; nenhum retry.");
    envioDisponivel = false;
    if (texto(editor()) !== semFinal(m.text)) throw new Error("Prompt mudou antes do envio.");
    attachments(m.attached);
    const configured = await settings(m.duration_s);
    if (configured.cost_credits !== m.cost_credits) throw new Error("Créditos mudaram; nada enviado.");
    // A leitura do menu é assíncrona; reler texto/anexos imediatamente antes do único clique.
    if (texto(editor()) !== semFinal(m.text)) throw new Error("Prompt mudou durante a conferência.");
    attachments(m.attached);
    aviso("Conferência final ok: texto, anexos e créditos iguais ao autorizado; clicando uma vez em “Iniciar geração”");
    const result = await D.confiavel("clique", unique(S.generate, box()), "enviar");
    return { ok: true, uncertain: !result.ok };
  }
  chrome.runtime.onMessage.addListener((m, sender, response) => {
    if (sender.id !== chrome.runtime.id || !["AL_VIDEO_PREPARE", "AL_VIDEO_SEND"].includes(m?.type)) return;
    const run = m.type === "AL_VIDEO_PREPARE" ? prepare(m)
      : send(m).catch(e => { throw new Error(`Conferência final antes do clique único: ${e.message}`); });
    run.then(response).catch(e => response({ ok: false, error: String(e.message) }));
    return true;
  });
})();
