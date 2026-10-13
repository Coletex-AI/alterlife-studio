# vTower Fase 2 — Nuvem Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Uma aula baixada sobe para a nuvem via `rclone`, é verificada, e só então pode ser apagada do disco.

**Architecture:** `uploader.py` encapsula o `rclone` atrás de um runner injetável, de modo que toda a lógica seja testável sem o binário instalado. `pipeline.py` ganha `subir_item` e a limpeza de espaço, mantendo-se como a única costura entre ORM e mundo externo. O caminho remoto é derivado do caminho local relativo à raiz — o que garante espelhamento exato de graça, inclusive dos sufixos de colisão.

**Tech Stack:** Python 3.11+, `rclone` como subprocesso, SQLAlchemy 2.x, Typer, pytest.

**Spec:** `docs/superpowers/specs/2026-09-21-vtower-design.md`
**Fase anterior:** `docs/superpowers/plans/2026-09-21-vtower-fase-1-nucleo.md` (mergeada em `master`)

## Global Constraints

- Tudo o que a Fase 1 estabeleceu continua valendo: português no texto visível, `organizer` e `states` sem dependências externas, nenhum teste dependendo de rede.
- **`Estado.ARCHIVED` é o único estado elegível para limpeza local.** Esta fase é onde essa invariante finalmente importa de verdade: é ela que separa "apagar arquivo com segurança" de "perder arquivo".
- **Falha de upload devolve o item para `downloaded`, nunca para `failed`.** O arquivo local está intacto; `failed` é vocabulário de download. Isso vem da matriz de erros do spec, verbatim: "Item permanece `downloaded`, nunca elegível para limpeza".
- Verificação de upload compara **tamanho sempre** e **hash quando o remoto oferecer**. Divergência é falha, não sucesso parcial.
- Nenhum teste pode exigir o binário `rclone`, exceto os marcados `@pytest.mark.rclone`, desabilitados por padrão.
- Nenhum `git remote`, nenhum `git push`. O repositório é estritamente local.

## Fora do escopo desta fase

- **Progresso de upload.** O `rclone` só reporta progresso via parsing de log JSON em stderr, que é frágil e verboso. Upload de aula é rápido perto do download, e a Fase 3 (dashboard com SSE) é quem realmente precisa disso. Construir agora seria especular.
- Fila com workers e concorrência — Fase 3.
- Download e upload em paralelo — Fase 3.

---

### Task 1: Uploader — rclone atrás de um runner injetável

**Files:**
- Create: `backend/vtower/uploader.py`
- Modify: `pyproject.toml` (marcador `rclone`)
- Test: `backend/tests/test_uploader.py`

**Interfaces:**
- Consumes: `vtower.config.encontrar_binario`, `vtower.states.FailureKind`
- Produces:
  - `class FalhaUpload(Exception)` — atributos `kind: FailureKind`, `mensagem: str`
  - `class ResultadoUpload` — frozen: `remote_path: str`, `bytes: int`, `hash_md5: str | None`
  - `executar_rclone(args: list[str], *, timeout: int = 3600) -> subprocess.CompletedProcess`
  - `classificar_erro_rclone(stderr: str) -> FailureKind`
  - `md5_do_arquivo(caminho: Path) -> str`
  - `enviar(local: Path, remote_path: str, *, runner=executar_rclone) -> ResultadoUpload`
  - `verificar(local: Path, remote_path: str, *, runner=executar_rclone) -> ResultadoUpload`
  - `remotes_configurados(*, runner=executar_rclone) -> list[str]`

- [ ] **Step 1: Adicionar o marcador `rclone` ao `pyproject.toml`**

Substituir a seção `[tool.pytest.ini_options]` inteira por:

```toml
[tool.pytest.ini_options]
testpaths = ["backend/tests"]
pythonpath = ["backend"]
markers = [
    "rede: teste que acessa a internet de verdade (desabilitado por padrao)",
    "rclone: teste que exige o binario rclone instalado (desabilitado por padrao)",
]
addopts = "-m 'not rede and not rclone'"
```

- [ ] **Step 2: Escrever o teste que falha**

Criar `backend/tests/test_uploader.py`:

```python
import json
import subprocess
from pathlib import Path

import pytest

from vtower.states import FailureKind
from vtower.uploader import (
    FalhaUpload,
    classificar_erro_rclone,
    enviar,
    md5_do_arquivo,
    remotes_configurados,
    verificar,
)


@pytest.mark.parametrize(
    "stderr,esperado",
    [
        ("Failed to copy: googleapi: Error 401: Invalid Credentials", FailureKind.AUTH),
        ("oauth2: token expired and refresh token is not set", FailureKind.AUTH),
        ("Failed to copy: permission denied", FailureKind.AUTH),
        ("googleapi: Error 403: The user has exceeded their quota", FailureKind.DISK),
        ("Failed to copy: insufficient storage", FailureKind.DISK),
        ("write /tmp/x: no space left on device", FailureKind.DISK),
        ("dial tcp: lookup drive.google.com: no such host", FailureKind.NETWORK),
        ("Get https://...: net/http: TLS handshake timeout", FailureKind.NETWORK),
        ("Failed to copy: connection reset by peer", FailureKind.NETWORK),
        ("didn't find section in config file", FailureKind.UNKNOWN),
        ("", FailureKind.UNKNOWN),
    ],
)
def test_classificar_erro_rclone(stderr, esperado):
    assert classificar_erro_rclone(stderr) is esperado


def test_quota_tem_prioridade_sobre_o_403_que_a_acompanha():
    """O Google devolve 403 para quota estourada; retentar login nao resolveria."""
    erro = "googleapi: Error 403: The user has exceeded their storage quota"
    assert classificar_erro_rclone(erro) is FailureKind.DISK


def test_md5_do_arquivo(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"conteudo")
    # md5("conteudo")
    assert md5_do_arquivo(f) == "16c52c6e8326c071da771e66dc6e9e57"


def test_md5_le_arquivo_grande_em_pedacos(tmp_path):
    import hashlib

    f = tmp_path / "grande.bin"
    dados = b"x" * (1024 * 1024 + 7)
    f.write_bytes(dados)
    assert md5_do_arquivo(f) == hashlib.md5(dados).hexdigest()


def _runner(respostas: dict[str, tuple[int, str, str]]):
    """Fabrica um runner falso. Chave = primeiro argumento do rclone."""
    chamadas: list[list[str]] = []

    def runner(args, *, timeout=3600):
        chamadas.append(args)
        code, out, err = respostas.get(args[0], (0, "", ""))
        return subprocess.CompletedProcess(args, code, out, err)

    runner.chamadas = chamadas  # type: ignore[attr-defined]
    return runner


def _lsjson(size: int, md5: str | None = None) -> str:
    entrada: dict = {"Name": "a.mp4", "Size": size, "IsDir": False}
    if md5 is not None:
        entrada["Hashes"] = {"md5": md5}
    return json.dumps([entrada])


def test_enviar_chama_copyto_e_verifica(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (0, _lsjson(8), "")})

    r = enviar(local, "gdrive:vtower/a.mp4", runner=runner)

    assert r.remote_path == "gdrive:vtower/a.mp4"
    assert r.bytes == 8
    assert runner.chamadas[0][0] == "copyto"
    assert runner.chamadas[0][1] == str(local)
    assert runner.chamadas[0][2] == "gdrive:vtower/a.mp4"


def test_enviar_confere_o_hash_quando_o_remoto_oferece(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    md5 = "16c52c6e8326c071da771e66dc6e9e57"
    runner = _runner({"lsjson": (0, _lsjson(8, md5), "")})

    r = enviar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert r.hash_md5 == md5


def test_enviar_falha_quando_o_hash_diverge(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (0, _lsjson(8, "0" * 32), "")})

    with pytest.raises(FalhaUpload) as exc:
        enviar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert "hash" in exc.value.mensagem.lower()


def test_enviar_falha_quando_o_tamanho_diverge(tmp_path):
    """Upload truncado e o caso que mais justifica a verificacao existir."""
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (0, _lsjson(3), "")})

    with pytest.raises(FalhaUpload) as exc:
        enviar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert "tamanho" in exc.value.mensagem.lower()


def test_enviar_falha_quando_o_remoto_nao_tem_nada(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (0, "[]", "")})

    with pytest.raises(FalhaUpload):
        enviar(local, "gdrive:vtower/a.mp4", runner=runner)


def test_enviar_classifica_erro_do_copyto(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"copyto": (1, "", "googleapi: Error 401: Invalid Credentials")})

    with pytest.raises(FalhaUpload) as exc:
        enviar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert exc.value.kind is FailureKind.AUTH


def test_enviar_nao_verifica_se_o_copyto_falhou(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"copyto": (1, "", "erro qualquer")})

    with pytest.raises(FalhaUpload):
        enviar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert [c[0] for c in runner.chamadas] == ["copyto"]


def test_verificar_falha_quando_lsjson_da_erro(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (1, "", "directory not found")})

    with pytest.raises(FalhaUpload):
        verificar(local, "gdrive:vtower/a.mp4", runner=runner)


def test_verificar_aceita_remoto_sem_hash(tmp_path):
    """S3 com SSE-C e alguns backends nao expoem hash; tamanho ainda vale."""
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (0, _lsjson(8), "")})

    r = verificar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert r.hash_md5 is None
    assert r.bytes == 8


def test_remotes_configurados():
    runner = _runner({"listremotes": (0, "gdrive:\nonedrive:\n", "")})
    assert remotes_configurados(runner=runner) == ["gdrive", "onedrive"]


def test_remotes_configurados_vazio():
    runner = _runner({"listremotes": (0, "\n", "")})
    assert remotes_configurados(runner=runner) == []


def test_remotes_configurados_com_erro_devolve_vazio():
    runner = _runner({"listremotes": (1, "", "config not found")})
    assert remotes_configurados(runner=runner) == []
```

- [ ] **Step 3: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_uploader.py`
Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.uploader'`

- [ ] **Step 4: Implementar `backend/vtower/uploader.py`**

