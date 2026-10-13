# vTower — Seleção de vídeos Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Colar o link de um canal ou playlist, ver a lista de vídeos com título e duração, marcar os que interessam, e só esses entrarem no catálogo.

**Architecture:** Uma rota nova de leitura (`POST /api/preview`) devolve o que existe no link sem gravar nada. A rota de gravação (`POST /api/resolve`) passa a aceitar a lista já escolhida, e quando ela vem, não consulta a origem de novo. Os filtros — texto, duração, quantidade — são inteiramente do cliente, porque ele já tem a lista completa em mãos.

**Tech Stack:** FastAPI, JavaScript ES modules, pytest.

## Global Constraints

- Português em todo texto visível.
- Sem build step, sem framework. O que já vale para `web/` continua valendo.
- Toda rota de escrita exige `Authorization: Bearer`.
- `POST /api/preview` **não grava nada.** Se gravar, deixou de ser prévia.
- Nenhum `git remote`, nenhum `git push`.

## Por que duas rotas, e não uma

Poderia haver só `/api/resolve` com um parâmetro "não salve ainda". Mas aí uma rota faria duas coisas conforme o humor do parâmetro, e o nome mentiria metade das vezes.

Separar deixa a diferença no lugar certo: uma lê, a outra grava. Também evita consultar o YouTube duas vezes — a prévia devolve os itens completos, e o cliente manda de volta os escolhidos.

---

### Task 1: Prévia e ingestão seletiva

**Files:**
- Modify: `backend/vtower/api/app.py`
- Test: `backend/tests/test_preview.py`

**Interfaces:**
- `POST /api/preview` — corpo `{url, modulo?}` → `{plataforma, projeto_nome, origem_url, itens: [{ordem, titulo, url, duracao_s}]}`
- `POST /api/resolve` — ganha `itens?`. Quando presente, ingere exatamente esses e **não** consulta a origem.

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_preview.py`:

```python
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.api.app import criar_app
from vtower.credentials import CredentialStore
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.models import Base, Item
from vtower.settings_store import salvar_settings

TOKEN = "token-de-teste"


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


PLAYLIST = {
    "_type": "playlist",
    "title": "Blender Fundamentals",
    "webpage_url": "https://www.youtube.com/playlist?list=PL1",
    "entries": [
        {"title": "First Steps", "url": "https://youtu.be/a", "duration": 59},
        {"title": "Viewport Navigation", "url": "https://youtu.be/b", "duration": 222},
        {"title": "Interface Overview", "url": "https://youtu.be/c", "duration": 673},
    ],
}


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    @contextmanager
    def ydl_falso(opts):
        class Fake:
            def extract_info(self, url, download=False):
                ydl_falso.chamadas += 1
                return PLAYLIST

        yield Fake()

    ydl_falso.chamadas = 0
    monkeypatch.setattr("vtower.extrator._ydl_real", ydl_falso)

    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    cliente = TestClient(
        criar_app(Sessao, fila=fila, broker=broker, credenciais=CredentialStore())
    )
    yield cliente, Sessao, ydl_falso
    fila.parar(timeout=5)


# ------------------------------------------------------------------ previa


def test_preview_lista_os_videos(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/preview", headers=auth(), json={"url": "https://x/pl"})

    assert r.status_code == 200
    corpo = r.json()
    assert corpo["projeto_nome"] == "Blender Fundamentals"
    assert len(corpo["itens"]) == 3
    assert corpo["itens"][0]["titulo"] == "First Steps"
    assert corpo["itens"][0]["duracao_s"] == 59
    assert corpo["itens"][0]["url"] == "https://youtu.be/a"


def test_preview_nao_grava_nada(ambiente):
    """Se gravar, deixou de ser previa."""
    cliente, Sessao, _ = ambiente
    cliente.post("/api/preview", headers=auth(), json={"url": "https://x/pl"})

    with Sessao() as s:
        assert s.query(Item).count() == 0


def test_preview_sem_url_e_400(ambiente):
    cliente, _, _ = ambiente
    assert cliente.post("/api/preview", headers=auth(), json={}).status_code == 400


def test_preview_sem_token_e_401(ambiente):
    cliente, _, _ = ambiente
    assert cliente.post("/api/preview", json={"url": "https://x/pl"}).status_code == 401


def test_preview_com_origem_ruim_e_502(ambiente, monkeypatch):
    @contextmanager
    def ydl_ruim(opts):
        class Fake:
            def extract_info(self, url, download=False):
                raise Exception("HTTP Error 403: Forbidden")

        yield Fake()

    monkeypatch.setattr("vtower.extrator._ydl_real", ydl_ruim)
    cliente, _, _ = ambiente
    r = cliente.post("/api/preview", headers=auth(), json={"url": "https://x/pl"})
    assert r.status_code == 502


# -------------------------------------------------------- ingestao seletiva


def test_resolve_com_itens_grava_so_os_escolhidos(ambiente):
    cliente, Sessao, _ = ambiente
    r = cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            "url": "https://x/pl",
            "categoria": "Blender",
            "projeto": "Fundamentos",
            "itens": [
                {"titulo": "First Steps", "url": "https://youtu.be/a", "duracao_s": 59},
                {"titulo": "Interface Overview", "url": "https://youtu.be/c", "duracao_s": 673},
            ],
        },
    )

    assert r.status_code == 200
    assert r.json()["criados"] == 2

    with Sessao() as s:
        titulos = [i.titulo for i in s.query(Item).order_by(Item.ordem).all()]
    assert titulos == ["First Steps", "Interface Overview"]


