// Cliente HTTP e SSE. O token vem injetado pelo servidor no index.html.

const TOKEN = window.VTOWER_TOKEN;

async function pedir(metodo, rota, corpo) {
    const resposta = await fetch(rota, {
        method: metodo,
        headers: {
            "Authorization": `Bearer ${TOKEN}`,
            ...(corpo === undefined ? {} : { "Content-Type": "application/json" })
        },
        body: corpo === undefined ? undefined : JSON.stringify(corpo)
    });

    if (!resposta.ok) {
        let detalhe = `${metodo} ${rota} respondeu ${resposta.status}`;
        try {
            const erro = await resposta.json();
            if (erro.detail) detalhe = erro.detail;
        } catch { /* resposta sem corpo JSON */ }
        throw new Error(detalhe);
    }
    return resposta.status === 204 ? null : resposta.json();
}

export const api = {
    get: (rota) => pedir("GET", rota),
    post: (rota, corpo = {}) => pedir("POST", rota, corpo),
    put: (rota, corpo = {}) => pedir("PUT", rota, corpo),
    patch: (rota, corpo = {}) => pedir("PATCH", rota, corpo),

    // O EventSource nao aceita header customizado, por isso o token na query.
    // Vale so aqui: rota somente leitura, servidor em 127.0.0.1.
    stream(aoEvento) {
        const fonte = new EventSource(`/api/stream?token=${encodeURIComponent(TOKEN)}`);
        for (const tipo of [
            "ola", "item.estado", "item.falhou", "fila.estado",
            "job.enfileirado", "job.cancelado", "job.progresso", "projeto.reautenticar"
        ]) {
            fonte.addEventListener(tipo, (e) => aoEvento(tipo, JSON.parse(e.data)));
        }
        return fonte;
    }
};

export function duracao(segundos) {
    if (!segundos) return "—";
    const m = Math.floor(segundos / 60);
    const s = String(segundos % 60).padStart(2, "0");
    return `${m}:${s}`;
}

export function tamanho(bytes) {
    if (!bytes) return "—";
    const mb = bytes / 1048576;
    return mb >= 1024 ? `${(mb / 1024).toFixed(1)} GB` : `${mb.toFixed(0)} MB`;
}