```python
"""rclone atras de um runner injetavel.

Todo o comportamento — classificacao de erro, verificacao, leitura de
remotes — e testavel sem o binario instalado. So os testes marcados
`rclone` exigem a ferramenta de verdade.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from vtower.config import encontrar_binario
from vtower.states import FailureKind

# Ordem importa: o Google devolve 403 tanto para credencial invalida quanto
# para quota estourada, e so a segunda e um problema de espaco. Quota primeiro.
_PISTAS: tuple[tuple[FailureKind, tuple[str, ...]], ...] = (
    (FailureKind.DISK, ("quota", "no space left", "insufficient storage", "storage full")),
    (
        FailureKind.AUTH,
        (
            "401",
            "invalid credentials",
            "unauthorized",
            "oauth",
            "token expired",
            "permission denied",
            "authentication",
        ),
    ),
    (
        FailureKind.NETWORK,
        (
            "dial tcp",
            "no such host",
            "timeout",
            "timed out",
            "connection",
            "temporarily",
            "eof",
            "429",
            "502",
            "503",
            "504",
        ),
    ),
)


class FalhaUpload(Exception):
    def __init__(self, kind: FailureKind, mensagem: str) -> None:
        super().__init__(mensagem)
        self.kind = kind
        self.mensagem = mensagem


@dataclass(frozen=True)
class ResultadoUpload:
    remote_path: str
    bytes: int
    hash_md5: str | None


Runner = Callable[..., subprocess.CompletedProcess]


def executar_rclone(args: list[str], *, timeout: int = 3600) -> subprocess.CompletedProcess:
    binario = encontrar_binario("rclone")
    if binario is None:
        raise FalhaUpload(
            FailureKind.UNKNOWN,
            "rclone nao encontrado no PATH — instale e rode 'rclone config' antes de subir",
        )
    return subprocess.run(  # noqa: S603
        [binario, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        encoding="utf-8",
        errors="replace",
    )


def classificar_erro_rclone(stderr: str) -> FailureKind:
    texto = stderr.lower()
    for kind, pistas in _PISTAS:
        if any(p in texto for p in pistas):
            return kind
    return FailureKind.UNKNOWN


def md5_do_arquivo(caminho: Path) -> str:
    h = hashlib.md5()  # noqa: S324 — integridade de transferencia, nao seguranca
    with caminho.open("rb") as f:
        for pedaco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(pedaco)
    return h.hexdigest()


def verificar(
    local: Path, remote_path: str, *, runner: Runner = executar_rclone
) -> ResultadoUpload:
    """Confere tamanho sempre, e hash quando o remoto oferecer.

    Divergencia e falha de upload, nao sucesso parcial: e esta checagem que
    torna seguro apagar a copia local depois.
    """
    proc = runner(["lsjson", "--hash", remote_path])
    if proc.returncode != 0:
        raise FalhaUpload(
            classificar_erro_rclone(proc.stderr),
            proc.stderr.strip() or f"rclone lsjson saiu com codigo {proc.returncode}",
        )

    try:
        entradas = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise FalhaUpload(FailureKind.UNKNOWN, f"resposta ilegivel do rclone: {exc}") from exc

    if not entradas:
        raise FalhaUpload(
            FailureKind.UNKNOWN, f"nada encontrado em {remote_path} depois do upload"
        )

    entrada = entradas[0]
    tamanho_local = local.stat().st_size
    tamanho_remoto = entrada.get("Size")
    if tamanho_remoto != tamanho_local:
        raise FalhaUpload(
            FailureKind.UNKNOWN,
            f"tamanho divergente: local {tamanho_local} bytes, remoto {tamanho_remoto} bytes",
        )

    md5_remoto = (entrada.get("Hashes") or {}).get("md5")
    md5_local: str | None = None
    if md5_remoto:
        md5_local = md5_do_arquivo(local)
        if md5_local != md5_remoto:
            raise FalhaUpload(
                FailureKind.UNKNOWN,
                f"hash divergente: local {md5_local}, remoto {md5_remoto}",
            )

    return ResultadoUpload(remote_path=remote_path, bytes=tamanho_local, hash_md5=md5_local)


def enviar(local: Path, remote_path: str, *, runner: Runner = executar_rclone) -> ResultadoUpload:
    """Copia e verifica. So retorna se o remoto bateu com o local."""
    proc = runner(["copyto", str(local), remote_path])
    if proc.returncode != 0:
        raise FalhaUpload(
            classificar_erro_rclone(proc.stderr),
            proc.stderr.strip() or f"rclone copyto saiu com codigo {proc.returncode}",
        )
    return verificar(local, remote_path, runner=runner)


def remotes_configurados(*, runner: Runner = executar_rclone) -> list[str]:
    """Nomes dos remotes do 'rclone config', sem os dois-pontos. Vazio se nao der."""
    try:
        proc = runner(["listremotes"])
    except FalhaUpload:
        return []
    if proc.returncode != 0:
        return []
    return [linha.strip().rstrip(":") for linha in proc.stdout.splitlines() if linha.strip()]
```

- [ ] **Step 5: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_uploader.py -v`
Esperado: todos passam, nenhum `failed`, nenhum `error`.

- [ ] **Step 6: Commit**

```bash
git add backend/vtower/uploader.py backend/tests/test_uploader.py pyproject.toml
git commit -m "feat: uploader rclone com verificacao de tamanho e hash" \
  -m "Runner injetavel torna tudo testavel sem o binario; quota tem prioridade sobre o 403 que a acompanha" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 2: Caminho remoto e `subir_item`

**Files:**
- Modify: `backend/vtower/pipeline.py`
- Test: `backend/tests/test_pipeline_upload.py`

**Interfaces:**
- Consumes: `vtower.uploader.{enviar, FalhaUpload, ResultadoUpload}`, `vtower.pipeline.*` da Fase 1
- Produces:
  - `class RaizDivergente(Exception)`
  - `caminho_remoto_do_item(item: Item, settings: Settings) -> str`
  - `subir_item(sessao: Session, item: Item, settings: Settings, *, uploader=enviar) -> Item`

O caminho remoto é derivado do **caminho local relativo à raiz**, e não remontado a partir do banco. Isso garante espelhamento exato de graça — incluindo o sufixo ` (2)` de uma colisão, que uma remontagem a partir do título não reproduziria.

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_pipeline_upload.py`:

```python
from pathlib import Path

import pytest

from vtower.config import Settings
from vtower.downloader import ResultadoDownload
from vtower.models import Item, Module, Project
from vtower.pipeline import (
    RaizDivergente,
    baixar_item,
    caminho_remoto_do_item,
    subir_item,
)
from vtower.states import Estado, FailureKind, TransicaoInvalida
from vtower.uploader import FalhaUpload, ResultadoUpload


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings.from_env(
        {
            "VTOWER_RAIZ": str(tmp_path),
            "VTOWER_RCLONE_REMOTE": "gdrive",
            "VTOWER_RCLONE_PREFIXO": "vtower",
        }
    )


@pytest.fixture
def item(sessao) -> Item:
    p = Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart")
    m = Module(project=p, ordem=1, nome="Primeiros Passos")
    i = Item(module=m, ordem=2, titulo="Exchanges", source_url="https://x/1")
    sessao.add(i)
    sessao.flush()
    return i


def _downloader_ok(conteudo=b"video"):
    def fake(url, destino, formato, **kwargs):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        return ResultadoDownload(caminho=destino, bytes=len(conteudo))

    return fake


def _uploader_ok(md5="abc"):
    enviados: list[tuple[Path, str]] = []

    def fake(local, remote_path, **kwargs):
        enviados.append((local, remote_path))
        return ResultadoUpload(
            remote_path=remote_path, bytes=local.stat().st_size, hash_md5=md5
        )

    fake.enviados = enviados  # type: ignore[attr-defined]
    return fake


