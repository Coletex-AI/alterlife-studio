"""Rascunho de post: influencer (revisão exata da ficha aprovada), rota, movimento (revisão exata) quando a rota é
guiada, gancho de 0–2 s, legenda e rótulo de IA. Só rascunho: nada é enviado, gerado nem posto em fila.

“Pronto” é calculado na leitura: a ficha usada continua sendo a aprovada em vigor e sem fontes mudadas; o movimento
continua na mesma revisão e usável. Ficha nova aprovada NÃO troca o rosto do post sozinha: o post mostra a pendência
até alguém escolher a revisão nova. O pacote de entrada (para uso manual autorizado) só sai de post pronto."""

from __future__ import annotations

import json
import sqlite3
import uuid
import zipfile
from pathlib import Path, PurePosixPath

from ..arquivo import archived_ids
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.influencer import (
    RIGHTS_LABELS,
    ROUTE_LABELS,
    CharacterOption,
    InfluencerListView,
    InfluencerProfileView,
    InfluencerSummary,
    PostView,
    PostWrite,
    RevisionLog,
)
from ..library.queries import LibraryData, image_asset, load_library
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from ..storyboard.queries import project_row
from .motions import file_of, motion_row, motion_view
from .profiles import character_row, view_in, view_label

PACKAGE_FORMAT = "dramatika.influencer_post_input/1"


def full_caption(caption: str, ai_label: str) -> str:
    return f"{caption}\n\n{ai_label}" if caption else ai_label


