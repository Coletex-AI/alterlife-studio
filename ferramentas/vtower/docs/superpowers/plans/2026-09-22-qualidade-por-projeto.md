# Qualidade de vídeo por projeto — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cada curso guarda sua própria qualidade de download, escolhida num menu curto, com "Padrão" herdando o formato global que já existe.

**Architecture:** Uma coluna `qualidade` em `Project` guarda um rótulo curto (`"720p"`), não a string do yt-dlp. Uma função pura traduz rótulo para formato na hora do download. Como o projeto não tem Alembic, um `ALTER TABLE` idempotente na inicialização acrescenta a coluna ao banco que já existe.

**Tech Stack:** Python 3.13, SQLAlchemy 2 (Mapped/mapped_column), SQLite, FastAPI, pytest, JavaScript ES modules sem framework, Playwright.

## Global Constraints

- Comentários e mensagens em português. Identificadores sem acento; texto de interface com acento normal.
- Não reiniciar o servidor: há downloads em andamento. Tudo aqui vale no próximo start, e a coluna pode nascer com o programa rodando.
- Rótulos válidos, exatamente estes: `""`, `"1080p"`, `"720p"`, `"480p"`, `"audio"`.
- `formato_de_qualidade` nunca levanta exceção: rótulo desconhecido devolve o padrão.
- Suíte completa: `.venv/Scripts/python.exe -m pytest -q -m "not rede and not rclone"` — 440 passando hoje.
- Testes de UI sozinhos: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q` — 23 hoje.

---

### Task 1: A tradução de rótulo para formato

**Files:**
- Modify: `backend/vtower/config.py` (acrescenta depois de `FORMATO_PADRAO`, linha 12)
- Test: `backend/tests/test_config.py`

**Interfaces:**
- Consumes: `FORMATO_PADRAO` de `config.py`
- Produces:
  - `QUALIDADES: dict[str, str]` — rótulo para formato do yt-dlp
  - `formato_de_qualidade(qualidade: str, padrao: str) -> str`
  - `QUALIDADE_AUDIO: str` — o rótulo `"audio"`, para quem precisa compará-lo sem repetir a literal

- [ ] **Step 1: Escrever o teste que falha**

No fim de `backend/tests/test_config.py`:

```python
def test_formato_de_qualidade_traduz_os_rotulos_conhecidos():
    from vtower.config import formato_de_qualidade

    assert "height<=720" in formato_de_qualidade("720p", "PADRAO")
    assert "height<=1080" in formato_de_qualidade("1080p", "PADRAO")
    assert "height<=480" in formato_de_qualidade("480p", "PADRAO")
    assert "bestaudio" in formato_de_qualidade("audio", "PADRAO")


def test_formato_de_qualidade_cai_no_padrao():
    """Vazio, ausente ou estranho: o download acontece, com o formato global."""
    from vtower.config import formato_de_qualidade

    assert formato_de_qualidade("", "PADRAO") == "PADRAO"
    assert formato_de_qualidade(None, "PADRAO") == "PADRAO"
    assert formato_de_qualidade("4k-ultra-hd", "PADRAO") == "PADRAO"


def test_qualidade_audio_nao_pede_video():
    from vtower.config import formato_de_qualidade

    assert "bestvideo" not in formato_de_qualidade("audio", "PADRAO")
```

- [ ] **Step 2: Rodar para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_config.py -q -k qualidade`
Expected: FAIL — `ImportError: cannot import name 'formato_de_qualidade'`

- [ ] **Step 3: Implementar**

Em `backend/vtower/config.py`, logo depois da linha `FORMATO_PADRAO = ...`:

```python
#: Rotulo curto -> formato do yt-dlp. O banco guarda o rotulo, nao a string:
#: quando o formato ideal mudar, muda aqui e vale para todos os projetos que
#: ja existem.
QUALIDADES = {
    "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
    "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
    "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
    "audio": "bestaudio[ext=m4a]/bestaudio",
}

#: O rotulo do audio, para nao repetir a literal por ai.
QUALIDADE_AUDIO = "audio"


def formato_de_qualidade(qualidade: str | None, padrao: str) -> str:
    """Traduz o rotulo guardado no projeto para o formato do yt-dlp.

    Nunca levanta: rotulo vazio, ausente ou desconhecido devolve `padrao`. Um
    valor estranho no banco degrada para o comportamento de sempre, em vez de
    derrubar o download.
    """
    return QUALIDADES.get(qualidade or "", padrao)
```