def test_resolve_com_itens_nao_consulta_a_origem(ambiente):
    """A previa ja pagou essa consulta; repetir seria desperdicio."""
    cliente, _, ydl = ambiente
    antes = ydl.chamadas

    cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            "url": "https://x/pl",
            "itens": [{"titulo": "A", "url": "https://youtu.be/a"}],
        },
    )
    assert ydl.chamadas == antes


def test_itens_recebem_ordem_sequencial(ambiente):
    cliente, Sessao, _ = ambiente
    cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            "url": "https://x/pl",
            "itens": [
                {"titulo": "C", "url": "https://youtu.be/c"},
                {"titulo": "A", "url": "https://youtu.be/a"},
            ],
        },
    )
    with Sessao() as s:
        assert [(i.ordem, i.titulo) for i in s.query(Item).order_by(Item.ordem)] == [
            (1, "C"),
            (2, "A"),
        ]


def test_itens_vazio_e_400(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/resolve", headers=auth(), json={"url": "https://x/pl", "itens": []})
    assert r.status_code == 400
    assert "nenhum" in r.json()["detail"].lower()


def test_item_sem_url_e_ignorado(ambiente):
    cliente, Sessao, _ = ambiente
    r = cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            "url": "https://x/pl",
            "itens": [
                {"titulo": "Bom", "url": "https://youtu.be/a"},
                {"titulo": "Sem url"},
            ],
        },
    )
    assert r.json()["criados"] == 1


def test_resolve_sem_itens_continua_trazendo_tudo(ambiente):
    """O comportamento antigo nao pode ter mudado."""
    cliente, Sessao, _ = ambiente
    r = cliente.post("/api/resolve", headers=auth(), json={"url": "https://x/pl"})
    assert r.json()["criados"] == 3


def test_reenviar_a_mesma_selecao_nao_duplica(ambiente):
    cliente, Sessao, _ = ambiente
    corpo = {
        "url": "https://x/pl",
        "projeto": "Fundamentos",
        "itens": [{"titulo": "A", "url": "https://youtu.be/a"}],
    }
    cliente.post("/api/resolve", headers=auth(), json=corpo)
    r = cliente.post("/api/resolve", headers=auth(), json=corpo)
    assert r.json()["criados"] == 0


