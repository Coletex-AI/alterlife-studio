"""Worker assíncrono que implementa o loop da fila usando Playwright CDP, espelhando o sidepanel.js.

Usa os mesmos serviços de domínio que a extensão (production/queue.py). Não liga sozinho: só roda depois de a
pessoa clicar em "Iniciar worker" no estúdio, e só recebe envios de uma fila iniciada para o CDP. Trabalha
sempre no projeto do Flow escolhido para a fila (ou no projeto em que o envio foi feito), nunca na primeira aba.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import logging

from ..config import Settings
from ..domain.flow_queue import (
    AttemptEvent,
    BridgeTask,
    CandidateReport,
    FlowCandidate,
    Heartbeat,
    NextAction,
)
from ..production import bridge as bridge_service
from ..production import queue as flow_queue
from ..storage.database import Database, utc_now
from ..storage.media import MediaStore
from .playwright_bridge import (
    PlaywrightSession,
    _playwright_available,  # noqa: PLC2701
    find_chrome,
    get_flow_pages,
)

log = logging.getLogger(__name__)

PLAYWRIGHT_LINK_ID = "playwright-cdp-worker"
_PLAYWRIGHT_LINK_LABEL = "Playwright CDP Worker"
_PLAYWRIGHT_LINK_ORIGIN = "playwright-cdp://local"

POLL_S = 3.0
SEARCH_S = 5.0
MAX_WAIT_S = 240.0
STABLE_POLLS = 2  # leituras iguais de mídias para considerar estável


def ensure_playwright_link(db: Database) -> str:
    """Garante que o link interno do Playwright existe no banco. Retorna o link_id."""
    now = utc_now()
    with db.transaction() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO bridge_links (id, origin, token_sha256, label, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                PLAYWRIGHT_LINK_ID,
                _PLAYWRIGHT_LINK_ORIGIN,
                hashlib.sha256(b"playwright-internal-no-token").hexdigest(),
                _PLAYWRIGHT_LINK_LABEL,
                now,
            ),
        )
    return PLAYWRIGHT_LINK_ID


def _sniff_mime(data: bytes) -> str:
    """Detecta o MIME type da imagem pelos primeiros bytes."""
    b = data[:12]
    if len(b) >= 2 and b[0] == 0x89 and b[1] == 0x50:
        return "image/png"
    if len(b) >= 2 and b[0] == 0xFF and b[1] == 0xD8:
        return "image/jpeg"
    if len(b) >= 10 and b[0] == 0x52 and b[1] == 0x49 and b[8] == 0x57 and b[9] == 0x45:
        return "image/webp"
    return "application/octet-stream"


def _mime_extension(mime: str) -> str:
    return {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}.get(mime, ".bin")


class PlaywrightWorker:
    """
    Loop da fila de imagens no Flow via Playwright (sem extensão).

    Cria um pseudo-link_id interno ("playwright-cdp-worker") e chama os mesmos serviços
    que a extensão usa. Roda enquanto a fila estiver "running".
    """

    POLL_S = POLL_S
    SEARCH_S = SEARCH_S
    MAX_WAIT_S = MAX_WAIT_S
    STABLE_POLLS = STABLE_POLLS

    def __init__(self, db: Database, store: MediaStore, settings: Settings, actor: str) -> None:
        self._db = db
        self._store = store
        self._settings = settings
        self._actor = actor
        self._link_id: str | None = None

    def _ensure_link(self) -> str:
        if self._link_id is None:
            self._link_id = ensure_playwright_link(self._db)
        return self._link_id

    async def run_once(self) -> None:
        """Uma rodada: batimento + próxima ação. Chamado periodicamente."""
        link_id = self._ensure_link()
        session = PlaywrightSession()
        try:
            try:
                await session.connect()
            except RuntimeError:
                # Chrome indisponível: heartbeat negativo e encerrar
                self._do_heartbeat(link_id, flow_open=False, project_id=None)
                return

            # Só conta como aberto o projeto que a fila escolheu (ou o do envio a procurar); outras abas não servem.
            target = await asyncio.get_event_loop().run_in_executor(
                None, lambda: flow_queue.target_project(self._db, link_id)
            )
            pages = await get_flow_pages()
            open_ids = {p.get("project_id") for p in pages}
            project_id = target if target and target in open_ids else None
            self._do_heartbeat(link_id, flow_open=project_id is not None, project_id=project_id)

            if project_id is None:
                log.debug("PlaywrightWorker: o projeto do Flow da fila (%s) não está aberto.", target)
                return

            # Pergunta ao domínio qual é a próxima ação
            next_action: NextAction = await asyncio.get_event_loop().run_in_executor(
                None, lambda: flow_queue.next_action(self._db, self._store, link_id)
            )

            if next_action.action == "wait":
                return
            if next_action.task is None:
                return

            if next_action.action == "send":
                await self.send(next_action.task, session)
            elif next_action.action == "verify":
                await self.search(next_action.task, session, failures_before=None)
        finally:
            await session.close()

    def _do_heartbeat(self, link_id: str, *, flow_open: bool, project_id: str | None) -> None:
        """Registra batimento no banco (sem HTTP)."""
        hb = Heartbeat(
            flow_open=flow_open,
            flow_project=project_id,
            extension_version="playwright-cdp",
        )
        try:
            bridge_service.heartbeat(self._db, link_id, hb)
        except Exception as exc:
            log.debug("PlaywrightWorker: falha no heartbeat: %s", exc)

    async def _record_event(self, task: BridgeTask, state: str, **extra: object) -> dict:
        """Registra evento no domínio (thread-safe via executor)."""
        event = AttemptEvent(state=state, **extra)  # type: ignore[arg-type]
        try:
            result = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: flow_queue.record_event(self._db, self._store, self._link_id or PLAYWRIGHT_LINK_ID, task.attempt_id, event),
            )
            return result.model_dump(mode="json")
        except Exception as exc:
            log.warning("PlaywrightWorker: falha ao registrar evento '%s': %s", state, exc)
            return {"ok": False, "abort": True, "message": str(exc)}

    async def send(self, task: BridgeTask, session: PlaywrightSession) -> None:
        """Executa o fluxo completo de uma tentativa: prepare → confirm → submit → buscar."""
        log.info("PlaywrightWorker: enviando %s", task.file_stem)

        # 1. attaching
        ev = await self._record_event(task, "attaching")
        if not ev.get("ok"):
            return

        # 2. Baixar referências do banco e converter para data URLs
        refs: list[dict] = []
        for ref in task.references:
            try:
                raw, mime = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda r=ref: flow_queue.reference_file(
                        self._db, self._store, self._link_id or PLAYWRIGHT_LINK_ID, task.attempt_id, r.index
                    ),
                )
            except Exception as exc:
                await self._record_event(task, "error", message=f'Referência "{ref.entity_name}": {exc}')
                return
            actual_sha = hashlib.sha256(raw).hexdigest()
            if actual_sha != ref.sha256:
                await self._record_event(
                    task, "error",
                    message=f'A referência "{ref.entity_name}" chegou diferente da aprovada.',
                )
                return
            ext = _mime_extension(mime)
            name = f"AL-{task.item_code}-ref{ref.index + 1}{ext}"
            data_url = f"data:{mime};base64,{base64.b64encode(raw).decode()}"
            refs.append({"index": ref.index, "sha256": ref.sha256, "name": name, "data_url": data_url})

        # 3. AL_PREPARE — sempre no projeto escolhido para a fila (o domínio recusa o envio em outro).
        project_id = task.required_flow_project or ""
        if not project_id:
            await self._record_event(task, "error", message="A fila não tem projeto do Flow escolhido.")
            return

        prep = await session.prepare(project_id, task.text, refs)
        if not prep.get("ok"):
            await self._record_event(
                task, "error",
                message=prep.get("error") or "Não consegui preparar a caixa do prompt.",
            )
            return

        # 4. ready_to_send (confirma o que foi anexado)
        ev = await self._record_event(task, "ready_to_send", attached=prep.get("attached", []))
        if not ev.get("ok") or ev.get("abort"):
            return

        # 5. Linha de base (mídias antes do envio)
        try:
            media_before = await session.list_media(project_id)
            baseline = [m["name"] for m in media_before]
        except Exception as exc:
            await self._record_event(
                task, "error",
                message=f"Não consegui ler as mídias do projeto do Flow: {exc}",
            )
            return

        failures_before = (await session.count_failures(project_id)).get("count", 0)

        # 6. sending (notifica ANTES de clicar — daqui em diante pode gastar crédito)
        ev = await self._record_event(
            task, "sending",
            flow_project=project_id,
            baseline=baseline,
        )
        if not ev.get("ok") or ev.get("abort"):
            return

        # 7. AL_SUBMIT — clicar em Criar
        result = await session.submit(project_id, task.text)
        if not result.get("ok"):
            await self._record_event(
                task, "error",
                message=(
                    "O clique em Criar não aconteceu: "
                    + (result.get("error") or "sem detalhe")
                    + " Confira o Flow antes de pedir outra tentativa."
                ),
            )
            return
        if result.get("confirmed"):
            await self._record_event(task, "sent")

        # 8. Loop de busca
        updated_task = BridgeTask(
            **{**task.model_dump(mode="json"), "baseline": baseline, "flow_project": project_id}
        )
        await self.search(updated_task, session, failures_before=failures_before)

    async def search(self, task: BridgeTask, session: PlaywrightSession, failures_before: int | None) -> None:
        """Loop de busca de resultado após o envio."""
        project_id = task.flow_project or task.required_flow_project or ""
        if not project_id:
            log.warning("PlaywrightWorker: project_id desconhecido para busca de resultado.")
            return

        baseline_set = set(task.baseline or [])
        deadline = asyncio.get_event_loop().time() + self.MAX_WAIT_S
        previous: list[str] | None = None
        stable_count = 0

        while True:
            await asyncio.sleep(self.SEARCH_S)
            now = asyncio.get_event_loop().time()
            final = now >= deadline

            try:
                media_list = await session.list_media(project_id)
            except Exception as exc:
                if final:
                    await self._record_event(
                        task, "uncertain",
                        message=f"Não consegui ler o projeto do Flow: {exc}",
                    )
                    return
                continue

            # Verificar falhas
            new_names = [m["name"] for m in media_list if m["name"] not in baseline_set]
            if not new_names and failures_before is not None:
                failures = await session.count_failures(project_id)
                if (failures.get("count") or 0) > failures_before:
                    await self._record_event(
                        task, "failed",
                        message=failures.get("reason") or "o Flow mostrou falha no pedido",
                    )
                    return

            # Verificar estabilidade
            if previous is not None and sorted(new_names) == sorted(previous):
                stable_count += 1
            else:
                stable_count = 0
            previous = new_names

            if stable_count >= self.STABLE_POLLS or final:
                candidates = [
                    FlowCandidate(
                        name=m["name"],
                        kind=m["kind"],
                        prompt=m["prompt"],
                        create_time=m.get("create_time"),
                        workflow_id=m.get("workflow_id"),
                    )
                    for m in media_list
                ]
                report = CandidateReport(candidates=candidates, final=final)
                try:
                    decision = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: flow_queue.report_candidates(
                            self._db, self._link_id or PLAYWRIGHT_LINK_ID, task.attempt_id, report
                        ),
                    )
                except Exception as exc:
                    log.warning("PlaywrightWorker: erro ao reportar candidatos: %s", exc)
                    if final:
                        return
                    stable_count = 0
                    continue

                if decision.decision in ("download", "ambiguous"):
                    await self._retrieve(task, session, project_id, decision)
                    return
                if decision.decision == "uncertain":
                    log.info("PlaywrightWorker: %s — incerto.", task.file_stem)
                    return
                # "wait" → continuar esperando
                stable_count = 0

            if final:
                return

    async def _retrieve(
        self, task: BridgeTask, session: PlaywrightSession, project_id: str, decision: object
    ) -> None:
        """Baixa cada mídia atribuída e entrega ao estúdio."""
        link_id = self._link_id or PLAYWRIGHT_LINK_ID
        names: list[str] = getattr(decision, "names", [])
        for media_name in names:
            try:
                raw = await session.fetch_image(project_id, media_name)
            except RuntimeError as exc:
                log.warning("PlaywrightWorker: não consegui baixar %s: %s", media_name, exc)
                continue
            try:
                await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda mn=media_name, r=raw: flow_queue.deliver_file(
                        self._db, self._store, self._settings, link_id, task.attempt_id, mn, r
                    ),
                )
            except Exception as exc:
                log.warning("PlaywrightWorker: estúdio recusou o arquivo %s: %s", media_name, exc)
                return

        try:
            final = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: flow_queue.finish_attempt(self._db, link_id, task.attempt_id),
            )
            log.info("PlaywrightWorker: %s → %s", task.file_stem, final.state)
        except Exception as exc:
            log.warning("PlaywrightWorker: erro ao finalizar tentativa: %s", exc)


class PlaywrightManager:
    """
    Gerenciador de ciclo de vida do PlaywrightWorker.
    Roda run_once() a cada POLL_S segundos enquanto o app estiver vivo.
    """

    def __init__(self, db: Database, store: MediaStore, settings: Settings, actor: str) -> None:
        self._worker = PlaywrightWorker(db, store, settings, actor)
        self._running = False

    async def run_forever(self) -> None:
        """Loop principal: chama run_once() periodicamente sem bloquear o event loop."""
        self._running = True
        while self._running:
            try:
                await self._worker.run_once()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                log.warning("PlaywrightManager: erro na rodada: %s", exc)
            try:
                await asyncio.sleep(POLL_S)
            except asyncio.CancelledError:
                break

    @property
    def worker(self) -> PlaywrightWorker:
        return self._worker
