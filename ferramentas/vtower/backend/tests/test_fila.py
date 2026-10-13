import threading
import time

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.downloader import FalhaDownload
from vtower.eventos import Broker
from vtower.fila import EstadoFila, Fila
from vtower.models import Base, Item, Module, Project
from vtower.settings_store import salvar_settings
from vtower.states import Estado, FailureKind
from vtower.uploader import FalhaUpload


@pytest.fixture
def Sessao(tmp_path):
    # Banco em ARQUIVO, nao em memoria: com StaticPool todas as threads
    # dividiriam uma unica conexao sqlite, e escritas concorrentes dao
    # "bad parameter or other API misuse". Em arquivo, cada thread abre a
    # sua — que e exatamente o que acontece em producao.
    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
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


def _projeto(Sessao, quantas=1, nome="Curso", categoria="Cripto") -> int:
    with Sessao() as s:
        p = Project(nome=nome, categoria=categoria, plataforma="hotmart")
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

        # Fila pausada com trabalho pendente NAO esta ociosa; esperar por
        # ocioso aqui nunca retornaria. O que se espera e a pausa.
        limite = time.monotonic() + 10
        while f.estado is not EstadoFila.PAUSADA and time.monotonic() < limite:
            time.sleep(0.02)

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
    # A inscricao vem ANTES do iniciar: e o `iniciar` que publica o primeiro
    # `fila.estado`, e quem se inscreve depois nao o ve.
    try:
        with broker.inscrever() as sub:
            f.iniciar()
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


def test_falhas_seguidas_pausam_a_fila(Sessao):
    """Se a origem nao serve, insistir item a item so produz ruido.

    Aconteceu de verdade: 273 aulas de um curso da Hotmart falharam com o
    mesmo 'Unsupported URL', uma a uma, ate o fim.
    """

    def baixar(sessao, item, settings, **kwargs):
        item.estado = Estado.FAILED
        item.failure_kind = FailureKind.UNKNOWN
        sessao.flush()
        raise FalhaDownload(FailureKind.UNKNOWN, "Unsupported URL: https://hotmart.com/...")

    f = Fila(Sessao, Broker(), baixar_fn=baixar, subir_fn=_subir_ok)
    f.iniciar()
    try:
        f.enfileirar_projeto(_projeto(Sessao, quantas=30))

        limite = time.monotonic() + 10
        while f.estado is not EstadoFila.PAUSADA and time.monotonic() < limite:
            time.sleep(0.02)

        assert f.estado is EstadoFila.PAUSADA
        assert "falhas seguidas" in f.motivo_pausa
    finally:
        f.parar(timeout=5)

    # A maioria nem chegou a ser tentada.
    assert _estados(Sessao).count(Estado.PENDING) > 15


def test_sucesso_zera_a_contagem_de_falhas(Sessao):
    """Uma falha isolada no meio de downloads bons nao pode pausar nada."""
    tentativas = {"n": 0}

    def baixar(sessao, item, settings, **kwargs):
        tentativas["n"] += 1
        if tentativas["n"] % 3 == 0:
            item.estado = Estado.FAILED
            item.failure_kind = FailureKind.UNKNOWN
            sessao.flush()
            raise FalhaDownload(FailureKind.UNKNOWN, "azar")
        return _baixar_ok(sessao, item, settings)

    f = Fila(Sessao, Broker(), baixar_fn=baixar, subir_fn=_subir_ok)
    f.iniciar()
    try:
        f.enfileirar_projeto(_projeto(Sessao, quantas=12))
        assert f.aguardar_ocioso(timeout=15)
        assert f.estado is not EstadoFila.PAUSADA
    finally:
        f.parar(timeout=5)


def test_workers_independentes_por_projeto(Sessao):
    """Projetos diferentes possuem workers independentes e rodam em paralelo."""
    with Sessao() as s:
        salvar_settings(s, concorrencia=1)
        s.commit()

    barreira = threading.Barrier(2, timeout=5)
    projetos_ativos = set()
    lock = threading.Lock()

    def baixar(sessao, item, settings, **kwargs):
        with lock:
            projetos_ativos.add(item.module.project_id)
        barreira.wait()
        return _baixar_ok(sessao, item, settings)

    f = Fila(Sessao, Broker(), baixar_fn=baixar, subir_fn=_subir_ok)
    f.iniciar()
    try:
        pid1 = _projeto(Sessao, quantas=1, nome="Curso 1")
        pid2 = _projeto(Sessao, quantas=1, nome="Curso 2")
        f.enfileirar_projeto(pid1)
        f.enfileirar_projeto(pid2)
        assert f.aguardar_ocioso(timeout=10)
        assert projetos_ativos == {pid1, pid2}
    finally:
        f.parar(timeout=5)