def test_acrescentar_videos_depois_soma_ao_projeto(ambiente):
    """Selecionar mais videos do mesmo canal aumenta o projeto existente."""
    cliente, Sessao, _ = ambiente
    base = {"url": "https://x/pl", "projeto": "Fundamentos"}

    cliente.post("/api/resolve", headers=auth(),
                 json={**base, "itens": [{"titulo": "A", "url": "https://youtu.be/a"}]})
    r = cliente.post("/api/resolve", headers=auth(),
                     json={**base, "itens": [
                         {"titulo": "A", "url": "https://youtu.be/a"},
                         {"titulo": "B", "url": "https://youtu.be/b"},
                     ]})

    assert r.json()["criados"] == 1
    with Sessao() as s:
        assert s.query(Item).count() == 2
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_preview.py`
Esperado: FAIL com 404 em `/api/preview`.

- [ ] **Step 3: Acrescentar a rota de prévia em `backend/vtower/api/app.py`**

Logo antes da rota `/api/resolve`:

```python
    @app.post("/api/preview", dependencies=protegido)
    def preview(corpo: dict = Body(default={})) -> dict:
        """Mostra o que existe no link, sem gravar nada.

        `def` e nao `async def`: `extrair_arvore` vai a rede e bloqueia, e
        handler sincrono roda em threadpool — um canal grande nao congela o
        SSE de quem esta olhando a fila.
        """
        url = str(corpo.get("url", "")).strip()
        if not url:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "informe a url")

        try:
            arvore = extrair_arvore(url, modulo=str(corpo.get("modulo") or "Geral"))
        except FalhaDownload as falha:
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY,
                f"falhou ao ler a origem ({falha.kind}): {falha.mensagem}",
            ) from falha

        return {
            "plataforma": arvore.plataforma,
            "projeto_nome": arvore.projeto_nome,
            "origem_url": arvore.origem_url,
            "itens": [
                {
                    "ordem": a.ordem,
                    "titulo": a.titulo,
                    "url": a.url,
                    "duracao_s": a.duracao_s,
                }
                for m in arvore.modulos
                for a in m.aulas
            ],
        }
```

- [ ] **Step 4: Fazer `/api/resolve` aceitar a seleção**

Substituir o começo da função `resolve` — o trecho que vai da validação da URL até a construção da árvore — por:

```python
    @app.post("/api/resolve", dependencies=protegido)
    def resolve(corpo: dict = Body(default={})) -> dict:
        url = str(corpo.get("url", "")).strip()
        if not url:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "informe a url")

        modulo = str(corpo.get("modulo") or "Geral")
        escolhidos = corpo.get("itens")

        if escolhidos is None:
            # Sem selecao: traz tudo o que a origem tiver.
            try:
                arvore = extrair_arvore(url, modulo=modulo)
            except FalhaDownload as falha:
                raise HTTPException(
                    status.HTTP_502_BAD_GATEWAY,
                    f"falhou ao ler a origem ({falha.kind}): {falha.mensagem}",
                ) from falha
        else:
            # Com selecao: a previa ja consultou a origem, entao nao
            # consultamos de novo. Os itens vem prontos do cliente.
            aulas = tuple(
                AulaCapturada(
                    ordem=i + 1,
                    titulo=str(item.get("titulo") or f"Video {i + 1}"),
                    url=str(item["url"]),
                    duracao_s=item.get("duracao_s"),
                )
                for i, item in enumerate(
                    [x for x in escolhidos if isinstance(x, dict) and x.get("url")]
                )
            )
            if not aulas:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST, "nenhum video selecionado"
                )
            arvore = ArvoreCapturada(
                plataforma=plataforma_de(url),
                projeto_nome=str(corpo.get("projeto") or url),
                origem_url=url,
                modulos=(ModuloCapturado(ordem=1, nome=modulo, aulas=aulas),),
            )

        if corpo.get("projeto"):
            arvore = dataclasses.replace(arvore, projeto_nome=str(corpo["projeto"]))
```

O resto da função — a ingestão e a resposta — fica como está.

- [ ] **Step 5: Ajustar os imports**

```python
from vtower.captura import ArvoreCapturada, AulaCapturada, ModuloCapturado
from vtower.extrator import extrair_arvore, plataforma_de
```

- [ ] **Step 6: Rodar os testes**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_preview.py -v`
Esperado: todos passam.

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam — em especial `test_api_fila.py`, que cobre o `/api/resolve` antigo.

- [ ] **Step 7: Commit**

```bash
git add backend/
git commit -m "feat: previa de canal e ingestao seletiva" \
  -m "Duas rotas em vez de uma com parametro de humor: /api/preview le, /api/resolve grava" \
  -m "Com itens escolhidos, a origem nao e consultada de novo: a previa ja pagou essa consulta" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 2: A tela de seleção

**Files:**
- Modify: `web/js/ajustes.js`
- Modify: `web/css/componentes.css`

A seção "Adicionar curso" ganha um segundo botão, **Ver vídeos**, que abre a lista. Marcar tudo, filtrar por texto e por duração mínima acontecem no cliente — a lista inteira já está na memória do navegador.

O botão **Adicionar** direto continua existindo para quem só quer colar um link de vídeo único e seguir a vida.

- [ ] **Step 1: Acrescentar os estilos ao final de `web/css/componentes.css`**

```css
/* ------------------------------------------------------- selecao */

