# vTower Fase 4 — Extensão Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Abrir um curso da Hotmart já logado, clicar num botão, e o vTower receber a árvore inteira — módulos, aulas e a sessão — pronta para baixar.

**Architecture:** A extensão é uma antena, não um intérprete. Ela intercepta as respostas JSON que a própria página já pede, junta os cookies da sessão e manda tudo bruto para `POST /api/ingest`. Quem descobre onde estão os módulos e as aulas dentro desse JSON é Python testado contra fixtures.

**Tech Stack:** Chrome MV3 (service worker, content scripts em MAIN e ISOLATED world), FastAPI, pytest.

**Spec:** `docs/superpowers/specs/2026-09-21-vtower-design.md`
**Fases anteriores:** 1, 2, 3a e 3b, todas mergeadas em `master`.

## Global Constraints

- Português em todo texto visível, aqui incluindo a interface da extensão.
- **A extensão não interpreta.** Nenhuma lógica de "achar o módulo" mora em JavaScript. Se um `if` sobre a forma do JSON aparecer em `extension/`, ele está no lugar errado.
- **Cookies só em memória**, com TTL de 12h. Nunca no SQLite, nunca em log, nunca numa resposta da API.
- Nenhuma rota de escrita aceita requisição sem `Authorization: Bearer`.
- Nenhum `git remote`, nenhum `git push`.
- Sem contorno de DRM. Se a aula for Widevine, falha explícita e definitiva.

## Desvio deliberado do spec

O spec dizia: *"O content script instala um wrapper em `window.fetch` [...] Isso entrega a árvore em JSON"* — sugerindo que a extensão produziria a `ArvoreCapturada` já pronta.

Este plano mantém a interceptação, mas **move o parse para o backend**. A extensão manda o JSON bruto.

O motivo é de manutenção. Quando a Hotmart mudar a forma da resposta — e vai mudar — o conserto num parser Python tem teste rodando contra um arquivo salvo em segundos. O mesmo conserto dentro da extensão exige recarregar, reabrir o curso, e verificar no olho. A intenção do spec era "extensão fina"; isto é mais fino ainda.

## O problema honesto desta fase

Eu não sei a forma exata do JSON que a Hotmart devolve. Não tenho acesso ao seu curso e nunca vi essa resposta.

Por isso a Task 2 constrói um **localizador heurístico**: ele varre qualquer JSON procurando a assinatura estrutural de um curso — objetos com nome que contêm uma lista de objetos com nome e identificador. Isso funciona para a maioria das formas plausíveis e é testado contra várias.

A Task 6 é onde a realidade entra: você abre seu curso, a captura real vira uma fixture, e o parser é ajustado contra ela se precisar. Essa tarefa não pode ser escrita com antecedência, e fingir o contrário seria inventar.

---

### Task 1: Credenciais em memória e cookiefile

**Files:**
- Create: `backend/vtower/credentials.py`
- Test: `backend/tests/test_credentials.py`

**Interfaces:**
- Produces:
  - `class Cookie` — frozen: `name`, `value`, `domain`, `path="/"`, `secure=False`, `http_only=False`, `expires=0`
  - `class CredentialStore` — `guardar(projeto_id, cookies, ttl_s=43200)`, `obter(projeto_id) -> tuple[Cookie, ...] | None`, `esquecer(projeto_id)`, `limpar_expirados() -> int`
  - `escrever_cookiefile(cookies, destino: Path) -> Path` — formato Netscape
  - `cookiefile_temporario(cookies)` — context manager que apaga o arquivo ao sair
  - `TTL_PADRAO_S: int = 43200`

O `yt-dlp` lê cookies de arquivo, não de memória. Então o arquivo existe pelo tempo do download e some depois — com `finally`, para sumir mesmo se o download explodir.

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_credentials.py`:

```python
import time
from pathlib import Path

import pytest

from vtower.credentials import (
    Cookie,
    CredentialStore,
    cookiefile_temporario,
    escrever_cookiefile,
)


def _cookie(nome="sessao", valor="abc", domain=".hotmart.com", **kw) -> Cookie:
    return Cookie(name=nome, value=valor, domain=domain, **kw)


# ------------------------------------------------------------------ store


def test_guardar_e_obter():
    store = CredentialStore()
    store.guardar(1, [_cookie()])
    guardados = store.obter(1)
    assert guardados is not None
    assert guardados[0].name == "sessao"


def test_projeto_sem_credencial_devolve_none():
    assert CredentialStore().obter(99) is None


def test_guardar_de_novo_substitui():
    store = CredentialStore()
    store.guardar(1, [_cookie(valor="velho")])
    store.guardar(1, [_cookie(valor="novo")])
    assert store.obter(1)[0].value == "novo"


def test_projetos_nao_se_misturam():
    store = CredentialStore()
    store.guardar(1, [_cookie(valor="um")])
    store.guardar(2, [_cookie(valor="dois")])
    assert store.obter(1)[0].value == "um"
    assert store.obter(2)[0].value == "dois"


def test_esquecer_remove():
    store = CredentialStore()
    store.guardar(1, [_cookie()])
    store.esquecer(1)
    assert store.obter(1) is None


def test_esquecer_projeto_inexistente_nao_levanta():
    CredentialStore().esquecer(99)


def test_expira_depois_do_ttl():
    store = CredentialStore()
    store.guardar(1, [_cookie()], ttl_s=0)
    time.sleep(0.01)
    assert store.obter(1) is None


def test_nao_expira_antes_do_ttl():
    store = CredentialStore()
    store.guardar(1, [_cookie()], ttl_s=3600)
    assert store.obter(1) is not None


def test_limpar_expirados_conta_e_remove():
    store = CredentialStore()
    store.guardar(1, [_cookie()], ttl_s=0)
    store.guardar(2, [_cookie()], ttl_s=3600)
    time.sleep(0.01)
    assert store.limpar_expirados() == 1
    assert store.obter(2) is not None


def test_repr_nao_vaza_valor():
    """Credencial nao pode aparecer em log nem em traceback."""
    store = CredentialStore()
    store.guardar(1, [_cookie(valor="segredo-do-usuario")])
    assert "segredo-do-usuario" not in repr(store)
    assert "segredo-do-usuario" not in str(store)


def test_cookie_repr_nao_vaza_valor():
    assert "segredo" not in repr(_cookie(valor="segredo"))


# ------------------------------------------------------------- cookiefile


def test_cookiefile_tem_cabecalho_netscape(tmp_path):
    destino = escrever_cookiefile([_cookie()], tmp_path / "c.txt")
    assert destino.read_text(encoding="utf-8").startswith("# Netscape HTTP Cookie File")


def test_cookiefile_usa_tabs_e_sete_campos(tmp_path):
    destino = escrever_cookiefile(
        [_cookie(nome="s", valor="v", domain=".hotmart.com", secure=True, expires=99)],
        tmp_path / "c.txt",
    )
    linha = [
        linha for linha in destino.read_text(encoding="utf-8").splitlines()
        if linha and not linha.startswith("#")
    ][0]
    campos = linha.split("\t")
    assert len(campos) == 7
    assert campos == [".hotmart.com", "TRUE", "/", "TRUE", "99", "s", "v"]


def test_dominio_sem_ponto_nao_inclui_subdominios(tmp_path):
    destino = escrever_cookiefile([_cookie(domain="hotmart.com")], tmp_path / "c.txt")
    campos = [
        linha for linha in destino.read_text(encoding="utf-8").splitlines()
        if linha and not linha.startswith("#")
    ][0].split("\t")
    assert campos[1] == "FALSE"


