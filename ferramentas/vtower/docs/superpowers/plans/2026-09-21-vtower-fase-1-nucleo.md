# vTower Fase 1 — Núcleo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Um link do YouTube (vídeo ou playlist) vira arquivos organizados em `Categoria/Projeto/Módulo/Aula.mp4`, com catálogo em SQLite, via CLI.

**Architecture:** Camadas com dependência em sentido único. `states` e `organizer` são lógica pura sem dependência nenhuma. `models`/`db` é persistência. `downloader` encapsula o yt-dlp. `catalog` faz ingestão idempotente de uma árvore capturada — a mesma função que a extensão vai usar na Fase 4. `pipeline` é o único módulo que costura ORM, organizer e downloader. `cli` e `api` são apenas cascas.

**Tech Stack:** Python 3.11+, SQLAlchemy 2.x, SQLite, yt-dlp (como biblioteca), Typer, FastAPI, pytest.

**Spec:** `docs/superpowers/specs/2026-09-21-vtower-design.md`

## Global Constraints

- Python `>=3.11` (o código usa `StrEnum`, que não existe em 3.10).
- O pacote vive em `backend/vtower/`. Os testes vivem em `backend/tests/`.
- Todo texto visível ao usuário — mensagens de CLI, erros, nomes de campo — em **português**.
- Nenhum módulo em `states.py` ou `organizer.py` pode importar SQLAlchemy, yt-dlp, FastAPI ou tocar em disco além de `Path.exists()`. São unidades puras e é isso que as torna testáveis.
- Formato default do yt-dlp, verbatim: `bestvideo[height<=1080]+bestaudio/best[height<=1080]`
- Limites de caminho, verbatim: componente 120 caracteres, caminho absoluto 240 caracteres.
- Nenhum teste pode depender de rede. O único teste que baixa de verdade é marcado `@pytest.mark.rede` e fica desabilitado por padrão.
- `Estado.ARCHIVED` é o **único** estado elegível para limpeza local. Essa invariante tem teste próprio e não pode ser afrouxada.

---

### Task 1: Scaffold do projeto e configuração

**Files:**
- Create: `pyproject.toml`
- Create: `backend/vtower/__init__.py`
- Create: `backend/vtower/config.py`
- Create: `backend/tests/__init__.py`
- Test: `backend/tests/test_config.py`

**Interfaces:**
- Consumes: nada.
- Produces:
  - `FORMATO_PADRAO: str`
  - `class Settings` (dataclass frozen) com campos `raiz_local: Path`, `db_path: Path`, `rclone_remote: str`, `rclone_prefixo: str`, `concorrencia: int`, `formato_preferido: str`, `api_token: str`
  - `Settings.from_env(env: Mapping[str, str] | None = None) -> Settings`
  - `Settings.garantir_diretorios(self) -> None`
  - `encontrar_binario(nome: str) -> str | None`
  - `checar_dependencias() -> dict[str, str | None]`
  - `gerar_token() -> str`

- [ ] **Step 1: Criar `pyproject.toml`**

```toml
[project]
name = "vtower"
version = "0.1.0"
description = "Arquivo pessoal de cursos em video"
requires-python = ">=3.11"
dependencies = [
    "sqlalchemy>=2.0",
    "yt-dlp>=2024.8.6",
    "typer>=0.12",
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "httpx>=0.27"]

[project.scripts]
vtower = "vtower.cli:app"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["backend/vtower"]

[tool.pytest.ini_options]
testpaths = ["backend/tests"]
pythonpath = ["backend"]
markers = [
    "rede: teste que acessa a internet de verdade (desabilitado por padrao)",
]
addopts = "-m 'not rede'"
```

- [ ] **Step 2: Criar o ambiente virtual e instalar**

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install --upgrade pip
.venv/Scripts/python.exe -m pip install -e ".[dev]"
```

Esperado: `Successfully installed ... vtower-0.1.0 ...`

- [ ] **Step 3: Criar os pacotes vazios**

```bash
mkdir -p backend/vtower backend/tests
touch backend/vtower/__init__.py backend/tests/__init__.py
```

- [ ] **Step 4: Escrever o teste que falha**

Criar `backend/tests/test_config.py`:

```python
from pathlib import Path

from vtower.config import FORMATO_PADRAO, Settings, encontrar_binario


def test_encontrar_binario_ausente_retorna_none(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda nome: None)
    assert encontrar_binario("binario-que-nao-existe") is None


def test_encontrar_binario_presente_retorna_caminho(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda nome: f"/usr/bin/{nome}")
    assert encontrar_binario("ffmpeg") == "/usr/bin/ffmpeg"


def test_settings_usa_defaults_quando_env_vazio(tmp_path):
    s = Settings.from_env({"VTOWER_RAIZ": str(tmp_path)})
    assert s.raiz_local == tmp_path
    assert s.concorrencia == 2
    assert s.formato_preferido == FORMATO_PADRAO
    assert s.rclone_prefixo == "vtower"


def test_settings_le_env(tmp_path):
    s = Settings.from_env(
        {
            "VTOWER_RAIZ": str(tmp_path),
            "VTOWER_CONCORRENCIA": "4",
            "VTOWER_RCLONE_REMOTE": "gdrive",
        }
    )
    assert s.concorrencia == 4
    assert s.rclone_remote == "gdrive"


def test_db_path_fica_sob_a_raiz(tmp_path):
    s = Settings.from_env({"VTOWER_RAIZ": str(tmp_path)})
    assert s.db_path == tmp_path / ".vtower" / "vtower.db"


def test_settings_eh_imutavel(tmp_path):
    import dataclasses
    import pytest

    s = Settings.from_env({"VTOWER_RAIZ": str(tmp_path)})
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.concorrencia = 9  # type: ignore[misc]
```

- [ ] **Step 5: Rodar o teste e confirmar que falha**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_config.py -v
```

Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.config'`

- [ ] **Step 6: Implementar `backend/vtower/config.py`**

```python
"""Configuracao do vTower e descoberta de binarios externos."""

from __future__ import annotations

import os
import secrets
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

FORMATO_PADRAO = "bestvideo[height<=1080]+bestaudio/best[height<=1080]"

BINARIOS_NECESSARIOS = ("ffmpeg", "rclone")


def encontrar_binario(nome: str) -> str | None:
    """Devolve o caminho do binario no PATH, ou None se nao existir."""
    return shutil.which(nome)


def checar_dependencias() -> dict[str, str | None]:
    """Mapeia cada binario externo para seu caminho, ou None se ausente."""
    return {nome: encontrar_binario(nome) for nome in BINARIOS_NECESSARIOS}


@dataclass(frozen=True)
class Settings:
    raiz_local: Path
    db_path: Path
    rclone_remote: str = ""
    rclone_prefixo: str = "vtower"
    concorrencia: int = 2
    formato_preferido: str = FORMATO_PADRAO
    api_token: str = ""

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        raiz = Path(env.get("VTOWER_RAIZ", str(Path.home() / "vTower"))).expanduser()
        return cls(
            raiz_local=raiz,
            db_path=raiz / ".vtower" / "vtower.db",
            rclone_remote=env.get("VTOWER_RCLONE_REMOTE", ""),
            rclone_prefixo=env.get("VTOWER_RCLONE_PREFIXO", "vtower"),
            concorrencia=int(env.get("VTOWER_CONCORRENCIA", "2")),
            formato_preferido=env.get("VTOWER_FORMATO", FORMATO_PADRAO),
            api_token=env.get("VTOWER_TOKEN", ""),
        )

    def garantir_diretorios(self) -> None:
        """Cria a raiz local e a pasta de metadados se ainda nao existirem."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)


def gerar_token() -> str:
    """Token compartilhado entre backend e extensao."""
    return secrets.token_urlsafe(32)
```

- [ ] **Step 7: Rodar o teste e confirmar que passa**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_config.py -v
```

Esperado: `6 passed`

- [ ] **Step 8: Commit**

```bash
git add pyproject.toml backend/
git commit -m "feat: scaffold do projeto e configuracao" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 2: Máquina de estados do item

**Files:**
- Create: `backend/vtower/states.py`
- Test: `backend/tests/test_states.py`

**Interfaces:**
- Consumes: nada.
- Produces:
  - `class Estado(StrEnum)` com `PENDING`, `DOWNLOADING`, `DOWNLOADED`, `UPLOADING`, `ARCHIVED`, `ARCHIVED_REMOTO`, `FAILED`
  - `class FailureKind(StrEnum)` com `DRM`, `NETWORK`, `AUTH`, `DISK`, `UNKNOWN`
  - `class TransicaoInvalida(Exception)`
  - `pode_transitar(de: Estado, para: Estado) -> bool`
  - `validar_transicao(de: Estado, para: Estado) -> None`
  - `elegivel_para_limpeza(estado: Estado) -> bool`
  - `deve_retentar(kind: FailureKind, tentativas: int, max_tentativas: int = 3) -> bool`
  - `estado_orfao_para_pendente(estado: Estado) -> Estado`

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_states.py`:

```python
import pytest

from vtower.states import (
    Estado,
    FailureKind,
    TransicaoInvalida,
    deve_retentar,
    elegivel_para_limpeza,
    estado_orfao_para_pendente,
    pode_transitar,
    validar_transicao,
)


@pytest.mark.parametrize(
    "de,para",
    [
        (Estado.PENDING, Estado.DOWNLOADING),
        (Estado.DOWNLOADING, Estado.DOWNLOADED),
        (Estado.DOWNLOADING, Estado.FAILED),
        (Estado.DOWNLOADED, Estado.UPLOADING),
        (Estado.UPLOADING, Estado.ARCHIVED),
        (Estado.UPLOADING, Estado.FAILED),
        (Estado.ARCHIVED, Estado.ARCHIVED_REMOTO),
        (Estado.FAILED, Estado.PENDING),
    ],
)
def test_transicoes_validas(de, para):
    assert pode_transitar(de, para)


@pytest.mark.parametrize(
    "de,para",
    [
        (Estado.PENDING, Estado.ARCHIVED),
        (Estado.PENDING, Estado.DOWNLOADED),
        (Estado.DOWNLOADING, Estado.ARCHIVED),
        (Estado.DOWNLOADED, Estado.ARCHIVED),
        (Estado.ARCHIVED_REMOTO, Estado.ARCHIVED),
        (Estado.FAILED, Estado.DOWNLOADED),
    ],
)
def test_transicoes_invalidas(de, para):
    assert not pode_transitar(de, para)


def test_validar_transicao_levanta_com_mensagem_util():
    with pytest.raises(TransicaoInvalida) as exc:
        validar_transicao(Estado.PENDING, Estado.ARCHIVED)
    assert "pending" in str(exc.value)
    assert "archived" in str(exc.value)


def test_validar_transicao_valida_nao_levanta():
    validar_transicao(Estado.PENDING, Estado.DOWNLOADING)


def test_so_archived_eh_elegivel_para_limpeza():
    assert elegivel_para_limpeza(Estado.ARCHIVED)
    for estado in Estado:
        if estado is not Estado.ARCHIVED:
            assert not elegivel_para_limpeza(estado), f"{estado} nao pode ser limpavel"


def test_downloaded_nunca_eh_limpavel():
    """A invariante que impede apagar arquivo que nao subiu para a nuvem."""
    assert not elegivel_para_limpeza(Estado.DOWNLOADED)


def test_drm_nunca_retenta():
    assert not deve_retentar(FailureKind.DRM, tentativas=0)