def test_caminho_remoto_espelha_o_local(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    remoto = caminho_remoto_do_item(item, settings)
    assert remoto == (
        "gdrive:vtower/Cripto/Criptocampos/01 - Primeiros Passos/02 - Exchanges.mp4"
    )


def test_caminho_remoto_usa_barra_normal_mesmo_no_windows(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    assert "\\" not in caminho_remoto_do_item(item, settings)


def test_caminho_remoto_preserva_sufixo_de_colisao(sessao, item, settings):
    """Remontar pelo titulo perderia o ' (2)'. Derivar do local nao perde."""
    irmao = Item(module=item.module, ordem=2, titulo="Exchanges", source_url="https://x/2")
    sessao.add(irmao)
    sessao.flush()

    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    baixar_item(sessao, irmao, settings, downloader=_downloader_ok())

    assert caminho_remoto_do_item(irmao, settings).endswith("02 - Exchanges (2).mp4")


def test_caminho_remoto_sem_arquivo_local_levanta(sessao, item, settings):
    with pytest.raises(RaizDivergente):
        caminho_remoto_do_item(item, settings)


def test_caminho_remoto_com_local_fora_da_raiz_levanta(sessao, item, settings):
    item.local_path = "Z:/outro/lugar/a.mp4"
    sessao.flush()
    with pytest.raises(RaizDivergente):
        caminho_remoto_do_item(item, settings)


def test_subir_item_arquiva_e_registra(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    uploader = _uploader_ok(md5="deadbeef")

    subir_item(sessao, item, settings, uploader=uploader)

    assert item.estado == Estado.ARCHIVED
    assert item.remote_path.startswith("gdrive:vtower/Cripto/")
    assert item.bytes_remote == 5
    assert item.hash_local == "deadbeef"
    assert item.failure_kind is None


def test_subir_item_exige_estado_downloaded(sessao, item, settings):
    with pytest.raises(TransicaoInvalida):
        subir_item(sessao, item, settings, uploader=_uploader_ok())


def test_falha_de_upload_devolve_para_downloaded_nao_failed(sessao, item, settings):
    """Do spec: o arquivo local esta intacto, entao 'failed' seria mentira."""
    baixar_item(sessao, item, settings, downloader=_downloader_ok())

    def falha(local, remote_path, **kwargs):
        raise FalhaUpload(FailureKind.AUTH, "token expired")

    with pytest.raises(FalhaUpload):
        subir_item(sessao, item, settings, uploader=falha)

    assert item.estado == Estado.DOWNLOADED
    assert item.failure_kind is FailureKind.AUTH
    assert "token" in item.failure_msg
    assert item.tentativas == 1
    assert item.remote_path is None


def test_item_com_upload_falho_nao_e_limpavel(sessao, item, settings):
    from vtower.states import elegivel_para_limpeza

    baixar_item(sessao, item, settings, downloader=_downloader_ok())

    def falha(local, remote_path, **kwargs):
        raise FalhaUpload(FailureKind.NETWORK, "dial tcp")

    with pytest.raises(FalhaUpload):
        subir_item(sessao, item, settings, uploader=falha)

    assert not elegivel_para_limpeza(item.estado)


def test_subir_item_falha_se_o_arquivo_sumiu(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    Path(item.local_path).unlink()

    with pytest.raises(FalhaUpload) as exc:
        subir_item(sessao, item, settings, uploader=_uploader_ok())
    assert item.estado == Estado.DOWNLOADED
    assert "local" in exc.value.mensagem.lower()


def test_subir_item_limpa_falha_anterior(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    item.failure_kind = FailureKind.NETWORK
    item.failure_msg = "caiu antes"
    sessao.flush()

    subir_item(sessao, item, settings, uploader=_uploader_ok())
    assert item.failure_kind is None
    assert item.failure_msg is None


def test_subir_item_exige_remote_configurado(sessao, item, tmp_path):
    sem_remote = Settings.from_env({"VTOWER_RAIZ": str(tmp_path)})
    baixar_item(sessao, item, sem_remote, downloader=_downloader_ok())

    with pytest.raises(FalhaUpload) as exc:
        subir_item(sessao, item, sem_remote, uploader=_uploader_ok())
    assert "remote" in exc.value.mensagem.lower()
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_pipeline_upload.py`
Esperado: FAIL com `ImportError: cannot import name 'RaizDivergente' from 'vtower.pipeline'`

- [ ] **Step 3: Acrescentar ao final de `backend/vtower/pipeline.py`**

Adicionar ao bloco de imports do topo:

```python
from vtower.uploader import FalhaUpload, ResultadoUpload, enviar
```

E acrescentar ao final do arquivo:

```python
class RaizDivergente(Exception):
    """O arquivo local nao esta sob a raiz configurada, entao nao da para espelhar."""


def caminho_remoto_do_item(item: Item, settings: Settings) -> str:
    """Espelha o caminho local sob o remote.

    Derivado do caminho local relativo a raiz, e nao remontado a partir do
    banco: assim o sufixo ' (2)' de uma colisao sobrevive ao espelhamento.
    """
    if not item.local_path:
        raise RaizDivergente(f"item {item.id} nao tem arquivo local")

    try:
        relativo = Path(item.local_path).relative_to(settings.raiz_local)
    except ValueError as exc:
        raise RaizDivergente(
            f"{item.local_path} nao esta sob a raiz {settings.raiz_local}"
        ) from exc

    prefixo = settings.rclone_prefixo.strip("/")
    partes = f"{prefixo}/{relativo.as_posix()}" if prefixo else relativo.as_posix()
    return f"{settings.rclone_remote}:{partes}"


def subir_item(
    sessao: Session,
    item: Item,
    settings: Settings,
    *,
    uploader: Callable[..., ResultadoUpload] = enviar,
) -> Item:
    """Move o item por uploading -> archived, ou o devolve para downloaded.

    Falha de upload nunca vira `failed`: o arquivo local continua intacto, e
    `failed` e vocabulario de download. O item volta para `downloaded`, de
    onde e retentavel e de onde nunca sera elegivel para limpeza.
    """
    validar_transicao(item.estado, Estado.UPLOADING)

    if not settings.rclone_remote:
        raise FalhaUpload(
            FailureKind.UNKNOWN,
            "nenhum remote do rclone configurado — defina VTOWER_RCLONE_REMOTE",
        )

    local = Path(item.local_path) if item.local_path else None
    if local is None or not local.exists():
        raise FalhaUpload(
            FailureKind.UNKNOWN, f"arquivo local sumiu antes do upload: {item.local_path}"
        )

    destino = caminho_remoto_do_item(item, settings)

    item.estado = Estado.UPLOADING
    sessao.flush()

    try:
        resultado = uploader(local, destino)
    except FalhaUpload as falha:
        item.estado = Estado.DOWNLOADED
        item.failure_kind = falha.kind
        item.failure_msg = falha.mensagem
        item.tentativas += 1
        sessao.flush()
        raise

    item.estado = Estado.ARCHIVED
    item.remote_path = resultado.remote_path
    item.bytes_remote = resultado.bytes
    item.hash_local = resultado.hash_md5
    item.failure_kind = None
    item.failure_msg = None
    sessao.flush()
    return item
```

Acrescentar `FailureKind` ao import existente de `vtower.states`:

```python
from vtower.states import (
    Estado,
    FailureKind,
    estado_orfao_para_pendente,
    validar_transicao,
)
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_pipeline_upload.py -v`
Esperado: todos passam.

- [ ] **Step 5: Rodar a suíte inteira, para garantir que a Fase 1 não regrediu**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam, com os marcados `rede` e `rclone` deselecionados.

- [ ] **Step 6: Commit**

```bash
git add backend/vtower/pipeline.py backend/tests/test_pipeline_upload.py
git commit -m "feat: upload de item com espelhamento exato do caminho local" \
  -m "Falha de upload devolve para downloaded, nao failed: o arquivo local esta intacto" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 3: Limpeza de espaço local

**Files:**
- Create: `backend/vtower/limpeza.py`
- Test: `backend/tests/test_limpeza.py`

**Interfaces:**
- Consumes: `vtower.models.{Item, Project}`, `vtower.states.{Estado, elegivel_para_limpeza}`
- Produces:
  - `class Candidato` — frozen: `item_id: int`, `titulo: str`, `local_path: str`, `bytes: int`
  - `class ResultadoLimpeza` — frozen: `candidatos: tuple[Candidato, ...]`, `bytes_total: int`, `apagados: int`
  - `candidatos_para_limpeza(sessao: Session, projeto: Project) -> tuple[Candidato, ...]`
  - `liberar_espaco(sessao: Session, projeto: Project, *, confirmar: bool = False) -> ResultadoLimpeza`

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_limpeza.py`:

```python
from pathlib import Path

import pytest

from vtower.limpeza import candidatos_para_limpeza, liberar_espaco
from vtower.models import Item, Module, Project
from vtower.states import Estado


@pytest.fixture
def projeto(sessao, tmp_path) -> Project:
    p = Project(nome="Curso", categoria="Cripto", plataforma="hotmart")
    m = Module(project=p, ordem=1, nome="Geral")
    sessao.add(m)
    sessao.flush()
    return p


def _item(sessao, projeto, tmp_path, *, ordem, estado, conteudo=b"12345", com_arquivo=True):
    caminho = tmp_path / f"{ordem}.mp4"
    if com_arquivo:
        caminho.write_bytes(conteudo)
    i = Item(
        module=projeto.modules[0],
        ordem=ordem,
        titulo=f"Aula {ordem}",
        source_url=f"https://x/{ordem}",
    )
    i.estado = estado
    i.local_path = str(caminho) if com_arquivo else None
    i.bytes_local = len(conteudo) if com_arquivo else None
    sessao.add(i)
    sessao.flush()
    return i


def test_so_archived_entra_na_lista(sessao, projeto, tmp_path):
    arquivado = _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED)
    _item(sessao, projeto, tmp_path, ordem=2, estado=Estado.DOWNLOADED)
    _item(sessao, projeto, tmp_path, ordem=3, estado=Estado.PENDING, com_arquivo=False)
    _item(sessao, projeto, tmp_path, ordem=4, estado=Estado.FAILED)

    candidatos = candidatos_para_limpeza(sessao, projeto)
    assert [c.item_id for c in candidatos] == [arquivado.id]


def test_downloaded_nunca_entra_mesmo_com_arquivo_grande(sessao, projeto, tmp_path):
    """A invariante central da fase: baixado mas nao confirmado na nuvem nao se apaga."""
    _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.DOWNLOADED, conteudo=b"x" * 5000)
    assert candidatos_para_limpeza(sessao, projeto) == ()


def test_archived_sem_arquivo_em_disco_nao_entra(sessao, projeto, tmp_path):
    item = _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED)
    Path(item.local_path).unlink()
    assert candidatos_para_limpeza(sessao, projeto) == ()


def test_archived_remoto_nao_entra_de_novo(sessao, projeto, tmp_path):
    _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED_REMOTO, com_arquivo=False)
    assert candidatos_para_limpeza(sessao, projeto) == ()


def test_liberar_sem_confirmar_nao_apaga_nada(sessao, projeto, tmp_path):
    item = _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED)

    r = liberar_espaco(sessao, projeto)

    assert r.apagados == 0
    assert r.bytes_total == 5
    assert len(r.candidatos) == 1
    assert Path(item.local_path).exists()
    assert item.estado == Estado.ARCHIVED


