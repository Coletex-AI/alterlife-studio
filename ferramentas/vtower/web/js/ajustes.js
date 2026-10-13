import { api } from "./api.js";

function campo(chave, rotulo, valor, tipo = "text") {
    const bloco = document.createElement("div");
    bloco.className = "campo";

    const label = document.createElement("label");
    label.textContent = rotulo;
    label.htmlFor = `campo-${chave}`;

    const input = document.createElement("input");
    input.id = `campo-${chave}`;
    input.name = chave;
    input.type = tipo;
    input.value = valor ?? "";

    bloco.append(label, input);
    return bloco;
}

function avisar(destino, tom, texto) {
    destino.querySelector(".aviso[data-papel='resposta']")?.remove();
    const el = document.createElement("div");
    el.className = "aviso";
    el.dataset.tom = tom;
    el.dataset.papel = "resposta";
    el.textContent = texto;
    destino.append(el);
}

export async function montarAjustes(destino) {
    const [saude, settings] = await Promise.all([
        api.get("/api/health"),
        api.get("/api/settings")
    ]);
    destino.replaceChildren();

    const heading = document.createElement("div");
    heading.className = "page-heading";
    heading.innerHTML = `
        <div>
            <h1>Seu espaço, suas preferências.</h1>
            <p>Configure caminhos locais, credenciais de nuvem e concorrência de downloads do vTower.</p>
        </div>
    `;
    destino.append(heading);

    // --------------------------------------------------------- preferencias
    const secaoCfg = document.createElement("section");
    secaoCfg.className = "secao";
    const tituloCfg = document.createElement("h3");
    tituloCfg.textContent = "Preferências";
    secaoCfg.append(tituloCfg);

    const formCfg = document.createElement("form");
    formCfg.className = "form";
    formCfg.append(
        campo("raiz_local", "Pasta dos vídeos", settings.raiz_local),
        campo("rclone_remote", "Remote do rclone", settings.rclone_remote),
        campo("rclone_prefixo", "Pasta na nuvem", settings.rclone_prefixo),
        campo("concorrencia", "Downloads simultâneos", settings.concorrencia, "number"),
        campo("formato_preferido", "Formato do yt-dlp", settings.formato_preferido)
    );

    const dica = document.createElement("p");
    dica.className = "dica";
    dica.textContent =
        "Dois downloads simultâneos se parecem com uso humano. Muito acima disso, " +
        "a plataforma passa a ver um raspador.";
    formCfg.append(dica);

    const botaoCfg = document.createElement("button");
    botaoCfg.className = "botao";
    botaoCfg.type = "submit";
    botaoCfg.textContent = "Salvar";
    formCfg.append(botaoCfg);

    formCfg.addEventListener("submit", async (e) => {
        e.preventDefault();
        const dados = Object.fromEntries(new FormData(formCfg));
        dados.concorrencia = Number(dados.concorrencia);
        try {
            await api.put("/api/settings", dados);
            avisar(secaoCfg, "ok", "Preferências salvas.");
        } catch (erro) {
            avisar(secaoCfg, "erro", erro.message);
        }
    });
    secaoCfg.append(formCfg);
    destino.append(secaoCfg);

    // --------------------------------------------------------------- token
    // Nao vem da API: `GET /api/settings` nunca devolve o token, de proposito.
    // Ele ja esta nesta pagina porque o servidor o injetou no HTML.
    const secaoToken = document.createElement("section");
    secaoToken.className = "secao";
    const tituloToken = document.createElement("h3");
    tituloToken.textContent = "Token da extensão";
    secaoToken.append(tituloToken);

    const campoToken = campo("api_token", "Cole isto nas opções da extensão", window.VTOWER_TOKEN);
    const entrada = campoToken.querySelector("input");
    entrada.readOnly = true;
    entrada.addEventListener("focus", () => entrada.select());

    const copiar = document.createElement("button");
    copiar.className = "botao";
    copiar.textContent = "Copiar";
    copiar.addEventListener("click", async () => {
        await navigator.clipboard.writeText(window.VTOWER_TOKEN);
        copiar.textContent = "Copiado";
        setTimeout(() => (copiar.textContent = "Copiar"), 1500);
    });

    const dicaToken = document.createElement("p");
    dicaToken.className = "dica";
    dicaToken.textContent =
        "Este token autoriza quem fala com o vTower. Ele fica nesta máquina e " +
        "não precisa ser compartilhado com ninguém.";

    secaoToken.append(campoToken, copiar, dicaToken);
    destino.append(secaoToken);

    // ----------------------------------------------------------- ferramentas
    const secaoDep = document.createElement("section");
    secaoDep.className = "secao";
    const tituloDep = document.createElement("h3");
    tituloDep.textContent = "Ferramentas";
    secaoDep.append(tituloDep);

    for (const [nome, presente] of Object.entries(saude.dependencias)) {
        const linha = document.createElement("div");
        linha.className = "aviso";
        linha.dataset.tom = presente ? "ok" : "erro";
        linha.textContent = presente
            ? `${nome} encontrado`
            : `${nome} não está no PATH — instale antes de usar`;
        secaoDep.append(linha);
    }
    destino.append(secaoDep);
}
