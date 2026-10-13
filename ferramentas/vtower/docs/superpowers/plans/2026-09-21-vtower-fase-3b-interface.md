# vTower Fase 3b — Interface Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Três telas em `127.0.0.1:8765` — Biblioteca, Fila e Ajustes — operando o motor da Fase 3a, com o progresso chegando ao vivo por SSE.

**Architecture:** Nenhuma lógica nova no backend além de servir arquivos estáticos e injetar o token no HTML. O frontend é HTML, CSS e JS de módulo nativo, sem build step e sem framework. A única parte com regra de negócio — traduzir estado de item em marcas de posse — vive isolada em `posse.js`, como função pura, e tem teste próprio.

**Tech Stack:** HTML5, CSS com custom properties, JavaScript ES modules, FastAPI `StaticFiles`, Playwright (opcional, marcado `ui`).

**Spec:** `docs/superpowers/specs/2026-09-21-vtower-design.md`
**Fase anterior:** 3a (motor), mergeada em `master`.

## Global Constraints

- Português em todo texto visível.
- **Sem build step.** Nada de npm, bundler ou transpilador. Módulos ES nativos, servidos como estão.
- **Sem framework.** Nenhum React, Vue ou Alpine.
- Nenhum recurso externo além de **uma** folha do Google Fonts. Sem CDN de JS.
- Piso de qualidade, sem alarde: responsivo até 380px, foco de teclado visível, `prefers-reduced-motion` respeitado, contraste AA no texto.
- Toda chamada de escrita leva `Authorization: Bearer`. A regra da Fase 3a não se afrouxa por ser "só a interface".

## Desvio deliberado do spec

O spec dizia "HTML + Tailwind via CDN". Este plano usa **CSS escrito à mão com custom properties**.

A intenção do spec era *não ter build step*, e CSS puro cumpre isso igualmente. Em troca: os próprios autores do Tailwind desaconselham o CDN fora de prototipagem, o utilitário empurra a interface para o visual genérico que o projeto quer evitar, e a paleta aqui carrega significado — quente é o que está no disco, frio é o que está na nuvem — que fica mais legível como token nomeado (`--aqui`, `--la`) do que como classe utilitária.

## Sistema de design

### Cor

```css
--ground:   #14161D;  /* tinta profunda, levemente azul */
--surface:  #1B1E27;  /* faixas e cabecalhos */
--line:     #2A2F3C;  /* filetes */
--paper:    #E8E3D9;  /* osso quente: arquivo e papel */
--muted:    #8A8F9E;  /* rotulos, metadados */
--aqui:     #D9A05B;  /* ambar: no disco, comigo */
--la:       #6FA8B8;  /* teal: na nuvem, longe */
--falha:    #C96A5C;  /* tijolo, nao vermelho de alarme */
```

Quente e frio carregam o mesmo eixo das duas colunas de posse. Nenhuma cor entra por decoração.

### Tipografia

- **Archivo** — display e corpo. O contraste vem de peso e letterspacing, não de trocar de família.
- **IBM Plex Mono** — números, durações, marcas de posse e rótulos de dado.

Cabeçalhos de módulo em versalete espaçado; títulos de aula em peso normal; todo número em mono, para não dançar na vertical enquanto atualiza.

### Elemento de assinatura: o livro-razão de posse

Cada aula tem duas células, `disco` e `nuvem`, preenchidas ou vazias. Elas codificam dois fatos independentes que o modelo de dados de fato tem, e varrem uma lista de 60 linhas de relance — coisa que uma badge de status única não faz.

```
                                          disco  nuvem
  01  Comece por aqui!              1:08     ▪      ▪
  02  Conheça a comunidade         12:40     ▪      ▫
  03  Conceitos de portfólio       54:33     ▫      ▪
```

Uma legenda permanente no cabeçalho paga o custo de aprendizado.

### Movimento

Um só: quando um evento SSE muda o estado de uma linha, a célula alterada dá um pulso quente de 600ms. Serve ao tema — você vê a posse acontecendo. Desligado sob `prefers-reduced-motion`.

---

### Task 1: Servir a interface e o design system

**Files:**
- Modify: `backend/vtower/api/app.py` (rota `/` e montagem estática)
- Create: `web/index.html`
- Create: `web/css/tokens.css`
- Create: `web/css/base.css`
- Test: `backend/tests/test_web.py`

**Interfaces:**
- Produces: `GET /` devolve o `index.html` com o token injetado; `/static/*` serve `web/`.

**O token é injetado no HTML pelo servidor**, e não pedido ao usuário. O motivo é concreto: a página é servida pelo mesmo servidor que guarda o token, em `127.0.0.1`, e a política de CORS só permite origens `chrome-extension://` — então um site malicioso pode até disparar um `fetch` para a raiz, mas não consegue **ler** a resposta. O token nunca sai da máquina, e o usuário nunca precisa copiar e colar nada.

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_web.py`:

```python
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.api.app import criar_app
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.models import Base
from vtower.settings_store import salvar_settings

TOKEN = "token-de-teste"