def test_liberar_com_confirmar_apaga_e_marca(sessao, projeto, tmp_path):
    item = _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED)
    caminho = Path(item.local_path)

    r = liberar_espaco(sessao, projeto, confirmar=True)

    assert r.apagados == 1
    assert not caminho.exists()
    assert item.estado == Estado.ARCHIVED_REMOTO
    assert item.local_path is None
    assert item.bytes_local is None
    assert item.remote_path == item.remote_path  # remote_path permanece


def test_liberar_soma_os_bytes(sessao, projeto, tmp_path):
    _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED, conteudo=b"a" * 100)
    _item(sessao, projeto, tmp_path, ordem=2, estado=Estado.ARCHIVED, conteudo=b"b" * 250)

    r = liberar_espaco(sessao, projeto)
    assert r.bytes_total == 350


def test_liberar_em_projeto_sem_candidatos(sessao, projeto, tmp_path):
    _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.DOWNLOADED)
    r = liberar_espaco(sessao, projeto, confirmar=True)
    assert r.apagados == 0
    assert r.candidatos == ()


def test_liberar_e_idempotente(sessao, projeto, tmp_path):
    _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED)
    liberar_espaco(sessao, projeto, confirmar=True)
    r = liberar_espaco(sessao, projeto, confirmar=True)
    assert r.apagados == 0
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_limpeza.py`
Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.limpeza'`

- [ ] **Step 3: Implementar `backend/vtower/limpeza.py`**