def test_auth_e_disk_nunca_retentam():
    assert not deve_retentar(FailureKind.AUTH, tentativas=0)
    assert not deve_retentar(FailureKind.DISK, tentativas=0)


def test_network_retenta_ate_o_limite():
    assert deve_retentar(FailureKind.NETWORK, tentativas=0)
    assert deve_retentar(FailureKind.NETWORK, tentativas=2)
    assert not deve_retentar(FailureKind.NETWORK, tentativas=3)


def test_orfaos_voltam_para_estado_seguro():
    assert estado_orfao_para_pendente(Estado.DOWNLOADING) is Estado.PENDING
    assert estado_orfao_para_pendente(Estado.UPLOADING) is Estado.DOWNLOADED
    assert estado_orfao_para_pendente(Estado.ARCHIVED) is Estado.ARCHIVED
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_states.py -v
```

Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.states'`

- [ ] **Step 3: Implementar `backend/vtower/states.py`**

```python
"""Maquina de estados do item, sem nenhuma dependencia externa."""

from __future__ import annotations

from enum import StrEnum


class Estado(StrEnum):
    PENDING = "pending"
    DOWNLOADING = "downloading"
    DOWNLOADED = "downloaded"
    UPLOADING = "uploading"
    ARCHIVED = "archived"
    ARCHIVED_REMOTO = "archived_remoto"
    FAILED = "failed"


class FailureKind(StrEnum):
    DRM = "drm"
    NETWORK = "network"
    AUTH = "auth"
    DISK = "disk"
    UNKNOWN = "unknown"


class TransicaoInvalida(Exception):
    """Tentativa de mover um item para um estado inalcancavel a partir do atual."""


#: Unica fonte de verdade sobre o que pode virar o que.
TRANSICOES: dict[Estado, frozenset[Estado]] = {
    Estado.PENDING: frozenset({Estado.DOWNLOADING}),
    Estado.DOWNLOADING: frozenset({Estado.DOWNLOADED, Estado.FAILED, Estado.PENDING}),
    Estado.DOWNLOADED: frozenset({Estado.UPLOADING, Estado.PENDING}),
    Estado.UPLOADING: frozenset({Estado.ARCHIVED, Estado.FAILED, Estado.DOWNLOADED}),
    Estado.ARCHIVED: frozenset({Estado.ARCHIVED_REMOTO, Estado.PENDING}),
    Estado.ARCHIVED_REMOTO: frozenset({Estado.PENDING}),
    Estado.FAILED: frozenset({Estado.PENDING}),
}

#: Falhas que fazem sentido tentar de novo. As demais sao definitivas.
RETRIAVEIS = frozenset({FailureKind.NETWORK})


def pode_transitar(de: Estado, para: Estado) -> bool:
    return para in TRANSICOES[de]


def validar_transicao(de: Estado, para: Estado) -> None:
    if not pode_transitar(de, para):
        raise TransicaoInvalida(f"transicao invalida: {de} -> {para}")


def elegivel_para_limpeza(estado: Estado) -> bool:
    """So o que ja foi verificado na nuvem pode ser apagado do disco."""
    return estado is Estado.ARCHIVED


def deve_retentar(kind: FailureKind, tentativas: int, max_tentativas: int = 3) -> bool:
    return kind in RETRIAVEIS and tentativas < max_tentativas


def backoff_segundos(tentativas: int) -> int:
    """5s, 10s, 20s."""
    return 5 * (2**tentativas)


def estado_orfao_para_pendente(estado: Estado) -> Estado:
    """Na inicializacao, itens sem worker cuidando deles voltam ao estado seguro anterior."""
    if estado is Estado.DOWNLOADING:
        return Estado.PENDING
    if estado is Estado.UPLOADING:
        return Estado.DOWNLOADED
    return estado
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_states.py -v
```

Esperado: `24 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/states.py backend/tests/test_states.py
git commit -m "feat: maquina de estados do item" \
  -m "So Estado.ARCHIVED e elegivel para limpeza local, com teste dedicado" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 3: Organizer — sanitização e montagem de caminhos

**Files:**
- Create: `backend/vtower/organizer.py`
- Test: `backend/tests/test_organizer.py`

**Interfaces:**
- Consumes: nada.
- Produces:
  - `MAX_COMPONENTE: int = 120`, `MAX_CAMINHO: int = 240`
  - `class CaminhoLongoDemais(Exception)`
  - `sanitizar(nome: str, max_len: int = MAX_COMPONENTE) -> str`
  - `prefixo_ordem(ordem: int, total: int) -> str`
  - `nome_modulo(ordem: int, nome: str, total: int) -> str`
  - `nome_arquivo(ordem: int, titulo: str, total: int, ext: str) -> str`
  - `montar_caminho(raiz: Path, categoria: str, projeto: str, modulo: str, arquivo: str) -> Path`
  - `ajustar_limite(caminho: Path, max_total: int = MAX_CAMINHO) -> Path`
  - `resolver_colisao(caminho: Path, existe: Callable[[Path], bool] | None = None) -> Path`

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_organizer.py`:

```python
from pathlib import Path, PureWindowsPath

import pytest

from vtower.organizer import (
    MAX_CAMINHO,
    CaminhoLongoDemais,
    ajustar_limite,
    montar_caminho,
    nome_arquivo,
    nome_modulo,
    prefixo_ordem,
    resolver_colisao,
    sanitizar,
)


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        ("Aula simples", "Aula simples"),
        ('Quais Exchanges: Binance/OKX?', "Quais Exchanges- Binance-OKX-"),
        ("Barra\\invertida", "Barra-invertida"),
        ("Pipe|asterisco*", "Pipe-asterisco-"),
        ("Aspas \"duplas\"", "Aspas -duplas-"),
        ("Menor<maior>", "Menor-maior-"),
    ],
)
def test_sanitizar_remove_caracteres_proibidos(entrada, esperado):
    assert sanitizar(entrada) == esperado


def test_sanitizar_remove_caracteres_de_controle():
    assert sanitizar("Aula\x00com\x1flixo") == "Aulacomlixo"


def test_sanitizar_colapsa_espacos():
    assert sanitizar("Aula    com   espacos") == "Aula com espacos"


def test_sanitizar_remove_ponto_e_espaco_finais():
    """O Windows descarta silenciosamente, criando divergencia entre banco e disco."""
    assert sanitizar("Aula final...") == "Aula final"
    assert sanitizar("Aula final   ") == "Aula final"


def test_sanitizar_prefixa_nomes_reservados_do_windows():
    assert sanitizar("CON") == "_CON"
    assert sanitizar("aux") == "_aux"
    assert sanitizar("COM1") == "_COM1"
    assert sanitizar("LPT9") == "_LPT9"
    assert sanitizar("NUL.txt") == "_NUL.txt"


def test_sanitizar_nao_prefixa_nome_que_so_comeca_parecido():
    assert sanitizar("CONTEUDO") == "CONTEUDO"
    assert sanitizar("COM10") == "COM10"


def test_sanitizar_trunca_no_limite_do_componente():
    resultado = sanitizar("a" * 300)
    assert len(resultado) == 120


def test_sanitizar_nome_vazio_vira_placeholder():
    assert sanitizar("") == "sem-nome"
    assert sanitizar("///") == "sem-nome"


def test_sanitizar_normaliza_unicode():
    import unicodedata

    decomposto = unicodedata.normalize("NFD", "Conheça")
    assert sanitizar(decomposto) == "Conheça"


def test_prefixo_ordem_usa_dois_digitos_ate_99():
    assert prefixo_ordem(1, total=9) == "01"
    assert prefixo_ordem(7, total=99) == "07"


def test_prefixo_ordem_expande_para_tres_digitos():
    assert prefixo_ordem(7, total=100) == "007"
    assert prefixo_ordem(120, total=250) == "120"


def test_nome_modulo_junta_prefixo_e_nome():
    assert nome_modulo(1, "Seja bem-vindo!!!", total=2) == "01 - Seja bem-vindo!!!"


def test_nome_arquivo_junta_prefixo_titulo_e_extensao():
    assert nome_arquivo(2, "Conheça o DISCORD", total=5, ext=".mp4") == "02 - Conheça o DISCORD.mp4"


def test_montar_caminho_segue_a_hierarquia():
    caminho = montar_caminho(
        Path("/raiz"), "Cripto", "Criptocampos", "01 - Boas vindas", "02 - Aula.mp4"
    )
    assert caminho == Path("/raiz/Cripto/Criptocampos/01 - Boas vindas/02 - Aula.mp4")


def test_montar_caminho_sanitiza_categoria_e_projeto():
    caminho = montar_caminho(Path("/raiz"), "Cripto/DeFi", "Curso: Avançado", "01 - M", "01 - A.mp4")
    assert caminho == Path("/raiz/Cripto-DeFi/Curso- Avançado/01 - M/01 - A.mp4")


def test_ajustar_limite_deixa_caminho_curto_intacto():
    caminho = Path("/raiz/a/b/c.mp4")
    assert ajustar_limite(caminho) == caminho


def test_ajustar_limite_encurta_o_nome_do_arquivo():
    caminho = Path("/raiz/cat/proj/mod") / ("t" * 200 + ".mp4")
    ajustado = ajustar_limite(caminho, max_total=100)
    assert len(str(ajustado)) <= 100
    assert ajustado.suffix == ".mp4"
    assert ajustado.parent == caminho.parent


def test_ajustar_limite_levanta_quando_nem_o_diretorio_cabe():
    caminho = Path("/raiz") / ("d" * 300) / "a.mp4"
    with pytest.raises(CaminhoLongoDemais):
        ajustar_limite(caminho, max_total=100)


def test_resolver_colisao_devolve_o_mesmo_quando_livre():
    caminho = Path("/raiz/a.mp4")
    assert resolver_colisao(caminho, existe=lambda p: False) == caminho


def test_resolver_colisao_anexa_sufixo_incremental():
    ocupados = {Path("/raiz/a.mp4"), Path("/raiz/a (2).mp4")}
    resultado = resolver_colisao(Path("/raiz/a.mp4"), existe=lambda p: p in ocupados)
    assert resultado == Path("/raiz/a (3).mp4")


def test_resolver_colisao_usa_o_disco_por_padrao(tmp_path):
    (tmp_path / "a.mp4").write_text("x")
    assert resolver_colisao(tmp_path / "a.mp4") == tmp_path / "a (2).mp4"


def test_caminho_realista_da_hotmart_cabe_no_limite():
    caminho = montar_caminho(
        Path("D:/vtower"),
        "Cripto",
        "Criptocampos Comunidade",
        nome_modulo(2, "Primeiros Passos", total=9),
        nome_arquivo(
            3,
            "Quais Exchanges utilizar? Binance, OKX e Kraken - Primeiros passos para comprar",
            total=12,
            ext=".mp4",
        ),
    )
    ajustado = ajustar_limite(caminho)
    assert len(str(ajustado)) <= MAX_CAMINHO
    assert ajustado.suffix == ".mp4"
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_organizer.py -v
```

Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.organizer'`

- [ ] **Step 3: Implementar `backend/vtower/organizer.py`**