@pytest.fixture
def cliente(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    yield TestClient(criar_app(Sessao, fila=fila, broker=broker))
    fila.parar(timeout=5)


def test_raiz_devolve_html(cliente):
    r = cliente.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "vTower" in r.text


def test_raiz_injeta_o_token(cliente):
    """A pagina e servida pelo mesmo servidor que guarda o token, em
    127.0.0.1, e o CORS impede um site de ler esta resposta."""
    assert TOKEN in cliente.get("/").text


def test_raiz_nao_e_cacheada(cliente):
    assert "no-store" in cliente.get("/").headers.get("cache-control", "")


def test_css_e_servido(cliente):
    r = cliente.get("/static/css/tokens.css")
    assert r.status_code == 200
    assert "--ground" in r.text


def test_arquivo_inexistente_e_404(cliente):
    assert cliente.get("/static/nao-existe.css").status_code == 404


def test_api_continua_protegida(cliente):
    """Servir a interface nao pode ter afrouxado a autenticacao."""
    assert cliente.get("/api/projects").status_code == 401
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_web.py`
Esperado: FAIL com 404 na raiz.

- [ ] **Step 3: Criar as pastas e o `web/css/tokens.css`**

```bash
mkdir -p web/css web/js
printf '/* preenchido na Task 3 */\n' > web/css/componentes.css
```

```css
/* Sistema de design do vTower.
   Quente (--aqui) e o que esta no disco, comigo.
   Frio (--la) e o que esta na nuvem, longe.
   A cor carrega o mesmo eixo das duas colunas de posse. */

:root {
    --ground: #14161d;
    --surface: #1b1e27;
    --surface-alta: #232734;
    --line: #2a2f3c;
    --paper: #e8e3d9;
    --muted: #8a8f9e;
    --aqui: #d9a05b;
    --la: #6fa8b8;
    --falha: #c96a5c;

    --fonte-ui: "Archivo", ui-sans-serif, system-ui, sans-serif;
    --fonte-dado: "IBM Plex Mono", ui-monospace, "Cascadia Mono", monospace;

    --px-1: 4px;
    --px-2: 8px;
    --px-3: 12px;
    --px-4: 16px;
    --px-6: 24px;
    --px-8: 32px;

    --raio: 3px;
    --linha-fina: 1px solid var(--line);
}
```

- [ ] **Step 4: Criar `web/css/base.css`**

```css
*,
*::before,
*::after {
    box-sizing: border-box;
}

body {
    margin: 0;
    background: var(--ground);
    color: var(--paper);
    font-family: var(--fonte-ui);
    font-size: 14px;
    line-height: 1.45;
    -webkit-font-smoothing: antialiased;
}

:focus-visible {
    outline: 2px solid var(--aqui);
    outline-offset: 2px;
}

/* ---------------------------------------------------------- cabecalho */

.topo {
    position: sticky;
    top: 0;
    z-index: 10;
    display: flex;
    align-items: center;
    gap: var(--px-6);
    padding: var(--px-3) var(--px-4);
    background: var(--surface);
    border-bottom: var(--linha-fina);
}

.marca {
    font-weight: 700;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    font-size: 12px;
}

.abas {
    display: flex;
    gap: var(--px-1);
}

.aba {
    padding: var(--px-1) var(--px-3);
    border: 0;
    border-radius: var(--raio);
    background: transparent;
    color: var(--muted);
    font: inherit;
    font-size: 12px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    cursor: pointer;
}

.aba[aria-selected="true"] {
    background: var(--surface-alta);
    color: var(--paper);
}

.legenda {
    margin-left: auto;
    display: flex;
    align-items: center;
    gap: var(--px-3);
    font-family: var(--fonte-dado);
    font-size: 11px;
    color: var(--muted);
}

.pulso {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--muted);
}

.pulso[data-estado="rodando"] {
    background: var(--aqui);
}

.pulso[data-estado="pausada"] {
    background: var(--falha);
}

/* ---------------------------------------------------------- conteudo */

main {
    max-width: 1100px;
    margin: 0 auto;
    padding: var(--px-6) var(--px-4) 96px;
}

.tela[hidden] {
    display: none;
}

.vazio {
    padding: var(--px-8);
    border: 1px dashed var(--line);
    border-radius: var(--raio);
    color: var(--muted);
    text-align: center;
}

@media (prefers-reduced-motion: reduce) {
    *,
    *::before,
    *::after {
        animation-duration: 0.001ms !important;
        transition-duration: 0.001ms !important;
    }
}

@media (max-width: 520px) {
    .topo {
        flex-wrap: wrap;
        gap: var(--px-3);
    }

    .legenda {
        margin-left: 0;
        width: 100%;
    }
}
```

- [ ] **Step 5: Criar `web/index.html`**

```html
<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>vTower</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/static/css/tokens.css">
<link rel="stylesheet" href="/static/css/base.css">
<link rel="stylesheet" href="/static/css/componentes.css">
</head>
<body>
<header class="topo">
    <span class="marca">vTower</span>
    <nav class="abas" role="tablist">
        <button class="aba" role="tab" data-tela="biblioteca" aria-selected="true">Biblioteca</button>
        <button class="aba" role="tab" data-tela="fila" aria-selected="false">Fila</button>
        <button class="aba" role="tab" data-tela="ajustes" aria-selected="false">Ajustes</button>
    </nav>
    <div class="legenda">
        <span class="marca-posse" data-posse="cheia" data-onde="disco"></span> disco
        <span class="marca-posse" data-posse="cheia" data-onde="nuvem"></span> nuvem
        <span class="pulso" id="pulso-fila" data-estado="parada"></span>
        <span id="rotulo-fila">parada</span>
    </div>
</header>

<main>
    <section class="tela" id="tela-biblioteca"></section>
    <section class="tela" id="tela-fila" hidden></section>
    <section class="tela" id="tela-ajustes" hidden></section>
</main>

<script>window.VTOWER_TOKEN = "__TOKEN__";</script>
<script type="module" src="/static/js/app.js"></script>
</body>
</html>
```

- [ ] **Step 6: Servir tudo isso em `backend/vtower/api/app.py`**

Acrescentar aos imports do topo:

```python
from pathlib import Path

from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
```

E, no nível do módulo:

```python
WEB = Path(__file__).resolve().parents[3] / "web"
```

Dentro de `criar_app`, logo antes de `return app`:

```python
    if WEB.is_dir():
        app.mount("/static", StaticFiles(directory=WEB), name="static")

        @app.get("/", response_class=HTMLResponse)
        def interface() -> HTMLResponse:
            # O token e injetado aqui, e nao pedido ao usuario: a pagina vem
            # do mesmo servidor que o guarda, em 127.0.0.1, e o CORS so
            # permite origens chrome-extension — um site pode disparar um
            # fetch para esta rota, mas nao consegue LER a resposta.
            with sessionmaker_() as sessao:
                token = garantir_token(sessao)
                sessao.commit()
            html = (WEB / "index.html").read_text(encoding="utf-8")
            return HTMLResponse(
                html.replace("__TOKEN__", token),
                headers={"Cache-Control": "no-store"},
            )
