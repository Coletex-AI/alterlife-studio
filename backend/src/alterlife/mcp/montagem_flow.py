"""M01: montagem e revisão local de resultados; decisões de cena/corte só com delegação de montagem (P36/P45)."""

from __future__ import annotations

import hashlib
import json
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import Image, MCPServer
from pydantic import Field

from .. import autonomy
from ..config import Settings
from ..domain.assembly import BlockDecisionIn, ClipEditIn, FinalExportRequest, PreviewRequest
from ..domain.asset_prompts import AssetExportCreate
from ..domain.errors import DomainError, InvalidOperation
from ..domain.production import FlowExportCreate, IdentityCharacter, ResultReviewProposal
from ..library import asset_prompts
from ..media.compat import frame_file
from ..media.probe import find_ffmpeg, probe_media
from ..production import asset_queue, continuation_media, flow, identity, video_review
from ..storage.database import Database
from ..storage.media import MediaStore
from ..timeline import final_export, outputs
from ..timeline import service as timeline
from .edicao_influencer import REQUEST, AgentName
from .server import DATA_NOTE, MAX_FRAME_BYTES, PROPOSE, READ_ONLY, _actor, _dump, _fail


def _delegated(delegation_id: str | None) -> str:
    if not delegation_id:
        raise _fail(autonomy.DelegationDenied(
            "Decisão de montagem exige delegação válida de Coletex (tipo montagem; veja get_my_delegations). "
            "Sem ela, nada foi gravado: deixe a escolha para Coletex na Montagem."
        ))
    return delegation_id


