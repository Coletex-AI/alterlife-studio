import { api, tamanho } from "./api.js";
import { montarBiblioteca, aplicarEventoBiblioteca, abrirModalAdicionar } from "./biblioteca.js";
import { montarFila, aplicarEventoFila, atualizarProgressoJob } from "./fila.js";
import { montarConcluidos, aplicarEventoConcluidos } from "./concluidos.js";
import { montarAjustes } from "./ajustes.js";
import { montarGuia } from "./guia.js";

const telas = {
    biblioteca: document.getElementById("tela-biblioteca"),
    fila: document.getElementById("tela-fila"),
    concluidos: document.getElementById("tela-concluidos"),
    ajustes: document.getElementById("tela-ajustes"),
    guia: document.getElementById("tela-guia")
};

const titulos = {
    biblioteca: "Biblioteca",
    fila: "Transferências",
    concluidos: "Concluídos",
    ajustes: "Preferências",
    guia: "Como funciona"
};

const montadores = {
    biblioteca: (el) => montarBiblioteca(el),
    fila: (el) => montarFila(el),
    concluidos: (el) => montarConcluidos(el),
    ajustes: (el) => montarAjustes(el),
    guia: (el) => montarGuia(el)
};

let telaAtiva = "biblioteca";
const dialog = document.getElementById("dialog");
const dialogContent = document.getElementById("dialog-content");
let toastTimer = null;

export function toast(texto) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = texto;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 3500);
}

export function modal(conteudoHtml, aoMontar) {
    if (!dialog || !dialogContent) return;
    dialogContent.innerHTML = `
        <button class="close" id="dialog-btn-fechar" aria-label="Fechar diálogo">✕</button>
        ${conteudoHtml}
    `;
    dialog.showModal();
    const btnFechar = dialogContent.querySelector("#dialog-btn-fechar");
    if (btnFechar) btnFechar.onclick = () => dialog.close();
    if (typeof aoMontar === "function") aoMontar(dialogContent);
}

export function fecharModal() {
    if (dialog && dialog.open) dialog.close();
}

if (dialog) {
    dialog.addEventListener("click", (e) => {
        if (e.target === dialog) {
            const r = dialog.getBoundingClientRect();
            if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) {
                dialog.close();
            }
        }
    });
}

export async function navegarPara(nome) {
    if (!telas[nome]) nome = "biblioteca";
    telaAtiva = nome;

    for (const [chave, el] of Object.entries(telas)) {
        if (el) el.hidden = chave !== nome;
    }

    for (const aba of document.querySelectorAll(".aba")) {
        const selecionada = aba.dataset.tela === nome;
        aba.classList.toggle("selected", selecionada);
        aba.setAttribute("aria-selected", String(selecionada));
    }

    const breadcrumb = document.getElementById("breadcrumb-tela");
    if (breadcrumb) breadcrumb.textContent = titulos[nome] || "Biblioteca";

    location.hash = nome;
    window.scrollTo(0, 0);

    await montadores[nome]?.(telas[nome]);
    atualizarEstatisticasGlobais();
}

for (const aba of document.querySelectorAll(".aba")) {
    aba.addEventListener("click", () => navegarPara(aba.dataset.tela));
}

export async function atualizarEstatisticasGlobais() {
    try {
        const [saude, jobs, concluidos] = await Promise.all([
            api.get("/api/health"),
            api.get("/api/jobs"),
            api.get("/api/completed")
        ]);

        // Atualiza contador na barra lateral
        const badgeFila = document.getElementById("badge-fila");
        if (badgeFila) {
            const ativos = jobs.filter(j => j.ativo).length;
            badgeFila.textContent = String(jobs.length);
            badgeFila.title = `${ativos} ativos, ${jobs.length - ativos} na fila`;
        }

        // Atualiza status do daemon
        const indicador = document.getElementById("indicador-status");
        const textoStatus = document.getElementById("texto-status");
        if (indicador && textoStatus) {
            const pausada = saude?.fila?.estado === "pausada";
            indicador.classList.toggle("pausada", pausada);
            const ativos = jobs.filter(j => j.ativo).length;
            if (pausada) {
                textoStatus.textContent = "Fila Pausada";
            } else if (ativos > 0) {
                textoStatus.textContent = `${ativos} ${ativos === 1 ? 'download ativo' : 'downloads ativos'}`;
            } else {
                textoStatus.textContent = "vTower Local · Online";
            }
        }

        // Atualiza armazenamento na barra lateral
        const sideStorage = document.getElementById("side-storage-contagem");
        if (sideStorage && concluidos) {
            sideStorage.textContent = `${concluidos.total} aulas (${tamanho(concluidos.bytes_total)})`;
        }
    } catch {
        // Silencioso se der erro passageiro de rede
    }
}

api.stream((tipo, dados) => {
    if (tipo === "ola" || tipo === "fila.estado") {
        atualizarEstatisticasGlobais();
    }
    if (tipo === "job.progresso") {
        atualizarProgressoJob(dados);
    }
    aplicarEventoBiblioteca(tipo, dados);
    aplicarEventoFila(tipo, dados);
    aplicarEventoConcluidos(tipo, dados);
});

// Inicialização
const parametros = new URLSearchParams(location.search);
const linkParaAdicionar = parametros.get("adicionar");
const hashInicial = location.hash.slice(1);

navegarPara(hashInicial in telas ? hashInicial : "biblioteca").then(() => {
    if (!linkParaAdicionar) return;
    // Tira o parametro da barra de enderecos antes de agir: um F5 depois
    // disso nao repete a consulta.
    history.replaceState(null, "", location.pathname + location.hash);
    abrirModalAdicionar(linkParaAdicionar);
});

setInterval(atualizarEstatisticasGlobais, 10000);