```

- [ ] **Step 7: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_web.py -v`
Esperado: todos passam.

- [ ] **Step 8: Commit**

```bash
git add web/ backend/vtower/api/app.py backend/tests/test_web.py
git commit -m "feat: servir a interface com o token injetado no HTML" \
  -m "Injetar e seguro e sem atrito: mesma origem, 127.0.0.1, e o CORS impede um site de ler a resposta" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 2: Posse — a lógica do elemento de assinatura

**Files:**
- Create: `web/js/posse.js`
- Create: `backend/tests/test_posse.py`

**Interfaces:**
- Produces:
  - `posseDe(estado: string) -> {disco: boolean, nuvem: boolean}`
  - `rotuloPosse(estado: string) -> string`
  - `ESTADOS_ATIVOS: Set<string>`

Esta é a única regra de negócio do frontend, então fica isolada e testada. O mapeamento sai direto da máquina de estados da Fase 1 e não pode divergir dela.

| Estado | disco | nuvem | Por quê |
|---|---|---|---|
| `pending` | ▫ | ▫ | ainda não é seu |
| `downloading` | ▫ | ▫ | em trânsito, nada completo |
| `downloaded` | ▪ | ▫ | no disco, não verificado na nuvem |
| `uploading` | ▪ | ▫ | subindo; só conta quando verificar |
| `archived` | ▪ | ▪ | as duas cópias |
| `archived_remoto` | ▫ | ▪ | disco liberado, nuvem guarda |
| `failed` | ▫ | ▫ | nada garantido |

`uploading` mostrar a nuvem vazia é deliberado: a célula afirma posse verificada, e o upload só vale depois de bater tamanho e hash. Uma célula que mente sobre isso seria pior que célula nenhuma.

- [ ] **Step 1: Escrever o teste que falha**

O teste é em Python e lê o JS, para não introduzir um test runner de JS num projeto sem build step. Ele valida o **contrato** — que todo estado do backend está mapeado — e roda a lógica via regex sobre a tabela declarada.

Criar `backend/tests/test_posse.py`:

```python
"""O mapa de posse do frontend precisa cobrir a maquina de estados do backend.

Sem build step nao ha test runner de JS, entao o que se testa aqui e o
contrato: nenhum estado pode ficar sem mapeamento, e as regras que importam
estao declaradas explicitamente.
"""

import json
import re
from pathlib import Path

import pytest

from vtower.states import Estado

POSSE_JS = Path(__file__).resolve().parents[2] / "web" / "js" / "posse.js"


def mapa() -> dict[str, dict[str, bool]]:
    texto = POSSE_JS.read_text(encoding="utf-8")
    bruto = re.search(r"const MAPA = (\{.*?\});", texto, re.S)
    assert bruto, "MAPA nao encontrado em posse.js"
    return json.loads(bruto.group(1).replace("'", '"'))


def test_todo_estado_do_backend_esta_mapeado():
    faltando = {str(e) for e in Estado} - set(mapa())
    assert not faltando, f"estados sem posse definida: {sorted(faltando)}"


def test_nenhum_estado_inventado():
    sobrando = set(mapa()) - {str(e) for e in Estado}
    assert not sobrando, f"posse definida para estado inexistente: {sorted(sobrando)}"


@pytest.mark.parametrize(
    "estado,disco,nuvem",
    [
        ("pending", False, False),
        ("downloading", False, False),
        ("downloaded", True, False),
        ("uploading", True, False),
        ("archived", True, True),
        ("archived_remoto", False, True),
        ("failed", False, False),
    ],
)
def test_posse_por_estado(estado, disco, nuvem):
    assert mapa()[estado] == {"disco": disco, "nuvem": nuvem}


def test_uploading_nao_reivindica_a_nuvem():
    """A celula afirma posse VERIFICADA; upload so vale apos tamanho e hash."""
    assert mapa()["uploading"]["nuvem"] is False


def test_archived_remoto_nao_reivindica_o_disco():
    assert mapa()["archived_remoto"]["disco"] is False
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_posse.py`
Esperado: FAIL — `web/js/posse.js` não existe.

- [ ] **Step 3: Criar `web/js/posse.js`**

```javascript
// Traducao de estado do item para as duas celulas de posse.
// Sai direto da maquina de estados do backend e nao pode divergir dela:
// backend/tests/test_posse.py falha se algum estado ficar de fora.

const MAPA = {
    "pending":         {"disco": false, "nuvem": false},
    "downloading":     {"disco": false, "nuvem": false},
    "downloaded":      {"disco": true,  "nuvem": false},
    "uploading":       {"disco": true,  "nuvem": false},
    "archived":        {"disco": true,  "nuvem": true},
    "archived_remoto": {"disco": false, "nuvem": true},
    "failed":          {"disco": false, "nuvem": false}
};

const ROTULOS = {
    "pending": "na fila",
    "downloading": "baixando",
    "downloaded": "no disco",
    "uploading": "subindo",
    "archived": "disco e nuvem",
    "archived_remoto": "só na nuvem",
    "failed": "falhou"
};

export const ESTADOS_ATIVOS = new Set(["downloading", "uploading"]);

export function posseDe(estado) {
    return MAPA[estado] ?? { disco: false, nuvem: false };
}

export function rotuloPosse(estado) {
    return ROTULOS[estado] ?? estado;
}
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_posse.py -v`
Esperado: todos passam.

- [ ] **Step 5: Commit**

```bash
git add web/js/posse.js backend/tests/test_posse.py
git commit -m "feat: mapa de posse do item, com contrato testado contra a maquina de estados" \
  -m "uploading nao reivindica a nuvem: a celula afirma posse verificada, e upload so vale apos tamanho e hash" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 3: Cliente de API e tela de Biblioteca

