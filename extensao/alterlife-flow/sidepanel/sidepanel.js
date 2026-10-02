/**
 * AlterLife Flow — painel lateral.
 *
 * Substitui a fila local da ELTON FLOW 1.5.3 (TXT dividido por linha, nome do arquivo tirado do prompt, "primeira
 * mídia nova", item concluído sem download): quem decide o que enviar e o que pertence a cada envio é o estúdio.
 *
 * O painel só:
 *  - fala com o estúdio NESTE computador (127.0.0.1/localhost), com o token do vínculo;
 *  - pede a próxima tarefa, anexa as referências que o estúdio mandou e confirma o que anexou;
 *  - avisa o estúdio ANTES de clicar em Criar (a partir daí nada é reenviado sozinho);
 *  - procura as mídias do projeto do Flow e entrega ao estúdio só as que ele atribuir à tentativa.
 * Não guarda cookie nem senha do Google: usa a sessão já aberta na aba do Flow.
 */
(function () {
  const U = self.ALUtil;
  const VERSAO = chrome.runtime.getManifest().version_name || chrome.runtime.getManifest().version;
  const INTERVALO_MS = 3000;
  const PROCURA_MS = 5000;
  const ESPERA_MAX_MS = 240000;
  const PROJETO_FLOW = /^https:\/\/labs\.google\/fx\/(?:[a-z-]+\/)?tools\/flow\/project\/([0-9a-f-]{36})/i;

  const $ = (id) => document.getElementById(id);
  const estado = { estudio: null, token: null, conectado: false, ocupado: false, timer: null };

  // ── registro e situação ─────────────────────────────────────────────────────────────────────────────────

  function registrar(texto, tipo) {
    const li = document.createElement("li");
    const hora = document.createElement("time");
    hora.textContent = new Date().toLocaleTimeString("pt-BR");
    li.append(hora, document.createTextNode(texto));
    if (tipo === "erro") li.className = "erro";
    $("registro").prepend(li);
    while ($("registro").children.length > 60) $("registro").lastChild.remove();
  }

  function situacao(texto, tipo) {
    const el = $("fila-situacao");
    el.textContent = texto;
    el.className = "situacao" + (tipo ? " " + tipo : "");
  }

  function mostrarTarefa(tarefa, etapa) {
    const el = $("tarefa");
    if (!tarefa) {
      el.hidden = true;
      el.textContent = "";
      return;
    }
    el.hidden = false;
    const refs = tarefa.references.map((r) => `${r.entity_name}${r.variant_name ? " (" + r.variant_name + ")" : ""}`);
    el.textContent =
      `${tarefa.file_stem}\nPrompt revisão ${tarefa.prompt_revision} · ${refs.length} referência(s): ` +
      `${refs.join(", ") || "nenhuma"}\n${etapa}`;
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
      throw new ErroEstudio("O estúdio não respondeu. Ele está aberto (scripts\\start.ps1)?", 0);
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

  async function carregarVinculo() {
    const salvo = await chrome.storage.local.get(["estudio", "token"]);
    estado.estudio = salvo.estudio || null;
    estado.token = salvo.token || null;
    if (salvo.estudio) $("estudio").value = salvo.estudio;
    desenharVinculo();
  }

  function desenharVinculo() {
    const ok = !!(estado.estudio && estado.token);
    $("desvinculado").hidden = ok;
    $("vinculado").hidden = !ok;
    $("estudio-atual").textContent = estado.estudio || "";
    $("conectar").disabled = !ok;
    if (!ok) {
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

  async function vincular() {
    const validado = U.validarEstudio($("estudio").value);
    if (!validado.ok) {
      situacao(validado.erro, "erro");
      return;
    }
    const codigo = $("codigo").value.trim();
    if (!codigo) {
      situacao("Digite o código gerado no estúdio.", "erro");
      return;
    }
    estado.estudio = validado.url;
    estado.token = null;
    $("vincular").disabled = true;
    try {
      const r = await chamar("/api/ponte/vincular", { json: { code: codigo } });
      estado.token = r.token;
      await chrome.storage.local.set({ estudio: validado.url, token: r.token });
      $("codigo").value = "";
      situacao("Vinculada. Ligue “Conectar à fila do estúdio” quando quiser usar.");
      registrar("Vínculo criado com " + validado.url + ".");
    } catch (e) {
      situacao(e.message, "erro");
    } finally {
      $("vincular").disabled = false;
      desenharVinculo();
    }
  }

  // ── aba do Flow ─────────────────────────────────────────────────────────────────────────────────────────

  async function abaDoFlow() {
    const abas = await chrome.tabs.query({ url: "https://labs.google/fx/*" });
    const projetos = abas.filter((a) => a.url && PROJETO_FLOW.test(a.url));
    if (!projetos.length) return { erro: "Abra um projeto do Flow (labs.google/fx/…/tools/flow/project/…) e entre na sua conta." };
    if (projetos.length > 1) return { erro: "Há mais de um projeto do Flow aberto. Deixe só uma aba de projeto." };
    const aba = projetos[0];
    return { aba, projeto: PROJETO_FLOW.exec(aba.url)[1] };
  }

  async function naAba(aba, mensagem) {
    try {
      const r = await chrome.tabs.sendMessage(aba.id, mensagem);
      if (r === undefined) return { ok: false, error: "A aba do Flow não respondeu. Recarregue a aba (F5)." };
      return r;
    } catch (e) {
      return { ok: false, error: "A aba do Flow não respondeu. Recarregue a aba (F5) depois de instalar ou atualizar a extensão." };
    }
  }

  // ── fila ────────────────────────────────────────────────────────────────────────────────────────────────

  function desconectar() {
    estado.conectado = false;
    if (estado.timer) clearTimeout(estado.timer);
    estado.timer = null;
    if (!estado.ocupado) situacao("Desconectada.");
  }

  function agendar(ms) {
    if (estado.timer) clearTimeout(estado.timer);
    if (estado.conectado) estado.timer = setTimeout(rodada, ms);
  }

  function batimento(flow) {
    return chamar("/api/ponte/batimento", {
      json: { flow_open: !flow.erro, flow_project: flow.projeto || null, extension_version: VERSAO },
    });
  }

  async function rodada() {
    if (!estado.conectado || estado.ocupado) return;
    estado.ocupado = true;
    try {
      const flow = await abaDoFlow();
      $("flow-situacao").textContent = flow.erro || `Projeto do Flow aberto (${flow.projeto.slice(0, 8)}…).`;
      $("flow-situacao").className = flow.erro ? "aviso" : "";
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

  /** Antes do envio: nada gasto. Qualquer problema vira erro "antes do envio" e o estúdio pausa a fila. */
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
    registrar(`${tarefa.file_stem}: ${preparo.attached.length} referência(s) anexada(s) e conferida(s).`);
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
      registrar(`${tarefa.file_stem}: desconectada antes do envio; nada foi enviado.`);
      return;
    }
    const linhaDeBase = lista.media.map((m) => m.name);
    const aviso = await evento(tarefa, "sending", { flow_project: flow.projeto, baseline: linhaDeBase });
    if (!aviso.ok) {
      await naAba(flow.aba, { type: "AL_CLEAR" });
      return;
    }

    // Daqui em diante pode gastar crédito: nada é repetido sozinho.
    mostrarTarefa(tarefa, "Enviando no Flow…");
    const envio = await naAba(flow.aba, { type: "AL_SUBMIT", text: tarefa.text });
    if (!envio.ok) {
      await evento(tarefa, "error", { message: "O clique em Criar não aconteceu: " + (envio.error || "sem detalhe") + " Confira o Flow antes de pedir outra tentativa." });
      return;
    }
    if (envio.confirmed) await evento(tarefa, "sent");
    else registrar(`${tarefa.file_stem}: o Flow não esvaziou a caixa; vou procurar o resultado sem reenviar.`);
    registrar(`${tarefa.file_stem}: enviado.`);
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

  /** Depois do envio: só procura. Reporta ao estúdio quando as mídias novas do pedido param de mudar. */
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
    registrar(`${tarefa.file_stem}: desconectada no meio da espera. Ao reconectar, só procura (não reenvia).`);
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
        registrar(`${tarefa.file_stem}: ${entregue.file_name} chegou ao estúdio.`);
      } catch (e) {
        registrar(`${tarefa.file_stem}: o estúdio recusou o arquivo (${e.message}).`, "erro");
        return;
      }
    }
    const fim = await chamar(`/api/ponte/tentativas/${tarefa.attempt_id}/concluir`, { json: {} });
    if (fim.state === "done") registrar(`${tarefa.file_stem}: concluído. Revise no estúdio.`);
    else registrar(`${tarefa.file_stem}: ${fim.message || fim.state}`, fim.ok ? undefined : "erro");
    mostrarTarefa(tarefa, fim.state === "done" ? "Concluído (a revisar no estúdio)." : "Veja o item no estúdio.");
  }

  // ── início ──────────────────────────────────────────────────────────────────────────────────────────────

  $("versao").textContent = "v" + VERSAO;
  $("vincular").addEventListener("click", vincular);
  $("desvincular").addEventListener("click", async () => {
    await chrome.storage.local.remove(["token"]);
    estado.token = null;
    desenharVinculo();
    situacao("Desvinculada. No estúdio, remova também o vínculo antigo.");
  });
  $("conectar").addEventListener("change", (e) => {
    if (e.target.checked) {
      estado.conectado = true;
      situacao("Conectando…");
      agendar(0);
    } else {
      desconectar();
    }
  });
  carregarVinculo();
})();
