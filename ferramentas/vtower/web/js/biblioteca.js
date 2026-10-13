import { api, duracao, tamanho } from "./api.js";
import { icon } from "./icones.js";
import { modal, fecharModal, toast, navegarPara } from "./app.js";
import { buscarPrevia, montarSelecao } from "./selecao.js";

let raiz = null;
let projetosCache = [];
let filtroAtivo = "Todos";
let termoBusca = "";

function extrairArte(projeto) {
    const texto = `${projeto.nome} ${projeto.categoria}`.toLowerCase();
    if (texto.includes("cripto") || texto.includes("bitcoin") || texto.includes("web3")) return "crypto";
    if (texto.includes("design") || texto.includes("ui") || texto.includes("ux")) return "design";
    if (texto.includes("software") || texto.includes("python") || texto.includes("código") || texto.includes("prog")) return "code";
    return "generic";
}

function legendaArte(arte, projeto) {
    if (arte === "crypto") return "Cripto & Web3";
    if (arte === "design") return "Forma & Função";
    if (arte === "code") return "Build better.";
    return projeto.nome.length > 20 ? projeto.nome.slice(0, 18) + "..." : projeto.nome;
}

function calcularPosseProjeto(contagem) {
    let ambos = contagem["archived"] || 0;
    let soDisco = (contagem["downloaded"] || 0) + (contagem["uploading"] || 0);
    let soNuvem = contagem["archived_remoto"] || 0;
    let pendentes = (contagem["pending"] || 0) + (contagem["downloading"] || 0);
    let falhas = contagem["failed"] || 0;
    let total = ambos + soDisco + soNuvem + pendentes + falhas;
    let preservadas = ambos + soNuvem;
    let noDisco = ambos + soDisco;
    let pct = total > 0 ? Math.round((preservadas / total) * 100) : 0;
    return { ambos, soDisco, soNuvem, pendentes, falhas, total, preservadas, noDisco, pct };
}

function barraPosseHtml(pStats) {
    if (pStats.total === 0) return `<div class="possession"></div>`;
    const fAmbos = (pStats.ambos / pStats.total) * 100;
    const fLocal = (pStats.soDisco / pStats.total) * 100;
    const fNuvem = (pStats.soNuvem / pStats.total) * 100;
    const fPend = (pStats.pendentes / pStats.total) * 100;
    const fFail = (pStats.falhas / pStats.total) * 100;

    return `
        <div class="possession" title="${pStats.ambos} em ambos, ${pStats.soDisco} só no disco, ${pStats.soNuvem} só na nuvem, ${pStats.pendentes} pendentes, ${pStats.falhas} falhas">
            ${fAmbos > 0 ? `<span class="both" style="width:${fAmbos}%"></span>` : ""}
            ${fLocal > 0 ? `<span class="local" style="width:${fLocal}%"></span>` : ""}
            ${fNuvem > 0 ? `<span class="remote" style="width:${fNuvem}%"></span>` : ""}
            ${fPend > 0 ? `<span class="pending" style="width:${fPend}%"></span>` : ""}
            ${fFail > 0 ? `<span class="failed" style="width:${fFail}%"></span>` : ""}
        </div>
    `;
}

function statusPillHtml(p, pStats) {
    if (p.precisa_reautenticar) {
        return `<span class="status warning">Requer atenção</span>`;
    }
    if (pStats.pct === 100) {
        return `<span class="status success">100% Preservado</span>`;
    }
    if (pStats.noDisco > 0) {
        return `<span class="status active-status">${pStats.noDisco} no disco</span>`;
    }
    return `<span class="status active-status">Em andamento</span>`;
}

function renderizarCard(p) {
    const stats = calcularPosseProjeto(p.contagem || {});
    const arte = extrairArte(p);
    const legenda = legendaArte(arte, p);
    const plataforma = p.plataforma ? p.plataforma.toUpperCase() : "HOTMART";

    return `
        <article class="course-card" data-projeto-id="${p.id}" tabindex="0" role="button" aria-label="Abrir detalhes de ${p.nome}">
            <div class="cover ${arte}">
                <span class="cover-source">${plataforma}</span>
                <div class="artwork"><i></i><i></i><i></i></div>
                <span class="cover-caption">${legenda}</span>
            </div>
            <div class="card-body">
                <div class="card-category">
                    <span>${p.categoria}</span>
                    ${statusPillHtml(p, stats)}
                </div>
                <h3>${p.nome}</h3>
                <p>${stats.total} aulas catalogadas <span>•</span> ${stats.noDisco} baixadas</p>
                ${barraPosseHtml(stats)}
                <div class="card-foot">
                    <span>${icon("cloud", 14)} ${stats.preservadas} de ${stats.total} na nuvem</span>
                    <b>${stats.pct}%</b>
                </div>
            </div>
        </article>
    `;
}