**Files:**
- Create: `web/js/api.js`
- Create: `web/js/biblioteca.js`
- Modify: `web/css/componentes.css`
- Test: manual (Step 6)

**Interfaces:**
- `api.js` produz: `api.get(rota)`, `api.post(rota, corpo)`, `api.put(rota, corpo)`, `api.patch(rota, corpo)`, `api.stream(aoEvento)` → `EventSource`
- `biblioteca.js` produz: `montarBiblioteca(raiz)`, `aplicarEventoBiblioteca(evento)`

- [ ] **Step 1: Criar `web/js/api.js`**

```javascript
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
            "job.enfileirado", "job.cancelado", "projeto.reautenticar"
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
```

- [ ] **Step 2: Acrescentar os componentes a `web/css/componentes.css`**

Substituir o conteúdo inteiro do arquivo por:

```css
/* -------------------------------------------------- marcas de posse */

.marca-posse {
    display: inline-block;
    width: 9px;
    height: 9px;
    border-radius: 1px;
    border: 1px solid currentColor;
    vertical-align: -1px;
}

.marca-posse[data-onde="disco"] {
    color: var(--aqui);
}

.marca-posse[data-onde="nuvem"] {
    color: var(--la);
}

.marca-posse[data-posse="cheia"] {
    background: currentColor;
}

.marca-posse[data-pulsando="sim"] {
    animation: pulso-posse 600ms ease-out;
}

@keyframes pulso-posse {
    0% { box-shadow: 0 0 0 0 currentColor; }
    100% { box-shadow: 0 0 0 7px transparent; }
}

/* ---------------------------------------------------------- resumo */

.resumo {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: var(--px-4);
    margin-bottom: var(--px-6);
    font-family: var(--fonte-dado);
    font-size: 12px;
    color: var(--muted);
}

.resumo b {
    font-size: 22px;
    font-weight: 500;
    color: var(--paper);
}

.barra-posse {
    flex-basis: 100%;
    display: flex;
    height: 5px;
    border-radius: 2px;
    overflow: hidden;
    background: var(--line);
}

.barra-posse span[data-onde="ambos"] { background: var(--paper); }
.barra-posse span[data-onde="disco"] { background: var(--aqui); }
.barra-posse span[data-onde="nuvem"] { background: var(--la); }

/* -------------------------------------------------------- categoria */

.categoria {
    margin: var(--px-8) 0 var(--px-3);
    padding-bottom: var(--px-1);
    border-bottom: var(--linha-fina);
    font-family: var(--fonte-dado);
    font-size: 11px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--muted);
}

/* ---------------------------------------------------------- projeto */

.projeto {
    margin-bottom: var(--px-6);
    border: var(--linha-fina);
    border-radius: var(--raio);
    overflow: hidden;
}

.projeto-topo {
    display: flex;
    align-items: center;
    gap: var(--px-3);
    padding: var(--px-3) var(--px-4);
    background: var(--surface);
}

.projeto-nome {
    font-weight: 500;
    font-size: 15px;
}

.reautenticar {
    padding: 1px var(--px-2);
    border-radius: var(--raio);
    background: color-mix(in srgb, var(--falha) 22%, transparent);
    color: var(--falha);
    font-family: var(--fonte-dado);
    font-size: 11px;
}

.acoes {
    margin-left: auto;
    display: flex;
    gap: var(--px-1);
}

.botao {
    padding: var(--px-1) var(--px-3);
    border: var(--linha-fina);
    border-radius: var(--raio);
    background: var(--surface-alta);
    color: var(--paper);
    font: inherit;
    font-size: 12px;
    cursor: pointer;
}

.botao:hover {
    border-color: var(--aqui);
}

.botao[data-perigo="sim"]:hover {
    border-color: var(--falha);
    color: var(--falha);
}

/* ----------------------------------------------------------- modulo */

.modulo {
    padding: var(--px-3) var(--px-4) var(--px-1);
    font-family: var(--fonte-dado);
    font-size: 11px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--muted);
    border-top: var(--linha-fina);
}

/* ------------------------------------------------------------ aulas */

.aula {
    display: grid;
    grid-template-columns: 2.4rem 1fr 4rem 4.5rem 2rem 2rem;
    align-items: center;
    gap: var(--px-2);
    padding: var(--px-1) var(--px-4);
    border-top: 1px solid color-mix(in srgb, var(--line) 45%, transparent);
}

.aula:hover {
    background: color-mix(in srgb, var(--surface) 55%, transparent);
}

.aula[data-removida="sim"] {
    opacity: 0.45;
}

.aula-ordem,
.aula-duracao,
.aula-tamanho {
    font-family: var(--fonte-dado);
    font-size: 12px;
    color: var(--muted);
}

.aula-duracao,
.aula-tamanho {
    text-align: right;
}

.aula-titulo {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.aula-celula {
    text-align: center;
}

.aula-erro {
    grid-column: 2 / -1;
    font-family: var(--fonte-dado);
    font-size: 11px;
    color: var(--falha);
}

@media (max-width: 720px) {
    .aula {
        grid-template-columns: 2rem 1fr 2rem 2rem;
    }

    .aula-duracao,
    .aula-tamanho {
        display: none;
    }
}
```

- [ ] **Step 3: Criar `web/js/biblioteca.js`**

