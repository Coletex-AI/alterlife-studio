/**
 * AlterLife Flow · Studio Bridge — painel lateral.
 *
 * Ponte local oficial do AlterLife Studio com o Google Flow.
 *  - Fala com o estúdio local (127.0.0.1:8742) com auto-vínculo (zero digitação de código manual);
 *  - Pede a próxima tarefa, anexa as referências aprovadas e confirma o preparo;
 *  - Avisa o estúdio antes do envio (nada é reenviado sozinho sem confirmação humana);
 *  - Recupera os resultados gerados no Flow e entrega ao estúdio para revisão.
 */
(function () {
  const U = self.ALUtil;
  const VERSAO = chrome.runtime.getManifest().version_name || chrome.runtime.getManifest().version;
  const INTERVALO_MS = 3000;
  const PROCURA_MS = 5000;
  const ESPERA_MAX_MS = 240000;

  const $ = (id) => document.getElementById(id);
  const estado = { estudio: "http://127.0.0.1:8742", token: null, conectado: false, ocupado: false, timer: null };

  // ── registro e situação ─────────────────────────────────────────────────────────────────────────────────

  function registrar(texto, tipo) {
    const li = document.createElement("li");
    const hora = document.createElement("time");
    hora.textContent = new Date().toLocaleTimeString("pt-BR");
    li.append(hora, document.createTextNode(texto));
    if (tipo === "erro") li.className = "erro";
    else if (tipo === "ok") li.className = "ok";
    else if (tipo === "aviso") li.className = "aviso";
    $("registro").prepend(li);
    while ($("registro").children.length > 80) $("registro").lastChild.remove();
  }

  function situacao(texto, tipo) {
    const el = $("fila-situacao");
    el.textContent = texto;
    el.className = "situacao" + (tipo ? " " + tipo : "");
  }

  function mostrarTarefa(tarefa, etapa) {
    const card = $("tarefa");
    if (!tarefa) {
      card.hidden = true;
      return;
    }
    card.hidden = false;
    $("tarefa-stem").textContent = tarefa.file_stem || "Cena";
    $("tarefa-rev").textContent = `Prompt Rev. ${tarefa.prompt_revision || 1}`;
    const refs = tarefa.references.map((r) => `${r.entity_name}${r.variant_name ? " (" + r.variant_name + ")" : ""}`);
    $("tarefa-refs").textContent = refs.length ? `${refs.length} ref(s): ${refs.join(", ")}` : "Sem referências de imagem";
    $("tarefa-etapa").textContent = etapa || "";
  }

  function atualizarFlowBadge(flow) {
    const badge = $("flow-badge");
    const situacaoEl = $("flow-situacao");
    const acoes = $("flow-acoes");
    if (flow.erro) {
      badge.textContent = "Sem Projeto";
      badge.className = "chip chip--warn";
      situacaoEl.textContent = flow.erro;
      if (acoes) acoes.hidden = false;
    } else {
      badge.textContent = `Proj. ${flow.projeto.slice(0, 8)}…`;
      badge.className = "chip chip--ok";
      situacaoEl.textContent = `Projeto do Flow aberto (${flow.projeto.slice(0, 8)}…).`;
      if (acoes) acoes.hidden = true;
    }
  }

  function atualizarFilaBadge(ativa) {
    const badge = $("fila-badge");
    if (ativa) {
      badge.textContent = "Escutando";
      badge.className = "chip chip--ok";
    } else {
      badge.textContent = "Pausada";
      badge.className = "chip chip--neutral";
    }
  }

  // ── estúdio ─────────────────────────────────────────────────────────────────────────────────────────────

  class ErroEstudio extends Error {
    constructor(mensagem, status, codigo) {
      super(mensagem);
      this.status = status;
      this.codigo = codigo;
    }
  }

  async function chamar(caminho, { json, corpo, cabecalhos } = {}) {
    if (!estado.estudio) throw new ErroEstudio("Estúdio não configurado.", 0);
    const headers = Object.assign({}, cabecalhos || {});
    if (estado.token) headers.authorization = "Bearer " + estado.token;
    let body = corpo;
    if (json !== undefined) {
      headers["content-type"] = "application/json";
      body = JSON.stringify(json);
    }
    let resposta;
    try {
      resposta = await fetch(estado.estudio + caminho, { method: "POST", headers, body, credentials: "omit" });
    } catch (e) {
      throw new ErroEstudio("O estúdio não respondeu em " + estado.estudio + ". Ele está aberto?", 0);
    }
    if (resposta.status === 204) return null;
    const tipo = resposta.headers.get("content-type") || "";
    if (!resposta.ok) {
      let mensagem = `Erro ${resposta.status} no estúdio.`;
      let codigo;
      if (tipo.includes("json")) {
        const dados = await resposta.json().catch(() => ({}));
        mensagem = dados?.detail?.message || mensagem;
        codigo = dados?.detail?.code;
      }
      if (resposta.status === 401) await esquecerVinculo(mensagem);
      throw new ErroEstudio(mensagem, resposta.status, codigo);
    }
    return tipo.includes("json") ? resposta.json() : resposta.arrayBuffer();
  }

  function desenharVinculo() {
    const ok = !!(estado.estudio && estado.token);
    $("estudio-desconectado").hidden = ok;
    $("estudio-conectado").hidden = !ok;
    $("estudio-atual").textContent = estado.estudio || "";
    $("conectar").disabled = !ok;

    const badge = $("estudio-badge");
    const pill = $("status-pill");
    const pillText = $("status-pill-text");

    if (ok) {
      badge.textContent = "Conectado";
      badge.className = "chip chip--ok";
      pill.className = "pill pill--online";
      pillText.textContent = "Online";
    } else {
      badge.textContent = "Desconectado";
      badge.className = "chip chip--neutral";
      pill.className = "pill pill--offline";
      pillText.textContent = "Offline";
      $("conectar").checked = false;
      desconectar();
    }
  }

  async function esquecerVinculo(motivo) {
    estado.token = null;
    await chrome.storage.local.remove(["token"]);
    desenharVinculo();
    situacao(motivo || "Vínculo removido.", "erro");
    registrar(motivo || "Vínculo removido.", "erro");
  }

  /**
   * Auto-vínculo em 1 clique (ou silencioso ao iniciar):
   * Não necessita de código manual porque a extensão já possui origem chrome-extension://
   */
  async function autoVincular(silencioso = false) {
    const validado = U.validarEstudio($("estudio")?.value || estado.estudio || "http://127.0.0.1:8742");
    if (!validado.ok) {
      if (!silencioso) situacao(validado.erro, "erro");
      return false;
    }
    estado.estudio = validado.url;
    $("conectar-estudio").disabled = true;
    try {
      const r = await chamar("/api/ponte/vincular", { json: { label: "AlterLife Flow (Auto)" } });
      estado.token = r.token;
      await chrome.storage.local.set({ estudio: validado.url, token: r.token });
      desenharVinculo();
      situacao("Conectado ao AlterLife Studio.");
      registrar("Conectado ao estúdio em " + validado.url + ".", "ok");
      return true;
    } catch (e) {
      if (!silencioso) {
        situacao(e.message, "erro");
        registrar("Falha ao conectar: " + e.message, "erro");
      }
      return false;
    } finally {
      $("conectar-estudio").disabled = false;
      desenharVinculo();
    }
  }

  /** Vínculo manual com código (mantido para compatibilidade). */
  async function vincular() {
    const validado = U.validarEstudio($("estudio").value);
    if (!validado.ok) {
      situacao(validado.erro, "erro");
      return;
    }
    const codigo = $("codigo").value.trim();
    estado.estudio = validado.url;
    estado.token = null;
    $("vincular").disabled = true;
    try {
      const payload = codigo ? { code: codigo, label: "AlterLife Flow" } : { label: "AlterLife Flow (Auto)" };
      const r = await chamar("/api/ponte/vincular", { json: payload });
      estado.token = r.token;
      await chrome.storage.local.set({ estudio: validado.url, token: r.token });
      $("codigo").value = "";
      situacao("Vinculada com sucesso.");
      registrar("Vínculo estabelecido com " + validado.url + ".", "ok");
    } catch (e) {
      situacao(e.message, "erro");
      registrar(e.message, "erro");
    } finally {
      $("vincular").disabled = false;
      desenharVinculo();
    }
  }

  async function carregarVinculo() {
    const salvo = await chrome.storage.local.get(["estudio", "token"]);
    estado.estudio = salvo.estudio || "http://127.0.0.1:8742";
    estado.token = salvo.token || null;
    if ($("estudio")) $("estudio").value = estado.estudio;

    if (estado.token) {
      desenharVinculo();
      const flow = await abaDoFlow();
      atualizarFlowBadge(flow);
      try {
        await batimento(flow);
        registrar("Conexão ativa com o estúdio restabelecida.", "ok");
      } catch (e) {
        if (e.status === 401) {
          // Token expirado ou revogado; tenta auto-vincular de novo sem perturbar o usuário
          await autoVincular(true);
        }
      }
    } else {
      desenharVinculo();
      // Primeira abertura: tenta auto-conectar silenciosamente ao estúdio local!
      await autoVincular(true);
      const flow = await abaDoFlow();
      atualizarFlowBadge(flow);
    }
  }

  async function abaDoFlow() {
    const abas = await chrome.tabs.query({ url: U.ENDERECOS_FLOW });
    const projetos = abas.filter((a) => U.projetoDoFlow(a.url));
    if (!projetos.length) return { erro: "Abra um projeto do Flow (flow.google.com/project/… ou labs.google/fx/…) e entre na sua conta." };
    if (projetos.length > 1) return { erro: "Há mais de um projeto do Flow aberto. Deixe apenas uma aba ativa." };
    const aba = projetos[0];
    return { aba, projeto: U.projetoDoFlow(aba.url) };
  }

  async function naAba(aba, mensagem) {
    try {
      const r = await chrome.tabs.sendMessage(aba.id, mensagem);
      if (r === undefined) return { ok: false, error: "A aba do Flow não respondeu. Recarregue a aba (F5)." };
      return r;
    } catch (e) {
      return { ok: false, error: "A aba do Flow não respondeu. Recarregue a aba (F5) após atualizar a extensão." };
    }
  }

  // ── fila ────────────────────────────────────────────────────────────────────────────────────────────────

  function desconectar() {
    estado.conectado = false;
    if (estado.timer) clearTimeout(estado.timer);
    estado.timer = null;
    atualizarFilaBadge(false);
    if (!estado.ocupado) situacao("Desconectada.");
  }

  function agendar(ms) {
    if (estado.timer) clearTimeout(estado.timer);
    if (estado.conectado) estado.timer = setTimeout(rodada, ms);
  }

  async function batimento(flow) {
    let atToken = null;
    if (flow.aba) {
      try {
        const r = await naAba(flow.aba, { type: "AL_AT_TOKEN" });
        if (r && r.ok) atToken = r.token;
      } catch { /* não impede o heartbeat */ }
    }
    return chamar("/api/ponte/batimento", {
      json: {
        flow_open: !flow.erro,
        flow_project: flow.projeto || null,
        extension_version: VERSAO,
        at_token: atToken,
      },
    });
  }

  async function rodada() {
    if (!estado.conectado || estado.ocupado) return;
    estado.ocupado = true;
    try {
      const flow = await abaDoFlow();
      atualizarFlowBadge(flow);
      await batimento(flow);
      if (flow.erro) {
        situacao("Esperando o Flow: " + flow.erro, "aviso");
        return;
      }
      const proxima = await chamar("/api/ponte/proxima", { json: {} });
      if (proxima.action === "wait") {
        situacao("Conectada. " + (proxima.reason || "Esperando a fila do estúdio."));
        mostrarTarefa(null);
        return;
      }
      if (proxima.action === "send") await enviar(proxima.task, flow);
      else if (proxima.action === "verify") await procurar(proxima.task, flow, null);
    } catch (e) {
      situacao(e.message, "erro");
      registrar(e.message, "erro");
    } finally {
      estado.ocupado = false;
      agendar(INTERVALO_MS);
    }
  }

  async function evento(tarefa, state, extra) {
    const r = await chamar(`/api/ponte/tentativas/${tarefa.attempt_id}/eventos`, { json: Object.assign({ state }, extra || {}) });
    if (!r.ok || r.abort) registrar(`${tarefa.file_stem}: ${r.message || "o estúdio mandou não seguir."}`, "erro");
    return r;
  }

  async function paraDataUrl(buffer, mime) {
    const blob = new Blob([buffer], { type: mime });
    return new Promise((resolve, reject) => {
      const leitor = new FileReader();
      leitor.onload = () => resolve(leitor.result);
      leitor.onerror = () => reject(leitor.error || new Error("leitura falhou"));
      leitor.readAsDataURL(blob);
    });
  }

  /** Antes do envio: nada gasto. Qualquer problema vira erro antes do envio e pausa a fila. */
  async function enviar(tarefa, flow) {
    mostrarTarefa(tarefa, "Anexando referências…");
    situacao(`Preparando ${tarefa.file_stem}…`);
    if (!(await evento(tarefa, "attaching")).ok) return;

    const refs = [];
    for (const ref of tarefa.references) {
      let bytes;
      try {
        bytes = await chamar(ref.url);
      } catch (e) {
        await evento(tarefa, "error", { message: `Referência “${ref.entity_name}”: ${e.message}` });
        return;
      }
      if ((await U.sha256Hex(bytes)) !== ref.sha256) {
        await evento(tarefa, "error", { message: `A referência “${ref.entity_name}” chegou diferente da aprovada.` });
        return;
      }
      const mime = sniffMime(bytes);
      refs.push({
        index: ref.index,
        sha256: ref.sha256,
        name: `AL-${tarefa.item_code}-ref${ref.index + 1}.${U.extensaoDe(mime)}`,
        dataUrl: await paraDataUrl(bytes, mime),
      });
    }

    const preparo = await naAba(flow.aba, { type: "AL_PREPARE", text: tarefa.text, refs });
    if (!preparo.ok) {
      await evento(tarefa, "error", { message: preparo.error || "Não consegui preparar a caixa do prompt." });
      return;
    }
    registrar(`${tarefa.file_stem}: ${preparo.attached.length} referência(s) anexada(s) e conferida(s).`, "ok");
    if (!(await evento(tarefa, "ready_to_send", { attached: preparo.attached })).ok) {
      await naAba(flow.aba, { type: "AL_CLEAR" });
      return;
    }

    const lista = await naAba(flow.aba, { type: "AL_LIST_MEDIA" });
    if (!lista.ok) {
      await evento(tarefa, "error", { message: "Não consegui ler as mídias do projeto do Flow: " + (lista.error || "") });
      return;
    }
    const falhasAntes = (await naAba(flow.aba, { type: "AL_FAILURES" })).count || 0;
    if (!estado.conectado) {
      registrar(`${tarefa.file_stem}: desconectada antes do envio; nada foi enviado.`, "aviso");
      return;
    }
    const linhaDeBase = lista.media.map((m) => m.name);
    const aviso = await evento(tarefa, "sending", { flow_project: flow.projeto, baseline: linhaDeBase });
    if (!aviso.ok) {
      await naAba(flow.aba, { type: "AL_CLEAR" });
      return;
    }

    mostrarTarefa(tarefa, "Enviando no Flow…");
    const envio = await naAba(flow.aba, { type: "AL_SUBMIT", text: tarefa.text });
    if (!envio.ok) {
      await evento(tarefa, "error", { message: "O clique em Criar não aconteceu: " + (envio.error || "sem detalhe") + " Confira o Flow antes de pedir outra tentativa." });
      return;
    }
    if (envio.confirmed) await evento(tarefa, "sent");
    else registrar(`${tarefa.file_stem}: o Flow não esvaziou a caixa; vou procurar o resultado sem reenviar.`, "aviso");
    registrar(`${tarefa.file_stem}: enviado com sucesso.`, "ok");
    await procurar(Object.assign({}, tarefa, { baseline: linhaDeBase }), flow, falhasAntes);
  }

  function sniffMime(buffer) {
    const b = new Uint8Array(buffer.slice(0, 12));
    if (b[0] === 0x89 && b[1] === 0x50) return "image/png";
    if (b[0] === 0xff && b[1] === 0xd8) return "image/jpeg";
    if (b[0] === 0x52 && b[1] === 0x49 && b[8] === 0x57 && b[9] === 0x45) return "image/webp";
    return "application/octet-stream";
  }

  const espera = (ms) => new Promise((r) => setTimeout(r, ms));

  async function procurar(tarefa, flow, falhasAntes) {
    if (tarefa.flow_project && tarefa.flow_project !== flow.projeto) {
      situacao(`O envio ${tarefa.file_stem} foi feito em outro projeto do Flow. Abra aquele projeto para procurar o resultado.`, "aviso");
      return;
    }
    mostrarTarefa(tarefa, "Esperando o Flow gerar…");
    const limite = Date.now() + ESPERA_MAX_MS;
    let anterior = null;
    while (estado.conectado) {
      await batimento(flow).catch(() => {});
      const lista = await naAba(flow.aba, { type: "AL_LIST_MEDIA" });
      const final = Date.now() >= limite;
      if (lista.ok) {
        const novas = U.novasDoPedido(lista.media, tarefa.baseline, tarefa.text).map((m) => m.name);
        if (!novas.length && falhasAntes !== null) {
          const falhas = await naAba(flow.aba, { type: "AL_FAILURES" });
          if ((falhas.count || 0) > falhasAntes) {
            await evento(tarefa, "failed", { message: falhas.reason || "o Flow mostrou falha no pedido" });
            mostrarTarefa(tarefa, "O Flow recusou.");
            return;
          }
        }
        if (U.estavel(anterior, novas) || final) {
          const decisao = await chamar(`/api/ponte/tentativas/${tarefa.attempt_id}/candidatos`, {
            json: { candidates: lista.media, final },
          });
          if (decisao.decision === "download" || decisao.decision === "ambiguous") {
            await recuperar(tarefa, flow, decisao);
            return;
          }
          if (decisao.decision === "uncertain") {
            registrar(`${tarefa.file_stem}: ${decisao.message || "sem resultado confirmado"} Nada foi reenviado.`, "erro");
            mostrarTarefa(tarefa, "Incerto: decida no estúdio.");
            return;
          }
        }
        anterior = novas;
        situacao(`${tarefa.file_stem}: esperando o Flow (${novas.length} imagem(ns) nova(s) deste pedido).`);
      } else if (final) {
        await evento(tarefa, "uncertain", { message: "Não consegui ler o projeto do Flow: " + (lista.error || "") });
        return;
      }
      await espera(PROCURA_MS);
    }
    registrar(`${tarefa.file_stem}: desconectada no meio da espera. Ao reconectar, só procura (não reenvia).`, "aviso");
  }

  async function recuperar(tarefa, flow, decisao) {
    mostrarTarefa(tarefa, `Trazendo ${decisao.names.length} imagem(ns) para o estúdio…`);
    if (decisao.decision === "ambiguous") registrar(`${tarefa.file_stem}: ${decisao.message}`, "erro");
    for (const nome of decisao.names) {
      const midia = await chrome.runtime.sendMessage({ type: "AL_FETCH_MEDIA", tabId: flow.aba.id, name: nome });
      if (!midia || !midia.ok) {
        registrar(`${tarefa.file_stem}: não consegui baixar uma imagem do Flow (${(midia && midia.error) || "sem resposta"}).`, "erro");
        continue;
      }
      const blob = await (await fetch(midia.dataUrl)).blob();
      try {
        const entregue = await chamar(`/api/ponte/tentativas/${tarefa.attempt_id}/arquivos`, {
          corpo: blob,
          cabecalhos: { "content-type": "application/octet-stream", "x-midia-flow": encodeURIComponent(nome) },
        });
        registrar(`${tarefa.file_stem}: ${entregue.file_name} chegou ao estúdio.`, "ok");
      } catch (e) {
        registrar(`${tarefa.file_stem}: o estúdio recusou o arquivo (${e.message}).`, "erro");
        return;
      }
    }
    const fim = await chamar(`/api/ponte/tentativas/${tarefa.attempt_id}/concluir`, { json: {} });
    if (fim.state === "done") registrar(`${tarefa.file_stem}: concluído. Revise no estúdio.`, "ok");
    else registrar(`${tarefa.file_stem}: ${fim.message || fim.state}`, fim.ok ? undefined : "erro");
    mostrarTarefa(tarefa, fim.state === "done" ? "Concluído (a revisar no estúdio)." : "Veja o item no estúdio.");
  }

  // ── inicialização e eventos ─────────────────────────────────────────────────────────────────────────────

  $("versao").textContent = "v" + VERSAO;
  $("conectar-estudio")?.addEventListener("click", () => autoVincular(false));
  $("vincular")?.addEventListener("click", vincular);
  $("verificar-conexao")?.addEventListener("click", async () => {
    try {
      const flow = await abaDoFlow();
      atualizarFlowBadge(flow);
      await batimento(flow);
      situacao("Estúdio online e respondendo.", "ok");
      registrar("Conexão verificada com sucesso.", "ok");
    } catch (e) {
      situacao("Erro ao verificar: " + e.message, "erro");
    }
  });

  $("desvincular")?.addEventListener("click", async () => {
    await chrome.storage.local.remove(["token"]);
    estado.token = null;
    desenharVinculo();
    situacao("Desconectada do estúdio.");
    registrar("Desconectada do estúdio.", "aviso");
  });

  $("conectar")?.addEventListener("change", (e) => {
    if (e.target.checked) {
      estado.conectado = true;
      atualizarFilaBadge(true);
      situacao("Escutando a fila…");
      agendar(0);
    } else {
      desconectar();
    }
  });

  $("limpar-log")?.addEventListener("click", () => {
    $("registro").innerHTML = "";
  });

  carregarVinculo();
})();