export async function montarBiblioteca(destino) {
    raiz = destino;
    const [projetos, saude, jobs, concluidos] = await Promise.all([
        api.get("/api/projects"),
        api.get("/api/health"),
        api.get("/api/jobs"),
        api.get("/api/completed")
    ]);

    projetosCache = projetos;

    let totalAulas = 0;
    let totalPreservadas = concluidos.total || 0;
    let bytesTotal = concluidos.bytes_total || 0;

    for (const p of projetos) {
        const stats = calcularPosseProjeto(p.contagem || {});
        totalAulas += stats.total;
    }

    const jobsAtivos = jobs.filter(j => j.ativo).length;
    const filaPausada = saude.fila.estado === "pausada";

    // Extrai categorias únicas
    const categorias = ["Todos", ...new Set(projetos.map(p => p.categoria).filter(Boolean))];

    destino.innerHTML = `
        <div class="page-heading">
            <div>
                <h1>Um lugar para suas ideias.</h1>
                <p>Organize, acompanhe e preserve o que vale aprender com soberania total.</p>
            </div>
            <button class="primary" id="btn-abrir-adicionar">${icon("add", 16)} Adicionar curso</button>
        </div>

        <div class="library-summary">
            <div>
                <strong>${projetos.length}</strong>
                <span>cursos na coleção</span>
            </div>
            <div>
                <strong>${totalAulas}</strong>
                <span>aulas organizadas</span>
            </div>
            <div>
                <strong>${totalPreservadas}</strong>
                <span>preservadas (${tamanho(bytesTotal)})</span>
            </div>
            <button class="summary-transfer" id="btn-ir-fila-hero">
                <span class="small-orbit">${icon("download", 18)}</span>
                <span>
                    Transferências ${filaPausada ? 'pausadas' : 'em andamento'}
                    <small>${jobsAtivos} ativos • ${jobs.length - jobsAtivos} na fila</small>
                </span>
                ${icon("arrow", 16)}
            </button>
        </div>

        <div class="section-title">
            <h2>Sua biblioteca <span id="contador-filtrados">${projetos.length}</span></h2>
            <label class="search">
                ${icon("search", 15)}
                <input id="busca-biblioteca" type="search" placeholder="Buscar na biblioteca..." value="${termoBusca}">
            </label>
        </div>

        <div class="filters">
            ${categorias.map(cat => `
                <button class="${filtroAtivo === cat ? 'active' : ''}" data-filtro="${cat}">
                    ${cat}
                </button>
            `).join("")}
        </div>

        <div class="course-grid" id="grid-cursos"></div>
    `;

    // Conecta cliques
    destino.querySelector("#btn-abrir-adicionar").onclick = abrirModalAdicionar;
    destino.querySelector("#btn-ir-fila-hero").onclick = () => navegarPara("fila");

    const inputBusca = destino.querySelector("#busca-biblioteca");
    inputBusca.oninput = (e) => {
        termoBusca = e.target.value;
        atualizarGridCursos();
    };

    destino.querySelectorAll(".filters button").forEach(btn => {
        btn.onclick = () => {
            filtroAtivo = btn.dataset.filtro;
            destino.querySelectorAll(".filters button").forEach(b => b.classList.toggle("active", b === btn));
            atualizarGridCursos();
        };
    });

    atualizarGridCursos();
}