```javascript
import { api, duracao, tamanho } from "./api.js";
import { posseDe, rotuloPosse } from "./posse.js";

let raiz = null;

function marca(onde, cheia) {
    const s = document.createElement("span");
    s.className = "marca-posse";
    s.dataset.onde = onde;
    s.dataset.posse = cheia ? "cheia" : "vazia";
    return s;
}

function linhaAula(item) {
    const posse = posseDe(item.estado);
    const linha = document.createElement("div");
    linha.className = "aula";
    linha.dataset.itemId = item.id;
    linha.dataset.estado = item.estado;
    linha.dataset.removida = item.removida_na_origem ? "sim" : "nao";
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

    linha.append(ordem, titulo, dur, tam, celulaDisco, celulaNuvem);

    if (item.failure_msg) {
        const erro = document.createElement("span");
        erro.className = "aula-erro";
        erro.textContent = `${item.failure_kind}: ${item.failure_msg}`;

        // DRM nao se retenta: a falha e definitiva, e oferecer o botao
        // seria convidar o usuario a bater de novo na mesma parede.
        if (item.failure_kind !== "drm") {
            const retentar = document.createElement("button");
            retentar.className = "botao";
            retentar.textContent = "Tentar de novo";
            retentar.addEventListener("click", async () => {
                retentar.disabled = true;
                await api.post(`/api/items/${item.id}/retry`);
                retentar.textContent = "na fila";
            });
            erro.append(" ", retentar);
        }
        linha.append(erro);
    }
    return linha;
}

function resumo(projetos) {
    let total = 0, noDisco = 0, naNuvem = 0, nosDois = 0;
    for (const p of projetos) {
        for (const [estado, n] of Object.entries(p.contagem)) {
            const posse = posseDe(estado);
            total += n;
            if (posse.disco && posse.nuvem) nosDois += n;
            else if (posse.disco) noDisco += n;
            else if (posse.nuvem) naNuvem += n;
        }
    }

    const el = document.createElement("div");
    el.className = "resumo";
    el.innerHTML = `
        <b>${total}</b> aulas
        <span>${nosDois} nos dois</span>
        <span>${noDisco} só no disco</span>
        <span>${naNuvem} só na nuvem</span>`;

    const barra = document.createElement("div");
    barra.className = "barra-posse";
    for (const [onde, n] of [["ambos", nosDois], ["disco", noDisco], ["nuvem", naNuvem]]) {
        if (!n) continue;
        const faixa = document.createElement("span");
        faixa.dataset.onde = onde;
        faixa.style.flex = String(n);
        barra.append(faixa);
    }
    if (total) el.append(barra);
    return el;
}

async function blocoProjeto(resumoProjeto) {
    const p = await api.get(`/api/projects/${resumoProjeto.id}`);

    const bloco = document.createElement("article");
    bloco.className = "projeto";
    bloco.dataset.projetoId = p.id;

    const topo = document.createElement("header");
    topo.className = "projeto-topo";

    const nome = document.createElement("span");
    nome.className = "projeto-nome";
    nome.textContent = p.nome;
    topo.append(nome);

    if (p.precisa_reautenticar) {
        const aviso = document.createElement("span");
        aviso.className = "reautenticar";
        aviso.textContent = "sessão expirada";
        topo.append(aviso);
    }

    const acoes = document.createElement("div");
    acoes.className = "acoes";

    const baixar = document.createElement("button");
    baixar.className = "botao";
    baixar.textContent = "Baixar";
    baixar.addEventListener("click", async () => {
        const r = await api.post(`/api/projects/${p.id}/start`);
        baixar.textContent = `${r.enfileirados} na fila`;
    });

    const liberar = document.createElement("button");
    liberar.className = "botao";
    liberar.dataset.perigo = "sim";
    liberar.textContent = "Liberar espaço";
    liberar.addEventListener("click", () => liberarEspaco(p.id));

    acoes.append(baixar, liberar);
    topo.append(acoes);
    bloco.append(topo);

    for (const m of p.modulos) {
        const cab = document.createElement("div");
        cab.className = "modulo";
        cab.textContent = `${String(m.ordem).padStart(2, "0")} · ${m.nome}`;
        bloco.append(cab);
        for (const item of m.itens) bloco.append(linhaAula(item));
    }
    return bloco;
}

async function liberarEspaco(projetoId) {
    const previa = await api.post(`/api/projects/${projetoId}/free-space`, {});
    if (!previa.candidatos.length) {
        alert("Nada a liberar: nenhuma aula verificada na nuvem ocupa disco aqui.");
        return;
    }
    const mb = (previa.bytes_total / 1048576).toFixed(0);
    const ok = confirm(
        `Apagar ${previa.candidatos.length} arquivo(s) do disco e liberar ${mb} MB?\n\n` +
        `Todos já estão verificados na nuvem. Isto não pode ser desfeito.`
    );
    if (!ok) return;
    await api.post(`/api/projects/${projetoId}/free-space`, { confirmar: true });
    await montarBiblioteca(raiz);
}

export async function montarBiblioteca(destino) {
    raiz = destino;
    const projetos = await api.get("/api/projects");
    destino.replaceChildren();

    if (!projetos.length) {
        const vazio = document.createElement("div");
        vazio.className = "vazio";
        vazio.textContent = "Nenhum curso ainda. Adicione um link em Ajustes.";
        destino.append(vazio);
        return;
    }

    destino.append(resumo(projetos));

    let categoriaAtual = null;
    for (const p of projetos) {
        if (p.categoria !== categoriaAtual) {
            categoriaAtual = p.categoria;
            const cab = document.createElement("h2");
            cab.className = "categoria";
            cab.textContent = categoriaAtual;
            destino.append(cab);
        }
        destino.append(await blocoProjeto(p));
    }
}

export function aplicarEventoBiblioteca(tipo, dados) {
    if (tipo !== "item.estado" && tipo !== "item.falhou") return;

    const linha = raiz?.querySelector(`.aula[data-item-id="${dados.item_id}"]`);
    if (!linha) return;

    const estado = dados.estado ?? "failed";
    if (linha.dataset.estado === estado) return;

    linha.dataset.estado = estado;
    linha.title = rotuloPosse(estado);

    const posse = posseDe(estado);
    const celulas = linha.querySelectorAll(".marca-posse");
    for (const [i, cheia] of [posse.disco, posse.nuvem].entries()) {
        const celula = celulas[i];
        const antes = celula.dataset.posse === "cheia";
        celula.dataset.posse = cheia ? "cheia" : "vazia";
        if (antes !== cheia) {
            // Voce ve a posse acontecendo: um pulso na celula que mudou.
            celula.dataset.pulsando = "sim";
            setTimeout(() => delete celula.dataset.pulsando, 600);
        }
    }
}
```

