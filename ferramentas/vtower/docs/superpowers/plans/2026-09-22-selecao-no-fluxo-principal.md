# A seleção de vídeos no caminho principal — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Levar a seleção de vídeos de uma seção escondida em Preferências para o modal "Adicionar curso" da Biblioteca, e ensinar a extensão a entregar links do YouTube direto para essa tela.

**Architecture:** `montarSelecao` sai de `ajustes.js` e vira `web/js/selecao.js`, um módulo que não conhece a tela onde vive — reporta por callbacks. O modal da Biblioteca passa a consumi-lo. A extensão não raspa o DOM do YouTube: reconhece a página e abre o dashboard com `?adicionar=<url>`, deixando a extração com o yt-dlp, que já funciona.

**Tech Stack:** JavaScript ES modules sem framework, Python 3.13 + FastAPI, pytest, Playwright, extensão Chrome MV3.

## Global Constraints

- Comentários e mensagens de usuário em português. Código sem acentos em identificadores; texto de interface com acentos normais.
- Não reiniciar o servidor: há downloads da Hotmart em andamento. Mudança de front vale recarregando a página.
- Antes de começar, rodar `git status` — `biblioteca.js` e `ajustes.js` podem estar sendo editados por outro agente.
- Suíte completa: `.venv/Scripts/python.exe -m pytest -q -m "not rede and not rclone"` — 431 passando hoje.
- Testes de UI sozinhos: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q`
- Nenhum endereço de servidor fixo no código da extensão: sempre de `chrome.storage.local`, com `http://127.0.0.1:8765` como padrão.

---

### Task 1: Extrair `selecao.js`

Mover a seleção para um módulo próprio, sem mudar comportamento nenhum. Ao final desta tarefa a tela de Preferências funciona exatamente como antes e os sete testes de seleção continuam passando por lá.

**Files:**
- Create: `web/js/selecao.js`
- Modify: `web/js/ajustes.js` (remove `duracaoCurta` e `montarSelecao`, linhas 221-377; reescreve o handler do botão Ver vídeos, linhas 103-114)
- Test: `backend/tests/test_ui.py` (sem mudanças nesta tarefa — servem de rede de proteção)

**Interfaces:**
- Consumes: `api` e `duracao` de `web/js/api.js`
- Produces:
  - `buscarPrevia(url, modulo) -> Promise<{plataforma, projeto_nome, origem_url, itens[]}>`
  - `montarSelecao(destino, previa, opcoes) -> void`, onde `opcoes = { dados: {url, modulo, categoria, projeto}, aoConcluir: (resultado) => void, aoFalhar: (mensagem) => void }`

- [ ] **Step 1: Rodar os testes de UI para registrar a linha de base**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q`
Expected: `18 passed`

- [ ] **Step 2: Criar `web/js/selecao.js`**

```js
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

    filtros.append(busca, minutos);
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
```

- [ ] **Step 3: Apagar de `ajustes.js` o que virou módulo**

Remover as funções `duracaoCurta` (linhas 221-226) e `montarSelecao` (linhas 228 até o fim do arquivo). O `duracaoCurta` era cópia literal do `duracao` já exportado por `api.js` — some sem substituto.

- [ ] **Step 4: Trocar o import no topo de `ajustes.js`**

Linha 1, de:

```js
import { api } from "./api.js";
```

para:

```js
import { api } from "./api.js";
import { buscarPrevia, montarSelecao } from "./selecao.js";
```

- [ ] **Step 5: Reescrever o handler do botão Ver vídeos**

Substituir as linhas 103-114 de `ajustes.js` por:

```js
    botaoVer.addEventListener("click", () =>
        comBotao(botaoVer, "Consultando...", async () => {
            const dados = dadosDoForm();
            const previa = await buscarPrevia(dados.url, dados.modulo);
            montarSelecao(caixaSelecao, previa, {
                dados,
                aoConcluir: async (r) => {
                    avisar(secaoAdd, "ok", `${r.nome}: ${r.criados} vídeo(s) novo(s).`);
                    await montarAjustes(destino);
                },
                aoFalhar: (mensagem) => avisar(secaoAdd, "erro", mensagem)
            });
        })
    );
```

- [ ] **Step 6: Rodar os testes de UI**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q`
Expected: `18 passed` — os mesmos de antes. Nada mudou de comportamento; só de endereço.

- [ ] **Step 7: Commit**