function atualizarGridCursos() {
    if (!raiz) return;
    const grid = raiz.querySelector("#grid-cursos");
    if (!grid) return;

    const filtrados = projetosCache.filter(p => {
        const matchesCat = filtroAtivo === "Todos" || p.categoria === filtroAtivo;
        const texto = `${p.nome} ${p.categoria}`.toLowerCase();
        const matchesBusca = !termoBusca || texto.includes(termoBusca.toLowerCase());
        return matchesCat && matchesBusca;
    });

    const contador = raiz.querySelector("#contador-filtrados");
    if (contador) contador.textContent = String(filtrados.length);

    if (filtrados.length === 0) {
        grid.innerHTML = `
            <div style="grid-column: 1 / -1; padding: 48px; text-align: center; border: 1px dashed var(--line); border-radius: 12px; background: var(--surface);">
                <h3 style="font-size: 16px; margin-bottom: 6px;">Nenhum curso encontrado</h3>
                <p style="font-size: 13px; margin-bottom: 16px;">Tente buscar com outro termo ou selecione a categoria "Todos".</p>
                <button class="secondary" id="btn-limpar-filtros">Limpar busca</button>
            </div>
        `;
        const btnLimpar = grid.querySelector("#btn-limpar-filtros");
        if (btnLimpar) {
            btnLimpar.onclick = () => {
                termoBusca = "";
                filtroAtivo = "Todos";
                const input = raiz.querySelector("#busca-biblioteca");
                if (input) input.value = "";
                raiz.querySelectorAll(".filters button").forEach(b => b.classList.toggle("active", b.dataset.filtro === "Todos"));
                atualizarGridCursos();
            };
        }
        return;
    }

    grid.innerHTML = filtrados.map(p => renderizarCard(p)).join("");

    grid.querySelectorAll(".course-card").forEach(card => {
        card.onclick = () => abrirDetalhesCurso(Number(card.dataset.projetoId));
        card.onkeydown = (e) => {
            if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                abrirDetalhesCurso(Number(card.dataset.projetoId));
            }
        };
    });
}

