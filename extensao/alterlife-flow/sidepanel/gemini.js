/**
 * Gemini Imagens (X01), lado do painel: um pedido da fila do estúdio por vez, na aba do gemini.google.com.
 *
 * 1. abre conversa nova na conta da vez (gemini.google.com/u/N/app) na aba do Gemini (cria uma, sem trazer à frente);
 * 2. manda o pedido ao content script (gemini.js): anexa a referência, cola o prompt, envia e espera a imagem;
 * 3. baixa a imagem (blob da página ou googleusercontent pelo service worker, tamanho cheio primeiro) e devolve os
 *    bytes ao estúdio com SHA-256, conta, tempo e como baixou; o estúdio confere hash e dimensões.
 * Limite de uso: avisa o estúdio (o pedido volta sem gastar tentativa), marca a conta e passa à próxima da ordem
 * (mesma lista e chave “revezar” do Flow; esgotadas guardadas à parte). O ritmo entre pedidos é do estúdio.
 */
(function (root) {
  const U = typeof module !== "undefined" && module.exports ? require("./util.js") : root.ALUtil;

  function criarGemini({ chamar, registrar, contas, versao, espera, storage, tabs, runtime }) {
    const memoria = { conta: null, esgotadas: {}, abaId: null };

    async function carregar() {
      const { contasGemini } = await storage.get(["contasGemini"]);
      Object.assign(memoria, contasGemini || {});
    }
    const salvar = () => storage.set({ contasGemini: { conta: memoria.conta, esgotadas: memoria.esgotadas, abaId: memoria.abaId } });

    function contaDaVez() {
      const ordem = contas.ordem.length ? contas.ordem : [0];
      return memoria.conta !== null && ordem.includes(memoria.conta) ? memoria.conta : ordem[0];
    }

    async function esperarAba(id, condicao, ms) {
      const fim = Date.now() + ms;
      while (Date.now() < fim) {
        const aba = await tabs.get(id).catch(() => null);
        if (!aba) return null;
        if (condicao(aba)) return aba;
        await espera(500);
      }
      return null;
    }

    /** Aba do Gemini já aberta (a última usada, se existir) ou uma nova em segundo plano, já na conversa nova. */
    async function abrirConversa(conta) {
      const url = U.enderecoGemini(conta);
      const abertas = await tabs.query({ url: U.ENDERECOS_GEMINI });
      let aba = abertas.find((a) => a.id === memoria.abaId) || abertas[0];
      if (aba) await tabs.update(aba.id, { url });
      else aba = await tabs.create({ url, active: false });
      memoria.abaId = aba.id;
      await salvar();
      const pronta = await esperarAba(aba.id, (a) => a.status === "complete" && U.contaDoGemini(a.url) !== null, 45000);
      if (!pronta) return { erro: "a aba do Gemini não abriu em 45 s" };
      if (U.contaDoGemini(pronta.url) !== conta) return { erro: `a conta ${conta} não está logada neste navegador`, conta_ausente: true };
      for (let i = 0; i < 40; i++) {
        const ping = await tabs.sendMessage(pronta.id, { type: "AL_GEMINI_PING" }).catch(() => null);
        if (ping && ping.ok && ping.campo) return { aba: pronta };
        await espera(500);
      }
      return { erro: "a página do Gemini abriu, mas sem o campo de texto (a conta está logada?)" };
    }

    async function falha(task, json) {
      return chamar(`/api/ponte/gemini/pedidos/${encodeURIComponent(task.id)}/falha`, { json });
    }

    async function trocarConta(atual) {
      memoria.esgotadas[String(atual)] = Date.now();
      const proxima = contas.revezar === false ? null : U.proximaConta(contas.ordem, atual, memoria.esgotadas, Date.now());
      if (proxima !== null) memoria.conta = proxima;
      await salvar();
      if (contas.revezar === false) registrar(`Gemini: conta ${atual} no limite. Revezamento desligado; a fila espera.`, "aviso");
      else if (proxima === null) registrar("Gemini: todas as contas da lista estão no limite. A fila de imagens espera.", "erro");
      else registrar(`Gemini: conta ${atual} no limite de geração; o próximo pedido vai pela conta ${proxima}.`, "aviso");
    }

    async function bytesDaImagem(r) {
      if (r.dataUrl) return { dataUrl: r.dataUrl, como: r.como_baixou };
      const b = await runtime.sendMessage({ type: "AL_GEMINI_FETCH", url: r.src });
      if (!b || !b.ok) throw new Error((b && b.error) || "o service worker não respondeu");
      return { dataUrl: b.dataUrl, como: b.como_baixou };
    }

    /** Executa UM pedido. Sempre termina com resultado ou falha avisada ao estúdio (o pedido não fica preso). */
    async function executar(task) {
      const conta = contaDaVez();
      const rotulo = `${task.name} · ${task.label} (tentativa ${task.attempt}, conta ${conta})`;
      registrar(`Gemini: ${rotulo}…`);
      const inicio = Date.now();
      const conversa = await abrirConversa(conta);
      if (conversa.erro) {
        if (conversa.conta_ausente) {
          await falha(task, { kind: "limite", message: conversa.erro, account: conta });
          await trocarConta(conta);
        } else {
          await falha(task, { kind: "erro", message: conversa.erro, account: conta });
        }
        registrar(`Gemini: ${rotulo}: ${conversa.erro}`, "erro");
        return;
      }
      const r = await tabs.sendMessage(conversa.aba.id, { type: "AL_GEMINI_GERAR", prompt: task.prompt, refs: task.references, prazo_ms: 300000 })
        .catch((e) => ({ ok: false, etapa: "aba", error: "a aba do Gemini não respondeu: " + String(e?.message || e) }));
      const contaUsada = Number.isInteger(r?.conta) ? r.conta : conta;
      if (r && r.limite) {
        await falha(task, { kind: "limite", message: r.texto || "", account: contaUsada, duration_ms: Date.now() - inicio });
        await trocarConta(contaUsada);
        return;
      }
      if (!r || !r.ok) {
        const msg = `${r?.etapa || "?"}: ${r?.error || "sem resposta"}`;
        await falha(task, { kind: "erro", message: msg.slice(0, 500), account: contaUsada, duration_ms: Date.now() - inicio });
        registrar(`Gemini: ${rotulo}: ${msg}`, "erro");
        return;
      }
      let imagem;
      try {
        imagem = await bytesDaImagem(r);
      } catch (e) {
        await falha(task, { kind: "erro", message: "baixar: " + e.message, account: contaUsada, duration_ms: Date.now() - inicio });
        registrar(`Gemini: ${rotulo}: não consegui baixar a imagem (${e.message})`, "erro");
        return;
      }
      const blob = await (await fetch(imagem.dataUrl)).blob();
      const sha = await U.sha256Hex(await blob.arrayBuffer());
      const como = [imagem.como, r.anexo ? "anexo " + r.anexo : null].filter(Boolean).join("; ");
      const entregue = await chamar(`/api/ponte/gemini/pedidos/${encodeURIComponent(task.id)}/resultado`, {
        corpo: blob,
        cabecalhos: {
          "content-type": "application/octet-stream", "x-sha256": sha, "x-conta": String(contaUsada),
          "x-duracao-ms": String(Date.now() - inicio), "x-como": encodeURIComponent(como.slice(0, 200)),
          "x-modo": encodeURIComponent(String(r.modo || "").slice(0, 200)),
        },
      });  // prettier-ignore
      memoria.conta = contaUsada;
      await salvar();
      registrar(`Gemini: ${task.label} de ${task.name} chegou ao estúdio (${entregue.width}×${entregue.height}, ` +
        `SHA-256 ${entregue.sha256.slice(0, 12)}…, conta ${contaUsada}, ${Math.round((Date.now() - inicio) / 1000)} s)` +
        (entregue.candidate_id ? ". Ficha completa: veja em Personagens novos." : "."), "ok");  // prettier-ignore
    }

    /** Leitura só da tela do Gemini aberta: nada clicado, digitado ou enviado. Vai para pesquisa/inspecao-flow. */
    async function inspecionar() {
      const abertas = await tabs.query({ url: U.ENDERECOS_GEMINI });
      const aba = abertas.find((a) => a.active) || abertas[0];
      if (!aba) throw new Error("Abra gemini.google.com numa aba (conta logada) antes de inspecionar.");
      const leitura = await tabs.sendMessage(aba.id, { type: "AL_GEMINI_INSPECT" }).catch(() => null);
      if (!leitura || !leitura.ok) throw new Error("a aba do Gemini não respondeu; recarregue a aba (F5)");
      const relatorio = Object.assign({ tipo: "gemini-web" }, leitura.relatorio, {
        extensao: { versao, navegador: navigator.userAgent },
      });
      return chamar("/api/ponte/inspecoes", { json: relatorio });
    }

    return { carregar, executar, inspecionar, contaDaVez };
  }

  const api = { criarGemini };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ALGemini = api;
})(typeof self !== "undefined" ? self : this);
