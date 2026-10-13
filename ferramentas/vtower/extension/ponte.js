(() => {
    "use strict";

    const MARCA = "vtower:captura";

    function extrairBearerLocalStorage() {
        try {
            for (let i = 0; i < localStorage.length; i++) {
                const chave = localStorage.key(i) || "";
                if (chave.toLowerCase().includes("id_token") || chave.toLowerCase().includes("refresh")) continue;
                const v = localStorage.getItem(chave) || "";
                if (!v || v.length < 20) continue;

                if (chave.toLowerCase().includes("oidc") || chave.toLowerCase().includes("auth") || chave.toLowerCase().includes("token") || chave.toLowerCase().includes("user")) {
                    try {
                        const obj = JSON.parse(v);
                        const t = obj.access_token || obj.accessToken;
                        if (t && typeof t === "string" && t.length > 20) {
                            return t.startsWith("Bearer ") ? t : "Bearer " + t;
                        }
                    } catch (_) {}
                }
            }

            for (let i = 0; i < localStorage.length; i++) {
                const chave = (localStorage.key(i) || "").toLowerCase();
                if (chave.includes("id_token") || chave.includes("refresh")) continue;
                if (chave === "access_token" || chave === "token" || chave === "accesstoken") {
                    const v = localStorage.getItem(localStorage.key(i)) || "";
                    if (v && v.length > 30) {
                        return v.startsWith("Bearer ") ? v : "Bearer " + v;
                    }
                }
            }
        } catch (_) {}
        return null;
    }

    window.addEventListener("message", (evento) => {
        if (evento.source !== window) return;
        const msg = evento.data;
        if (!msg || msg.marca !== MARCA) return;

        const auth = msg.auth || extrairBearerLocalStorage();

        chrome.runtime.sendMessage({
            tipo: "captura",
            url: msg.url,
            dados: msg.dados,
            auth: auth || null,
            titulo: document.title,
            pagina: window.location.href
        }).catch(() => {
            // O service worker hiberna; a proxima captura o acorda.
        });
    });

    function coletarInfoDom() {
        const url = window.location.href;
        const tituloDoc = document.title;

        const iframes = Array.from(document.querySelectorAll("iframe")).map(f => ({
            src: f.src || f.dataset.src || "",
            id: f.id,
            classe: f.className
        })).filter(f => f.src);

        const videos = Array.from(document.querySelectorAll("video, video source")).map(v => v.src || v.currentSrc).filter(Boolean);

        // Player embed de destaque (ScaleUp, SmartPlayer, Panda, Vimeo, YouTube)
        let playerEmbed = null;
        for (const f of iframes) {
            if (f.src.includes("scaleup.com.br") || f.src.includes("smartplayer") || f.src.includes("pandavideo") || f.src.includes("vimeo") || f.src.includes("youtube")) {
                playerEmbed = f.src;
                break;
            }
        }

        const ehCademi = url.includes("cademi") || url.includes("enzoneto") || url.includes("/area/") || !!document.querySelector("meta[content*='cademi'], link[href*='cademi']");
        const modulos = [];
        let nomeCurso = "";

        if (ehCademi) {
            // Tenta obter o nome do curso pelo breadcrumb ou cabecalho
            const breadcrumbs = Array.from(document.querySelectorAll(".breadcrumb-item, .breadcrumb li, ol.breadcrumb a, .area-titulo, .curso-titulo"));
            if (breadcrumbs.length > 1) {
                nomeCurso = breadcrumbs[breadcrumbs.length - 2].innerText.trim();
            }
            if (!nomeCurso) {
                const h1 = document.querySelector("h1, .titulo-curso, .header-title");
                if (h1) nomeCurso = h1.innerText.trim();
            }

            // 1. Caso A: Na Vitrine (/area/vitrine)
            if (url.includes("/area/vitrine")) {
                const cardsVitrine = Array.from(document.querySelectorAll(".card, .vitrine-item, .produto-item, [class*='card-'], [class*='vitrine-']"));
                const aulasVitrine = [];
                for (const card of cardsVitrine) {
                    const link = card.querySelector("a[href*='/area/conteudo/'], a[href*='/area/vitrine/'], a[href*='/modulo/'], a[href*='/aula/']");
                    const tituloCard = card.querySelector("h1, h2, h3, h4, h5, h6, .card-title, .titulo, [class*='title']")?.innerText.trim()
                        || card.querySelector("img")?.alt?.trim()
                        || card.innerText.trim().split("\n")[0]
                        || "";
                    if (link && tituloCard) {
                        aulasVitrine.push({
                            titulo: tituloCard,
                            url: link.href
                        });
                    }
                }
                if (aulasVitrine.length > 0) {
                    modulos.push({
                        nome: "Vitrine de Cursos",
                        aulas: aulasVitrine
                    });
                }
            }

            // 2. Caso B: Dentro de Conteudo / Aula (/area/conteudo)
            if (!modulos.length) {
                // Procura itens de accordion / modulos na barra lateral ou menu
                const containersModulo = Array.from(document.querySelectorAll(
                    ".accordion-item, .modulo-item, .secao-modulo, [class*='accordion'], [class*='modulo'], .list-group"
                ));

                for (const modEl of containersModulo) {
                    const headerMod = modEl.querySelector(
                        ".accordion-header, .accordion-button, .card-header, h2, h3, h4, h5, h6, .modulo-titulo, [data-bs-toggle='collapse'], [data-toggle='collapse']"
                    );
                    const linksAulas = Array.from(modEl.querySelectorAll("a[href*='/area/conteudo/aula/'], a[href*='/aula/']")).map((a, idx) => ({
                        titulo: a.innerText.trim() || a.getAttribute("aria-label") || a.title || `Aula ${idx + 1}`,
                        url: a.href
                    })).filter(a => a.url);

                    if (headerMod && linksAulas.length > 0) {
                        const nomeMod = headerMod.innerText.trim().split("\n")[0];
                        modulos.push({
                            nome: nomeMod || `Módulo ${modulos.length + 1}`,
                            aulas: linksAulas
                        });
                    }
                }
            }
        }

        // 3. Fallback Universal: Se nenhuma estrutura em modulos foi preenchida
        if (!modulos.length) {
            const todosLinksAulas = Array.from(document.querySelectorAll("a[href]")).map(a => {
                const h = a.href;
                const texto = a.innerText.trim() || a.getAttribute("aria-label") || a.title || a.querySelector("img")?.alt || "";
                return { href: h, texto };
            }).filter(x => x.href.includes("/area/conteudo/aula/") || x.href.includes("/aula/") || x.href.includes("/content/"));

            if (todosLinksAulas.length > 0) {
                const vistos = new Set();
                const unicos = [];
                for (const l of todosLinksAulas) {
                    if (!vistos.has(l.href)) {
                        vistos.add(l.href);
                        unicos.push({
                            titulo: l.texto || `Aula ${unicos.length + 1}`,
                            url: l.href
                        });
                    }
                }
                if (unicos.length > 0) {
                    modulos.push({
                        nome: "Aulas do Curso",
                        aulas: unicos
                    });
                }
            }
        }

        const tituloFinal = nomeCurso || tituloDoc.replace(/\s*[|–-]\s*(Cademi|Hotmart|Área do Aluno|Login).*$/i, "").trim() || "Curso";

        return {
            url,
            titulo: tituloFinal,
            eh_cademi: ehCademi,
            player_embed: playerEmbed,
            iframes,
            videos,
            total_modulos: modulos.length,
            total_aulas: modulos.reduce((acc, m) => acc + m.aulas.length, 0),
            arvore: modulos.length ? { modulos } : null
        };
    }

    chrome.runtime.onMessage.addListener((msg, remetente, responder) => {
        if (msg?.tipo === "inspecionar_dom") {
            try {
                const info = coletarInfoDom();
                responder(info);
            } catch (err) {
                responder({ erro: err.message, stack: err.stack });
            }
            return true;
        }
    });
})();