.selecao {
    margin-top: var(--px-4);
    border: var(--linha-fina);
    border-radius: var(--raio);
    overflow: hidden;
}

.selecao-topo {
    display: flex;
    align-items: center;
    gap: var(--px-3);
    flex-wrap: wrap;
    padding: var(--px-3) var(--px-4);
    background: var(--surface);
}

.selecao-titulo {
    font-weight: 500;
}

.selecao-contagem {
    font-family: var(--fonte-dado);
    font-size: 12px;
    color: var(--muted);
}

.selecao-filtros {
    display: flex;
    gap: var(--px-2);
    flex-wrap: wrap;
    padding: var(--px-2) var(--px-4);
    border-top: var(--linha-fina);
    background: color-mix(in srgb, var(--surface) 55%, transparent);
}

.selecao-filtros input {
    margin: 0;
    padding: var(--px-1) var(--px-2);
    font-size: 12px;
}

.selecao-filtros input[type="search"] {
    flex: 1;
    min-width: 140px;
}

.selecao-filtros input[type="number"] {
    width: 5.5rem;
}

.selecao-lista {
    max-height: 340px;
    overflow-y: auto;
}

.video {
    display: grid;
    grid-template-columns: 1.4rem 2.4rem 1fr 4rem;
    align-items: center;
    gap: var(--px-2);
    padding: var(--px-1) var(--px-4);
    border-top: 1px solid color-mix(in srgb, var(--line) 45%, transparent);
    cursor: pointer;
}

.video:hover {
    background: color-mix(in srgb, var(--surface) 55%, transparent);
}

.video[hidden] {
    display: none;
}

.video input {
    margin: 0;
    width: auto;
    accent-color: var(--aqui);
    cursor: pointer;
}

.video-ordem,
.video-duracao {
    font-family: var(--fonte-dado);
    font-size: 12px;
    color: var(--muted);
}

.video-duracao {
    text-align: right;
}

