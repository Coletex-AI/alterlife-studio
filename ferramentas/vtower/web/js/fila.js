import { api, tamanho } from "./api.js";
import { icon } from "./icones.js";
import { toast } from "./app.js";

let raiz = null;

function formatarVelocidade(bps) {
    if (!bps || bps <= 0) return "";
    if (bps >= 1048576) return `${(bps / 1048576).toFixed(1)} MB/s`;
    if (bps >= 1024) return `${(bps / 1024).toFixed(0)} KB/s`;
    return `${bps} B/s`;
}

function formatarEta(segundos) {
    if (segundos === null || segundos === undefined || segundos < 0) return "";
    const min = Math.floor(segundos / 60);
    const seg = Math.floor(segundos % 60);
    return `ETA ${String(min).padStart(2, "0")}:${String(seg).padStart(2, "0")}`;
}

function renderizarJobHtml(job) {
    const fracao = job.progresso ? Math.min(1, Math.max(0, job.progresso.fracao || 0)) : (job.ativo ? 0.05 : 0);
    const pct = Math.round(fracao * 100);

    let bytesTexto = "";
    if (job.progresso?.baixados) {
        bytesTexto = job.progresso.total
            ? `${tamanho(job.progresso.baixados)} de ${tamanho(job.progresso.total)}`
            : tamanho(job.progresso.baixados);
    } else if (job.progresso?.fragment_count && job.progresso.fragment_index !== undefined) {
        bytesTexto = `fragmento ${job.progresso.fragment_index + 1}/${job.progresso.fragment_count}`;
    }

    const velTexto = formatarVelocidade(job.progresso?.velocidade);
    const etaTexto = formatarEta(job.progresso?.eta);

    return `
        <div class="job" data-job-id="${job.id}" data-ativo="${job.ativo ? 'sim' : 'nao'}">
            <span class="job-art">
                ${icon(job.ativo ? "download" : "queue", 18)}
            </span>
            <div class="job-content">
                <h3>${job.titulo}</h3>
                <p>Transferência de mídia • ${job.ativo ? '<b style="color:var(--accent);">Download em andamento</b>' : 'Aguardando worker disponível'}</p>
                
                <div class="job-progresso-bloco" style="${!job.ativo && !job.progresso ? 'display:none;' : ''}">
                    <div class="job-barra-trilho">
                        <div class="job-barra-preenchimento" style="width: ${pct}%;"></div>
                    </div>
                    <div class="job-meta">
                        <span class="job-meta-esquerda">
                            <span class="job-pct">${pct}%</span>
                            <span class="job-dados-bytes" style="margin-left:8px;">${bytesTexto}</span>
                        </span>
                        <span class="job-meta-direita">
                            <span class="job-vel" style="margin-right:8px; color:var(--accent); font-weight:600;">${velTexto}</span>
                            <span class="job-eta">${etaTexto}</span>
                        </span>
                    </div>
                </div>
            </div>
            <button class="secondary" style="font-size:11px; padding:6px 12px; margin-left:12px;" data-cancel-job="${job.id}">
                Cancelar
            </button>
        </div>
    `;
}

export function atualizarProgressoJob(dados) {
    if (!raiz || raiz.hidden) return;
    const el = raiz.querySelector(`.job[data-job-id="${dados.job_id}"]`);
    if (!el) return;

    el.dataset.ativo = "sim";
    const progBloco = el.querySelector(".job-progresso-bloco");
    if (progBloco) progBloco.style.display = "";

    const pctVal = Math.round(Math.min(1, Math.max(0, dados.fracao || 0)) * 100);

    const barra = el.querySelector(".job-barra-preenchimento");
    if (barra) barra.style.width = `${pctVal}%`;

    const pctSpan = el.querySelector(".job-pct");
    if (pctSpan) pctSpan.textContent = `${pctVal}%`;

    const bytesSpan = el.querySelector(".job-dados-bytes");
    if (bytesSpan) {
        if (dados.baixados) {
            bytesSpan.textContent = dados.total
                ? `${tamanho(dados.baixados)} de ${tamanho(dados.total)}`
                : tamanho(dados.baixados);
        } else if (dados.fragment_count && dados.fragment_index !== undefined) {
            bytesSpan.textContent = `fragmento ${dados.fragment_index + 1}/${dados.fragment_count}`;
        }
    }

    const velSpan = el.querySelector(".job-vel");
    if (velSpan) velSpan.textContent = formatarVelocidade(dados.velocidade);

    const etaSpan = el.querySelector(".job-eta");
    if (etaSpan) etaSpan.textContent = formatarEta(dados.eta);
}