async function abrirDetalhesCurso(projetoId) {
    try {
        const p = await api.get(`/api/projects/${projetoId}`);
        const contagem = {};
        let totalBytes = 0;
        for (const m of p.modulos) {
            for (const item of m.itens) {
                const est = item.estado || "pending";
                contagem[est] = (contagem[est] || 0) + 1;
                totalBytes += (item.bytes_local || 0);
            }
        }
        const stats = calcularPosseProjeto(contagem);

        const conteudo = `
            <span class="dialog-eyebrow">${p.categoria} / ${p.plataforma ? p.plataforma.toUpperCase() : 'CURSO'}</span>
            <h2>${p.nome}</h2>
            <p>${p.modulos.length} módulos e ${stats.total} aulas catalogadas • ${tamanho(totalBytes)} em disco.</p>

            <div class="detail-stats">
                <span><b>${stats.ambos}</b>Disco + nuvem</span>
                <span><b>${stats.soDisco}</b>Só no disco</span>
                <span><b>${stats.soNuvem}</b>Só na nuvem</span>
                <span><b>${stats.pendentes}</b>Pendentes / fila</span>
            </div>

            <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 16px; font-size: 12px;">
                <label for="select-qualidade-projeto" style="font-weight: 600;">Qualidade dos downloads</label>
                <select id="select-qualidade-projeto" style="padding: 6px 10px; border: 1px solid var(--line); border-radius: 6px;">
                    ${[["", "Padrão"], ["1080p", "1080p"], ["720p", "720p"], ["480p", "480p"], ["audio", "Só áudio"]]
                        .map(([valor, rotulo]) => `
                            <option value="${valor}" ${(p.qualidade || "") === valor ? "selected" : ""}>${rotulo}</option>
                        `).join("")}
                </select>
                <small style="color: var(--muted);">vale para os próximos downloads</small>
            </div>

            ${p.precisa_reautenticar ? `
                <div style="padding: 12px 16px; border-radius: 8px; background: #fef3c7; color: #92400e; font-size: 12px; margin-bottom: 16px; border: 1px solid #fde68a;">
                    ⚠️ Sessão expirada na plataforma de origem. Reautentique na Hotmart e capture novamente com a extensão para retomar novos downloads.
                </div>
            ` : ""}

            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                <h3 style="font-size: 14px;">Aulas e Módulos</h3>
                <span style="font-size: 11px; color: var(--muted);">${p.modulos.length} módulos</span>
            </div>

            <div class="lesson-list">
                ${p.modulos.map(m => `
                    <div style="background: #f8fafc; font-weight: 600; font-size: 12px; color: var(--ink); padding: 8px 10px; border-radius: 4px; margin: 8px 0 4px;">
                        ${String(m.ordem).padStart(2, "0")} · ${m.nome} (${m.itens.length} aulas)
                    </div>
                    ${m.itens.map(item => `
                        <div>
                            <span class="lesson-number">${String(item.ordem).padStart(2, "0")}</span>
                            <div style="flex:1; min-width:0;">
                                <b>${item.titulo}</b>
                                <small>${duracao(item.duracao_s)} • ${item.bytes_local ? tamanho(item.bytes_local) : (item.estado === 'downloading' ? 'baixando...' : item.estado)}</small>
                                ${item.failure_msg ? `<small style="color:var(--red); display:block;">${item.failure_kind}: ${item.failure_msg}</small>` : ''}
                            </div>
                            <span class="lesson-location">
                                ${item.estado === 'archived' ? `${icon('cloud', 13)} Nuvem + Disco` :
                                  item.estado === 'downloaded' ? `${icon('disk', 13)} No disco` :
                                  item.estado === 'downloading' ? `Baixando...` : 'Na fila'}
                            </span>
                            ${(item.estado === 'downloaded' || item.estado === 'archived') ? `
                                <button class="secondary" style="font-size: 10px; padding: 4px 8px; min-height: 26px;" data-open-item="${item.id}" title="Localizar no Windows Explorer">${icon('folder', 13)}</button>
                            ` : ''}
                            ${item.failure_msg && item.failure_kind !== 'drm' ? `
                                <button class="secondary" style="font-size: 10px; padding: 4px 8px; min-height: 26px;" data-retry-item="${item.id}">Tentar de novo</button>
                            ` : ''}
                        </div>
                    `).join("")}
                `).join("")}
            </div>

            <div class="dialog-actions">
                <button class="secondary" id="btn-modal-pasta">${icon('folder', 14)} Abrir Pasta</button>
                <button class="secondary" id="btn-modal-liberar" style="color: var(--amber);">${icon('disk', 14)} Liberar espaço</button>
                <button class="primary" id="btn-modal-baixar">${icon('download', 14)} Baixar pendentes</button>
            </div>
        `;

        modal(conteudo, (dialogEl) => {
            dialogEl.querySelectorAll("[data-open-item]").forEach(btn => {
                btn.onclick = async (e) => {
                    e.stopPropagation();
                    const itemId = Number(btn.dataset.openItem);
                    await api.post("/api/open-folder", { item_id: itemId });
                    toast("Arquivo selecionado no Windows Explorer.");
                };
            });

            // Um campo so: botao de salvar seria cerimonia. Mudou, salvou.
            const selQualidade = dialogEl.querySelector("#select-qualidade-projeto");
            if (selQualidade) {
                selQualidade.onchange = async () => {
                    try {
                        await api.patch(`/api/projects/${p.id}`, {
                            qualidade: selQualidade.value
                        });
                        toast("Qualidade salva. Vale para os próximos downloads.");
                    } catch (erro) {
                        toast(`Não consegui salvar: ${erro.message}`);
                    }
                };
            }

            const btnBaixar = dialogEl.querySelector("#btn-modal-baixar");
            if (btnBaixar) {
                btnBaixar.onclick = async () => {
                    btnBaixar.disabled = true;
                    btnBaixar.textContent = "Enfileirando...";
                    const r = await api.post(`/api/projects/${p.id}/start`);
                    toast(`${r.enfileirados || 0} aulas enviadas para a fila de downloads!`);
                    fecharModal();
                    navegarPara("fila");
                };
            }

            const btnPasta = dialogEl.querySelector("#btn-modal-pasta");
            if (btnPasta) {
                btnPasta.onclick = async () => {
                    await api.post("/api/open-folder", { project_id: p.id });
                    toast("Pasta do curso aberta no Windows Explorer.");
                };
            }

            const btnLiberar = dialogEl.querySelector("#btn-modal-liberar");
            if (btnLiberar) {
                btnLiberar.onclick = async () => {
                    const previa = await api.post(`/api/projects/${p.id}/free-space`, {});
                    if (!previa.candidatos || !previa.candidatos.length) {
                        toast("Nenhuma aula verificada na nuvem para liberar.");
                        return;
                    }
                    const mb = (previa.bytes_total / 1048576).toFixed(0);
                    const ok = confirm(`Apagar ${previa.candidatos.length} arquivo(s) locais e liberar ${mb} MB?\nAs cópias estão 100% seguras na nuvem.`);
                    if (ok) {
                        await api.post(`/api/projects/${p.id}/free-space`, { confirmar: true });
                        toast(`Liberados ${mb} MB com segurança!`);
                        fecharModal();
                        montarBiblioteca(raiz);
                    }
                };
            }

            dialogEl.querySelectorAll("[data-retry-item]").forEach(btn => {
                btn.onclick = async () => {
                    btn.disabled = true;
                    await api.post(`/api/items/${btn.dataset.retryItem}/retry`);
                    btn.textContent = "na fila";
                    toast("Aula reenviada para a fila de download.");
                };
            });
        });
    } catch (e) {
        toast(`Erro ao carregar detalhes: ${e.message}`);
    }
}

