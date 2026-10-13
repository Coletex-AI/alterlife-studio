"""Área Influencers (T40): a leitura de todos os projetos e o “Novo vídeo” em 3 passos.

A leitura junta fichas, personagens sem ficha e o banco de vídeos de movimento de todos os projetos (não grava nada).
O “Novo vídeo” cria sozinho (ou reaproveita) o rascunho de movimento guiado que o pedido de troca exige e propõe o
pedido pelo backend de troca (``swaps.propose``), sem enviar: as regras de cada motor, o custo e a confirmação de gasto
continuam lá. Repetir a mesma intenção (UUID) devolve o mesmo pedido; um pedido recusado deixa o rascunho para a próxima
tentativa com o mesmo movimento, sem criar outro.
"""

from __future__ import annotations

import sqlite3

from pydantic import ValidationError

from ..arquivo import archived_ids
from ..config import Settings
from ..domain.errors import InvalidOperation
from ..domain.influencer import (
    DEFAULT_AI_LABEL,
    HubCharacter,
    HubInfluencer,
    HubProject,
    InfluencerHub,
    InfluencerProfileView,
    InfluencerVideoCreate,
    PostWrite,
)
from ..domain.swaps import SwapPropose
from ..library.queries import LibraryData, image_asset, load_library
from ..storage.database import Database
from ..storage.media import MediaStore
from . import swaps
from .motions import motion_row, motion_view
from .posts import save_post
from .profiles import character_row, view_in


def _missing(view: InfluencerProfileView) -> list[str]:
    """O que impede fazer vídeos com esta ficha, na linguagem da tela."""
    shown, current = view.shown, view.current
    if shown is not None and shown.status == "approved" and not view.shown_needs_review:
        return []
    if current is not None and current.status == "draft":
        return view.approval_blockers or ["Confira a ficha e aprove."]
    if current is not None and current.status == "rejected":
        return ["A ficha foi recusada: complete e grave uma versão nova."]
    return [c.message for c in view.shown_changes] or ["A ficha precisa de revisão."]


def _first_image(store: MediaStore, lib: LibraryData, entity_id: str):
    refs = sorted(
        (r for r in lib.references.values() if r["entity_id"] == entity_id), key=lambda r: r["created_at"]
    )
    return image_asset(store, lib.assets[refs[0]["asset_id"]]) if refs else None




def hub(db: Database, store: MediaStore) -> InfluencerHub:
    influencers: list[HubInfluencer] = []
    characters: list[HubCharacter] = []
    projects: list[HubProject] = []
    motions = []
    with db.read() as conn:
        # T67: o que a pessoa arquivou sai da página (nada é apagado; Mais → Arquivados devolve).
        hidden_projects = archived_ids(conn, "projeto")
        hidden_people = archived_ids(conn, "influencer")
        hidden_motions = archived_ids(conn, "movimento")
        hidden_requests = archived_ids(conn, "pedido_video")
        requests = [
            swaps.public(conn, r)
            for r in conn.execute(
                "SELECT * FROM influencer_swaps ORDER BY created_at DESC, id DESC"
            ).fetchall()
            if r["id"] not in hidden_requests and r["project_id"] not in hidden_projects
        ]
        by_entity: dict[str, list[dict]] = {}
        for request in requests:
            for entity_id in {p["entity_id"] for p in request["intent"]["people"]}:
                by_entity.setdefault(entity_id, []).append(request)
        for project in conn.execute(
            "SELECT id, name FROM projects ORDER BY name COLLATE NOCASE, id"
        ).fetchall():
            if project["id"] in hidden_projects:
                continue
            lib = load_library(conn, project["id"])
            with_profile = {
                r["entity_id"]
                for r in conn.execute(
                    "SELECT DISTINCT entity_id FROM influencer_profiles WHERE project_id = ?",
                    (project["id"],),
                )
            }
            count = 0
            people = sorted(
                (e for e in lib.entities.values() if e["kind"] == "character"),
                key=lambda e: (e["name"].casefold(), e["created_at"]),
            )
            for entity in people:
                if entity["id"] in hidden_people:
                    continue
                if entity["id"] not in with_profile:
                    characters.append(HubCharacter(
                        project_id=project["id"], project_name=project["name"], entity_id=entity["id"],
                        name=entity["name"], image=_first_image(store, lib, entity["id"]),
                    ))  # fmt: skip
                    continue
                count += 1
                view = view_in(conn, store, entity, lib)
                shown = view.shown or view.current
                assert shown is not None
                master = lib.references.get(shown.look.master_reference_id or "")
                missing = _missing(view)
                videos = by_entity.get(entity["id"], [])
                influencers.append(HubInfluencer(
                    project_id=project["id"], project_name=project["name"], entity_id=entity["id"],
                    entity_name=entity["name"], niche=shown.fields.niche, signature_trait=shown.fields.signature_trait,
                    master=image_asset(store, lib.assets[master["asset_id"]]) if master else None,
                    ready=not missing, profile_status=(view.current or shown).status, revision=shown.revision,
                    approved_revision=view.approved.revision if view.approved else None, missing=missing,
                    videos=len(videos),
                    to_review=sum(r["state"] == "ready" and r["review"] == "candidate" for r in videos),
                ))  # fmt: skip
            projects.append(HubProject(id=project["id"], name=project["name"], influencers=count))
            motions += [
                motion_view(r)
                for r in conn.execute(
                    "SELECT * FROM influencer_motions WHERE project_id = ? ORDER BY updated_at DESC",
                    (project["id"],),
                )
                if r["id"] not in hidden_motions
            ]
    ranked = sorted((p for p in projects if p.influencers), key=lambda p: -p.influencers)
    named = next((p for p in projects if "influencer" in p.name.casefold()), None)
    home = ranked[0].id if ranked else (named.id if named else None)
    return InfluencerHub(
        influencers=influencers,
        characters=characters,
        motions=motions,
        projects=projects,
        requests=requests,
        home_project_id=home,
    )