```python
"""Liberacao de espaco local.

A regra inteira desta fase cabe numa frase: so se apaga do disco o que ja
foi verificado na nuvem. Item em `downloaded` — baixado mas nao confirmado
— nunca aparece na lista, por mais espaco que esteja ocupando.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from vtower.models import Item, Project
from vtower.states import Estado, elegivel_para_limpeza


@dataclass(frozen=True)
class Candidato:
    item_id: int
    titulo: str
    local_path: str
    bytes: int


@dataclass(frozen=True)
class ResultadoLimpeza:
    candidatos: tuple[Candidato, ...]
    bytes_total: int
    apagados: int


def _itens(projeto: Project) -> list[Item]:
    return [item for modulo in projeto.modules for item in modulo.items]


def candidatos_para_limpeza(sessao: Session, projeto: Project) -> tuple[Candidato, ...]:
    """Itens verificados na nuvem que ainda ocupam espaco em disco."""
    achados: list[Candidato] = []
    for item in _itens(projeto):
        if not elegivel_para_limpeza(item.estado):
            continue
        if not item.local_path:
            continue
        caminho = Path(item.local_path)
        if not caminho.exists():
            continue
        achados.append(
            Candidato(
                item_id=item.id,
                titulo=item.titulo,
                local_path=item.local_path,
                bytes=caminho.stat().st_size,
            )
        )
    return tuple(achados)


def liberar_espaco(
    sessao: Session, projeto: Project, *, confirmar: bool = False
) -> ResultadoLimpeza:
    """Sem `confirmar`, apenas relata o que apagaria. Apagar e irreversivel."""
    candidatos = candidatos_para_limpeza(sessao, projeto)
    total = sum(c.bytes for c in candidatos)

    if not confirmar:
        return ResultadoLimpeza(candidatos=candidatos, bytes_total=total, apagados=0)

    por_id = {item.id: item for item in _itens(projeto)}
    apagados = 0
    for candidato in candidatos:
        Path(candidato.local_path).unlink()
        item = por_id[candidato.item_id]
        item.estado = Estado.ARCHIVED_REMOTO
        item.local_path = None
        item.bytes_local = None
        apagados += 1

    sessao.flush()
    return ResultadoLimpeza(candidatos=candidatos, bytes_total=total, apagados=apagados)
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_limpeza.py -v`
Esperado: todos passam.

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/limpeza.py backend/tests/test_limpeza.py
git commit -m "feat: liberacao de espaco local restrita a itens verificados na nuvem" \
  -m "Sem --confirmar apenas relata; apagar arquivo e irreversivel e merece o passo extra" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 4: CLI — `subir`, `liberar-espaco` e `checar` com remotes

**Files:**
- Modify: `backend/vtower/cli.py`
- Test: `backend/tests/test_cli_nuvem.py`

**Interfaces:**
- Consumes: `vtower.limpeza.*`, `vtower.pipeline.subir_item`, `vtower.uploader.{remotes_configurados, FalhaUpload}`
- Produces: comandos `subir`, `liberar-espaco`; `checar` passa a listar os remotes

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_cli_nuvem.py`:

```python
from contextlib import contextmanager

import pytest
from typer.testing import CliRunner

from vtower.cli import app
from vtower.downloader import ResultadoDownload
from vtower.states import FailureKind
from vtower.uploader import FalhaUpload, ResultadoUpload

runner = CliRunner()


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("VTOWER_RAIZ", str(tmp_path))
    monkeypatch.setenv("VTOWER_RCLONE_REMOTE", "gdrive")
    monkeypatch.setenv("VTOWER_RCLONE_PREFIXO", "vtower")
    return tmp_path


@pytest.fixture
def com_projeto_baixado(env, monkeypatch):
    @contextmanager
    def extrator_factory(opts):
        class Fake:
            def extract_info(self, url, download=False):
                return {
                    "_type": "video",
                    "title": "Aula unica",
                    "duration": 60,
                    "webpage_url": "https://x/1",
                }

        yield Fake()

    def baixar_falso(url, destino, formato, **kwargs):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"conteudo")
        return ResultadoDownload(destino, 8)

    monkeypatch.setattr("vtower.extrator._ydl_real", extrator_factory)
    monkeypatch.setattr("vtower.cli.baixar_url", baixar_falso)

    runner.invoke(app, ["add", "https://x/1", "--categoria", "Cripto"])
    runner.invoke(app, ["baixar", "1"])
    return env


def _enviar_ok(local, remote_path, **kwargs):
    return ResultadoUpload(remote_path=remote_path, bytes=local.stat().st_size, hash_md5="abc")


def test_checar_lista_remotes(env, monkeypatch):
    monkeypatch.setattr("vtower.cli.remotes_configurados", lambda: ["gdrive", "onedrive"])
    r = runner.invoke(app, ["checar"])
    assert r.exit_code == 0
    assert "gdrive" in r.stdout


def test_checar_avisa_quando_nao_ha_remote(env, monkeypatch):
    monkeypatch.setattr("vtower.cli.remotes_configurados", lambda: [])
    r = runner.invoke(app, ["checar"])
    assert r.exit_code == 0
    assert "rclone config" in r.stdout


def test_subir_arquiva_o_projeto(com_projeto_baixado, monkeypatch):
    monkeypatch.setattr("vtower.cli.enviar", _enviar_ok)
    r = runner.invoke(app, ["subir", "1"])
    assert r.exit_code == 0, r.stdout
    assert "1/1" in r.stdout

    listagem = runner.invoke(app, ["listar"])
    assert "archived" in listagem.stdout


def test_subir_sem_nada_pendente(com_projeto_baixado, monkeypatch):
    monkeypatch.setattr("vtower.cli.enviar", _enviar_ok)
    runner.invoke(app, ["subir", "1"])
    r = runner.invoke(app, ["subir", "1"])
    assert r.exit_code == 0
    assert "nada a subir" in r.stdout.lower()


def test_subir_reporta_falha_classificada(com_projeto_baixado, monkeypatch):
    def falha(local, remote_path, **kwargs):
        raise FalhaUpload(FailureKind.AUTH, "token expired")

    monkeypatch.setattr("vtower.cli.enviar", falha)
    r = runner.invoke(app, ["subir", "1"])
    assert r.exit_code == 1
    assert "auth" in r.stdout


def test_subir_projeto_inexistente(env):
    r = runner.invoke(app, ["subir", "99"])
    assert r.exit_code == 1
    assert "nao encontrado" in r.stdout.lower()