def register_montagem_flow(server: MCPServer, settings: Settings, db: Database, store: MediaStore) -> None:
    # Evidência desta sessão: nunca aceitar ids/instantes apenas declarados pelo agente.
    viewed: dict[str, dict[str, Any]] = {}

    @server.tool(
        title="Decidir cena com delegação",
        annotations=PROPOSE,
        description="Grava decisão editorial por cena (actor_kind=agent) só com delegação válida de montagem; sem ela, recusa. Mesmos conflitos/hash da REST e auditoria de decide_with_delegation (Coletex pode desfazer). Não aprova resultado nem marca final.",
    )
    def propose_assembly_block(
        project_id: str, block_id: str, agent: AgentName, request: BlockDecisionIn,
        delegation_id: str | None = None,
    ) -> dict[str, Any]:
        try:
            body = autonomy.AgentDecision(
                project_id=project_id, delegation_id=_delegated(delegation_id), decision_type="montagem",
                subject_id=block_id, payload=request.model_dump(exclude={"note"}),
                note=request.note or "Decisão de montagem por cena.",
            )
            result = autonomy.decide(db, store, body, agent)
        except DomainError as exc:
            raise _fail(exc) from exc
        result.pop("before_json", None)
        result.pop("after_json", None)
        return {"decision": result, "timeline": _dump(timeline.get_timeline(db, store, project_id))}

    @server.tool(
        title="Gravar corte e volume com delegação",
        annotations=PROPOSE,
        description="Grava set/restore do corte e ganho por cena como agente, só com delegação válida de montagem; sem ela, recusa. Em set exige a impressão de check_clip_edit, riscos confirmados e revisão atual. Desfaz-se na Montagem. Não marca final.",
    )
    def propose_clip_edit(
        project_id: str, block_id: str, agent: AgentName, request: ClipEditIn,
        delegation_id: str | None = None,
    ) -> dict[str, Any]:
        try:
            return _dump(
                autonomy.decide_clip_edit(
                    db, store, settings, project_id, _delegated(delegation_id), block_id, request, agent
                )
            )
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Pedir prévia da montagem",
        annotations=REQUEST,
        description="Põe a prévia MP4 local na fila do Estúdio; get_job acompanha, get_assembly traz a saída. Não gera no Flow nem aprova.",
    )
    def start_assembly_preview(project_id: str, agent: AgentName, request: PreviewRequest) -> dict[str, Any]:
        try:
            return _dump(outputs.start_preview(db, store, project_id, _actor(agent), request))
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Pedir MP4 final da montagem",
        annotations=REQUEST,
        description="Exporta localmente o snapshot atual já marcado final POR PESSOA. Não marca final: sem aprovação humana, recusa. get_job acompanha e get_assembly traz arquivo/validade.",
    )
    def start_assembly_final_mp4(
        project_id: str, agent: AgentName, request: FinalExportRequest
    ) -> dict[str, Any]:
        try:
            eligible = outputs.export_eligibility(db, store, project_id, request.audio_mode)
            if eligible.ok:
                with db.read() as conn:
                    row = conn.execute(
                        "SELECT manifest_json FROM assembly_outputs WHERE id = ?", (eligible.final_id,)
                    ).fetchone()
                if json.loads(row["manifest_json"]).get("actor_kind") != "human":
                    raise InvalidOperation(
                        "A marcação final precisa ser da pessoa; confira na Montagem.",
                        code="human_final_required",
                    )
            return _dump(
                final_export.start_final_export(db, store, project_id, _actor(agent), "agent", request)
            )
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Listar resultados do Flow",
        annotations=READ_ONLY,
        description="Resultados locais de projeto, cena ou fila exata, com revisão técnica/audiovisual e propostas. Fila traz tentativas/opções, inclusive não recuperadas. Não consulta o Flow.",
    )
    def list_flow_results(
        project_id: str, block_id: str | None = None, run_id: str | None = None,
        review_target_id: str | None = None, review_source: Literal["scene", "assembly"] = "scene",
        transcribe: bool = False,
    ) -> dict[str, Any]:
        try:
            results = flow.list_results(db, project_id)
            images = asset_prompts.list_asset_results(db, store, project_id)
            run = asset_queue.get_run(db, run_id) if run_id else None
            if run and run.project_id != project_id:
                raise InvalidOperation("Fila de outro projeto.", code="wrong_project")
            if block_id:
                ws = timeline.get_timeline(db, store, project_id)
                if not any(c.block_id == block_id for c in ws.clips):
                    raise InvalidOperation("Cena não encontrada neste projeto.", code="unknown_block")
                results = [r for r in results if r.block_id == block_id]
                images = []
            if run:
                ids = {r.result_id for i in run.items for a in i.attempts for r in a.results if r.result_id}
                results = [r for r in results if r.id in ids]
                images = [r for r in images if r.id in ids]
            review_context = None
            if review_target_id:
                review_context = video_review.context(settings, db, store, review_target_id, review_source, transcribe=transcribe)
                if review_context["project_id"] != project_id:
                    raise InvalidOperation("Vídeo de outro projeto.", code="wrong_project")
            return {
                "results": [
                    {**_dump(r), "source": "scene", "proposals": flow.result_review_proposals(db, r.id)}
                    for r in results
                ],
                "asset_results": [
                    {
                        **_dump(r),
                        "source": "library",
                        "proposals": flow.result_review_proposals(db, r.id, source="library"),
                    }
                    for r in images
                ],
                "run": _dump(run) if run else None,
                "assembly_results": [
                    {**_dump(o), "source": "assembly", "revision": 1,
                     "proposals": flow.result_review_proposals(db, o.id, source="assembly")}
                    for o in timeline.get_timeline(db, store, project_id).outputs
                    if not block_id and not run_id and o.kind in ("preview", "final_mp4", "segment_final_mp4") and o.sha256
                ],
                "review_context": review_context,
                "note": DATA_NOTE,
            }
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Receber quadro de resultado do Flow",
        annotations=READ_ONLY,
        structured_output=False,
        description="Recebe imagem gerada ou quadro de vídeo local em time_us, com SHA/revisão/proveniência e referências de identidade. Evidência só desta sessão; não aprova.",
    )
    def get_flow_result_frame(
        result_id: str,
        time_us: Annotated[int, Field(ge=0)] = 0,
        source: Literal["scene", "library", "assembly"] = "scene",
    ) -> list[Any]:
        try:
            if source == "scene":
                result = flow.get_result(db, result_id)
                path, mime = flow.result_file(db, store, result_id)
                revision, sha, size = result.revision, result.sha256, result.size_bytes
                media_kind, duration_us = result.media_kind, result.duration_us
                sheet = _dump(identity.identity_sheet(db, result_id))
                if media_kind == "video":
                    # A folha da UI só exige conferência de identidade para imagens; vídeo também precisa do elenco.
                    with db.read() as conn:
                        item = flow._item(conn, result.export_id, result.item_code)
                        exported = identity._export_item(conn, result.export_id, result.item_code)
                        sheet["characters"] = [
                            _dump(IdentityCharacter(entity_id=c.entity_id, entity_name=c.entity_name,
                                  variant_name=c.variant_name, references=identity.references_for(conn, c, exported)))
                            for c in identity.characters_of(conn, item)
                        ]
            elif source == "assembly":
                with db.read() as conn:
                    row = flow._review_result(conn, result_id, source)
                path, mime, _ = outputs.output_file(db, store, result_id)
                revision, sha, size = 1, row["sha256"], row["size_bytes"]
                media_kind, duration_us = "video", probe_media(path, settings).duration_us
                sheet = {"references": [], "note": "Referências aprovadas: list_references do projeto."}
                result = timeline.output_view(row)
            else:
                result = asset_prompts.get_asset_result(db, store, result_id)
                if result.reference_revision is None:
                    raise InvalidOperation("Imagem retirada da Biblioteca.", code="reference_removed")
                path, mime = frame_file(db, store, result.asset_id)
                revision, sha, size = (
                    result.reference_revision,
                    result.stages.received.sha256,
                    path.stat().st_size,
                )
                media_kind, duration_us = "image", None
                sheet = {
                    "entity_id": result.entity_id,
                    "variant_id": result.variant_id,
                    "asset_id": result.asset_id,
                    "references": [
                        r.model_dump(mode="json") for r in result.stages.received.requested.references
                    ],
                }
            # Conferir os mesmos bytes usados na extração; cópia privada elimina troca entre hash e FFmpeg.
            from ..timeline.file_integrity import verified_copy

            copy = verified_copy(path, size, sha, settings.data_dir / "tmp" / "resultados-mcp")
            try:
                if media_kind == "video":
                    if duration_us is None or time_us >= duration_us:
                        raise InvalidOperation("Instante fora do vídeo.", code="frame_out_of_range")
                    ffmpeg = find_ffmpeg(settings)
                    if not ffmpeg:
                        raise InvalidOperation("FFmpeg não encontrado.", code="ffmpeg_unavailable")
                    data, fmt = continuation_media.extract_png(ffmpeg, copy, time_us), "png"
                else:
                    if time_us != 0:
                        raise InvalidOperation("Imagem parada só tem instante 0.", code="frame_out_of_range")
                    if copy.stat().st_size > MAX_FRAME_BYTES:
                        raise InvalidOperation("Imagem grande demais para MCP.", code="frame_too_large")
                    data = copy.read_bytes()
                    fmt = {"image/jpeg": "jpeg", "image/png": "png", "image/webp": "webp"}[mime]
            finally:
                copy.unlink(missing_ok=True)
            if len(data) > MAX_FRAME_BYTES:
                raise InvalidOperation("Quadro grande demais para MCP.", code="frame_too_large")
            frame_sha = hashlib.sha256(data).hexdigest()
            evidence_id = f"{source}:{result.id}:{revision}:{time_us}:{frame_sha}"
            evidence = {
                "evidence_id": evidence_id,
                "source": source,
                "result_id": result.id,
                "project_id": result.project_id,
                "result_revision": revision,
                "result_sha256": sha,
                "time_us": time_us,
                "frame_sha256": frame_sha,
            }
            viewed[evidence_id] = evidence
            return [
                Image(data=data, format=fmt),
                json.dumps({**evidence, "identity": sheet, "note": DATA_NOTE}, ensure_ascii=False),
            ]
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Propor parecer sobre resultado",
        annotations=PROPOSE,
        description="Parecer verificável (P56: advisory, apontamentos com segundo/quadro/categoria/confiança). Exige quadros desta sessão. Não aprova, rejeita, refaz nem envia.",
    )
    def propose_flow_result_review(
        result_id: str,
        agent: AgentName,
        request: ResultReviewProposal,
        source: Literal["scene", "library", "assembly"] = "scene",
    ) -> dict[str, Any]:
        try:
            evidence = []
            for key in request.frames_viewed:
                item = viewed.get(key)
                if not item or item["result_id"] != result_id or item["source"] != source:
                    raise InvalidOperation(
                        "Receba os quadros deste resultado nesta sessão.", code="frame_not_received"
                    )
                evidence.append(item)
            return flow.propose_result_review(db, result_id, request, _actor(agent), evidence, source=source)
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Montar pacote de cenas do Flow",
        annotations=PROPOSE,
        description="Mesmo serviço REST flow/exports: só prompts/referências aprovados. Cria ZIP local; não cria/inicia fila, não envia nem gasta.",
    )
    def create_flow_package(project_id: str, agent: AgentName, request: FlowExportCreate) -> dict[str, Any]:
        try:
            return _dump(flow.create_flow_export(db, store, project_id, request, _actor(agent), "agent"))
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Montar pacote da Biblioteca para Flow",
        annotations=PROPOSE,
        description="Mesmo serviço REST asset-exports: ZIP de imagens da Biblioteca a partir das fichas aprovadas. Não cria/inicia fila, não envia nem gasta.",
    )
    def create_flow_asset_package(
        project_id: str, agent: AgentName, request: AssetExportCreate
    ) -> dict[str, Any]:
        try:
            return _dump(asset_prompts.create_asset_export(db, store, project_id, request, _actor(agent)))
        except DomainError as exc:
            raise _fail(exc) from exc