.video-titulo {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.selecao-rodape {
    display: flex;
    gap: var(--px-2);
    padding: var(--px-3) var(--px-4);
    border-top: var(--linha-fina);
    background: var(--surface);
}

.selecao-rodape .botao {
    margin: 0;
}

.botao-largo {
    flex: 1;
}

.linha-botoes {
    display: flex;
    gap: var(--px-2);
}

.linha-botoes .botao {
    margin-top: var(--px-1);
}
```

- [ ] **Step 2: Reescrever a seção "Adicionar curso" em `web/js/ajustes.js`**

Substituir o bloco inteiro que vai de `// ---- adicionar curso` até `destino.append(secaoAdd);` por:

```javascript
    // ---------------------------------------------------- adicionar curso
    const secaoAdd = document.createElement("section");
    secaoAdd.className = "secao";
    const tituloAdd = document.createElement("h3");
    tituloAdd.textContent = "Adicionar curso";
    secaoAdd.append(tituloAdd);

    const formAdd = document.createElement("form");
    formAdd.className = "form";
    formAdd.append(
        campo("url", "Link", "", "url"),
        campo("categoria", "Categoria", ""),
        campo("projeto", "Projeto (opcional)", ""),
        campo("modulo", "Módulo", "Geral")
    );

    const linhaBotoes = document.createElement("div");
    linhaBotoes.className = "linha-botoes";

    const botaoVer = document.createElement("button");
    botaoVer.className = "botao";
    botaoVer.type = "button";
    botaoVer.textContent = "Ver vídeos";

    const botaoAdd = document.createElement("button");
    botaoAdd.className = "botao";
    botaoAdd.type = "submit";
    botaoAdd.textContent = "Adicionar tudo";

    linhaBotoes.append(botaoVer, botaoAdd);
    formAdd.append(linhaBotoes);
    secaoAdd.append(formAdd);

    const caixaSelecao = document.createElement("div");
    secaoAdd.append(caixaSelecao);
    destino.append(secaoAdd);

    function dadosDoForm() {
        return Object.fromEntries(new FormData(formAdd));
    }

    async function comBotao(botao, rotulo, tarefa) {
        const original = botao.textContent;
        botao.disabled = true;
        botao.textContent = rotulo;
        try {
            await tarefa();
        } catch (erro) {
            avisar(secaoAdd, "erro", erro.message);
        } finally {
            botao.disabled = false;
            botao.textContent = original;
        }
    }

    botaoVer.addEventListener("click", () =>
        comBotao(botaoVer, "Consultando...", async () => {
            const dados = dadosDoForm();
            const previa = await api.post("/api/preview", {
                url: dados.url,
                modulo: dados.modulo
            });
            montarSelecao(caixaSelecao, previa, dados, secaoAdd, async () => {
                await montarAjustes(destino);
            });
        })
    );

    formAdd.addEventListener("submit", (e) => {
        e.preventDefault();
        comBotao(botaoAdd, "Consultando a origem...", async () => {
            const r = await api.post("/api/resolve", dadosDoForm());
            avisar(secaoAdd, "ok", `${r.nome}: ${r.criados} aula(s) nova(s).`);
            formAdd.reset();
            caixaSelecao.replaceChildren();
        });
    });
```

- [ ] **Step 3: Acrescentar `montarSelecao` ao final de `web/js/ajustes.js`**

```javascript
function duracaoCurta(segundos) {
    if (!segundos) return "—";
    const m = Math.floor(segundos / 60);
    const s = String(segundos % 60).padStart(2, "0");
    return `${m}:${s}`;
}

/** Lista os videos da previa e deixa escolher quais entram no catalogo. */
function montarSelecao(destino, previa, dadosForm, secao, aoTerminar) {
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
        dur.textContent = duracaoCurta(item.duracao_s);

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
                url: dadosForm.url,
                categoria: dadosForm.categoria,
                projeto: dadosForm.projeto || previa.projeto_nome,
                modulo: dadosForm.modulo,
                itens
            });
            avisar(secao, "ok", `${r.nome}: ${r.criados} vídeo(s) novo(s).`);
            await aoTerminar();
        } catch (erro) {
            avisar(secao, "erro", erro.message);
            confirmar.disabled = false;
            atualizar();
        }
    });

    atualizar();
}
```

- [ ] **Step 4: Rodar a suíte**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam.

- [ ] **Step 5: Verificar no navegador**

Com `vTower.bat` rodando, em **Ajustes**:

- Colar uma playlist real do YouTube e clicar em **Ver vídeos** → a lista aparece com todos marcados.
- Digitar no filtro de título → a lista encolhe e a contagem acompanha.
- Pôr `10` em minutos → some o que for mais curto que isso.
- **Desmarcar todos**, marcar dois, **Adicionar 2** → só esses entram na Biblioteca.
- **Adicionar tudo**, sem abrir a lista, continua trazendo tudo.

- [ ] **Step 6: Commit**

```bash
git add web/
git commit -m "feat: tela de selecao de videos de canal e playlist" \
  -m "Filtros de titulo e duracao sao do cliente: a lista inteira ja esta na memoria do navegador" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 3: Verificação num navegador de verdade

**Files:**
- Modify: `backend/tests/test_ui.py`

- [ ] **Step 1: Acrescentar os testes ao final de `backend/tests/test_ui.py`**

```python
def _previa_falsa(page, quantidade=5):
    """Responde a previa sem rede, para o teste nao depender do YouTube."""
    itens = [
        {
            "ordem": n + 1,
            "titulo": f"Vídeo {n + 1}" if n % 2 else f"Aula longa {n + 1}",
            "url": f"https://youtu.be/v{n}",
            "duracao_s": 60 if n % 2 else 1800,
        }
        for n in range(quantidade)
    ]
    page.route(
        "**/api/preview",
        lambda rota: rota.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "plataforma": "youtube",
                    "projeto_nome": "Canal de Teste",
                    "origem_url": "https://youtube.com/@x",
                    "itens": itens,
                }
            ),
        ),
    )
    return itens


