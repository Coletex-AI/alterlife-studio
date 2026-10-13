# vTower Fase 3a — Motor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Uma fila de verdade — enfileirar um projeto pela API, ver o progresso ao vivo por SSE, pausar, cancelar e retentar, sem tocar na CLI.

**Architecture:** Workers em **threads**, não em corrotinas. O `yt-dlp` e o `rclone` são bloqueantes, e uma sessão do SQLAlchemy não atravessa threads — então cada worker abre a sua. Um `Broker` thread-safe recebe eventos dos workers e os entrega a cada inscrito SSE. As configurações saem das variáveis de ambiente e passam a viver no SQLite, o que torna a tela de Ajustes possível na Fase 3b.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy 2.x, `threading`/`queue` da biblioteca padrão, pytest.

**Spec:** `docs/superpowers/specs/2026-09-21-vtower-design.md`
**Fases anteriores:** 1 (núcleo) e 2 (nuvem), ambas mergeadas em `master`.

## Global Constraints

- Tudo das fases anteriores continua valendo: português no texto visível, `organizer` e `states` sem dependências externas, nenhum teste padrão dependendo de rede ou do binário do rclone.
- **Concorrência default 2**, configurável. Dois downloads simultâneos parecem um humano impaciente; dez parecem um scraper.
- **Retry só para `FailureKind.NETWORK`**, máximo 3 tentativas, backoff `5s · 2^n`. DRM, auth e disco são definitivos — isso já está em `states.deve_retentar` e não se duplica aqui.
- **Disco cheio pausa a fila inteira**, não falha item a item. Continuar só produziria uma sequência de arquivos pela metade.
- **`Estado.ARCHIVED` segue sendo o único elegível para limpeza.** Nenhuma rota nova pode contornar isso.
- Nenhuma rota de escrita aceita requisição sem `Authorization: Bearer`, inclusive as que parecem inofensivas.
- Nenhum `git remote`, nenhum `git push`.

## Precedência de configuração

Ordem, da mais forte para a mais fraca: **banco → variável de ambiente → default**.

O banco vence porque a tela de Ajustes precisa ser a fonte da verdade; se uma variável de ambiente esquecida no perfil sobrescrevesse a UI, o usuário mudaria um valor na tela e nada aconteceria. A variável de ambiente continua servindo para o primeiro arranque e para os testes.

## Fora do escopo desta fase

- Qualquer HTML, CSS ou JavaScript. É a Fase 3b.
- Progresso de upload. O `rclone` só reporta progresso por parsing de log JSON no stderr; fica para quando a interface existir e justificar o custo.
- Fila persistida entre reinícios. Jobs vivem em memória; itens é que têm estado no banco, e `recuperar_orfaos` já devolve os presos ao reiniciar.

---

### Task 1: Configurações persistidas no SQLite

**Files:**
- Create: `backend/vtower/settings_store.py`
- Test: `backend/tests/test_settings_store.py`

**Interfaces:**
- Consumes: `vtower.config.{Settings, FORMATO_PADRAO, gerar_token}`, `vtower.models.Setting`
- Produces:
  - `CHAVES: tuple[str, ...]` — `("raiz_local", "rclone_remote", "rclone_prefixo", "concorrencia", "formato_preferido", "api_token")`
  - `carregar_settings(sessao: Session) -> Settings`
  - `salvar_settings(sessao: Session, **campos) -> Settings`
  - `garantir_token(sessao: Session) -> str`
  - `class CampoDesconhecido(Exception)`
  - `class ValorInvalido(Exception)`

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_settings_store.py`:

```python
from pathlib import Path

import pytest

from vtower.config import FORMATO_PADRAO
from vtower.models import Setting
from vtower.settings_store import (
    CampoDesconhecido,
    ValorInvalido,
    carregar_settings,
    garantir_token,
    salvar_settings,
)


def test_sem_nada_no_banco_usa_o_ambiente(sessao, monkeypatch, tmp_path):
    monkeypatch.setenv("VTOWER_RAIZ", str(tmp_path))
    s = carregar_settings(sessao)
    assert s.raiz_local == tmp_path
    assert s.concorrencia == 2
    assert s.formato_preferido == FORMATO_PADRAO


def test_banco_vence_o_ambiente(sessao, monkeypatch, tmp_path):
    """A tela de Ajustes precisa ser a fonte da verdade."""
    monkeypatch.setenv("VTOWER_RCLONE_REMOTE", "do-ambiente")
    salvar_settings(sessao, rclone_remote="do-banco")
    assert carregar_settings(sessao).rclone_remote == "do-banco"


def test_salvar_e_recarregar(sessao, tmp_path):
    salvar_settings(
        sessao,
        raiz_local=str(tmp_path / "acervo"),
        rclone_remote="gdrive",
        rclone_prefixo="cursos",
        concorrencia=4,
        formato_preferido="worst",
    )
    s = carregar_settings(sessao)
    assert s.raiz_local == tmp_path / "acervo"
    assert s.rclone_remote == "gdrive"
    assert s.rclone_prefixo == "cursos"
    assert s.concorrencia == 4
    assert s.formato_preferido == "worst"


def test_db_path_acompanha_a_raiz(sessao, tmp_path):
    salvar_settings(sessao, raiz_local=str(tmp_path / "novo"))
    assert carregar_settings(sessao).db_path == tmp_path / "novo" / ".vtower" / "vtower.db"


def test_salvar_parcial_nao_apaga_o_resto(sessao):
    salvar_settings(sessao, rclone_remote="gdrive", concorrencia=3)
    salvar_settings(sessao, concorrencia=5)
    s = carregar_settings(sessao)
    assert s.rclone_remote == "gdrive"
    assert s.concorrencia == 5


def test_salvar_duas_vezes_nao_duplica_linha(sessao):
    salvar_settings(sessao, rclone_remote="a")
    salvar_settings(sessao, rclone_remote="b")
    assert sessao.query(Setting).filter(Setting.chave == "rclone_remote").count() == 1


def test_campo_desconhecido_e_rejeitado(sessao):
    with pytest.raises(CampoDesconhecido) as exc:
        salvar_settings(sessao, cor_preferida="azul")
    assert "cor_preferida" in str(exc.value)


@pytest.mark.parametrize("valor", [0, -1, 33, "muitos"])
def test_concorrencia_invalida_e_rejeitada(sessao, valor):
    """Concorrencia alta demais deixa de parecer uso humano."""
    with pytest.raises(ValorInvalido):
        salvar_settings(sessao, concorrencia=valor)


def test_concorrencia_nos_limites_e_aceita(sessao):
    salvar_settings(sessao, concorrencia=1)
    assert carregar_settings(sessao).concorrencia == 1
    salvar_settings(sessao, concorrencia=32)
    assert carregar_settings(sessao).concorrencia == 32


def test_concorrencia_corrompida_no_banco_cai_no_default(sessao):
    """Alguem editou o SQLite a mao; o app nao pode quebrar por isso."""
    sessao.add(Setting(chave="concorrencia", valor="nao-e-numero"))
    sessao.flush()
    assert carregar_settings(sessao).concorrencia == 2


def test_garantir_token_cria_uma_vez_e_mantem(sessao):
    primeiro = garantir_token(sessao)
    assert len(primeiro) > 20
    assert garantir_token(sessao) == primeiro
    assert carregar_settings(sessao).api_token == primeiro


def test_raiz_local_vazia_e_rejeitada(sessao):
    with pytest.raises(ValorInvalido):
        salvar_settings(sessao, raiz_local="   ")
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_settings_store.py`
Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.settings_store'`

- [ ] **Step 3: Implementar `backend/vtower/settings_store.py`**