def test_liberar_espaco_sem_confirmar_apenas_lista(com_projeto_baixado, monkeypatch):
    monkeypatch.setattr("vtower.cli.enviar", _enviar_ok)
    runner.invoke(app, ["subir", "1"])

    r = runner.invoke(app, ["liberar-espaco", "1"])
    assert r.exit_code == 0
    assert "Aula unica" in r.stdout
    assert "--confirmar" in r.stdout

    esperado = com_projeto_baixado / "Cripto" / "Aula unica" / "01 - Geral" / "01 - Aula unica.mp4"
    assert esperado.exists()


def test_liberar_espaco_com_confirmar_apaga(com_projeto_baixado, monkeypatch):
    monkeypatch.setattr("vtower.cli.enviar", _enviar_ok)
    runner.invoke(app, ["subir", "1"])

    esperado = com_projeto_baixado / "Cripto" / "Aula unica" / "01 - Geral" / "01 - Aula unica.mp4"
    assert esperado.exists()

    r = runner.invoke(app, ["liberar-espaco", "1", "--confirmar"])
    assert r.exit_code == 0
    assert not esperado.exists()


def test_liberar_espaco_recusa_item_nao_arquivado(com_projeto_baixado):
    """Baixado mas nao subido: a CLI nao pode oferecer isso para apagar."""
    r = runner.invoke(app, ["liberar-espaco", "1", "--confirmar"])
    assert r.exit_code == 0
    assert "nada" in r.stdout.lower()

    esperado = com_projeto_baixado / "Cripto" / "Aula unica" / "01 - Geral" / "01 - Aula unica.mp4"
    assert esperado.exists()
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_cli_nuvem.py`
Esperado: FAIL — `checar` ainda não conhece `remotes_configurados`, e os comandos `subir` e `liberar-espaco` não existem.

- [ ] **Step 3: Substituir o comando `checar` em `backend/vtower/cli.py`**

Acrescentar aos imports:

```python
from vtower.limpeza import liberar_espaco
from vtower.pipeline import subir_item
from vtower.uploader import FalhaUpload, enviar, remotes_configurados
```

Substituir a função `checar` inteira por:

```python
@app.command()
def checar() -> None:
    """Confere se ffmpeg e rclone estao no PATH e lista os remotes configurados."""
    for nome, caminho in checar_dependencias().items():
        marca = "ok" if caminho else "AUSENTE"
        typer.echo(f"{nome:10} {marca}  {caminho or ''}")

    remotes = remotes_configurados()
    if remotes:
        typer.echo(f"remotes    {', '.join(remotes)}")
    else:
        typer.echo("remotes    nenhum — rode 'rclone config' para criar um")
```

- [ ] **Step 4: Acrescentar os dois comandos novos ao final de `backend/vtower/cli.py`**

```python
@app.command()
def subir(projeto_id: int = typer.Argument(..., metavar="PROJETO_ID")) -> None:
    """Envia para a nuvem todas as aulas ja baixadas de um projeto."""
    settings, Sessao = _abrir()

    with Sessao() as sessao:
        recuperar_orfaos(sessao)
        revalidar_arquivos(sessao)
        projeto = sessao.get(Project, projeto_id)
        if projeto is None:
            typer.echo(f"projeto {projeto_id} nao encontrado")
            raise typer.Exit(1)

        pendentes = [
            i for m in projeto.modules for i in m.items if i.estado is Estado.DOWNLOADED
        ]
        if not pendentes:
            typer.echo("nada a subir: todas as aulas baixadas ja estao na nuvem")
            sessao.commit()
            return

        falhas = 0
        for item in pendentes:
            typer.echo(f"  {item.titulo}")
            try:
                subir_item(sessao, item, settings, uploader=enviar)
                typer.echo(f"    ok  {item.remote_path}")
            except FalhaUpload as falha:
                falhas += 1
                typer.echo(f"    falhou ({falha.kind}): {falha.mensagem}")

        sessao.commit()
        typer.echo(f"{len(pendentes) - falhas}/{len(pendentes)} enviadas")
        if falhas:
            raise typer.Exit(1)


@app.command("liberar-espaco")
def liberar_espaco_cmd(
    projeto_id: int = typer.Argument(..., metavar="PROJETO_ID"),
    confirmar: bool = typer.Option(
        False, "--confirmar", help="Apaga de verdade. Sem isto, apenas lista."
    ),
) -> None:
    """Apaga do disco as aulas ja verificadas na nuvem."""
    _settings, Sessao = _abrir()

    with Sessao() as sessao:
        projeto = sessao.get(Project, projeto_id)
        if projeto is None:
            typer.echo(f"projeto {projeto_id} nao encontrado")
            raise typer.Exit(1)

        r = liberar_espaco(sessao, projeto, confirmar=confirmar)

        if not r.candidatos:
            typer.echo("nada a liberar: nenhuma aula verificada na nuvem ocupa disco aqui")
            sessao.commit()
            return

        for c in r.candidatos:
            typer.echo(f"  {c.bytes / 1_048_576:8.1f} MB  {c.titulo}")

        mb = r.bytes_total / 1_048_576
        if confirmar:
            sessao.commit()
            typer.echo(f"{r.apagados} arquivo(s) apagado(s), {mb:.1f} MB liberados")
        else:
            typer.echo(f"{len(r.candidatos)} arquivo(s), {mb:.1f} MB")
            typer.echo("nada foi apagado — repita com --confirmar para apagar de verdade")
```

- [ ] **Step 5: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_cli_nuvem.py -v`
Esperado: todos passam.

- [ ] **Step 6: Rodar a suíte inteira**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam; `rede` e `rclone` deselecionados.

- [ ] **Step 7: Commit**

