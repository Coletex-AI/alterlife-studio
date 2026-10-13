const curso = document.getElementById("curso");
const botao = document.getElementById("enviar");
const baixar = document.getElementById("baixar");
const categoria = document.getElementById("categoria");
const resposta = document.getElementById("resposta");
const rodape = document.getElementById("rodape");

function avisar(tom, texto) {
    resposta.replaceChildren();
    const el = document.createElement("div");
    el.className = "aviso";
    el.dataset.tom = tom;
    el.textContent = texto;
    resposta.append(el);
}

async function abaAtual() {
    const [aba] = await chrome.tabs.query({ active: true, currentWindow: true });
    return aba;
}

const youtube = document.getElementById("youtube");

/** Canal, playlist ou video do YouTube na aba ativa. */
function ehYoutube(url) {
    try {
        const host = new URL(url).hostname.replace(/^www\./, "");
        return host === "youtube.com" || host === "m.youtube.com" || host === "youtu.be";
    } catch {
        return false;
    }
}

let domColetado = null;

async function obterDomComInjecao(tabId) {
    try {
        return await chrome.tabs.sendMessage(tabId, { tipo: "inspecionar_dom" });
    } catch (_) {
        // Se o content script nao estava na pagina (ex: aberta antes da extensao carregar), injeta agora
        try {
            await chrome.scripting.executeScript({
                target: { tabId },
                files: ["ponte.js"]
            });
            await new Promise(r => setTimeout(r, 100));
            return await chrome.tabs.sendMessage(tabId, { tipo: "inspecionar_dom" });
        } catch (e) {
            console.warn("Falha ao injetar script:", e);
            return null;
        }
    }
}

(async () => {
    const aba = await abaAtual();

    if (!aba?.url || aba.url.startsWith("chrome://") || aba.url.startsWith("edge://")) {
        curso.textContent = "Abra a página de um curso no navegador.";
        return;
    }

    // O YouTube nao se raspa: a pagina so tem os videos que voce rolou, e a
    // marcacao muda sem aviso. Quem lista e o vTower, pelo yt-dlp. Aqui so
    // entregamos o link.
    if (ehYoutube(aba.url)) {
        curso.textContent = aba.title || "Página do YouTube";
        rodape.textContent = "Sincroniza sua conta e abre no vTower para download.";
        youtube.textContent = "Enviar para o vTower (com login)";
        botao.hidden = true;
        categoria.hidden = true;
        document.querySelector('label[for="categoria"]').hidden = true;
        youtube.hidden = false;
        return;
    }

    let estado = await chrome.runtime.sendMessage({ tipo: "estado", abaId: aba.id });
    curso.textContent = estado.titulo || aba.title || "Curso sem título";

    // Se nao pegou capturas AJAX ou for Cademi, inspeciona o DOM
    domColetado = await obterDomComInjecao(aba.id);
    if (domColetado?.arvore) {
        await chrome.runtime.sendMessage({
            tipo: "captura",
            abaId: aba.id,
            url: aba.url,
            dados: domColetado.arvore,
            titulo: domColetado.titulo || aba.title,
            pagina: aba.url
        });
        estado = await chrome.runtime.sendMessage({ tipo: "estado", abaId: aba.id });
        curso.textContent = domColetado.titulo || curso.textContent;
    }

    const { categoria: salva } = await chrome.storage.local.get("categoria");
    if (aba.url.includes("enzoneto") || aba.url.includes("culinaria")) {
        categoria.value = "Culinária";
    } else if (salva) {
        categoria.value = salva;
    }

    if (estado.capturas > 0 || domColetado?.arvore) {
        const totalAulas = domColetado?.total_aulas || estado.capturas;
        const totalMods = domColetado?.total_modulos || 1;
        rodape.textContent = `${totalMods} módulo(s), ${totalAulas} aula(s) pronta(s) para envio`;
        botao.disabled = false;
        baixar.hidden = false;
        baixar.textContent = "Baixar captura (JSON)";

        if (aba.url.includes("/area/vitrine")) {
            avisar("info", "Você está na Vitrine. Para baixar um curso específico com todos os módulos, abra uma aula dele e clique em Enviar.");
        }
    } else {
        rodape.textContent = "0 capturas disponíveis";
        avisar(
            "erro",
            "Nenhuma aula detectada. Se estiver na Vitrine, entre em um curso (ex: Boas-vindas) e abra a extensão."
        );
        baixar.hidden = false;
        baixar.textContent = "Baixar diagnóstico da página";
    }
})();

botao.addEventListener("click", async () => {
    const aba = await abaAtual();
    botao.disabled = true;
    botao.textContent = "Enviando...";
    await chrome.storage.local.set({ categoria: categoria.value });

    const r = await chrome.runtime.sendMessage({
        tipo: "enviar",
        abaId: aba.id,
        categoria: categoria.value
    });

    botao.textContent = "Enviar curso";
    if (!r.ok) {
        avisar("erro", r.erro);
        botao.disabled = false;
        return;
    }

    const d = r.dados;
    avisar("ok", `${d.nome}: ${d.modulos} módulo(s), ${d.criados} aula(s) nova(s).`);
    rodape.textContent = "Abra o vTower para baixar.";
});

baixar.addEventListener("click", async () => {
    const aba = await abaAtual();
    let conteudo = null;

    const bruto = await chrome.runtime.sendMessage({ tipo: "bruto", abaId: aba.id });
    if (bruto?.itens?.length) {
        conteudo = bruto;
    } else {
        try {
            conteudo = await chrome.tabs.sendMessage(aba.id, { tipo: "inspecionar_dom" });
        } catch (e) {
            conteudo = { erro: e.message, url: aba.url, titulo: aba.title };
        }
    }

    const blob = new Blob([JSON.stringify(conteudo, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "vtower-diagnostico.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    baixar.textContent = "Arquivo salvo!";
});

youtube.addEventListener("click", async () => {
    const aba = await abaAtual();
    youtube.disabled = true;
    youtube.textContent = "Sincronizando login...";

    const { servidor, token } = await chrome.storage.local.get(["servidor", "token"]);
    const base = (servidor || "http://127.0.0.1:8765").replace(/\/+$/, "");

    if (!token) {
        avisar("erro", "Falta o token. Abra as opções da extensão e configure o token de Ajustes.");
        youtube.disabled = false;
        youtube.textContent = "Enviar para o vTower (com login)";
        return;
    }

    try {
        const todos = await chrome.cookies.getAll({});
        const todosCookies = todos.filter(c =>
            c.domain && (c.domain.includes("youtube.com") || c.domain.includes("google.com"))
        );

        if (todosCookies.length > 0) {
            const resp = await fetch(`${base}/api/cookies/sync`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${token}`
                },
                body: JSON.stringify({ cookies: todosCookies, dominio: ".youtube.com" })
            });
            if (!resp.ok) {
                console.warn("Falha no sync de cookies:", resp.status);
            }
        }
    } catch (e) {
        console.warn("Falha ao sincronizar cookies do YouTube:", e);
    }

    await chrome.tabs.create({ url: `${base}/?adicionar=${encodeURIComponent(aba.url)}` });
    window.close();
});