```python
"""Configuracoes no SQLite, com o ambiente como base.

Precedencia: banco > ambiente > default. O banco vence porque a tela de
Ajustes precisa ser a fonte da verdade — uma variavel esquecida no perfil
sobrescrevendo a UI produziria o pior tipo de bug: mudar um valor na tela
e nada acontecer.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from vtower.config import Settings, gerar_token
from vtower.models import Setting

CHAVES = (
    "raiz_local",
    "rclone_remote",
    "rclone_prefixo",
    "concorrencia",
    "formato_preferido",
    "api_token",
)

CONCORRENCIA_MIN = 1
CONCORRENCIA_MAX = 32


class CampoDesconhecido(Exception):
    """Tentativa de gravar uma chave que nao existe."""


class ValorInvalido(Exception):
    """O valor nao serve para o campo."""


def _ler_cru(sessao: Session) -> dict[str, str]:
    return {s.chave: s.valor for s in sessao.scalars(select(Setting)).all()}


def carregar_settings(sessao: Session) -> Settings:
    base = Settings.from_env()
    guardado = _ler_cru(sessao)

    raiz = Path(guardado["raiz_local"]) if guardado.get("raiz_local") else base.raiz_local

    concorrencia = base.concorrencia
    if "concorrencia" in guardado:
        try:
            concorrencia = int(guardado["concorrencia"])
        except ValueError:
            # Banco editado a mao. O app nao pode quebrar por isso.
            concorrencia = base.concorrencia

    return dataclasses.replace(
        base,
        raiz_local=raiz,
        db_path=raiz / ".vtower" / "vtower.db",
        rclone_remote=guardado.get("rclone_remote", base.rclone_remote),
        rclone_prefixo=guardado.get("rclone_prefixo", base.rclone_prefixo),
        concorrencia=concorrencia,
        formato_preferido=guardado.get("formato_preferido", base.formato_preferido),
        api_token=guardado.get("api_token", base.api_token),
    )


def _validar(campo: str, valor: object) -> str:
    if campo == "concorrencia":
        try:
            n = int(valor)  # type: ignore[arg-type]
        except (TypeError, ValueError) as exc:
            raise ValorInvalido(f"concorrencia precisa ser um numero: {valor!r}") from exc
        if not CONCORRENCIA_MIN <= n <= CONCORRENCIA_MAX:
            raise ValorInvalido(
                f"concorrencia precisa ficar entre {CONCORRENCIA_MIN} e {CONCORRENCIA_MAX}: {n}"
            )
        return str(n)

    texto = str(valor)
    if campo == "raiz_local" and not texto.strip():
        raise ValorInvalido("raiz_local nao pode ficar vazia")
    return texto


def salvar_settings(sessao: Session, **campos) -> Settings:
    for campo, valor in campos.items():
        if campo not in CHAVES:
            raise CampoDesconhecido(f"campo desconhecido: {campo}")
        texto = _validar(campo, valor)

        linha = sessao.get(Setting, campo)
        if linha is None:
            sessao.add(Setting(chave=campo, valor=texto))
        else:
            linha.valor = texto

    sessao.flush()
    return carregar_settings(sessao)


def garantir_token(sessao: Session) -> str:
    """Cria o token na primeira execucao e o mantem estavel depois."""
    linha = sessao.get(Setting, "api_token")
    if linha is not None and linha.valor:
        return linha.valor

    token = gerar_token()
    salvar_settings(sessao, api_token=token)
    return token
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_settings_store.py -v`
Esperado: todos passam.

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/settings_store.py backend/tests/test_settings_store.py
git commit -m "feat: configuracoes persistidas no SQLite" \
  -m "Precedencia banco > ambiente > default: a tela de Ajustes precisa ser a fonte da verdade" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 2: Broker de eventos thread-safe

**Files:**
- Create: `backend/vtower/eventos.py`
- Test: `backend/tests/test_eventos.py`

**Interfaces:**
- Consumes: nada além da biblioteca padrão.
- Produces:
  - `class Evento` — frozen: `tipo: str`, `dados: dict`
  - `class Broker` — `publicar(evento)`, `inscrever()` (context manager → `Inscricao`), `inscritos: int`
  - `class Inscricao` — `receber(timeout: float) -> Evento | None`, `descartados: int`

Fila por inscrito, limitada. Quando enche, o evento **mais antigo** é descartado: um navegador lento não pode travar os workers, e o estado mais recente é o que importa numa tela ao vivo.

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_eventos.py`:

```python
import threading

from vtower.eventos import Broker, Evento


def test_inscrito_recebe_evento():
    b = Broker()
    with b.inscrever() as sub:
        b.publicar(Evento("job.progresso", {"id": 1}))
        e = sub.receber(timeout=1)
    assert e is not None
    assert e.tipo == "job.progresso"
    assert e.dados == {"id": 1}


def test_dois_inscritos_recebem_o_mesmo_evento():
    b = Broker()
    with b.inscrever() as a, b.inscrever() as c:
        b.publicar(Evento("x", {}))
        assert a.receber(timeout=1) is not None
        assert c.receber(timeout=1) is not None


def test_sem_inscritos_publicar_nao_levanta():
    Broker().publicar(Evento("x", {}))


def test_receber_sem_evento_devolve_none_no_timeout():
    b = Broker()
    with b.inscrever() as sub:
        assert sub.receber(timeout=0.01) is None


def test_sair_do_contexto_remove_a_inscricao():
    b = Broker()
    with b.inscrever():
        assert b.inscritos == 1
    assert b.inscritos == 0


def test_inscricao_e_removida_mesmo_com_excecao():
    b = Broker()
    try:
        with b.inscrever():
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert b.inscritos == 0


def test_fila_cheia_descarta_o_mais_antigo():
    """Navegador lento nao pode travar worker; o estado recente e o que vale."""
    b = Broker(tamanho_fila=3)
    with b.inscrever() as sub:
        for n in range(5):
            b.publicar(Evento("x", {"n": n}))

        recebidos = [sub.receber(timeout=0.01) for _ in range(3)]
        assert [e.dados["n"] for e in recebidos] == [2, 3, 4]
        assert sub.receber(timeout=0.01) is None
        assert sub.descartados == 2


def test_publicar_de_outra_thread_chega():
    b = Broker()
    with b.inscrever() as sub:
        threading.Thread(target=lambda: b.publicar(Evento("x", {"v": 7}))).start()
        e = sub.receber(timeout=2)
    assert e is not None
    assert e.dados["v"] == 7


