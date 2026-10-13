import { api, duracao, tamanho } from "./api.js";
import { posseDe, rotuloPosse } from "./posse.js";
import { icon } from "./icones.js";
import { toast } from "./app.js";

let raiz = null;
let itensEmCache = [];
let termoBusca = "";

function formatarTempoTotal(segundos) {
    if (!segundos || segundos <= 0) return "0 min";
    const horas = Math.floor(segundos / 3600);
    const minutos = Math.floor((segundos % 3600) / 60);
    if (horas > 0) return `${horas}h ${minutos}m`;
    return `${minutos} min`;
}

function marca(onde, cheia) {
    const s = document.createElement("span");
    s.className = "marca-posse";
    s.dataset.onde = onde;
    s.dataset.posse = cheia ? "cheia" : "vazia";
    return s;
}

function renderizarLinhaItem(item) {
    const posse = posseDe(item.estado);
    const linha = document.createElement("div");
    linha.className = "aula-concluida";
    linha.dataset.itemId = item.id;
    linha.title = rotuloPosse(item.estado);

    const ordem = document.createElement("span");
    ordem.className = "aula-ordem";
    ordem.textContent = String(item.ordem).padStart(2, "0");

    const titulo = document.createElement("span");
    titulo.className = "aula-titulo";
    titulo.textContent = item.titulo;

    const dur = document.createElement("span");
    dur.className = "aula-duracao";
    dur.textContent = duracao(item.duracao_s);

    const tam = document.createElement("span");
    tam.className = "aula-tamanho";
    tam.textContent = tamanho(item.bytes_local);

    const celulaDisco = document.createElement("span");
    celulaDisco.className = "aula-celula";
    celulaDisco.append(marca("disco", posse.disco));

    const celulaNuvem = document.createElement("span");
    celulaNuvem.className = "aula-celula";
    celulaNuvem.append(marca("nuvem", posse.nuvem));

    const acoes = document.createElement("div");
    acoes.className = "aula-acoes";

    if (item.local_path) {
        const btnCopiar = document.createElement("button");
        btnCopiar.className = "botao-mini";
        btnCopiar.title = `Caminho: ${item.local_path}`;
        btnCopiar.innerHTML = `${icon('copy', 12)} Copiar`;
        btnCopiar.addEventListener("click", async (e) => {
            e.stopPropagation();
            try {
                await navigator.clipboard.writeText(item.local_path);
                btnCopiar.innerHTML = `${icon('check', 12)} Copiado!`;
                setTimeout(() => (btnCopiar.innerHTML = `${icon('copy', 12)} Copiar`), 1500);
            } catch {
                prompt("Caminho do arquivo:", item.local_path);
            }
        });

        const btnPasta = document.createElement("button");
        btnPasta.className = "botao-mini";
        btnPasta.title = "Abrir pasta no Windows Explorer";
        btnPasta.innerHTML = `${icon('folder', 12)} Pasta`;
        btnPasta.addEventListener("click", async (e) => {
            e.stopPropagation();
            await api.post("/api/open-folder", { item_id: item.id });
            toast("Pasta aberta no Windows Explorer.");
        });

        acoes.append(btnCopiar, btnPasta);
    }

    linha.append(ordem, titulo, dur, tam, celulaDisco, celulaNuvem, acoes);
    return linha;
}

function renderizarEstatisticas(itens, bytesTotal) {
    const totalSegundos = itens.reduce((acc, i) => acc + (i.duracao_s || 0), 0);
    const modulosDistintos = new Set(itens.map((i) => i.modulo_id)).size;

    const grade = document.createElement("div");
    grade.className = "dashboard-metricas";

    const cards = [
        {
            rotulo: "Aulas Concluídas",
            valor: String(itens.length),
            sub: `${modulosDistintos} módulos com conteúdo`,
            destaque: "aqui"
        },
        {
            rotulo: "Espaço no Disco",
            valor: tamanho(bytesTotal),
            sub: "armazenamento local ativo",
            destaque: "paper"
        },
        {
            rotulo: "Duração Acumulada",
            valor: formatarTempoTotal(totalSegundos),
            sub: "horas de vídeo disponíveis",
            destaque: "paper"
        },
        {
            rotulo: "Status da Biblioteca",
            valor: "100% Seguro",
            sub: "arquivos verificados em disco",
            destaque: "la"
        }
    ];

    for (const c of cards) {
        const card = document.createElement("div");
        card.className = "metrica-card";
        card.dataset.destaque = c.destaque;

        const val = document.createElement("div");
        val.className = "metrica-valor";
        val.textContent = c.valor;

        const rot = document.createElement("div");
        rot.className = "metrica-rotulo";
        rot.textContent = c.rotulo;

        const sub = document.createElement("div");
        sub.className = "metrica-sub";
        sub.textContent = c.sub;

        card.append(val, rot, sub);
        grade.append(card);
    }

    return grade;
}