- [ ] **Step 4: Rodar para ver passar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_config.py -q`
Expected: PASS, todos.

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/config.py backend/tests/test_config.py
git commit -m "feat(config): traduzir rotulo de qualidade para formato do yt-dlp" \
  -m "O banco guarda a intencao (720p), nao a string. Quando o formato ideal mudar, muda num lugar so." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 2: A coluna e a migração

**Files:**
- Modify: `backend/vtower/models.py` (classe `Project`, depois de `precisa_reautenticar`, linha 30)
- Modify: `backend/vtower/db.py` (acrescenta `garantir_colunas` e chama em `inicializar`)
- Test: `backend/tests/test_models.py`

**Interfaces:**
- Consumes: `Engine` de sqlalchemy
- Produces:
  - `Project.qualidade: Mapped[str]` — default `""`
  - `garantir_colunas(engine: Engine) -> None` em `db.py`

- [ ] **Step 1: Escrever os testes que falham**

No fim de `backend/tests/test_models.py`:

```python
def test_projeto_nasce_com_qualidade_padrao(sessao):
    """Quem nao escolhe herda o formato global — o comportamento de sempre."""
    from vtower.models import Project

    p = Project(nome="Curso", categoria="X", plataforma="youtube")
    sessao.add(p)
    sessao.commit()

    assert p.qualidade == ""


def test_garantir_colunas_acrescenta_a_coluna_a_um_banco_antigo(tmp_path):
    """O create_all cria tabelas que faltam, nunca colunas. Esta funcao sim."""
    import sqlite3

    from sqlalchemy import create_engine, text

    from vtower.db import garantir_colunas

    caminho = tmp_path / "antigo.db"
    # Esquema de antes da coluna existir, com dado dentro.
    con = sqlite3.connect(caminho)
    con.execute(
        "CREATE TABLE project (id INTEGER PRIMARY KEY, nome TEXT, categoria TEXT,"
        " plataforma TEXT, origem_url TEXT, precisa_reautenticar BOOLEAN, criado_em DATETIME)"
    )
    con.execute("INSERT INTO project (id, nome, categoria, plataforma) VALUES (1, 'Antigo', 'X', 'hotmart')")
    con.commit()
    con.close()

    engine = create_engine(f"sqlite:///{caminho}")
    garantir_colunas(engine)

    with engine.connect() as c:
        colunas = [linha[1] for linha in c.execute(text("PRAGMA table_info(project)"))]
        assert "qualidade" in colunas
        # E o acervo continua la.
        nomes = [linha[0] for linha in c.execute(text("SELECT nome FROM project"))]
        assert nomes == ["Antigo"]


def test_garantir_colunas_e_idempotente(tmp_path):
    """Roda em toda inicializacao: rodar duas vezes nao pode explodir."""
    from sqlalchemy import create_engine, text

    from vtower.db import garantir_colunas
    from vtower.models import Base

    engine = create_engine(f"sqlite:///{tmp_path / 'novo.db'}")
    Base.metadata.create_all(engine)

    garantir_colunas(engine)
    garantir_colunas(engine)

    with engine.connect() as c:
        colunas = [linha[1] for linha in c.execute(text("PRAGMA table_info(project)"))]
        assert colunas.count("qualidade") == 1
```

A fixture `sessao` vem de `backend/tests/conftest.py` e já é a que os outros testes do arquivo usam.

- [ ] **Step 2: Rodar para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_models.py -q -k "qualidade or garantir_colunas"`
Expected: FAIL — `ImportError: cannot import name 'garantir_colunas'` e `AttributeError` em `p.qualidade`.

- [ ] **Step 3: Acrescentar a coluna ao modelo**

Em `backend/vtower/models.py`, na classe `Project`, depois da linha `precisa_reautenticar`:

```python
    #: Rotulo curto de qualidade. Vazio = herda o formato global de Settings.
    qualidade: Mapped[str] = mapped_column(default="")
```

- [ ] **Step 4: Escrever a migração**