export function abrirModalAdicionar(urlInicial = "") {
    const conteudo = `
        <span class="dialog-eyebrow">Expanda sua biblioteca</span>
        <h2>Adicionar novo curso</h2>
        <p>Cole o link de um canal, playlist ou vídeo do YouTube. "Ver vídeos" mostra o que tem lá antes de catalogar.</p>

        <form id="form-adicionar-curso" style="display: grid; gap: 16px; margin: 20px 0;">
            <label style="font-size: 12px; font-weight: 600;">
                Link do curso ou vídeo
                <input name="url" type="url" required value="${urlInicial}" placeholder="https://youtube.com/@canal/videos" style="width: 100%; padding: 10px; border: 1px solid var(--line); border-radius: 6px; margin-top: 6px;">
            </label>

            <div style="display: grid; grid-template-columns: 1.5fr 1fr; gap: 14px;">
                <label style="font-size: 12px; font-weight: 600;">
                    Nome do Módulo (opcional)
                    <input name="modulo" placeholder="Ex: Geral ou Módulo 01" style="width: 100%; padding: 10px; border: 1px solid var(--line); border-radius: 6px; margin-top: 6px;">
                </label>

                <label style="font-size: 12px; font-weight: 600;">
                    Categoria
                    <input name="categoria" placeholder="Ex: Cripto, Tecnologia" value="Tecnologia" style="width: 100%; padding: 10px; border: 1px solid var(--line); border-radius: 6px; margin-top: 6px;">
                </label>
            </div>

            <div class="dialog-actions" style="margin-top: 10px;">
                <button type="button" class="secondary" id="btn-catalogar-tudo">Catalogar tudo</button>
                <button type="submit" class="primary" id="btn-ver-videos">${icon("add", 14)} Ver vídeos</button>
            </div>
        </form>

        <div id="caixa-selecao"></div>
    `;

    modal(conteudo, (dialogEl) => {
        const form = dialogEl.querySelector("#form-adicionar-curso");
        const caixa = dialogEl.querySelector("#caixa-selecao");
        const btnVer = dialogEl.querySelector("#btn-ver-videos");
        const btnTudo = dialogEl.querySelector("#btn-catalogar-tudo");

        function dadosDoForm() {
            const f = new FormData(form);
            return {
                url: f.get("url"),
                modulo: f.get("modulo") || "Geral",
                categoria: f.get("categoria") || "Sem categoria"
            };
        }

        // O erro nunca fecha o modal: quem errou o link precisa dele aberto
        // para corrigir.
        function falhar(mensagem) {
            toast(`Falha ao adicionar: ${mensagem}`);
        }

        function concluir(r) {
            toast(`${r.nome}: ${r.criados || 0} vídeo(s) novo(s).`);
            fecharModal();
            montarBiblioteca(raiz);
        }

        async function comBotao(botao, rotulo, tarefa) {
            const original = botao.innerHTML;
            botao.disabled = true;
            botao.textContent = rotulo;
            try {
                await tarefa();
            } catch (erro) {
                falhar(erro.message);
            } finally {
                botao.disabled = false;
                botao.innerHTML = original;
            }
        }

        form.onsubmit = (e) => {
            e.preventDefault();
            comBotao(btnVer, "Consultando...", async () => {
                const dados = dadosDoForm();
                const previa = await buscarPrevia(dados.url, dados.modulo);
                // Link vazio mantem o formulario na tela, para corrigir a URL.
                // `hidden` sozinho nao bastaria: o form tem `display: grid`
                // inline, e estilo inline ganha do [hidden] do navegador.
                if (previa.itens.length) {
                    form.hidden = true;
                    form.style.display = "none";
                }
                montarSelecao(caixa, previa, {
                    dados,
                    aoConcluir: concluir,
                    aoFalhar: falhar
                });
            });
        };

        btnTudo.onclick = () =>
            comBotao(btnTudo, "Catalogando...", async () => {
                const r = await api.post("/api/resolve", dadosDoForm());
                concluir(r);
            });

        // Link entregue pela extensao: ja consulta, sem exigir mais um clique.
        if (urlInicial) form.requestSubmit();
    });
}

export function aplicarEventoBiblioteca(tipo, dados) {
    if (tipo === "item.estado" || tipo === "item.falhou") {
        // Se a tela biblioteca estiver visível, atualiza os dados
        if (raiz && !raiz.hidden) {
            montarBiblioteca(raiz);
        }
    }
}