def _post_row(conn: sqlite3.Connection, post_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM influencer_posts WHERE id = ?", (post_id,)).fetchone()
    if row is None:
        raise NotFound("Rascunho de post não encontrado.", post_id=post_id)
    return row


def _readiness(conn: sqlite3.Connection, row: sqlite3.Row, profile: InfluencerProfileView) -> list[str]:
    out: list[str] = []
    shown = profile.shown
    used = next((r for r in profile.revisions if r.revision == row["profile_revision"]), None)
    if used is None or used.status != "approved":
        out.append(f"A revisão {row['profile_revision']} da ficha não está aprovada.")
    elif shown is None or shown.status != "approved":
        out.append("A ficha não tem revisão aprovada em vigor.")
    elif shown.revision != row["profile_revision"]:
        out.append(
            f"A ficha em vigor é a revisão {shown.revision}; este post usa a {row['profile_revision']}. "
            "Troque para a revisão nova se quiser (o rosto não muda sozinho)."
        )
    elif profile.shown_needs_review:
        out.append(
            "A ficha precisa de revisão (a Biblioteca mudou): "
            + " ".join(c.message for c in profile.shown_changes[:4])
        )
    if row["motion_id"]:
        motion = motion_view(motion_row(conn, row["motion_id"]))
        if motion.revision != row["motion_revision"]:
            out.append(
                f"O movimento “{motion.title}” mudou (revisão {row['motion_revision']} → {motion.revision}): confira "
                "e escolha a revisão nova."
            )
        out += [f"Movimento “{motion.title}”: {b}" for b in motion.compat.blockers]
    if not row["hook"]:
        out.append("Escreva o gancho dos 0–2 s.")
    return out


def _view(conn: sqlite3.Connection, row: sqlite3.Row, profile: InfluencerProfileView) -> PostView:
    blockers = _readiness(conn, row, profile)
    motion_title = motion_row(conn, row["motion_id"])["title"] if row["motion_id"] else None
    return PostView(
        id=row["id"], project_id=row["project_id"], entity_id=row["entity_id"], entity_name=profile.entity_name,
        profile_revision=row["profile_revision"], title=row["title"], route=row["route"],
        route_label=ROUTE_LABELS[row["route"]], motion_id=row["motion_id"], motion_revision=row["motion_revision"],
        motion_title=motion_title, hook=row["hook"], caption=row["caption"], ai_label=row["ai_label"],
        full_caption=full_caption(row["caption"], row["ai_label"]), status=row["status"], ready=not blockers,
        blockers=blockers, revision=row["revision"], created_at=row["created_at"], updated_at=row["updated_at"],
        video_candidates=[
            {"request_id": r["id"], "engine": r["engine"], "review": r["review"],
             "video_url": f'/api/influencer-swaps/{r["id"]}/files/video',
             "sheet_url": f'/api/influencer-swaps/{r["id"]}/files/sheet'}
            for r in conn.execute("SELECT id,engine,review FROM influencer_swaps WHERE post_id=? AND state='ready' ORDER BY created_at DESC", (row["id"],))
        ],
    )  # fmt: skip


class _Profiles:
    """Fichas lidas uma vez por conexão (a Biblioteca também)."""

    def __init__(self, conn: sqlite3.Connection, store: MediaStore, project_id: str) -> None:
        self.conn, self.store = conn, store
        self.lib: LibraryData = load_library(conn, project_id)
        self.cache: dict[str, InfluencerProfileView] = {}

    def get(self, entity_id: str) -> InfluencerProfileView:
        if entity_id not in self.cache:
            self.cache[entity_id] = view_in(
                self.conn, self.store, character_row(self.conn, entity_id), self.lib
            )
        return self.cache[entity_id]


def list_posts(db: Database, store: MediaStore, project_id: str) -> list[PostView]:
    with db.read() as conn:
        project_row(conn, project_id)
        profiles = _Profiles(conn, store, project_id)
        rows = conn.execute(
            "SELECT * FROM influencer_posts WHERE project_id = ? ORDER BY updated_at DESC", (project_id,)
        ).fetchall()
        hidden = archived_ids(conn, "post")  # T67: arquivado pela pessoa sai da lista; Arquivados devolve.
        return [_view(conn, r, profiles.get(r["entity_id"])) for r in rows if r["id"] not in hidden]


def get_post(db: Database, store: MediaStore, post_id: str) -> PostView:
    with db.read() as conn:
        row = _post_row(conn, post_id)
        return _view(conn, row, _Profiles(conn, store, row["project_id"]).get(row["entity_id"]))


_FIELDS = ("entity_id", "profile_revision", "title", "route", "motion_id", "motion_revision", "hook", "caption",
           "ai_label")  # fmt: skip


def _check_inputs(conn: sqlite3.Connection, project_id: str, data: PostWrite, profile: InfluencerProfileView,
                  previous: sqlite3.Row | None) -> None:  # fmt: skip
    used = next((r for r in profile.revisions if r.revision == data.profile_revision), None)
    if used is None or used.status != "approved":
        raise InvalidOperation(
            f"A revisão {data.profile_revision} da ficha de “{profile.entity_name}” não está aprovada: o post só usa "
            "ficha aprovada.",
            code="post_profile_not_approved",
        )
    if data.route == "image_to_video":
        if data.motion_id is not None:
            raise InvalidOperation(
                "A rota imagem → vídeo não usa movimento: escolha “movimento guiado” ou tire o movimento.",
                code="post_route_motion",
            )
        return
    if data.motion_id is None or data.motion_revision is None:
        raise InvalidOperation(
            "A rota “movimento guiado” precisa de um movimento do banco.", code="post_route_motion"
        )
    motion_db = motion_row(conn, data.motion_id)
    if motion_db["project_id"] != project_id:
        raise InvalidOperation("O movimento é de outro projeto.", code="post_route_motion")
    unchanged = (
        previous is not None and previous["motion_id"] == data.motion_id
        and previous["motion_revision"] == data.motion_revision
    )  # fmt: skip
    if unchanged:
        # Mesmo movimento de antes (mesma revisão): as pendências dele, inclusive direito revisto para “só pesquisa”,
        # aparecem no post e no pacote; editar só o texto continua possível.
        return
    motion = motion_view(motion_db)
    if motion.rights == "research_only":
        raise InvalidOperation(
            f"“{motion.title}” é só pesquisa: nunca vai para um post.", code="motion_research_only"
        )
    if motion.revision != data.motion_revision:
        raise RevisionConflict(
            f"O movimento “{motion.title}” está na revisão {motion.revision} (a tela leu a {data.motion_revision}). "
            "Nada foi gravado.",
            current_revision=motion.revision,
        )
    if not motion.compat.usable:
        raise InvalidOperation(
            f"“{motion.title}” ainda não pode ir para um post: " + " ".join(motion.compat.blockers),
            code="motion_blocked", blockers=motion.compat.blockers,
        )  # fmt: skip


def save_post(
    db: Database, store: MediaStore, project_id: str, post_id: str | None, data: PostWrite, actor: str
) -> PostView:
    """Cria (post_id None) ou grava uma revisão nova do rascunho. Ficha só aprovada; movimento só usável e nunca
    “só pesquisa”. Não envia nada."""
    now = utc_now()
    with db.transaction() as conn:
        project_row(conn, project_id)
        previous = _post_row(conn, post_id) if post_id else None
        if previous is not None and previous["project_id"] != project_id:
            raise NotFound("Rascunho de post não encontrado neste projeto.", post_id=post_id)
        expected = previous["revision"] if previous is not None else 0
        if data.expected_revision != expected:
            raise RevisionConflict(
                f"O rascunho está na revisão {expected} (o pedido esperava a {data.expected_revision}). "
                "Nada foi gravado.",
                current_revision=expected,
            )
        entity = character_row(conn, data.entity_id)
        if entity["project_id"] != project_id:
            raise InvalidOperation("O influencer é de outro projeto.", code="post_profile_not_approved")
        profiles = _Profiles(conn, store, project_id)
        profile = profiles.get(data.entity_id)
        _check_inputs(conn, project_id, data, profile, previous)
        values = {k: getattr(data, k) for k in _FIELDS}
        if not values["title"]:
            values["title"] = data.hook[:120]
        if previous is None:
            post_id = str(uuid.uuid4())
            revision, changed = 1, list(_FIELDS)
            conn.execute(
                "INSERT INTO influencer_posts (id, project_id, entity_id, profile_revision, title, route, motion_id, "
                "motion_revision, hook, caption, ai_label, status, revision, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', 1, ?, ?)",
                (post_id, project_id, *[values[k] for k in _FIELDS], now, now),
            )  # fmt: skip
        else:
            changed = [k for k in _FIELDS if values[k] != previous[k]]
            if not changed:
                return _view(conn, previous, profile)
            revision = previous["revision"] + 1
            conn.execute(
                "UPDATE influencer_posts SET entity_id = ?, profile_revision = ?, title = ?, route = ?, motion_id = ?, "
                "motion_revision = ?, hook = ?, caption = ?, ai_label = ?, revision = ?, updated_at = ? WHERE id = ?",
                (*[values[k] for k in _FIELDS], revision, now, post_id),
            )  # fmt: skip
        assert post_id is not None
        conn.execute(
            "INSERT INTO influencer_post_revisions (post_id, revision, change_kind, changed_fields_json, "
            "snapshot_json, actor, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (post_id, revision, "create" if previous is None else "update", dumps(changed), dumps(values), actor,
             (data.note or "").strip() or None, now),
        )  # fmt: skip
        record_history(
            conn, project_id, "influencer_post_saved",
            f"Rascunho de post “{values['title']}” de “{entity['name']}”: revisão {revision} "
            f"({ROUTE_LABELS[data.route]}, ficha rev. {data.profile_revision}"
            + (f", movimento rev. {data.motion_revision}" if data.motion_id else "") + "). Nada foi enviado.",
            actor, subject_type="influencer_post", subject_id=post_id, subject_revision=revision, now=now,
        )  # fmt: skip
        return _view(conn, _post_row(conn, post_id), profile)