```python
"""Titulo de aula -> caminho de arquivo seguro, unico e legivel.

Logica pura: nao conhece banco, rede nem yt-dlp. A unica concessao ao mundo
externo e o callback `existe` de `resolver_colisao`, injetavel nos testes.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from pathlib import Path

MAX_COMPONENTE = 120
MAX_CAMINHO = 240

_PROIBIDOS = re.compile(r'[<>:"/\\|?*]')
_CONTROLE = re.compile(r"[\x00-\x1f\x7f]")
_ESPACOS = re.compile(r"\s+")

_RESERVADOS = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)


class CaminhoLongoDemais(Exception):
    """Nem encurtando o nome do arquivo o caminho cabe no limite do sistema."""


def sanitizar(nome: str, max_len: int = MAX_COMPONENTE) -> str:
    """Aplica, nesta ordem, as regras que tornam um titulo utilizavel no Windows."""
    nome = unicodedata.normalize("NFC", nome)
    nome = _CONTROLE.sub("", nome)
    nome = _PROIBIDOS.sub("-", nome)
    nome = _ESPACOS.sub(" ", nome).strip()
    nome = nome.rstrip(". ")

    if nome.split(".")[0].upper() in _RESERVADOS:
        nome = "_" + nome

    if len(nome) > max_len:
        nome = nome[:max_len].rstrip(". ")

    return nome or "sem-nome"


def prefixo_ordem(ordem: int, total: int) -> str:
    """Zero-padded na largura do maior indice, para a ordem alfabetica bater com a do curso."""
    largura = max(2, len(str(total)))
    return f"{ordem:0{largura}d}"


def nome_modulo(ordem: int, nome: str, total: int) -> str:
    return f"{prefixo_ordem(ordem, total)} - {sanitizar(nome)}"


def nome_arquivo(ordem: int, titulo: str, total: int, ext: str) -> str:
    return f"{prefixo_ordem(ordem, total)} - {sanitizar(titulo)}{ext}"


def montar_caminho(raiz: Path, categoria: str, projeto: str, modulo: str, arquivo: str) -> Path:
    return raiz / sanitizar(categoria) / sanitizar(projeto) / modulo / arquivo


def ajustar_limite(caminho: Path, max_total: int = MAX_CAMINHO) -> Path:
    """Encurta o nome do arquivo ate o caminho absoluto caber. Nunca mexe na extensao."""
    if len(str(caminho)) <= max_total:
        return caminho

    ext = caminho.suffix
    espaco_para_stem = max_total - len(str(caminho.parent)) - len(ext) - 1
    if espaco_para_stem < 1:
        raise CaminhoLongoDemais(
            f"o diretorio sozinho ja passa de {max_total} caracteres: {caminho.parent}"
        )

    stem = caminho.stem[:espaco_para_stem].rstrip(". ") or "x"
    return caminho.with_name(f"{stem}{ext}")


def resolver_colisao(caminho: Path, existe: Callable[[Path], bool] | None = None) -> Path:
    """Anexa ' (2)', ' (3)'... ate achar um nome livre."""
    checar = existe if existe is not None else Path.exists

    if not checar(caminho):
        return caminho

    stem, ext = caminho.stem, caminho.suffix
    n = 2
    while True:
        candidato = caminho.with_name(f"{stem} ({n}){ext}")
        if not checar(candidato):
            return candidato
        n += 1
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_organizer.py -v
```

Esperado: `31 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/organizer.py backend/tests/test_organizer.py
git commit -m "feat: organizer com sanitizacao de nomes para Windows" \
  -m "Cobre caracteres proibidos, nomes reservados, truncamento por componente e por caminho absoluto, e colisao com sufixo incremental" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 4: Modelos e banco

**Files:**
- Create: `backend/vtower/models.py`
- Create: `backend/vtower/db.py`
- Test: `backend/tests/test_models.py`
- Test: `backend/tests/conftest.py`

**Interfaces:**
- Consumes: `vtower.states.Estado`, `vtower.states.FailureKind`
- Produces:
  - `class Base(DeclarativeBase)`
  - `class Project` — `id, nome, categoria, plataforma, origem_url, precisa_reautenticar, criado_em, modules`
  - `class Module` — `id, project_id, ordem, nome, project, items`
  - `class Item` — `id, module_id, ordem, titulo, source_url, duracao_s, estado, failure_kind, failure_msg, tentativas, local_path, remote_path, bytes_local, bytes_remote, hash_local, removida_na_origem, atualizado_em, module`
  - `class Job` — `id, item_id, tipo, estado, progresso, velocidade_bps, eta_s, criado_em, atualizado_em`
  - `class Setting` — `chave, valor`
  - `criar_engine(db_path: Path) -> Engine`
  - `criar_sessionmaker(engine: Engine) -> sessionmaker[Session]`
  - `inicializar(db_path: Path) -> sessionmaker[Session]`
  - Fixture pytest `sessao` que devolve uma `Session` em SQLite de memória

- [ ] **Step 1: Escrever o conftest com a fixture de sessão**

Criar `backend/tests/conftest.py`:

```python
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from vtower.models import Base


@pytest.fixture
def sessao() -> Iterator[Session]:
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    with sessionmaker(engine)() as s:
        yield s
```

- [ ] **Step 2: Escrever o teste que falha**

Criar `backend/tests/test_models.py`:

```python
import pytest
from sqlalchemy.exc import IntegrityError

from vtower.models import Item, Module, Project
from vtower.states import Estado


def _projeto(sessao, nome="Curso", categoria="Sem categoria") -> Project:
    p = Project(nome=nome, categoria=categoria, plataforma="youtube")
    sessao.add(p)
    sessao.flush()
    return p


def test_projeto_nasce_sem_categoria(sessao):
    p = Project(nome="Curso", plataforma="youtube")
    sessao.add(p)
    sessao.flush()
    assert p.categoria == "Sem categoria"
    assert p.precisa_reautenticar is False


def test_projeto_e_unico_por_categoria_e_nome(sessao):
    _projeto(sessao, "Curso", "Cripto")
    _projeto(sessao, "Curso", "Cripto")
    with pytest.raises(IntegrityError):
        sessao.flush()


def test_mesmo_nome_em_categorias_diferentes_e_permitido(sessao):
    _projeto(sessao, "Curso", "Cripto")
    _projeto(sessao, "Curso", "Marketing")
    sessao.flush()


def test_item_nasce_pendente(sessao):
    p = _projeto(sessao)
    m = Module(project=p, ordem=1, nome="Geral")
    i = Item(module=m, ordem=1, titulo="Aula", source_url="https://x/1")
    sessao.add(i)
    sessao.flush()
    assert i.estado == Estado.PENDING
    assert i.tentativas == 0
    assert i.removida_na_origem is False
    assert i.local_path is None


def test_item_e_unico_por_modulo_e_source_url(sessao):
    """A chave e a URL, nao a ordem: instrutor reordena curso o tempo todo."""
    p = _projeto(sessao)
    m = Module(project=p, ordem=1, nome="Geral")
    sessao.add(Item(module=m, ordem=1, titulo="A", source_url="https://x/1"))
    sessao.add(Item(module=m, ordem=2, titulo="B", source_url="https://x/1"))
    with pytest.raises(IntegrityError):
        sessao.flush()


def test_mesma_url_em_modulos_diferentes_e_permitida(sessao):
    p = _projeto(sessao)
    m1 = Module(project=p, ordem=1, nome="A")
    m2 = Module(project=p, ordem=2, nome="B")
    sessao.add(Item(module=m1, ordem=1, titulo="X", source_url="https://x/1"))
    sessao.add(Item(module=m2, ordem=1, titulo="X", source_url="https://x/1"))
    sessao.flush()


def test_modulos_saem_ordenados(sessao):
    p = _projeto(sessao)
    sessao.add(Module(project=p, ordem=3, nome="C"))
    sessao.add(Module(project=p, ordem=1, nome="A"))
    sessao.add(Module(project=p, ordem=2, nome="B"))
    sessao.flush()
    sessao.refresh(p)
    assert [m.nome for m in p.modules] == ["A", "B", "C"]


def test_apagar_projeto_apaga_modulos_e_itens(sessao):
    p = _projeto(sessao)
    m = Module(project=p, ordem=1, nome="Geral")
    sessao.add(Item(module=m, ordem=1, titulo="Aula", source_url="https://x/1"))
    sessao.flush()
    sessao.delete(p)
    sessao.flush()
    assert sessao.query(Module).count() == 0
    assert sessao.query(Item).count() == 0


def test_inicializar_cria_o_arquivo_de_banco(tmp_path):
    from vtower.db import inicializar

    db = tmp_path / "sub" / "vtower.db"
    inicializar(db)
    assert db.exists()
```

- [ ] **Step 3: Rodar o teste e confirmar que falha**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_models.py -v
```

Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.models'`

- [ ] **Step 4: Implementar `backend/vtower/models.py`**

```python
"""Esquema do catalogo."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from vtower.states import Estado, FailureKind


def _agora() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "project"
    __table_args__ = (UniqueConstraint("categoria", "nome", name="uq_project_categoria_nome"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str]
    categoria: Mapped[str] = mapped_column(default="Sem categoria")
    plataforma: Mapped[str]
    origem_url: Mapped[str | None] = mapped_column(default=None)
    precisa_reautenticar: Mapped[bool] = mapped_column(default=False)
    criado_em: Mapped[datetime] = mapped_column(default=_agora)

    modules: Mapped[list[Module]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Module.ordem",
    )


class Module(Base):
    __tablename__ = "module"
    __table_args__ = (UniqueConstraint("project_id", "ordem", name="uq_module_project_ordem"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"))
    ordem: Mapped[int]
    nome: Mapped[str]

    project: Mapped[Project] = relationship(back_populates="modules")
    items: Mapped[list[Item]] = relationship(
        back_populates="module",
        cascade="all, delete-orphan",
        order_by="Item.ordem",
    )


class Item(Base):
    __tablename__ = "item"
    __table_args__ = (
        UniqueConstraint("module_id", "source_url", name="uq_item_module_source_url"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("module.id", ondelete="CASCADE"))
    ordem: Mapped[int]
    titulo: Mapped[str]
    source_url: Mapped[str]
    duracao_s: Mapped[int | None] = mapped_column(default=None)

    estado: Mapped[Estado] = mapped_column(default=Estado.PENDING)
    failure_kind: Mapped[FailureKind | None] = mapped_column(default=None)
    failure_msg: Mapped[str | None] = mapped_column(default=None)
    tentativas: Mapped[int] = mapped_column(default=0)

    local_path: Mapped[str | None] = mapped_column(default=None)
    remote_path: Mapped[str | None] = mapped_column(default=None)
    bytes_local: Mapped[int | None] = mapped_column(default=None)
    bytes_remote: Mapped[int | None] = mapped_column(default=None)
    hash_local: Mapped[str | None] = mapped_column(default=None)

    removida_na_origem: Mapped[bool] = mapped_column(default=False)
    atualizado_em: Mapped[datetime] = mapped_column(default=_agora, onupdate=_agora)

    module: Mapped[Module] = relationship(back_populates="items")


class Job(Base):
    __tablename__ = "job"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("item.id", ondelete="CASCADE"))
    tipo: Mapped[str]  # 'download' | 'upload'
    estado: Mapped[str] = mapped_column(default="queued")
    progresso: Mapped[float] = mapped_column(default=0.0)
    velocidade_bps: Mapped[int | None] = mapped_column(default=None)
    eta_s: Mapped[int | None] = mapped_column(default=None)
    criado_em: Mapped[datetime] = mapped_column(default=_agora)
    atualizado_em: Mapped[datetime] = mapped_column(default=_agora, onupdate=_agora)


class Setting(Base):
    __tablename__ = "setting"

    chave: Mapped[str] = mapped_column(primary_key=True)
    valor: Mapped[str]
```

