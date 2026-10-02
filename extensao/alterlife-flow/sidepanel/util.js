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
    /^https:\/\/flow\.google\.com\/(?:[a-z-]+\/)?project\/([0-9a-f-]{36})(?:[/?#]|$)/i,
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

  const api = { PORTA_PADRAO, ENDERECOS_FLOW, projetoDoFlow, validarEstudio, normalizarTexto, novasDoPedido, estavel, extensaoDe, sha256Hex };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ALUtil = api;
})(typeof self !== "undefined" ? self : this);