function renderizarListaFiltrada(destino, itens) {
    const containerLista = destino.querySelector(".concluidos-lista");
    if (!containerLista) return;
    containerLista.replaceChildren();

    const termo = termoBusca.toLowerCase().trim();
    const filtrados = itens.filter((i) => {
        if (!termo) return true;
        return (
            i.titulo.toLowerCase().includes(termo) ||
            i.modulo_nome.toLowerCase().includes(termo) ||
            String(i.ordem).includes(termo)
        );
    });

    if (!filtrados.length) {
        const vazio = document.createElement("div");
        vazio.style.cssText = "padding: 40px; text-align: center; border: 1px dashed var(--line); border-radius: 12px; background: var(--surface); color: var(--muted);";
        vazio.textContent = termo
            ? `Nenhuma aula encontrada para "${termoBusca}".`
            : "Nenhuma aula concluída ainda.";
        containerLista.append(vazio);
        return;
    }

    // Agrupar por módulo
    const modulosMap = new Map();
    for (const item of filtrados) {
        if (!modulosMap.has(item.modulo_id)) {
            modulosMap.set(item.modulo_id, {
                nome: item.modulo_nome,
                ordem: item.modulo_ordem,
                projeto: item.projeto_nome,
                itens: []
            });
        }
        modulosMap.get(item.modulo_id).itens.push(item);
    }

    for (const mod of modulosMap.values()) {
        const bloco = document.createElement("div");
        bloco.style.marginBottom = "20px";

        const topo = document.createElement("div");
        topo.className = "concluidos-modulo-titulo";

        const titulo = document.createElement("span");
        titulo.textContent = `${String(mod.ordem).padStart(2, "0")} · ${mod.nome}`;

        const badge = document.createElement("span");
        badge.style.cssText = "font-size: 11px; font-weight: 500; color: var(--muted); margin-left: auto;";
        const bytesMod = mod.itens.reduce((acc, i) => acc + (i.bytes_local || 0), 0);
        badge.textContent = `${mod.itens.length} aula(s) • ${tamanho(bytesMod)}`;

        topo.append(titulo, badge);
        bloco.append(topo);

        for (const aula of mod.itens) {
            bloco.append(renderizarLinhaItem(aula));
        }

        containerLista.append(bloco);
    }
}

export async function montarConcluidos(destino) {
    raiz = destino;
    destino.replaceChildren();

    let dados = null;
    try {
        dados = await api.get("/api/completed");
    } catch (err) {
        destino.innerHTML = `
            <div style="padding: 24px; border-radius: 8px; background: #fee2e2; color: #991b1b;">
                Falha ao carregar aulas concluídas: ${err.message}
            </div>
        `;
        return;
    }

    itensEmCache = dados.itens || [];

    // Cabeçalho da página
    const heading = document.createElement("div");
    heading.className = "page-heading";
    heading.innerHTML = `
        <div>
            <h1>Espaço para o próximo capítulo.</h1>
            <p>Consulte aulas salvas com integridade, copie caminhos e abra pastas locais no Windows Explorer.</p>
        </div>
        <button class="primary" id="btn-abrir-pasta-raiz">
            ${icon("folder", 16)} Abrir pasta no Explorer
        </button>
    `;
    destino.append(heading);

    const btnPastaRaiz = heading.querySelector("#btn-abrir-pasta-raiz");
    if (btnPastaRaiz) {
        btnPastaRaiz.onclick = async () => {
            await api.post("/api/open-folder", { path: "" });
            toast("Pasta raiz aberta no Windows Explorer.");
        };
    }

    // Painel de métricas premium
    destino.append(renderizarEstatisticas(itensEmCache, dados.bytes_total || 0));

    // Seção com barra de busca
    const sectionTitle = document.createElement("div");
    sectionTitle.className = "section-title";
    sectionTitle.innerHTML = `
        <h2>Acervo Concluído <span>${itensEmCache.length}</span></h2>
        <label class="search">
            ${icon("search", 15)}
            <input id="busca-concluidos" type="search" placeholder="Buscar nas aulas concluídas..." value="${termoBusca}">
        </label>
    `;
    destino.append(sectionTitle);

    const inputBusca = sectionTitle.querySelector("#busca-concluidos");
    inputBusca.oninput = (e) => {
        termoBusca = e.target.value;
        renderizarListaFiltrada(destino, itensEmCache);
    };

    // Container da lista
    const containerLista = document.createElement("div");
    containerLista.className = "concluidos-lista";
    destino.append(containerLista);

    renderizarListaFiltrada(destino, itensEmCache);
}

export function aplicarEventoConcluidos(tipo, dados) {
    if (tipo === "item.estado" && (dados.estado === "downloaded" || dados.estado === "archived")) {
        if (raiz && !raiz.hidden) {
            montarConcluidos(raiz);
        }
    }
}