def test_muitas_threads_publicando_nao_perdem_eventos():
    b = Broker(tamanho_fila=1000)
    with b.inscrever() as sub:
        threads = [
            threading.Thread(target=lambda i=i: b.publicar(Evento("x", {"i": i})))
            for i in range(50)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        vistos = []
        while (e := sub.receber(timeout=0.05)) is not None:
            vistos.append(e.dados["i"])

    assert sorted(vistos) == list(range(50))
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_eventos.py`
Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.eventos'`

- [ ] **Step 3: Implementar `backend/vtower/eventos.py`**

```python
"""Distribuicao de eventos dos workers para os inscritos SSE.

Cada inscrito tem a sua fila limitada. Quando enche, o evento mais antigo
cai fora: uma aba lenta nao pode travar quem esta baixando, e numa tela ao
vivo o estado recente e o que importa.
"""

from __future__ import annotations

import queue
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

TAMANHO_FILA_PADRAO = 500


@dataclass(frozen=True)
class Evento:
    tipo: str
    dados: dict = field(default_factory=dict)


class Inscricao:
    def __init__(self, tamanho_fila: int) -> None:
        self._fila: queue.Queue[Evento] = queue.Queue(maxsize=tamanho_fila)
        self.descartados = 0

    def _entregar(self, evento: Evento) -> None:
        while True:
            try:
                self._fila.put_nowait(evento)
                return
            except queue.Full:
                try:
                    self._fila.get_nowait()
                    self.descartados += 1
                except queue.Empty:  # pragma: no cover — corrida rara
                    pass

    def receber(self, timeout: float) -> Evento | None:
        try:
            return self._fila.get(timeout=timeout)
        except queue.Empty:
            return None


class Broker:
    def __init__(self, tamanho_fila: int = TAMANHO_FILA_PADRAO) -> None:
        self._tamanho_fila = tamanho_fila
        self._inscritos: list[Inscricao] = []
        self._lock = threading.Lock()

    @property
    def inscritos(self) -> int:
        with self._lock:
            return len(self._inscritos)

    def publicar(self, evento: Evento) -> None:
        with self._lock:
            alvos = list(self._inscritos)
        for inscricao in alvos:
            inscricao._entregar(evento)

    @contextmanager
    def inscrever(self) -> Iterator[Inscricao]:
        inscricao = Inscricao(self._tamanho_fila)
        with self._lock:
            self._inscritos.append(inscricao)
        try:
            yield inscricao
        finally:
            with self._lock:
                if inscricao in self._inscritos:
                    self._inscritos.remove(inscricao)
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_eventos.py -v`
Esperado: todos passam.

- [ ] **Step 5: Commit**

```bash
git add backend/vtower/eventos.py backend/tests/test_eventos.py
git commit -m "feat: broker de eventos thread-safe para SSE" \
  -m "Fila por inscrito descarta o mais antigo quando enche: aba lenta nao trava worker" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 3: Fila com workers

**Files:**
- Create: `backend/vtower/fila.py`
- Test: `backend/tests/test_fila.py`

**Interfaces:**
- Consumes: `vtower.pipeline.{baixar_item, subir_item}`, `vtower.settings_store.carregar_settings`, `vtower.eventos.{Broker, Evento}`, `vtower.models.{Item, Job, Project}`, `vtower.states.*`, `vtower.downloader.FalhaDownload`, `vtower.uploader.FalhaUpload`
- Produces:
  - `class EstadoFila(StrEnum)` — `PARADA`, `RODANDO`, `PAUSADA`
  - `class Fila` com:
    - `__init__(sessionmaker_, broker, *, baixar_fn=baixar_item, subir_fn=subir_item, backoff_fn=backoff_segundos)`
    - `iniciar() -> None`, `parar(timeout: float = 30) -> None`
    - `enfileirar_projeto(projeto_id: int) -> int`
    - `enfileirar_item(item_id: int, tipo: str) -> int | None`
    - `cancelar(job_id: int) -> bool`
    - `pausar(motivo: str) -> None`, `retomar() -> None`
    - `aguardar_ocioso(timeout: float) -> bool`
    - `snapshot() -> list[dict]`
    - propriedades `estado`, `motivo_pausa`

Regras implementadas aqui, todas vindas do spec:

- **Pipeline por item:** download concluído enfileira o upload daquele item imediatamente, em vez de esperar o curso inteiro. Travar na aula 40 de 60 deixa 39 já na nuvem.
- **Disco cheio pausa tudo**, porque a falha não é do item.
- **403 marca o projeto** como `precisa_reautenticar` e descarta os jobs pendentes dele — insistir só queima tentativas.
- **Retry só para rede**, delegando a decisão a `states.deve_retentar`.

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_fila.py`:

```python
import threading

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from vtower.downloader import FalhaDownload
from vtower.eventos import Broker
from vtower.fila import EstadoFila, Fila
from vtower.models import Base, Item, Module, Project
from vtower.settings_store import salvar_settings
from vtower.states import Estado, FailureKind
from vtower.uploader import FalhaUpload


@pytest.fixture
def Sessao(tmp_path):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(engine)
    with fabrica() as s:
        salvar_settings(
            s,
            raiz_local=str(tmp_path),
            rclone_remote="nuvem",
            concorrencia=2,
        )
        s.commit()
    return fabrica


def _projeto(Sessao, quantas=1) -> int:
    with Sessao() as s:
        p = Project(nome="Curso", categoria="Cripto", plataforma="hotmart")
        m = Module(project=p, ordem=1, nome="Geral")
        for n in range(1, quantas + 1):
            s.add(Item(module=m, ordem=n, titulo=f"Aula {n}", source_url=f"https://x/{n}"))
        s.commit()
        return p.id


def _baixar_ok(sessao, item, settings, **kwargs):
    item.estado = Estado.DOWNLOADED
    item.local_path = str(settings.raiz_local / f"{item.id}.mp4")
    item.bytes_local = 10
    sessao.flush()
    return item


def _subir_ok(sessao, item, settings, **kwargs):
    item.estado = Estado.ARCHIVED
    item.remote_path = f"nuvem:{item.id}.mp4"
    sessao.flush()
    return item


@pytest.fixture
def fila(Sessao):
    f = Fila(Sessao, Broker(), baixar_fn=_baixar_ok, subir_fn=_subir_ok)
    f.iniciar()
    yield f
    f.parar(timeout=5)


def _estados(Sessao) -> list[Estado]:
    with Sessao() as s:
        return [i.estado for i in s.query(Item).order_by(Item.id).all()]


def test_fila_baixa_e_sobe_cada_item(Sessao, fila):
    pid = _projeto(Sessao, quantas=3)
    assert fila.enfileirar_projeto(pid) == 3
    assert fila.aguardar_ocioso(timeout=10)
    assert _estados(Sessao) == [Estado.ARCHIVED] * 3


def test_upload_vem_logo_apos_o_download_daquele_item(Sessao):
    """Pipeline por item: travar na aula 40 deixa as 39 anteriores na nuvem."""
    ordem: list[str] = []
    trava = threading.Lock()

    def baixar(sessao, item, settings, **kwargs):
        with trava:
            ordem.append(f"baixa-{item.ordem}")
        return _baixar_ok(sessao, item, settings)

    def subir(sessao, item, settings, **kwargs):
        with trava:
            ordem.append(f"sobe-{item.ordem}")
        return _subir_ok(sessao, item, settings)

    f = Fila(Sessao, Broker(), baixar_fn=baixar, subir_fn=subir)
    # Um worker so, para a ordem ser deterministica. `iniciar` le a
    # concorrencia do banco, entao isto precisa vir antes.
    with Sessao() as s:
        salvar_settings(s, concorrencia=1)
        s.commit()

    f.iniciar()
    try:
        f.enfileirar_projeto(_projeto(Sessao, quantas=2))
        assert f.aguardar_ocioso(timeout=10)
    finally:
        f.parar(timeout=5)

    # Com um worker so, o upload de cada item precede o download do proximo.
    assert ordem.index("sobe-1") < ordem.index("baixa-2")


def test_enfileirar_projeto_inexistente_devolve_zero(fila):
    assert fila.enfileirar_projeto(999) == 0


def test_item_removido_na_origem_nao_entra(Sessao, fila):
    pid = _projeto(Sessao, quantas=2)
    with Sessao() as s:
        s.query(Item).filter(Item.ordem == 2).update({"removida_na_origem": True})
        s.commit()
    assert fila.enfileirar_projeto(pid) == 1


def test_enfileirar_duas_vezes_nao_duplica(Sessao, fila):
    pid = _projeto(Sessao, quantas=2)
    fila.enfileirar_projeto(pid)
    assert fila.enfileirar_projeto(pid) == 0


def test_drm_falha_sem_retry(Sessao):
    tentativas = {"n": 0}

    def baixar(sessao, item, settings, **kwargs):
        tentativas["n"] += 1
        item.estado = Estado.FAILED
        item.failure_kind = FailureKind.DRM
        item.failure_msg = "DRM protected"
        sessao.flush()
        raise FalhaDownload(FailureKind.DRM, "DRM protected")

    f = Fila(Sessao, Broker(), baixar_fn=baixar, subir_fn=_subir_ok)
    f.iniciar()
    try:
        f.enfileirar_projeto(_projeto(Sessao, quantas=1))
        assert f.aguardar_ocioso(timeout=10)
    finally:
        f.parar(timeout=5)

    assert tentativas["n"] == 1
    assert _estados(Sessao) == [Estado.FAILED]


def test_falha_de_rede_retenta(Sessao):
    tentativas = {"n": 0}

    def baixar(sessao, item, settings, **kwargs):
        tentativas["n"] += 1
        if tentativas["n"] < 3:
            item.estado = Estado.FAILED
            item.failure_kind = FailureKind.NETWORK
            item.tentativas = tentativas["n"]
            sessao.flush()
            raise FalhaDownload(FailureKind.NETWORK, "timed out")
        return _baixar_ok(sessao, item, settings)

    f = Fila(Sessao, Broker(), baixar_fn=baixar, subir_fn=_subir_ok, backoff_fn=lambda n: 0)
    f.iniciar()
    try:
        f.enfileirar_projeto(_projeto(Sessao, quantas=1))
        assert f.aguardar_ocioso(timeout=10)
    finally:
        f.parar(timeout=5)

    assert tentativas["n"] == 3
    assert _estados(Sessao) == [Estado.ARCHIVED]


def test_disco_cheio_pausa_a_fila_inteira(Sessao):
    """A falha nao e do item: continuar so produziria arquivos pela metade."""

    def baixar(sessao, item, settings, **kwargs):
        item.estado = Estado.FAILED
        item.failure_kind = FailureKind.DISK
        sessao.flush()
        raise FalhaDownload(FailureKind.DISK, "no space left on device")

    f = Fila(Sessao, Broker(), baixar_fn=baixar, subir_fn=_subir_ok)
    f.iniciar()
    try:
        f.enfileirar_projeto(_projeto(Sessao, quantas=5))
        assert f.aguardar_ocioso(timeout=10)
        assert f.estado is EstadoFila.PAUSADA
        assert "disco" in f.motivo_pausa.lower()
    finally:
        f.parar(timeout=5)

    # Os demais nao foram processados.
    assert _estados(Sessao).count(Estado.PENDING) >= 3


def test_403_marca_projeto_para_reautenticar(Sessao):
    def baixar(sessao, item, settings, **kwargs):
        item.estado = Estado.FAILED
        item.failure_kind = FailureKind.AUTH
        sessao.flush()
        raise FalhaDownload(FailureKind.AUTH, "HTTP Error 403")

    f = Fila(Sessao, Broker(), baixar_fn=baixar, subir_fn=_subir_ok)
    f.iniciar()
    try:
        pid = _projeto(Sessao, quantas=3)
        f.enfileirar_projeto(pid)
        assert f.aguardar_ocioso(timeout=10)
    finally:
        f.parar(timeout=5)

    with Sessao() as s:
        assert s.get(Project, pid).precisa_reautenticar is True
    # A fila nao fica pausada: e problema daquele projeto, nao de todos.
    assert f.estado is not EstadoFila.PAUSADA


def test_falha_de_upload_nao_pausa_nem_perde_o_arquivo(Sessao):
    def subir(sessao, item, settings, **kwargs):
        item.estado = Estado.DOWNLOADED
        item.failure_kind = FailureKind.UNKNOWN
        sessao.flush()
        raise FalhaUpload(FailureKind.UNKNOWN, "tamanho divergente")

    f = Fila(Sessao, Broker(), baixar_fn=_baixar_ok, subir_fn=subir)
    f.iniciar()
    try:
        f.enfileirar_projeto(_projeto(Sessao, quantas=1))
        assert f.aguardar_ocioso(timeout=10)
    finally:
        f.parar(timeout=5)

    assert _estados(Sessao) == [Estado.DOWNLOADED]


def test_pausar_impede_novos_jobs_de_rodar(Sessao, fila):
    fila.pausar("teste")
    fila.enfileirar_projeto(_projeto(Sessao, quantas=2))
    assert not fila.aguardar_ocioso(timeout=1)
    assert _estados(Sessao) == [Estado.PENDING] * 2

    fila.retomar()
    assert fila.aguardar_ocioso(timeout=10)
    assert _estados(Sessao) == [Estado.ARCHIVED] * 2


def test_cancelar_job_pendente(Sessao):
    f = Fila(Sessao, Broker(), baixar_fn=_baixar_ok, subir_fn=_subir_ok)
    f.pausar("para poder cancelar antes de rodar")
    f.iniciar()
    try:
        f.enfileirar_projeto(_projeto(Sessao, quantas=2))
        jobs = f.snapshot()
        assert f.cancelar(jobs[0]["id"]) is True
        f.retomar()
        assert f.aguardar_ocioso(timeout=10)
    finally:
        f.parar(timeout=5)

    assert _estados(Sessao).count(Estado.PENDING) == 1


def test_cancelar_job_inexistente(fila):
    assert fila.cancelar(999) is False


def test_snapshot_reporta_a_fila(Sessao):
    f = Fila(Sessao, Broker(), baixar_fn=_baixar_ok, subir_fn=_subir_ok)
    f.pausar("congelado")
    f.iniciar()
    try:
        f.enfileirar_projeto(_projeto(Sessao, quantas=2))
        jobs = f.snapshot()
        assert len(jobs) == 2
        assert {j["tipo"] for j in jobs} == {"download"}
        assert all(j["titulo"].startswith("Aula") for j in jobs)
    finally:
        f.parar(timeout=5)


def test_eventos_sao_publicados(Sessao):
    broker = Broker()
    f = Fila(Sessao, broker, baixar_fn=_baixar_ok, subir_fn=_subir_ok)
    f.iniciar()
    try:
        with broker.inscrever() as sub:
            f.enfileirar_projeto(_projeto(Sessao, quantas=1))
            assert f.aguardar_ocioso(timeout=10)

            tipos = []
            while (e := sub.receber(timeout=0.1)) is not None:
                tipos.append(e.tipo)
    finally:
        f.parar(timeout=5)

    assert "item.estado" in tipos
    assert "fila.estado" in tipos


def test_parar_e_idempotente(Sessao):
    f = Fila(Sessao, Broker(), baixar_fn=_baixar_ok, subir_fn=_subir_ok)
    f.iniciar()
    f.parar(timeout=5)
    f.parar(timeout=5)
    assert f.estado is EstadoFila.PARADA
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_fila.py`
Esperado: FAIL com `ModuleNotFoundError: No module named 'vtower.fila'`

- [ ] **Step 3: Implementar `backend/vtower/fila.py`**

```python
"""Fila de trabalho com workers em threads.

Threads, e nao corrotinas, porque `yt-dlp` e `rclone` sao bloqueantes. Cada
worker abre a sua propria Session: sessao do SQLAlchemy nao atravessa thread.
"""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from vtower.downloader import FalhaDownload
from vtower.eventos import Broker, Evento
from vtower.models import Item, Project
from vtower.pipeline import baixar_item, subir_item
from vtower.settings_store import carregar_settings
from vtower.states import Estado, FailureKind, backoff_segundos, deve_retentar
from vtower.uploader import FalhaUpload

DOWNLOAD = "download"
UPLOAD = "upload"


class EstadoFila(StrEnum):
    PARADA = "parada"
    RODANDO = "rodando"
    PAUSADA = "pausada"


class _Tarefa:
    __slots__ = ("id", "item_id", "tipo", "titulo", "projeto_id")

    def __init__(self, ident: int, item_id: int, tipo: str, titulo: str, projeto_id: int) -> None:
        self.id = ident
        self.item_id = item_id
        self.tipo = tipo
        self.titulo = titulo
        self.projeto_id = projeto_id


class Fila:
    def __init__(
        self,
        sessionmaker_: sessionmaker[Session],
        broker: Broker,
        *,
        baixar_fn: Callable[..., object] = baixar_item,
        subir_fn: Callable[..., object] = subir_item,
        backoff_fn: Callable[[int], float] = backoff_segundos,
    ) -> None:
        self._Sessao = sessionmaker_
        self._broker = broker
        self._baixar = baixar_fn
        self._subir = subir_fn
        self._backoff = backoff_fn

        self._pendentes: queue.Queue[_Tarefa | None] = queue.Queue()
        self._workers: list[threading.Thread] = []
        self._lock = threading.RLock()
        self._proximo_id = 1
        self._na_fila: dict[int, _Tarefa] = {}
        self._cancelados: set[int] = set()
        self._itens_enfileirados: set[tuple[int, str]] = set()
        self._ativos = 0

        self._parando = threading.Event()
        self._liberado = threading.Event()
        self._liberado.set()
        self._ocioso = threading.Event()
        self._ocioso.set()

        self._estado = EstadoFila.PARADA
        self.motivo_pausa = ""

    # ---------------------------------------------------------------- estado

    @property
    def estado(self) -> EstadoFila:
        with self._lock:
            return self._estado

    def _mudar_estado(self, novo: EstadoFila, motivo: str = "") -> None:
        with self._lock:
            self._estado = novo
            self.motivo_pausa = motivo
        self._broker.publicar(Evento("fila.estado", {"estado": str(novo), "motivo": motivo}))

    # ------------------------------------------------------------ ciclo de vida

    def iniciar(self) -> None:
        with self._lock:
            if self._workers:
                return
            with self._Sessao() as sessao:
                quantidade = carregar_settings(sessao).concorrencia

            self._parando.clear()
            for n in range(quantidade):
                t = threading.Thread(target=self._rodar, name=f"vtower-worker-{n}", daemon=True)
                t.start()
                self._workers.append(t)

        if self.estado is EstadoFila.PARADA:
            self._mudar_estado(EstadoFila.RODANDO)

    def parar(self, timeout: float = 30) -> None:
        with self._lock:
            workers = list(self._workers)
            self._workers.clear()
        if not workers:
            self._mudar_estado(EstadoFila.PARADA)
            return

        self._parando.set()
        self._liberado.set()
        for _ in workers:
            self._pendentes.put(None)
        for t in workers:
            t.join(timeout=timeout)

        self._mudar_estado(EstadoFila.PARADA)

    # ------------------------------------------------------------- pausa

    def pausar(self, motivo: str) -> None:
        self._liberado.clear()
        self._mudar_estado(EstadoFila.PAUSADA, motivo)

    def retomar(self) -> None:
        self._liberado.set()
        self._mudar_estado(EstadoFila.RODANDO)

    # --------------------------------------------------------- enfileiramento

    def _registrar(self, item_id: int, tipo: str, titulo: str, projeto_id: int) -> int | None:
        with self._lock:
            chave = (item_id, tipo)
            if chave in self._itens_enfileirados:
                return None
            ident = self._proximo_id
            self._proximo_id += 1
            tarefa = _Tarefa(ident, item_id, tipo, titulo, projeto_id)
            self._na_fila[ident] = tarefa
            self._itens_enfileirados.add(chave)

        self._ocioso.clear()
        self._pendentes.put(tarefa)
        self._broker.publicar(
            Evento("job.enfileirado", {"id": ident, "item_id": item_id, "tipo": tipo})
        )
        return ident

    def enfileirar_item(self, item_id: int, tipo: str) -> int | None:
        with self._Sessao() as sessao:
            item = sessao.get(Item, item_id)
            if item is None:
                return None
            return self._registrar(item_id, tipo, item.titulo, item.module.project_id)

    def enfileirar_projeto(self, projeto_id: int) -> int:
        with self._Sessao() as sessao:
            projeto = sessao.get(Project, projeto_id)
            if projeto is None:
                return 0

            alvos: list[tuple[int, str, str]] = []
            for modulo in projeto.modules:
                for item in modulo.items:
                    if item.removida_na_origem:
                        continue
                    if item.estado in (Estado.PENDING, Estado.FAILED):
                        alvos.append((item.id, DOWNLOAD, item.titulo))
                    elif item.estado is Estado.DOWNLOADED:
                        alvos.append((item.id, UPLOAD, item.titulo))

        return sum(
            1
            for item_id, tipo, titulo in alvos
            if self._registrar(item_id, tipo, titulo, projeto_id) is not None
        )

    def cancelar(self, job_id: int) -> bool:
        with self._lock:
            tarefa = self._na_fila.get(job_id)
            if tarefa is None:
                return False
            self._cancelados.add(job_id)
            self._itens_enfileirados.discard((tarefa.item_id, tarefa.tipo))
        self._broker.publicar(Evento("job.cancelado", {"id": job_id}))
        return True

    # ------------------------------------------------------------- inspecao

    def snapshot(self) -> list[dict]:
        with self._lock:
            return [
                {
                    "id": t.id,
                    "item_id": t.item_id,
                    "tipo": t.tipo,
                    "titulo": t.titulo,
                    "projeto_id": t.projeto_id,
                }
                for t in self._na_fila.values()
                if t.id not in self._cancelados
            ]

    def aguardar_ocioso(self, timeout: float) -> bool:
        return self._ocioso.wait(timeout=timeout)

    def _talvez_ocioso(self) -> None:
        with self._lock:
            vazio = not self._na_fila and self._ativos == 0
        if vazio:
            self._ocioso.set()

    # ------------------------------------------------------------- execucao

    def _rodar(self) -> None:
        while not self._parando.is_set():
            tarefa = self._pendentes.get()
            if tarefa is None:
                return

            self._liberado.wait()
            if self._parando.is_set():
                return

            with self._lock:
                if tarefa.id in self._cancelados:
                    self._cancelados.discard(tarefa.id)
                    self._na_fila.pop(tarefa.id, None)
                    self._talvez_ocioso()
                    continue
                self._ativos += 1

            try:
                self._executar(tarefa)
            finally:
                with self._lock:
                    self._ativos -= 1
                    self._na_fila.pop(tarefa.id, None)
                    self._itens_enfileirados.discard((tarefa.item_id, tarefa.tipo))
                self._talvez_ocioso()

    def _executar(self, tarefa: _Tarefa) -> None:
        with self._Sessao() as sessao:
            settings = carregar_settings(sessao)
            item = sessao.get(Item, tarefa.item_id)
            if item is None:
                return

            if item.estado is Estado.FAILED:
                item.estado = Estado.PENDING
                sessao.flush()

            self._publicar_estado(item, "iniciado")

            try:
                if tarefa.tipo == DOWNLOAD:
                    self._baixar(sessao, item, settings)
                else:
                    self._subir(sessao, item, settings)
            except (FalhaDownload, FalhaUpload) as falha:
                sessao.commit()
                self._tratar_falha(tarefa, falha.kind, str(falha))
                return

            sessao.commit()
            self._publicar_estado(item, "concluido")
            proximo = tarefa.tipo == DOWNLOAD and item.estado is Estado.DOWNLOADED

        # Pipeline por item: o upload sai logo apos o download daquela aula,
        # em vez de esperar o curso inteiro.
        if proximo:
            self._registrar(tarefa.item_id, UPLOAD, tarefa.titulo, tarefa.projeto_id)

    def _publicar_estado(self, item: Item, fase: str) -> None:
        self._broker.publicar(
            Evento(
                "item.estado",
                {"item_id": item.id, "estado": str(item.estado), "fase": fase},
            )
        )

    def _tratar_falha(self, tarefa: _Tarefa, kind: FailureKind, mensagem: str) -> None:
        self._broker.publicar(
            Evento(
                "item.falhou",
                {"item_id": tarefa.item_id, "kind": str(kind), "mensagem": mensagem},
            )
        )

        if kind is FailureKind.DISK:
            self.pausar("disco cheio — libere espaco e retome")
            return

        if kind is FailureKind.AUTH:
            self._marcar_reautenticar(tarefa.projeto_id)
            return

        with self._Sessao() as sessao:
            item = sessao.get(Item, tarefa.item_id)
            tentativas = item.tentativas if item else 99

        if deve_retentar(kind, tentativas):
            espera = self._backoff(tentativas)
            threading.Timer(
                espera,
                lambda: self._registrar(
                    tarefa.item_id, tarefa.tipo, tarefa.titulo, tarefa.projeto_id
                ),
            ).start()

    def _marcar_reautenticar(self, projeto_id: int) -> None:
        with self._Sessao() as sessao:
            projeto = sessao.get(Project, projeto_id)
            if projeto is not None:
                projeto.precisa_reautenticar = True
                sessao.commit()

        # Insistir nos demais so queimaria tentativas com a sessao expirada.
        with self._lock:
            alvos = [t.id for t in self._na_fila.values() if t.projeto_id == projeto_id]
            self._cancelados.update(alvos)

        self._broker.publicar(Evento("projeto.reautenticar", {"projeto_id": projeto_id}))
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_fila.py -v`
Esperado: todos passam. Se algum teste ficar pendurado além de 30s, há deadlock — pare e investigue em vez de aumentar o timeout.

- [ ] **Step 5: Rodar a suíte inteira**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam.

- [ ] **Step 6: Commit**

```bash
git add backend/vtower/fila.py backend/tests/test_fila.py
git commit -m "feat: fila com workers em threads" \
  -m "Pipeline por item: o upload sai logo apos o download daquela aula" \
  -m "Disco cheio pausa a fila inteira; 403 marca o projeto e descarta os jobs dele" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 4: API expandida

**Files:**
- Modify: `backend/vtower/api/app.py`
- Modify: `backend/tests/test_api.py` (a assinatura de `criar_app` muda)
- Test: `backend/tests/test_api_fila.py`

**Interfaces:**
- Consumes: `vtower.settings_store.*`, `vtower.fila.Fila`, `vtower.limpeza.*`, `vtower.eventos.Broker`
- Produces:
  - `criar_app(sessionmaker_, *, fila, broker) -> FastAPI` — **assinatura nova**; `settings` sai dos parâmetros porque agora vem do banco a cada requisição

Rotas:

| Método | Rota | Faz |
|---|---|---|
| `GET` | `/api/health` | Vivo, dependências, estado da fila (sem token) |
| `POST` | `/api/resolve` | URL avulsa → projeto no catálogo |
| `GET` | `/api/projects` | Lista com contagem por estado |
| `GET` | `/api/projects/{id}` | Árvore completa |
| `PATCH` | `/api/projects/{id}` | Renomear, trocar categoria — **409 se houver job ativo** |
| `POST` | `/api/projects/{id}/start` | Enfileira |
| `POST` | `/api/projects/{id}/free-space` | Lista; apaga só com `confirmar: true` |
| `GET` | `/api/jobs` | Fila atual |
| `POST` | `/api/jobs/{id}/cancel` | Cancela |
| `POST` | `/api/items/{id}/retry` | Devolve item `failed` para a fila |
| `POST` | `/api/queue/pause` / `/resume` | Pausa e retoma |
| `GET`/`PUT` | `/api/settings` | Configurações (token nunca é devolvido) |

`/api/resolve` é declarado com `def`, não `async def`, de propósito: o `extrair_arvore` vai à rede e bloqueia, e o FastAPI roda handlers síncronos num threadpool — assim uma consulta lenta ao YouTube não congela o SSE de quem está olhando a fila.

A regra do 409 vem do spec: mudar a categoria move arquivos, e mover arquivo debaixo de um worker que está escrevendo nele corrompe o download.

- [ ] **Step 1: Atualizar `backend/tests/test_api.py` para a assinatura nova**

Substituir a fixture `cliente` por:

```python
@pytest.fixture
def cliente(tmp_path):
    from vtower.eventos import Broker
    from vtower.fila import Fila
    from vtower.settings_store import salvar_settings

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        s.add(Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart"))
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    return TestClient(criar_app(Sessao, fila=fila, broker=broker))
```

Remover o import agora não usado de `Settings`.

- [ ] **Step 2: Escrever o teste novo**

Criar `backend/tests/test_api_fila.py`:

```python
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from vtower.api.app import criar_app
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.models import Base, Item, Module, Project
from vtower.settings_store import salvar_settings
from vtower.states import Estado

TOKEN = "token-de-teste"

# `Project` e usado na fixture; `Item` e `Estado`, nos testes de retry e limpeza.


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def ambiente(tmp_path):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)

    with Sessao() as s:
        p = Project(nome="Curso", categoria="Cripto", plataforma="hotmart")
        m = Module(project=p, ordem=1, nome="Geral")
        s.add(Item(module=m, ordem=1, titulo="Aula 1", source_url="https://x/1"))
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()
        projeto_id = p.id

    broker = Broker()

    def baixar(sessao, item, settings, **kwargs):
        item.estado = Estado.DOWNLOADED
        item.local_path = str(settings.raiz_local / "a.mp4")
        sessao.flush()
        return item

    def subir(sessao, item, settings, **kwargs):
        item.estado = Estado.ARCHIVED
        sessao.flush()
        return item

    fila = Fila(Sessao, broker, baixar_fn=baixar, subir_fn=subir)
    cliente = TestClient(criar_app(Sessao, fila=fila, broker=broker))
    yield cliente, fila, Sessao, projeto_id
    fila.parar(timeout=5)


def test_health_mostra_estado_da_fila(ambiente):
    cliente, *_ = ambiente
    r = cliente.get("/api/health")
    assert r.status_code == 200
    assert r.json()["fila"]["estado"] == "parada"


def test_arvore_do_projeto(ambiente):
    cliente, _, _, pid = ambiente
    r = cliente.get(f"/api/projects/{pid}", headers=auth())
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["nome"] == "Curso"
    assert corpo["modulos"][0]["itens"][0]["titulo"] == "Aula 1"
    assert corpo["modulos"][0]["itens"][0]["estado"] == "pending"


def test_projeto_inexistente_e_404(ambiente):
    cliente, *_ = ambiente
    assert cliente.get("/api/projects/999", headers=auth()).status_code == 404


def test_start_enfileira(ambiente):
    cliente, fila, Sessao, pid = ambiente
    fila.pausar("para inspecionar a fila")
    fila.iniciar()

    r = cliente.post(f"/api/projects/{pid}/start", headers=auth())
    assert r.status_code == 200
    assert r.json()["enfileirados"] == 1
    assert len(cliente.get("/api/jobs", headers=auth()).json()) == 1


def test_start_sem_token_e_401(ambiente):
    cliente, _, _, pid = ambiente
    assert cliente.post(f"/api/projects/{pid}/start").status_code == 401


def test_patch_renomeia(ambiente):
    cliente, _, _, pid = ambiente
    r = cliente.patch(
        f"/api/projects/{pid}", headers=auth(), json={"categoria": "Marketing"}
    )
    assert r.status_code == 200
    assert r.json()["categoria"] == "Marketing"


def test_patch_e_409_com_job_ativo(ambiente):
    """Mover arquivo debaixo de um worker que escreve nele corrompe o download."""
    cliente, fila, _, pid = ambiente
    fila.pausar("segura os jobs na fila")
    fila.iniciar()
    cliente.post(f"/api/projects/{pid}/start", headers=auth())

    r = cliente.patch(f"/api/projects/{pid}", headers=auth(), json={"categoria": "Outra"})
    assert r.status_code == 409
    assert "job" in r.json()["detail"].lower()


def test_pausar_e_retomar(ambiente):
    cliente, fila, *_ = ambiente
    assert cliente.post("/api/queue/pause", headers=auth()).status_code == 200
    assert cliente.get("/api/health").json()["fila"]["estado"] == "pausada"
    assert cliente.post("/api/queue/resume", headers=auth()).status_code == 200
    assert cliente.get("/api/health").json()["fila"]["estado"] == "rodando"


def test_cancelar_job(ambiente):
    cliente, fila, _, pid = ambiente
    fila.pausar("para cancelar antes de rodar")
    fila.iniciar()
    cliente.post(f"/api/projects/{pid}/start", headers=auth())

    job_id = cliente.get("/api/jobs", headers=auth()).json()[0]["id"]
    assert cliente.post(f"/api/jobs/{job_id}/cancel", headers=auth()).status_code == 200
    assert cliente.post("/api/jobs/999/cancel", headers=auth()).status_code == 404


def test_free_space_sem_confirmar_nao_apaga(ambiente, tmp_path):
    cliente, _, Sessao, pid = ambiente
    arquivo = tmp_path / "a.mp4"
    arquivo.write_bytes(b"12345")
    with Sessao() as s:
        item = s.query(Item).first()
        item.estado = Estado.ARCHIVED
        item.local_path = str(arquivo)
        s.commit()

    r = cliente.post(f"/api/projects/{pid}/free-space", headers=auth(), json={})
    assert r.status_code == 200
    assert r.json()["apagados"] == 0
    assert r.json()["bytes_total"] == 5
    assert arquivo.exists()


def test_free_space_com_confirmar_apaga(ambiente, tmp_path):
    cliente, _, Sessao, pid = ambiente
    arquivo = tmp_path / "a.mp4"
    arquivo.write_bytes(b"12345")
    with Sessao() as s:
        item = s.query(Item).first()
        item.estado = Estado.ARCHIVED
        item.local_path = str(arquivo)
        s.commit()

    r = cliente.post(
        f"/api/projects/{pid}/free-space", headers=auth(), json={"confirmar": True}
    )
    assert r.json()["apagados"] == 1
    assert not arquivo.exists()


def test_free_space_nao_toca_em_item_nao_arquivado(ambiente, tmp_path):
    """A invariante central: baixado mas nao verificado nao se apaga."""
    cliente, _, Sessao, pid = ambiente
    arquivo = tmp_path / "a.mp4"
    arquivo.write_bytes(b"12345")
    with Sessao() as s:
        item = s.query(Item).first()
        item.estado = Estado.DOWNLOADED
        item.local_path = str(arquivo)
        s.commit()

    r = cliente.post(
        f"/api/projects/{pid}/free-space", headers=auth(), json={"confirmar": True}
    )
    assert r.json()["apagados"] == 0
    assert arquivo.exists()


def test_resolve_cria_projeto(ambiente, monkeypatch):
    from contextlib import contextmanager

    @contextmanager
    def ydl_falso(opts):
        class Fake:
            def extract_info(self, url, download=False):
                return {
                    "_type": "video",
                    "title": "Aula nova",
                    "duration": 42,
                    "webpage_url": "https://x/9",
                }

        yield Fake()

    monkeypatch.setattr("vtower.extrator._ydl_real", ydl_falso)

    cliente, *_ = ambiente
    r = cliente.post(
        "/api/resolve",
        headers=auth(),
        json={"url": "https://x/9", "categoria": "Marketing", "modulo": "Intro"},
    )
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["nome"] == "Aula nova"
    assert corpo["categoria"] == "Marketing"
    assert corpo["criados"] == 1


def test_resolve_sem_url_e_400(ambiente):
    cliente, *_ = ambiente
    assert cliente.post("/api/resolve", headers=auth(), json={}).status_code == 400


def test_resolve_com_origem_ruim_e_502(ambiente, monkeypatch):
    from contextlib import contextmanager

    @contextmanager
    def ydl_ruim(opts):
        class Fake:
            def extract_info(self, url, download=False):
                raise Exception("HTTP Error 403: Forbidden")

        yield Fake()

    monkeypatch.setattr("vtower.extrator._ydl_real", ydl_ruim)

    cliente, *_ = ambiente
    r = cliente.post("/api/resolve", headers=auth(), json={"url": "https://x/9"})
    assert r.status_code == 502
    assert "auth" in r.json()["detail"].lower()


def test_resolve_sem_token_e_401(ambiente):
    cliente, *_ = ambiente
    assert cliente.post("/api/resolve", json={"url": "https://x/9"}).status_code == 401


def test_retry_devolve_item_para_a_fila(ambiente):
    cliente, fila, Sessao, _ = ambiente
    fila.pausar("para inspecionar")
    fila.iniciar()

    with Sessao() as s:
        item = s.query(Item).first()
        item.estado = Estado.FAILED
        s.commit()
        item_id = item.id

    r = cliente.post(f"/api/items/{item_id}/retry", headers=auth())
    assert r.status_code == 200
    assert len(cliente.get("/api/jobs", headers=auth()).json()) == 1


def test_retry_de_item_inexistente_e_404(ambiente):
    cliente, *_ = ambiente
    assert cliente.post("/api/items/999/retry", headers=auth()).status_code == 404


def test_get_settings_nunca_devolve_o_token(ambiente):
    cliente, *_ = ambiente
    corpo = cliente.get("/api/settings", headers=auth()).json()
    assert "api_token" not in corpo
    assert corpo["concorrencia"] == 2


def test_put_settings(ambiente):
    cliente, *_ = ambiente
    r = cliente.put("/api/settings", headers=auth(), json={"concorrencia": 4})
    assert r.status_code == 200
    assert r.json()["concorrencia"] == 4


def test_put_settings_valor_invalido_e_400(ambiente):
    cliente, *_ = ambiente
    r = cliente.put("/api/settings", headers=auth(), json={"concorrencia": 999})
    assert r.status_code == 400


def test_put_settings_campo_desconhecido_e_400(ambiente):
    cliente, *_ = ambiente
    r = cliente.put("/api/settings", headers=auth(), json={"cor": "azul"})
    assert r.status_code == 400


def test_put_settings_nao_aceita_trocar_o_token(ambiente):
    cliente, *_ = ambiente
    r = cliente.put("/api/settings", headers=auth(), json={"api_token": "meu"})
    assert r.status_code == 400
```

- [ ] **Step 3: Rodar os testes e confirmar que falham**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_api_fila.py backend/tests/test_api.py`
Esperado: FAIL — `criar_app()` ainda não aceita `fila` nem `broker`.

- [ ] **Step 4: Reescrever `backend/vtower/api/app.py`**

```python
"""API local do vTower.

Seguranca: um servidor em localhost e alcancavel por qualquer aba do
navegador. CORS sozinho nao impede escrita — um site pode disparar um POST
"simples" e o CORS apenas bloqueia a leitura da resposta. Por isso o token
Bearer e obrigatorio: alem de ser segredo, o header `Authorization` nao e
safelisted, o que forca preflight e faz a politica de origem valer de fato.
"""

from __future__ import annotations

import dataclasses
import secrets

from fastapi import Body, Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from vtower.catalog import ingerir_detalhado
from vtower.config import checar_dependencias
from vtower.downloader import FalhaDownload
from vtower.eventos import Broker
from vtower.extrator import extrair_arvore
from vtower.fila import DOWNLOAD, UPLOAD, Fila
from vtower.limpeza import liberar_espaco
from vtower.models import Item, Project
from vtower.states import Estado
from vtower.settings_store import (
    CampoDesconhecido,
    ValorInvalido,
    carregar_settings,
    garantir_token,
    salvar_settings,
)

CAMPOS_EDITAVEIS = ("raiz_local", "rclone_remote", "rclone_prefixo", "concorrencia",
                    "formato_preferido")


def criar_app(sessionmaker_, *, fila: Fila, broker: Broker) -> FastAPI:
    app = FastAPI(title="vTower", docs_url=None, redoc_url=None)

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^chrome-extension://[a-p]+$",
        allow_methods=["GET", "POST", "PATCH", "PUT", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    def exigir_token(authorization: str | None = Header(default=None)) -> None:
        with sessionmaker_() as sessao:
            token = garantir_token(sessao)
            sessao.commit()
        if authorization is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token ausente")
        if not secrets.compare_digest(authorization, f"Bearer {token}"):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token invalido")

    protegido = [Depends(exigir_token)]

    def _projeto_ou_404(sessao, projeto_id: int) -> Project:
        projeto = sessao.get(Project, projeto_id)
        if projeto is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"projeto {projeto_id} nao encontrado")
        return projeto

    # ----------------------------------------------------------------- saude

    @app.get("/api/health")
    def health() -> dict:
        with sessionmaker_() as sessao:
            settings = carregar_settings(sessao)
        deps = checar_dependencias()
        return {
            "ok": True,
            "dependencias": {nome: caminho is not None for nome, caminho in deps.items()},
            "raiz_local": str(settings.raiz_local),
            "fila": {
                "estado": str(fila.estado),
                "motivo": fila.motivo_pausa,
                "jobs": len(fila.snapshot()),
            },
        }

    # --------------------------------------------------------------- captura

    # `def`, nao `async def`: `extrair_arvore` vai a rede e bloqueia. O
    # FastAPI roda handler sincrono num threadpool, entao uma consulta lenta
    # nao congela o SSE de quem esta olhando a fila.
    @app.post("/api/resolve", dependencies=protegido)
    def resolve(corpo: dict = Body(default={})) -> dict:
        url = str(corpo.get("url", "")).strip()
        if not url:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "informe a url")

        try:
            arvore = extrair_arvore(url, modulo=str(corpo.get("modulo") or "Geral"))
        except FalhaDownload as falha:
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY, f"falhou ao ler a origem ({falha.kind}): {falha.mensagem}"
            ) from falha

        if corpo.get("projeto"):
            arvore = dataclasses.replace(arvore, projeto_nome=str(corpo["projeto"]))

        with sessionmaker_() as sessao:
            r = ingerir_detalhado(
                sessao, arvore, categoria=str(corpo.get("categoria") or "Sem categoria")
            )
            saida = {
                "id": r.projeto.id,
                "nome": r.projeto.nome,
                "categoria": r.projeto.categoria,
                "criados": r.criados,
                "atualizados": r.atualizados,
                "removidos": r.removidos,
            }
            sessao.commit()
            return saida

    # ---------------------------------------------------------------- projetos

    @app.get("/api/projects", dependencies=protegido)
    def projects() -> list[dict]:
        with sessionmaker_() as sessao:
            projetos = sessao.scalars(
                select(Project).order_by(Project.categoria, Project.nome)
            ).all()
            saida = []
            for p in projetos:
                contagem: dict[str, int] = {}
                for modulo in p.modules:
                    for item in modulo.items:
                        chave = str(item.estado)
                        contagem[chave] = contagem.get(chave, 0) + 1
                saida.append(
                    {
                        "id": p.id,
                        "nome": p.nome,
                        "categoria": p.categoria,
                        "plataforma": p.plataforma,
                        "precisa_reautenticar": p.precisa_reautenticar,
                        "contagem": contagem,
                    }
                )
            return saida

    @app.get("/api/projects/{projeto_id}", dependencies=protegido)
    def projeto(projeto_id: int) -> dict:
        with sessionmaker_() as sessao:
            p = _projeto_ou_404(sessao, projeto_id)
            return {
                "id": p.id,
                "nome": p.nome,
                "categoria": p.categoria,
                "plataforma": p.plataforma,
                "precisa_reautenticar": p.precisa_reautenticar,
                "modulos": [
                    {
                        "id": m.id,
                        "ordem": m.ordem,
                        "nome": m.nome,
                        "itens": [
                            {
                                "id": i.id,
                                "ordem": i.ordem,
                                "titulo": i.titulo,
                                "estado": str(i.estado),
                                "duracao_s": i.duracao_s,
                                "bytes_local": i.bytes_local,
                                "removida_na_origem": i.removida_na_origem,
                                "failure_kind": str(i.failure_kind) if i.failure_kind else None,
                                "failure_msg": i.failure_msg,
                            }
                            for i in m.items
                        ],
                    }
                    for m in p.modules
                ],
            }

    @app.patch("/api/projects/{projeto_id}", dependencies=protegido)
    def renomear(projeto_id: int, corpo: dict = Body(default={})) -> dict:
        # Mover arquivo debaixo de um worker que esta escrevendo nele corrompe
        # o download. Renomear e raro; download em andamento e comum.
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
            sessao.commit()
            return {"id": p.id, "nome": p.nome, "categoria": p.categoria}

    @app.post("/api/projects/{projeto_id}/start", dependencies=protegido)
    def start(projeto_id: int) -> dict:
        with sessionmaker_() as sessao:
            _projeto_ou_404(sessao, projeto_id)
        fila.iniciar()
        return {"enfileirados": fila.enfileirar_projeto(projeto_id)}

    @app.post("/api/projects/{projeto_id}/free-space", dependencies=protegido)
    def free_space(projeto_id: int, corpo: dict = Body(default={})) -> dict:
        confirmar = bool(corpo.get("confirmar", False))
        with sessionmaker_() as sessao:
            p = _projeto_ou_404(sessao, projeto_id)
            r = liberar_espaco(sessao, p, confirmar=confirmar)
            sessao.commit()
            return {
                "candidatos": [
                    {"item_id": c.item_id, "titulo": c.titulo, "bytes": c.bytes}
                    for c in r.candidatos
                ],
                "bytes_total": r.bytes_total,
                "apagados": r.apagados,
            }

    # -------------------------------------------------------------------- fila

    @app.get("/api/jobs", dependencies=protegido)
    def jobs() -> list[dict]:
        return fila.snapshot()

    @app.post("/api/jobs/{job_id}/cancel", dependencies=protegido)
    def cancelar(job_id: int) -> dict:
        if not fila.cancelar(job_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"job {job_id} nao esta na fila")
        return {"cancelado": job_id}

    @app.post("/api/items/{item_id}/retry", dependencies=protegido)
    def retentar(item_id: int) -> dict:
        with sessionmaker_() as sessao:
            item = sessao.get(Item, item_id)
            if item is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, f"item {item_id} nao encontrado")
            tipo = UPLOAD if item.estado is Estado.DOWNLOADED else DOWNLOAD
            projeto_id = item.module.project_id

        fila.iniciar()
        job_id = fila.enfileirar_item(item_id, tipo)
        return {"item_id": item_id, "projeto_id": projeto_id, "job_id": job_id, "tipo": tipo}

    @app.post("/api/queue/pause", dependencies=protegido)
    def pausar() -> dict:
        fila.pausar("pausada pelo usuario")
        return {"estado": str(fila.estado)}

    @app.post("/api/queue/resume", dependencies=protegido)
    def retomar() -> dict:
        fila.iniciar()
        fila.retomar()
        return {"estado": str(fila.estado)}

    # -------------------------------------------------------------- ajustes

    def _settings_publicos(sessao) -> dict:
        s = carregar_settings(sessao)
        # O token nunca sai por aqui: quem precisa dele ja o tem.
        return {
            "raiz_local": str(s.raiz_local),
            "rclone_remote": s.rclone_remote,
            "rclone_prefixo": s.rclone_prefixo,
            "concorrencia": s.concorrencia,
            "formato_preferido": s.formato_preferido,
        }

    @app.get("/api/settings", dependencies=protegido)
    def ler_settings() -> dict:
        with sessionmaker_() as sessao:
            return _settings_publicos(sessao)

    @app.put("/api/settings", dependencies=protegido)
    def gravar_settings(corpo: dict = Body(default={})) -> dict:
        desconhecidos = set(corpo) - set(CAMPOS_EDITAVEIS)
        if desconhecidos:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"campo(s) nao editavel(is): {', '.join(sorted(desconhecidos))}",
            )
        with sessionmaker_() as sessao:
            try:
                salvar_settings(sessao, **corpo)
            except (CampoDesconhecido, ValorInvalido) as exc:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
            sessao.commit()
            return _settings_publicos(sessao)

    return app
```

- [ ] **Step 5: Rodar os testes e confirmar que passam**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_api_fila.py backend/tests/test_api.py -v`
Esperado: todos passam.

- [ ] **Step 6: Rodar a suíte inteira**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam.

- [ ] **Step 7: Commit**

```bash
git add backend/vtower/api/app.py backend/tests/test_api.py backend/tests/test_api_fila.py
git commit -m "feat: API com fila, ajustes e limpeza de espaco" \
  -m "PATCH de projeto responde 409 com job ativo: mover arquivo sob um worker corrompe o download" \
  -m "GET /api/settings nunca devolve o token" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

### Task 5: SSE e o servidor de verdade

**Files:**
- Modify: `backend/vtower/api/app.py` (rota `/api/stream`)
- Create: `backend/vtower/servidor.py`
- Modify: `backend/vtower/cli.py` (comandos `servir` e `token`)
- Test: `backend/tests/test_sse.py`

**Interfaces:**
- Produces:
  - Rota `GET /api/stream` — `text/event-stream`, exige token
  - `servidor.montar(db_path) -> tuple[FastAPI, Fila]`
  - CLI: `vtower servir [--porta 8765]`, `vtower token`

O token vai por query string (`/api/stream?token=...`), não por header: o `EventSource` do navegador não permite headers customizados. Isso é seguro aqui porque o servidor escuta apenas em `127.0.0.1` e a URL não sai da máquina — mas é uma exceção deliberada, e por isso vale só nesta rota, que é somente leitura.

- [ ] **Step 1: Escrever o teste que falha**

Criar `backend/tests/test_sse.py`:

```python
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from vtower.api.app import criar_app
from vtower.eventos import Broker, Evento
from vtower.fila import Fila
from vtower.models import Base
from vtower.settings_store import salvar_settings

TOKEN = "token-de-teste"


@pytest.fixture
def ambiente(tmp_path):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    yield TestClient(criar_app(Sessao, fila=fila, broker=broker)), broker
    fila.parar(timeout=5)


def test_stream_sem_token_e_401(ambiente):
    cliente, _ = ambiente
    with cliente.stream("GET", "/api/stream") as r:
        assert r.status_code == 401


def test_stream_com_token_errado_e_401(ambiente):
    cliente, _ = ambiente
    with cliente.stream("GET", "/api/stream?token=errado") as r:
        assert r.status_code == 401


def test_stream_entrega_evento(ambiente):
    cliente, broker = ambiente
    with cliente.stream("GET", f"/api/stream?token={TOKEN}") as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")

        linhas = r.iter_lines()
        # O primeiro evento e sempre um 'ola', para a conexao abrir na hora.
        primeira = next(linhas)
        assert primeira.startswith("event:")

        broker.publicar(Evento("item.estado", {"item_id": 7, "estado": "downloading"}))

        vistos = []
        for linha in linhas:
            if linha.startswith("data:"):
                vistos.append(json.loads(linha[5:].strip()))
                if any(v.get("item_id") == 7 for v in vistos):
                    break

    assert any(v.get("item_id") == 7 for v in vistos)


def test_desconectar_remove_a_inscricao(ambiente):
    cliente, broker = ambiente
    with cliente.stream("GET", f"/api/stream?token={TOKEN}") as r:
        next(r.iter_lines())
        assert broker.inscritos == 1
    # Depois de fechar, o broker nao deve segurar a inscricao.
    assert broker.inscritos == 0
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_sse.py`
Esperado: FAIL com 404 — a rota `/api/stream` ainda não existe.

- [ ] **Step 3: Acrescentar a rota SSE em `backend/vtower/api/app.py`**

No topo do arquivo, junto aos demais imports:

```python
import asyncio
import json

from fastapi import Query, Request
from fastapi.responses import StreamingResponse
```

E, dentro de `criar_app`, antes de `return app`:

```python
    @app.get("/api/stream")
    async def stream(request: Request, token: str = Query(default="")) -> StreamingResponse:
        # O EventSource do navegador nao permite header customizado, entao o
        # token vem na query. Vale so aqui: a rota e somente leitura e o
        # servidor escuta apenas em 127.0.0.1.
        with sessionmaker_() as sessao:
            esperado = garantir_token(sessao)
            sessao.commit()
        if not token or not secrets.compare_digest(token, esperado):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token invalido")

        async def gerar():
            with broker.inscrever() as inscricao:
                yield _sse("ola", {"estado_fila": str(fila.estado)})
                while True:
                    if await request.is_disconnected():
                        return
                    evento = await asyncio.to_thread(inscricao.receber, 1.0)
                    if evento is None:
                        # Comentario SSE: mantem a conexao viva sem virar evento.
                        yield ": keepalive\n\n"
                        continue
                    yield _sse(evento.tipo, evento.dados)

        return StreamingResponse(
            gerar(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
```

E, no nível do módulo:

```python
def _sse(tipo: str, dados: dict) -> str:
    return f"event: {tipo}\ndata: {json.dumps(dados, ensure_ascii=False)}\n\n"
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `.venv/Scripts/python.exe -m pytest backend/tests/test_sse.py -v`
Esperado: todos passam.

- [ ] **Step 5: Criar `backend/vtower/servidor.py`**

```python
"""Montagem do servidor local: banco, fila, broker e app."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI

from vtower.api.app import criar_app
from vtower.db import inicializar
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.pipeline import recuperar_orfaos, revalidar_arquivos
from vtower.settings_store import garantir_token


def montar(db_path: Path) -> tuple[FastAPI, Fila]:
    Sessao = inicializar(db_path)

    with Sessao() as sessao:
        # Itens presos por um encerramento abrupto voltam ao estado seguro,
        # e o catalogo para de afirmar que arquivos apagados existem.
        recuperar_orfaos(sessao)
        revalidar_arquivos(sessao)
        garantir_token(sessao)
        sessao.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    fila.iniciar()

    # Sem `@app.on_event`: esta API esta depreciada no FastAPI, e o
    # encerramento fica mais claro no `try/finally` de quem chama `servir`.
    return criar_app(Sessao, fila=fila, broker=broker), fila
```

- [ ] **Step 6: Acrescentar os comandos ao final de `backend/vtower/cli.py`**

```python
@app.command()
def token() -> None:
    """Mostra o token da API, para colar nas opcoes da extensao."""
    settings, Sessao = _abrir()
    with Sessao() as sessao:
        from vtower.settings_store import garantir_token

        valor = garantir_token(sessao)
        sessao.commit()
    typer.echo(valor)


@app.command()
def servir(porta: int = typer.Option(8765, help="Porta local")) -> None:
    """Sobe o servidor local com a fila ligada."""
    import uvicorn

    from vtower.servidor import montar

    settings, _ = _abrir()
    aplicacao, fila_ativa = montar(settings.db_path)

    typer.echo(f"vTower em http://127.0.0.1:{porta}")
    try:
        # Nunca 0.0.0.0: isso exporia a ferramenta para a rede local inteira.
        uvicorn.run(aplicacao, host="127.0.0.1", port=porta, log_level="warning")
    finally:
        typer.echo("encerrando a fila...")
        fila_ativa.parar(timeout=30)
```

- [ ] **Step 7: Verificar manualmente com o servidor de verdade**

Num terminal:

```bash
.venv/Scripts/vtower.exe token
.venv/Scripts/vtower.exe servir
```

Noutro terminal, trocando `<TOKEN>` pelo valor impresso:

```bash
curl -s http://127.0.0.1:8765/api/health
curl -s -H "Authorization: Bearer <TOKEN>" http://127.0.0.1:8765/api/projects
curl -s -N "http://127.0.0.1:8765/api/stream?token=<TOKEN>"
```

Esperado: `health` responde sem token; `projects` responde com token e dá 401 sem ele; `stream` abre e emite `event: ola`, depois `: keepalive` a cada segundo.

Confirme também que **sem** token o `projects` recusa:

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8765/api/projects
```

Esperado: `401`

- [ ] **Step 8: Rodar a suíte inteira**

Run: `.venv/Scripts/python.exe -m pytest`
Esperado: todos passam.

- [ ] **Step 9: Commit**

```bash
git add backend/vtower/api/app.py backend/vtower/servidor.py backend/vtower/cli.py backend/tests/test_sse.py
git commit -m "feat: SSE e servidor local com a fila ligada" \
  -m "Token na query so no /api/stream: EventSource nao permite header customizado" \
  -m "Bind exclusivo em 127.0.0.1, nunca 0.0.0.0" \
  -m "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Estado ao final da Fase 3a

```bash
vtower token     # imprime o token da API
vtower servir    # sobe o servidor em 127.0.0.1:8765 com a fila ligada
```

A API cobre biblioteca, fila, ajustes e limpeza; o `/api/stream` empurra o progresso ao vivo. Tudo operável por `curl` — o que significa que a Fase 3b é só interface, sem lógica nova por baixo.

**Não** existe ainda: nenhuma tela, e nenhuma extensão. São as Fases 3b e 4.
