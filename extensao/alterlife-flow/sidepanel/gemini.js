/**
 * Gemini Imagens (X01), lado do painel: um pedido da fila do estúdio por vez, na aba do gemini.google.com.
 *
 * 1. retoma a URL guardada na ficha (inclusive em outra aba/retomada do painel); contexto novo só para outro
 *    personagem, falha ou renovação após 12 imagens, decidida pela fila;
 * 2. manda uma mensagem ao content script: referência só na frente ou recuperação, prompt conferido e envio;
 * 3. baixa a imagem (blob da página ou googleusercontent pelo service worker, tamanho cheio primeiro) e devolve os
 *    bytes ao estúdio com SHA-256, conta, tempo e como baixou; o estúdio confere hash e dimensões.
 * Limite de uso: avisa o estúdio (o pedido volta sem gastar tentativa), marca a conta e passa à próxima da ordem
 * (mesma lista e chave “revezar” do Flow; esgotadas guardadas à parte). O ritmo entre pedidos é do estúdio.
 */
(function (root) {
  const U = typeof module !== "undefined" && module.exports ? require("./util.js") : root.ALUtil;

  function criarGemini({ chamar, registrar, contas, versao, espera, storage, tabs, runtime }) {
    const memoria = { conta: null, esgotadas: {}, abaId: null, recusas: {} };
    let ativo = null;
    let recusaPendente = null;
    let passosPendentes = Promise.resolve();
    const vistos = new Set();
    function registrarPasso(p) {
      const chave = `${p.t}|${p.passo}`;
      if (!ativo || vistos.has(chave)) return;
      vistos.add(chave);
      registrar(`Gemini: ${p.passo}${p.detalhe ? ": " + p.detalhe : ""}`, p.ok === false ? "erro" : undefined, p.t);
      const id = ativo.id;
      const json = { t: p.t, passo: p.passo, ok: p.ok !== false, detalhe: p.detalhe ? String(p.detalhe).slice(0, 300) : null, account: contaDaVez() };
      passosPendentes = passosPendentes.then(() =>
        chamar(`/api/ponte/gemini/pedidos/${encodeURIComponent(id)}/passos`, { json }));
      // Mantém a rejeição para interromper o pedido, sem unhandled rejection enquanto a aba trabalha.
      passosPendentes.catch(() => {});
    }
    runtime.onMessage?.addListener((msg, sender) => {
      if (msg?.type === "AL_GEMINI_PASSO" && sender.id === runtime.id && sender.tab?.id === memoria.abaId && msg.request_id === ativo?.id) {
        registrarPasso(msg);
      }
    });

    async function carregar() {
      const { contasGemini } = await storage.get(["contasGemini"]);
      Object.assign(memoria, contasGemini || {});
    }
    const salvar = () => storage.set({ contasGemini: { conta: memoria.conta, esgotadas: memoria.esgotadas, abaId: memoria.abaId, recusas: memoria.recusas } });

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

    /** Retoma a conversa da ficha sem navegar de novo quando já está aberta. Nunca traz a aba à frente. */
    async function abrirConversa(conta, conversaUrl) {
      const url = conversaUrl || U.enderecoGemini(conta);
      const abertas = await tabs.query({ url: U.ENDERECOS_GEMINI });
      let aba = abertas.find((a) => conversaUrl && U.conversaDoGemini(a.url) === conversaUrl) ||
        abertas.find((a) => a.id === memoria.abaId) || abertas[0];
      if (aba) {
        if (!conversaUrl || U.conversaDoGemini(aba.url) !== conversaUrl) await tabs.update(aba.id, { url });
      } else aba = await tabs.create({ url, active: false });
      memoria.abaId = aba.id;
      await salvar();
      const pronta = await esperarAba(aba.id, (a) => a.status === "complete" && U.contaDoGemini(a.url) !== null, 45000);
      if (!pronta) return { erro: "a aba do Gemini não abriu em 45 s" };
      if (U.contaDoGemini(pronta.url) !== conta) return { erro: `a conta ${conta} não está logada neste navegador`, conta_ausente: true };
      if (conversaUrl && U.conversaDoGemini(pronta.url) !== conversaUrl) return { erro: "a conversa guardada não abriu" };
      for (let i = 0; i < 40; i++) {
        const ping = await tabs.sendMessage(pronta.id, { type: "AL_GEMINI_PING" }).catch(() => null);
        if (ping && ping.ok && ping.campo) return { aba: pronta };
        await espera(500);
      }
      return { erro: "a página do Gemini abriu, mas sem o campo de texto (a conta está logada?)" };
    }

    /** O F5 que Coletex fazia à mão: recarrega a aba, espera o campo voltar e pede a imagem da última resposta. */
    async function colherDepoisDeRecarregar(abaId, prompt) {
      try {
        await tabs.reload(abaId);
      } catch (e) {
        return { ok: false, error: "não consegui recarregar a aba: " + String(e?.message || e) };
      }
      await espera(1500);
      const pronta = await esperarAba(abaId, (a) => a.status === "complete", 45000);
      if (!pronta) return { ok: false, error: "a aba não terminou de recarregar em 45 s" };
      for (let i = 0; i < 40; i++) {
        const ping = await tabs.sendMessage(abaId, { type: "AL_GEMINI_PING" }).catch(() => null);
        if (ping && ping.ok) break;
        await espera(500);
      }
      return tabs.sendMessage(abaId, { type: "AL_GEMINI_COLHER", prompt, ms: 60000 })
        .catch((e) => ({ ok: false, error: "a aba não respondeu depois de recarregar: " + String(e?.message || e) }));
    }

    async function falha(task, json) {
      registrarPasso({ t: new Date().toISOString(), passo: json.kind === "limite" ? "limite da conta" : "falha",
        detalhe: json.message, ok: false });
      await passosPendentes.catch((e) => registrar(`Gemini: não consegui salvar passos: ${e.message}`, "erro"));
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
    async function executarPedido(task) {
      const conta = task.conversation_url !== null && task.conversation_url !== undefined
        ? U.contaDoGemini(task.conversation_url) : contaDaVez();
      const rotulo = `${task.name} · ${task.label} (tentativa ${task.attempt}, conta ${conta})`;
      registrar(`Gemini: ${rotulo}…`);
      const inicio = Date.now();
      registrarPasso({ t: new Date().toISOString(), passo: task.conversation_url ? "retomando conversa do personagem" : "abrindo conversa nova", detalhe: rotulo });
      let conversa = await abrirConversa(conta, task.conversation_url);
      let recuperar = false;
      if (conversa.erro && task.conversation_url && !conversa.conta_ausente) {
        registrarPasso({ t: new Date().toISOString(), passo: "conversa falhou; recuperando pela frente", detalhe: conversa.erro });
        conversa = await abrirConversa(conta);
        recuperar = true;
      }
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
      const preparado = await chamar(`/api/ponte/gemini/pedidos/${encodeURIComponent(task.id)}/preparar`, {
        json: { recover_identity: recuperar },
      });
      let r = await tabs.sendMessage(conversa.aba.id, {
        type: "AL_GEMINI_GERAR", prompt: preparado.prompt, refs: preparado.references, prazo_ms: 300000,
        id: task.id,
        modelo: task.model, nivel: task.level_label, proporcao: task.aspect, refazer_pro: !!task.redo_pro,
      })
        .catch((e) => ({ ok: false, etapa: "aba", error: "a aba do Gemini não respondeu: " + String(e?.message || e) }));
      if (r && !r.ok && (r.travou || r.etapa === "aba")) {
        // Imagem presa em "gerando" (só aparecia com F5) ou a aba recarregou no meio: recarrega a conversa e colhe a
        // imagem pronta da última resposta, se a última mensagem for este prompt. Nunca gera de novo por aqui.
        for (const p of r.passos || []) registrarPasso(p);
        registrarPasso({ t: new Date().toISOString(), passo: "recarregando a conversa para colher a imagem", detalhe: r.error });
        const colhida = await colherDepoisDeRecarregar(conversa.aba.id, preparado.prompt);
        if (colhida.ok) {
          registrarPasso({ t: new Date().toISOString(), passo: "imagem colhida depois de recarregar", detalhe: `${colhida.largura_exibida}×${colhida.altura_exibida}` });
          r = { ...colhida, modelo_lido: r.modelo_lido, nivel_lido: r.nivel_lido, proporcao_lida: r.proporcao_lida,
            modo: r.modelo_lido || colhida.modo, refeito_pro: false, passos: [] };
        } else {
          registrarPasso({ t: new Date().toISOString(), passo: "não colhi a imagem", ok: false, detalhe: colhida.error });
          r = { ...r, passos: [], error: `${r.error} | depois de recarregar: ${colhida.error}` };
        }
      }
      const contaUsada = Number.isInteger(r?.conta) ? r.conta : conta;
      for (const p of r?.passos || []) registrarPasso(p);
      const abaAtual = await tabs.get(conversa.aba.id).catch(() => null);
      const conversaUrl = U.conversaDoGemini(r?.conversation_url) || U.conversaDoGemini(abaAtual?.url);
      if (r?.recusa) {
        recusaPendente = { kind: "recusa", message: r.texto || "", account: contaUsada,
          duration_ms: Date.now() - inicio, conversation_url: conversaUrl };
        memoria.recusas[task.id] = { prompt: preparado.prompt, failure: recusaPendente };
        await salvar();
        await falha(task, recusaPendente);
        registrar(`Gemini: ${rotulo}: recusado: revisar o texto. O mesmo prompt não será repetido.`, "erro");
        return;
      }
      await passosPendentes;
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
      if (!conversaUrl) {
        await falha(task, { kind: "erro", message: "a imagem chegou sem URL da conversa; não perdi o vínculo silenciosamente", account: contaUsada });
        return;
      }
      let imagem;
      try {
        registrarPasso({ t: new Date().toISOString(), passo: "baixando imagem em tamanho cheio" });
        imagem = await bytesDaImagem(r);
      } catch (e) {
        // A imagem já foi gerada: falha de download NUNCA gera de novo (X02 c1). Uma nova tentativa só de download,
        // com o endereço atual da imagem na conversa; se falhar, o pedido para com a conversa guardada.
        registrarPasso({ t: new Date().toISOString(), passo: "download falhou; tentando de novo só o download", ok: false, detalhe: e.message.slice(0, 300) });
        await espera(4000);
        const atual = await tabs.sendMessage(conversa.aba.id, { type: "AL_GEMINI_ULTIMA_IMAGEM" }).catch(() => null);
        try {
          if (!atual || !atual.ok) throw new Error((atual && atual.error) || "a aba do Gemini não respondeu");
          imagem = await bytesDaImagem({ ...atual, como_baixou: atual.como_baixou && atual.como_baixou + " (2ª tentativa)" });
        } catch (e2) {
          const message = `baixar: ${e.message} | 2ª tentativa: ${e2.message}`.slice(0, 1000);
          await falha(task, { kind: "download", message, account: contaUsada, conversation_url: conversaUrl, duration_ms: Date.now() - inicio });
          registrar(`Gemini: ${rotulo}: a imagem foi gerada, mas não consegui baixá-la. Não vou gerar de novo; ela está na conversa (${message})`, "erro");
          return;
        }
      }
      const blob = await (await fetch(imagem.dataUrl)).blob();
      const sha = await U.sha256Hex(await blob.arrayBuffer());
      const como = [imagem.como, r.refeito_pro ? "refeito com o Pro" : null, r.anexo ? "anexo " + r.anexo : null].filter(Boolean).join("; ");
      registrarPasso({ t: new Date().toISOString(), passo: "entregando bytes ao Estúdio", detalhe: `SHA-256 ${sha}` });
      await passosPendentes;
      const entregue = await chamar(`/api/ponte/gemini/pedidos/${encodeURIComponent(task.id)}/resultado`, {
        corpo: blob,
        cabecalhos: {
          "content-type": "application/octet-stream", "x-sha256": sha, "x-conta": String(contaUsada),
          "x-duracao-ms": String(Date.now() - inicio), "x-como": encodeURIComponent(como.slice(0, 200)),
          "x-modo": encodeURIComponent(String(r.modo || "").slice(0, 200)),
          "x-nivel": encodeURIComponent(String(r.nivel_lido || "")),
          "x-proporcao": encodeURIComponent(String(r.proporcao_lida || "")),
          "x-conversa": encodeURIComponent(conversaUrl),
        },
      });  // prettier-ignore
      memoria.conta = contaUsada;
      await salvar();
      registrar(`Gemini: ${task.label} de ${task.name} chegou ao estúdio (${entregue.width}×${entregue.height}, ` +
        `SHA-256 ${entregue.sha256.slice(0, 12)}…, conta ${contaUsada}, ${Math.round((Date.now() - inicio) / 1000)} s)` +
        (entregue.candidate_id ? ". Ficha completa: veja em Personagens novos." : "."), "ok");  // prettier-ignore
    }

    async function executar(task) {
      ativo = task;
      recusaPendente = null;
      vistos.clear();
      passosPendentes = Promise.resolve();
      try {
        const recusado = memoria.recusas[task.id];
        if (recusado && U.normalizarTexto(recusado.prompt) === U.normalizarTexto(task.prompt)) {
          recusaPendente = recusado.failure;
          await falha(task, recusaPendente);
          return;
        }
        await executarPedido(task);
      } catch (e) {
        const message = String(e?.message || e);
        registrar(`Gemini: ${task.name} · ${task.label}: ${message}`, "erro");
        await falha(task, recusaPendente || { kind: "erro", message: message.slice(0, 500), account: contaDaVez() });
      } finally {
        await passosPendentes.catch((e) => registrar(`Gemini: não consegui salvar passos: ${e.message}`, "erro"));
        ativo = null;
      }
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
