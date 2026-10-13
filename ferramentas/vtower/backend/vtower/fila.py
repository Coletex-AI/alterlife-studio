"""Fila de trabalho com workers em threads.

Threads, e nao corrotinas, porque `yt-dlp` e `rclone` sao bloqueantes. Cada
worker abre a sua propria Session: sessao do SQLAlchemy nao atravessa thread.
"""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable

from enum import StrEnum

from sqlalchemy.orm import Session, sessionmaker

from vtower.credentials import CredentialStore
from vtower.downloader import FalhaDownload, Progresso
from vtower.eventos import Broker, Evento
from vtower.models import Item, Project
from vtower.pipeline import baixar_item, subir_item
from vtower.settings_store import carregar_settings
from vtower.states import Estado, FailureKind, backoff_segundos, deve_retentar
from vtower.uploader import FalhaUpload

DOWNLOAD = "download"
UPLOAD = "upload"

#: Falhas seguidas antes de pausar a fila. Se a origem nao serve, insistir
#: item a item so produz ruido: melhor parar e contar o que aconteceu.
MAX_FALHAS_SEGUIDAS = 5

#: Upload passa na frente de download pendente. Sem isto, "pipeline por item"
#: seria so um nome: numa fila FIFO os 60 downloads sairiam antes do primeiro
#: upload, e travar na aula 40 deixaria ZERO aulas na nuvem — o oposto do que
#: o pipeline existe para garantir.
_PRIORIDADE = {UPLOAD: 0, DOWNLOAD: 1}
_PRIORIDADE_PARADA = -1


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
        credenciais: CredentialStore | None = None,
    ) -> None:
        self._Sessao = sessionmaker_
        self._broker = broker
        self._baixar = baixar_fn
        self._subir = subir_fn
        self._backoff = backoff_fn
        self._credenciais = credenciais

        self._pendentes_por_projeto: dict[
            int, queue.PriorityQueue[tuple[int, int, _Tarefa | None]]
        ] = {}
        self._workers_por_projeto: dict[int, list[threading.Thread]] = {}
        self._lock = threading.RLock()
        self._proximo_id = 1
        self._seq = 0
        self._na_fila: dict[int, _Tarefa] = {}
        self._cancelados: set[int] = set()
        self._itens_enfileirados: set[tuple[int, str]] = set()
        self._ativos = 0
        self._jobs_ativos: set[int] = set()
        self._progresso_jobs: dict[int, dict] = {}
        self._ultimo_envio_progresso: dict[int, float] = {}
        self._agendados = 0
        self._falhas_seguidas = 0

        self._parando = threading.Event()
        self._liberado = threading.Event()
        self._liberado.set()
        self._ocioso = threading.Event()
        self._ocioso.set()

        self._estado = EstadoFila.PARADA
        self.motivo_pausa = ""

    @property
    def _workers(self) -> list[threading.Thread]:
        with self._lock:
            return [w for ws in self._workers_por_projeto.values() for w in ws]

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

    def _garantir_workers(self, projeto_id: int) -> None:
        with self._lock:
            if self._parando.is_set() or self._estado is not EstadoFila.RODANDO:
                return

            with self._Sessao() as sessao:
                concorrencia = carregar_settings(sessao).concorrencia

            if projeto_id not in self._pendentes_por_projeto:
                self._pendentes_por_projeto[projeto_id] = queue.PriorityQueue()

            workers = self._workers_por_projeto.setdefault(projeto_id, [])
            workers[:] = [w for w in workers if w.is_alive()]

            precisa = concorrencia - len(workers)
            for _ in range(precisa):
                worker_num = len(workers)
                t = threading.Thread(
                    target=self._rodar_projeto,
                    args=(projeto_id,),
                    name=f"vtower-worker-p{projeto_id}-{worker_num}",
                    daemon=True,
                )
                t.start()
                workers.append(t)

    def iniciar(self) -> None:
        with self._lock:
            self._parando.clear()
            if self._estado is not EstadoFila.PAUSADA:
                self._liberado.set()
                self._mudar_estado(EstadoFila.RODANDO)
            for proj_id in list(self._pendentes_por_projeto.keys()):
                self._garantir_workers(proj_id)

    def parar(self, timeout: float = 30) -> None:
        with self._lock:
            self._parando.set()
            self._liberado.set()
            todos_workers: list[threading.Thread] = []
            for proj_id, workers in list(self._workers_por_projeto.items()):
                q = self._pendentes_por_projeto.get(proj_id)
                if q:
                    for _ in workers:
                        q.put((_PRIORIDADE_PARADA, 0, None))
                todos_workers.extend(workers)
            self._workers_por_projeto.clear()

        for t in todos_workers:
            t.join(timeout=timeout)

        self._mudar_estado(EstadoFila.PARADA)

    # ------------------------------------------------------------- pausa

    def pausar(self, motivo: str) -> None:
        self._liberado.clear()
        self._mudar_estado(EstadoFila.PAUSADA, motivo)

    def retomar(self) -> None:
        self._liberado.set()
        self._mudar_estado(EstadoFila.RODANDO)
        with self._lock:
            for proj_id in list(self._pendentes_por_projeto.keys()):
                self._garantir_workers(proj_id)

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
            self._seq += 1
            ordem = self._seq

            if projeto_id not in self._pendentes_por_projeto:
                self._pendentes_por_projeto[projeto_id] = queue.PriorityQueue()
            fila_proj = self._pendentes_por_projeto[projeto_id]

        self._ocioso.clear()
        # A sequencia e so desempate: garante FIFO dentro da mesma prioridade
        # e evita que a PriorityQueue tente comparar dois _Tarefa.
        fila_proj.put((_PRIORIDADE[tipo], ordem, tarefa))
        self._garantir_workers(projeto_id)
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

            settings = carregar_settings(sessao)
            alvos: list[tuple[int, str, str]] = []
            for modulo in projeto.modules:
                for item in modulo.items:
                    if item.removida_na_origem:
                        continue
                    if item.estado in (Estado.PENDING, Estado.FAILED):
                        alvos.append((item.id, DOWNLOAD, item.titulo))
                    elif item.estado is Estado.DOWNLOADED and bool(settings.rclone_remote):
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
                    "ativo": t.id in self._jobs_ativos,
                    "progresso": self._progresso_jobs.get(t.id),
                }
                for t in self._na_fila.values()
                if t.id not in self._cancelados
            ]

    def aguardar_ocioso(self, timeout: float) -> bool:
        return self._ocioso.wait(timeout=timeout)

    def _talvez_ocioso(self) -> None:
        with self._lock:
            vazio = not self._na_fila and self._ativos == 0 and self._agendados == 0
        if vazio:
            self._ocioso.set()

    def _agendar(self, atraso: float, item_id: int, tipo: str, titulo: str, proj: int) -> None:
        """Reenfileira depois do backoff, sem deixar a fila parecer ociosa no meio."""
        with self._lock:
            self._agendados += 1

        def disparar() -> None:
            try:
                self._registrar(item_id, tipo, titulo, proj)
            finally:
                with self._lock:
                    self._agendados -= 1
                self._talvez_ocioso()

        if atraso <= 0:
            disparar()
            return
        threading.Timer(atraso, disparar).start()

    # ------------------------------------------------------------- execucao

    def _rodar_projeto(self, projeto_id: int) -> None:
        while not self._parando.is_set():
            with self._lock:
                q = self._pendentes_por_projeto.get(projeto_id)
            if q is None:
                return

            _prioridade, _ordem, tarefa = q.get()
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
                self._jobs_ativos.add(tarefa.id)

            seguimento = None
            try:
                seguimento = self._executar(tarefa)
            except Exception as exc:
                print(f"[vTower Worker Erro] Tarefa {tarefa.item_id} ({tarefa.titulo}): {exc}")
                seguimento = self._tratar_falha(tarefa, FailureKind.UNKNOWN, str(exc))
            finally:
                with self._lock:
                    self._ativos -= 1
                    self._jobs_ativos.discard(tarefa.id)
                    self._progresso_jobs.pop(tarefa.id, None)
                    self._ultimo_envio_progresso.pop(tarefa.id, None)
                    self._na_fila.pop(tarefa.id, None)
                    self._itens_enfileirados.discard((tarefa.item_id, tarefa.tipo))
                    if seguimento is not None:
                        # Reserva a vaga antes de liberar o lock, para a fila
                        # nao parecer ociosa entre a limpeza e o reenfileiramento.
                        self._agendados += 1

            # Fora do lock e DEPOIS da limpeza: se registrassemos aqui dentro,
            # a chave (item_id, tipo) ainda estaria ocupada e o reenfileiramento
            # seria silenciosamente descartado.
            if seguimento is not None:
                tipo, atraso = seguimento
                with self._lock:
                    self._agendados -= 1
                self._agendar(atraso, tarefa.item_id, tipo, tarefa.titulo, tarefa.projeto_id)

            self._talvez_ocioso()

    def _executar(self, tarefa: _Tarefa) -> tuple[str, float] | None:
        """Devolve (tipo, atraso) do que deve ser reenfileirado, ou None."""
        with self._Sessao() as sessao:
            settings = carregar_settings(sessao)
            item = sessao.get(Item, tarefa.item_id)
            if item is None:
                return

            if item.estado is Estado.FAILED:
                item.estado = Estado.PENDING
                sessao.commit()

            self._publicar_estado(item, "iniciado")

            def _progresso_callback(p: Progresso) -> None:
                now = time.monotonic()
                dados_prog = {
                    "fracao": p.fracao,
                    "baixados": p.baixados,
                    "total": p.total,
                    "velocidade": p.velocidade_bps,
                    "eta": p.eta_s,
                    "fragment_index": p.fragment_index,
                    "fragment_count": p.fragment_count,
                }
                with self._lock:
                    self._progresso_jobs[tarefa.id] = dados_prog
                    ultimo = self._ultimo_envio_progresso.get(tarefa.id, 0.0)
                    deve_enviar = (now - ultimo) >= 0.25 or p.fracao >= 0.99

                if deve_enviar:
                    with self._lock:
                        self._ultimo_envio_progresso[tarefa.id] = now
                    self._broker.publicar(
                        Evento(
                            "job.progresso",
                            {
                                "job_id": tarefa.id,
                                "item_id": tarefa.item_id,
                                **dados_prog,
                            },
                        )
                    )

            try:
                if tarefa.tipo == DOWNLOAD:
                    cookies = (
                        self._credenciais.obter(tarefa.projeto_id)
                        if self._credenciais is not None
                        else None
                    )
                    self._baixar(
                        sessao,
                        item,
                        settings,
                        cookies=cookies,
                        on_progress=_progresso_callback,
                    )
                else:
                    self._subir(sessao, item, settings)
            except (FalhaDownload, FalhaUpload) as falha:
                sessao.commit()
                return self._tratar_falha(tarefa, falha.kind, str(falha))

            sessao.commit()
            self._falhas_seguidas = 0
            self._publicar_estado(item, "concluido")
            proximo = (
                tarefa.tipo == DOWNLOAD
                and item.estado is Estado.DOWNLOADED
                and bool(settings.rclone_remote)
            )

        # Pipeline por item: o upload sai logo apos o download daquela aula,
        # em vez de esperar o curso inteiro.
        return (UPLOAD, 0.0) if proximo else None

    def _publicar_estado(self, item: Item, fase: str) -> None:
        self._broker.publicar(
            Evento(
                "item.estado",
                {"item_id": item.id, "estado": str(item.estado), "fase": fase},
            )
        )

    def _tratar_falha(
        self, tarefa: _Tarefa, kind: FailureKind, mensagem: str
    ) -> tuple[str, float] | None:
        self._broker.publicar(
            Evento(
                "item.falhou",
                {"item_id": tarefa.item_id, "kind": str(kind), "mensagem": mensagem},
            )
        )

        if kind is FailureKind.DISK:
            self.pausar("disco cheio — libere espaco e retome")
            return None

        if kind is FailureKind.AUTH:
            self._marcar_reautenticar(tarefa.projeto_id)
            return None

        # Falha atras de falha significa que o problema nao e da aula: e da
        # origem. Insistir so produz uma enxurrada de erro identico — foi o
        # que aconteceu com 273 aulas de um curso da Hotmart.
        self._falhas_seguidas += 1
        if self._falhas_seguidas >= MAX_FALHAS_SEGUIDAS:
            self.pausar(
                f"{self._falhas_seguidas} falhas seguidas ({kind}) — a origem parece "
                f"nao servir para baixar. Ultima mensagem: {mensagem[:120]}"
            )
            return None

        with self._Sessao() as sessao:
            item = sessao.get(Item, tarefa.item_id)
            tentativas = item.tentativas if item else 99

        if not deve_retentar(kind, tentativas):
            return None
        return (tarefa.tipo, self._backoff(tentativas))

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