Em `backend/vtower/db.py`, depois de `criar_sessionmaker`:

```python
#: Colunas acrescentadas a tabelas que ja existiam em bancos de usuarios.
#: O `create_all` cria tabelas faltantes, nunca colunas — um banco antigo
#: quebraria com "no such column" na primeira consulta.
#:
#: Isto e deliberadamente pequeno. Se um dia a lista crescer, ou aparecer
#: mudanca que nao seja "acrescentar coluna com default", e hora de adotar uma
#: ferramenta de migracao de verdade em vez de esticar esta.
_COLUNAS_NOVAS: tuple[tuple[str, str, str], ...] = (
    ("project", "qualidade", "TEXT NOT NULL DEFAULT ''"),
)


def garantir_colunas(engine: Engine) -> None:
    """Acrescenta colunas que faltam. Idempotente: roda em toda inicializacao."""
    with engine.begin() as conexao:
        for tabela, coluna, tipo in _COLUNAS_NOVAS:
            existentes = {
                linha[1]
                for linha in conexao.execute(text(f"PRAGMA table_info({tabela})"))
            }
            if not existentes or coluna in existentes:
                continue
            conexao.execute(text(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}"))
```

E no topo do arquivo, na linha do import do sqlalchemy, acrescentar `text`:

```python
from sqlalchemy import Engine, create_engine, event, text
```

- [ ] **Step 5: Chamar na inicialização**

Em `backend/vtower/db.py`, dentro de `inicializar`, entre o `create_all` e o `return`:

```python
def inicializar(db_path: Path) -> sessionmaker[Session]:
    """Cria o arquivo, o esquema e devolve a fabrica de sessoes."""
    engine = criar_engine(db_path)
    Base.metadata.create_all(engine)
    garantir_colunas(engine)
    return criar_sessionmaker(engine)
```

- [ ] **Step 6: Rodar os testes**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_models.py backend/tests/test_config.py -q`
Expected: PASS, todos.

- [ ] **Step 7: Rodar a suíte inteira, que é onde uma coluna nova costuma doer**

Run: `.venv/Scripts/python.exe -m pytest -q -m "not rede and not rclone"`
Expected: `446 passed` — 440 de hoje, mais 3 da Task 1, mais 3 desta.

- [ ] **Step 8: Commit**

```bash
git add backend/vtower/models.py backend/vtower/db.py backend/tests/test_models.py
git commit -m "feat(db): coluna de qualidade no projeto, com migracao idempotente" \
  -m "O create_all nunca acrescenta coluna a tabela existente: sem isto, um banco com acervo quebraria com 'no such column'." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 3: O download respeita a qualidade do projeto

**Files:**
- Modify: `backend/vtower/pipeline.py` (`baixar_item`, linhas 50-92)
- Test: `backend/tests/test_pipeline.py`

**Interfaces:**
- Consumes: `formato_de_qualidade`, `QUALIDADE_AUDIO` de `config.py` (Task 1); `Project.qualidade` (Task 2)
- Produces: nada que outra tarefa consuma

- [ ] **Step 1: Escrever os testes que falham**

O arquivo ja tem as fixtures `item` (Project + Module + Item ligados) e
`settings`, e o helper `_downloader_ok`. Os testes abaixo seguem o mesmo molde
do `test_baixar_item_repassa_o_formato_configurado`, que ja vive la.

No fim de `backend/tests/test_pipeline.py`:

```python
def test_baixar_item_usa_a_qualidade_do_projeto(sessao, item, settings):
    """O formato vem do projeto, nao mais so das preferencias globais."""
    item.module.project.qualidade = "720p"
    sessao.flush()
    capturado = {}

    def fake(url, destino, formato, **kwargs):
        capturado["formato"] = formato
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"x")
        return ResultadoDownload(destino, 1)

    baixar_item(sessao, item, settings, downloader=fake)
    assert "height<=720" in capturado["formato"]


def test_baixar_item_sem_qualidade_usa_o_formato_global(sessao, item, tmp_path):
    settings = Settings.from_env({"VTOWER_RAIZ": str(tmp_path), "VTOWER_FORMATO": "worst"})
    assert item.module.project.qualidade == ""
    capturado = {}

    def fake(url, destino, formato, **kwargs):
        capturado["formato"] = formato
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"x")
        return ResultadoDownload(destino, 1)

    baixar_item(sessao, item, settings, downloader=fake)
    assert capturado["formato"] == "worst"


def test_baixar_item_so_audio_escreve_m4a(sessao, item, settings):
    """Sem video nao faz sentido nomear .mp4."""
    item.module.project.qualidade = "audio"
    sessao.flush()
    capturado = {}

    def fake(url, destino, formato, **kwargs):
        capturado["destino"] = destino
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"x")
        return ResultadoDownload(destino, 1)

    baixar_item(sessao, item, settings, downloader=fake)
    assert capturado["destino"].suffix == ".m4a"
    assert Path(item.local_path).suffix == ".m4a"
```