- [ ] **Step 5: Implementar `backend/vtower/db.py`**

```python
"""Engine, sessao e criacao do esquema."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from vtower.models import Base


def criar_engine(db_path: Path) -> Engine:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{db_path}")

    @event.listens_for(engine, "connect")
    def _configurar_conexao(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

    return engine


def criar_sessionmaker(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine)


def inicializar(db_path: Path) -> sessionmaker[Session]:
    """Cria o arquivo, o esquema e devolve a fabrica de sessoes."""
    engine = criar_engine(db_path)
    Base.metadata.create_all(engine)
    return criar_sessionmaker(engine)
```

- [ ] **Step 6: Rodar o teste e confirmar que passa**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_models.py -v
```

Esperado: `9 passed`

- [ ] **Step 7: Commit**

```bash
git add backend/vtower/models.py backend/vtower/db.py backend/tests/test_models.py backend/tests/conftest.py
git commit -m "feat: esquema do catalogo em SQLite" \
  -m "Item e unico por (module_id, source_url), nao por ordem: curso reordenado nao duplica aula" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 5: Ingestão idempotente de uma árvore capturada

Este é o coração da Fase 4 sendo construído já na Fase 1: a extensão da Hotmart, quando chegar, vai chamar exatamente esta função.

**Files:**
- Create: `backend/vtower/captura.py`
- Create: `backend/vtower/catalog.py`
- Test: `backend/tests/test_catalog.py`

**Interfaces:**
- Consumes: `vtower.models.{Project, Module, Item}`, `vtower.states.Estado`
- Produces:
  - `captura.AulaCapturada` — dataclass frozen: `ordem: int`, `titulo: str`, `url: str`, `duracao_s: int | None = None`
  - `captura.ModuloCapturado` — dataclass frozen: `ordem: int`, `nome: str`, `aulas: tuple[AulaCapturada, ...]`
  - `captura.ArvoreCapturada` — dataclass frozen: `plataforma: str`, `projeto_nome: str`, `origem_url: str | None`, `modulos: tuple[ModuloCapturado, ...]`
  - `catalog.ingerir(sessao: Session, arvore: ArvoreCapturada, categoria: str = "Sem categoria") -> Project`
  - `catalog.ResultadoIngestao` — dataclass frozen: `projeto: Project`, `criados: int`, `atualizados: int`, `removidos: int`
  - `catalog.ingerir_detalhado(sessao, arvore, categoria) -> ResultadoIngestao`

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_catalog.py`:

```python
from vtower.captura import ArvoreCapturada, AulaCapturada, ModuloCapturado
from vtower.catalog import ingerir, ingerir_detalhado
from vtower.models import Item, Project
from vtower.states import Estado


def arvore(*aulas: tuple[int, str, str], nome="Criptocampos") -> ArvoreCapturada:
    return ArvoreCapturada(
        plataforma="hotmart",
        projeto_nome=nome,
        origem_url="https://hotmart.com/club/cripto",
        modulos=(
            ModuloCapturado(
                ordem=1,
                nome="Seja bem-vindo",
                aulas=tuple(AulaCapturada(ordem=o, titulo=t, url=u) for o, t, u in aulas),
            ),
        ),
    )


def test_ingestao_cria_projeto_modulos_e_itens(sessao):
    p = ingerir(sessao, arvore((1, "Aula A", "https://x/a"), (2, "Aula B", "https://x/b")))
    assert p.nome == "Criptocampos"
    assert p.categoria == "Sem categoria"
    assert len(p.modules) == 1
    assert [i.titulo for i in p.modules[0].items] == ["Aula A", "Aula B"]
    assert all(i.estado == Estado.PENDING for i in p.modules[0].items)


def test_ingestao_aceita_categoria_explicita(sessao):
    p = ingerir(sessao, arvore((1, "A", "https://x/a")), categoria="Cripto")
    assert p.categoria == "Cripto"


def test_reingestao_nao_duplica(sessao):
    a = arvore((1, "Aula A", "https://x/a"))
    ingerir(sessao, a)
    ingerir(sessao, a)
    assert sessao.query(Project).count() == 1
    assert sessao.query(Item).count() == 1


def test_reingestao_adiciona_aula_nova(sessao):
    ingerir(sessao, arvore((1, "Aula A", "https://x/a")))
    p = ingerir(sessao, arvore((1, "Aula A", "https://x/a"), (2, "Aula B", "https://x/b")))
    assert len(p.modules[0].items) == 2


def test_reingestao_preserva_estado_e_arquivo(sessao):
    """A regra que torna reclicar a extensao uma operacao segura."""
    p = ingerir(sessao, arvore((1, "Aula A", "https://x/a")))
    item = p.modules[0].items[0]
    item.estado = Estado.ARCHIVED
    item.local_path = "D:/vtower/a.mp4"
    item.bytes_local = 12345
    sessao.flush()

    p = ingerir(sessao, arvore((1, "Aula A", "https://x/a")))
    item = p.modules[0].items[0]
    assert item.estado == Estado.ARCHIVED
    assert item.local_path == "D:/vtower/a.mp4"
    assert item.bytes_local == 12345


def test_reingestao_atualiza_titulo_e_ordem(sessao):
    ingerir(sessao, arvore((1, "Titulo velho", "https://x/a")))
    p = ingerir(sessao, arvore((5, "Titulo novo", "https://x/a")))
    item = p.modules[0].items[0]
    assert item.titulo == "Titulo novo"
    assert item.ordem == 5


def test_aula_sumida_da_origem_e_marcada_nao_apagada(sessao):
    ingerir(sessao, arvore((1, "Aula A", "https://x/a"), (2, "Aula B", "https://x/b")))
    p = ingerir(sessao, arvore((1, "Aula A", "https://x/a")))

    assert len(p.modules[0].items) == 2
    sumida = next(i for i in p.modules[0].items if i.source_url == "https://x/b")
    assert sumida.removida_na_origem is True
    presente = next(i for i in p.modules[0].items if i.source_url == "https://x/a")
    assert presente.removida_na_origem is False


def test_aula_que_volta_para_a_origem_e_desmarcada(sessao):
    ingerir(sessao, arvore((1, "A", "https://x/a"), (2, "B", "https://x/b")))
    ingerir(sessao, arvore((1, "A", "https://x/a")))
    p = ingerir(sessao, arvore((1, "A", "https://x/a"), (2, "B", "https://x/b")))
    assert all(i.removida_na_origem is False for i in p.modules[0].items)


def test_reingestao_adiciona_modulo_novo(sessao):
    base = arvore((1, "A", "https://x/a"))
    ingerir(sessao, base)
    nova = ArvoreCapturada(
        plataforma="hotmart",
        projeto_nome="Criptocampos",
        origem_url="https://hotmart.com/club/cripto",
        modulos=base.modulos
        + (ModuloCapturado(2, "Primeiros Passos", (AulaCapturada(1, "C", "https://x/c"),)),),
    )
    p = ingerir(sessao, nova)
    assert [m.nome for m in p.modules] == ["Seja bem-vindo", "Primeiros Passos"]


def test_resultado_detalhado_conta_as_mudancas(sessao):
    ingerir(sessao, arvore((1, "A", "https://x/a"), (2, "B", "https://x/b")))
    r = ingerir_detalhado(sessao, arvore((1, "A renomeada", "https://x/a"), (2, "C", "https://x/c")))
    assert r.criados == 1
    assert r.atualizados == 1
    assert r.removidos == 1


def test_projetos_diferentes_nao_se_misturam(sessao):
    ingerir(sessao, arvore((1, "A", "https://x/a"), nome="Curso 1"))
    ingerir(sessao, arvore((1, "A", "https://x/a"), nome="Curso 2"))
    assert sessao.query(Project).count() == 2
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_catalog.py -v
```

Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.captura'`

- [ ] **Step 3: Implementar `backend/vtower/captura.py`**

```python
"""Formato neutro de arvore de curso.

Tanto o extrator de URL (Fase 1) quanto a extensao da Hotmart (Fase 4)
produzem estas estruturas. O catalogo so conhece elas.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AulaCapturada:
    ordem: int
    titulo: str
    url: str
    duracao_s: int | None = None


@dataclass(frozen=True)
class ModuloCapturado:
    ordem: int
    nome: str
    aulas: tuple[AulaCapturada, ...]


@dataclass(frozen=True)
class ArvoreCapturada:
    plataforma: str
    projeto_nome: str
    origem_url: str | None
    modulos: tuple[ModuloCapturado, ...]
```

- [ ] **Step 4: Implementar `backend/vtower/catalog.py`**

```python
"""Ingestao idempotente e aditiva de uma arvore capturada.

Reclicar a extensao num curso ja importado e uma operacao corriqueira e
precisa ser segura: nada que ja foi baixado e perdido, e aula que sumiu da
origem e preservada — e justamente quando o instrutor tira algo do ar que
a copia importa.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from vtower.captura import ArvoreCapturada, ModuloCapturado
from vtower.models import Item, Module, Project


@dataclass(frozen=True)
class ResultadoIngestao:
    projeto: Project
    criados: int
    atualizados: int
    removidos: int


def _achar_ou_criar_projeto(sessao: Session, arvore: ArvoreCapturada, categoria: str) -> Project:
    stmt = select(Project).where(Project.nome == arvore.projeto_nome)
    if arvore.origem_url is not None:
        stmt = stmt.where(Project.origem_url == arvore.origem_url)

    projeto = sessao.scalars(stmt).first()
    if projeto is not None:
        return projeto

    projeto = Project(
        nome=arvore.projeto_nome,
        categoria=categoria,
        plataforma=arvore.plataforma,
        origem_url=arvore.origem_url,
    )
    sessao.add(projeto)
    sessao.flush()
    return projeto


def _achar_ou_criar_modulo(sessao: Session, projeto: Project, cap: ModuloCapturado) -> Module:
    modulo = sessao.scalars(
        select(Module).where(Module.project_id == projeto.id, Module.nome == cap.nome)
    ).first()

    if modulo is None:
        modulo = Module(project=projeto, ordem=cap.ordem, nome=cap.nome)
        sessao.add(modulo)
        sessao.flush()
    elif modulo.ordem != cap.ordem:
        modulo.ordem = cap.ordem

    return modulo


def ingerir_detalhado(
    sessao: Session, arvore: ArvoreCapturada, categoria: str = "Sem categoria"
) -> ResultadoIngestao:
    projeto = _achar_ou_criar_projeto(sessao, arvore, categoria)
    criados = atualizados = 0
    urls_vistas: set[tuple[int, str]] = set()

    for cap_modulo in arvore.modulos:
        modulo = _achar_ou_criar_modulo(sessao, projeto, cap_modulo)

        existentes = {i.source_url: i for i in modulo.items}
        for cap_aula in cap_modulo.aulas:
            urls_vistas.add((modulo.id, cap_aula.url))
            item = existentes.get(cap_aula.url)

            if item is None:
                sessao.add(
                    Item(
                        module=modulo,
                        ordem=cap_aula.ordem,
                        titulo=cap_aula.titulo,
                        source_url=cap_aula.url,
                        duracao_s=cap_aula.duracao_s,
                    )
                )
                criados += 1
                continue

            mudou = False
            if item.titulo != cap_aula.titulo:
                item.titulo = cap_aula.titulo
                mudou = True
            if item.ordem != cap_aula.ordem:
                item.ordem = cap_aula.ordem
                mudou = True
            if cap_aula.duracao_s is not None and item.duracao_s != cap_aula.duracao_s:
                item.duracao_s = cap_aula.duracao_s
                mudou = True
            if item.removida_na_origem:
                item.removida_na_origem = False
                mudou = True
            if mudou:
                atualizados += 1

        sessao.flush()

    # Aula que sumiu da origem nunca e apagada: so marcada.
    removidos = 0
    for modulo in projeto.modules:
        for item in modulo.items:
            sumiu = (modulo.id, item.source_url) not in urls_vistas
            if sumiu and not item.removida_na_origem:
                item.removida_na_origem = True
                removidos += 1

    sessao.flush()
    sessao.refresh(projeto)
    return ResultadoIngestao(projeto, criados, atualizados, removidos)


def ingerir(
    sessao: Session, arvore: ArvoreCapturada, categoria: str = "Sem categoria"
) -> Project:
    return ingerir_detalhado(sessao, arvore, categoria).projeto
```

