(() => {
    "use strict";

    const MARCA = "vtower:captura";
    const TAMANHO_MAXIMO = 4 * 1024 * 1024;
    let ultimoAuth = null;

    function extrairBearerLocalStorage() {
        try {
            // 1. Procurar em objetos JSON (ex: OIDC user) especificamente por access_token
            for (let i = 0; i < localStorage.length; i++) {
                const k = (localStorage.key(i) || "").toLowerCase();
                if (k.includes("id_token") || k.includes("refresh")) continue;
                const v = localStorage.getItem(localStorage.key(i)) || "";
                if (!v || v.length < 20) continue;

                if (k.includes("oidc") || k.includes("auth") || k.includes("token") || k.includes("user")) {
                    try {
                        const obj = JSON.parse(v);
                        const t = obj.access_token || obj.accessToken;
                        if (t && typeof t === "string" && t.length > 20) {
                            return t.startsWith("Bearer ") ? t : "Bearer " + t;
                        }
                    } catch (_) {}
                }
            }

            // 2. Chaves com nome direto de access_token
            for (let i = 0; i < localStorage.length; i++) {
                const k = (localStorage.key(i) || "").toLowerCase();
                if (k.includes("id_token") || k.includes("refresh")) continue;
                if (k === "access_token" || k === "token" || k === "accesstoken") {
                    const v = localStorage.getItem(localStorage.key(i)) || "";
                    if (v && v.length > 30) {
                        return v.startsWith("Bearer ") ? v : "Bearer " + v;
                    }
                }
            }
        } catch (_) {}
        return null;
    }

    function extrairAuthDeHeaders(headers) {
        if (!headers) return null;
        try {
            if (headers instanceof Headers) {
                return headers.get("authorization") || headers.get("Authorization");
            }
            if (Array.isArray(headers)) {
                for (const par of headers) {
                    if (Array.isArray(par) && par[0] && String(par[0]).toLowerCase() === "authorization") {
                        return par[1];
                    }
                }
            }
            if (typeof headers === "object") {
                for (const [k, v] of Object.entries(headers)) {
                    if (k.toLowerCase() === "authorization" && typeof v === "string") {
                        return v;
                    }
                }
            }
        } catch (_) {}
        return null;
    }

    function extrairAuthDeFetch(args) {
        try {
            const init = args[1];
            if (init && init.headers) {
                const a = extrairAuthDeHeaders(init.headers);
                if (a) return a;
            }
            const req = args[0];
            if (req instanceof Request && req.headers) {
                const a = extrairAuthDeHeaders(req.headers);
                if (a) return a;
            }
        } catch (_) {}
        return null;
    }

    function entregar(url, texto) {
        try {
            if (!texto || texto.length > TAMANHO_MAXIMO) return;
            const dados = JSON.parse(texto);
            if (dados === null || typeof dados !== "object") return;
            const auth = ultimoAuth || extrairBearerLocalStorage();
            window.postMessage({ marca: MARCA, url, dados, auth }, window.location.origin);
        } catch {
            // Nao era JSON, ou a pagina fechou. Seguir em frente e o certo:
            // esta funcao nunca pode quebrar o site do usuario.
        }
    }

    const fetchOriginal = window.fetch;
    window.fetch = async function (...args) {
        try {
            const a = extrairAuthDeFetch(args);
            if (a && typeof a === "string" && a.toLowerCase().startsWith("bearer ")) {
                ultimoAuth = a;
            }
        } catch (_) {}

        const resposta = await fetchOriginal.apply(this, args);
        try {
            const tipo = resposta.headers.get("content-type") || "";
            if (tipo.includes("json")) {
                resposta.clone().text().then((t) => entregar(resposta.url, t));
            }
        } catch { /* ignorado de proposito */ }
        return resposta;
    };

    const setHeaderOriginal = XMLHttpRequest.prototype.setRequestHeader;
    XMLHttpRequest.prototype.setRequestHeader = function (header, value) {
        try {
            if (header && header.toLowerCase() === "authorization" && typeof value === "string") {
                ultimoAuth = value;
            }
        } catch (_) {}
        return setHeaderOriginal.apply(this, arguments);
    };

    const abrirOriginal = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function (metodo, url, ...resto) {
        this.addEventListener("load", () => {
            try {
                const tipo = this.getResponseHeader("content-type") || "";
                if (tipo.includes("json") && typeof this.responseText === "string") {
                    entregar(String(url), this.responseText);
                }
            } catch { /* ignorado de proposito */ }
        });
        return abrirOriginal.call(this, metodo, url, ...resto);
    };
})();