- [ ] **Step 2: Rodar para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_pipeline.py -q -k "qualidade or audio_escreve"`
Expected: FAIL — o primeiro recebe o formato global em vez do de 720p, e o
terceiro recebe `.mp4`. O do meio ja passa: e a rede de protecao que garante
que o comportamento de hoje nao se perde.

- [ ] **Step 3: Implementar**

Em `backend/vtower/pipeline.py`, no topo, acrescentar ao import de config:

```python
from vtower.config import QUALIDADE_AUDIO, Settings, formato_de_qualidade
```

(Se a linha de import atual for `from vtower.config import Settings`, troque por esta. Confira com `grep -n "from vtower.config" backend/vtower/pipeline.py`.)

E dentro de `baixar_item`, trocar a construção do destino e a chamada ao downloader:

```python
    qualidade = item.module.project.qualidade
    formato = formato_de_qualidade(qualidade, settings.formato_preferido)
    # Sem video nao faz sentido nomear .mp4. O _achar_produzido do downloader
    # localiza o arquivo em qualquer extensao, entao isto e so o nome certo.
    extensao = ".m4a" if qualidade == QUALIDADE_AUDIO else ".mp4"

    destino = resolver_colisao(caminho_do_item(item, settings, ext=extensao))

    try:
        # O cookiefile existe so durante o download e some no `finally` do
        # context manager, inclusive se o download explodir.
        url_real, referer = resolver_url(item.source_url, cookies)
        with cookiefile_temporario(cookies or ()) as arquivo_cookies:
            resultado = downloader(
                url_real,
                destino,
                formato,
                on_progress=on_progress,
                cookiefile=arquivo_cookies,
                referer=referer,
            )
```

- [ ] **Step 4: Rodar os testes**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_pipeline.py -q`
Expected: PASS, todos.

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/pipeline.py backend/tests/test_pipeline.py
git commit -m "feat(pipeline): o download usa a qualidade do projeto" \
  -m "Cai no formato global quando o projeto nao escolheu. So audio nomeia .m4a." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 4: A API

**Files:**
- Modify: `backend/vtower/api/app.py` — `resolve` (grava a qualidade, perto da linha 194), `projects` (linha 305), `projeto` (linha 390), `renomear` (linha 424)
- Test: `backend/tests/test_api.py`

**Interfaces:**
- Consumes: `Project.qualidade` (Task 2)
- Produces:
  - `POST /api/resolve` aceita `qualidade` no corpo
  - `GET /api/projects` e `GET /api/projects/{id}` devolvem `qualidade`
  - `PATCH /api/projects/{id}` aceita `qualidade`, sem a guarda de jobs ativos

- [ ] **Step 1: Escrever a fixture e os testes que falham**

Toda chamada protegida precisa de `headers=auth()` — o helper ja existe no
arquivo. E a fixture `cliente` nao expoe a fila, entao a guarda de job ativo
pede uma fixture propria.

No fim de `backend/tests/test_api.py`:

```python
@pytest.fixture
def cliente_com_job_ativo(tmp_path):
    """Igual ao `cliente`, mas a fila reporta um job rodando no projeto 1."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        s.add(Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart"))
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    fila.snapshot = lambda: [{"projeto_id": 1}]
    return TestClient(
        criar_app(Sessao, fila=fila, broker=broker, credenciais=CredentialStore())
    )


def test_resolve_grava_a_qualidade_escolhida(cliente):
    r = cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            "url": "https://youtu.be/abc",
            "projeto": "Curso de Teste",
            "qualidade": "720p",
            "itens": [{"titulo": "Aula 1", "url": "https://youtu.be/abc", "duracao_s": 60}],
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["qualidade"] == "720p"

    detalhe = cliente.get(f"/api/projects/{r.json()['id']}", headers=auth())
    assert detalhe.json()["qualidade"] == "720p"


def test_projects_devolve_a_qualidade(cliente):
    lista = cliente.get("/api/projects", headers=auth())
    assert lista.status_code == 200
    assert lista.json()
    for projeto in lista.json():
        assert projeto["qualidade"] == ""


def test_patch_muda_so_a_qualidade_com_a_fila_rodando(cliente_com_job_ativo):
    """Trocar qualidade nao move arquivo, entao nao herda a guarda do rename."""
    r = cliente_com_job_ativo.patch(
        "/api/projects/1", headers=auth(), json={"qualidade": "480p"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["qualidade"] == "480p"


def test_patch_de_nome_continua_recusado_com_job_ativo(cliente_com_job_ativo):
    """Renomear move pastas: com worker escrevendo, continua proibido."""
    r = cliente_com_job_ativo.patch(
        "/api/projects/1", headers=auth(), json={"nome": "Outro nome"}
    )
    assert r.status_code == 409
```

- [ ] **Step 2: Rodar para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_api.py -q -k "qualidade or patch_de_nome"`
Expected: FAIL — `KeyError: 'qualidade'` nos tres primeiros. O ultimo ja passa:
e a rede de protecao que garante que a guarda do rename nao se perde.

- [ ] **Step 3: Gravar a qualidade no `resolve`**

Em `backend/vtower/api/app.py`, no bloco `with sessionmaker_() as sessao:` do handler `resolve`, entre o `ingerir_detalhado` e a montagem da saída:

```python
        with sessionmaker_() as sessao:
            r = ingerir_detalhado(
                sessao, arvore, categoria=str(corpo.get("categoria") or "Sem categoria")
            )
            if "qualidade" in corpo:
                r.projeto.qualidade = str(corpo["qualidade"] or "")
            saida = {
                "id": r.projeto.id,
                "nome": r.projeto.nome,
                "categoria": r.projeto.categoria,
                "qualidade": r.projeto.qualidade,
                "criados": r.criados,
                "atualizados": r.atualizados,
                "removidos": r.removidos,
            }
            sessao.commit()
            return saida
```

- [ ] **Step 4: Devolver a qualidade nas duas leituras**

No handler `projects` (linha ~305), acrescentar ao dicionário de cada projeto, depois de `"precisa_reautenticar"`:

```python
                        "qualidade": p.qualidade,
```

E no handler `projeto` (linha ~390), acrescentar depois de `"precisa_reautenticar": p.precisa_reautenticar,`:

```python
                "qualidade": p.qualidade,
```

- [ ] **Step 5: Soltar a guarda para quem só muda a qualidade**

Substituir o começo do handler `renomear` (linha 424) por:

```python
    @app.patch("/api/projects/{projeto_id}", dependencies=protegido)
    def renomear(projeto_id: int, corpo: dict = Body(default={})) -> dict:
        # Mover arquivo debaixo de um worker que esta escrevendo nele corrompe
        # o download. Renomear e raro; download em andamento e comum.
        #
        # A guarda e sobre o arquivo: so vale para o que mexe em pasta. Trocar
        # qualidade nao move nada, e e justamente com a fila rodando que voce
        # percebe que escolheu errado.
        mexe_em_pasta = "nome" in corpo or "categoria" in corpo
        if mexe_em_pasta:
            ativos = [j for j in fila.snapshot() if j["projeto_id"] == projeto_id]
            if ativos:
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    f"{len(ativos)} job(s) ativo(s) neste projeto — pause a fila e aguarde",
                )

        with sessionmaker_() as sessao:
            p = _projeto_ou_404(sessao, projeto_id)
            if "nome" in corpo:
                p.nome = str(corpo["nome"])
            if "categoria" in corpo:
                p.categoria = str(corpo["categoria"])
            if "qualidade" in corpo:
                p.qualidade = str(corpo["qualidade"] or "")
            saida = {
                "id": p.id,
                "nome": p.nome,
                "categoria": p.categoria,
                "qualidade": p.qualidade,
            }
            sessao.commit()
            return saida