- [ ] **Step 5: Rodar o teste e confirmar que passa**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_catalog.py -v
```

Esperado: `11 passed`

- [ ] **Step 6: Commit**

```bash
git add backend/vtower/captura.py backend/vtower/catalog.py backend/tests/test_catalog.py
git commit -m "feat: ingestao idempotente e aditiva de arvore de curso" \
  -m "Reclicar a captura preserva estado e arquivos; aula sumida da origem e marcada, nunca apagada" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 6: Downloader — wrapper do yt-dlp e classificação de erro

**Files:**
- Create: `backend/vtower/downloader.py`
- Test: `backend/tests/test_downloader.py`

**Interfaces:**
- Consumes: `vtower.states.FailureKind`, `vtower.config.FORMATO_PADRAO`
- Produces:
  - `class Progresso` — frozen: `baixados: int`, `total: int | None`, `velocidade_bps: int | None`, `eta_s: int | None`; propriedade `fracao: float`
  - `class ResultadoDownload` — frozen: `caminho: Path`, `bytes: int`
  - `class FalhaDownload(Exception)` — atributos `kind: FailureKind`, `mensagem: str`
  - `classificar_erro(exc: BaseException) -> FailureKind`
  - `baixar(url: str, destino: Path, formato: str = FORMATO_PADRAO, *, cookiefile: Path | None = None, on_progress: Callable[[Progresso], None] | None = None, ydl_factory: Callable[[dict], AbstractContextManager] | None = None) -> ResultadoDownload`

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_downloader.py`:

```python
from contextlib import contextmanager
from pathlib import Path

import pytest

from vtower.downloader import (
    FalhaDownload,
    Progresso,
    baixar,
    classificar_erro,
)
from vtower.states import FailureKind


@pytest.mark.parametrize(
    "mensagem,esperado",
    [
        ("This video is DRM protected", FailureKind.DRM),
        ("Widevine license required", FailureKind.DRM),
        ("PlayReady content cannot be downloaded", FailureKind.DRM),
        ("HTTP Error 403: Forbidden", FailureKind.AUTH),
        ("Please sign in to view this video", FailureKind.AUTH),
        ("Use --cookies to pass cookies", FailureKind.AUTH),
        ("The read operation timed out", FailureKind.NETWORK),
        ("Connection reset by peer", FailureKind.NETWORK),
        ("HTTP Error 503: Service Unavailable", FailureKind.NETWORK),
        ("[Errno 28] No space left on device", FailureKind.DISK),
        ("algo completamente inesperado", FailureKind.UNKNOWN),
    ],
)
def test_classificar_erro(mensagem, esperado):
    assert classificar_erro(Exception(mensagem)) is esperado


def test_drm_tem_prioridade_sobre_auth():
    """Mensagem que cita DRM e login ao mesmo tempo e DRM: o retry nao ajudaria."""
    assert classificar_erro(Exception("DRM protected, please sign in")) is FailureKind.DRM


def test_progresso_calcula_fracao():
    assert Progresso(baixados=50, total=100, velocidade_bps=None, eta_s=None).fracao == 0.5


def test_progresso_sem_total_e_zero():
    assert Progresso(baixados=50, total=None, velocidade_bps=None, eta_s=None).fracao == 0.0


def test_progresso_nunca_passa_de_um():
    assert Progresso(baixados=150, total=100, velocidade_bps=None, eta_s=None).fracao == 1.0


def _fake_ydl(conteudo=b"video", ext=".mp4", erro=None, progressos=()):
    """Fabrica um YoutubeDL falso que escreve um arquivo em vez de baixar."""

    @contextmanager
    def factory(opts: dict):
        class FakeYDL:
            def download(self, urls):
                if erro is not None:
                    raise erro
                for hook in opts.get("progress_hooks", []):
                    for p in progressos:
                        hook(p)
                alvo = Path(opts["outtmpl"].replace("%(ext)s", ext.lstrip(".")))
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_bytes(conteudo)

        yield FakeYDL()

    return factory


def test_baixar_grava_no_destino_exato(tmp_path):
    destino = tmp_path / "cat" / "proj" / "01 - Aula.mp4"
    resultado = baixar("https://x/1", destino, ydl_factory=_fake_ydl())
    assert resultado.caminho == destino
    assert destino.read_bytes() == b"video"
    assert resultado.bytes == 5


def test_baixar_renomeia_quando_a_extensao_difere(tmp_path):
    destino = tmp_path / "01 - Aula.mp4"
    resultado = baixar("https://x/1", destino, ydl_factory=_fake_ydl(ext=".mkv"))
    assert resultado.caminho == destino
    assert destino.exists()
    assert not (tmp_path / "01 - Aula.mkv").exists()


def test_baixar_repassa_o_formato(tmp_path):
    capturado = {}

    @contextmanager
    def factory(opts):
        capturado.update(opts)

        class FakeYDL:
            def download(self, urls):
                Path(opts["outtmpl"].replace("%(ext)s", "mp4")).write_bytes(b"x")

        yield FakeYDL()

    baixar("https://x/1", tmp_path / "a.mp4", formato="worst", ydl_factory=factory)
    assert capturado["format"] == "worst"
    assert capturado["continuedl"] is True


