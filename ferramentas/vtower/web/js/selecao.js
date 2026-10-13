// A tela de escolher quais videos entram no catalogo.
//
// Este modulo nao sabe em que tela vive. Quem chama recebe o resultado por
// `aoConcluir` e o erro por `aoFalhar`, e decide se aquilo vira um toast, um
// aviso na secao ou outra coisa. E o que permite a mesma peca servir ao modal
// da Biblioteca e a qualquer outro lugar.

import { api, duracao } from "./api.js";

/** Consulta a origem sem gravar nada. */
export async function buscarPrevia(url, modulo) {
    return api.post("/api/preview", { url, modulo: modulo || "Geral" });
}

/** Lista os videos da previa e deixa escolher quais entram no catalogo. */
export function montarSelecao(destino, previa, opcoes = {}) {
    const dados = opcoes.dados || {};
    const aoConcluir = opcoes.aoConcluir || (() => {});
    const aoFalhar = opcoes.aoFalhar || (() => {});

    destino.replaceChildren();

    if (!previa.itens.length) {
        const vazio = document.createElement("div");
        vazio.className = "vazio";
        vazio.textContent = "Este link não tem vídeos.";
        destino.append(vazio);
        return;
    }

    const caixa = document.createElement("div");
    caixa.className = "selecao";

    // ------------------------------------------------------------- topo
    const topo = document.createElement("div");
    topo.className = "selecao-topo";

    const nome = document.createElement("span");
    nome.className = "selecao-titulo";
    nome.textContent = previa.projeto_nome;

    const contagem = document.createElement("span");
    contagem.className = "selecao-contagem";

    topo.append(nome, contagem);
    caixa.append(topo);

    // ---------------------------------------------------------- filtros
    const filtros = document.createElement("div");
    filtros.className = "selecao-filtros";

    const busca = document.createElement("input");
    busca.type = "search";
    busca.placeholder = "Filtrar por título";

    const minutos = document.createElement("input");
    minutos.type = "number";
    minutos.min = "0";
    minutos.placeholder = "min. min";
    minutos.title = "Esconde vídeos mais curtos que isto, em minutos";

    // Vale para o projeto inteiro, nao so para este lote: quem pergunta e o
    // download, olhando o projeto do item.
    const qualidade = document.createElement("select");
    qualidade.className = "selecao-qualidade";
    qualidade.title = "Qualidade dos downloads deste curso";
    for (const [valor, rotulo] of [
        ["", "Padrão"],
        ["1080p", "1080p"],
        ["720p", "720p"],
        ["480p", "480p"],
        ["audio", "Só áudio"]
    ]) {
        const opcao = document.createElement("option");
        opcao.value = valor;
        opcao.textContent = rotulo;
        qualidade.append(opcao);
    }

    filtros.append(busca, minutos, qualidade);
    caixa.append(filtros);

    // ------------------------------------------------------------ lista
    const lista = document.createElement("div");
    lista.className = "selecao-lista";

    const linhas = previa.itens.map((item) => {
        const linha = document.createElement("label");
        linha.className = "video";

        const marca = document.createElement("input");
        marca.type = "checkbox";
        marca.checked = true;

        const ordem = document.createElement("span");
        ordem.className = "video-ordem";
        ordem.textContent = String(item.ordem).padStart(2, "0");

        const titulo = document.createElement("span");
        titulo.className = "video-titulo";
        titulo.textContent = item.titulo;

        const dur = document.createElement("span");
        dur.className = "video-duracao";
        dur.textContent = duracao(item.duracao_s);

        linha.append(marca, ordem, titulo, dur);
        lista.append(linha);
        return { linha, marca, item };
    });

    caixa.append(lista);

    // ----------------------------------------------------------- rodape
    const rodape = document.createElement("div");
    rodape.className = "selecao-rodape";

    const alternar = document.createElement("button");
    alternar.className = "botao";
    alternar.type = "button";

    const confirmar = document.createElement("button");
    confirmar.className = "botao botao-largo";
    confirmar.type = "button";

    rodape.append(alternar, confirmar);
    caixa.append(rodape);
    destino.append(caixa);

    // ---------------------------------------------------------- estado
    const visiveis = () => linhas.filter((l) => !l.linha.hidden);
    const escolhidos = () => visiveis().filter((l) => l.marca.checked);

    function atualizar() {
        const n = escolhidos().length;
        const total = visiveis().length;
        contagem.textContent = `${n} de ${total} selecionado(s)`;
        confirmar.textContent = n ? `Adicionar ${n}` : "Nada selecionado";
        confirmar.disabled = n === 0;
        alternar.textContent = n === total ? "Desmarcar todos" : "Marcar todos";
    }

    function filtrar() {
        const termo = busca.value.trim().toLowerCase();
        const minimo = Number(minutos.value || 0) * 60;
        for (const { linha, item } of linhas) {
            const casaTexto = !termo || item.titulo.toLowerCase().includes(termo);
            const casaDuracao = !minimo || (item.duracao_s || 0) >= minimo;
            linha.hidden = !(casaTexto && casaDuracao);
        }
        atualizar();
    }

    busca.addEventListener("input", filtrar);
    minutos.addEventListener("input", filtrar);
    for (const { marca } of linhas) marca.addEventListener("change", atualizar);

    alternar.addEventListener("click", () => {
        const marcar = escolhidos().length !== visiveis().length;
        for (const { marca } of visiveis()) marca.checked = marcar;
        atualizar();
    });

    confirmar.addEventListener("click", async () => {
        const itens = escolhidos().map(({ item }) => item);
        confirmar.disabled = true;
        confirmar.textContent = "Adicionando...";
        try {
            const r = await api.post("/api/resolve", {
                url: dados.url,
                categoria: dados.categoria,
                projeto: dados.projeto || previa.projeto_nome,
                modulo: dados.modulo,
                qualidade: qualidade.value,
                itens
            });
            aoConcluir(r);
        } catch (erro) {
            aoFalhar(erro.message);
            confirmar.disabled = false;
            atualizar();
        }
    });

    atualizar();
}