```

- [ ] **Step 6: Rodar os testes da API**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_api.py backend/tests/test_api_fila.py -q`
Expected: PASS, todos.

- [ ] **Step 7: Commit**

```bash
git add backend/vtower/api/app.py backend/tests/test_api.py
git commit -m "feat(api): qualidade no resolve, nas leituras e no patch" \
  -m "A guarda de job ativo passa a valer so para nome e categoria, que sao o que move pasta no disco." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 5: O seletor na tela de seleção

**Files:**
- Modify: `web/js/selecao.js` (bloco de filtros e o corpo do `POST /api/resolve`)
- Test: `backend/tests/test_ui.py`

**Interfaces:**
- Consumes: `POST /api/resolve` aceitando `qualidade` (Task 4)
- Produces: o `<select class="selecao-qualidade">` dentro de `.selecao-filtros`

- [ ] **Step 1: Escrever os testes que falham**

No fim de `backend/tests/test_ui.py`:

```python
def test_selecao_tem_o_menu_de_qualidade(page, app_no_ar):
    base, _, _ = app_no_ar
    _pedir_previa(page, base, 3)
    page.wait_for_selector(".selecao-lista .video")

    menu = page.locator(".selecao-qualidade")
    assert menu.count() == 1
    assert menu.input_value() == "", "nasce em Padrao"
    opcoes = page.eval_on_selector_all(
        ".selecao-qualidade option", "els => els.map(e => e.value)"
    )
    assert opcoes == ["", "1080p", "720p", "480p", "audio"]


