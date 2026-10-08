/**
 * Funções puras do painel (testáveis fora do navegador com `node --test`).
 * Nada aqui guarda cookie, senha ou dado do Google.
 */
(function (root) {
  const PORTA_PADRAO = 8742;

  /** Só aceita o estúdio no próprio computador: http://127.0.0.1:<porta> ou http://localhost:<porta>, sem caminho. */
  function validarEstudio(texto) {
    let url;
    try {
      url = new URL(String(texto || "").trim());
    } catch (e) {
      return { ok: false, erro: "Endereço inválido. Use http://127.0.0.1:" + PORTA_PADRAO };
    }
    if (url.protocol !== "http:") return { ok: false, erro: "Use http:// (o estúdio roda só no seu computador)." };
    if (url.hostname !== "127.0.0.1" && url.hostname !== "localhost") {
      return { ok: false, erro: "O estúdio precisa estar neste computador (127.0.0.1 ou localhost)." };
    }
    if (url.username || url.password || (url.pathname !== "/" && url.pathname !== "") || url.search || url.hash) {
      return { ok: false, erro: "Informe só o endereço e a porta, sem caminho." };
    }
    return { ok: true, url: url.origin };
  }

  /** Mesma regra do estúdio (prompt_key): espaços normalizados. Usada só para filtrar o que mostrar e esperar. */
  function normalizarTexto(texto) {
    return String(texto || "").split(/\s+/).filter(Boolean).join(" ");
  }

  // O Flow mudou de endereço (flow.google.com/project/<id>); o antigo (labs.google/fx/…/tools/flow/project/<id>)
  // continua aceito. A tela nova ainda não foi inspecionada: seletores e API ficam para a conferência no Windows.
  const ENDERECOS_FLOW = ["https://flow.google.com/*", "https://labs.google/fx/*"];
  const PROJETO_FLOW = [
    /^https:\/\/flow\.google\.com\/(?:u\/\d+\/)?(?:[a-z-]+\/)?project\/([0-9a-f-]{36})(?:[/?#]|$)/i,
    /^https:\/\/labs\.google\/fx\/(?:[a-z-]+\/)?tools\/flow\/project\/([0-9a-f-]{36})(?:[/?#]|$)/i,
  ];

  /** Id do projeto do Flow numa URL de aba, ou null. */
  function projetoDoFlow(url) {
    for (const re of PROJETO_FLOW) {
      const m = re.exec(String(url || ""));
      if (m) return m[1];
    }
    return null;
  }

  // ── contas do Flow (08/10/2026) ──────────────────────────────────────────────────────────────────────────
  // O Flow escolhe a conta Google pelo endereço: flow.google.com/u/N/… (sem /u/ = conta 0). Trocar de conta é só
  // trocar o N — nada de tela de login, senha ou cookie.
  const VALIDADE_LIMITE_MS = 20 * 3600 * 1000;

  /** Número da conta Google no endereço do Flow (0 sem /u/), ou null fora do Flow. */
  function contaDoFlow(url) {
    const m = /^https:\/\/flow\.google\.com\/(?:u\/(\d+)\/)?/i.exec(String(url || ""));
    if (!m) return null;
    return m[1] === undefined ? 0 : Number(m[1]);
  }

  /** A falha mostrada pelo Flow é o limite de uso da conta (nada cobrado). */
  function limiteDeUso(texto) {
    return /limite de uso|chegou ao limite|usage limit|reached your (?:daily )?limit/i.test(String(texto || ""));
  }

  /** Próxima conta da ordem depois da atual, pulando as que chegaram ao limite há menos de 20 h; null se nenhuma. */
  function proximaConta(ordem, atual, esgotadas, agora) {
    const lista = ordem || [];
    if (!lista.length) return null;
    const inicio = lista.indexOf(atual);
    for (let i = 1; i <= lista.length; i++) {
      const conta = lista[(inicio + i) % lista.length];
      if (conta === atual) continue;
      const quando = (esgotadas || {})[String(conta)];
      if (quando && agora - quando < VALIDADE_LIMITE_MS) continue;
      return conta;
    }
    return null;
  }

  /** Endereço da conta: o projeto já conhecido dela, ou a página inicial (para abrir/criar um projeto). */
  function enderecoDaConta(conta, projeto) {
    return projeto ? `https://flow.google.com/u/${conta}/project/${projeto}` : `https://flow.google.com/u/${conta}/`;
  }

  /** “0, 1,2 ; 3” → [0, 1, 2, 3]; só números de 0 a 19, sem repetir, na ordem digitada. */
  function lerOrdemDeContas(texto) {
    const vistas = [];
    for (const parte of String(texto || "").split(/[^0-9-]+/)) {
      if (!/^\d+$/.test(parte)) continue;
      const n = Number(parte);
      if (n <= 19 && !vistas.includes(n)) vistas.push(n);
    }
    return vistas;
  }

  /** Mídias de imagem novas (fora da linha de base) com o mesmo texto enviado. */
  function novasDoPedido(midias, linhaDeBase, texto) {
    const base = new Set(linhaDeBase || []);
    const alvo = normalizarTexto(texto);
    return (midias || []).filter(
      (m) => m && m.kind === "image" && !base.has(m.name) && normalizarTexto(m.prompt) === alvo
    );
  }

  /** O conjunto de nomes ficou igual em duas leituras seguidas (o Flow terminou de colocar as imagens). */
  function estavel(anterior, atual) {
    if (!anterior || !atual.length || anterior.length !== atual.length) return false;
    const a = new Set(anterior);
    return atual.every((n) => a.has(n));
  }

  function extensaoDe(mime) {
    return { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp" }[mime] || "img";
  }

  async function sha256Hex(buffer) {
    const digest = await crypto.subtle.digest("SHA-256", buffer);
    return Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
  }

  const api = { PORTA_PADRAO, ENDERECOS_FLOW, projetoDoFlow, validarEstudio, normalizarTexto, novasDoPedido, estavel, extensaoDe, sha256Hex,
    contaDoFlow, limiteDeUso, proximaConta, enderecoDaConta, lerOrdemDeContas, VALIDADE_LIMITE_MS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ALUtil = api;
})(typeof self !== "undefined" ? self : this);