def test_ver_videos_lista_a_previa(page, app_no_ar):
    base, _ = app_no_ar
    page.goto(base)
    page.get_by_role("tab", name="Ajustes").click()
    page.wait_for_selector("#campo-url", state="attached")

    _previa_falsa(page, 5)
    page.fill("#campo-url", "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()

    page.wait_for_selector(".selecao-lista .video")
    assert page.locator(".video").count() == 5
    assert "5 de 5" in page.locator(".selecao-contagem").inner_text()


def test_tudo_vem_marcado_e_o_botao_conta(page, app_no_ar):
    base, _ = app_no_ar
    page.goto(base)
    page.get_by_role("tab", name="Ajustes").click()
    page.wait_for_selector("#campo-url", state="attached")

    _previa_falsa(page, 4)
    page.fill("#campo-url", "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()
    page.wait_for_selector(".video")

    assert page.locator(".video input:checked").count() == 4
    assert "Adicionar 4" in page.locator(".selecao-rodape .botao-largo").inner_text()


def test_desmarcar_muda_a_contagem(page, app_no_ar):
    base, _ = app_no_ar
    page.goto(base)
    page.get_by_role("tab", name="Ajustes").click()
    page.wait_for_selector("#campo-url", state="attached")

    _previa_falsa(page, 4)
    page.fill("#campo-url", "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()
    page.wait_for_selector(".video")

    page.locator(".video input").first.uncheck()
    assert "Adicionar 3" in page.locator(".selecao-rodape .botao-largo").inner_text()


def test_filtro_de_duracao_esconde_os_curtos(page, app_no_ar):
    """Metade dos videos tem 1 minuto, metade tem 30."""
    base, _ = app_no_ar
    page.goto(base)
    page.get_by_role("tab", name="Ajustes").click()
    page.wait_for_selector("#campo-url", state="attached")

    _previa_falsa(page, 6)
    page.fill("#campo-url", "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()
    page.wait_for_selector(".video")

    page.fill('.selecao-filtros input[type="number"]', "10")
    page.wait_for_function(
        "() => document.querySelectorAll('.video:not([hidden])').length === 3"
    )
    assert "3 de 3" in page.locator(".selecao-contagem").inner_text()


def test_filtro_de_texto(page, app_no_ar):
    base, _ = app_no_ar
    page.goto(base)
    page.get_by_role("tab", name="Ajustes").click()
    page.wait_for_selector("#campo-url", state="attached")

    _previa_falsa(page, 6)
    page.fill("#campo-url", "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()
    page.wait_for_selector(".video")

    page.fill('.selecao-filtros input[type="search"]', "longa")
    page.wait_for_function(
        "() => document.querySelectorAll('.video:not([hidden])').length === 3"
    )


def test_adicionar_manda_so_os_marcados(page, app_no_ar):
    """A prova do recurso: o que vai para o backend e a selecao, nao a lista."""
    base, _ = app_no_ar
    page.goto(base)
    page.get_by_role("tab", name="Ajustes").click()
    page.wait_for_selector("#campo-url", state="attached")

    _previa_falsa(page, 5)
    enviados = []
    page.route(
        "**/api/resolve",
        lambda rota: (
            enviados.append(json.loads(rota.request.post_data)),
            rota.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"id": 9, "nome": "Canal de Teste", "categoria": "X",
                                 "criados": 2, "atualizados": 0, "removidos": 0}),
            ),
        )[-1],
    )

    page.fill("#campo-url", "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()
    page.wait_for_selector(".video")

    page.get_by_role("button", name="Desmarcar todos").click()
    page.locator(".video input").nth(0).check()
    page.locator(".video input").nth(2).check()
    page.get_by_role("button", name="Adicionar 2").click()

    page.wait_for_function("() => true", timeout=2000)
    assert enviados, "o cliente nao chamou /api/resolve"
    itens = enviados[0]["itens"]
    assert len(itens) == 2
    assert [i["url"] for i in itens] == ["https://youtu.be/v0", "https://youtu.be/v2"]


def test_link_sem_videos_avisa(page, app_no_ar):
    base, _ = app_no_ar
    page.goto(base)
    page.get_by_role("tab", name="Ajustes").click()
    page.wait_for_selector("#campo-url", state="attached")

    _previa_falsa(page, 0)
    page.fill("#campo-url", "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()

    page.wait_for_selector(".vazio")
    assert "não tem vídeos" in page.locator(".vazio").inner_text()
```

E acrescentar `import json` ao topo do arquivo, se ainda não estiver lá.

- [ ] **Step 2: Rodar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -v`
Esperado: todos passam.

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam.

- [ ] **Step 3: Commit**

```bash
git add backend/tests/test_ui.py
git commit -m "test: selecao de videos num navegador de verdade" \
  -m "As rotas sao interceptadas: o teste verifica a selecao, nao o YouTube" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Estado ao final

```
Ajustes → cola o link do canal → Ver vídeos
        → filtra, marca, Adicionar 12
Biblioteca → Baixar
```

O `Adicionar tudo` continua existindo para link de vídeo único. Nada do que já funcionava mudou.