def test_qualidade_escolhida_vai_no_resolve(page, app_no_ar):
    base, _, _ = app_no_ar

    page.goto(base)
    page.wait_for_selector(".course-card")
    page.locator("#btn-abrir-adicionar").click()
    page.wait_for_selector("#form-adicionar-curso", state="attached")
    _previa_falsa(page, 3)

    enviados = []
    page.route(
        "**/api/resolve",
        lambda rota: (
            enviados.append(json.loads(rota.request.post_data)),
            rota.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(
                    {"id": 9, "nome": "Canal", "categoria": "X", "qualidade": "720p",
                     "criados": 3, "atualizados": 0, "removidos": 0}
                ),
            ),
        )[-1],
    )

    page.fill('#form-adicionar-curso input[name="url"]', "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()
    page.wait_for_selector(".video")

    page.select_option(".selecao-qualidade", "720p")
    page.get_by_role("button", name="Adicionar 3").click()

    page.wait_for_function("() => true", timeout=2000)
    assert enviados, "o cliente nao chamou /api/resolve"
    assert enviados[0]["qualidade"] == "720p"
```

- [ ] **Step 2: Rodar para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q -k "menu_de_qualidade or qualidade_escolhida"`
Expected: FAIL — `.selecao-qualidade` não existe.

- [ ] **Step 3: Acrescentar o seletor ao bloco de filtros**

Em `web/js/selecao.js`, no bloco `// ---- filtros`, depois da criação de `minutos` e antes do `filtros.append(...)`:

```js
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
```

E trocar a linha do append por:

```js
    filtros.append(busca, minutos, qualidade);
```

- [ ] **Step 4: Mandar a escolha no resolve**

Ainda em `web/js/selecao.js`, no `confirmar.addEventListener`, acrescentar o campo ao corpo:

```js
            const r = await api.post("/api/resolve", {
                url: dados.url,
                categoria: dados.categoria,
                projeto: dados.projeto || previa.projeto_nome,
                modulo: dados.modulo,
                qualidade: qualidade.value,
                itens
            });
```

- [ ] **Step 5: Dar ao `select` a aparência dos vizinhos**

Em `web/css/componentes.css`, junto das regras de `.selecao-filtros input`:

```css
.selecao-filtros select {
    margin: 0;
    padding: var(--px-1) var(--px-2);
    font-size: 12px;
}
```

- [ ] **Step 6: Rodar a suíte de UI**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q`
Expected: `25 passed`

- [ ] **Step 7: Commit**

```bash
git add web/js/selecao.js web/css/componentes.css backend/tests/test_ui.py
git commit -m "feat(web): escolher a qualidade na tela de selecao" \
  -m "O controle pertence ao selecao.js, que e quem monta o corpo do resolve: assim a escolha nunca dessincroniza do que esta na tela." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 6: Mudar a qualidade de um curso que já existe

**Files:**
- Modify: `web/js/biblioteca.js` (o `conteudo` do diálogo de detalhe, perto da linha 268, e o callback do `modal`)
- Test: `backend/tests/test_ui.py`

**Interfaces:**
- Consumes: `PATCH /api/projects/{id}` aceitando `qualidade` (Task 4); `GET /api/projects/{id}` devolvendo `qualidade` (Task 4)
- Produces: o `<select id="select-qualidade-projeto">` no diálogo

- [ ] **Step 1: Escrever o teste que falha**

No fim de `backend/tests/test_ui.py`:

```python
def test_mudar_a_qualidade_do_curso_no_dialogo(page, app_no_ar):
    """E o caminho dos cursos que nascem pela extensao, sem passar pela selecao."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")

    enviados = []
    page.route(
        "**/api/projects/*",
        lambda rota: (
            enviados.append(json.loads(rota.request.post_data))
            if rota.request.method == "PATCH"
            else None,
            rota.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"id": 1, "nome": "Criptocampos", "categoria": "Cripto",
                                 "qualidade": "480p"}),
            )
            if rota.request.method == "PATCH"
            else rota.continue_(),
        )[-1],
    )

    page.locator(".course-card").first.click()
    page.wait_for_selector("#select-qualidade-projeto")
    assert page.locator("#select-qualidade-projeto").input_value() == ""

    page.select_option("#select-qualidade-projeto", "480p")
    page.wait_for_function("() => true", timeout=2000)

    assert enviados, "o cliente nao chamou o PATCH"
    assert enviados[0] == {"qualidade": "480p"}
```

- [ ] **Step 2: Rodar para ver falhar**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q -k mudar_a_qualidade`
Expected: FAIL — timeout esperando `#select-qualidade-projeto`.

- [ ] **Step 3: Acrescentar o seletor ao diálogo**

Em `web/js/biblioteca.js`, no template `conteudo` do diálogo de detalhe, logo depois do bloco `</div>` que fecha `.detail-stats`:

```js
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
```

- [ ] **Step 4: Salvar ao mudar**

No callback do `modal(conteudo, (dialogEl) => { ... })` do diálogo de detalhe, junto dos outros `querySelector`, acrescentar:

```js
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
```

- [ ] **Step 5: Rodar a suíte de UI**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_ui.py -m ui -q`
Expected: `26 passed`

- [ ] **Step 6: Commit**

```bash
git add web/js/biblioteca.js backend/tests/test_ui.py
git commit -m "feat(web): mudar a qualidade no dialogo do curso" \
  -m "E o caminho dos cursos de Hotmart e Cademi, que nascem pela extensao com Padrao e nunca passam pela tela de selecao." \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Verificação final

- [ ] `.venv/Scripts/python.exe -m pytest -q -m "not rede and not rclone"` — `456 passed`

A conta, para conferir se algo se perdeu: 440 hoje, mais 3 da Task 1, 3 da
Task 2, 3 da Task 3, 4 da Task 4, 2 da Task 5 e 1 da Task 6. Os testes de UI
vao de 23 para 26.
- [ ] Conferir que a migração roda sozinha num banco de verdade, sem tocar no servidor em execução:

```bash
.venv/Scripts/python.exe -c "
import sqlite3
con = sqlite3.connect('file:C:/Users/Coletex/vTower/.vtower/vtower.db?mode=ro', uri=True)
print([l[1] for l in con.execute('PRAGMA table_info(project)')])
"
```

Antes do próximo start, `qualidade` **não** aparece — e está certo. O processo em execução carrega o modelo antigo e ignora coluna extra, então os downloads seguem. A coluna nasce quando o vTower for reiniciado.

- [ ] Recarregar a página e conferir à mão: Adicionar curso → Ver vídeos → escolher 720p → Adicionar
- [ ] Abrir um curso já existente e trocar a qualidade no diálogo
- [ ] `curl -s http://127.0.0.1:8765/api/health` — a fila continua rodando
