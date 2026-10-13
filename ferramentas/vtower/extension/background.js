// Junta as capturas por aba, pega os cookies e manda tudo bruto para o
// vTower. Nao interpreta nada: quem entende de curso e o backend.

const MAX_POR_ABA = 40;
const capturas = new Map();   // abaId -> {itens, titulo, pagina}

function registrar(abaId, msg) {
    const atual = capturas.get(abaId) ?? { itens: [], origens: [], titulo: "", pagina: "", auth: null };
    atual.itens.push(msg.dados);
    // A origem de cada resposta e o que permite descobrir QUAL endpoint
    // devolveu o que. Sem isso, diagnosticar vira adivinhacao.
    atual.origens.push(msg.url || "");
    if (atual.itens.length > MAX_POR_ABA) {
        atual.itens.shift();
        atual.origens.shift();
    }
    atual.titulo = msg.titulo || atual.titulo;
    atual.pagina = msg.pagina || atual.pagina;
    if (msg.auth) {
        atual.auth = msg.auth;
    }
    capturas.set(abaId, atual);

    chrome.action.setBadgeText({ tabId: abaId, text: String(atual.itens.length) });
    chrome.action.setBadgeBackgroundColor({ tabId: abaId, color: "#D9A05B" });
}

chrome.runtime.onMessage.addListener((msg, remetente, responder) => {
    const tabId = remetente.tab?.id ?? msg.abaId;
    if (msg?.tipo === "captura" && tabId != null) {
        registrar(tabId, msg);
        return false;
    }

    if (msg?.tipo === "estado") {
        const atual = capturas.get(msg.abaId);
        responder({
            capturas: atual?.itens.length ?? 0,
            titulo: atual?.titulo ?? "",
            pagina: atual?.pagina ?? ""
        });
        return true;
    }

    if (msg?.tipo === "bruto") {
        const atual = capturas.get(msg.abaId);
        responder({
            itens: atual?.itens ?? [],
            origens: atual?.origens ?? [],
            pagina: atual?.pagina ?? ""
        });
        return true;
    }

    if (msg?.tipo === "enviar") {
        enviar(msg.abaId, msg.categoria).then(responder);
        return true;   // resposta assincrona
    }

    return false;
});

chrome.tabs.onRemoved.addListener((abaId) => capturas.delete(abaId));

async function config() {
    const { servidor, token } = await chrome.storage.local.get(["servidor", "token"]);
    return { servidor: servidor || "http://127.0.0.1:8765", token: token || "" };
}

function baseDeConteudo(pagina) {
    // .../content/<hash> -> .../content/   |   .../products/1 -> .../products/1/content/
    const corte = pagina.indexOf("/content/");
    if (corte !== -1) return pagina.slice(0, corte + "/content/".length);
    return pagina.replace(/\/+$/, "") + "/content/";
}

async function enviar(abaId, categoria) {
    const atual = capturas.get(abaId);
    if (!atual || !atual.itens.length) {
        return {
            ok: false,
            erro: "Nada capturado ainda. Abra o curso e deixe a lista de aulas carregar."
        };
    }

    const { servidor, token } = await config();
    if (!token) {
        return {
            ok: false,
            erro: "Falta o token. Abra as opções da extensão e cole o que está em Ajustes."
        };
    }

    let domain = "hotmart.com";
    let plataforma = "generico";
    try {
        const u = new URL(atual.pagina);
        domain = u.hostname;
        if (domain.includes("hotmart.com")) plataforma = "hotmart";
        else if (domain.includes("cademi") || atual.pagina.includes("cademi")) plataforma = "cademi";
        else if (domain.includes("kiwify")) plataforma = "kiwify";
    } catch (_) {}

    let cookies = await chrome.cookies.getAll({ domain });
    if (!cookies.length && domain.includes(".")) {
        const partes = domain.split(".");
        if (partes.length > 2) {
            const raizDominio = partes.slice(-2).join(".");
            cookies = await chrome.cookies.getAll({ domain: raizDominio });
        }
    }

    try {
        const resposta = await fetch(`${servidor}/api/ingest`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },
            body: JSON.stringify({
                plataforma,
                origem_url: atual.pagina,
                titulo: atual.titulo.replace(/\s*[|–-]\s*(Hotmart|Cademi|Login).*$/i, "").trim(),
                categoria: categoria || null,
                base_url: baseDeConteudo(atual.pagina),
                capturas: atual.itens,
                cookies,
                auth_header: atual.auth || null
            })
        });

        const corpo = await resposta.json().catch(() => ({}));
        if (!resposta.ok) {
            return { ok: false, erro: corpo.detail || `O vTower respondeu ${resposta.status}.` };
        }
        return { ok: true, dados: corpo };
    } catch {
        return { ok: false, erro: "Não consegui falar com o vTower. Ele está aberto?" };
    }
}