def test_httponly_ganha_prefixo(tmp_path):
    """Sem o prefixo, o yt-dlp descarta o cookie httpOnly — e sao justamente
    esses que carregam a sessao."""
    destino = escrever_cookiefile([_cookie(http_only=True)], tmp_path / "c.txt")
    texto = destino.read_text(encoding="utf-8")
    assert "#HttpOnly_.hotmart.com" in texto


def test_cookiefile_temporario_apaga_no_fim(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    with cookiefile_temporario([_cookie()]) as caminho:
        assert caminho.exists()
        visto = caminho
    assert not visto.exists()


def test_cookiefile_temporario_apaga_mesmo_com_excecao(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    visto = None
    with pytest.raises(RuntimeError):
        with cookiefile_temporario([_cookie()]) as caminho:
            visto = caminho
            raise RuntimeError("download explodiu")
    assert visto is not None
    assert not visto.exists()


def test_cookiefile_temporario_sem_cookies_devolve_none():
    with cookiefile_temporario([]) as caminho:
        assert caminho is None
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_credentials.py`
Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.credentials'`

- [ ] **Step 3: Implementar `backend/vtower/credentials.py`**

```python
"""Cookies de sessao, em memoria e com prazo.

Nunca vao para o SQLite, para log ou para uma resposta da API. O `__repr__`
e sobrescrito de proposito: um traceback que imprimisse a credencial do
usuario seria um vazamento silencioso.
"""

from __future__ import annotations

import os
import tempfile
import threading
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

TTL_PADRAO_S = 12 * 60 * 60


@dataclass(frozen=True)
class Cookie:
    name: str
    value: str = field(repr=False)
    domain: str
    path: str = "/"
    secure: bool = False
    http_only: bool = False
    expires: int = 0

    def __repr__(self) -> str:  # pragma: no cover — trivial
        return f"Cookie(name={self.name!r}, domain={self.domain!r})"


class CredentialStore:
    """Cookies por projeto, em memoria, com expiracao."""

    def __init__(self) -> None:
        self._dados: dict[int, tuple[tuple[Cookie, ...], float]] = {}
        self._lock = threading.Lock()

    def guardar(
        self, projeto_id: int, cookies: Iterable[Cookie], ttl_s: int = TTL_PADRAO_S
    ) -> None:
        with self._lock:
            self._dados[projeto_id] = (tuple(cookies), time.monotonic() + ttl_s)

    def obter(self, projeto_id: int) -> tuple[Cookie, ...] | None:
        with self._lock:
            entrada = self._dados.get(projeto_id)
            if entrada is None:
                return None
            cookies, validade = entrada
            if time.monotonic() >= validade:
                del self._dados[projeto_id]
                return None
            return cookies

    def esquecer(self, projeto_id: int) -> None:
        with self._lock:
            self._dados.pop(projeto_id, None)

    def limpar_expirados(self) -> int:
        agora = time.monotonic()
        with self._lock:
            vencidos = [k for k, (_, validade) in self._dados.items() if agora >= validade]
            for chave in vencidos:
                del self._dados[chave]
        return len(vencidos)

    def __repr__(self) -> str:
        with self._lock:
            return f"CredentialStore(projetos={sorted(self._dados)})"


def escrever_cookiefile(cookies: Iterable[Cookie], destino: Path) -> Path:
    """Formato Netscape, que e o que o yt-dlp le."""
    linhas = ["# Netscape HTTP Cookie File", "# Gerado pelo vTower. Efemero.", ""]
    for c in cookies:
        # O prefixo #HttpOnly_ nao e comentario: sem ele o yt-dlp descarta o
        # cookie, e sao justamente os httpOnly que carregam a sessao.
        dominio = f"#HttpOnly_{c.domain}" if c.http_only else c.domain
        linhas.append(
            "\t".join(
                [
                    dominio,
                    "TRUE" if c.domain.startswith(".") else "FALSE",
                    c.path or "/",
                    "TRUE" if c.secure else "FALSE",
                    str(int(c.expires or 0)),
                    c.name,
                    c.value,
                ]
            )
        )
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return destino


@contextmanager
def cookiefile_temporario(cookies: Iterable[Cookie]) -> Iterator[Path | None]:
    """Arquivo que existe so durante o download.

    O `finally` importa: sem ele, um download que explode deixaria a sessao
    do usuario em texto puro no disco.
    """
    cookies = tuple(cookies)
    if not cookies:
        yield None
        return

    fd, nome = tempfile.mkstemp(prefix="vtower-", suffix=".cookies")
    os.close(fd)
    caminho = Path(nome)
    try:
        yield escrever_cookiefile(cookies, caminho)
    finally:
        caminho.unlink(missing_ok=True)
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_credentials.py -v`
Esperado: todos passam.

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/credentials.py backend/tests/test_credentials.py
git commit -m "feat: cookies de sessao em memoria, com cookiefile efemero" \
  -m "O repr e sobrescrito: um traceback que imprimisse a credencial seria vazamento silencioso" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 2: Localizador de árvore em JSON arbitrário

**Files:**
- Create: `backend/vtower/deteccao.py`
- Test: `backend/tests/test_deteccao.py`

**Interfaces:**
- Produces:
  - `NOMES: tuple[str, ...]` — campos que podem ser título
  - `FILHOS: tuple[str, ...]` — campos que podem conter as aulas
  - `IDENTIFICADORES: tuple[str, ...]` — campos que identificam uma aula
  - `class Candidata` — frozen: `modulos: tuple[ModuloCapturado, ...]`, `pontos: int`, `caminho: str`
  - `procurar_arvores(dados: object) -> tuple[Candidata, ...]` — ordenadas da melhor para a pior
  - `melhor_arvore(capturas: list[object]) -> tuple[ModuloCapturado, ...] | None`

A assinatura estrutural de um curso é reconhecível sem saber os nomes exatos dos campos: **uma lista de objetos que têm nome e contêm uma lista de objetos que têm nome e identificador.** Isso é o que o localizador procura.

A pontuação existe porque uma página pode trafegar vários JSONs com forma parecida. Mais aulas e mais módulos ganham; uma lista com um item só perde.

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_deteccao.py`:

```python
import pytest

from vtower.deteccao import melhor_arvore, procurar_arvores


def test_forma_com_modules_e_pages():
    dados = {
        "modules": [
            {
                "name": "Seja bem-vindo",
                "pages": [
                    {"name": "Comece por aqui", "hash": "abc", "duration": 68},
                    {"name": "Conheca o DISCORD", "hash": "def"},
                ],
            }
        ]
    }
    modulos = melhor_arvore([dados])
    assert modulos is not None
    assert modulos[0].nome == "Seja bem-vindo"
    assert [a.titulo for a in modulos[0].aulas] == ["Comece por aqui", "Conheca o DISCORD"]
    assert modulos[0].aulas[0].url == "abc"
    assert modulos[0].aulas[0].duracao_s == 68


def test_forma_em_portugues():
    dados = {
        "modulos": [
            {"titulo": "Introducao", "aulas": [{"titulo": "Aula 1", "id": "x1"}]}
        ]
    }
    modulos = melhor_arvore([dados])
    assert modulos[0].nome == "Introducao"
    assert modulos[0].aulas[0].titulo == "Aula 1"


def test_forma_com_lessons_e_slug():
    dados = [
        {
            "title": "Modulo A",
            "lessons": [
                {"title": "L1", "slug": "l1"},
                {"title": "L2", "slug": "l2"},
            ],
        }
    ]
    modulos = melhor_arvore([dados])
    assert len(modulos[0].aulas) == 2


def test_arvore_aninhada_fundo():
    dados = {"data": {"course": {"content": {"modules": [
        {"name": "M", "pages": [{"name": "A", "hash": "h"}]}
    ]}}}}
    assert melhor_arvore([dados])[0].nome == "M"


def test_varios_modulos_mantem_a_ordem():
    dados = {
        "modules": [
            {"name": "Primeiro", "pages": [{"name": "a", "hash": "1"}]},
            {"name": "Segundo", "pages": [{"name": "b", "hash": "2"}]},
        ]
    }
    modulos = melhor_arvore([dados])
    assert [m.nome for m in modulos] == ["Primeiro", "Segundo"]
    assert [m.ordem for m in modulos] == [1, 2]


def test_aulas_recebem_ordem_sequencial():
    dados = {"modules": [{"name": "M", "pages": [
        {"name": "a", "hash": "1"}, {"name": "b", "hash": "2"}, {"name": "c", "hash": "3"}
    ]}]}
    assert [a.ordem for a in melhor_arvore([dados])[0].aulas] == [1, 2, 3]


def test_ganha_a_arvore_com_mais_aulas():
    """Uma pagina trafega varios JSON parecidos; o maior costuma ser o curso."""
    pequena = {"modules": [{"name": "Menu", "pages": [{"name": "x", "hash": "1"}]}]}
    grande = {"modules": [{"name": "Curso", "pages": [
        {"name": f"aula {n}", "hash": str(n)} for n in range(20)
    ]}]}
    assert melhor_arvore([pequena, grande])[0].nome == "Curso"


def test_ignora_lista_de_strings():
    assert melhor_arvore([{"tags": ["a", "b", "c"]}]) is None


def test_ignora_objeto_sem_filhos():
    assert melhor_arvore([{"user": {"name": "Coletex", "id": 1}}]) is None


def test_ignora_filhos_sem_identificador():
    """Sem algo que identifique a aula, nao da para baixar nada."""
    dados = {"modules": [{"name": "M", "pages": [{"name": "so titulo"}]}]}
    assert melhor_arvore([dados]) is None


def test_lista_vazia_de_capturas():
    assert melhor_arvore([]) is None


def test_json_irrelevante():
    assert melhor_arvore([{"ok": True}, {"erro": None}, [1, 2, 3]]) is None


def test_aula_sem_titulo_ganha_placeholder():
    """Identificador e obrigatorio; titulo nao. Sem titulo ainda da para baixar."""
    dados = {"modules": [{"name": "M", "pages": [{"hash": "h1"}, {"hash": "h2"}]}]}
    modulos = melhor_arvore([dados])
    assert modulos is not None
    assert [a.titulo for a in modulos[0].aulas] == ["Aula 1", "Aula 2"]


def test_duracao_em_ms_vira_segundos():
    """Plataformas costumam mandar milissegundos; 3 horas de aula nao existe."""
    dados = {"modules": [{"name": "M", "pages": [
        {"name": "a", "hash": "1", "duration": 754000}
    ]}]}
    assert melhor_arvore([dados])[0].aulas[0].duracao_s == 754


def test_duracao_em_segundos_fica_como_esta():
    dados = {"modules": [{"name": "M", "pages": [
        {"name": "a", "hash": "1", "duration": 754}
    ]}]}
    assert melhor_arvore([dados])[0].aulas[0].duracao_s == 754


def test_procurar_devolve_ordenado_por_pontos():
    dados = {
        "menu": [{"name": "M1", "items": [{"name": "i", "id": "1"}]}],
        "curso": [{"name": "C", "pages": [{"name": f"a{n}", "hash": str(n)} for n in range(10)]}],
    }
    candidatas = procurar_arvores(dados)
    assert len(candidatas) >= 2
    assert candidatas[0].pontos > candidatas[-1].pontos


def test_candidata_registra_onde_achou():
    dados = {"data": {"modules": [{"name": "M", "pages": [{"name": "a", "hash": "1"}]}]}}
    assert "modules" in procurar_arvores(dados)[0].caminho


def test_profundidade_limitada_nao_estoura():
    """JSON malicioso ou so muito aninhado nao pode derrubar o servidor."""
    fundo = {"a": {}}
    no = fundo["a"]
    for _ in range(500):
        no["a"] = {}
        no = no["a"]
    assert melhor_arvore([fundo]) is None
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_deteccao.py`
Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.deteccao'`

- [ ] **Step 3: Implementar `backend/vtower/deteccao.py`**

```python
"""Acha a arvore de um curso dentro de JSON arbitrario.

Nao sabemos os nomes dos campos que a plataforma usa, e eles mudam. O que
nao muda e a forma: uma lista de objetos com nome, cada um contendo uma
lista de objetos com nome e identificador. E essa assinatura que se procura.

Toda a fragilidade da Fase 4 esta concentrada aqui, em Python testavel, e
nao espalhada pela extensao.
"""

from __future__ import annotations

from dataclasses import dataclass

from vtower.captura import AulaCapturada, ModuloCapturado

NOMES = ("name", "title", "nome", "titulo", "label", "displayName")
FILHOS = ("pages", "lessons", "aulas", "items", "videos", "children", "contents", "episodes")
IDENTIFICADORES = ("hash", "id", "slug", "url", "pageHash", "contentId", "uuid", "code")

PROFUNDIDADE_MAXIMA = 40
MIN_AULAS = 1

#: Acima disso e milissegundo, nao segundo: nenhuma aula tem 24h.
LIMITE_SEGUNDOS = 86_400


@dataclass(frozen=True)
class Candidata:
    modulos: tuple[ModuloCapturado, ...]
    pontos: int
    caminho: str


def _texto(obj: dict, chaves: tuple[str, ...]) -> str | None:
    for chave in chaves:
        valor = obj.get(chave)
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    return None


def _identificador(obj: dict) -> str | None:
    for chave in IDENTIFICADORES:
        valor = obj.get(chave)
        if isinstance(valor, (str, int)) and str(valor).strip():
            return str(valor).strip()
    return None


def _duracao(obj: dict) -> int | None:
    for chave in ("duration", "duracao", "durationInSeconds", "length", "seconds"):
        valor = obj.get(chave)
        if isinstance(valor, (int, float)) and valor > 0:
            n = int(valor)
            return n // 1000 if n > LIMITE_SEGUNDOS else n
    return None


def _lista_de_objetos(valor: object) -> list[dict] | None:
    if not isinstance(valor, list) or not valor:
        return None
    itens = [v for v in valor if isinstance(v, dict)]
    return itens if len(itens) == len(valor) else None


def _aulas(obj: dict) -> tuple[AulaCapturada, ...]:
    """As aulas de um modulo, se este objeto parecer um modulo."""
    for chave in FILHOS:
        filhos = _lista_de_objetos(obj.get(chave))
        if filhos is None:
            continue

        aulas = []
        descartar = False
        for filho in filhos:
            ident = _identificador(filho)
            if ident is None:
                # Sem identificador nao da para baixar: esta lista nao e de
                # aulas. `continue` no laco de fora, para ainda testar as
                # outras chaves — um objeto pode ter menu E aulas.
                descartar = True
                break
            aulas.append(
                AulaCapturada(
                    ordem=len(aulas) + 1,
                    titulo=_texto(filho, NOMES) or f"Aula {len(aulas) + 1}",
                    url=ident,
                    duracao_s=_duracao(filho),
                )
            )
        if descartar:
            continue
        if len(aulas) >= MIN_AULAS:
            return tuple(aulas)
    return ()


def _como_modulos(valor: object) -> tuple[ModuloCapturado, ...]:
    itens = _lista_de_objetos(valor)
    if itens is None:
        return ()

    modulos = []
    for item in itens:
        nome = _texto(item, NOMES)
        if nome is None:
            continue
        aulas = _aulas(item)
        if not aulas:
            continue
        modulos.append(ModuloCapturado(ordem=len(modulos) + 1, nome=nome, aulas=aulas))
    return tuple(modulos)


def procurar_arvores(dados: object) -> tuple[Candidata, ...]:
    """Varre o JSON inteiro e devolve o que parece curso, do melhor ao pior."""
    achadas: list[Candidata] = []

    def visitar(no: object, caminho: str, profundidade: int) -> None:
        if profundidade > PROFUNDIDADE_MAXIMA:
            return

        if isinstance(no, dict):
            for chave, valor in no.items():
                modulos = _como_modulos(valor)
                if modulos:
                    total = sum(len(m.aulas) for m in modulos)
                    achadas.append(
                        Candidata(
                            modulos=modulos,
                            # Aulas pesam mais que modulos: um menu tem varios
                            # modulos com uma entrada cada; um curso, o inverso.
                            pontos=total * 10 + len(modulos),
                            caminho=f"{caminho}.{chave}" if caminho else chave,
                        )
                    )
                visitar(valor, f"{caminho}.{chave}" if caminho else chave, profundidade + 1)

        elif isinstance(no, list):
            modulos = _como_modulos(no)
            if modulos:
                total = sum(len(m.aulas) for m in modulos)
                achadas.append(
                    Candidata(
                        modulos=modulos,
                        pontos=total * 10 + len(modulos),
                        caminho=caminho or "(raiz)",
                    )
                )
            for i, item in enumerate(no[:50]):
                visitar(item, f"{caminho}[{i}]", profundidade + 1)

    visitar(dados, "", 0)
    return tuple(sorted(achadas, key=lambda c: c.pontos, reverse=True))


def melhor_arvore(capturas: list[object]) -> tuple[ModuloCapturado, ...] | None:
    """A arvore mais convincente entre todas as capturas."""
    melhor: Candidata | None = None
    for captura in capturas:
        for candidata in procurar_arvores(captura):
            if melhor is None or candidata.pontos > melhor.pontos:
                melhor = candidata
    return melhor.modulos if melhor else None
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_deteccao.py -v`
Esperado: todos passam.

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/deteccao.py backend/tests/test_deteccao.py
git commit -m "feat: localizador de arvore de curso em JSON arbitrario" \
  -m "A assinatura estrutural de um curso e reconhecivel sem saber os nomes dos campos: lista de objetos com nome contendo lista de objetos com nome e identificador" \
  -m "Toda a fragilidade da fase fica aqui, em Python testavel, e nao espalhada pela extensao" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 3: `POST /api/ingest` e cookies no download

**Files:**
- Modify: `backend/vtower/api/app.py`
- Modify: `backend/vtower/pipeline.py`
- Modify: `backend/vtower/fila.py`
- Modify: `backend/vtower/servidor.py`
- Test: `backend/tests/test_ingest.py`

**Interfaces:**
- `criar_app(sessionmaker_, *, fila, broker, credenciais)` — **parâmetro novo**
- `Fila(..., credenciais=None)` — **parâmetro novo**
- `pipeline.baixar_item(..., cookies=None)` — **parâmetro novo**
- Rota `POST /api/ingest`

Payload aceito:

```json
{
  "plataforma": "hotmart",
  "origem_url": "https://hotmart.com/...",
  "titulo": "Criptocampos Comunidade",
  "categoria": "Cripto",
  "base_url": "https://hotmart.com/pt-BR/club/x/products/1/content/",
  "capturas": [ { } ],
  "cookies": [ {"name": "...", "value": "...", "domain": ".hotmart.com"} ]
}
```

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_ingest.py`:

```python
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.api.app import criar_app
from vtower.credentials import CredentialStore
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.models import Base, Item, Project
from vtower.settings_store import salvar_settings

TOKEN = "token-de-teste"


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


CURSO = {
    "modules": [
        {
            "name": "Seja bem-vindo",
            "pages": [
                {"name": "Comece por aqui", "hash": "h1", "duration": 68},
                {"name": "Conheca o DISCORD", "hash": "h2"},
            ],
        },
        {"name": "Primeiros Passos", "pages": [{"name": "Exchanges", "hash": "h3"}]},
    ]
}


def payload(**extra) -> dict:
    base = {
        "plataforma": "hotmart",
        "origem_url": "https://hotmart.com/club/cripto/products/1",
        "titulo": "Criptocampos",
        "categoria": "Cripto",
        "base_url": "https://hotmart.com/club/cripto/products/1/content/",
        "capturas": [CURSO],
        "cookies": [{"name": "sessao", "value": "abc", "domain": ".hotmart.com"}],
    }
    base.update(extra)
    return base


@pytest.fixture
def ambiente(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    credenciais = CredentialStore()
    fila = Fila(Sessao, broker, credenciais=credenciais)
    cliente = TestClient(criar_app(Sessao, fila=fila, broker=broker, credenciais=credenciais))
    yield cliente, Sessao, credenciais
    fila.parar(timeout=5)


def test_ingest_cria_o_projeto_inteiro(ambiente):
    cliente, Sessao, _ = ambiente
    r = cliente.post("/api/ingest", headers=auth(), json=payload())

    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["nome"] == "Criptocampos"
    assert corpo["categoria"] == "Cripto"
    assert corpo["modulos"] == 2
    assert corpo["criados"] == 3

    with Sessao() as s:
        assert s.query(Item).count() == 3


def test_ingest_monta_a_url_da_aula(ambiente):
    cliente, Sessao, _ = ambiente
    cliente.post("/api/ingest", headers=auth(), json=payload())
    with Sessao() as s:
        urls = sorted(i.source_url for i in s.query(Item).all())
    assert urls[0].endswith("/content/h1")


def test_identificador_ja_absoluto_nao_e_prefixado(ambiente):
    captura = {"modules": [{"name": "M", "pages": [
        {"name": "a", "url": "https://outro.com/video.m3u8"}
    ]}]}
    cliente, Sessao, _ = ambiente
    cliente.post("/api/ingest", headers=auth(), json=payload(capturas=[captura]))
    with Sessao() as s:
        assert s.query(Item).first().source_url == "https://outro.com/video.m3u8"


def test_ingest_guarda_os_cookies_em_memoria(ambiente):
    cliente, _, credenciais = ambiente
    projeto_id = cliente.post("/api/ingest", headers=auth(), json=payload()).json()["id"]

    guardados = credenciais.obter(projeto_id)
    assert guardados is not None
    assert guardados[0].name == "sessao"


def test_resposta_nunca_devolve_cookie(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/ingest", headers=auth(), json=payload())
    assert "abc" not in r.text
    assert "cookie" not in r.text.lower()


def test_ingest_limpa_precisa_reautenticar(ambiente):
    cliente, Sessao, _ = ambiente
    projeto_id = cliente.post("/api/ingest", headers=auth(), json=payload()).json()["id"]
    with Sessao() as s:
        s.get(Project, projeto_id).precisa_reautenticar = True
        s.commit()

    cliente.post("/api/ingest", headers=auth(), json=payload())
    with Sessao() as s:
        assert s.get(Project, projeto_id).precisa_reautenticar is False


def test_recapturar_nao_duplica(ambiente):
    cliente, Sessao, _ = ambiente
    cliente.post("/api/ingest", headers=auth(), json=payload())
    r = cliente.post("/api/ingest", headers=auth(), json=payload())
    assert r.json()["criados"] == 0
    with Sessao() as s:
        assert s.query(Item).count() == 3


def test_sem_arvore_reconhecivel_e_422(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/ingest", headers=auth(), json=payload(capturas=[{"ok": True}]))
    assert r.status_code == 422
    assert "estrutura" in r.json()["detail"].lower()


def test_sem_capturas_e_400(ambiente):
    cliente, _, _ = ambiente
    assert cliente.post("/api/ingest", headers=auth(), json=payload(capturas=[])).status_code == 400


def test_sem_token_e_401(ambiente):
    cliente, _, _ = ambiente
    assert cliente.post("/api/ingest", json=payload()).status_code == 401


def test_categoria_ausente_usa_sem_categoria(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/ingest", headers=auth(), json=payload(categoria=None))
    assert r.json()["categoria"] == "Sem categoria"


def test_titulo_ausente_usa_a_url(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/ingest", headers=auth(), json=payload(titulo=None))
    assert r.json()["nome"]
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ingest.py`
Esperado: FAIL — `criar_app()` não aceita `credenciais`.

- [ ] **Step 3: Passar cookies ao download em `backend/vtower/pipeline.py`**

Acrescentar ao bloco de imports:

```python
from vtower.credentials import Cookie, cookiefile_temporario
```

E substituir a função `baixar_item` inteira por:

```python
def baixar_item(
    sessao: Session,
    item: Item,
    settings: Settings,
    *,
    on_progress: Callable[[Progresso], None] | None = None,
    downloader: Callable[..., object] = baixar,
    cookies: tuple[Cookie, ...] | None = None,
) -> Item:
    """Move o item por downloading -> downloaded, ou o marca failed com motivo."""
    validar_transicao(item.estado, Estado.DOWNLOADING)
    item.estado = Estado.DOWNLOADING
    sessao.flush()

    destino = resolver_colisao(caminho_do_item(item, settings))

    try:
        # O cookiefile existe so durante o download e some no `finally` do
        # context manager, inclusive se o download explodir.
        with cookiefile_temporario(cookies or ()) as arquivo_cookies:
            resultado = downloader(
                item.source_url,
                destino,
                settings.formato_preferido,
                on_progress=on_progress,
                cookiefile=arquivo_cookies,
            )
    except FalhaDownload as falha:
        item.estado = Estado.FAILED
        item.failure_kind = falha.kind
        item.failure_msg = falha.mensagem
        item.tentativas += 1
        sessao.flush()
        raise

    item.estado = Estado.DOWNLOADED
    item.local_path = str(resultado.caminho)
    item.bytes_local = resultado.bytes
    item.failure_kind = None
    item.failure_msg = None
    sessao.flush()
    return item
```

- [ ] **Step 4: Fazer a fila entregar os cookies, em `backend/vtower/fila.py`**

Acrescentar ao import:

```python
from vtower.credentials import CredentialStore
```

No `__init__`, acrescentar o parâmetro e o atributo:

```python
        backoff_fn: Callable[[int], float] = backoff_segundos,
        credenciais: CredentialStore | None = None,
    ) -> None:
        self._Sessao = sessionmaker_
        self._broker = broker
        self._credenciais = credenciais
```

E em `_executar`, trocar a chamada de download:

```python
            try:
                if tarefa.tipo == DOWNLOAD:
                    cookies = (
                        self._credenciais.obter(tarefa.projeto_id)
                        if self._credenciais is not None
                        else None
                    )
                    self._baixar(sessao, item, settings, cookies=cookies)
                else:
                    self._subir(sessao, item, settings)
```

- [ ] **Step 5: Acrescentar a rota em `backend/vtower/api/app.py`**

Nos imports:

```python
from vtower.captura import ArvoreCapturada
from vtower.credentials import Cookie, CredentialStore
from vtower.deteccao import melhor_arvore
```

Trocar a assinatura:

```python
def criar_app(sessionmaker_, *, fila: Fila, broker: Broker, credenciais: CredentialStore) -> FastAPI:
```

E acrescentar, logo depois da rota `/api/resolve`:

```python
    def _url_da_aula(identificador: str, base_url: str) -> str:
        """Identificador pode ser hash relativo ou URL pronta."""
        if identificador.startswith(("http://", "https://")):
            return identificador
        if not base_url:
            return identificador
        return base_url.rstrip("/") + "/" + identificador.lstrip("/")

    @app.post("/api/ingest", dependencies=protegido)
    def ingest(corpo: dict = Body(default={})) -> dict:
        capturas = corpo.get("capturas") or []
        if not capturas:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "nenhuma captura recebida")

        modulos = melhor_arvore(capturas)
        if not modulos:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "nao reconheci a estrutura do curso nas capturas — "
                "abra a pagina do curso, deixe a lista de aulas carregar e tente de novo",
            )

        origem = str(corpo.get("origem_url") or "")
        base_url = str(corpo.get("base_url") or "")

        modulos = tuple(
            dataclasses.replace(
                m,
                aulas=tuple(
                    dataclasses.replace(a, url=_url_da_aula(a.url, base_url)) for a in m.aulas
                ),
            )
            for m in modulos
        )

        arvore = ArvoreCapturada(
            plataforma=str(corpo.get("plataforma") or "generico"),
            projeto_nome=str(corpo.get("titulo") or origem or "Curso sem nome"),
            origem_url=origem or None,
            modulos=modulos,
        )

        with sessionmaker_() as sessao:
            r = ingerir_detalhado(
                sessao, arvore, categoria=str(corpo.get("categoria") or "Sem categoria")
            )
            # A captura veio de uma sessao valida: se o projeto estava marcado
            # para reautenticar, acabou de deixar de estar.
            r.projeto.precisa_reautenticar = False
            projeto_id = r.projeto.id
            saida = {
                "id": projeto_id,
                "nome": r.projeto.nome,
                "categoria": r.projeto.categoria,
                "modulos": len(r.projeto.modules),
                "criados": r.criados,
                "atualizados": r.atualizados,
                "removidos": r.removidos,
            }
            sessao.commit()

        brutos = corpo.get("cookies") or []
        if brutos:
            credenciais.guardar(
                projeto_id,
                [
                    Cookie(
                        name=str(c.get("name", "")),
                        value=str(c.get("value", "")),
                        domain=str(c.get("domain", "")),
                        path=str(c.get("path") or "/"),
                        secure=bool(c.get("secure", False)),
                        http_only=bool(c.get("httpOnly", c.get("http_only", False))),
                        expires=int(c.get("expirationDate") or c.get("expires") or 0),
                    )
                    for c in brutos
                    if c.get("name")
                ],
            )

        # A resposta nunca menciona cookie: quem mandou ja os tem.
        return saida
```

- [ ] **Step 6: Ligar o store em `backend/vtower/servidor.py`**

```python
from vtower.credentials import CredentialStore
```

E dentro de `montar`:

```python
    broker = Broker()
    credenciais = CredentialStore()
    fila = Fila(Sessao, broker, credenciais=credenciais)
    fila.iniciar()

    return criar_app(Sessao, fila=fila, broker=broker, credenciais=credenciais), fila
```

- [ ] **Step 7: Atualizar as fixtures dos testes existentes**

Em `backend/tests/test_api.py`, `test_api_fila.py`, `test_sse.py`, `test_web.py` e `test_ui.py`, toda chamada a `criar_app(...)` ganha `credenciais=CredentialStore()`, com o import correspondente. Exemplo:

```python
from vtower.credentials import CredentialStore
...
    criar_app(Sessao, fila=fila, broker=broker, credenciais=CredentialStore())
```

- [ ] **Step 8: Rodar tudo**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ingest.py -v`
Esperado: todos passam.

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam.

- [ ] **Step 9: Commit**

```bash
git add backend/
git commit -m "feat: POST /api/ingest e cookies de sessao no download" \
  -m "A resposta nunca devolve cookie, e o cookiefile some no finally, inclusive se o download explodir" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 4: A extensão

**Files:**
- Create: `extension/manifest.json`
- Create: `extension/interceptor.js`
- Create: `extension/ponte.js`
- Create: `extension/background.js`
- Create: `extension/popup.html`, `extension/popup.js`
- Create: `extension/options.html`, `extension/options.js`
- Create: `extension/estilo.css`
- Test: `backend/tests/test_extensao.py`

**Interfaces:** nenhuma para o Python. A extensão só fala HTTP.

A parte que não é óbvia: **content script não enxerga o `fetch` da página.** Ele roda num "mundo isolado" que compartilha o DOM mas não o contexto JavaScript. Por isso são dois scripts:

- `interceptor.js` roda em `world: "MAIN"` — envolve `fetch` e `XMLHttpRequest`, e manda o que capturou por `window.postMessage`
- `ponte.js` roda em `world: "ISOLATED"` — ouve o `postMessage` e repassa ao background, que é quem tem acesso a `chrome.*`

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_extensao.py`:

```python
"""A extensao nao tem test runner, entao o que se verifica aqui e o contrato:
o manifesto declara o que precisa, e o codigo nao carrega logica que deveria
morar no backend.
"""

import json
import re
from pathlib import Path

import pytest

EXT = Path(__file__).resolve().parents[2] / "extension"


@pytest.fixture
def manifesto() -> dict:
    return json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))


def test_manifesto_e_mv3(manifesto):
    assert manifesto["manifest_version"] == 3


def test_permissoes_minimas(manifesto):
    """Cookies para a sessao, storage para o token. Nada alem."""
    assert set(manifesto["permissions"]) == {"cookies", "storage"}


def test_host_permissions_cobrem_hotmart_e_o_backend(manifesto):
    hosts = " ".join(manifesto["host_permissions"])
    assert "hotmart.com" in hosts
    assert "127.0.0.1" in hosts


def test_nao_pede_acesso_a_todos_os_sites(manifesto):
    """<all_urls> daria acesso a internet inteira para baixar um curso."""
    hosts = " ".join(manifesto["host_permissions"])
    assert "<all_urls>" not in hosts
    assert "*://*/*" not in hosts


def test_interceptor_roda_no_mundo_principal(manifesto):
    """Content script no mundo isolado nao enxerga o fetch da pagina."""
    scripts = manifesto["content_scripts"]
    principal = [s for s in scripts if s.get("world") == "MAIN"]
    assert len(principal) == 1
    assert principal[0]["js"] == ["interceptor.js"]
    assert principal[0]["run_at"] == "document_start"


def test_ponte_roda_isolada(manifesto):
    scripts = manifesto["content_scripts"]
    isolados = [s for s in scripts if s.get("world") != "MAIN"]
    assert len(isolados) == 1
    assert isolados[0]["js"] == ["ponte.js"]


def test_todos_os_arquivos_declarados_existem(manifesto):
    citados = set(re.findall(r'"([\w./-]+\.(?:js|html|css|png))"',
                             json.dumps(manifesto)))
    for arquivo in citados:
        assert (EXT / arquivo).is_file(), f"declarado no manifesto e ausente: {arquivo}"


def test_interceptor_nao_interpreta_o_curso():
    """Toda a logica de achar modulo mora no backend, em Python testavel."""
    codigo = (EXT / "interceptor.js").read_text(encoding="utf-8")
    for palavra in ("modules", "lessons", "pages", "modulo", "aula"):
        assert palavra not in codigo.lower(), f"interceptor nao deve conhecer {palavra!r}"


def test_background_nao_interpreta_o_curso():
    codigo = (EXT / "background.js").read_text(encoding="utf-8")
    for palavra in ("modules", "lessons", "pages"):
        assert palavra not in codigo.lower(), f"background nao deve conhecer {palavra!r}"


def test_interceptor_preserva_a_resposta_da_pagina():
    """Ler o corpo sem clonar quebraria o site do usuario."""
    codigo = (EXT / "interceptor.js").read_text(encoding="utf-8")
    assert ".clone()" in codigo


def test_extensao_manda_authorization():
    codigo = (EXT / "background.js").read_text(encoding="utf-8")
    assert "Authorization" in codigo
    assert "Bearer" in codigo
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_extensao.py`
Esperado: FAIL — a pasta `extension/` não existe.

- [ ] **Step 3: Criar `extension/manifest.json`**

```json
{
    "manifest_version": 3,
    "name": "vTower",
    "version": "0.1.0",
    "description": "Envia a estrutura de um curso para o vTower.",
    "permissions": ["cookies", "storage"],
    "host_permissions": [
        "https://*.hotmart.com/*",
        "http://127.0.0.1/*"
    ],
    "background": {
        "service_worker": "background.js"
    },
    "action": {
        "default_popup": "popup.html",
        "default_title": "Enviar curso para o vTower"
    },
    "options_page": "options.html",
    "content_scripts": [
        {
            "matches": ["https://*.hotmart.com/*"],
            "js": ["interceptor.js"],
            "world": "MAIN",
            "run_at": "document_start",
            "all_frames": true
        },
        {
            "matches": ["https://*.hotmart.com/*"],
            "js": ["ponte.js"],
            "run_at": "document_start",
            "all_frames": true
        }
    ]
}
```

- [ ] **Step 4: Criar `extension/interceptor.js`**

```javascript
// Roda no MUNDO PRINCIPAL da pagina: e o unico lugar de onde da para ver o
// `fetch` que o site faz. Um content script comum roda isolado e nao veria
// nada disso.
//
// Este arquivo nao sabe o que e um curso. Ele so pega JSON e entrega.

(() => {
    "use strict";

    const MARCA = "vtower:captura";
    const TAMANHO_MAXIMO = 4 * 1024 * 1024;

    function entregar(url, texto) {
        try {
            if (!texto || texto.length > TAMANHO_MAXIMO) return;
            const dados = JSON.parse(texto);
            if (dados === null || typeof dados !== "object") return;
            window.postMessage({ marca: MARCA, url, dados }, window.location.origin);
        } catch {
            // Nao era JSON, ou a pagina fechou. Seguir em frente e o certo:
            // esta funcao nunca pode quebrar o site do usuario.
        }
    }

    const fetchOriginal = window.fetch;
    window.fetch = async function (...args) {
        const resposta = await fetchOriginal.apply(this, args);
        try {
            const tipo = resposta.headers.get("content-type") || "";
            if (tipo.includes("json")) {
                // Clonar e obrigatorio: ler o corpo original consumiria o
                // stream e a pagina receberia uma resposta vazia.
                resposta.clone().text().then((t) => entregar(resposta.url, t));
            }
        } catch { /* ignorado de proposito */ }
        return resposta;
    };

    const abrirOriginal = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function (metodo, url, ...resto) {
        this.addEventListener("load", () => {
            try {
                const tipo = this.getResponseHeader("content-type") || "";
                if (tipo.includes("json") && typeof this.responseText === "string") {
                    entregar(String(url), this.responseText);
                }
            } catch { /* ignorado de proposito */ }
        });
        return abrirOriginal.call(this, metodo, url, ...resto);
    };
})();
```

- [ ] **Step 5: Criar `extension/ponte.js`**

```javascript
// Mundo isolado: ouve o interceptor e repassa ao background, que e quem
// tem acesso a chrome.*.

(() => {
    "use strict";

    const MARCA = "vtower:captura";

    window.addEventListener("message", (evento) => {
        if (evento.source !== window) return;
        const msg = evento.data;
        if (!msg || msg.marca !== MARCA) return;

        chrome.runtime.sendMessage({
            tipo: "captura",
            url: msg.url,
            dados: msg.dados,
            titulo: document.title,
            pagina: window.location.href
        }).catch(() => {
            // O service worker hiberna; a proxima captura o acorda.
        });
    });
})();
```

- [ ] **Step 6: Criar `extension/background.js`**

```javascript
// Junta as capturas por aba, pega os cookies e manda tudo bruto para o
// vTower. Nao interpreta nada: quem entende de curso e o backend.

const MAX_POR_ABA = 40;
const capturas = new Map();   // abaId -> {itens, titulo, pagina}

function registrar(abaId, msg) {
    const atual = capturas.get(abaId) ?? { itens: [], titulo: "", pagina: "" };
    atual.itens.push(msg.dados);
    if (atual.itens.length > MAX_POR_ABA) atual.itens.shift();
    atual.titulo = msg.titulo || atual.titulo;
    atual.pagina = msg.pagina || atual.pagina;
    capturas.set(abaId, atual);

    chrome.action.setBadgeText({ tabId: abaId, text: String(atual.itens.length) });
    chrome.action.setBadgeBackgroundColor({ tabId: abaId, color: "#D9A05B" });
}

chrome.runtime.onMessage.addListener((msg, remetente, responder) => {
    if (msg?.tipo === "captura" && remetente.tab?.id != null) {
        registrar(remetente.tab.id, msg);
        return false;
    }

    if (msg?.tipo === "estado") {
        const atual = capturas.get(msg.abaId);
        responder({
            capturas: atual?.itens.length ?? 0,
            titulo: atual?.titulo ?? "",
            pagina: atual?.pagina ?? ""
        });
        return true;
    }

    if (msg?.tipo === "enviar") {
        enviar(msg.abaId, msg.categoria).then(responder);
        return true;   // resposta assincrona
    }

    return false;
});

chrome.tabs.onRemoved.addListener((abaId) => capturas.delete(abaId));

async function config() {
    const { servidor, token } = await chrome.storage.local.get(["servidor", "token"]);
    return { servidor: servidor || "http://127.0.0.1:8765", token: token || "" };
}

function baseDeConteudo(pagina) {
    // .../content/<hash> -> .../content/   |   .../products/1 -> .../products/1/content/
    const corte = pagina.indexOf("/content/");
    if (corte !== -1) return pagina.slice(0, corte + "/content/".length);
    return pagina.replace(/\/+$/, "") + "/content/";
}

async function enviar(abaId, categoria) {
    const atual = capturas.get(abaId);
    if (!atual || !atual.itens.length) {
        return { ok: false, erro: "Nada capturado ainda. Abra o curso e deixe a lista de aulas carregar." };
    }

    const { servidor, token } = await config();
    if (!token) {
        return { ok: false, erro: "Falta o token. Abra as opções da extensão e cole o que está em Ajustes." };
    }

    const cookies = await chrome.cookies.getAll({ domain: "hotmart.com" });

    try {
        const resposta = await fetch(`${servidor}/api/ingest`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },
            body: JSON.stringify({
                plataforma: "hotmart",
                origem_url: atual.pagina,
                titulo: atual.titulo.replace(/\s*[|–-]\s*Hotmart.*$/i, "").trim(),
                categoria: categoria || null,
                base_url: baseDeConteudo(atual.pagina),
                capturas: atual.itens,
                cookies
            })
        });

        const corpo = await resposta.json().catch(() => ({}));
        if (!resposta.ok) {
            return { ok: false, erro: corpo.detail || `O vTower respondeu ${resposta.status}.` };
        }
        return { ok: true, dados: corpo };
    } catch {
        return { ok: false, erro: "Não consegui falar com o vTower. Ele está aberto?" };
    }
}
```

- [ ] **Step 7: Criar `extension/estilo.css`**

```css
:root {
    --ground: #14161d;
    --surface: #1b1e27;
    --line: #2a2f3c;
    --paper: #e8e3d9;
    --muted: #8a8f9e;
    --aqui: #d9a05b;
    --falha: #c96a5c;
    --la: #6fa8b8;
}

body {
    width: 320px;
    margin: 0;
    padding: 16px;
    background: var(--ground);
    color: var(--paper);
    font: 13px/1.45 ui-sans-serif, system-ui, sans-serif;
}

body.opcoes {
    width: 420px;
}

h1 {
    margin: 0 0 12px;
    font-size: 11px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--muted);
}

.curso {
    margin-bottom: 12px;
    font-weight: 500;
}

label {
    display: block;
    margin-bottom: 4px;
    font-size: 11px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--muted);
}

input {
    width: 100%;
    box-sizing: border-box;
    padding: 7px 9px;
    margin-bottom: 12px;
    border: 1px solid var(--line);
    border-radius: 3px;
    background: var(--surface);
    color: var(--paper);
    font: inherit;
}

input:focus {
    outline: none;
    border-color: var(--aqui);
}

button {
    width: 100%;
    padding: 9px;
    border: 1px solid var(--line);
    border-radius: 3px;
    background: var(--surface);
    color: var(--paper);
    font: inherit;
    cursor: pointer;
}

button:hover:not(:disabled) {
    border-color: var(--aqui);
}

button:disabled {
    opacity: 0.5;
    cursor: default;
}

.aviso {
    margin-top: 12px;
    padding: 8px 10px;
    border-radius: 3px;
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

.rodape {
    margin-top: 12px;
    font-size: 11px;
    color: var(--muted);
}
```

- [ ] **Step 8: Criar `extension/popup.html` e `extension/popup.js`**

`popup.html`:

```html
<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="estilo.css">
</head>
<body>
<h1>vTower</h1>
<div class="curso" id="curso">Lendo a página...</div>
<label for="categoria">Categoria</label>
<input id="categoria" placeholder="Cripto">
<button id="enviar" disabled>Enviar curso</button>
<div id="resposta"></div>
<div class="rodape" id="rodape"></div>
<script src="popup.js"></script>
</body>
</html>
```

`popup.js`:

```javascript
const curso = document.getElementById("curso");
const botao = document.getElementById("enviar");
const categoria = document.getElementById("categoria");
const resposta = document.getElementById("resposta");
const rodape = document.getElementById("rodape");

function avisar(tom, texto) {
    resposta.innerHTML = "";
    const el = document.createElement("div");
    el.className = "aviso";
    el.dataset.tom = tom;
    el.textContent = texto;
    resposta.append(el);
}

async function abaAtual() {
    const [aba] = await chrome.tabs.query({ active: true, currentWindow: true });
    return aba;
}

(async () => {
    const aba = await abaAtual();

    if (!aba?.url?.includes("hotmart.com")) {
        curso.textContent = "Abra a página de um curso da Hotmart.";
        return;
    }

    const estado = await chrome.runtime.sendMessage({ tipo: "estado", abaId: aba.id });
    curso.textContent = estado.titulo || aba.title || "Curso sem título";
    rodape.textContent = `${estado.capturas} resposta(s) capturada(s)`;

    if (!estado.capturas) {
        avisar("erro", "Nada capturado. Recarregue a página do curso e espere a lista de aulas aparecer.");
        return;
    }

    const { categoria: salva } = await chrome.storage.local.get("categoria");
    if (salva) categoria.value = salva;
    botao.disabled = false;
})();

botao.addEventListener("click", async () => {
    const aba = await abaAtual();
    botao.disabled = true;
    botao.textContent = "Enviando...";
    await chrome.storage.local.set({ categoria: categoria.value });

    const r = await chrome.runtime.sendMessage({
        tipo: "enviar",
        abaId: aba.id,
        categoria: categoria.value
    });

    botao.textContent = "Enviar curso";
    if (!r.ok) {
        avisar("erro", r.erro);
        botao.disabled = false;
        return;
    }

    const d = r.dados;
    avisar("ok", `${d.nome}: ${d.modulos} módulo(s), ${d.criados} aula(s) nova(s).`);
    rodape.textContent = "Abra o vTower para baixar.";
});
```

- [ ] **Step 9: Criar `extension/options.html` e `extension/options.js`**

`options.html`:

```html
<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="estilo.css">
</head>
<body class="opcoes">
<h1>vTower — opções</h1>
<label for="servidor">Endereço do vTower</label>
<input id="servidor" value="http://127.0.0.1:8765">
<label for="token">Token</label>
<input id="token" type="password" placeholder="cole o token da aba Ajustes">
<button id="salvar">Salvar</button>
<div id="resposta"></div>
<div class="rodape">O token está na aba Ajustes do vTower, em Token da extensão.</div>
<script src="options.js"></script>
</body>
</html>
```

`options.js`:

```javascript
const servidor = document.getElementById("servidor");
const token = document.getElementById("token");
const resposta = document.getElementById("resposta");

(async () => {
    const dados = await chrome.storage.local.get(["servidor", "token"]);
    if (dados.servidor) servidor.value = dados.servidor;
    if (dados.token) token.value = dados.token;
})();

document.getElementById("salvar").addEventListener("click", async () => {
    const endereco = servidor.value.replace(/\/+$/, "");
    await chrome.storage.local.set({ servidor: endereco, token: token.value.trim() });

    resposta.innerHTML = "";
    const el = document.createElement("div");
    el.className = "aviso";

    try {
        const r = await fetch(`${endereco}/api/projects`, {
            headers: { "Authorization": `Bearer ${token.value.trim()}` }
        });
        el.dataset.tom = r.ok ? "ok" : "erro";
        el.textContent = r.ok
            ? "Salvo. O vTower respondeu."
            : (r.status === 401 ? "Salvo, mas o token foi recusado." : `O vTower respondeu ${r.status}.`);
    } catch {
        el.dataset.tom = "erro";
        el.textContent = "Salvo, mas não consegui falar com o vTower. Ele está aberto?";
    }
    resposta.append(el);
});
```

- [ ] **Step 10: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_extensao.py -v`
Esperado: todos passam.

- [ ] **Step 11: Rodar a suíte inteira**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam.

- [ ] **Step 12: Commit**

```bash
git add extension/ backend/tests/test_extensao.py
git commit -m "feat: extensao que captura a arvore do curso e a sessao" \
  -m "interceptor.js roda em world MAIN porque content script isolado nao enxerga o fetch da pagina" \
  -m "A extensao nao interpreta nada: manda o JSON bruto e o backend descobre a estrutura" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 5: Instalar e verificar contra o curso real

Esta tarefa é manual e precisa de você. É também a única que exercita o caminho completo contra a Hotmart de verdade.

- [ ] **Step 1: Subir o vTower**

Duplo-clique em `vTower.bat`. Vá na aba **Ajustes**, seção **Token da extensão**, e clique em **Copiar**.

- [ ] **Step 2: Carregar a extensão**

1. Abra `chrome://extensions`
2. Ligue **Modo do desenvolvedor** (canto superior direito)
3. **Carregar sem compactação** → escolha a pasta `C:\Users\Coletex\Desktop\vtower\extension`
4. Anote o **ID** que aparece no cartão da extensão

- [ ] **Step 3: Configurar o token**

No cartão da extensão, **Detalhes → Opções da extensão**. Cole o token, confira que o endereço é `http://127.0.0.1:8765`, e clique em **Salvar**.

Esperado: *"Salvo. O vTower respondeu."*

Se disser que o token foi recusado, o token está errado — copie de novo da aba Ajustes.

- [ ] **Step 4: Capturar o curso**

1. Abra o curso na Hotmart, já logado
2. **Recarregue a página** (F5) — a extensão precisa estar ouvindo desde o começo do carregamento
3. Espere a lista de aulas aparecer na barra lateral
4. O ícone da extensão mostra um número âmbar: são as respostas capturadas

Se o número ficar em zero, a página não fez nenhuma chamada JSON enquanto a extensão ouvia. Recarregue de novo.

- [ ] **Step 5: Enviar**

Clique no ícone da extensão, preencha a **Categoria** e clique em **Enviar curso**.

Esperado: *"Criptocampos Comunidade: 9 módulo(s), 47 aula(s) nova(s)."*

**Se disser "não reconheci a estrutura do curso":** o localizador heurístico não achou a árvore. Isso é informação, não fracasso — significa que a Hotmart usa uma forma que não previmos. Nesse caso, capture o payload para eu olhar:

```javascript
// Cole no console de chrome://extensions → service worker da extensão:
chrome.tabs.query({active: true, currentWindow: true}, async ([aba]) => {
    const e = await chrome.runtime.sendMessage({tipo: "estado", abaId: aba.id});
    console.log(JSON.stringify(e, null, 2));
});
```

- [ ] **Step 6: Conferir na Biblioteca**

Abra `http://127.0.0.1:8765`. O curso deve aparecer com a hierarquia certa: Categoria › Projeto › Módulos numerados › Aulas, todas com as duas células vazias.

Verifique que os **nomes dos módulos e a ordem das aulas** batem com o que a Hotmart mostra. Se a ordem estiver trocada, é a heurística de ordenação que precisa de ajuste.

- [ ] **Step 7: Baixar uma aula só, primeiro**

Não mande o curso inteiro de cara. Na Biblioteca, clique em **Baixar** e deixe a fila pegar a primeira aula.

Três desfechos possíveis:

| Resultado | O que significa |
|---|---|
| Célula do disco preenche | Funcionou. Pode soltar o curso inteiro. |
| `auth: HTTP Error 403` | Os cookies não bastaram. Recapture e envie de novo. |
| `drm: ...` | O curso usa DRM. Limite conhecido, sem contorno. |

- [ ] **Step 8: Registrar o que aconteceu**

Anote o desfecho. Se o curso inteiro baixou e subiu, a Fase 4 está concluída e o projeto fechado. Se algo falhou, o que falhou define a Fase 4b.

---

## Estado ao final da Fase 4

O ciclo que motivou o projeto, fechado:

1. Abre o curso na Hotmart, logado
2. Clica na extensão → **Enviar curso**
3. Abre o vTower → **Baixar**
4. As aulas descem organizadas em `Categoria/Projeto/Módulo/Aula.mp4`
5. Sobem para o Drive, verificadas por tamanho e hash
6. Quando o disco apertar, **Liberar espaço** apaga só o que já está seguro na nuvem

## O que fica de fora, e por quê

- **DRM.** Decisão de escopo desde o spec, não uma limitação técnica a resolver depois.
- **Outras plataformas.** A arquitetura aceita: o `deteccao.py` é genérico e o `ingest` não é específico de Hotmart. Só faltaria acrescentar o domínio ao manifesto.
- **Fallback por DOM.** O spec previa ler a barra lateral se a API mudasse. Fica de fora até ser necessário: construir um segundo caminho para um problema que ainda não aconteceu é adivinhação, e a mensagem de erro da Task 5 já diz o que fazer quando acontecer.