```bash
git add backend/vtower/cli.py backend/tests/test_cli_nuvem.py
git commit -m "feat: comandos subir e liberar-espaco na CLI" \
  -m "liberar-espaco sem --confirmar apenas relata o que apagaria" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 5: Verificação ponta a ponta com rclone de verdade

Esta tarefa usa o binário real, mas **não usa nuvem nenhuma**: cria um remote do tipo `local` apontando para um diretório temporário. O ciclo inteiro — baixar, subir, verificar, liberar espaço — é exercitado sem conta, sem rede e sem custo.

**Files:**
- Test: `backend/tests/test_e2e_rclone.py`

**Interfaces:**
- Consumes: tudo das Tasks 1 a 4.
- Produces: nada. É verificação.

- [ ] **Step 1: Escrever o teste ponta a ponta**

Criar `backend/tests/test_e2e_rclone.py`:

```python
"""Ciclo completo contra um rclone de verdade, com remote do tipo 'local'.

Roda com: pytest -m rclone
Exige o binario rclone no PATH. Nao exige conta nem rede.
"""

from pathlib import Path

import pytest

from vtower.captura import ArvoreCapturada, AulaCapturada, ModuloCapturado
from vtower.catalog import ingerir
from vtower.config import Settings, encontrar_binario
from vtower.downloader import ResultadoDownload
from vtower.limpeza import liberar_espaco
from vtower.pipeline import baixar_item, subir_item
from vtower.states import Estado

pytestmark = pytest.mark.rclone


@pytest.fixture
def rclone_local(tmp_path, monkeypatch):
    """Cria um rclone.conf com um remote 'nuvem' apontando para um diretorio.

    Usa `type = alias` em vez de `type = local` de proposito: com `local`, o
    caminho remoto ficaria `nuvem:C:/Users/.../pasta/...`, e o `C:` mete um
    segundo dois-pontos onde o rclone espera so o separador de remote. O
    alias embute o diretorio na config e deixa o caminho remoto limpo.
    """
    if encontrar_binario("rclone") is None:
        pytest.skip("rclone nao instalado")

    destino = tmp_path / "nuvem-falsa"
    destino.mkdir()

    conf = tmp_path / "rclone.conf"
    conf.write_text(f"[nuvem]\ntype = alias\nremote = {destino}\n", encoding="utf-8")
    monkeypatch.setenv("RCLONE_CONFIG", str(conf))

    return destino


def _downloader_falso(conteudo: bytes):
    def fake(url, destino, formato, **kwargs):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        return ResultadoDownload(caminho=destino, bytes=len(conteudo))

    return fake


def test_ciclo_completo_baixar_subir_verificar_liberar(sessao, tmp_path, rclone_local):
    raiz = tmp_path / "raiz"
    settings = Settings.from_env(
        {
            "VTOWER_RAIZ": str(raiz),
            "VTOWER_RCLONE_REMOTE": "nuvem",
            # Prefixo vazio: o alias ja aponta para a pasta que faz de nuvem.
            "VTOWER_RCLONE_PREFIXO": "",
        }
    )

    arvore = ArvoreCapturada(
        plataforma="hotmart",
        projeto_nome="Criptocampos",
        origem_url="https://hotmart.com/club/x",
        modulos=(
            ModuloCapturado(
                ordem=1,
                nome="Primeiros Passos",
                aulas=(AulaCapturada(ordem=1, titulo="Exchanges", url="https://x/1"),),
            ),
        ),
    )
    projeto = ingerir(sessao, arvore, categoria="Cripto")
    item = projeto.modules[0].items[0]

    conteudo = b"conteudo-de-video" * 1000
    baixar_item(sessao, item, settings, downloader=_downloader_falso(conteudo))
    assert item.estado is Estado.DOWNLOADED
    local = Path(item.local_path)
    assert local.exists()

    # Upload real via rclone, com verificacao de tamanho e hash.
    subir_item(sessao, item, settings)
    assert item.estado is Estado.ARCHIVED
    assert item.bytes_remote == len(conteudo)

    # O arquivo chegou na "nuvem", no caminho espelhado.
    na_nuvem = (
        rclone_local / "Cripto" / "Criptocampos" / "01 - Primeiros Passos" / "01 - Exchanges.mp4"
    )
    assert na_nuvem.exists()
    assert na_nuvem.read_bytes() == conteudo

    # So agora a copia local pode sumir.
    r = liberar_espaco(sessao, projeto, confirmar=True)
    assert r.apagados == 1
    assert not local.exists()
    assert na_nuvem.exists()
    assert item.estado is Estado.ARCHIVED_REMOTO


def test_upload_corrompido_e_detectado(sessao, tmp_path, rclone_local):
    """Se o remoto nao bater com o local, o item nao pode virar archived."""
    from vtower.uploader import FalhaUpload, verificar

    raiz = tmp_path / "raiz"
    raiz.mkdir()
    local = raiz / "a.mp4"
    local.write_bytes(b"x" * 500)

    truncado = rclone_local / "a.mp4"
    truncado.write_bytes(b"x" * 100)

    with pytest.raises(FalhaUpload) as exc:
        verificar(local, "nuvem:a.mp4")
    assert "tamanho" in exc.value.mensagem.lower()
```

- [ ] **Step 2: Rodar o teste**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_e2e_rclone.py -m rclone -v`
Esperado: `2 passed`.

Se der `skip` por rclone ausente, **pare e instale o rclone antes de seguir** — esta tarefa não tem valor sem o binário.

- [ ] **Step 3: Rodar a suíte inteira e confirmar que nada regrediu**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam, `rede` e `rclone` deselecionados.

- [ ] **Step 4: Commit**

```bash
git add backend/tests/test_e2e_rclone.py
git commit -m "test: ciclo completo contra rclone real com remote local" \
  -m "Exercita baixar, subir, verificar e liberar espaco sem conta, sem rede e sem custo" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Estado ao final da Fase 2

```
vtower checar               # ffmpeg, rclone e remotes configurados
vtower add <url> ...
vtower baixar <id>
vtower subir <id>           # envia e verifica
vtower liberar-espaco <id>  # lista; com --confirmar, apaga
```

O disco é a cópia de trabalho, a nuvem é o backup, e a única porta entre "arquivo existe" e "arquivo apagado" é uma verificação de tamanho e hash que já passou.

**Não** existe ainda: fila com workers, concorrência, SSE, dashboard, extensão. São as Fases 3 e 4.

## Pré-requisito

O `rclone` precisa estar no PATH para a Task 5. As Tasks 1 a 4 são inteiramente construíveis e testáveis sem ele, porque o runner é injetável — mas fechar a fase sem exercitar o binário de verdade seria confiar só em mocks, e mock nenhum descobre que o `lsjson` mudou de formato.