def post_revisions(db: Database, post_id: str) -> list[RevisionLog]:
    with db.read() as conn:
        _post_row(conn, post_id)
        rows = conn.execute(
            "SELECT * FROM influencer_post_revisions WHERE post_id = ? ORDER BY revision DESC", (post_id,)
        ).fetchall()
    return [
        RevisionLog(revision=r["revision"], change_kind=r["change_kind"],
                    changed_fields=json.loads(r["changed_fields_json"]), actor=r["actor"], note=r["note"],
                    created_at=r["created_at"])
        for r in rows
    ]  # fmt: skip


def list_influencers(db: Database, store: MediaStore, project_id: str) -> InfluencerListView:
    with db.read() as conn:
        project = project_row(conn, project_id)
        profiles = _Profiles(conn, store, project_id)
        with_profile = {
            r["entity_id"]
            for r in conn.execute(
                "SELECT DISTINCT entity_id FROM influencer_profiles WHERE project_id = ?", (project_id,)
            )
        }
        hidden = archived_ids(conn, "influencer")  # T67: arquivado pela pessoa sai da lista e das opções
        characters = [
            e for e in profiles.lib.entities.values() if e["kind"] == "character" and e["id"] not in hidden
        ]
        characters.sort(key=lambda e: (e["name"].casefold(), e["created_at"]))
        posts = conn.execute("SELECT * FROM influencer_posts WHERE project_id = ?", (project_id,)).fetchall()
        summaries = []
        for entity in characters:
            if entity["id"] not in with_profile:
                continue
            view = profiles.get(entity["id"])
            shown = view.shown or view.current
            assert shown is not None
            master_ref = profiles.lib.references.get(shown.look.master_reference_id or "")
            mine = [p for p in posts if p["entity_id"] == entity["id"]]
            summaries.append(InfluencerSummary(
                entity_id=entity["id"], entity_name=entity["name"], handle=shown.fields.handle,
                niche=shown.fields.niche, signature_trait=shown.fields.signature_trait, status=shown.status,
                status_label=shown.status_label, revision=shown.revision,
                approved_revision=view.approved.revision if view.approved else None,
                needs_review=view.shown_needs_review,
                master=image_asset(store, profiles.lib.assets[master_ref["asset_id"]]) if master_ref else None,
                posts=len(mine), ready_posts=sum(1 for p in mine if not _readiness(conn, p, view)),
            ))  # fmt: skip
        candidates = [
            CharacterOption(entity_id=e["id"], name=e["name"], revision=e["revision"])
            for e in characters
            if e["id"] not in with_profile
        ]
        return InfluencerListView(
            project_id=project_id, project_name=project["name"], influencers=summaries, candidates=candidates
        )