def test_baixar_emite_progresso(tmp_path):
    vistos: list[Progresso] = []
    progressos = [
        {"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100, "speed": 1000.0, "eta": 3},
        {"status": "finished", "downloaded_bytes": 100, "total_bytes": 100},
    ]
    baixar(
        "https://x/1",
        tmp_path / "a.mp4",
        on_progress=vistos.append,
        ydl_factory=_fake_ydl(progressos=progressos),
    )
    assert len(vistos) == 1
    assert vistos[0].fracao == 0.5
    assert vistos[0].velocidade_bps == 1000
    assert vistos[0].eta_s == 3


def test_baixar_converte_erro_em_falha_classificada(tmp_path):
    factory = _fake_ydl(erro=Exception("This video is DRM protected"))
    with pytest.raises(FalhaDownload) as exc:
        baixar("https://x/1", tmp_path / "a.mp4", ydl_factory=factory)
    assert exc.value.kind is FailureKind.DRM
    assert "DRM" in exc.value.mensagem


def test_baixar_falha_quando_nada_foi_escrito(tmp_path):
    @contextmanager
    def factory(opts):
        class FakeYDL:
            def download(self, urls):
                pass

        yield FakeYDL()

    with pytest.raises(FalhaDownload) as exc:
        baixar("https://x/1", tmp_path / "a.mp4", ydl_factory=factory)
    assert exc.value.kind is FailureKind.UNKNOWN


def test_baixar_ignora_arquivos_part(tmp_path):
    destino = tmp_path / "a.mp4"
    (tmp_path / "a.mp4.part").write_bytes(b"parcial")
    resultado = baixar("https://x/1", destino, ydl_factory=_fake_ydl())
    assert resultado.caminho == destino
    assert resultado.bytes == 5


@pytest.mark.rede
def test_baixar_de_verdade_do_youtube(tmp_path):
    """Roda com: pytest -m rede"""
    destino = tmp_path / "teste.mp4"
    resultado = baixar(
        "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
        destino,
        formato="worst[height<=144]",
    )
    assert resultado.caminho.exists()
    assert resultado.bytes > 0
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_downloader.py -v
```

Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.downloader'`

- [ ] **Step 3: Implementar `backend/vtower/downloader.py`**

```python
"""Wrapper do yt-dlp: progresso e erros estruturados em vez de texto de terminal."""

from __future__ import annotations

import os
from collections.abc import Callable
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from pathlib import Path

from vtower.config import FORMATO_PADRAO
from vtower.states import FailureKind

# Ordem importa: DRM e definitivo e ganha de qualquer outra pista na mensagem.
_PISTAS: tuple[tuple[FailureKind, tuple[str, ...]], ...] = (
    (FailureKind.DRM, ("drm", "widevine", "playready", "fairplay", "license server")),
    (FailureKind.DISK, ("no space left", "errno 28", "disk full")),
    (
        FailureKind.AUTH,
        ("403", "forbidden", "sign in", "log in", "login", "unauthorized",
         "--cookies", "private video", "members-only", "subscribe"),
    ),
    (
        FailureKind.NETWORK,
        ("timed out", "timeout", "connection", "network", "unreachable",
         "temporary failure", "500", "502", "503", "504", "reset by peer"),
    ),
)


def classificar_erro(exc: BaseException) -> FailureKind:
    texto = str(exc).lower()
    for kind, pistas in _PISTAS:
        if any(p in texto for p in pistas):
            return kind
    return FailureKind.UNKNOWN


@dataclass(frozen=True)
class Progresso:
    baixados: int
    total: int | None
    velocidade_bps: int | None
    eta_s: int | None

    @property
    def fracao(self) -> float:
        if not self.total:
            return 0.0
        return min(1.0, self.baixados / self.total)


@dataclass(frozen=True)
class ResultadoDownload:
    caminho: Path
    bytes: int


class FalhaDownload(Exception):
    def __init__(self, kind: FailureKind, mensagem: str) -> None:
        super().__init__(mensagem)
        self.kind = kind
        self.mensagem = mensagem


@contextmanager
def _ydl_real(opts: dict):
    import yt_dlp

    with yt_dlp.YoutubeDL(opts) as ydl:
        yield ydl


def _achar_produzido(destino: Path) -> Path | None:
    """Localiza o arquivo que o yt-dlp escreveu, qualquer que tenha sido a extensao."""
    pasta, stem = destino.parent, destino.stem
    if not pasta.is_dir():
        return None
    candidatos = [
        pasta / nome
        for nome in os.listdir(pasta)
        if nome.startswith(stem + ".") and not nome.endswith((".part", ".ytdl"))
    ]
    return candidatos[0] if candidatos else None


def baixar(
    url: str,
    destino: Path,
    formato: str = FORMATO_PADRAO,
    *,
    cookiefile: Path | None = None,
    on_progress: Callable[[Progresso], None] | None = None,
    ydl_factory: Callable[[dict], AbstractContextManager] | None = None,
) -> ResultadoDownload:
    """Baixa `url` para exatamente `destino`. Levanta FalhaDownload classificada."""
    destino.parent.mkdir(parents=True, exist_ok=True)

    def hook(d: dict) -> None:
        if on_progress is None or d.get("status") != "downloading":
            return
        velocidade = d.get("speed")
        on_progress(
            Progresso(
                baixados=d.get("downloaded_bytes") or 0,
                total=d.get("total_bytes") or d.get("total_bytes_estimate"),
                velocidade_bps=int(velocidade) if velocidade else None,
                eta_s=d.get("eta"),
            )
        )

    opts: dict = {
        "format": formato,
        "outtmpl": str(destino.parent / f"{destino.stem}.%(ext)s"),
        "merge_output_format": destino.suffix.lstrip(".") or "mp4",
        "continuedl": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "progress_hooks": [hook],
        "retries": 3,
        "concurrent_fragment_downloads": 1,
    }
    if cookiefile is not None:
        opts["cookiefile"] = str(cookiefile)

    factory = ydl_factory if ydl_factory is not None else _ydl_real

    try:
        with factory(opts) as ydl:
            ydl.download([url])
    except Exception as exc:  # noqa: BLE001 — classificamos e re-levantamos
        raise FalhaDownload(classificar_erro(exc), str(exc)) from exc

    produzido = _achar_produzido(destino)
    if produzido is None:
        raise FalhaDownload(
            FailureKind.UNKNOWN, f"o yt-dlp terminou sem escrever arquivo em {destino.parent}"
        )

    if produzido != destino:
        produzido.replace(destino)

    return ResultadoDownload(caminho=destino, bytes=destino.stat().st_size)
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_downloader.py -v
```

Esperado: `19 passed, 1 deselected`

- [ ] **Step 5: Confirmar que o teste de rede realmente funciona**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_downloader.py -m rede -v
```

Esperado: `1 passed` (baixa um vídeo público curto em 144p). Se falhar por rede, não bloqueie a tarefa — registre e siga.

- [ ] **Step 6: Commit**

```bash
git add backend/vtower/downloader.py backend/tests/test_downloader.py
git commit -m "feat: downloader com yt-dlp como biblioteca" \
  -m "Erros classificados em drm/auth/network/disk; DRM tem prioridade porque retry nao ajudaria" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 7: Extrator — URL do YouTube vira árvore capturada

**Files:**
- Create: `backend/vtower/extrator.py`
- Test: `backend/tests/test_extrator.py`

**Interfaces:**
- Consumes: `vtower.captura.{ArvoreCapturada, ModuloCapturado, AulaCapturada}`, `vtower.downloader.{FalhaDownload, classificar_erro}`
- Produces:
  - `extrair_arvore(url: str, *, modulo: str = "Geral", ydl_factory: Callable[[dict], AbstractContextManager] | None = None) -> ArvoreCapturada`
  - `plataforma_de(url: str) -> str`

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_extrator.py`:

```python
from contextlib import contextmanager

import pytest

from vtower.downloader import FalhaDownload
from vtower.extrator import extrair_arvore, plataforma_de
from vtower.states import FailureKind


@pytest.mark.parametrize(
    "url,esperado",
    [
        ("https://www.youtube.com/watch?v=abc", "youtube"),
        ("https://youtu.be/abc", "youtube"),
        ("https://hotmart.com/pt-BR/club/x/products/1/content/y", "hotmart"),
        ("https://vimeo.com/123", "generico"),
    ],
)
def test_plataforma_de(url, esperado):
    assert plataforma_de(url) == esperado


def _fake_ydl(info, erro=None):
    @contextmanager
    def factory(opts):
        class FakeYDL:
            def extract_info(self, url, download=False):
                if erro is not None:
                    raise erro
                return info

        yield FakeYDL()

    return factory


def test_video_unico_vira_projeto_de_uma_aula():
    info = {
        "_type": "video",
        "id": "abc",
        "title": "Como usar o Binance",
        "duration": 630,
        "webpage_url": "https://www.youtube.com/watch?v=abc",
    }
    arvore = extrair_arvore("https://www.youtube.com/watch?v=abc", ydl_factory=_fake_ydl(info))

    assert arvore.plataforma == "youtube"
    assert arvore.projeto_nome == "Como usar o Binance"
    assert len(arvore.modulos) == 1
    assert arvore.modulos[0].nome == "Geral"
    aula = arvore.modulos[0].aulas[0]
    assert aula.ordem == 1
    assert aula.titulo == "Como usar o Binance"
    assert aula.duracao_s == 630


def test_playlist_vira_projeto_com_varias_aulas():
    info = {
        "_type": "playlist",
        "title": "Curso de Cripto",
        "webpage_url": "https://www.youtube.com/playlist?list=PL1",
        "entries": [
            {"title": "Aula 1", "url": "https://youtu.be/a", "duration": 100},
            {"title": "Aula 2", "url": "https://youtu.be/b", "duration": 200},
        ],
    }
    arvore = extrair_arvore("https://www.youtube.com/playlist?list=PL1", ydl_factory=_fake_ydl(info))

    assert arvore.projeto_nome == "Curso de Cripto"
    aulas = arvore.modulos[0].aulas
    assert [a.ordem for a in aulas] == [1, 2]
    assert [a.titulo for a in aulas] == ["Aula 1", "Aula 2"]
    assert [a.url for a in aulas] == ["https://youtu.be/a", "https://youtu.be/b"]


def test_playlist_ignora_entradas_nulas():
    """Video removido ou privado aparece como None na lista do yt-dlp."""
    info = {
        "_type": "playlist",
        "title": "Curso",
        "webpage_url": "https://x/pl",
        "entries": [None, {"title": "Aula 2", "url": "https://youtu.be/b"}],
    }
    arvore = extrair_arvore("https://x/pl", ydl_factory=_fake_ydl(info))
    aulas = arvore.modulos[0].aulas
    assert len(aulas) == 1
    assert aulas[0].ordem == 1


def test_entrada_sem_url_usa_o_id():
    info = {
        "_type": "playlist",
        "title": "Curso",
        "webpage_url": "https://x/pl",
        "entries": [{"title": "Aula", "id": "xyz"}],
    }
    arvore = extrair_arvore("https://x/pl", ydl_factory=_fake_ydl(info))
    assert arvore.modulos[0].aulas[0].url == "xyz"


def test_nome_do_modulo_e_configuravel():
    info = {"_type": "video", "title": "T", "webpage_url": "https://x/1"}
    arvore = extrair_arvore("https://x/1", modulo="Introducao", ydl_factory=_fake_ydl(info))
    assert arvore.modulos[0].nome == "Introducao"


def test_sem_titulo_usa_placeholder():
    info = {"_type": "video", "webpage_url": "https://x/1"}
    arvore = extrair_arvore("https://x/1", ydl_factory=_fake_ydl(info))
    assert arvore.projeto_nome == "Sem titulo"


def test_erro_do_ytdlp_vira_falha_classificada():
    factory = _fake_ydl(None, erro=Exception("HTTP Error 403: Forbidden"))
    with pytest.raises(FalhaDownload) as exc:
        extrair_arvore("https://x/1", ydl_factory=factory)
    assert exc.value.kind is FailureKind.AUTH


def test_info_vazia_vira_falha():
    with pytest.raises(FalhaDownload):
        extrair_arvore("https://x/1", ydl_factory=_fake_ydl(None))
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_extrator.py -v
```

Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.extrator'`

- [ ] **Step 3: Implementar `backend/vtower/extrator.py`**

```python
"""URL -> ArvoreCapturada, usando o yt-dlp so para descobrir, nunca para baixar.

Na Fase 4 a extensao da Hotmart vira uma segunda fonte da mesma estrutura.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager, contextmanager
from urllib.parse import urlparse

from vtower.captura import ArvoreCapturada, AulaCapturada, ModuloCapturado
from vtower.downloader import FalhaDownload, classificar_erro
from vtower.states import FailureKind

_PLATAFORMAS = {
    "youtube.com": "youtube",
    "www.youtube.com": "youtube",
    "m.youtube.com": "youtube",
    "youtu.be": "youtube",
    "hotmart.com": "hotmart",
    "www.hotmart.com": "hotmart",
}


def plataforma_de(url: str) -> str:
    return _PLATAFORMAS.get(urlparse(url).netloc.lower(), "generico")


@contextmanager
def _ydl_real(opts: dict):
    import yt_dlp

    with yt_dlp.YoutubeDL(opts) as ydl:
        yield ydl


def extrair_arvore(
    url: str,
    *,
    modulo: str = "Geral",
    ydl_factory: Callable[[dict], AbstractContextManager] | None = None,
) -> ArvoreCapturada:
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True}
    factory = ydl_factory if ydl_factory is not None else _ydl_real

    try:
        with factory(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:  # noqa: BLE001
        raise FalhaDownload(classificar_erro(exc), str(exc)) from exc

    if not info:
        raise FalhaDownload(FailureKind.UNKNOWN, f"o yt-dlp nao devolveu informacao para {url}")

    plataforma = plataforma_de(url)
    origem = info.get("webpage_url") or url

    if info.get("_type") == "playlist":
        aulas = []
        for entrada in info.get("entries") or []:
            if not entrada:
                continue
            aulas.append(
                AulaCapturada(
                    ordem=len(aulas) + 1,
                    titulo=entrada.get("title") or "Sem titulo",
                    url=entrada.get("url") or entrada.get("webpage_url") or entrada.get("id") or "",
                    duracao_s=entrada.get("duration"),
                )
            )
        nome = info.get("title") or "Sem titulo"
    else:
        titulo = info.get("title") or "Sem titulo"
        aulas = [AulaCapturada(ordem=1, titulo=titulo, url=origem, duracao_s=info.get("duration"))]
        nome = titulo

    return ArvoreCapturada(
        plataforma=plataforma,
        projeto_nome=nome,
        origem_url=origem,
        modulos=(ModuloCapturado(ordem=1, nome=modulo, aulas=tuple(aulas)),),
    )
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_extrator.py -v
```

Esperado: `12 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/extrator.py backend/tests/test_extrator.py
git commit -m "feat: extrator de URL para arvore capturada" \
  -m "Video unico e playlist produzem a mesma estrutura que a extensao vai produzir na Fase 4" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 8: Pipeline — costura ORM, organizer e downloader

**Files:**
- Create: `backend/vtower/pipeline.py`
- Test: `backend/tests/test_pipeline.py`

**Interfaces:**
- Consumes: `vtower.models.Item`, `vtower.organizer.*`, `vtower.downloader.{baixar, FalhaDownload, Progresso, ResultadoDownload}`, `vtower.states.*`, `vtower.config.Settings`
- Produces:
  - `caminho_do_item(item: Item, settings: Settings, ext: str = ".mp4") -> Path`
  - `baixar_item(sessao: Session, item: Item, settings: Settings, *, on_progress=None, downloader=baixar) -> Item`
  - `recuperar_orfaos(sessao: Session) -> int`
  - `revalidar_arquivos(sessao: Session) -> int`

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_pipeline.py`:

```python
from pathlib import Path

import pytest

from vtower.config import Settings
from vtower.downloader import FalhaDownload, ResultadoDownload
from vtower.models import Item, Module, Project
from vtower.pipeline import (
    baixar_item,
    caminho_do_item,
    recuperar_orfaos,
    revalidar_arquivos,
)
from vtower.states import Estado, FailureKind


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings.from_env({"VTOWER_RAIZ": str(tmp_path)})


@pytest.fixture
def item(sessao) -> Item:
    p = Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart")
    m = Module(project=p, ordem=1, nome="Primeiros Passos")
    i = Item(module=m, ordem=2, titulo="Quais Exchanges utilizar?", source_url="https://x/1")
    sessao.add(i)
    sessao.flush()
    return i


def test_caminho_do_item_segue_a_hierarquia(sessao, item, settings):
    caminho = caminho_do_item(item, settings)
    esperado = (
        settings.raiz_local
        / "Cripto"
        / "Criptocampos"
        / "01 - Primeiros Passos"
        / "02 - Quais Exchanges utilizar-.mp4"
    )
    assert caminho == esperado


def test_caminho_do_item_expande_prefixo_com_muitas_aulas(sessao, item, settings):
    modulo = item.module
    for n in range(3, 120):
        sessao.add(Item(module=modulo, ordem=n, titulo=f"Aula {n}", source_url=f"https://x/{n}"))
    sessao.flush()
    assert caminho_do_item(item, settings).name.startswith("002 - ")


def _downloader_ok(conteudo=b"video"):
    def fake(url, destino, formato, **kwargs):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        return ResultadoDownload(caminho=destino, bytes=len(conteudo))

    return fake


def test_baixar_item_grava_arquivo_e_atualiza_estado(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())

    assert item.estado == Estado.DOWNLOADED
    assert item.local_path is not None
    assert Path(item.local_path).exists()
    assert item.bytes_local == 5
    assert item.failure_kind is None


def test_baixar_item_repassa_o_formato_configurado(sessao, item, tmp_path):
    settings = Settings.from_env({"VTOWER_RAIZ": str(tmp_path), "VTOWER_FORMATO": "worst"})
    capturado = {}

    def fake(url, destino, formato, **kwargs):
        capturado["formato"] = formato
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"x")
        return ResultadoDownload(destino, 1)

    baixar_item(sessao, item, settings, downloader=fake)
    assert capturado["formato"] == "worst"


def test_baixar_item_registra_falha_classificada(sessao, item, settings):
    def fake(url, destino, formato, **kwargs):
        raise FalhaDownload(FailureKind.DRM, "This video is DRM protected")

    with pytest.raises(FalhaDownload):
        baixar_item(sessao, item, settings, downloader=fake)

    assert item.estado == Estado.FAILED
    assert item.failure_kind is FailureKind.DRM
    assert "DRM" in item.failure_msg
    assert item.tentativas == 1


def test_baixar_item_limpa_falha_anterior_ao_ter_sucesso(sessao, item, settings):
    item.estado = Estado.FAILED
    item.failure_kind = FailureKind.NETWORK
    item.failure_msg = "timeout"
    sessao.flush()

    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    assert item.estado == Estado.DOWNLOADED
    assert item.failure_kind is None
    assert item.failure_msg is None


def test_baixar_item_rejeita_estado_invalido(sessao, item, settings):
    from vtower.states import TransicaoInvalida

    item.estado = Estado.ARCHIVED_REMOTO
    sessao.flush()
    with pytest.raises(TransicaoInvalida):
        baixar_item(sessao, item, settings, downloader=_downloader_ok())


def test_baixar_item_resolve_colisao_de_nome(sessao, item, settings):
    irmao = Item(module=item.module, ordem=2, titulo=item.titulo, source_url="https://x/2")
    sessao.add(irmao)
    sessao.flush()

    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    baixar_item(sessao, irmao, settings, downloader=_downloader_ok())

    assert item.local_path != irmao.local_path
    assert Path(irmao.local_path).name.endswith(" (2).mp4")


def test_recuperar_orfaos_devolve_itens_presos(sessao, item):
    item.estado = Estado.DOWNLOADING
    outro = Item(module=item.module, ordem=3, titulo="B", source_url="https://x/3")
    outro.estado = Estado.UPLOADING
    intacto = Item(module=item.module, ordem=4, titulo="C", source_url="https://x/4")
    intacto.estado = Estado.ARCHIVED
    sessao.add_all([outro, intacto])
    sessao.flush()

    assert recuperar_orfaos(sessao) == 2
    assert item.estado == Estado.PENDING
    assert outro.estado == Estado.DOWNLOADED
    assert intacto.estado == Estado.ARCHIVED


def test_revalidar_rebaixa_item_cujo_arquivo_sumiu(sessao, item, settings, tmp_path):
    """Arquivo apagado a mao fora do app nao pode deixar o catalogo mentindo."""
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    Path(item.local_path).unlink()

    assert revalidar_arquivos(sessao) == 1
    assert item.estado == Estado.PENDING
    assert item.local_path is None


def test_revalidar_nao_mexe_em_item_com_arquivo_presente(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    assert revalidar_arquivos(sessao) == 0
    assert item.estado == Estado.DOWNLOADED


def test_revalidar_ignora_item_que_so_existe_na_nuvem(sessao, item):
    """archived_remoto nao tem copia local por definicao: nao e inconsistencia."""
    item.estado = Estado.ARCHIVED_REMOTO
    item.local_path = None
    sessao.flush()
    assert revalidar_arquivos(sessao) == 0
    assert item.estado == Estado.ARCHIVED_REMOTO
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_pipeline.py -v
```

Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.pipeline'`

- [ ] **Step 3: Implementar `backend/vtower/pipeline.py`**

```python
"""O unico modulo que conhece ORM, organizer e downloader ao mesmo tempo.

Manter essa costura num lugar so e o que permite `organizer` e `states`
serem logica pura e testaveis sem banco nem disco.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from vtower.config import Settings
from vtower.downloader import FalhaDownload, Progresso, baixar
from vtower.models import Item
from vtower.organizer import (
    ajustar_limite,
    montar_caminho,
    nome_arquivo,
    nome_modulo,
    resolver_colisao,
)
from vtower.states import Estado, estado_orfao_para_pendente, validar_transicao


def caminho_do_item(item: Item, settings: Settings, ext: str = ".mp4") -> Path:
    modulo = item.module
    projeto = modulo.project

    caminho = montar_caminho(
        settings.raiz_local,
        projeto.categoria,
        projeto.nome,
        nome_modulo(modulo.ordem, modulo.nome, total=len(projeto.modules)),
        nome_arquivo(item.ordem, item.titulo, total=len(modulo.items), ext=ext),
    )
    return ajustar_limite(caminho)


def baixar_item(
    sessao: Session,
    item: Item,
    settings: Settings,
    *,
    on_progress: Callable[[Progresso], None] | None = None,
    downloader: Callable[..., object] = baixar,
) -> Item:
    """Move o item por downloading -> downloaded, ou o marca failed com motivo."""
    validar_transicao(item.estado, Estado.DOWNLOADING)
    item.estado = Estado.DOWNLOADING
    sessao.flush()

    destino = resolver_colisao(caminho_do_item(item, settings))

    try:
        resultado = downloader(
            item.source_url,
            destino,
            settings.formato_preferido,
            on_progress=on_progress,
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


def recuperar_orfaos(sessao: Session) -> int:
    """Na inicializacao, itens sem worker cuidando deles voltam ao estado seguro."""
    presos = sessao.scalars(
        select(Item).where(Item.estado.in_([Estado.DOWNLOADING, Estado.UPLOADING]))
    ).all()
    for item in presos:
        item.estado = estado_orfao_para_pendente(item.estado)
    sessao.flush()
    return len(presos)


#: Estados que afirmam existir uma copia local.
#: `archived_remoto` nao entra: por definicao ele ja teve o arquivo apagado.
#: `uploading` nao entra: `recuperar_orfaos` roda antes e ja o rebaixou para
#: `downloaded`, e uploading -> pending nao e transicao valida.
_COM_COPIA_LOCAL = (Estado.DOWNLOADED, Estado.ARCHIVED)


def revalidar_arquivos(sessao: Session) -> int:
    """Rebaixa para pendente todo item cujo arquivo local sumiu do disco.

    O usuario pode apagar arquivos a mao, e o catalogo nao pode continuar
    afirmando que eles existem.
    """
    suspeitos = sessao.scalars(select(Item).where(Item.estado.in_(_COM_COPIA_LOCAL))).all()
    corrigidos = 0
    for item in suspeitos:
        if item.local_path and Path(item.local_path).exists():
            continue
        item.estado = Estado.PENDING
        item.local_path = None
        item.bytes_local = None
        corrigidos += 1
    sessao.flush()
    return corrigidos
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_pipeline.py -v
```

Esperado: `10 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/pipeline.py backend/tests/test_pipeline.py
git commit -m "feat: pipeline de download de um item" \
  -m "Unica costura entre ORM, organizer e downloader; recuperacao de orfaos na inicializacao" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 9: CLI

**Files:**
- Create: `backend/vtower/cli.py`
- Test: `backend/tests/test_cli.py`

**Interfaces:**
- Consumes: todos os módulos anteriores
- Produces:
  - `app: typer.Typer` (entry point `vtower`)
  - Comandos: `add`, `listar`, `baixar`, `checar`

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_cli.py`:

```python
from contextlib import contextmanager

import pytest
from typer.testing import CliRunner

from vtower.cli import app
from vtower.downloader import ResultadoDownload

runner = CliRunner()


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("VTOWER_RAIZ", str(tmp_path))
    return tmp_path


def _fake_info(titulo="Aula unica"):
    return {"_type": "video", "title": titulo, "duration": 60, "webpage_url": "https://x/1"}


@pytest.fixture
def ytdlp_falso(monkeypatch):
    """Substitui o yt-dlp tanto no extrator quanto no downloader."""

    @contextmanager
    def extrator_factory(opts):
        class Fake:
            def extract_info(self, url, download=False):
                return _fake_info()

        yield Fake()

    def baixar_falso(url, destino, formato, **kwargs):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"conteudo")
        return ResultadoDownload(destino, 8)

    monkeypatch.setattr("vtower.extrator._ydl_real", extrator_factory)
    monkeypatch.setattr("vtower.cli.baixar_url", baixar_falso)


def test_checar_reporta_binarios(env):
    r = runner.invoke(app, ["checar"])
    assert r.exit_code == 0
    assert "ffmpeg" in r.stdout
    assert "rclone" in r.stdout


def test_add_cria_projeto(env, ytdlp_falso):
    r = runner.invoke(app, ["add", "https://x/1", "--categoria", "Cripto"])
    assert r.exit_code == 0, r.stdout
    assert "Aula unica" in r.stdout
    assert "1 aula" in r.stdout


def test_listar_mostra_o_projeto(env, ytdlp_falso):
    runner.invoke(app, ["add", "https://x/1", "--categoria", "Cripto"])
    r = runner.invoke(app, ["listar"])
    assert r.exit_code == 0
    assert "Cripto" in r.stdout
    assert "Aula unica" in r.stdout
    assert "pending" in r.stdout


def test_baixar_grava_no_caminho_certo(env, ytdlp_falso):
    runner.invoke(app, ["add", "https://x/1", "--categoria", "Cripto"])
    r = runner.invoke(app, ["baixar", "1"])
    assert r.exit_code == 0, r.stdout

    esperado = env / "Cripto" / "Aula unica" / "01 - Geral" / "01 - Aula unica.mp4"
    assert esperado.exists()
    assert esperado.read_bytes() == b"conteudo"


def test_baixar_e_idempotente(env, ytdlp_falso):
    runner.invoke(app, ["add", "https://x/1", "--categoria", "Cripto"])
    runner.invoke(app, ["baixar", "1"])
    r = runner.invoke(app, ["baixar", "1"])
    assert r.exit_code == 0
    assert "nada a fazer" in r.stdout.lower()


def test_add_permite_nome_de_projeto_e_modulo(env, ytdlp_falso):
    r = runner.invoke(
        app,
        ["add", "https://x/1", "--categoria", "Cripto", "--projeto", "Meu Curso", "--modulo", "Intro"],
    )
    assert r.exit_code == 0
    runner.invoke(app, ["baixar", "1"])
    assert (env / "Cripto" / "Meu Curso" / "01 - Intro" / "01 - Aula unica.mp4").exists()


def test_baixar_projeto_inexistente_falha_com_mensagem(env):
    r = runner.invoke(app, ["baixar", "99"])
    assert r.exit_code == 1
    assert "nao encontrado" in r.stdout.lower()
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_cli.py -v
```

Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.cli'`

- [ ] **Step 3: Implementar `backend/vtower/cli.py`**

```python
"""Interface de linha de comando do vTower."""

from __future__ import annotations

import dataclasses

import typer
from sqlalchemy import select

from vtower.catalog import ingerir_detalhado
from vtower.config import Settings, checar_dependencias
from vtower.db import inicializar
from vtower.downloader import FalhaDownload, Progresso
from vtower.downloader import baixar as baixar_url
from vtower.extrator import extrair_arvore
from vtower.models import Project
from vtower.pipeline import baixar_item, recuperar_orfaos, revalidar_arquivos
from vtower.states import Estado

app = typer.Typer(help="vTower — arquivo pessoal de cursos em video", no_args_is_help=True)


def _abrir():
    settings = Settings.from_env()
    settings.garantir_diretorios()
    return settings, inicializar(settings.db_path)


@app.command()
def checar() -> None:
    """Confere se ffmpeg e rclone estao no PATH."""
    for nome, caminho in checar_dependencias().items():
        marca = "ok" if caminho else "AUSENTE"
        typer.echo(f"{nome:10} {marca}  {caminho or ''}")


@app.command()
def add(
    url: str,
    categoria: str = typer.Option("Sem categoria", help="Area do conhecimento"),
    projeto: str | None = typer.Option(None, help="Nome do projeto (default: titulo da origem)"),
    modulo: str = typer.Option("Geral", help="Nome do modulo"),
) -> None:
    """Captura uma URL e registra as aulas no catalogo, sem baixar nada."""
    settings, Sessao = _abrir()

    try:
        arvore = extrair_arvore(url, modulo=modulo)
    except FalhaDownload as falha:
        typer.echo(f"falhou ao ler a origem ({falha.kind}): {falha.mensagem}")
        raise typer.Exit(1) from falha

    if projeto is not None:
        arvore = dataclasses.replace(arvore, projeto_nome=projeto)

    with Sessao() as sessao:
        r = ingerir_detalhado(sessao, arvore, categoria=categoria)
        total = sum(len(m.items) for m in r.projeto.modules)
        sessao.commit()
        typer.echo(
            f"[{r.projeto.id}] {r.projeto.nome} ({r.projeto.categoria}) — "
            f"{total} aula(s); {r.criados} nova(s), {r.atualizados} atualizada(s), "
            f"{r.removidos} sumida(s) da origem"
        )


@app.command()
def listar() -> None:
    """Mostra o catalogo com o estado de cada aula."""
    _, Sessao = _abrir()
    with Sessao() as sessao:
        projetos = sessao.scalars(select(Project).order_by(Project.categoria, Project.nome)).all()
        if not projetos:
            typer.echo("catalogo vazio")
            return
        for p in projetos:
            typer.echo(f"[{p.id}] {p.categoria} / {p.nome}")
            for m in p.modules:
                typer.echo(f"    {m.ordem:02d} {m.nome}")
                for i in m.items:
                    marca = " (removida da origem)" if i.removida_na_origem else ""
                    typer.echo(f"        {i.ordem:02d} {i.titulo} — {i.estado}{marca}")


@app.command()
def baixar(projeto_id: int = typer.Argument(..., metavar="PROJETO_ID")) -> None:
    """Baixa todas as aulas pendentes de um projeto."""
    settings, Sessao = _abrir()

    with Sessao() as sessao:
        recuperar_orfaos(sessao)
        revalidar_arquivos(sessao)
        projeto = sessao.get(Project, projeto_id)
        if projeto is None:
            typer.echo(f"projeto {projeto_id} nao encontrado")
            raise typer.Exit(1)

        pendentes = [
            i
            for m in projeto.modules
            for i in m.items
            if i.estado in (Estado.PENDING, Estado.FAILED) and not i.removida_na_origem
        ]
        if not pendentes:
            typer.echo("nada a fazer: todas as aulas ja foram baixadas")
            sessao.commit()
            return

        falhas = 0
        for item in pendentes:
            if item.estado is Estado.FAILED:
                item.estado = Estado.PENDING
                sessao.flush()

            typer.echo(f"  {item.titulo}")

            def progresso(p: Progresso, titulo=item.titulo) -> None:
                if p.total:
                    typer.echo(f"\r    {p.fracao:6.1%}", nl=False)

            try:
                baixar_item(sessao, item, settings, on_progress=progresso, downloader=baixar_url)
                typer.echo(f"\r    ok  {item.local_path}")
            except FalhaDownload as falha:
                falhas += 1
                typer.echo(f"\r    falhou ({falha.kind}): {falha.mensagem}")

        sessao.commit()
        typer.echo(f"{len(pendentes) - falhas}/{len(pendentes)} baixadas")
        if falhas:
            raise typer.Exit(1)
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_cli.py -v
```

Esperado: `7 passed`

- [ ] **Step 5: Verificar manualmente com uma URL real**

```bash
.venv/Scripts/vtower.exe checar
VTOWER_RAIZ=/tmp/vtower-teste .venv/Scripts/vtower.exe add "https://www.youtube.com/watch?v=aqz-KE-bpKQ" --categoria Teste
VTOWER_RAIZ=/tmp/vtower-teste .venv/Scripts/vtower.exe listar
VTOWER_RAIZ=/tmp/vtower-teste .venv/Scripts/vtower.exe baixar 1
```

Esperado: o arquivo aparece em `/tmp/vtower-teste/Teste/<titulo>/01 - Geral/01 - <titulo>.mp4`. Se demorar, use `VTOWER_FORMATO="worst[height<=144]"`.

- [ ] **Step 6: Commit**

```bash
git add backend/vtower/cli.py backend/tests/test_cli.py
git commit -m "feat: CLI com add, listar, baixar e checar" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 10: API mínima com token Bearer

**Files:**
- Create: `backend/vtower/api/__init__.py`
- Create: `backend/vtower/api/app.py`
- Test: `backend/tests/test_api.py`

**Interfaces:**
- Consumes: `vtower.config.{Settings, checar_dependencias}`, `vtower.models.Project`
- Produces:
  - `criar_app(settings: Settings, sessionmaker_) -> FastAPI`
  - Rotas: `GET /api/health` (sem auth), `GET /api/projects` (com auth)

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_api.py`:

```python
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.api.app import criar_app
from vtower.config import Settings
from vtower.models import Base, Project

TOKEN = "token-de-teste"


@pytest.fixture
def cliente(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        s.add(Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart"))
        s.commit()

    settings = Settings.from_env({"VTOWER_RAIZ": str(tmp_path), "VTOWER_TOKEN": TOKEN})
    return TestClient(criar_app(settings, Sessao))


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


def test_health_nao_exige_token(cliente):
    r = cliente.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert "ffmpeg" in r.json()["dependencias"]


def test_projects_sem_token_e_401(cliente):
    assert cliente.get("/api/projects").status_code == 401


def test_projects_com_token_errado_e_401(cliente):
    r = cliente.get("/api/projects", headers={"Authorization": "Bearer errado"})
    assert r.status_code == 401


def test_projects_com_esquema_errado_e_401(cliente):
    r = cliente.get("/api/projects", headers={"Authorization": TOKEN})
    assert r.status_code == 401


def test_projects_com_token_certo_responde(cliente):
    r = cliente.get("/api/projects", headers=auth())
    assert r.status_code == 200
    assert r.json()[0]["nome"] == "Criptocampos"
    assert r.json()[0]["categoria"] == "Cripto"


def test_origem_de_site_qualquer_e_rejeitada_no_preflight(cliente):
    r = cliente.options(
        "/api/projects",
        headers={
            "Origin": "https://site-malicioso.com",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_api.py -v
```

Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.api'`

- [ ] **Step 3: Criar o pacote e implementar `backend/vtower/api/app.py`**

```bash
mkdir -p backend/vtower/api && touch backend/vtower/api/__init__.py
```

```python
"""API local do vTower.

Seguranca: um servidor em localhost e alcancavel por qualquer aba do
navegador. CORS sozinho nao impede escrita — um site pode disparar um POST
"simples" e o CORS apenas bloqueia a leitura da resposta. Por isso o token
Bearer e obrigatorio: alem de ser segredo, o header `Authorization` nao e
safelisted, o que forca preflight e faz a politica de origem valer de fato.
"""

from __future__ import annotations

import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from vtower.config import Settings, checar_dependencias
from vtower.models import Project

ORIGENS_PERMITIDAS_PREFIXO = "chrome-extension://"


def criar_app(settings: Settings, sessionmaker_) -> FastAPI:
    app = FastAPI(title="vTower", docs_url=None, redoc_url=None)

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^chrome-extension://[a-p]+$",
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    def exigir_token(authorization: str | None = Header(default=None)) -> None:
        esperado = f"Bearer {settings.api_token}"
        if not settings.api_token or authorization is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token ausente")
        if not secrets.compare_digest(authorization, esperado):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token invalido")

    @app.get("/api/health")
    def health() -> dict:
        deps = checar_dependencias()
        return {
            "ok": True,
            "dependencias": {nome: caminho is not None for nome, caminho in deps.items()},
            "raiz_local": str(settings.raiz_local),
        }

    @app.get("/api/projects", dependencies=[Depends(exigir_token)])
    def projects() -> list[dict]:
        with sessionmaker_() as sessao:
            projetos = sessao.scalars(
                select(Project).order_by(Project.categoria, Project.nome)
            ).all()
            return [
                {
                    "id": p.id,
                    "nome": p.nome,
                    "categoria": p.categoria,
                    "plataforma": p.plataforma,
                    "precisa_reautenticar": p.precisa_reautenticar,
                }
                for p in projetos
            ]

    return app
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

```bash
.venv/Scripts/python.exe -m pytest backend/tests/test_api.py -v
```

Esperado: `6 passed`

- [ ] **Step 5: Rodar a suíte inteira**

```bash
.venv/Scripts/python.exe -m pytest -v
```

Esperado: todos os testes passam, com `1 deselected` — o marcado `rede`, que só roda com `-m rede`. Nenhum `failed`, nenhum `error`.

- [ ] **Step 6: Commit**

```bash
git add backend/vtower/api/ backend/tests/test_api.py
git commit -m "feat: API local com token Bearer obrigatorio" \
  -m "CORS restrito a chrome-extension; token forca preflight e e comparado em tempo constante" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Estado ao final da Fase 1

- `vtower add <url>` registra vídeo ou playlist do YouTube no catálogo.
- `vtower baixar <id>` grava os arquivos em `Categoria/Projeto/Módulo/Aula.mp4`.
- `vtower listar` mostra o acervo e o estado de cada aula.
- `vtower checar` reporta `ffmpeg` e `rclone`.
- A API responde `/api/health` e `/api/projects`, com token obrigatório.
- A ingestão idempotente que a extensão vai usar na Fase 4 já existe e está testada.

**Não** existe ainda: upload, fila com workers, SSE, dashboard, extensão. São as Fases 2 a 4.

## Fora do escopo desta fase

`rclone` não é necessário para nada aqui além do comando `checar`, que apenas reporta a ausência. Instalar o `rclone` é pré-requisito da **Fase 2**, não desta.
