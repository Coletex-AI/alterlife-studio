/**
 * AlterLife Flow · Studio Bridge — painel lateral.
 *
 * Ponte local oficial do AlterLife Studio com o Google Flow.
 *  - Fala com o estúdio local (127.0.0.1:8742); o vínculo é pedido aqui e autorizado pela pessoa no estúdio
 *    (um clique lá, sem digitar código) ou feito com o código gerado no estúdio;
 *  - Fila de pacotes de imagens no MODO DIRETO do Flow (caixa da grade, Agente desligado): lê a caixa, anexa as
 *    imagens de apoio conferindo cada passo, cola o texto do item e avisa o estúdio antes do único clique;
 *  - Nada é reenviado sozinho; falha, recusa ou estado inesperado pausam a fila;
 *  - Traz só os blocos novos, conferidos no histórico do editor, pelo arquivo exibido, para revisão no estúdio.
 *  - A fila de cenas (caminho antigo) está desligada nesta versão.
 */
(function () {
  const U = self.ALUtil;
  const VERSAO = chrome.runtime.getManifest().version_name || chrome.runtime.getManifest().version;
  const INTERVALO_MS = 3000;
  const PROCURA_MS = 5000;
  const PEDIDO_MS = 2000;
  const VERSAO_INSTALADA = chrome.runtime.getManifest().version;
  const ATUALIZACAO_MS = 180000;

  const $ = (id) => document.getElementById(id);
  const estado = {
    estudio: "http://127.0.0.1:8742", token: null, conectado: false, ocupado: false, timer: null,
    pedido: null, timerPedido: null,
    conta_flow: null,
  };
  const atualizacao = {
    pendente: null, manual: false, consultando: false, recarregando: false, bloqueada: false, timer: null,
  };

  // ── atualização da extensão descompactada ────────────────────────────────────────────────────────────────

  function avisoAtualizacao(texto, tipo) {
    const el = $("atualizacao-situacao");
    el.textContent = texto;
    el.className = "situacao" + (tipo ? " " + tipo : "");
    el.hidden = !texto;
  }

  function versaoMaisNova(disco, instalada) {
    const a = disco.split(".").map(Number), b = instalada.split(".").map(Number);
    for (let i = 0; i < Math.max(a.length, b.length); i++) {
      if ((a[i] || 0) !== (b[i] || 0)) return (a[i] || 0) > (b[i] || 0);
    }
    return false;
  }

  function trabalhoLocalAtivo() {
    return estado.ocupado || $("inspecionar").disabled || $("ler-configuracoes").disabled || $("inspecionar-gemini").disabled;
  }

  function agendarAtualizacao() {
    clearTimeout(atualizacao.timer);
    atualizacao.timer = setTimeout(() => verificarAtualizacao(), atualizacao.pendente ? INTERVALO_MS : ATUALIZACAO_MS);
  }

  async function restaurarAtualizacao() {
    const { atualizacaoExtensao: aviso } = await chrome.storage.local.get(["atualizacaoExtensao"]);
    if (aviso) {
      if (aviso.alvo === VERSAO_INSTALADA && aviso.estado === "tentada") {
        avisoAtualizacao(`Atualizada para ${VERSAO_INSTALADA}`, "ok");
        await chrome.storage.local.remove(["atualizacaoExtensao"]);
      } else {
        atualizacao.bloqueada = true;
        avisoAtualizacao(`Não foi possível atualizar para ${aviso.alvo}: após recarregar, a extensão continua em ` +
          `${VERSAO_INSTALADA}. Atualização automática parada; confira a pasta carregada.`, "erro");
        await chrome.storage.local.set({ atualizacaoExtensao: { ...aviso, estado: "bloqueada" } });
      }
    }
    agendarAtualizacao();
  }

  async function verificarAtualizacao(manual = false) {
    if (atualizacao.consultando || atualizacao.recarregando) return;
    if (atualizacao.bloqueada && !manual && !atualizacao.manual) return;
    if (!estado.token && !manual && !atualizacao.manual) return;
    atualizacao.consultando = true;
    if (manual) atualizacao.manual = true;
    try {
      const disco = estado.token
        ? await chamar("/api/ponte/extensao/versao")
        : { version: VERSAO_INSTALADA, fila_ativa: false };
      if (!atualizacao.manual && !versaoMaisNova(disco.version, VERSAO_INSTALADA)) {
        atualizacao.pendente = null;
        return;
      }
      atualizacao.pendente = disco.version;
      if (trabalhoLocalAtivo() || disco.fila_ativa) {
        avisoAtualizacao(versaoMaisNova(disco.version, VERSAO_INSTALADA)
          ? `Nova versão ${disco.version} pronta; recarrega ao terminar`
          : "Recarregar extensão solicitado; recarrega ao terminar", "aviso");
        return;
      }
      // Trava síncrona antes de persistir: nenhuma rodada/inspeção pode começar durante o await.
      atualizacao.recarregando = true;
      await chrome.storage.local.set({
        atualizacaoExtensao: { de: VERSAO_INSTALADA, alvo: disco.version, estado: "tentada" },
      });
      avisoAtualizacao(`Recarregando extensão para ${disco.version}…`, "aviso");
      chrome.runtime.reload();
    } catch (e) {
      if (atualizacao.recarregando) {
        atualizacao.bloqueada = true;
        atualizacao.manual = false;
      }
      atualizacao.recarregando = false;
      avisoAtualizacao("Não consegui recarregar a extensão: " + e.message, "erro");
    } finally {
      atualizacao.consultando = false;
      if (!atualizacao.recarregando) agendarAtualizacao();
    }
  }

  function trabalhoTerminou() {
    if (atualizacao.pendente) void verificarAtualizacao();
  }

  // ── registro e situação ─────────────────────────────────────────────────────────────────────────────────

  function registrar(texto, tipo, instante) {
    const li = document.createElement("li");
    const hora = document.createElement("time");
    hora.textContent = (instante ? new Date(instante) : new Date()).toLocaleTimeString("pt-BR");
    li.append(hora, document.createTextNode(texto));
    if (tipo === "erro") li.className = "erro";
    else if (tipo === "ok") li.className = "ok";
    else if (tipo === "aviso") li.className = "aviso";
    $("registro").prepend(li);
    while ($("registro").children.length > 80) $("registro").lastChild.remove();
  }

  const navegador = /Edg\//.test(navigator.userAgent) ? "Edge" : /Chrome\//.test(navigator.userAgent) ? "Chrome" : "Chromium";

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
    const doPacote = tarefa.source === "asset_item";
    $("tarefa-stem").textContent = doPacote ? `${tarefa.file_prefix} · envio ${tarefa.attempt_number}` : tarefa.file_stem || "Cena";
    $("tarefa-rev").textContent = doPacote ? `Pacote ${tarefa.export_code}` : `Prompt Rev. ${tarefa.prompt_revision || 1}`;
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
      resposta = await fetch(estado.estudio + caminho, { method: "POST", headers, body, credentials: "omit", cache: "no-store" });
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

  function desenharPedido() {
    const p = estado.pedido;
    $("pedido-vinculo").hidden = !p;
    $("conectar-estudio").hidden = !!p;
    if (p) {
      $("pedido-codigo").textContent = p.check;
      $("pedido-id-extensao").textContent = chrome.runtime.id;
    }
  }

  async function encerrarPedido(motivo, tipo) {
    if (estado.timerPedido) clearTimeout(estado.timerPedido);
    estado.timerPedido = null;
    estado.pedido = null;
    await chrome.storage.local.remove(["pedido"]);
    desenharPedido();
    if (motivo) {
      situacao(motivo, tipo);
      registrar(motivo, tipo);
    }
  }

  /**
   * Pede o vínculo ao estúdio. Nada fica vinculado até a pessoa clicar em "Autorizar esta extensão" no estúdio,
   * conferindo o código mostrado aqui. Depois disso, esta extensão (a mesma origem e o segredo do pedido) busca o
   * token, uma única vez.
   */
  async function pedirVinculo() {
    const validado = U.validarEstudio($("estudio")?.value || estado.estudio || "http://127.0.0.1:8742");
    if (!validado.ok) {
      situacao(validado.erro, "erro");
      return;
    }
    estado.estudio = validado.url;
    estado.token = null;
    $("conectar-estudio").disabled = true;
    try {
      const r = await chamar("/api/ponte/pedidos", { json: { label: `${navegador} · AlterLife` } });
      estado.pedido = { id: r.request_id, secret: r.secret, check: r.check_code, expira: Date.parse(r.expires_at), estudio: validado.url };
      await chrome.storage.local.set({ estudio: validado.url, pedido: estado.pedido });
      desenharPedido();
      situacao(`Aguardando autorização no estúdio (código ${r.check_code}).`, "aviso");
      registrar(`Pedido de vínculo enviado ao estúdio; código de conferência ${r.check_code}.`);
      aguardarAutorizacao();
    } catch (e) {
      situacao(e.message, "erro");
      registrar("Falha ao pedir vínculo: " + e.message, "erro");
    } finally {
      $("conectar-estudio").disabled = false;
    }
  }

  async function aguardarAutorizacao() {
    if (estado.timerPedido) clearTimeout(estado.timerPedido);
    estado.timerPedido = null;
    const p = estado.pedido;
    if (!p) return;
    if (Date.now() > p.expira) {
      await encerrarPedido("O pedido de vínculo venceu. Clique em Conectar ao Estúdio de novo.", "erro");
      return;
    }
    try {
      const r = await chamar(`/api/ponte/pedidos/${encodeURIComponent(p.id)}/token`, { json: { secret: p.secret } });
      if (r.state === "approved" && r.token) {
        estado.token = r.token;
        await chrome.storage.local.set({ estudio: p.estudio, token: r.token });
        await encerrarPedido();
        desenharVinculo();
        situacao("Vinculada ao AlterLife Studio.", "ok");
        registrar("Vínculo autorizado no estúdio em " + p.estudio + ".", "ok");
        await ligarEscutaSePreferida();
        return;
      }
    } catch (e) {
      if (e.status === 401 || e.status === 403) {
        await encerrarPedido("Pedido de vínculo recusado ou vencido no estúdio.", "erro");
        return;
      }
      // Estúdio fora do ar por um instante: tenta de novo até o prazo do pedido.
    }
    if (estado.pedido === p) estado.timerPedido = setTimeout(aguardarAutorizacao, PEDIDO_MS);
  }

  /** Vínculo manual com código (mantido para compatibilidade). */
  async function vincular() {
    const validado = U.validarEstudio($("estudio").value);
    if (!validado.ok) {
      situacao(validado.erro, "erro");
      return;
    }
    const codigo = $("codigo").value.trim();
    if (!codigo) {
      situacao("Digite o código gerado no estúdio (página Produção, Vincular extensão).", "erro");
      return;
    }
    estado.estudio = validado.url;
    estado.token = null;
    $("vincular").disabled = true;
    try {
      const r = await chamar("/api/ponte/vincular", { json: { code: codigo, label: `${navegador} · AlterLife` } });
      estado.token = r.token;
      await chrome.storage.local.set({ estudio: validado.url, token: r.token });
      $("codigo").value = "";
      situacao("Vinculada com sucesso.");
      registrar("Vínculo estabelecido com " + validado.url + ".", "ok");
      await ligarEscutaSePreferida();
    } catch (e) {
      situacao(e.message, "erro");
      registrar(e.message, "erro");
    } finally {
      $("vincular").disabled = false;
      desenharVinculo();
    }
  }

  async function carregarVinculo() {
    const salvo = await chrome.storage.local.get(["estudio", "token", "pedido"]);
    estado.estudio = salvo.estudio || "http://127.0.0.1:8742";
    estado.token = salvo.token || null;
    if ($("estudio")) $("estudio").value = estado.estudio;
    desenharVinculo();
    const flow = await abaDoFlow();
    atualizarFlowBadge(flow);

    if (estado.token) {
      try {
        await batimento(flow);
        registrar("Conexão ativa com o estúdio restabelecida.", "ok");
        await ligarEscutaSePreferida();
      } catch (e) {
        // 401: o vínculo foi desfeito no estúdio. Não se vincula de novo sozinha: a pessoa clica em Conectar.
        // Outro erro (estúdio reiniciando, por exemplo): a escuta liga assim mesmo e tenta de novo a cada rodada.
        if (e.status !== 401) {
          situacao(e.message, "erro");
          await ligarEscutaSePreferida();
        }
      }
    } else if (salvo.pedido) {
      // Painel reaberto com um pedido ainda em espera: continua esperando a autorização.
      estado.pedido = salvo.pedido;
      desenharPedido();
      aguardarAutorizacao();
    }
  }

  async function abaDoFlow() {
    const abas = await chrome.tabs.query({ url: U.ENDERECOS_FLOW });
    const projetos = abas.filter((a) => U.projetoDoFlow(a.url));
    if (!projetos.length) return { erro: "Abra um projeto do Flow (flow.google.com/project/… ou labs.google/fx/…) e entre na sua conta." };
    if (projetos.length > 1) return { erro: "Há mais de um projeto do Flow aberto. Deixe apenas uma aba ativa." };
    const aba = projetos[0];
    const projeto = U.projetoDoFlow(aba.url);
    aprenderProjeto(aba.url, projeto);
    return { aba, projeto };
  }

  // ── revezamento de contas do Flow (08/10/2026) ──────────────────────────────────────────────────────────────
  // O Flow escolhe a conta Google pelo endereço (/u/N/). Ao ver “limite de uso” (nada cobrado), a extensão marca a
  // conta, abre a próxima da lista já logada no Edge, no projeto que conhece dela (ou cria um) e avisa no console.
  // A fila parada não é retomada aqui: o agente recria a fila no projeto novo (as imagens que faltarem sobem como
  // cópia). Nada de tela de login, senha ou cookie.
  const contas = { revezar: true, ordem: [0, 1, 2, 3, 4], projetos: {}, esgotadas: {} };

  async function carregarContas() {
    const { contasFlow } = await chrome.storage.local.get(["contasFlow"]);
    Object.assign(contas, contasFlow || {});
    if ($("revezar")) $("revezar").checked = contas.revezar !== false;
    if ($("contas-ordem")) $("contas-ordem").value = contas.ordem.join(",");
    desenharContas();
  }

  async function salvarContas() {
    await chrome.storage.local.set({ contasFlow: { ...contas } });
    desenharContas();
  }

  function desenharContas() {
    const el = $("contas-situacao");
    if (!el) return;
    const agora = Date.now();
    const conhecidos = Object.entries(contas.projetos).map(([c, p]) => `${c}→${String(p).slice(0, 8)}`).join(", ") || "nenhum";
    const limite = Object.entries(contas.esgotadas)
      .filter(([, t]) => agora - t < U.VALIDADE_LIMITE_MS)
      .map(([c, t]) => `${c} (há ${Math.max(1, Math.round((agora - t) / 60000))} min)`)
      .join(", ");
    el.textContent = `Projetos conhecidos: ${conhecidos}.` + (limite ? ` No limite: ${limite}.` : "");
  }

  function aprenderProjeto(url, projeto) {
    const conta = U.contaDoFlow(url);
    if (conta === null || !projeto || contas.projetos[String(conta)] === projeto) return;
    contas.projetos[String(conta)] = projeto;
    salvarContas();
  }

  async function esperarAba(tabId, condicao, ms) {
    const fim = Date.now() + ms;
    while (Date.now() < fim) {
      const aba = await chrome.tabs.get(tabId).catch(() => null);
      if (aba && condicao(aba)) return aba;
      await espera(1000);
    }
    return null;
  }

  async function trocarConta(aba) {
    const atual = U.contaDoFlow(aba.url) ?? 0;
    if (!contas.revezar) {
      registrar(`Conta ${atual}: limite de uso do Flow (nada cobrado). Revezamento desligado: troque de conta no Flow.`, "aviso");
      return;
    }
    contas.esgotadas[String(atual)] = Date.now();
    const proxima = U.proximaConta(contas.ordem, atual, contas.esgotadas, Date.now());
    await salvarContas();
    if (proxima === null) {
      registrar("Todas as contas da lista estão no limite de uso. A fila fica pausada.", "erro");
      return;
    }
    const conhecido = contas.projetos[String(proxima)] || null;
    registrar(`Conta ${atual} chegou ao limite de uso (nada cobrado). Abrindo a conta ${proxima}` +
      (conhecido ? ` no projeto ${conhecido.slice(0, 8)}…` : " e criando um projeto nela…"), "aviso");  // prettier-ignore
    await chrome.tabs.update(aba.id, { url: U.enderecoDaConta(proxima, conhecido) });
    if (!conhecido) {
      const carregada = await esperarAba(aba.id, (a) => a.status === "complete" && U.contaDoFlow(a.url) === proxima, 30000);
      if (!carregada) {
        registrar(`A conta ${proxima} não abriu em 30 s. Abra um projeto nela à mão.`, "erro");
        return;
      }
      await espera(3000); // a página inicial do Flow termina de desenhar os cartões
      const r = await naAba(carregada, { type: "AL_NOVO_PROJETO" });
      if (!r.ok) {
        registrar(`Não consegui criar o projeto na conta ${proxima}: ${r.error}. Abra um projeto nela à mão.`, "erro");
        return;
      }
    }
    const aberta = await esperarAba(aba.id, (a) => U.contaDoFlow(a.url) === proxima && !!U.projetoDoFlow(a.url), 60000);
    if (!aberta) {
      registrar(`A conta ${proxima} abriu, mas sem projeto em 60 s. Abra um projeto nela à mão.`, "erro");
      return;
    }
    aprenderProjeto(aberta.url, U.projetoDoFlow(aberta.url));
    registrar(`Conta ${proxima} pronta no projeto ${U.projetoDoFlow(aberta.url).slice(0, 8)}. O agente recria a fila neste ` +
      "projeto; as imagens que faltarem sobem como cópia.", "ok");  // prettier-ignore
  }

  async function naAba(aba, mensagem) {
    let monitor = null;
    let monitorando = false;
    const acompanhar = async () => {
      if (monitorando) return;
      monitorando = true;
      try {
        await batimento({ aba, projeto: U.projetoDoFlow(aba.url), erro: null });
      } catch (e) {
        registrar(`Não consegui atualizar a espera humana: ${e.message}`, "aviso");
      } finally {
        monitorando = false;
      }
    };
    try {
      if (["AL_DIR_PREPARE", "AL_DIR_RESET", "AL_DIR_SETTINGS", "AL_DIR_ADJUST", "AL_DIR_SEND"].includes(mensagem.type)) {
        await acompanhar();
        monitor = setInterval(acompanhar, 500);
      }
      const r = await chrome.tabs.sendMessage(aba.id, mensagem);
      if (r === undefined) return { ok: false, error: "A aba do Flow não respondeu. Recarregue a aba (F5)." };
      if ("conta_flow" in r) estado.conta_flow = r.conta_flow;
      return r;
    } catch (e) {
      return { ok: false, error: "A aba do Flow não respondeu. Recarregue a aba (F5) após atualizar a extensão." };
    } finally {
      if (monitor) {
        clearInterval(monitor);
        await acompanhar();
      }
    }
  }

  // ── inspeção da tela (só leitura) ───────────────────────────────────────────────────────────────────────

  /**
   * Lê a tela do Flow (inspect.js), anota método e caminho da rede por alguns segundos (service worker, MAIN world),
   * tira captura da aba e manda tudo ao estúdio. Nada é clicado, digitado, anexado ou enviado no Flow.
   */
  async function inspecionar() {
    const el = $("inspecao-situacao");
    const aviso = (texto, tipo) => {
      el.textContent = texto;
      el.className = "situacao" + (tipo ? " " + tipo : "");
      registrar(texto, tipo);
    };
    if (!estado.token) return aviso("Conecte a extensão ao estúdio antes de inspecionar.", "erro");
    if (estado.ocupado || trabalhoLocalAtivo() || atualizacao.recarregando) return aviso("A extensão está trabalhando agora; inspecione quando terminar.", "erro");
    $("inspecionar").disabled = true;
    try {
      const flow = await abaDoFlow();
      if (flow.erro) return aviso(flow.erro, "erro");
      aviso("Inspeção em 10 s: abra à mão o menu que quer registrar; não gere nem envie mídia.");
      const rede = await chrome.runtime.sendMessage({ type: "AL_INSPECT_NETWORK", tabId: flow.aba.id, ms: 10000 });
      // Clicar no painel fecha os menus do Flow. Ler só no fim permite à pessoa reabri-los durante a espera.
      const leitura = await naAba(flow.aba, { type: "AL_INSPECT" });
      if (!leitura?.ok) throw new Error(leitura?.error || "a aba do Flow não respondeu; recarregue a aba (F5)");
      const relatorio = leitura.relatorio;
      relatorio.rede = Object.assign({}, relatorio.rede, {
        observadas: rede?.ok ? rede.observadas : [],
        janela_ms: rede?.janela_ms,
        observacao_erro: rede?.ok ? undefined : rede?.error,
      });
      relatorio.extensao = { versao: VERSAO, navegador: navigator.userAgent, projeto: flow.projeto };
      let captura = null;
      const aba = await chrome.tabs.get(flow.aba.id);
      if (aba.active) {
        const c = await chrome.runtime.sendMessage({ type: "AL_CAPTURE_TAB", tabId: aba.id, windowId: aba.windowId });
        if (c?.ok) captura = c.dataUrl;
        else
          relatorio.captura_erro =
            "o navegador não deixou capturar a aba (" + (c?.error || "recusada") + "). Para a captura, feche o painel " +
            "e abra de novo clicando no ícone da extensão com a aba do Flow à frente; ou tire um print com Win+Shift+S";
      } else {
        relatorio.captura_erro = "A aba do Flow não estava à vista na janela dela; sem captura.";
      }
      aviso("Mandando o relatório ao estúdio…");
      const salvo = await chamar("/api/ponte/inspecoes", { json: relatorio });
      if (captura) {
        const blob = await (await fetch(captura)).blob();
        await chamar(`/api/ponte/inspecoes/${encodeURIComponent(salvo.id)}/captura`, {
          corpo: blob, cabecalhos: { "content-type": "image/png" },
        });
      }
      aviso(`Inspeção salva no estúdio: ${salvo.report_file}${captura ? " e a captura" : " (sem captura: " + relatorio.captura_erro + ")"}.`, "ok");
    } catch (e) {
      aviso("Inspeção não concluída: " + e.message, "erro");
    } finally {
      $("inspecionar").disabled = false;
      trabalhoTerminou();
    }
  }

  async function lerConfiguracoesFlow() {
    const el = $("inspecao-situacao");
    if (!estado.token || trabalhoLocalAtivo() || atualizacao.recarregando) {
      el.textContent = "Conecte ao Estúdio e pare a fila/inspeção antes de ler configurações.";
      return;
    }
    estado.ocupado = true;
    $("ler-configuracoes").disabled = $("inspecionar").disabled = true;
    try {
      const flow = await abaDoFlow();
      if (flow.erro) { el.textContent = flow.erro; return; }
      el.textContent = "Abrindo e lendo configurações/modelos; nenhuma opção será selecionada.";
      const leitura = await naAba(flow.aba, { type: "AL_DIR_SETTINGS", fresh: true, inspect: true });
      // Diagnóstico de falha também precisa ficar salvo: menu ausente/custo ambíguo é evidência útil.
      const { inspecao, conta_flow, ...conclusao } = leitura;
      const relatorio = {
        pagina: { endereco: flow.aba.url.split(/[?#]/)[0] },
        extensao: { versao: VERSAO, navegador: navigator.userAgent, projeto: flow.projeto },
        configuracoes_flow: { ...(inspecao || {}), conclusao },
        travas: ["Leitura ativa autorizada: abre somente gatilho/lista e fecha com Escape, fundo ou gatilho, conferindo fechado.",
          "Nenhuma opção, aceite de direitos, prompt, anexo ou geração alterado."],
      };
      const salvo = await chamar("/api/ponte/inspecoes", { json: relatorio });
      el.textContent = `Configurações salvas no Estúdio: ${salvo.report_file}. ` +
        (leitura.ok && inspecao?.completa ? "Leitura completa, menus fechados; nada enviado." : "Leitura incompleta; veja o diagnóstico salvo.");
      registrar(el.textContent, leitura.ok && inspecao?.completa ? "ok" : "aviso");
    } catch (e) {
      el.textContent = "Não consegui salvar as configurações: " + e.message;
      registrar(el.textContent, "erro");
    } finally {
      estado.ocupado = false;
      $("ler-configuracoes").disabled = $("inspecionar").disabled = false;
      trabalhoTerminou();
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
    let direitos = null;
    if (flow.aba) {
      try {
        const r = await naAba(flow.aba, { type: "AL_AT_TOKEN" });
        if (r && r.ok) atToken = r.token;
      } catch { /* não impede o heartbeat */ }
      try {
        direitos = await naAba(flow.aba, { type: "AL_DIR_RIGHTS" });
        if (!direitos.ok) throw new Error(direitos.error || "Não consegui ler o aviso de direitos.");
        if (direitos.espera_humano) situacao(`espera humano: aceite de direitos de imagem na conta ${direitos.conta_flow?.indice ?? "?"}`, "aviso");
      } catch (e) {
        // Uma vez por problema (Coletex, 12/10: o mesmo aviso a cada 3 s enchia o console e escondia o Gemini).
        if (estado.ultimoErroFlow !== e.message) registrar(`Flow: ${e.message}; a fila Gemini continua independente.`, "erro");
        estado.ultimoErroFlow = e.message;
        flow.erro = e.message;
      }
      if (!flow.erro && estado.ultimoErroFlow) {
        registrar("Flow: a aba voltou a responder.", "ok");
        estado.ultimoErroFlow = null;
      }
    }
    return chamar("/api/ponte/batimento", {
      json: {
        flow_open: !flow.erro,
        flow_project: flow.projeto || null,
        conta_flow: direitos?.conta_flow || null,
        direitos_imagem: !!direitos?.espera_humano,
        extension_version: VERSAO,
        navegador,
        at_token: atToken,
      },
    });
  }

  // Um painel por navegador atende as filas (Coletex, 12/10: com o painel aberto em duas janelas, os dois pegaram a
  // mesma troca e subiram o vídeo duas vezes ao mesmo tempo, e a subida travou). O cadeado do navegador (Web Locks)
  // fica com o primeiro painel enquanto ele estiver aberto; os outros esperam na fila do cadeado e assumem sozinhos.
  let donoDaFila = typeof navigator.locks?.request !== "function"; // sem Web Locks (testes): segue como antes
  if (!donoDaFila) {
    navigator.locks.request("alterlife-fila-do-navegador", () => {
      donoDaFila = true;
      registrar("Este painel atende as filas deste navegador.", "ok");
      return new Promise(() => {}); // segura o cadeado até o painel fechar
    }).catch(() => {});
  }

  async function rodada() {
    if (!donoDaFila) {
      situacao("Outro painel desta extensão já atende as filas neste navegador; este só observa. Feche os painéis repetidos.", "aviso");
      agendar(INTERVALO_MS);
      return;
    }
    if (!estado.conectado || estado.ocupado || trabalhoLocalAtivo() || atualizacao.recarregando) {
      agendar(INTERVALO_MS);
      return;
    }
    estado.ocupado = true;
    try {
      const flow = await abaDoFlow();
      atualizarFlowBadge(flow);
      await batimento(flow);
      // Gemini Imagens (X01): um pedido por vez, sem depender do Flow. Estúdio sem a rota (404): segue só o Flow.
      const pedidoGemini = await chamar("/api/ponte/gemini/proxima", { json: {} }).catch((e) => {
        if (e.status === 404) return { action: "wait" };
        throw e;
      });
      if (pedidoGemini.action === "send") return await gemini.executar(pedidoGemini.task);
      if (flow.erro) {
        situacao("Esperando o Flow: " + flow.erro, "aviso");
        return;
      }
      // Só a fila de PACOTES DE IMAGENS, no modo direto do Flow. A fila de cenas usava o caminho antigo (content.js:
      // editor Slate e API antiga), que não confere com a tela atual do Flow: fica desligada nesta versão.
      const pacote = await chamar("/api/ponte/pacotes/proxima", { json: {} });
      if (pacote.action === "probe") return await lerCaixa(pacote, flow);
      if (pacote.action === "send") return await enviarPacote(pacote.task, flow);
      if (pacote.action === "verify") return await procurarPacote(pacote.task, flow);
      const troca = await chamar("/api/ponte/trocas/proxima", { json: {} });
      if (troca.task) return await executarTroca(troca, flow);
      situacao("Conectada. " + (pacote.reason || "Esperando a fila de pacotes do estúdio."));
      mostrarTarefa(null);
    } catch (e) {
      situacao(e.message, "erro");
      registrar(e.message, "erro");
    } finally {
      estado.ocupado = false;
      agendar(INTERVALO_MS);
      trabalhoTerminou();
    }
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

  function sniffMime(buffer) {
    const b = new Uint8Array(buffer.slice(0, 12));
    if (b[0] === 0x89 && b[1] === 0x50) return "image/png";
    if (b[0] === 0xff && b[1] === 0xd8) return "image/jpeg";
    if (b[0] === 0x52 && b[1] === 0x49 && b[8] === 0x57 && b[9] === 0x45) return "image/webp";
    return "application/octet-stream";
  }

  const espera = (ms) => new Promise((r) => setTimeout(r, ms));

  // ── fila de pacotes de imagens (MODO DIRETO do Flow: caixa da grade, Agente desligado) ──────────────────────

  const ESPERA_PACOTE_MS = 360000;
  // Vídeo demora mais para gerar: limite de observação maior (não é espera fixa nem motivo de reenvio).
  const ESPERA_VIDEO_MS = 15 * 60000;
  const MAX_FALHAS_LEITURA = 3;
  const MAX_VOLTAS_GRADE = 3;
  /** T51: recusas do Estúdio por resultado (chave da mídia no Flow). */
  const RECUSAS_RESULTADO = new Map();
  // T71: blocos com outro texto (não são deste trecho) e avisos já dados, por trecho; recarregar o painel zera.
  const DESCARTADOS_TROCA = new Map();
  const AVISADOS_TROCA = new Set();
  const ESPERA_GRADE_MS = 3 * 60000;

  /** F2-37: envio único autorizado; retomada apenas procura, nunca regenera. T44 correção 1: cada passo do envio e
   *  cada erro vão ao Monitor (com horário); o erro vai ao Estúdio com o mesmo texto. */
  async function executarTroca(action, flow) {
    const task = action.task;
    const base = `/api/ponte/trocas/segmentos/${task.id}`;
    const event = (json) => chamar(base + "/eventos", { json });
    const monitor = (texto, tipo) => registrar(`Trocar a pessoa · trecho ${task.position + 1}: ${texto}`, tipo);
    situacao(`Trocar a pessoa · trecho ${task.position + 1}: ${action.action}`);
    if (task.flow_project && task.flow_project !== flow.projeto) {
      situacao("Abra o projeto do Flow em que este trecho foi enviado; não reenviei.", "aviso");
      return;
    }
    if (action.action === "send") {
      let autorizado = false;
      // Passos que acontecem na aba do Flow (video-edit.js) chegam aqui enquanto acontecem.
      const ouvir = (m, sender) => {
        if (sender?.id === chrome.runtime.id && m?.type === "AL_VIDEO_PASSO") monitor(m.texto);
      };
      chrome.runtime.onMessage.addListener(ouvir);
      try {
        monitor(`pedido recebido do Estúdio; projeto do Flow ${flow.projeto || "?"}`);
        const files = [];
        for (const ref of [task.source, ...task.references]) {
          const bytes = await chamar(ref.url);
          if (await U.sha256Hex(bytes) !== ref.sha256) throw new Error(`Antes do Flow (baixar o pacote do Estúdio): ${ref.name} difere do pacote.`);
          files.push({ ...ref, dataUrl: await paraDataUrl(bytes, ref.mime) });
        }
        monitor(`pacote baixado do Estúdio e conferido (sha256): ${files.map((f) => f.name).join(", ")}`);
        const prepared = await naAba(flow.aba, { type: "AL_VIDEO_PREPARE", source: files[0],
          refs: files.slice(1), text: task.text, duration_s: task.duration_s });
        if (!prepared.ok) throw new Error(prepared.error || "Edição não preparada (a aba do Flow não respondeu).");
        const s = prepared.settings;
        monitor(`caixa pronta: ${prepared.attached.map((a) => `${a.kind === "video" ? "vídeo" : "imagem"} ${a.como || "anexada"}`).join(", ")}; ` +
          `${s.model}, ${s.resolution}, ${s.duration_s} s, ×${s.count}, ${s.cost_credits} créditos. Pedindo a autorização do Estúdio.`, "ok");
        const grant = await event({ state: "sending", ...prepared, flow_project: flow.projeto });
        if (!grant.ok) throw new Error(`Estúdio recusou o envio: ${grant.message || "sem motivo"}`);
        autorizado = true;
        monitor("Estúdio autorizou; conferência final e clique único");
        const sent = await naAba(flow.aba, { type: "AL_VIDEO_SEND", text: task.text,
          duration_s: task.duration_s, attached: prepared.attached, cost_credits: prepared.settings.cost_credits });
        // sending já persistido: erro/perda de resposta não abre nova autorização.
        monitor(sent.ok ? "clique único feito; procurando resultado." : `envio incerto (${sent.error || "sem resposta"}); procurando sem reenviar.`, sent.ok ? "ok" : "aviso");
        task.baseline = prepared.baseline;
        task.attached = prepared.attached;
      } catch (e) {
        // Antes da autorização: nada foi clicado, o Estúdio registra o passo e libera a reserva (T44). Depois dela, o
        // Estúdio ignora o erro (o trecho continua “enviando”) e a próxima volta só procura, nunca reenvia.
        monitor(autorizado ? `envio incerto: ${e.message}` : `não enviado: ${e.message}`, "erro");
        await event({ state: "error", message: e.message });
        return;
      } finally {
        chrome.runtime.onMessage.removeListener(ouvir);
      }
    }
    await naAba(flow.aba, { type: "AL_DIR_BACK" });
    const seen = await naAba(flow.aba, { type: "AL_DIR_RESULTS", baseline: task.baseline, media: "video" });
    if (!seen.ok) { monitor(`não consegui ler a grade do Flow: ${seen.error || "sem resposta"}; tento de novo na próxima volta`, "aviso"); return; }
    if (seen.falha) {
      const policy = /pol[ií]tica|content.?policy|safety.?filter|generation.?rejected|recusad/i.test(seen.falha);
      const texto = `${policy ? "recusa de política" : "o Flow mostrou falha no resultado"}: “${seen.falha}”; nenhum retry.`;
      monitor(texto, "erro");
      await event({ state: policy ? "refused" : "failed", message: texto });
      return;
    }
    const matching = [];
    const descartados = DESCARTADOS_TROCA.get(task.id) || new Set();
    DESCARTADOS_TROCA.set(task.id, descartados);
    for (const key of seen.carregados || []) {
      // T71 (12/10): cada volta abria e fechava o mesmo vídeo. Bloco com OUTRO texto não é deste pedido: não reabre.
      if (descartados.has(key)) continue;
      const detail = await detalhesDoBloco(flow, key, false, task.attached?.length);
      if (!detail.ok || detail.midia !== "video") continue;
      const normalized = (t) => String(t || "").replace(/\s+/g, " ").trim();
      if (normalized(detail.history_text) !== normalized(task.text)) { descartados.add(key); continue; }
      const ids = detail.history_ref_ids;
      const expected = (task.attached || []).map(a => a.file_id);
      const source = (task.attached || []).find(a => a.kind === "video")?.file_id;
      const todos = ids?.length === expected.length && new Set(ids).size === expected.length && expected.every(id => ids.includes(id));
      // Com 7 anexos (vídeo + 6 imagens) o histórico do Flow mostra só parte das miniaturas: o pedido de 12/10 21:19
      // nunca conferia e a extensão reabria o vídeo sem parar. Bloco NOVO (fora da linha de base), com o MESMO texto,
      // cujos anexos lidos são todos do pacote e incluem o vídeo de origem, é deste pedido.
      const parte = !todos && ids?.length > 0 && ids.every(id => expected.includes(id)) && (!source || ids.includes(source));
      if (todos || parte) {
        // A página agrupa imagem/vídeo; só depois de conferir os ids, normalizar à ordem lógica do pacote.
        if (parte) monitor(`resultado com o mesmo texto; o Flow mostra ${ids.length} de ${expected.length} anexos, todos do pacote (inclui o vídeo de origem)`);
        matching.push({ key, detail: { ...detail, history_ref_ids: expected } });
      } else if (!AVISADOS_TROCA.has(`${task.id}:${key}`)) {
        AVISADOS_TROCA.add(`${task.id}:${key}`);
        monitor(`resultado com o mesmo texto, mas os anexos não conferem (li ${ids ? ids.length : "ilegíveis"} de ${expected.length}); continuo procurando sem reenviar`, "aviso");
      }
    }
    if (matching.length !== 1) {
      situacao(matching.length ? "Mais de um resultado correspondente; confira à mão." : "Esperando resultado correspondente; sem reenviar.", "aviso");
      return;
    }
    const { key, detail } = matching[0];
    // T51: o Estúdio recusou o MP4 e a extensão baixava de novo a cada volta (11/10 22:24). Depois de 3 recusas do
    // mesmo resultado, para de baixar e avisa uma vez; recarregar o painel zera a contagem.
    const recusas = RECUSAS_RESULTADO.get(key) || 0;
    if (recusas >= 3) { situacao("O Estúdio recusou este resultado 3 vezes; parei de baixar. Confira no Estúdio.", "erro"); return; }
    const downloaded = await baixarVideoPeloMenu(flow, key);
    if (!downloaded.ok) { monitor(downloaded.error || "Download não terminou.", "aviso"); return; }
    try {
      await chamar(base + "/arquivo-baixado", { json: { path: downloaded.arquivo, key,
        history_text: detail.history_text, history_ref_ids: detail.history_ref_ids } });
    } catch (e) {
      RECUSAS_RESULTADO.set(key, recusas + 1);
      monitor(`o Estúdio recusou o MP4 (${recusas + 1} de 3): ${e.message}`, "erro");
      return;
    }
    monitor("MP4 devolvido ao Estúdio; candidato, nunca aprovado sozinho.", "ok");
  }


  async function eventoPacote(tarefa, state, extra) {
    const r = await chamar(`/api/ponte/pacotes/tentativas/${tarefa.attempt_id}/eventos`, {
      json: Object.assign({ state, conta_flow: estado.conta_flow }, extra || {}),
    });
    if (!r.ok || r.abort) {
      const texto = `${tarefa.file_prefix}: ${r.message || "o estúdio mandou não seguir."}`;
      registrar(texto, "erro");
      situacao(texto, "erro");
    }
    return r;
  }

  const descreverConf = (r) => {
    const s = r.settings || {};
    const agente = r.agent_on ? "Agente LIGADO" : r.agent_on === false ? "Agente desligado" : "Agente: não sei";
    return `${s.mode || "?"}, ${s.model || "?"}, ${s.aspect || "?"}, x${s.count || "?"}, ${agente}, custo: ${r.cost_text || "não indicado"}`;
  };

  /**
   * Ajusta a caixa ao que a fila pede (modo, Frames/Elementos, formato, modelo, resolução, duração, quantidade).
   * Mudar o menu não gera nem gasta. Não confere nada: a leitura seguinte, nova, é que vai ao estúdio.
   */
  async function ajustarCaixa(expected, flow, prefixo = "") {
    const r = await naAba(flow.aba, { type: "AL_DIR_ADJUST", expected });
    const passos = (r.passos || []).join("; ");
    if (!r.ok) registrar(`${prefixo}não consegui ajustar a caixa do Flow: ${r.error || ""}`, "aviso");
    else registrar(`${prefixo}caixa do Flow ajustada (sem enviar): ${passos || "nada a mudar"}.`);
    return r;
  }

  /** A leitura bate com o que a fila pede? (só as chaves que a fila define; o custo é o estúdio que confere) */
  function caixaConfere(lido, expected) {
    if (!lido) return false;
    return ["mode", "video_mode", "aspect", "count", "model", "resolution", "duration_s"]
      .every((k) => expected[k] == null || String(lido[k] ?? "") === String(expected[k]));
  }

  /**
   * Lê a caixa; se não bate com a fila, ajusta pelo menu e lê de novo. `fresco`: abre o menu para ler (antes de enviar);
   * a leitura periódica de uma fila pronta passa `false` e reaproveita a última leitura com o gatilho igual, para o
   * menu não abrir a cada 20 s — o envio sempre lê de novo.
   */
  async function lerOuAjustar(expected, flow, prefixo = "", fresco = true) {
    let r = await naAba(flow.aba, { type: "AL_DIR_SETTINGS", fresh: fresco });
    if (r.grade_ausente) return r; // já esgotou as três novas tentativas; não reinicia o contador no ajuste
    if (expected && (!r.ok || !caixaConfere(r.settings, expected))) {
      const ajuste = await ajustarCaixa(expected, flow, prefixo);
      if (!ajuste.ok) return ajuste;
      r = await naAba(flow.aba, { type: "AL_DIR_SETTINGS", fresh: true });
    }
    return r;
  }

  /** Ajusta a caixa ao que a fila pede, se preciso, e LÊ (configurações, Agente, custo) para o estúdio conferir. */
  async function lerCaixa(pedido, flow) {
    const r = await lerOuAjustar(pedido.expected, flow, "", false);
    const corpo = r.ok
      ? {
          settings_seen: r.settings, agent_on: r.agent_on, cost_credits: r.cost_credits,
          conta_flow: r.conta_flow,
          cost_text: r.cost_text ? String(r.cost_text).slice(0, 200) : null, message: r.message || null,
        }  // prettier-ignore
      : { conta_flow: r.conta_flow, message: ("Não consegui ler a caixa do Flow: " + (r.error || "")).slice(0, 500) };
    await chamar(`/api/ponte/pacotes/filas/${encodeURIComponent(pedido.probe_run_id)}/leitura`, { json: corpo });
    situacao(r.ok ? `Caixa do Flow lida (sem enviar): ${descreverConf(r)}.` : corpo.message, r.ok ? undefined : "aviso");
    mostrarTarefa(null);
  }

  /**
   * Um item do pacote: confere a caixa (Imagem, modelo, 9:16, quantidade, Agente desligado, custo), anexa as imagens
   * de apoio na ordem conferindo cada passo, cola o texto inteiro do item, guarda a linha de base da grade, avisa o
   * estúdio (“vou enviar”) e, só com o aceite, clica UMA vez em “Iniciar geração” — clicar já gera e gasta.
   */
  /**
   * Antes de enviar de novo um item cuja tentativa anterior ficou “não aceito”: o pedido anterior apareceu na grade
   * (enviado à mão)? Olha os blocos novos desde a linha de base dela e o histórico de cada um (só leitura).
   */
  async function conferirAnterior(tarefa, flow) {
    const prev = tarefa.previous_unsent;
    const url = `/api/ponte/pacotes/tentativas/${tarefa.attempt_id}/conferencia-anterior`;
    const r = await naAba(flow.aba, { type: "AL_DIR_RESULTS", baseline: prev.baseline });
    if (!r.ok) throw new Error("não consegui ler a grade para conferir o pedido anterior: " + (r.error || ""));
    if (!r.grade_visivel) return chamar(url, { json: { pending: 1, new_tiles: 0 } });
    if (r.em_progresso) return chamar(url, { json: { pending: r.em_progresso, new_tiles: r.novos.length } });
    const results = [];
    let semConferir = Math.max(0, r.carregados.length - 8);
    for (const key of r.carregados.slice(0, 8)) {
      mostrarTarefa(tarefa, `Conferindo se o pedido anterior foi enviado à mão (${results.length + 1} de ${Math.min(8, r.carregados.length)}, só leitura)…`);
      const d = await detalhesDoBloco(flow, key);
      if (!d.ok) {
        semConferir++;
        continue;
      }
      results.push({ key, loaded: true, edit_id: d.edit_id, file_id: d.file_id, history_text: d.history_text, history_ref_count: d.history_ref_count, history_ref_ids: d.history_ref_ids });
    }
    // Bloco que não deu para conferir conta como pendente: na dúvida, não envia de novo.
    return chamar(url, { json: { results, pending: semConferir, new_tiles: r.novos.length } });
  }

  async function enviarPacote(tarefa, flow) {
    if (tarefa.previous_unsent) {
      const conferido = await conferirAnterior(tarefa, flow);
      if (conferido.decision !== "send") {
        registrar(`${tarefa.file_prefix}: ${conferido.message}`, conferido.decision === "found" ? "ok" : "aviso");
        situacao(`${tarefa.file_prefix}: ${conferido.message}`, "aviso");
        mostrarTarefa(tarefa, conferido.decision === "found" ? "Enviado à mão: procurando o resultado." : "Esperando a grade antes de enviar de novo.");
        return;
      }
      registrar(`${tarefa.file_prefix}: ${conferido.message}`);
    }
    mostrarTarefa(tarefa, "Conferindo a caixa do Flow (só leitura)…");
    situacao(`Preparando ${tarefa.file_prefix}…`);
    if (!(await eventoPacote(tarefa, "checking")).ok) return;
    // Cada item começa da caixa vazia: o que sobrou (de um erro, de um teste à mão) é apagado antes de tudo.
    const limpa = await naAba(flow.aba, { type: "AL_DIR_RESET" });
    if (!limpa.ok) {
      await eventoPacote(tarefa, "error", { message: "Antes do item: " + (limpa.error || "não consegui esvaziar a caixa") });
      return;
    }
    if (limpa.limpou) {
      registrar(`${tarefa.file_prefix}: caixa esvaziada antes do item (sobravam ${limpa.antes.texto} caractere(s) e ${limpa.antes.anexos} anexo(s)).`, "aviso");
    }
    const conf = await lerOuAjustar(tarefa.expected, flow, `${tarefa.file_prefix}: `);
    if (!conf.ok) {
      await eventoPacote(tarefa, "error", { message: "Não consegui ler a caixa do Flow: " + (conf.error || "") });
      return;
    }
    registrar(`${tarefa.file_prefix}: caixa do Flow — ${descreverConf(conf)}.`);
    const conferida = await eventoPacote(tarefa, "attaching", {
      settings_seen: conf.settings, agent_on: conf.agent_on, cost_credits: conf.cost_credits,
    });  // prettier-ignore
    if (!conferida.ok) return;

    mostrarTarefa(tarefa, "Anexando as imagens de apoio (cada passo conferido)…");
    const refs = [];
    for (const ref of tarefa.references) {
      let bytes;
      try {
        bytes = await chamar(ref.url);
      } catch (e) {
        await eventoPacote(tarefa, "error", { message: `Imagem de apoio “${ref.entity_name}”: ${e.message}` });
        return;
      }
      if ((await U.sha256Hex(bytes)) !== ref.sha256) {
        await eventoPacote(tarefa, "error", { message: `A imagem de apoio “${ref.entity_name}” chegou diferente da do pacote.` });
        return;
      }
      refs.push({
        index: ref.index, sha256: ref.sha256, name: ref.upload_name, slot: ref.slot || null,
        dataUrl: await paraDataUrl(bytes, sniffMime(bytes)),
        // Reuso (04/10/2026): as mídias deste conteúdo já no projeto do Flow, os termos digitados, a cópia autorizada
        // e a escolha à mão — a extensão confere o id do anexo e nunca sobe com mídia conhecida não localizada.
        known_media: ref.known_media || [], search_terms: ref.search_terms || [],
        copy_allowed: !!ref.copy_allowed, manual_pick: !!ref.manual_pick,
      });  // prettier-ignore
      if (ref.manual_pick) {
        mostrarTarefa(tarefa, `Inclua à mão, na caixa do Flow, a imagem “${ref.entity_name}” (o id do anexo é conferido; até 5 min).`);
      }
    }
    const preparo = await naAba(flow.aba, { type: "AL_DIR_PREPARE", text: tarefa.text, refs });
    // Cada anexo confirmado é registrado no estúdio — também os que entraram antes de uma falha, para que uma retomada
    // não suba de novo a mesma imagem.
    const registrarMidias = async (lista) => {
      for (const a of lista || []) {
        try {
          await chamar(`/api/ponte/pacotes/tentativas/${tarefa.attempt_id}/midia-flow`, {
            json: { index: a.index, sha256: a.sha256, file_id: a.file_id, title: a.titulo?.slice(0, 300) || null, how: a.como },
          });
        } catch (e) {
          registrar(`${tarefa.file_prefix}: o estúdio não registrou a mídia da imagem ${a.index + 1} — ${e.message}`, "aviso");
          if (preparo.ok) throw e;
        }
      }
    };
    if (!preparo.ok) {
      await registrarMidias(preparo.attached);
      if (preparo.nao_localizada) {
        await eventoPacote(tarefa, "not_located", { not_located: preparo.nao_localizada, message: preparo.error });
        situacao(`${tarefa.file_prefix}: ${preparo.error}. Nada foi enviado; veja as saídas na Fila do Flow.`, "aviso");
        mostrarTarefa(tarefa, "Imagem não localizada nesta busca: nada enviado. Escolha a saída na Fila do Flow.");
        return;
      }
      await eventoPacote(tarefa, "error", { message: preparo.error || "Não consegui preparar a caixa do comando." });
      return;
    }
    try {
      await registrarMidias(preparo.attached);
    } catch (e) {
      await eventoPacote(tarefa, "error", { message: `O estúdio recusou um anexo: ${e.message}` });
      return;
    }
    const comoEntrou = preparo.attached.map((a) => `${a.name}: ${a.metodo}`).join("; ");
    const t = preparo.texto || {};
    registrar(`${tarefa.file_prefix}: ${preparo.attached.length} imagem(ns) de apoio na caixa, carregada(s) (${comoEntrou}); texto por ${t.como || "colar"}, ${t.editor || "conferido na tela"}; “Iniciar geração” habilitado.`, "ok");
    const anexos = preparo.attached.map((a) => ({
      index: a.index, sha256: a.sha256, name: a.name, file_id: a.file_id, metodo: a.metodo, como: a.como,
      position: a.posicao, slot: a.slot,
    }));  // prettier-ignore
    if (!(await eventoPacote(tarefa, "ready_to_send", { attached: anexos })).ok) return;
    // R1: o que a caixa precisa ter na hora do envio — por posição, a imagem do pacote, a função e os ids aceitos (o
    // conferido e os equivalentes já conhecidos no projeto do Flow).
    const porIndice = Object.fromEntries(tarefa.references.map((r) => [r.index, r]));
    const esperados = preparo.attached.map((a) => ({
      index: a.index, posicao: a.posicao, slot: a.slot || null,
      ids: [...new Set([a.file_id, ...((porIndice[a.index]?.known_media || []).map((m) => m.file_id))])],
    }));  // prettier-ignore

    // Custo com os anexos na caixa e linha de base da grade, imediatamente antes do aviso (vídeo: leitura nova do menu).
    const custo = await naAba(flow.aba, { type: "AL_DIR_SETTINGS", fresh: true });
    let antes = await naAba(flow.aba, { type: "AL_DIR_STATE" });
    // Geração em andamento na grade (de outro pedido): espera terminar, em vez de errar, para a linha de base valer.
    const esperarAte = Date.now() + ESPERA_GRADE_MS;
    while (antes.ok && antes.blocos_em_progresso && Date.now() < esperarAte && estado.conectado) {
      mostrarTarefa(tarefa, `Esperando ${antes.blocos_em_progresso} geração(ões) em andamento na grade terminar(em)…`);
      await espera(5000);
      antes = await naAba(flow.aba, { type: "AL_DIR_STATE" });
    }
    const problema = !custo.ok
      ? "não consegui ler a caixa de novo: " + (custo.error || "")
      : !antes.ok
        ? "não consegui ler a grade: " + (antes.error || "")
        : antes.blocos_em_progresso
          ? `há ${antes.blocos_em_progresso} geração(ões) em andamento na grade (${(antes.em_progresso_detalhe || []).join("; ")}); espere terminar para a linha de base valer`
          : antes.anexos !== refs.length || !antes.anexos_carregados
            ? "os anexos da caixa mudaram"
            : !antes.enviar_disponivel
              ? "“Iniciar geração” está indisponível"
              : null;
    // R1: leitura final dos anexos efetivos (depois da espera pela grade), com ids, posições e funções.
    const final = problema ? null : await naAba(flow.aba, { type: "AL_DIR_CHECK_ATTACHED", esperados });
    const problemaAnexos = problema
      ? null
      : !final || !final.ok
        ? "não consegui ler os anexos da caixa"
        : final.divergencias.length
          ? `os anexos da caixa não conferem com o pacote (${final.divergencias.join("; ")})`
          : null;
    if (problema || problemaAnexos) {
      await eventoPacote(tarefa, "error", { message: `Antes do envio: ${problema || problemaAnexos}. Nada foi enviado; a caixa é esvaziada antes da próxima tentativa.` });
      return;
    }
    // A leitura final vai ao estúdio (não a lista do preparo): cada posição com o id que está na caixa agora.
    const anexosFinais = final.lidos.map((l) => {
      const e = esperados.find((x) => x.posicao === l.posicao);
      return { index: e ? e.index : -1, sha256: e ? porIndice[e.index]?.sha256 : null, file_id: l.file_id, position: l.posicao, slot: l.slot };
    });
    if (!estado.conectado) {
      registrar(`${tarefa.file_prefix}: parei antes do envio; nada foi enviado (a caixa ficou preenchida).`, "aviso");
      return;
    }
    // A conferência final do estúdio, imediatamente antes do clique (clicar já gera e gasta).
    // A leitura de agora (com os anexos na caixa) vai inteira: o estúdio confere modelo, duração, 720p e custo.
    const aviso = await eventoPacote(tarefa, "sending", {
      flow_project: flow.projeto, baseline: antes.blocos, cost_credits: custo.cost_credits,
      settings_seen: custo.settings, agent_on: custo.agent_on, attached: anexosFinais,
    });  // prettier-ignore
    if (!aviso.ok) {
      // Nada foi enviado: a extensão tira da caixa o que ela mesma colocou (texto e anexos/Início/Fim).
      const limpeza = await naAba(flow.aba, { type: "AL_DIR_CLEAR", text: tarefa.text, refs: refs.length });
      registrar(`${tarefa.file_prefix}: nada foi enviado. ${limpeza.ok ? limpeza.limpeza : "não consegui limpar a caixa: " + (limpeza.error || "")}`, "aviso");
      return;
    }
    mostrarTarefa(tarefa, "Enviando no Flow… (a faixa “começou a depurar este navegador” é a extensão: não cancele)");
    registrar(`${tarefa.file_prefix}: enviando com entrada confiável. O Edge mostra a faixa “AlterLife Flow começou a depurar este navegador” por alguns segundos — não clique em Cancelar.`, "aviso");
    const envio = await naAba(flow.aba, { type: "AL_DIR_SEND", text: tarefa.text, refs: refs.length, esperados });
    if (!envio.ok && envio.antes_de_enviar) {
      // R1: a extensão recusou ANTES do Enter (anexos trocados, invertidos ou ilegíveis): nada foi enviado.
      const limpeza = await naAba(flow.aba, { type: "AL_DIR_CLEAR", text: tarefa.text, refs: refs.length });
      await eventoPacote(tarefa, "not_accepted", {
        message: `Recusado pela extensão antes do Enter: ${envio.error}. ${limpeza.ok ? limpeza.limpeza : "Confira a caixa à mão."}`,
      });
      situacao(`${tarefa.file_prefix}: os anexos mudaram antes do envio; nada foi enviado.`, "erro");
      mostrarTarefa(tarefa, "Anexos divergentes antes do envio: nada enviado.");
      return;
    }
    if (!envio.ok) {
      await eventoPacote(tarefa, "error", { message: "O envio não aconteceu: " + (envio.error || "sem detalhe") + " Confira o Flow antes de pedir outra tentativa." });
      return;
    }
    if (envio.aceito) {
      await eventoPacote(tarefa, "sent", { message: `Aceito pelo Flow por ${envio.como} (${envio.sinal}, em ${envio.ms_ate_aceitar} ms).` });
      registrar(`${tarefa.file_prefix}: aceito pelo Flow por ${envio.como} (${envio.sinal}).`, "ok");
    } else if (envio.nao_aceito) {
      // Nada mudou com o Enter nem com o clique: nada foi enviado, nada gasto; a extensão já limpou o que colocou.
      await eventoPacote(tarefa, "not_accepted", { message: `${envio.motivo}. ${envio.limpeza || ""}`.trim() });
      registrar(`${tarefa.file_prefix}: ${envio.motivo}. ${envio.limpeza || ""}`, "erro");
      situacao(`${tarefa.file_prefix}: o Flow não aceitou o envio; nada foi enviado.`, "erro");
      mostrarTarefa(tarefa, "Não aceito pelo Flow (nada enviado).");
      return;
    } else if (envio.incerto) {
      // R1-F: os anexos mudaram depois do Enter e o clique de fallback NÃO foi feito. O Enter já tinha sido tentado:
      // não é “nada enviado” — a fila procura o resultado sem reenviar (e fica incerta se nada aparecer). O estúdio
      // registra a incerteza na tentativa: a procura e a retomada não a trocam por “não aceito”.
      await eventoPacote(tarefa, "enter_uncertain", { message: envio.motivo });
      registrar(`${tarefa.file_prefix}: ${envio.motivo}; vou procurar o resultado sem reenviar.`, "erro");
      situacao(`${tarefa.file_prefix}: os anexos mudaram depois do Enter; não cliquei de novo. Procurando o resultado (sem reenviar).`, "aviso");
      mostrarTarefa(tarefa, "Anexos mudaram depois do Enter: sem novo clique; procurando o resultado.");
    } else registrar(`${tarefa.file_prefix}: ${envio.motivo || "sem sinal de aceite"}; vou procurar sem reenviar.`, "aviso");
    await procurarPacote(Object.assign({}, tarefa, { baseline: antes.blocos, esperados, incerto: !!envio.incerto }), flow);
  }

  /** Abre um bloco no editor da mídia, lê (histórico, anexos, arquivo exibido) e volta para a grade. */
  async function detalhesDoBloco(flow, key, manterEditor = false, expectedRefs) {
    const d = await naAba(flow.aba, { type: "AL_DIR_DETAILS", key, expected_ref_count: expectedRefs });
    // Vídeo conferido segue para o download no mesmo editor; erro e imagem voltam à grade.
    if (!manterEditor || !d.ok) await naAba(flow.aba, { type: "AL_DIR_BACK" });
    return d;
  }

  async function relatar(tarefa, corpo) {
    return chamar(`/api/ponte/pacotes/tentativas/${tarefa.attempt_id}/resultados`, { json: { ...corpo, conta_flow: estado.conta_flow } });
  }

  /**
   * Depois do clique: só os blocos NOVOS (fora da linha de base). Conclusão = blocos novos na quantidade pedida,
   * carregados, sem progresso nem falha, e “Baixar mídia” disponível no editor; cada um conferido no histórico.
   * Falha, recusa ou alerta: o estúdio pausa a fila; nada de “Tentar novamente”. Tempo esgotado: incerto.
   */
  async function procurarPacote(tarefa, flow) {
    if (tarefa.flow_project && tarefa.flow_project !== flow.projeto) {
      situacao(`O envio ${tarefa.file_prefix} foi feito em outro projeto do Flow. Abra aquele projeto para procurar.`, "aviso");
      return;
    }
    if (!tarefa.baseline) {
      await eventoPacote(tarefa, "uncertain", { message: "Sem linha de base da grade: não dá para separar os blocos novos." });
      return;
    }
    if (!tarefa.accepted && !tarefa.incerto && !tarefa.uncertain_after_enter) {
      // Envio sem aceite registrado: se a caixa ainda tem o pedido inteiro — o texto e OS MESMOS anexos (ids, posições
      // e funções; não só a quantidade) — e a grade não mudou, o Flow não aceitou. Enter incerto (anexos mudaram
      // depois dele, no envio ou registrado no estúdio para a retomada): não conclui nada pela caixa; procura.
      const esperados = tarefa.esperados || [...tarefa.references].sort((a, b) => a.index - b.index).map((r, posicao) => ({
        index: r.index, posicao, slot: r.slot || null, ids: (r.known_media || []).map((m) => m.file_id),
      }));  // prettier-ignore
      const i = await naAba(flow.aba, {
        type: "AL_DIR_UNSENT", text: tarefa.text, refs: tarefa.references.length, baseline: tarefa.baseline, esperados,
      });  // prettier-ignore
      if (i.ok && i.intacto) {
        const motivo = "o Flow não aceitou o envio; nada foi enviado (a caixa ainda tem o texto e os anexos do pedido e a grade não mudou)";
        const r = await eventoPacote(tarefa, "not_accepted", { message: motivo });
        if (r.ok) {
          registrar(`${tarefa.file_prefix}: ${motivo}. Limpe a caixa do Flow antes de tentar de novo.`, "erro");
          mostrarTarefa(tarefa, "Não aceito pelo Flow (nada enviado).");
          return;
        }
      }
    }
    mostrarTarefa(tarefa, "Esperando o Flow gerar…");
    const esperados = (tarefa.expected && tarefa.expected.count) || 1;
    let limite = Date.now() + (tarefa.media === "video" ? ESPERA_VIDEO_MS : ESPERA_PACOTE_MS);
    let avisouGerando = false;
    let falhasDeLeitura = 0;
    let voltasAGrade = 0;
    while (estado.conectado) {
      await batimento(flow).catch(() => {});
      const final = Date.now() >= limite;
      const r = await naAba(flow.aba, { type: "AL_DIR_RESULTS", baseline: tarefa.baseline, media: tarefa.media });
      if (!r.ok) {
        if (final) return void (await eventoPacote(tarefa, "uncertain", { message: "Não consegui ler a grade: " + (r.error || "") }));
        await espera(PROCURA_MS);
        continue;
      }
      if (!r.grade_visivel && r.no_editor && voltasAGrade < MAX_VOLTAS_GRADE) {
        // A aba ficou no editor de uma mídia (leitura anterior, ou à mão): a extensão volta à grade sozinha.
        voltasAGrade++;
        const v = await naAba(flow.aba, { type: "AL_DIR_BACK" });
        registrar(`${tarefa.file_prefix}: a aba do Flow estava no editor de uma mídia; ${v.ok ? "voltei à grade" : "não consegui voltar à grade (" + (v.error || "sem detalhe") + ")"}.`, v.ok ? undefined : "aviso");
        continue;
      }
      if (!r.grade_visivel) {
        // A aba está na página da mídia ou sem grade: não dá para ver bloco novo; esse tempo não conta.
        limite += PROCURA_MS;
        situacao(`${tarefa.file_prefix}: a aba do Flow não está mostrando a grade do projeto. Volte para a grade (não para a página da imagem); a fila espera.`, "aviso");
        await espera(PROCURA_MS);
        continue;
      }
      if (r.falha) {
        const decisao = await relatar(tarefa, { results: [], done: false, failure: r.falha.slice(0, 1000) });
        registrar(`${tarefa.file_prefix}: ${decisao.message || decisao.decision}`, "erro");
        mostrarTarefa(tarefa, "O Flow recusou ou falhou: fila pausada.");
        if (U.limiteDeUso(r.falha)) await trocarConta(flow.aba);
        return;
      }
      if (r.novos.length && !avisouGerando) {
        avisouGerando = true;
        await eventoPacote(tarefa, "generating", { message: `${r.novos.length} bloco(s) novo(s) na grade.` });
      }
      const pronto = tarefa.media === "video" ? r.carregados.length >= esperados
        : r.novos.length >= esperados && !r.em_progresso && r.carregados.length === r.novos.length;
      let decisao;
      const detalhes = {};
      if (pronto) {
        const resultados = [];
        let todos = true;
        for (const key of r.carregados.slice(0, 8)) {
          mostrarTarefa(tarefa, `Conferindo o histórico no editor (${resultados.length + 1} de ${r.carregados.length}, só leitura)…`);
          // Com vários candidatos, precisa voltar à grade antes de abrir o seguinte.
          const d = await detalhesDoBloco(flow, key, tarefa.media === "video" && r.carregados.length === 1, tarefa.references?.length);
          if (!d.ok) {
            // Não fica entrando e saindo para sempre: 3 leituras falhas seguidas → incerto, com o motivo (nada é reenviado).
            falhasDeLeitura++;
            registrar(`${tarefa.file_prefix}: não consegui ler o resultado no editor do Flow (${falhasDeLeitura} de ${MAX_FALHAS_LEITURA}): ${d.error || "sem detalhe"}.`, "aviso");
            if (falhasDeLeitura >= MAX_FALHAS_LEITURA) {
              await eventoPacote(tarefa, "uncertain", { message: `Não consegui ler o resultado no editor do Flow (${MAX_FALHAS_LEITURA} vezes seguidas): ${d.error || "sem detalhe"}.` });
              mostrarTarefa(tarefa, "Parei de procurar: veja o motivo no estúdio (nada foi reenviado).");
              return;
            }
          } else falhasDeLeitura = 0;
          // Vídeo: o download espera o botão habilitar no editor, sem reabrir a mídia a cada rodada.
          if (!d.ok || (tarefa.media !== "video" && !d.baixar_disponivel)) {
            todos = false;
            break;
          }
          detalhes[key] = d;
          // O estúdio aceita até 300 caracteres no título do bloco (só serve para buscar depois): corta antes de enviar.
          const titulo = (r.novos || []).find((n) => n.key === key)?.titulo?.slice(0, 300) || null;
          resultados.push({
            key, loaded: true, edit_id: d.edit_id, file_id: d.file_id, history_text: d.history_text,
            history_ref_count: d.history_ref_count, history_ref_ids: d.history_ref_ids, title: titulo,
          });  // prettier-ignore
        }
        if (todos) decisao = await relatar(tarefa, { results: resultados, done: true });
      }
      if (!decisao) {
        decisao = await relatar(tarefa, { results: r.novos.slice(0, 8).map((n) => ({ key: n.key, loaded: n.carregado })), done: false, final });
      }
      if (decisao.decision === "download") return await baixarPacote(tarefa, flow, decisao, detalhes);
      if (decisao.decision === "uncertain" || decisao.decision === "failed") {
        await naAba(flow.aba, { type: "AL_DIR_BACK" });
        registrar(`${tarefa.file_prefix}: ${decisao.message || decisao.decision} Nada foi reenviado.`, "erro");
        mostrarTarefa(tarefa, "Veja o item no estúdio.");
        return;
      }
      situacao(`${tarefa.file_prefix}: esperando o Flow (${r.novos.length} bloco(s) novo(s), ${r.em_progresso} em andamento).`);
      await espera(PROCURA_MS);
    }
    registrar(`${tarefa.file_prefix}: desconectada no meio da espera. Ao reconectar, só procura (não reenvia).`, "aviso");
  }

  /**
   * Vídeo: arma a captura do download, escolhe “720p Tamanho original” no editor do vídeo, espera o navegador terminar
   * de baixar e volta para a grade. Devolve o caminho do arquivo no disco (o estúdio, local, lê dali).
   */
  async function baixarVideoPeloMenu(flow, key) {
    await chrome.runtime.sendMessage({ type: "AL_DOWNLOAD_ARM", ms: 5 * 60000 });
    const clique = await naAba(flow.aba, { type: "AL_DIR_DOWNLOAD_VIDEO", key });
    const r = clique.ok ? await chrome.runtime.sendMessage({ type: "AL_DOWNLOAD_WAIT" }) : clique;
    await naAba(flow.aba, { type: "AL_DIR_BACK" });
    return r || { ok: false, error: "sem resposta da captura do download" };
  }

  /** Baixa cada resultado conferido pelo endereço assinado exibido no editor e entrega ao estúdio com o id do arquivo. */
  async function baixarPacote(tarefa, flow, decisao, detalhes) {
    registrar(`${tarefa.file_prefix}: ${decisao.message || "resultados conferidos."}`, "ok");
    mostrarTarefa(tarefa, `Trazendo ${decisao.keys.length} resultado(s)…`);
    for (const key of decisao.keys) {
      let d = detalhes[key] || (await detalhesDoBloco(flow, key));
      if (d.ok && d.midia === "video" && !d.url) {
        // Vídeo: sem arquivo exibido no editor; vem pelo menu “Baixar mídia → 720p Tamanho original”.
        mostrarTarefa(tarefa, "Baixando o vídeo (720p, tamanho original)…");
        const baixado = await baixarVideoPeloMenu(flow, key);
        if (!baixado.ok) {
          registrar(`${tarefa.file_prefix}: não consegui baixar o vídeo (${baixado.error || "sem resposta"}).`, "erro");
          await eventoPacote(tarefa, "uncertain", { message: `Não consegui baixar o vídeo em 720p: ${baixado.error || "sem resposta"}. O vídeo existente foi preservado; nada foi reenviado.` });
          mostrarTarefa(tarefa, "O download não terminou: veja o motivo no estúdio.");
          return;
        }
        try {
          const entregue = await chamar(`/api/ponte/pacotes/tentativas/${tarefa.attempt_id}/arquivo-baixado`, {
            json: { path: baixado.arquivo, option: key, file_id: d.file_id || null },
          });
          registrar(`${entregue.file_name} chegou ao estúdio (vídeo ${entregue.width}×${entregue.height}, SHA-256 ${entregue.sha256.slice(0, 12)}…).`, "ok");
        } catch (e) {
          registrar(`${tarefa.file_prefix}: o estúdio recusou o vídeo baixado (${e.message}).`, "erro");
          return;
        }
        continue;
      }
      let midia = d.ok ? await chrome.runtime.sendMessage({ type: "AL_FETCH_SIGNED", url: d.url }) : null;
      if (!midia || !midia.ok) {
        // O endereço assinado pode ter vencido: lê de novo no editor, uma vez.
        d = await detalhesDoBloco(flow, key);
        midia = d.ok ? await chrome.runtime.sendMessage({ type: "AL_FETCH_SIGNED", url: d.url }) : null;
      }
      if (!midia || !midia.ok) {
        registrar(`${tarefa.file_prefix}: não consegui baixar um resultado (${(midia && midia.error) || d.error || "sem resposta"}).`, "erro");
        continue;
      }
      const blob = await (await fetch(midia.dataUrl)).blob();
      try {
        const entregue = await chamar(`/api/ponte/pacotes/tentativas/${tarefa.attempt_id}/arquivos`, {
          corpo: blob,
          cabecalhos: {
            "content-type": "application/octet-stream", "x-opcao": encodeURIComponent(key),
            "x-arquivo-id": encodeURIComponent(d.file_id || ""),
          },
        });  // prettier-ignore
        registrar(`${entregue.file_name} chegou ao estúdio (${midia.type}, ${entregue.width}×${entregue.height}, SHA-256 ${entregue.sha256.slice(0, 12)}…).`, "ok");
      } catch (e) {
        registrar(`${tarefa.file_prefix}: o estúdio recusou o arquivo (${e.message}).`, "erro");
        return;
      }
    }
    const fim = await chamar(`/api/ponte/pacotes/tentativas/${tarefa.attempt_id}/concluir`, { json: {} });
    registrar(`${tarefa.file_prefix}: ${fim.state === "done" ? "concluído; revise na tela da cena." : fim.message || fim.state}`, fim.state === "done" ? "ok" : "erro");
    mostrarTarefa(tarefa, fim.state === "done" ? "Concluído (a revisar no estúdio)." : "Veja o item no estúdio.");
  }

  // ── inicialização e eventos ─────────────────────────────────────────────────────────────────────────────

  $("versao").textContent = "v" + VERSAO;
  $("recarregar-extensao")?.addEventListener("click", () => verificarAtualizacao(true));
  $("conectar-estudio")?.addEventListener("click", () => pedirVinculo());
  $("inspecionar")?.addEventListener("click", () => inspecionar());
  $("ler-configuracoes")?.addEventListener("click", () => lerConfiguracoesFlow());
  $("cancelar-pedido")?.addEventListener("click", () => encerrarPedido("Pedido de vínculo cancelado.", "aviso"));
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

  /** Liga a escuta da fila (nada é enviado sem “Iniciar” no estúdio). */
  function ligarEscuta() {
    if (!$("conectar") || estado.conectado) return;
    $("conectar").checked = true;
    estado.conectado = true;
    atualizarFilaBadge(true);
    situacao("Escutando a fila…");
    agendar(0);
  }

  /** Escuta ligada por padrão; só fica desligada se a pessoa desligou (guardado). */
  async function ligarEscutaSePreferida() {
    const { escuta } = await chrome.storage.local.get(["escuta"]);
    if (escuta !== false && estado.token) ligarEscuta();
    void verificarAtualizacao();
  }

  $("conectar")?.addEventListener("change", (e) => {
    chrome.storage.local.set({ escuta: e.target.checked });
    if (e.target.checked) ligarEscuta();
    else desconectar();
  });

  $("limpar-log")?.addEventListener("click", () => {
    $("registro").innerHTML = "";
  });

  $("revezar")?.addEventListener("change", (e) => {
    contas.revezar = e.target.checked;
    salvarContas();
  });

  $("contas-ordem")?.addEventListener("change", (e) => {
    const ordem = U.lerOrdemDeContas(e.target.value);
    if (ordem.length) contas.ordem = ordem;
    e.target.value = contas.ordem.join(",");
    salvarContas();
  });

  // Gemini Imagens (X01): mesma ordem de contas e chave “revezar” do Flow; esgotadas à parte.
  const gemini = self.ALGemini.criarGemini({
    chamar, registrar, contas, versao: VERSAO, espera, storage: chrome.storage.local, tabs: chrome.tabs, runtime: chrome.runtime,
  });
  $("inspecionar-gemini")?.addEventListener("click", async () => {
    const el = $("gemini-situacao");
    if (!estado.token) return void (el.textContent = "Conecte a extensão ao estúdio antes de inspecionar.");
    if (trabalhoLocalAtivo() || atualizacao.recarregando) return void (el.textContent = "A extensão está trabalhando agora; inspecione quando terminar.");
    $("inspecionar-gemini").disabled = true;
    try {
      const salvo = await gemini.inspecionar();
      el.textContent = `Inspeção do Gemini salva no Estúdio: ${salvo.report_file}. Nada foi clicado nem enviado.`;
      registrar(el.textContent, "ok");
    } catch (e) {
      el.textContent = "Inspeção do Gemini: " + e.message;
      registrar(el.textContent, "erro");
    } finally {
      $("inspecionar-gemini").disabled = false;
    }
  });

  carregarContas();
  gemini.carregar();
  restaurarAtualizacao().then(carregarVinculo).catch((e) => {
    atualizacao.bloqueada = true;
    avisoAtualizacao("Não consegui ler o aviso de atualização: " + e.message, "erro");
    carregarVinculo();
  });
})();