- [ ] **Step 4: Criar `web/js/app.js` com o roteamento**

```javascript
import { api } from "./api.js";
import { montarBiblioteca, aplicarEventoBiblioteca } from "./biblioteca.js";

const telas = {
    biblioteca: document.getElementById("tela-biblioteca"),
    fila: document.getElementById("tela-fila"),
    ajustes: document.getElementById("tela-ajustes")
};

const montadores = {
    biblioteca: (el) => montarBiblioteca(el)
};

async function mostrar(nome) {
    for (const [chave, el] of Object.entries(telas)) el.hidden = chave !== nome;
    for (const aba of document.querySelectorAll(".aba")) {
        aba.setAttribute("aria-selected", String(aba.dataset.tela === nome));
    }
    location.hash = nome;
    await montadores[nome]?.(telas[nome]);
}

for (const aba of document.querySelectorAll(".aba")) {
    aba.addEventListener("click", () => mostrar(aba.dataset.tela));
}

function estadoFila(estado, motivo) {
    document.getElementById("pulso-fila").dataset.estado = estado;
    document.getElementById("rotulo-fila").textContent = motivo ? `${estado} — ${motivo}` : estado;
}

api.stream((tipo, dados) => {
    if (tipo === "ola") estadoFila(dados.estado_fila, "");
    if (tipo === "fila.estado") estadoFila(dados.estado, dados.motivo);
    aplicarEventoBiblioteca(tipo, dados);
});

mostrar(location.hash.slice(1) in telas ? location.hash.slice(1) : "biblioteca");
```

- [ ] **Step 5: Rodar a suíte inteira**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam.

- [ ] **Step 6: Verificar no navegador**

```bash
.venv/Scripts/vtower.exe add "https://www.youtube.com/watch?v=aqz-KE-bpKQ" --categoria Teste --projeto "Curso de Teste" --modulo "Modulo 1"
.venv/Scripts/vtower.exe servir
```

Abrir `http://127.0.0.1:8765`. Conferir:
- A aba Biblioteca carrega e mostra Categoria › Projeto › Módulo › Aula.
- As duas células de posse aparecem vazias (item em `pending`).
- Clicar em **Baixar** muda o botão para "1 na fila", e a célula do disco preenche sozinha quando o download termina — sem recarregar a página.
- O pulso no cabeçalho vira âmbar com "rodando".

- [ ] **Step 7: Commit**

```bash
git add web/js/api.js web/js/biblioteca.js web/js/app.js web/css/componentes.css
git commit -m "feat: tela de Biblioteca com o livro-razao de posse" \
  -m "Duas celulas por aula codificam disco e nuvem como fatos independentes, varrendo 60 linhas de relance" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 4: Telas de Fila e Ajustes

**Files:**
- Create: `web/js/fila.js`
- Create: `web/js/ajustes.js`
- Modify: `web/js/app.js`
- Modify: `web/css/componentes.css`

**Interfaces:**
- `fila.js`: `montarFila(raiz)`, `aplicarEventoFila(tipo, dados)`
- `ajustes.js`: `montarAjustes(raiz)`

- [ ] **Step 1: Acrescentar os estilos ao final de `web/css/componentes.css`**

```css
/* ------------------------------------------------------------- fila */

.fila-controles {
    display: flex;
    gap: var(--px-2);
    margin-bottom: var(--px-4);
}

.job {
    display: grid;
    grid-template-columns: 5rem 1fr auto;
    align-items: center;
    gap: var(--px-3);
    padding: var(--px-2) var(--px-4);
    border: var(--linha-fina);
    border-radius: var(--raio);
    margin-bottom: var(--px-1);
}

.job-tipo {
    font-family: var(--fonte-dado);
    font-size: 11px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}

.job[data-tipo="download"] .job-tipo { color: var(--aqui); }
.job[data-tipo="upload"] .job-tipo { color: var(--la); }

/* ---------------------------------------------------------- ajustes */

.form {
    display: grid;
    gap: var(--px-4);
    max-width: 640px;
}

.campo {
    display: grid;
    gap: var(--px-1);
}

.campo label {
    font-family: var(--fonte-dado);
    font-size: 11px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--muted);
}

.campo input {
    padding: var(--px-2) var(--px-3);
    border: var(--linha-fina);
    border-radius: var(--raio);
    background: var(--ground);
    color: var(--paper);
    font-family: var(--fonte-dado);
    font-size: 13px;
}

.campo input:focus {
    border-color: var(--aqui);
}

.dica {
    font-size: 12px;
    color: var(--muted);
}

.aviso {
    padding: var(--px-2) var(--px-3);
    border-radius: var(--raio);
    font-family: var(--fonte-dado);
    font-size: 12px;
}

.aviso[data-tom="ok"] {
    background: color-mix(in srgb, var(--la) 18%, transparent);
    color: var(--la);
}

.aviso[data-tom="erro"] {
    background: color-mix(in srgb, var(--falha) 18%, transparent);
    color: var(--falha);
}

.secao {
    margin-bottom: var(--px-8);
}

.secao h3 {
    margin: 0 0 var(--px-3);
    font-size: 11px;
    font-family: var(--fonte-dado);
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--muted);
}
```

- [ ] **Step 2: Criar `web/js/fila.js`**

```javascript
import { api } from "./api.js";

let raiz = null;

function linhaJob(job) {
    const el = document.createElement("div");
    el.className = "job";
    el.dataset.tipo = job.tipo;
    el.dataset.jobId = job.id;

    const tipo = document.createElement("span");
    tipo.className = "job-tipo";
    tipo.textContent = job.tipo;

    const titulo = document.createElement("span");
    titulo.className = "aula-titulo";
    titulo.textContent = job.titulo;

    const cancelar = document.createElement("button");
    cancelar.className = "botao";
    cancelar.textContent = "Cancelar";
    cancelar.addEventListener("click", async () => {
        await api.post(`/api/jobs/${job.id}/cancel`);
        await montarFila(raiz);
    });

    el.append(tipo, titulo, cancelar);
    return el;
}