def _guided_post(
    db: Database, store: MediaStore, project_id: str, data: InfluencerVideoCreate, actor: str
) -> tuple[str, int]:
    """O rascunho de movimento guiado deste influencer (ficha aprovada em vigor) e deste movimento: o existente ou um
    novo, com gancho = nome do movimento e rótulo de IA = indicação da ficha. Devolve (post, revisão da ficha)."""
    with db.read() as conn:
        entity = character_row(conn, data.entity_id)
        if entity["project_id"] != project_id:
            raise InvalidOperation("O influencer é de outro projeto.", code="swap_profile")
        view = view_in(conn, store, entity)
        missing = _missing(view)
        if missing:
            raise InvalidOperation(
                f"“{entity['name']}” ainda não pode fazer vídeos: " + " ".join(missing[:4]),
                code="swap_profile",
                missing=missing,
            )
        assert view.shown is not None
        revision = view.shown.revision
        motion = motion_view(motion_row(conn, data.motion_id))
        found = conn.execute(
            "SELECT id FROM influencer_posts WHERE project_id = ? AND entity_id = ? AND profile_revision = ? "
            "AND route = 'guided_motion' AND motion_id = ? AND motion_revision = ? ORDER BY created_at LIMIT 1",
            (project_id, data.entity_id, revision, data.motion_id, data.motion_revision),
        ).fetchone()
    if found is not None:
        return found["id"], revision
    post = save_post(
        db, store, project_id, None,
        PostWrite(
            entity_id=data.entity_id, profile_revision=revision, title=f"{entity['name']} · {motion.title}"[:120],
            route="guided_motion", motion_id=data.motion_id, motion_revision=data.motion_revision,
            hook=motion.title[:200], ai_label=(view.shown.fields.disclosure or DEFAULT_AI_LABEL)[:200],
            note="Criado pelo Novo vídeo da área Influencers.",
        ),
        actor,
    )  # fmt: skip
    return post.id, revision


def create_video(
    db: Database,
    store: MediaStore,
    settings: Settings,
    project_id: str,
    data: InfluencerVideoCreate,
    actor: str,
    actor_kind: str,
) -> dict:
    """Propõe o pedido de troca (não envia). Mesma intenção → o mesmo pedido."""
    post_id, revision = _guided_post(db, store, project_id, data, actor)
    try:
        intent = SwapPropose.model_validate({
            "id": data.id, "post_id": post_id, "motion_id": data.motion_id, "motion_revision": data.motion_revision,
            "people": [{"entity_id": data.entity_id, "profile_revision": revision, "replace": data.replace}],
            "engine": data.engine, "format": "source", "duration": data.duration, "resolution": data.resolution,
            "keep_audio": data.keep_audio,
        })  # fmt: skip
    except ValidationError as exc:
        raise InvalidOperation(
            "Pedido inválido para o motor escolhido: " + "; ".join(e["msg"] for e in exc.errors()[:3]),
            code="swap_invalid",
        ) from exc
    return swaps.propose(db, store, settings, project_id, intent, actor, actor_kind)