```bash
git add web/js/selecao.js web/js/ajustes.js
git commit -m "refactor: extrair a selecao de videos para selecao.js" \
  -m "A selecao estava presa a tela de Preferencias: recebia a secao para pendurar avisos e um aoTerminar que remontava aquela tela. Agora reporta por callbacks e nao sabe onde vive, que e o que permite a Biblioteca usa-la." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 2: A seleção no modal da Biblioteca

**Files:**
- Modify: `web/js/biblioteca.js` (função `abrirModalAdicionar`, linhas 372-428)
- Test: `backend/tests/test_ui.py` (reapontar `_pedir_previa`, acrescentar um teste)

**Interfaces:**
- Consumes: `buscarPrevia`, `montarSelecao` de `web/js/selecao.js`
- Produces: `abrirModalAdicionar(urlInicial = "")` exportada de `web/js/biblioteca.js` — a Task 4 depende dessa assinatura

- [ ] **Step 1: Reapontar os testes de seleção para o modal**

Em `backend/tests/test_ui.py`, substituir a função `_pedir_previa` inteira por:

```python
def _pedir_previa(page, base, quantidade):
    """Abre o modal da Biblioteca, intercepta a previa e clica em Ver videos."""
    page.goto(base)
    page.wait_for_selector(".course-card")
    page.locator("#btn-abrir-adicionar").click()
    page.wait_for_selector("#form-adicionar-curso", state="attached")

    itens = _previa_falsa(page, quantidade)
    page.fill('#form-adicionar-curso input[name="url"]', "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()
    return itens
```

E em `test_adicionar_manda_so_os_marcados`, trocar o bloco de abertura — as quatro linhas que vão de `page.goto(base)` até `_previa_falsa(page, 5)` — por:

```python
    page.goto(base)
    page.wait_for_selector(".course-card")
    page.locator("#btn-abrir-adicionar").click()
    page.wait_for_selector("#form-adicionar-curso", state="attached")
    _previa_falsa(page, 5)
```

e, mais abaixo na mesma função, trocar:

```python
    page.fill("#campo-url", "https://youtube.com/@x/videos")
```

por:

```python
    page.fill('#form-adicionar-curso input[name="url"]', "https://youtube.com/@x/videos")
```

- [ ] **Step 2: Acrescentar o teste do Catalogar tudo**

No fim de `backend/tests/test_ui.py`:

```python
def test_catalogar_tudo_nao_manda_lista_de_itens(page, app_no_ar):
    """O atalho antigo continua existindo, e continua mandando a origem crua."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")
    page.locator("#btn-abrir-adicionar").click()
    page.wait_for_selector("#form-adicionar-curso", state="attached")

    enviados = []
    page.route(
        "**/api/resolve",
        lambda rota: (
            enviados.append(json.loads(rota.request.post_data)),
            rota.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(
                    {"id": 9, "nome": "Canal", "categoria": "X",
                     "criados": 3, "atualizados": 0, "removidos": 0}
                ),
            ),
        )[-1],
    )

    page.fill('#form-adicionar-curso input[name="url"]', "https://youtu.be/abc")
    page.get_by_role("button", name="Catalogar tudo").click()

    page.wait_for_function("() => true", timeout=2000)
    assert enviados, "o cliente nao chamou /api/resolve"
    assert "itens" not in enviados[0], "o atalho nao deve mandar selecao"
    assert enviados[0]["url"] == "https://youtu.be/abc"
```

- [ ] **Step 3: Acrescentar o teste do erro que não fecha o modal**

Ainda em `backend/tests/test_ui.py`:

```python
def test_previa_que_falha_mantem_o_modal_aberto(page, app_no_ar):
    """Quem errou o link precisa do formulario na tela para corrigir."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")
    page.locator("#btn-abrir-adicionar").click()
    page.wait_for_selector("#form-adicionar-curso", state="attached")

    page.route(
        "**/api/preview",
        lambda rota: rota.fulfill(
            status=502,
            content_type="application/json",
            body=json.dumps({"detail": "falhou ao ler a origem (network): sem rede"}),
        ),
    )

    page.fill('#form-adicionar-curso input[name="url"]', "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()

    page.wait_for_selector("#toast.show", timeout=5000)
    assert "sem rede" in page.locator("#toast").inner_text()
    # O formulario continua la, com o link digitado.
    assert page.locator("#form-adicionar-curso").is_visible()
    assert page.locator('#form-adicionar-curso input[name="url"]').input_value()
```

- [ ] **Step 4: Rodar os testes para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q`
Expected: FAIL — 9 falhas por timeout esperando `#form-adicionar-curso` ou o botão "Ver vídeos", que ainda não existem no modal.

- [ ] **Step 5: Importar a seleção em `biblioteca.js`**

Na linha 1-3 do arquivo, acrescentar ao bloco de imports:

```js
import { buscarPrevia, montarSelecao } from "./selecao.js";
```

- [ ] **Step 6: Reescrever `abrirModalAdicionar`**

Substituir a função inteira (linhas 372-428) por:

```js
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
                if (previa.itens.length) form.hidden = true;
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
    });
}
```

- [ ] **Step 7: Rodar os testes**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q`
Expected: `20 passed`

- [ ] **Step 8: Commit**

```bash
git add web/js/biblioteca.js backend/tests/test_ui.py
git commit -m "feat(web): a selecao de videos no modal da Biblioteca" \
  -m "Ver videos mostra o que existe no link antes de catalogar. Catalogar tudo continua existindo como atalho para video unico." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 3: Tirar a duplicata de Preferências

**Files:**
- Modify: `web/js/ajustes.js` (remove a seção "adicionar curso", linhas 48-124 após a Task 1)
- Test: `backend/tests/test_ui.py`

**Interfaces:**
- Consumes: nada novo
- Produces: `montarAjustes` deixa de importar `selecao.js`

- [ ] **Step 1: Escrever o teste que falha**

No fim de `backend/tests/test_ui.py`:

```python
def test_preferencias_nao_adicionam_mais_curso(page, app_no_ar):
    """Adicionar curso vive na Biblioteca. Preferencias e so configuracao."""
    base, _, _ = app_no_ar
    page.goto(base)
    _ir_para(page, "ajustes")
    page.wait_for_selector("#campo-concorrencia", state="attached")

    assert page.locator("#campo-url").count() == 0
    assert page.get_by_role("button", name="Ver vídeos").count() == 0
    assert page.get_by_role("button", name="Adicionar tudo").count() == 0
```

- [ ] **Step 2: Rodar para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q -k preferencias_nao_adicionam`
Expected: FAIL — `assert 1 == 0`, porque `#campo-url` ainda existe.

- [ ] **Step 3: Remover a seção de `ajustes.js`**

Apagar tudo entre o comentário `// ---- adicionar curso` e o comentário `// ---- preferencias`: a `secaoAdd`, o `formAdd`, os dois botões, a `caixaSelecao`, e as funções internas `dadosDoForm` e `comBotao` com seus dois listeners.

A função `campo` continua — as Preferências usam. A função `avisar` continua — a seção de Preferências usa.

- [ ] **Step 4: Remover o import que ficou órfão**

Linha 2 de `ajustes.js`, apagar:

```js
import { buscarPrevia, montarSelecao } from "./selecao.js";
```

- [ ] **Step 5: Rodar a suíte de UI inteira**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q`
Expected: `21 passed`

- [ ] **Step 6: Commit**

```bash
git add web/js/ajustes.js backend/tests/test_ui.py
git commit -m "refactor(web): adicionar curso sai de Preferencias" \
  -m "A mesma funcionalidade vivia em duas telas. Fica na Biblioteca, que e onde faz sentido; Preferencias volta a ser so configuracao." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 4: O parâmetro `?adicionar=`

**Files:**
- Modify: `web/js/app.js` (bloco de inicialização, linhas 155-158)
- Test: `backend/tests/test_ui.py`

**Interfaces:**
- Consumes: `abrirModalAdicionar(urlInicial)` de `web/js/biblioteca.js` (Task 2)
- Produces: a extensão (Task 5) depende do formato `?adicionar=<url codificada>`

- [ ] **Step 1: Escrever o teste que falha**

No fim de `backend/tests/test_ui.py`:

```python
def test_parametro_adicionar_abre_o_modal_com_a_previa(page, app_no_ar):
    """E como a extensao entrega um link do YouTube ao dashboard."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")
    _previa_falsa(page, 4)

    alvo = "https://youtube.com/@x/videos"
    page.goto(f"{base}/?adicionar={quote(alvo, safe='')}")

    page.wait_for_selector(".selecao-lista .video")
    assert page.locator(".video").count() == 4
    # O parametro sai da barra de enderecos: um F5 nao repete a acao.
    assert "adicionar=" not in page.url
```

E acrescentar ao topo do arquivo, junto dos outros imports:

```python
from urllib.parse import quote
```

- [ ] **Step 2: Rodar para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q -k parametro_adicionar`
Expected: FAIL — timeout esperando `.selecao-lista .video`; nada lê o parâmetro ainda.

- [ ] **Step 3: Exportar o modal em `biblioteca.js`**

Confirmar que a Task 2 deixou `export function abrirModalAdicionar`. Se estiver sem o `export`, acrescentar.

- [ ] **Step 4: Importar no `app.js`**

Linha 2, trocar:

```js
import { montarBiblioteca, aplicarEventoBiblioteca } from "./biblioteca.js";
```

por:

```js
import { montarBiblioteca, aplicarEventoBiblioteca, abrirModalAdicionar } from "./biblioteca.js";
```

- [ ] **Step 5: Ler o parâmetro na inicialização**

Substituir as linhas 155-158 de `app.js` por:

```js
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
```

- [ ] **Step 6: Disparar a prévia sozinha quando o link já vem pronto**

Em `web/js/biblioteca.js`, no fim do callback de `modal(...)` dentro de `abrirModalAdicionar`, depois de `btnTudo.onclick = ...`, acrescentar:

```js
        // Link entregue pela extensao: ja consulta, sem exigir mais um clique.
        if (urlInicial) form.requestSubmit();
```

- [ ] **Step 7: Rodar a suíte de UI**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q`
Expected: `22 passed`

- [ ] **Step 8: Commit**

```bash
git add web/js/app.js web/js/biblioteca.js backend/tests/test_ui.py
git commit -m "feat(web): ?adicionar= abre o modal ja na previa" \
  -m "E o ponto de entrada que a extensao usa para entregar um link do YouTube sem copiar e colar. O parametro sai da URL depois de lido." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 5: A extensão reconhece YouTube

**Files:**
- Modify: `extension/popup.html` (acrescenta um botão)
- Modify: `extension/popup.js` (desvio de YouTube antes da coleta de DOM)
- Test: `backend/tests/test_extensao.py`

**Interfaces:**
- Consumes: o formato `?adicionar=<url codificada>` da Task 4; `chrome.storage.local` com as chaves `servidor` e `token`, já usadas por `background.js`
- Produces: nada que outra tarefa consuma

- [ ] **Step 1: Escrever os testes de contrato que falham**

`backend/tests/test_extensao.py` não executa JavaScript — ele lê o manifesto e procura padrões no fonte. Os testes novos seguem essa mesma forma. Acrescentar no fim do arquivo:

```python
def test_popup_reconhece_os_dominios_do_youtube():
    """A deteccao mora no popup, nao no backend."""
    fonte = (EXT / "popup.js").read_text(encoding="utf-8")
    for dominio in ("youtube.com", "m.youtube.com", "youtu.be"):
        assert dominio in fonte, f"popup.js nao reconhece {dominio}"


def test_popup_monta_o_link_de_adicionar_a_partir_do_servidor_configurado():
    """Sem endereco fixo no codigo: o servidor vem do storage."""
    fonte = (EXT / "popup.js").read_text(encoding="utf-8")
    assert "adicionar=" in fonte
    assert "encodeURIComponent" in fonte
    assert 'chrome.storage.local.get' in fonte
    # O unico endereco literal aceito e o padrao de fallback.
    literais = re.findall(r'https?://(?!127\.0\.0\.1)[\w.-]+', fonte)
    assert not literais, f"endereco fixo no codigo: {literais}"


def test_popup_tem_o_botao_do_youtube():
    marcado = (EXT / "popup.html").read_text(encoding="utf-8")
    assert 'id="youtube"' in marcado
```

- [ ] **Step 2: Rodar para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_extensao.py -q`
Expected: FAIL — 3 falhas; `popup.js` ainda não fala de YouTube.

- [ ] **Step 3: Acrescentar o botão em `popup.html`**

Depois da linha do botão `baixar`, acrescentar:

```html
<button id="youtube" hidden>Ver vídeos no vTower</button>
```

- [ ] **Step 4: Acrescentar a detecção em `popup.js`**

Logo depois da função `abaAtual` (linha 20), acrescentar:

```js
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
```

- [ ] **Step 5: Desviar antes da coleta de DOM**

Dentro do bloco `(async () => { ... })()`, logo depois do `if` que barra `chrome://` e `edge://` (linha 49), acrescentar:

```js
    // O YouTube nao se raspa: a pagina so tem os videos que voce rolou, e a
    // marcacao muda sem aviso. Quem lista e o vTower, pelo yt-dlp. Aqui so
    // entregamos o link.
    if (ehYoutube(aba.url)) {
        curso.textContent = aba.title || "Página do YouTube";
        rodape.textContent = "O vTower abre a lista para você escolher os vídeos.";
        botao.hidden = true;
        categoria.hidden = true;
        document.querySelector('label[for="categoria"]').hidden = true;
        youtube.hidden = false;
        return;
    }
```

- [ ] **Step 6: Acrescentar o clique do botão**

No fim de `popup.js`:

```js
youtube.addEventListener("click", async () => {
    const aba = await abaAtual();
    const { servidor } = await chrome.storage.local.get("servidor");
    const base = (servidor || "http://127.0.0.1:8765").replace(/\/+$/, "");
    await chrome.tabs.create({ url: `${base}/?adicionar=${encodeURIComponent(aba.url)}` });
    window.close();
});
```

- [ ] **Step 7: Rodar os testes da extensão**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_extensao.py -q`
Expected: todos passando.

- [ ] **Step 8: Commit**

```bash
git add extension/popup.html extension/popup.js backend/tests/test_extensao.py
git commit -m "feat(extension): reconhecer YouTube e entregar o link ao vTower" \
  -m "Raspar a pagina do YouTube daria a lista incompleta: so os videos ja rolados, com duracao escondida em aria-label. A extensao entrega a URL e o dashboard extrai pelo yt-dlp, completo e ja testado." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 6: A mensagem desatualizada da Hotmart

**Files:**
- Modify: `backend/vtower/extrator.py:29-34`
- Test: `backend/tests/test_extrator.py`

**Interfaces:**
- Consumes: nada
- Produces: nada

- [ ] **Step 1: Escrever o teste que falha**

No fim de `backend/tests/test_extrator.py`:

```python
def test_mensagem_da_hotmart_manda_usar_a_extensao():
    """A extensao existe desde a Fase 4. A mensagem dizia que nao."""
    from vtower.extrator import PLATAFORMAS_COM_EXTENSAO

    recado = PLATAFORMAS_COM_EXTENSAO["hotmart"]
    assert "extensao" in recado.lower() or "extensão" in recado.lower()
    assert "nao existe" not in recado.lower()
    assert "não existe" not in recado.lower()
```

- [ ] **Step 2: Rodar para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_extrator.py -q -k mensagem_da_hotmart`
Expected: FAIL — `assert "nao existe" not in ...`

- [ ] **Step 3: Corrigir o texto**

Em `backend/vtower/extrator.py`, trocar o bloco das linhas 29-34 por:

```python
PLATAFORMAS_COM_EXTENSAO = {
    "hotmart": (
        "cursos da Hotmart entram pela extensao do navegador: abra o curso, "
        "deixe a lista de aulas carregar e clique em Enviar curso. Links do "
        "YouTube e de sites publicos podem ser colados aqui normalmente."
    ),
}
```

- [ ] **Step 4: Rodar a suíte inteira**

Run: `.venv/Scripts/python.exe -m pytest -q -m "not rede and not rclone"`
Expected: `439 passed`

A conta, para conferir se algo se perdeu pelo caminho: 431 hoje (413 fora da UI mais 18 de UI). A UI ganha quatro — Catalogar tudo e prévia que falha na Task 2, Preferências sem adicionar na Task 3, `?adicionar=` na Task 4 — chegando a 22. Fora da UI entram três da extensão na Task 5 e um da mensagem aqui, chegando a 417. Somando, 439.

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/extrator.py backend/tests/test_extrator.py
git commit -m "fix: a mensagem da Hotmart dizia que a extensao nao existe" \
  -m "Texto da Fase 4, quando ela ainda era um plano. Hoje e o que baixa a Hotmart, e os dois botoes do modal passam por esse caminho." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Verificação final

- [ ] `.venv/Scripts/python.exe -m pytest -q -m "not rede and not rclone"` — tudo verde
- [ ] Recarregar `http://127.0.0.1:8765` no navegador e conferir à mão: Biblioteca → Adicionar curso → colar um link de canal → Ver vídeos → filtrar → Adicionar N
- [ ] Conferir que Preferências não tem mais formulário de adicionar
- [ ] Recarregar a extensão em `chrome://extensions`, abrir um canal do YouTube e clicar em Ver vídeos no vTower
- [ ] Confirmar que os downloads da Hotmart seguem correndo: `curl -s http://127.0.0.1:8765/api/health`