export async function montarFila(destino) {
    raiz = destino;
    const [saude, jobs] = await Promise.all([api.get("/api/health"), api.get("/api/jobs")]);
    destino.replaceChildren();

    const controles = document.createElement("div");
    controles.className = "fila-controles";

    const pausada = saude.fila.estado === "pausada";
    const alternar = document.createElement("button");
    alternar.className = "botao";
    alternar.textContent = pausada ? "Retomar" : "Pausar";
    alternar.addEventListener("click", async () => {
        await api.post(pausada ? "/api/queue/resume" : "/api/queue/pause");
        await montarFila(destino);
    });
    controles.append(alternar);
    destino.append(controles);

    if (saude.fila.motivo) {
        const aviso = document.createElement("div");
        aviso.className = "aviso";
        aviso.dataset.tom = "erro";
        aviso.textContent = saude.fila.motivo;
        destino.append(aviso);
    }

    if (!jobs.length) {
        const vazio = document.createElement("div");
        vazio.className = "vazio";
        vazio.textContent = "Fila vazia. Escolha um curso na Biblioteca e clique em Baixar.";
        destino.append(vazio);
        return;
    }
    for (const job of jobs) destino.append(linhaJob(job));
}

export function aplicarEventoFila(tipo, _dados) {
    // A fila muda de forma a cada evento; remontar e mais simples e mais
    // correto que remendar linha a linha, e a lista e curta.
    if (!raiz || raiz.hidden) return;
    if (tipo.startsWith("job.") || tipo === "item.estado") montarFila(raiz);
}
```

- [ ] **Step 3: Criar `web/js/ajustes.js`**

```javascript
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
    const anterior = destino.querySelector(".aviso[data-papel='resposta']");
    anterior?.remove();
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

    // ---------------------------------------------------- adicionar curso
    const secaoAdd = document.createElement("section");
    secaoAdd.className = "secao";
    secaoAdd.innerHTML = "<h3>Adicionar curso</h3>";

    const formAdd = document.createElement("form");
    formAdd.className = "form";
    formAdd.append(
        campo("url", "Link", "", "url"),
        campo("categoria", "Categoria", ""),
        campo("projeto", "Projeto (opcional)", ""),
        campo("modulo", "Módulo", "Geral")
    );

    const botaoAdd = document.createElement("button");
    botaoAdd.className = "botao";
    botaoAdd.type = "submit";
    botaoAdd.textContent = "Adicionar";
    formAdd.append(botaoAdd);

    formAdd.addEventListener("submit", async (e) => {
        e.preventDefault();
        botaoAdd.disabled = true;
        botaoAdd.textContent = "Consultando a origem...";
        try {
            const dados = Object.fromEntries(new FormData(formAdd));
            const r = await api.post("/api/resolve", dados);
            avisar(secaoAdd, "ok", `${r.nome}: ${r.criados} aula(s) nova(s).`);
            formAdd.reset();
        } catch (erro) {
            avisar(secaoAdd, "erro", erro.message);
        } finally {
            botaoAdd.disabled = false;
            botaoAdd.textContent = "Adicionar";
        }
    });
    secaoAdd.append(formAdd);
    destino.append(secaoAdd);

    // --------------------------------------------------------- preferencias
    const secaoCfg = document.createElement("section");
    secaoCfg.className = "secao";
    secaoCfg.innerHTML = "<h3>Preferências</h3>";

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
    secaoToken.innerHTML = "<h3>Token da extensão</h3>";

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

    // -------------------------------------------------------------- estado
    const secaoDep = document.createElement("section");
    secaoDep.className = "secao";
    secaoDep.innerHTML = "<h3>Ferramentas</h3>";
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
```

- [ ] **Step 4: Ligar as telas novas em `web/js/app.js`**

Substituir os imports e o objeto `montadores`:

```javascript
import { api } from "./api.js";
import { montarBiblioteca, aplicarEventoBiblioteca } from "./biblioteca.js";
import { montarFila, aplicarEventoFila } from "./fila.js";
import { montarAjustes } from "./ajustes.js";
```

```javascript
const montadores = {
    biblioteca: (el) => montarBiblioteca(el),
    fila: (el) => montarFila(el),
    ajustes: (el) => montarAjustes(el)
};
```

E, no callback do stream, acrescentar a linha da fila:

```javascript
api.stream((tipo, dados) => {
    if (tipo === "ola") estadoFila(dados.estado_fila, "");
    if (tipo === "fila.estado") estadoFila(dados.estado, dados.motivo);
    aplicarEventoBiblioteca(tipo, dados);
    aplicarEventoFila(tipo, dados);
});
```

- [ ] **Step 5: Rodar a suíte inteira**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam.

- [ ] **Step 6: Verificar no navegador**

Com `vtower servir` rodando, abrir `http://127.0.0.1:8765` e conferir:
- **Ajustes** → adicionar um link do YouTube cria o projeto, e a Biblioteca passa a mostrá-lo.
- **Ajustes** → mudar "Downloads simultâneos" para `99` mostra o aviso vermelho com a mensagem do backend; para `3`, salva.
- **Fila** → com um curso baixando, os jobs aparecem; **Pausar** muda o pulso do cabeçalho para vermelho; **Retomar** volta.
- Fechar e reabrir a aba mantém a tela (o hash na URL).

- [ ] **Step 7: Commit**

