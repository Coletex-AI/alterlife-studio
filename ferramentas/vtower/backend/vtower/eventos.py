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