export async function montarFila(destino) {
    raiz = destino;
    const [saude, jobs, projetos, concluidos] = await Promise.all([
        api.get("/api/health"),
        api.get("/api/jobs"),
        api.get("/api/projects"),
        api.get("/api/completed")
    ]);

    const pausada = saude.fila?.estado === "pausada";
    const jobsAtivos = jobs.filter(j => j.ativo);
    const jobsEspera = jobs.filter(j => !j.ativo);

    destino.innerHTML = `
        <div class="page-heading">
            <div>
                <h1>Cada aula, no caminho certo.</h1>
                <p>Da captura ao disco e à nuvem, acompanhe a esteira de processamento da sua biblioteca.</p>
            </div>
        </div>

        <div class="operation-banner">
            <span>
                <i class="live-dot" style="${pausada ? 'background:var(--amber);' : ''}"></i>
                ${pausada ? 'Fila de downloads pausada' : 'Fila de downloads em execução'}
                <small>${jobsAtivos.length} downloads ativos • ${jobsEspera.length} na fila</small>
            </span>
            <button class="secondary" id="btn-alternar-fila">
                ${icon(pausada ? "play" : "pause", 15)}
                ${pausada ? "Retomar downloads" : "Pausar downloads"}
            </button>
        </div>

        <div class="pipeline">
            <div class="pipeline-stage">
                <span class="stage-icon">${icon("library", 22)}</span>
                <div>
                    <small>Origem</small>
                    <h3>Captura</h3>
                    <p>${projetos.length} ${projetos.length === 1 ? 'curso catalogado' : 'cursos catalogados'}</p>
                </div>
            </div>

            <span class="connector">${icon("arrow", 18)}</span>

            <div class="pipeline-stage">
                <span class="stage-icon blue">${icon("disk", 22)}</span>
                <div>
                    <small>Cópia Local</small>
                    <h3>Download</h3>
                    <p>${jobsAtivos.length} ativos / ${jobs.length} no total</p>
                </div>
                <span class="stage-count">${String(jobs.length).padStart(2, "0")}</span>
            </div>

            <span class="connector">${icon("arrow", 18)}</span>

            <div class="pipeline-stage">
                <span class="stage-icon mint">${icon("cloud", 22)}</span>
                <div>
                    <small>Preservação</small>
                    <h3>Nuvem / Acervo</h3>
                    <p>${concluidos.total || 0} aulas verificadas</p>
                </div>
                <span class="stage-count">${String(concluidos.total || 0).padStart(2, "0")}</span>
            </div>
        </div>

        <section class="transfer-panel">
            <div class="section-title">
                <h2>${icon("download", 18)} Downloads em Andamento <span>${jobs.length}</span></h2>
                <span style="font-size:12px; color:var(--muted);">
                    ${jobsAtivos.length} workers ativos simultâneos
                </span>
            </div>

            <div id="lista-jobs">
                ${jobs.length === 0 ? `
                    <div style="padding: 40px 20px; text-align: center; color: var(--muted);">
                        <p style="font-size: 14px; margin-bottom: 6px;">Nenhum download na fila no momento.</p>
                        <small>Acesse a Biblioteca para selecionar cursos ou enfileirar aulas pendentes.</small>
                    </div>
                ` : jobs.map(j => renderizarJobHtml(j)).join("")}
            </div>
        </section>
    `;

    destino.querySelector("#btn-alternar-fila").onclick = async () => {
        if (pausada) {
            await api.post("/api/queue/resume");
            toast("Fila de downloads retomada!");
        } else {
            await api.post("/api/queue/pause");
            toast("Fila de downloads pausada.");
        }
        await montarFila(destino);
    };

    destino.querySelectorAll("[data-cancel-job]").forEach(btn => {
        btn.onclick = async () => {
            const jobId = btn.dataset.cancelJob;
            btn.disabled = true;
            btn.textContent = "Cancelando...";
            await api.post(`/api/jobs/${jobId}/cancel`);
            toast("Download cancelado.");
            await montarFila(destino);
        };
    });
}

export function aplicarEventoFila(tipo, dados) {
    if (tipo === "job.enfileirado" || tipo === "job.cancelado" || tipo === "fila.estado" || tipo === "item.estado") {
        if (raiz && !raiz.hidden) {
            montarFila(raiz);
        }
    }
}