# ---------------------------------------------------------------- pacote de entrada


def _arc_name(prefix: str, sha256: str, file_name: str) -> str:
    return f"imagens/{prefix}-{sha256[:12]}{PurePosixPath(file_name).suffix.lower()}"


def build_package(
    db: Database, store: MediaStore, post_id: str, work_dir: Path, actor: str
) -> tuple[Path, str]:
    """Pacote de entrada rastreável (manifesto, imagens da ficha, trecho do movimento e roteiro) para uso manual
    autorizado. Só de post pronto. Não envia, não gera e não põe em fila."""
    with db.read() as conn:
        row = _post_row(conn, post_id)
        profiles = _Profiles(conn, store, row["project_id"])
        profile = profiles.get(row["entity_id"])
        post = _view(conn, row, profile)
        if not post.ready:
            raise InvalidOperation(
                "O pacote só sai de post com as entradas prontas: " + " ".join(post.blockers),
                code="post_not_ready", blockers=post.blockers,
            )  # fmt: skip
        revision = next(r for r in profile.revisions if r.revision == row["profile_revision"])
        lib = profiles.lib
        sources = {(s.kind, s.ref_id): s for s in revision.sources}
        images: list[tuple[str, Path, dict]] = []
        picks = (
            [("mestra", revision.look.master_reference_id)] if revision.look.master_reference_id else []
        ) + [(v.view, v.reference_id) for v in revision.look.views]
        for role, ref_id in picks:
            ref = lib.references[ref_id]
            asset = lib.assets[ref["asset_id"]]
            path = store.resolve(project_id=asset["project_id"], storage=asset["storage"],
                                 relative_path=asset["relative_path"], linked_root=None)  # fmt: skip
            arc = _arc_name(role, asset["sha256"], asset["relative_path"])
            images.append((arc, path, {
                "role": role, "role_label": "Imagem-mestra" if role == "mestra" else view_label(role),
                "reference_id": ref_id, "reference_revision": sources[("imagem", ref_id)].revision,
                "caption": ref["caption"], "sha256": asset["sha256"], "width": asset["width"],
                "height": asset["height"], "file": arc,
            }))  # fmt: skip
        motion = None
        motion_path = None
        if row["motion_id"]:
            m_row = motion_row(conn, row["motion_id"])
            m = motion_view(m_row)
            motion_path, _ = file_of(store, m_row, "trecho")
            assert m.derived is not None
            motion = {
                "id": m.id, "revision": m.revision, "title": m.title, "kind": m.kind, "rights": m.rights,
                "rights_label": m.rights_label, "rights_note": m.rights_note, "performer": m.performer,
                "origin": m.origin, "original_sha256": m.original_sha256, "trim_start_us": m.trim_start_us,
                "trim_end_us": m.trim_end_us, "trim_sha256": m.derived.trim_sha256, "audio_kept": m.keep_audio,
                "checks": m.checks.model_dump(), "warnings": m.compat.warnings, "file": "movimento/trecho.mp4",
            }  # fmt: skip
        entity = lib.entities[row["entity_id"]]
        variant_id = revision.look.variant_id
        now = utc_now()
        manifest = {
            "format": PACKAGE_FORMAT, "created_at": now, "created_by": actor,
            "notice": "Pacote de entrada para uso manual autorizado. Nada foi enviado, gerado ou posto em fila.",
            "post": {"id": post.id, "revision": post.revision, "title": post.title, "route": post.route,
                     "route_label": post.route_label, "hook_0_2s": post.hook, "caption": post.caption,
                     "ai_label": post.ai_label, "full_caption": post.full_caption},
            "influencer": {"entity_id": entity["id"], "name": entity["name"],
                           "entity_revision": sources[("identidade", entity["id"])].revision,
                           "identity_spec": entity["identity_spec"], "profile_revision": revision.revision,
                           "profile_approved_by": revision.decided_by, "profile_approved_at": revision.decided_at,
                           "fields": revision.fields.model_dump(),
                           "variant": ({"id": variant_id, "name": lib.variants[variant_id]["name"],
                                        "revision": sources[("aparencia", variant_id)].revision}
                                       if variant_id else None)},
            "images": [meta for _, _, meta in images],
            "motion": motion,
        }  # fmt: skip
        project_id = row["project_id"]
    work_dir.mkdir(parents=True, exist_ok=True)
    target = work_dir / f"post-{post_id[:8]}-r{post.revision}-{uuid.uuid4().hex[:8]}.zip"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifesto.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        archive.writestr("roteiro.md", _script(manifest))
        for arc, path, _meta in images:
            archive.write(path, arc)
        if motion_path is not None:
            archive.write(motion_path, "movimento/trecho.mp4")
    with db.transaction() as conn:
        record_history(
            conn, project_id, "influencer_post_package",
            f"Pacote de entrada do post “{post.title}” (revisão {post.revision}) baixado para uso manual. "
            "Nada foi enviado.",
            actor, subject_type="influencer_post", subject_id=post_id, subject_revision=post.revision,
            details={"images": [m["sha256"] for _, _, m in images],
                     "motion_trim_sha256": motion["trim_sha256"] if motion else None},
            now=now,
        )  # fmt: skip
    return target, f"post-{post.title[:40] or post_id[:8]}-r{post.revision}.zip"