```bash
git add web/
git commit -m "feat: telas de Fila e Ajustes" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 5: Verificação automatizada da interface

**Files:**
- Modify: `pyproject.toml` (extra `ui` e marcador)
- Test: `backend/tests/test_ui.py`

Playwright baixa um navegador (~100 MB). Por isso fica em extra separado e marcador próprio, desabilitado por padrão — quem não quiser pagar esse custo continua com a verificação manual das Tasks 3 e 4, que cobre o mesmo fluxo.

- [ ] **Step 1: Declarar o extra em `pyproject.toml`**

Em `[project.optional-dependencies]`, acrescentar:

```toml
ui = ["playwright>=1.47", "pytest-playwright>=0.5"]
```

E no marcador de `[tool.pytest.ini_options]`:

```toml
markers = [
    "rede: teste que acessa a internet de verdade (desabilitado por padrao)",
    "rclone: teste que exige o binario rclone instalado (desabilitado por padrao)",
    "ui: teste que abre um navegador de verdade (desabilitado por padrao)",
]
addopts = "-m 'not rede and not rclone and not ui'"
```

- [ ] **Step 2: Instalar**

```bash
.venv/Scripts/python.exe -m pip install -e ".[dev,ui]"
.venv/Scripts/python.exe -m playwright install chromium
```

- [ ] **Step 3: Escrever o teste**

Criar `backend/tests/test_ui.py`:

```python
"""Interface num navegador de verdade.

Roda com: pytest -m ui
Exige `pip install -e ".[dev,ui]"` e `playwright install chromium`.
"""

import socket
import threading
import time

import httpx
import pytest
import uvicorn
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.api.app import criar_app
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.models import Base, Item, Module, Project
from vtower.settings_store import salvar_settings
from vtower.states import Estado

pytestmark = pytest.mark.ui


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def app_no_ar(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)

    with Sessao() as s:
        p = Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart")
        m = Module(project=p, ordem=1, nome="Primeiros Passos")
        a1 = Item(module=m, ordem=1, titulo="Comece por aqui", source_url="https://x/1")
        a2 = Item(module=m, ordem=2, titulo="Exchanges", source_url="https://x/2")
        a2.estado = Estado.ARCHIVED
        s.add_all([a1, a2])
        salvar_settings(s, raiz_local=str(tmp_path))
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    porta = _porta_livre()
    servidor = uvicorn.Server(
        uvicorn.Config(
            criar_app(Sessao, fila=fila, broker=broker),
            host="127.0.0.1",
            port=porta,
            log_level="error",
        )
    )
    threading.Thread(target=servidor.run, daemon=True).start()

    base = f"http://127.0.0.1:{porta}"
    limite = time.monotonic() + 15
    while time.monotonic() < limite:
        try:
            if httpx.get(f"{base}/api/health", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.05)
    else:
        pytest.fail("o servidor nao subiu a tempo")

    yield base, broker
    servidor.should_exit = True
    fila.parar(timeout=5)


def test_biblioteca_mostra_a_hierarquia(page, app_no_ar):
    base, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".aula")

    assert page.locator(".categoria").first.inner_text() == "CRIPTO"
    assert page.locator(".projeto-nome").first.inner_text() == "Criptocampos"
    assert page.locator(".aula").count() == 2


def test_celulas_de_posse_refletem_o_estado(page, app_no_ar):
    base, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".aula")

    pendente = page.locator('.aula[data-estado="pending"] .marca-posse')
    assert pendente.nth(0).get_attribute("data-posse") == "vazia"
    assert pendente.nth(1).get_attribute("data-posse") == "vazia"

    arquivada = page.locator('.aula[data-estado="archived"] .marca-posse')
    assert arquivada.nth(0).get_attribute("data-posse") == "cheia"
    assert arquivada.nth(1).get_attribute("data-posse") == "cheia"


def test_evento_sse_atualiza_a_celula_sem_recarregar(page, app_no_ar):
    """O ponto da fase inteira: a posse muda na tela enquanto voce olha."""
    from vtower.eventos import Evento

    base, broker = app_no_ar
    page.goto(base)
    page.wait_for_selector(".aula")

    linha = page.locator('.aula[data-estado="pending"]').first
    item_id = linha.get_attribute("data-item-id")

    broker.publicar(Evento("item.estado", {"item_id": int(item_id), "estado": "downloaded"}))

    page.wait_for_selector(
        f'.aula[data-item-id="{item_id}"] '
        f'.marca-posse[data-onde="disco"][data-posse="cheia"]',
        timeout=5000,
    )
    # E a nuvem continua vazia: `downloaded` ainda nao foi verificado la.
    assert (
        page.locator(f'.aula[data-item-id="{item_id}"] .marca-posse[data-onde="nuvem"]')
        .get_attribute("data-posse")
        == "vazia"
    )


def test_trocar_de_aba(page, app_no_ar):
    base, _ = app_no_ar
    page.goto(base)
    page.get_by_role("tab", name="Fila").click()
    page.wait_for_selector(".fila-controles")
    assert page.locator("#tela-biblioteca").is_hidden()

    page.get_by_role("tab", name="Ajustes").click()
    page.wait_for_selector("#campo-url")


def test_ajustes_recusa_concorrencia_absurda(page, app_no_ar):
    base, _ = app_no_ar
    page.goto(f"{base}#ajustes")
    page.wait_for_selector("#campo-concorrencia")

    page.fill("#campo-concorrencia", "999")
    page.get_by_role("button", name="Salvar").click()

    aviso = page.locator('.aviso[data-tom="erro"][data-papel="resposta"]')
    aviso.wait_for(timeout=5000)
    assert "concorrencia" in aviso.inner_text().lower()


def test_foco_de_teclado_e_visivel(page, app_no_ar):
    base, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".aula")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.className").startswith("aba")
```

- [ ] **Step 4: Rodar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -v`
Esperado: todos passam.

- [ ] **Step 5: Confirmar que a suíte padrão não mudou**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam, com `ui` deselecionado junto de `rede` e `rclone`.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml backend/tests/test_ui.py
git commit -m "test: interface verificada num navegador de verdade" \
  -m "Marcada 'ui' e desabilitada por padrao: o Playwright baixa ~100 MB de navegador" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Estado ao final da Fase 3b

```bash
vtower servir    # http://127.0.0.1:8765
```

Biblioteca, Fila e Ajustes funcionando, com o estado de cada aula mudando na tela enquanto os workers trabalham. A CLI continua existindo e não foi substituída — as duas falam com o mesmo motor.

**Não** existe ainda: a extensão da Hotmart. É a Fase 4, a última.
