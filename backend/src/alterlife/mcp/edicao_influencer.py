"""Ferramentas MCP da Edição profissional (F2-27) e do Influencer (F2-26) — F2-28.

Mesmas regras do resto do servidor: camada fina sobre os serviços; o agente se identifica (``agent``) e o que ele
grava fica com o nome dele no histórico. Ele pode gravar revisões do plano de edição, pedir o MP4 editado (a tarefa
roda no estúdio aberto, como as outras), registrar a conferência dos 7 itens e criar rascunhos do Influencer.
Não pode: marcar ou desfazer “pronto para postar” (revisor: Claude ou Coletex), decidir ficha de influencer, alterar
ou conferir movimento, nem enviar nada. Movimento só entra de uma pasta autorizada (``[importacao] movimentos_mcp``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field, ValidationError

from ..config import Settings
from ..domain.editing import EditPlan, EditPlanSave, EditRenderRequest, EditReviewIn, ReviewItemIn
from ..domain.errors import DomainError, NotFound
from ..domain.influencer import (
    InfluencerFields,
    InfluencerLook,
    MotionKind,
    PostWrite,
    ProfileSave,
    Rights,
    Route,
    SourceRef,
)
from ..editing import service as editing
from ..influencer import motions as influencer_motions
from ..influencer import posts as influencer_posts
from ..influencer import profiles as influencer_profiles
from ..storage.database import Database
from ..storage.media import MediaStore
from .inputs import EditPlanChanges
from .server import DATA_NOTE, PROPOSE, READ_ONLY, _actor, _dump, _fail

AgentName = Annotated[
    str, Field(min_length=1, max_length=80, description="Seu nome, ex.: Gemini (operador).")
]
REQUEST = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False)
RENDER_FILES = ("video", "folha", "folha-inicio", "legendas")
REVIEWER_NOTE = (
    "Marcar “pronto para postar” é do revisor (Claude ou Coletex), na tela Edição ou na instância de agente do "
    "estúdio; aqui não há ferramenta para isso."
)


def _invalid(exc: ValidationError, code: str = "invalid_document") -> ToolError:
    first = exc.errors()[0]
    where = ".".join(str(p) for p in first.get("loc", ()))
    return ToolError(f"[{code}] {where}: {first.get('msg')}")


def _render_summary(r: Any) -> dict[str, Any]:
    return {
        "render_id": r.id, "plan_revision": r.plan_revision, "status": r.status, "status_label": r.status_label,
        "duration_us": r.duration_us, "measures": r.measures, "on_target": r.on_target, "file_ok": r.file_ok,
        "reviewed_by": r.reviewed_by, "created_at": r.created_at,
    }  # fmt: skip


def authorized_motion_file(settings: Settings, raw: str) -> Path:
    """O vídeo pedido, se for um arquivo dentro de uma pasta autorizada para movimentos (links resolvidos)."""
    if not settings.motion_roots:
        raise ToolError(
            "[motion_roots_missing] Nenhuma pasta está autorizada para importar movimentos pelo MCP: Coletex "
            "configura [importacao] movimentos_mcp no alterlife.toml (ou ALTERLIFE_MOTION_ROOTS). Nada foi importado."
        )
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        raise ToolError("[path_not_absolute] Informe o caminho completo do vídeo.")
    try:
        target = candidate.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ToolError("[path_not_found] O arquivo não existe.") from exc
    roots = [root.resolve() for root in settings.motion_roots if root.is_dir()]
    if not any(target.is_relative_to(root) for root in roots):
        raise ToolError(
            "[path_not_authorized] O arquivo não está numa pasta autorizada para movimentos: "
            + "; ".join(str(r) for r in roots or settings.motion_roots)
            + ". Nada foi importado."
        )
    if not target.is_file():
        raise ToolError("[path_not_file] O caminho não é um arquivo.")
    if target.suffix.lower() not in influencer_motions.VIDEO_SUFFIXES:
        raise ToolError(
            "[motion_type] O movimento precisa ser um vídeo ("
            + ", ".join(sorted(influencer_motions.VIDEO_SUFFIXES))
            + ")."
        )
    if target.stat().st_size > influencer_motions.MAX_MOTION_BYTES:
        raise ToolError("[too_large] O vídeo passa do limite de 300 MB do banco de movimentos.")
    return target


def register_editing_and_influencer(
    server: MCPServer, settings: Settings, db: Database, store: MediaStore
) -> None:
    # ------------------------------------------------------------------ edição profissional (F2-27)

    @server.tool(
        title="Ler a edição do episódio",
        description=(
            "Edição profissional (MP4 para o TikTok) de um projeto: o plano de edição mais novo (revisão, plano no "
            "formato do PLANO do editor_pro.py, quem gravou), o histórico de revisões, os MP4 finais de origem "
            "(output_id = fonte_id do plano), as trilhas (id = musica.trilha_id), os MP4 editados (render_id, "
            "medidas, estado), o que impede gerar o plano agora (problems), os 7 itens da revisão, efeitos e limites."
        ),
        annotations=READ_ONLY,
    )
    def get_edit_plan(project_id: str) -> dict[str, Any]:
        try:
            view = editing.editing_view(db, store, project_id)
        except DomainError as exc:
            raise _fail(exc) from exc
        return {
            "project_id": project_id,
            "plan": {**_dump(view.plan), "plan": editing.plan_dump(view.plan.plan)} if view.plan else None,
            "revisions": [
                {
                    "revision": r.revision,
                    "actor": r.actor,
                    "actor_kind": r.actor_kind,
                    "note": r.note,
                    "created_at": r.created_at,
                }
                for r in view.revisions
            ],  # fmt: skip
            "sources": [_dump(s) for s in view.sources],
            "tracks": [_dump(t) for t in view.tracks],
            "renders": [_render_summary(r) for r in view.renders],
            "problems": view.problems,
            "review_items": [
                {"key": i.key, "title": i.title, "description": i.description} for i in view.review_items
            ],
            "sfx": view.sfx,
            "limits": view.limits,
            "reviewer": REVIEWER_NOTE,
            "note": DATA_NOTE,
        }

    @server.tool(
        title="Ver o rascunho automático do plano",
        description=(
            "Calcula, SEM GRAVAR, o rascunho automático do plano a partir do MP4 final (source_id = output_id de "
            "get_edit_plan; omitido = o mais novo): falas, clarões nas trocas de cenário, etiquetas de nome, gancho da "
            "promessa na tela, zooms e o pacote da revelação, e notes com a origem de cada parte e o que falta "
            "decidir. Para gravá-lo como revisão do plano: propose_edit_draft."
        ),
        annotations=READ_ONLY,
    )
    def get_edit_draft(project_id: str, source_id: str | None = None) -> dict[str, Any]:
        try:
            draft = editing.draft_plan(db, store, project_id, source_id)
        except DomainError as exc:
            raise _fail(exc) from exc
        return {"plan": editing.plan_dump(draft.plan), "notes": draft.notes, "note": DATA_NOTE}

    @server.tool(
        title="Gravar o rascunho automático como plano",
        description=(
            "Calcula o rascunho automático (como get_edit_draft) e o grava como revisão nova do plano de edição, com "
            "o seu nome. expected_revision: a revisão mais nova que você leu em get_edit_plan (0 = ainda não há "
            "plano); se outra entrou depois, nada é gravado. A revisão anterior fica no histórico. Nada é gerado nem "
            "aprovado."
        ),
        annotations=PROPOSE,
    )
    def propose_edit_draft(
        project_id: str,
        agent: AgentName,
        expected_revision: Annotated[int, Field(ge=0)],
        source_id: str | None = None,
        note: Annotated[str | None, Field(max_length=1000)] = None,
    ) -> dict[str, Any]:
        try:
            draft = editing.draft_plan(db, store, project_id, source_id)
            body = EditPlanSave(
                expected_revision=expected_revision, plan=draft.plan,
                note=note or f"Rascunho automático gravado por {agent} via MCP.",
            )  # fmt: skip
            view = editing.save_plan(db, store, project_id, body, _actor(agent), "agent")
        except DomainError as exc:
            raise _fail(exc) from exc
        assert view.plan is not None
        return {
            "revision": view.plan.revision,
            "plan": editing.plan_dump(view.plan.plan),
            "draft_notes": draft.notes,
            "problems": view.problems,
            "result": f"Plano rev. {view.plan.revision} gravado (rascunho automático). Nada foi gerado nem aprovado.",
        }

    @server.tool(
        title="Propor alterações no plano de edição",
        description=(
            "Grava uma revisão nova do plano de edição a partir da mais nova, trocando só as chaves de primeiro nível "
            "que você enviar em changes (null = tira a chave e volta ao padrão). Listas são trocadas inteiras: envie "
            "a lista completa. Chaves: falas [{inicio, fim, texto, alto}] (alto=true sobe a legenda para o terço "
            "superior), destaques [palavras], gancho {texto, fim ≤ 4 s} (\\N = quebra), cta_final {texto, inicio}, "
            "nomes [{t, nome, papel, lado esquerda|direita, dur}], cortes [{t, tipo flash|corte, sfx_db}], batidas "
            "[{t, tipo zoom|zoom_lento|tremor|flash, dur, forca, sfx whoosh|impacto|pop|brilho|boing|riser, sfx_db}] "
            "(zoom ≤ 0,16; tremor ≤ 14 e ≤ 0,6 s), musica {trilha_id, ganho_db, silencios [[início, duração]], "
            "riser_ate}, cor, loudness, barra_progresso, duracao_s, corte_inicio_s, tempo (edicao|master), fonte_id. "
            "Tempos em segundos. expected_revision: a mais nova que você leu (0 = ainda não há plano: changes precisa "
            "ser o plano inteiro). Se outra revisão entrou depois, nada é gravado. Plano com problema é gravado, mas "
            "não pode ser gerado (veja problems)."
        ),
        annotations=PROPOSE,
    )
    def propose_edit_plan(
        project_id: str,
        agent: AgentName,
        expected_revision: Annotated[int, Field(ge=0)],
        changes: EditPlanChanges,
        note: Annotated[str | None, Field(max_length=1000)] = None,
    ) -> dict[str, Any]:
        changes = changes.model_dump(mode="json", exclude_unset=True)
        if not changes:
            raise ToolError("[no_changes] Nenhuma chave do plano foi enviada.")
        try:
            current = editing.editing_view(db, store, project_id).plan
        except DomainError as exc:
            raise _fail(exc) from exc
        merged = editing.plan_dump(current.plan) if current else {}
        for key, value in changes.items():
            if value is None:
                merged.pop(key, None)
            else:
                merged[key] = value
        try:
            plan = EditPlan.model_validate(merged)
        except ValidationError as exc:
            raise _invalid(exc, "invalid_plan") from exc
        try:
            view = editing.save_plan(
                db, store, project_id,
                EditPlanSave(expected_revision=expected_revision, plan=plan,
                             note=note or f"Alterado por {agent} via MCP: {', '.join(sorted(changes))}."[:1000]),
                _actor(agent), "agent",
            )  # fmt: skip
        except DomainError as exc:
            raise _fail(exc) from exc
        assert view.plan is not None
        return {
            "revision": view.plan.revision,
            "changed": sorted(changes),
            "plan": editing.plan_dump(view.plan.plan),
            "problems": view.problems,
            "result": f"Plano rev. {view.plan.revision} gravado. Nada foi gerado nem aprovado.",
        }

    @server.tool(
        title="Gerar o MP4 editado",
        description=(
            "Põe na fila do estúdio a geração do MP4 editado da revisão do plano que você viu (expected_revision): "
            "FFmpeg local a partir do MP4 final do projeto, sem Flow e sem publicar. Recusa se o plano tem problems "
            "ou mudou. Responde na hora: a tarefa roda no estúdio aberto; acompanhe com get_job(job_id). O id do MP4 "
            "editado é o mesmo da tarefa (render_id): quando ela terminar, leia com get_edit_render. O mesmo plano, "
            "fonte e trilha reaproveitam a tarefa (reused)."
        ),
        annotations=REQUEST,
    )
    def start_edit_render(
        project_id: str, agent: AgentName, expected_revision: Annotated[int, Field(ge=1)]
    ) -> dict[str, Any]:
        try:
            started = editing.start_render(
                db,
                store,
                project_id,
                EditRenderRequest(expected_revision=expected_revision),
                _actor(agent),
                "agent",
            )
        except DomainError as exc:
            raise _fail(exc) from exc
        return {
            "job_id": started.job_id,
            "render_id": started.job_id,
            "reused": started.reused,
            "result": (
                "Tarefa na fila do estúdio (nada publicado). Acompanhe com get_job; depois, get_edit_render traz "
                "as medidas e as folhas."
            ),
        }

    @server.tool(
        title="Ler o MP4 editado",
        description=(
            "Resultado de um MP4 editado (render_id): medidas (I_LUFS, LRA, pico_dBTP) e se estão no alvo (−15 a −13 "
            "LUFS, pico ≤ −1 dBTP), duração, o plano como foi gerado, estado (gerado / pronto para postar), os 7 "
            "itens com as conferências automáticas (5 e 7), o que impede “pronto para postar” e files: os caminhos "
            "locais do vídeo, da folha de 1 quadro/s, da folha 0–3 s e das legendas (ASS). Abra as folhas para "
            "conferir os itens visuais."
        ),
        annotations=READ_ONLY,
    )
    def get_edit_render(render_id: str) -> dict[str, Any]:
        try:
            view = editing.get_render(db, store, render_id)
        except DomainError as exc:
            raise _fail(exc) from exc
        files: dict[str, str | None] = {}
        for which in RENDER_FILES:
            try:
                files[which] = str(editing.render_file(db, store, render_id, which)[0])
            except NotFound:
                files[which] = None
        return {**_dump(view), "files": files, "reviewer": REVIEWER_NOTE, "note": DATA_NOTE}

    @server.tool(
        title="Registrar a conferência dos 7 itens",
        description=(
            "Grava a sua conferência do MP4 editado: items [{key 1–7, ok true (✔) | false (✘) | null, note}] e uma "
            "nota. Itens não enviados ficam como estavam. O item 5 (áudio) e o 7 (duração) não aceitam ✔ se a "
            "conferência automática reprovou. Não marca “pronto para postar”: isso é decisão do revisor (Claude ou "
            "Coletex); um MP4 já marcado como pronto não é alterado por aqui."
        ),
        annotations=PROPOSE,
    )
    def propose_edit_review(
        render_id: str,
        agent: AgentName,
        items: Annotated[list[ReviewItemIn], Field(min_length=1, max_length=7)],
        note: Annotated[str | None, Field(max_length=1000)] = None,
    ) -> dict[str, Any]:
        try:
            body = EditReviewIn.model_validate({"items": items, "note": note})
        except ValidationError as exc:
            raise _invalid(exc) from exc
        try:
            view = editing.review_render(db, store, render_id, body, _actor(agent), "agent", reviewer=False)
        except DomainError as exc:
            raise _fail(exc) from exc
        return {
            "render_id": render_id,
            "status": view.status,
            "review": [_dump(i) for i in view.review],
            "ready_blockers": view.ready_blockers,
            "result": "Conferência gravada com o seu nome. " + REVIEWER_NOTE,
        }

    # ------------------------------------------------------------------ influencer (F2-26)

    @server.tool(
        title="Listar influencers",
        description=(
            "Influencers do projeto (personagens da Biblioteca com ficha de influencer: @, nicho, traço-marca, estado "
            "da ficha, revisão aprovada, se precisa de revisão, posts) e os personagens que ainda podem ganhar ficha."
        ),
        annotations=READ_ONLY,
    )
    def list_influencers(project_id: str) -> dict[str, Any]:
        try:
            return {**_dump(influencer_posts.list_influencers(db, store, project_id)), "note": DATA_NOTE}
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Ler a ficha de influencer",
        description=(
            "Ficha de influencer de um personagem (entity_id): a revisão mais nova, a aprovada, a que vale para os "
            "posts, o histórico, o que mudou nas fontes, o que impede aprovar, as opções da Biblioteca (aparências e "
            "imagens, com estado; veja uma imagem com get_reference_image(asset.id)) e current_sources: envie-as "
            "como vieram em sources_read de propose_influencer_profile."
        ),
        annotations=READ_ONLY,
    )
    def get_influencer_profile(entity_id: str) -> dict[str, Any]:
        try:
            view = influencer_profiles.profile_view(db, store, entity_id)
        except DomainError as exc:
            raise _fail(exc) from exc
        o = view.options
        sources = [
            {"kind": "identidade", "ref_id": entity_id, "revision": o.entity_revision, "state": o.entity_state,
             "decision_id": o.entity_decision_id},
            *[{"kind": "aparencia", "ref_id": v.id, "revision": v.revision, "state": v.state,
               "decision_id": v.decision_id} for v in o.variants],
            *[{"kind": "imagem", "ref_id": r.id, "revision": r.revision, "state": r.state,
               "decision_id": r.decision_id} for r in o.references],
        ]  # fmt: skip
        return {**_dump(view), "current_sources": sources, "note": DATA_NOTE}

    @server.tool(
        title="Propor a ficha de influencer",
        description=(
            "Grava uma revisão nova da ficha de influencer EM RASCUNHO (entity_id de um personagem). fields: handle, "
            "adult_age (faixa adulta), persona, niche, language, catchphrases (até 3), signature_dance, "
            "recurring_bit, limits, face, hair, beard, skin, body, signature_trait, voice, voice_rights, disclosure. "
            "look: {variant_id (aparência; null = principal), master_reference_id, views [{reference_id, view "
            "frente|tres_quartos|perfil|corpo_inteiro|outra}]} com imagens da aparência escolhida. expected_revision: "
            "a mais nova que você leu (0 = sem ficha). sources_read: current_sources de get_influencer_profile; se a "
            "Biblioteca mudou depois, nada é gravado (releia). Aprovar ou recusar é de Coletex na aba Influencer."
        ),
        annotations=PROPOSE,
    )
    def propose_influencer_profile(
        entity_id: str,
        agent: AgentName,
        expected_revision: Annotated[int, Field(ge=0)],
        fields: InfluencerFields,
        look: InfluencerLook,
        sources_read: list[SourceRef],
        note: Annotated[str | None, Field(max_length=1000)] = None,
    ) -> dict[str, Any]:
        try:
            data = ProfileSave.model_validate(
                {"expected_revision": expected_revision, "fields": fields, "look": look,
                 "sources_read": sources_read, "note": note}
            )  # fmt: skip
        except ValidationError as exc:
            raise _invalid(exc) from exc
        try:
            view = influencer_profiles.save_profile(db, store, entity_id, data, _actor(agent), "agent")
        except DomainError as exc:
            raise _fail(exc) from exc
        assert view.current is not None
        return {
            "entity_id": entity_id,
            "revision": view.current.revision,
            "status": view.current.status,
            "approval_blockers": view.approval_blockers,
            "result": "Ficha gravada em rascunho: nada foi aprovado. Coletex decide na aba Influencer.",
        }

    @server.tool(
        title="Listar movimentos",
        description=(
            "Banco de movimentos (dança ou gesto) do projeto: direitos (own, licensed, third_party, research_only), trecho, "
            "conferência visual, revisão e compat (usable e o que impede). “Só pesquisa” (research_only) nunca vai "
            "para um post."
        ),
        annotations=READ_ONLY,
    )
    def list_influencer_motions(project_id: str) -> dict[str, Any]:
        try:
            return {
                "motions": [_dump(m) for m in influencer_motions.list_motions(db, project_id)],
                "note": DATA_NOTE,
            }
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Importar um movimento de uma pasta autorizada",
        description=(
            "Importa um vídeo curto local (até 3 min; .mp4, .mov, .m4v, .webm, .mkv) para o banco de movimentos, a "
            "partir de path: caminho completo de um arquivo DENTRO de uma pasta autorizada por Coletex "
            "([importacao] movimentos_mcp); fora delas nada é lido. Declare os direitos como são: own (gravado por "
            "nós; diga em performer quem aparece, adulto que autorizou), licensed (diga a licença em rights_note), "
            "third_party (referência de terceiro; registre link e autor em origin) ou research_only (só estudo, nunca "
            "vai para post). origin: de onde veio. O original "
            "é guardado com o hash, e o estúdio prepara trecho (até 10 s do começo), miniatura e folha. O movimento "
            "entra sem conferência visual: só a tela confere o corpo inteiro e ajusta o trecho."
        ),
        annotations=PROPOSE,
    )
    def import_influencer_motion(
        project_id: str,
        agent: AgentName,
        path: Annotated[str, Field(min_length=1, max_length=1000)],
        title: Annotated[str, Field(min_length=1, max_length=120)],
        kind: Annotated[MotionKind, Field(description="danca ou gesto.")],
        rights: Annotated[Rights, Field(description="own, licensed, third_party ou research_only.")],
        origin: Annotated[str, Field(min_length=1, max_length=1000, description="De onde veio o vídeo: link, autor e data.")],
        performer: Annotated[str, Field(max_length=300)] = "",
        rights_note: Annotated[str, Field(max_length=1000)] = "",
    ) -> dict[str, Any]:
        if not origin.strip():
            raise ToolError("[origin] Diga de onde veio o vídeo.")
        file = authorized_motion_file(settings, path)
        try:
            motion = influencer_motions.import_motion(
                db, store, settings, project_id, file, original_name=file.name, title=title, kind=kind,
                rights=rights, origin=origin, performer=performer, rights_note=rights_note,
                actor=_actor(agent),
            )  # fmt: skip
        except DomainError as exc:
            raise _fail(exc) from exc
        return {
            "motion": _dump(motion),
            "result": (
                "Movimento importado (nada foi enviado). "
                + ("Só pesquisa: nunca vai para um post." if rights == "research_only"
                   else "Para ir a um post, a conferência visual e o trecho são feitos na aba Influencer.")
            ),
        }  # fmt: skip

    @server.tool(
        title="Listar rascunhos de post",
        description=(
            "Rascunhos de post do Influencer (rota, ficha e movimento usados, gancho, legenda com o rótulo de IA, "
            "ready e as pendências). Nada é enviado nem posto em fila."
        ),
        annotations=READ_ONLY,
    )
    def list_influencer_posts(project_id: str) -> dict[str, Any]:
        try:
            return {
                "posts": [_dump(p) for p in influencer_posts.list_posts(db, store, project_id)],
                "note": DATA_NOTE,
            }
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Criar rascunho de post",
        description=(
            "Cria um rascunho de post do Influencer: entity_id e profile_revision (revisão APROVADA da ficha), route "
            "image_to_video (sem movimento) ou guided_motion (motion_id e motion_revision de um movimento usável; "
            "“só pesquisa” é recusado), hook (o que aparece nos 0–2 s), caption, title, ai_label (padrão: rótulo de "
            "IA). Só rascunho: nada é gerado, enviado nem posto em fila."
        ),
        annotations=PROPOSE,
    )
    def create_influencer_post(
        project_id: str,
        agent: AgentName,
        entity_id: str,
        profile_revision: Annotated[int, Field(ge=1)],
        route: Annotated[Route, Field(description="image_to_video ou guided_motion.")],
        hook: Annotated[str, Field(min_length=1, max_length=200)],
        caption: Annotated[str, Field(max_length=2000)] = "",
        title: Annotated[str, Field(max_length=120)] = "",
        motion_id: str | None = None,
        motion_revision: Annotated[int | None, Field(ge=1)] = None,
        ai_label: Annotated[str | None, Field(max_length=200)] = None,
        note: Annotated[str | None, Field(max_length=1000)] = None,
    ) -> dict[str, Any]:
        raw = {"expected_revision": 0, "entity_id": entity_id, "profile_revision": profile_revision, "route": route,
               "hook": hook, "caption": caption, "title": title, "motion_id": motion_id,
               "motion_revision": motion_revision, "note": note or f"Criado por {agent} via MCP."}  # fmt: skip
        if ai_label is not None:
            raw["ai_label"] = ai_label
        try:
            data = PostWrite.model_validate(raw)
        except ValidationError as exc:
            raise _invalid(exc) from exc
        try:
            post = influencer_posts.save_post(db, store, project_id, None, data, _actor(agent))
        except DomainError as exc:
            raise _fail(exc) from exc
        return {
            "post": _dump(post),
            "result": "Rascunho de post criado: nada foi gerado, enviado nem posto em fila.",
        }