def _script(manifest: dict) -> str:
    post, inf, motion = manifest["post"], manifest["influencer"], manifest["motion"]
    f = inf["fields"]
    lines = [
        f"# {post['title']}", "",
        f"Influencer: {inf['name']} {f['handle']} · ficha rev. {inf['profile_revision']} · cadastro rev. "
        f"{inf['entity_revision']}",
        f"Rota: {post['route_label']}", "",
        "## Gancho (0–2 s)", post["hook_0_2s"], "",
        "## Legenda (com o rótulo de IA)", post["full_caption"], "",
        "## Pessoa (conferir em cada resultado)",
        f"- Traço-marca: {f['signature_trait']}", f"- Rosto: {f['face']}", f"- Cabelo: {f['hair']}",
        f"- Barba/bigode: {f['beard'] or '—'}", f"- Pele: {f['skin']}", f"- Corpo: {f['body']}", "",
        "## Imagens", *[f"- {i['role_label']}: {i['file']} (sha256 {i['sha256'][:12]}…)" for i in manifest["images"]],
    ]  # fmt: skip
    if motion:
        lines += [
            "", "## Movimento",
            f"- {motion['title']} ({motion['kind']}), revisão {motion['revision']}",
            f"- Trecho {motion['trim_start_us'] / 1_000_000:.2f}–{motion['trim_end_us'] / 1_000_000:.2f} s do "
            f"original (sha256 {motion['original_sha256'][:12]}…), {'com' if motion['audio_kept'] else 'sem'} áudio",
            f"- Direitos: {RIGHTS_LABELS[motion['rights']]}" + (f" — {motion['rights_note']}" if motion["rights_note"] else ""),
            f"- Quem aparece: {motion['performer'] or '—'} · origem: {motion['origin'] or '—'}",
            *[f"- Aviso: {w}" for w in motion["warnings"]],
        ]  # fmt: skip
    lines += ["", manifest["notice"], ""]
    return "\n".join(lines)
