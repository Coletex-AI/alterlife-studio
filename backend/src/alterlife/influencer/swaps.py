"""F2-35. Intenção imutável, confirmação humana, reserva atômica e envio idempotente.

A submissão (URLs incluídas) é persistida ANTES de chamar o motor. Falha de rede
mantém sent: Retomar usa o mesmo corpo e chave; jamais cria outra cobrança.
"""

from __future__ import annotations

import json
import os
import shutil
import time
import uuid
from decimal import Decimal
from decimal import InvalidOperation as InvalidDecimal
from pathlib import Path

from ..arquivo import archived_ids
from ..domain.errors import DomainError, InvalidOperation, NotFound
from ..domain.swaps import SwapConfig, SwapPropose
from ..jobs.service import enqueue_job_in
from ..jobs.worker import Step
from ..library.queries import load_library
from ..media.probe import probe_media
from ..storage.database import dumps, utc_now
from ..storage.history import record_history
from ..storage.media import sha256_file
from ..storyboard.queries import project_row
from . import body
from .motions import _ffmpeg, file_of, motion_row
from .profiles import character_row, view_in
from .swap_engines import Genjutsu, engine_for

KIND = "trocar_pessoa"
LABELS = {
    "draft": "rascunho",
    "awaiting_confirmation": "aguardando confirmação",
    "sent": "enviado",
    "ready": "pronto",
    "failed": "falhou",
}


def row_of(conn, request_id):
    row = conn.execute("SELECT * FROM influencer_swaps WHERE id=?", (request_id,)).fetchone()
    if row is None:
        raise NotFound("Pedido de troca não encontrado.")
    return row


def config_in(conn, project_id):
    project_row(conn, project_id)
    row = conn.execute("SELECT * FROM influencer_swap_config WHERE project_id=?", (project_id,)).fetchone()
    return SwapConfig(**{k: row[k] for k in SwapConfig.model_fields}) if row else SwapConfig()


def log(conn, row, event, actor, details=None):
    record_history(
        conn,
        row["project_id"],
        "influencer_swap_" + event,
        f"Trocar a pessoa: {event} ({row['engine']}, pedido {row['id']}).",
        actor,
        subject_type="influencer_swap",
        subject_id=row["id"],
        details=details,
        now=utc_now(),
    )


def _project_reserved(conn, project_id, column):
    """Reservado contra o teto do projeto: pedido com teto próprio (``request_ceiling``, T43) não entra na conta."""
    return conn.execute(
        f"SELECT COALESCE(SUM({column}),0) FROM influencer_swaps WHERE project_id=? AND request_ceiling IS NULL",  # noqa: S608
        (project_id,),
    ).fetchone()[0]


def configure(db, project_id, data, actor):
    with db.transaction() as conn:
        project_row(conn, project_id)
        if data.ceiling_cents < _project_reserved(conn, project_id, "reserved_cents"):
            raise InvalidOperation("O teto não pode ser menor que o valor já reservado.", code="swap_ceiling")
        if data.flow_ceiling_credits < _project_reserved(conn, project_id, "reserved_credits"):
            raise InvalidOperation("O teto de créditos não pode ser menor que o reservado.", code="swap_ceiling")
        conn.execute(
            "INSERT INTO influencer_swap_config (project_id,ceiling_cents,rate_480,rate_720,price_confirmed,"
            "flow_ceiling_credits,flow_chunk_credits,flow_price_confirmed) VALUES (?,?,?,?,?,?,?,?) "
            "ON CONFLICT(project_id) DO UPDATE SET ceiling_cents=excluded.ceiling_cents,"
            "rate_480=excluded.rate_480,rate_720=excluded.rate_720,price_confirmed=excluded.price_confirmed,"
            "flow_ceiling_credits=excluded.flow_ceiling_credits,flow_chunk_credits=excluded.flow_chunk_credits,"
            "flow_price_confirmed=excluded.flow_price_confirmed",
            (project_id, data.ceiling_cents, str(data.rate_480), str(data.rate_720), int(data.price_confirmed),
             data.flow_ceiling_credits, data.flow_chunk_credits, int(data.flow_price_confirmed)),
        )
        record_history(
            conn,
            project_id,
            "influencer_swap_config",
            "Configuração de preço e teto de troca atualizada.",
            actor,
            details=data.model_dump(mode="json"),
        )


def sent_kind(conn, row):
    """Quem enviou: "human", "agent" ou None (ainda não enviado, ou registro anterior sem o tipo gravado).

    Enviar o simulado não é confirmação de gasto; só o motor pago exige pessoa (``send``)."""
    if row["confirmed_by"] is None:
        return None
    event = conn.execute(
        "SELECT details_json FROM history WHERE project_id=? AND event_kind='influencer_swap_sent' AND subject_id=? "
        "ORDER BY id DESC LIMIT 1",
        (row["project_id"], row["id"]),
    ).fetchone()
    details = json.loads(event[0]) if event else {}
    # Registros antigos: o cabeçalho do agente (F2-24) entrou nos detalhes como "agent".
    return details.get("actor_kind") or ("agent" if details.get("agent") else None)


def _flow_stage(row, segments):
    """Onde está o pedido do Flow enviado, para a tela acompanhar: ``queued`` (na fila, nenhuma extensão pegou),
    ``sending`` (a extensão pegou o trecho e está anexando/conferindo no Flow) ou ``generating`` (trecho enviado,
    continuidade ou costura local). ``None`` fora de ``sent`` ou em outro motor."""
    if row["engine"] != "flow_omni" or row["state"] != "sent":
        return None
    pending = next((s for s in segments if s["state"] != "done"), None)
    if pending is None:
        return "downloading"
    if pending["state"] in ("sending", "waiting"):
        return "generating"
    return "sending" if row["flow_link_id"] else "queued"


def public(conn, row):
    snapshot = json.loads(row["snapshot_json"])
    intent = json.loads(row["intent_json"])
    segments = conn.execute(
        "SELECT * FROM influencer_swap_segments WHERE request_id=? ORDER BY position", (row["id"],)
    ).fetchall()
    return {
        k: row[k]
        for k in (
            "id",
            "project_id",
            "post_id",
            "engine",
            "estimate_cents",
            "reserved_cents",
            "estimate_credits",
            "reserved_credits",
            "request_ceiling",
            "state",
            "error",
            "review",
            "author",
            "author_kind",
            "confirmed_by",
            "reviewed_by",
            "job_id",
            "created_at",
            "updated_at",
        )
    } | {
        "state_label": LABELS[row["state"]],
        "sent_kind": sent_kind(conn, row),
        "intent": intent,
        "body_compatibility": snapshot.get("body_compatibility", []),
        "body_result": snapshot.get("body_result", []),
        "flow_stage": _flow_stage(row, segments),
        # Falhou antes do clique de envio ao Flow: “Tentar de novo” reaproveita o pedido (T44).
        "retryable": _failed_before_send(conn, row),
        "segments": [
            {**{k: s[k] for k in ("id", "position", "start_us", "duration_us", "state", "cost_credits")},
             **{k: json.loads(s["package_json"]).get(k) for k in ("continuity", "seam")}}
            for s in segments
        ],
        # Emendas do pedido (µs desde o início do corte), as mesmas dos trechos: o Flow corta onde o Estúdio escolheu.
        "seams_us": [s["start_us"] - snapshot["start_us"] for s in segments[1:]],
        "people": [
            {
                **{k: p[k] for k in ("entity_id", "name", "revision", "replace")},
                "images": [
                    {
                        "asset_id": image["asset_id"],
                        "sha256": image["sha256"],
                        "url": f"/api/influencer-swaps/{row['id']}/files/image-{sum(len(x['images']) for x in snapshot['people'][:i]) + j + 1}",
                    }
                    for j, image in enumerate(p["images"])
                ],
            }
            for i, p in enumerate(snapshot["people"])
        ],
        "video_url": f"/api/influencer-swaps/{row['id']}/files/video" if row["state"] == "ready" else None,
        "sheet_url": f"/api/influencer-swaps/{row['id']}/files/sheet" if row["state"] == "ready" else None,
    }


def get(db, request_id):
    with db.read() as conn:
        return public(conn, row_of(conn, request_id))


def overview(db, project_id):
    with db.read() as conn:
        config = config_in(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM influencer_swaps WHERE project_id=? ORDER BY created_at DESC", (project_id,)
        ).fetchall()
        # T67: pedido arquivado sai da lista; as reservas continuam somando todos (arquivar não devolve crédito).
        hidden = archived_ids(conn, "pedido_video")
        requests = [public(conn, r) for r in rows if r["id"] not in hidden]
    key = os.environ.get("HIGGSFIELD_API_KEY", "")
    return {
        "config": config.model_dump(mode="json"),
        # Só o que conta contra o teto do projeto; pedido com teto próprio fica fora (T43).
        "reserved_cents": sum(r["reserved_cents"] for r in rows if r["request_ceiling"] is None),
        "reserved_credits": sum(r["reserved_credits"] for r in rows if r["request_ceiling"] is None),
        "engines": [
            {"id": "simulado", "enabled": True, "paid": False},
            {
                "id": "genjutsu",
                "enabled": bool(key and ":" in key and not any(c.isspace() for c in key)),
                "paid": True,
            },
            {"id": "flow_omni", "enabled": True, "paid": True},
        ],
        "requests": requests,
    }


def _snapshot(conn, store, project_id, data):
    post = conn.execute(
        "SELECT * FROM influencer_posts WHERE id=? AND project_id=?", (data.post_id, project_id)
    ).fetchone()
    if post is None or post["route"] != "guided_motion" or post["motion_id"] != data.motion_id:
        raise InvalidOperation("Escolha um rascunho de movimento guiado e o vídeo dele.", code="swap_post")
    if (
        data.people[0].entity_id != post["entity_id"]
        or data.people[0].profile_revision != post["profile_revision"]
    ):
        raise InvalidOperation(
            "O primeiro influencer deve ser o da revisão usada pelo post.", code="swap_post"
        )
    motion = motion_row(conn, data.motion_id)
    if (
        motion["project_id"] != project_id
        or motion["revision"] != data.motion_revision
        or post["motion_revision"] != data.motion_revision
    ):
        raise InvalidOperation("O movimento mudou; atualize o post e releia.", code="swap_stale")
    if motion["rights"] == "research_only":
        raise InvalidOperation("Só pesquisa nunca entra em troca.", code="motion_research_only")
    if data.engine == "flow_omni" and motion["check_anonymous_person"] != 1:
        # T60: o Flow recusou duas vezes o vídeo do estádio (jogador real) por “pessoas famosas”, mesmo com prompt neutro.
        raise InvalidOperation(
            "Figura pública no vídeo: o Flow Omni recusa trocar a pessoa." if motion["check_anonymous_person"] == 0
            else "Confira se a pessoa do vídeo é anônima (não é figura pública): o Flow Omni recusa figura pública.",
            code="swap_public_figure",
        )
    span = motion["trim_end_us"] - motion["trim_start_us"]
    if span < 4_000_000 or (data.engine != "flow_omni" and span > 10_000_000):
        raise InvalidOperation("Troca exige ao menos 4 s; simulado/Genjutsu aceitam até 10 s.", code="swap_duration")
    if (
        motion["rights"] == "licensed"
        and not motion["rights_note"].strip()
        or motion["rights"] == "own"
        and not motion["performer"].strip()
    ):
        raise InvalidOperation("Registre licença ou adulto que autorizou o uso.", code="swap_rights")
    if data.keep_audio and not motion["has_audio"]:
        raise InvalidOperation("O vídeo não tem áudio original.", code="swap_audio")
    lib = load_library(conn, project_id)
    people, all_images, seen = [], [], set()
    for person in data.people:
        if person.entity_id in seen:
            raise InvalidOperation("Escolha influencers distintos.", code="swap_people")
        seen.add(person.entity_id)
        entity = character_row(conn, person.entity_id)
        profile = view_in(conn, store, entity, lib)
        revision = profile.shown
        if (
            entity["project_id"] != project_id
            or revision is None
            or revision.status != "approved"
            or revision.revision != person.profile_revision
            or profile.shown_needs_review
        ):
            raise InvalidOperation(
                "Cada influencer exige ficha aprovada em vigor, sem fontes alteradas.", code="swap_profile"
            )
        ids = list(
            dict.fromkeys([revision.look.master_reference_id] + [v.reference_id for v in revision.look.views])
        )
        images = []
        for ref_id in ids:
            asset = lib.assets[lib.references[ref_id]["asset_id"]]
            path = store.resolve(
                project_id=project_id,
                storage=asset["storage"],
                relative_path=asset["relative_path"],
                linked_root=None,
            )
            if not path.is_file() or sha256_file(path)[0] != asset["sha256"]:
                raise InvalidOperation(
                    "Uma imagem aprovada está ausente ou mudou no disco.", code="swap_image"
                )
            images.append({"asset_id": asset["id"], "path": str(path), "sha256": asset["sha256"]})
        all_images += images
        body_ref_id = next((v.reference_id for v in revision.look.views if v.view == "corpo_inteiro"),
                           revision.look.master_reference_id)
        body_image = images[ids.index(body_ref_id)]
        people.append(
            {
                "entity_id": entity["id"],
                "name": entity["name"],
                "revision": revision.revision,
                "replace": person.replace,
                "images": images,
                "body_reference": {"path": body_image["path"], "sha256": body_image["sha256"],
                                   "revision": revision.revision, "name": entity["name"]},
                "fields": revision.fields.model_dump(mode="json"),
                "appearance": (lib.variants[revision.look.variant_id]["variant_spec"]
                               if revision.look.variant_id else entity["identity_spec"]),
            }
        )
    if not 1 <= len(all_images) <= 8:
        raise InvalidOperation(
            "Imagem-mestra e vistas dos personagens juntas devem ter de 1 a 8 imagens.", code="swap_images"
        )
    original, _ = file_of(store, motion, "original")
    if sha256_file(original)[0] != motion["original_sha256"]:
        raise InvalidOperation("O vídeo original mudou no disco.", code="swap_source")
    return {
        "people": people,
        "source": str(original),
        "sha256": motion["original_sha256"],
        "start_us": motion["trim_start_us"],
        "end_us": motion["trim_end_us"],
        "width": motion["width"],
        "height": motion["height"],
        "rights": motion["rights"],
        "rights_note": motion["rights_note"],
    }


MODELS = {"flow_omni": "Omni 1.1 Flash", "genjutsu": "Genjutsu", "simulado": "simulado"}


def price(settings, config, engine, duration, resolution, start_us, end_us):
    """(centavos USD, créditos do Flow) do pedido. Cálculo único: ``propose`` grava e ``quote`` mostra este valor.

    Flow Omni: o menor número de trechos de até 10 s (``flow_omni.segment_count``) × créditos por trecho."""
    if engine == "flow_omni":
        from . import flow_omni

        return 0, flow_omni.segment_count(start_us, end_us) * config.flow_chunk_credits
    rate = config.rate_480 if resolution == "480p" else config.rate_720
    return engine_for(engine, settings).estimate(duration, rate), 0


def quote(db, store, settings, project_id, motion_id, engine, duration, resolution, entity_id=None):
    """Preço do pedido antes de existir (só lê, não grava): a tela mostra este número no botão e a pessoa confirma
    exatamente ele em ``send``, que o compara com o que ``propose`` gravou. Flow Omni: também onde caem as emendas
    (o mesmo plano que ``propose`` usa para cortar), para a pessoa ver antes de confirmar."""
    flow = engine == "flow_omni"
    if not flow and duration not in (5, 10):
        raise InvalidOperation("Duração de 5 ou 10 s.", code="swap_duration")
    with db.read() as conn:
        config = config_in(conn, project_id)
        motion = motion_row(conn, motion_id)
        if motion["project_id"] != project_id:
            raise InvalidOperation("O vídeo de movimento é de outro projeto.", code="swap_stale")
        start, end = motion["trim_start_us"], motion["trim_end_us"]
        cents, credits = price(settings, config, engine, duration, resolution, start, end)
        reserved = _project_reserved(conn, project_id, "reserved_credits" if flow else "reserved_cents")
    seams = []
    if flow:
        from . import flow_omni

        original, _ = file_of(store, motion, "original")
        plan = flow_omni.plan_seams(settings, original, start, end)
        seams = [{k: s[k] for k in flow_omni.SEAM_FIELDS} for s in plan["seams"]]
    ceiling = config.flow_ceiling_credits if flow else config.ceiling_cents
    return {
        "engine": engine,
        "model": MODELS[engine],
        "estimate_cents": cents,
        "estimate_credits": credits,
        "duration_s": (end - start) / 1e6 if flow else duration,
        "resolution": "720p" if flow else resolution,
        "segments": len(seams) + 1,
        "seams": seams,
        # Falso: o clique de confirmação autoriza este valor como teto só deste pedido; o do projeto não muda.
        "project_covers": reserved + (credits if flow else cents) <= ceiling,
        "body_compatibility": ([body.motion_compatibility(db, store, settings, motion_id, entity_id)] if entity_id else []),
    }


def propose(db, store, settings, project_id, data: SwapPropose, actor, actor_kind):
    try:
        request_id = str(uuid.UUID(data.id))
    except ValueError as exc:
        raise InvalidOperation("O pedido exige UUID.", code="swap_id") from exc
    intent = data.model_dump(mode="json") | {"id": request_id}
    with db.transaction() as conn:
        existing = conn.execute("SELECT * FROM influencer_swaps WHERE id=?", (request_id,)).fetchone()
        if existing:
            if existing["project_id"] != project_id or json.loads(existing["intent_json"]) != intent:
                raise InvalidOperation(
                    "Chave de intenção já usada com outro pedido.", code="swap_idempotency"
                )
            return public(conn, existing)
        config = config_in(conn, project_id)
        snapshot = _snapshot(conn, store, project_id, data)
        snapshot["body_compatibility"] = [
            body.motion_compatibility(db, store, settings, data.motion_id, p.entity_id) for p in data.people
        ]
        if data.engine == "flow_omni":
            from . import flow_omni
            packages = flow_omni.prepare_package(settings, folder_of(store, {"project_id": project_id, "id": request_id}), snapshot)
        start, end = snapshot["start_us"], snapshot["end_us"]
        estimate, credits = price(settings, config, data.engine, data.duration, data.resolution, start, end)
        now = utc_now()
        conn.execute(
            "INSERT INTO influencer_swaps (id,project_id,post_id,intent_json,snapshot_json,engine,estimate_cents,estimate_credits,state,author,author_kind,created_at,updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,'draft',?,?,?,?)",
            (
                request_id,
                project_id,
                data.post_id,
                dumps(intent),
                dumps(snapshot),
                data.engine,
                estimate,
                credits,
                actor,
                actor_kind,
                now,
                now,
            ),
        )
        if data.engine == "flow_omni":
            flow_omni.insert_segments(conn, request_id, packages)
        log(conn, row_of(conn, request_id), "draft", actor)
        conn.execute("UPDATE influencer_swaps SET state='awaiting_confirmation' WHERE id=?", (request_id,))
        log(
            conn,
            row_of(conn, request_id),
            "awaiting_confirmation",
            actor,
            {"estimate_cents": estimate, "price_confirmed": config.price_confirmed},
        )
        return public(conn, row_of(conn, request_id))


def send(db, store, settings, request_id, actor, actor_kind, amount=None, request_ceiling=False):
    """Confirma e envia. Motor pago: só pessoa, com o valor exato calculado aqui. Se o teto do projeto não cobre,
    ``request_ceiling`` (o clique “Confirmar e enviar” do Novo vídeo) autoriza esse valor como teto só deste pedido;
    sem ele, recusa como antes. O teto do projeto nunca muda aqui."""
    with db.transaction() as conn:
        row = row_of(conn, request_id)
        if row["engine"] != "simulado" and actor_kind != "human":
            raise InvalidOperation("Agente pode propor, nunca confirmar gasto.", code="swap_human_only")
        if row["state"] in ("ready", "failed"):
            return public(conn, row)
        if row["state"] == "awaiting_confirmation":
            data = SwapPropose.model_validate_json(row["intent_json"])
            _snapshot(conn, store, row["project_id"], data)
            own = None
            if row["engine"] != "simulado":
                flow = row["engine"] == "flow_omni"
                if not flow:
                    Genjutsu().headers()
                expected = Decimal(row["estimate_credits"]) if flow else Decimal(row["estimate_cents"]) / 100
                try:
                    value = Decimal(amount or "")
                    valid = value.is_finite() and value == expected
                except InvalidDecimal:
                    valid = False
                if not valid:
                    expected_text = "os créditos estimados" if flow else "o valor estimado em USD"
                    raise InvalidOperation(f"Digite exatamente {expected_text}.", code="swap_confirmation")
                config = config_in(conn, row["project_id"])
                estimate, column, ceiling = (
                    (row["estimate_credits"], "reserved_credits", config.flow_ceiling_credits)
                    if flow
                    else (row["estimate_cents"], "reserved_cents", config.ceiling_cents)
                )
                if _project_reserved(conn, row["project_id"], column) + estimate > ceiling:
                    if not request_ceiling:
                        what = "o teto de créditos" if flow else "o teto do projeto"
                        raise InvalidOperation(f"O pedido ultrapassa {what}.", code="swap_ceiling")
                    own = estimate
                if flow:
                    conn.execute("UPDATE influencer_swaps SET reserved_credits=? WHERE id=?", (estimate, request_id))
            conn.execute(
                "UPDATE influencer_swaps SET state='sent',reserved_cents=?,request_ceiling=?,confirmed_by=?,"
                "updated_at=? WHERE id=?",
                (row["estimate_cents"], own, actor, utc_now(), request_id),
            )
            details = {"reserved_cents": row["estimate_cents"], "actor_kind": actor_kind}
            if row["engine"] != "simulado":
                details |= {"confirmed_amount": str(amount), "request_ceiling": own}
            log(conn, row, "sent", actor, details)
        elif row["state"] == "sent":
            log(conn, row, "resume_requested", actor)
        job, _ = enqueue_job_in(
            conn,
            kind=KIND,
            project_id=row["project_id"],
            input_revision=1,
            idempotency_key=request_id,
            params={"request_id": request_id},
        )
        conn.execute("UPDATE influencer_swaps SET job_id=? WHERE id=?", (job.id, request_id))
        return public(conn, row_of(conn, request_id))


def _failed_before_send(conn, row):
    from . import flow_omni

    return flow_omni.failed_before_send(conn, row)


def retry(db, store, request_id, actor, actor_kind, amount):
    """“Tentar de novo” (T44): pedido do Flow que falhou ANTES do clique de envio volta à fila com o mesmo pacote.
    Só pessoa, confirmando de novo o mesmo valor; a reserva volta e o teto é conferido como no envio."""
    from . import flow_omni

    if actor_kind != "human":
        raise InvalidOperation("Agente pode propor, nunca confirmar gasto.", code="swap_human_only")
    with db.transaction() as conn:
        row = row_of(conn, request_id)
        if not flow_omni.failed_before_send(conn, row):
            raise InvalidOperation(
                "Só pedido do Flow que falhou antes do envio pode tentar de novo; faça um pedido novo.", code="swap_state"
            )
        try:
            valid = Decimal(amount or "") == Decimal(row["estimate_credits"])
        except InvalidDecimal:
            valid = False
        if not valid:
            raise InvalidOperation("Digite exatamente os créditos estimados.", code="swap_confirmation")
        _snapshot(conn, store, row["project_id"], SwapPropose.model_validate_json(row["intent_json"]))
        if row["request_ceiling"] is None:
            config = config_in(conn, row["project_id"])
            if _project_reserved(conn, row["project_id"], "reserved_credits") - row["reserved_credits"] + row["estimate_credits"] > config.flow_ceiling_credits:
                raise InvalidOperation("O pedido ultrapassa o teto de créditos.", code="swap_ceiling")
        conn.execute("UPDATE influencer_swap_segments SET state='ready' WHERE request_id=? AND state='failed'", (request_id,))
        conn.execute(
            "UPDATE influencer_swaps SET state='sent',error=NULL,reserved_credits=?,flow_link_id=NULL,updated_at=? WHERE id=?",
            (row["estimate_credits"], utc_now(), request_id),
        )
        log(conn, row, "retry", actor, {"confirmed_amount": str(amount), "previous_error": row["error"]})
        return public(conn, row_of(conn, request_id))


def folder_of(store, row):
    return store.project_dir(row["project_id"]) / "influencer" / "trocas" / row["id"]


def process(db, store, settings, request_id, transport=None):
    """Um avanço retomável; motor pago só chega aqui depois de reserva/confirmador persistidos."""
    with db.read() as conn:
        row = dict(row_of(conn, request_id))
    if row["state"] != "sent":
        return get(db, request_id)
    if row["engine"] == "flow_omni":
        from . import flow_omni
        return flow_omni.advance(db, store, settings, request_id)
    folder = folder_of(store, row)
    folder.mkdir(parents=True, exist_ok=True)
    data = json.loads(row["intent_json"])
    snapshot = json.loads(row["snapshot_json"])
    engine = engine_for(row["engine"], settings, transport)
    try:
        if not row["submission_json"]:
            source = Path(snapshot["source"])
            if sha256_file(source)[0] != snapshot["sha256"]:
                raise InvalidOperation("Vídeo mudou depois da confirmação.", code="swap_source")
            tier = 480 if data["resolution"] == "480p" else 720
            # Formato segue a fonte. 4 s → 5 s: segura último quadro; áudio é completado com silêncio.
            audio = ["-map", "0:a:0", "-af", "apad", "-c:a", "aac"] if data["keep_audio"] else ["-an"]
            _ffmpeg(
                settings,
                [
                    "-ss",
                    str(snapshot["start_us"] / 1e6),
                    "-t",
                    str((snapshot["end_us"] - snapshot["start_us"]) / 1e6),
                    "-i",
                    str(source),
                    "-vf",
                    f"scale=-2:{tier},tpad=stop_mode=clone:stop_duration=10",
                    "-t",
                    str(data["duration"]),
                    "-map",
                    "0:v:0",
                    *audio,
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(folder / "source.mp4"),
                ],
            )
            images, prompt = [], []
            for p in snapshot["people"]:
                start = len(images) + 1
                for image in p["images"]:
                    path = Path(image["path"])
                    if sha256_file(path)[0] != image["sha256"]:
                        raise InvalidOperation("Imagem mudou depois da confirmação.", code="swap_image")
                    target = folder / f"image-{len(images) + 1}{path.suffix}"
                    shutil.copyfile(path, target)
                    images.append(target)
                prompt.append(
                    f"Replace {p['replace']} with {p['name']}, image references {start}–{len(images)}. Preserve scene and motion."
                )
            submission = engine.prepare(
                folder / "source.mp4",
                images
                if row["engine"] == "genjutsu"
                else [
                    images[sum(len(x["images"]) for x in snapshot["people"][:i])]
                    for i in range(len(snapshot["people"]))
                ],
                "\n".join(prompt),
                data["resolution"],
            )
            with db.transaction() as conn:
                conn.execute(
                    "UPDATE influencer_swaps SET submission_json=? WHERE id=?",
                    (dumps(submission), request_id),
                )
            row["submission_json"] = dumps(submission)
        if not row["remote_id"]:
            handle = engine.send(request_id, json.loads(row["submission_json"]), folder)
            with db.transaction() as conn:
                conn.execute(
                    "UPDATE influencer_swaps SET remote_id=?,error=NULL WHERE id=?", (handle, request_id)
                )
            row["remote_id"] = handle
        result = engine.query(row["remote_id"], folder)
        if result["status"] in ("failed", "nsfw", "canceled", "cancelled"):
            raise InvalidOperation("O provedor recusou ou falhou no pedido.", code="swap_provider_failed")
        if result["status"] != "completed":
            return get(db, request_id)
        engine.download(result, folder / "raw.mp4")
        # A API não possui opção de áudio: substitui pelo áudio original preparado, ou remove.
        _ffmpeg(
            settings,
            [
                "-i",
                str(folder / "raw.mp4"),
                "-i",
                str(folder / "source.mp4"),
                "-map",
                "0:v:0",
                *(["-map", "1:a:0", "-c:a", "aac"] if data["keep_audio"] else ["-an"]),
                "-c:v",
                "copy",
                "-t",
                str(data["duration"]),
                "-movflags",
                "+faststart",
                str(folder / "video.mp4"),
            ],
        )
        measured = probe_media(folder / "video.mp4", settings)
        if abs(measured.duration_us - data["duration"] * 1_000_000) > 200_000:
            raise InvalidOperation("Resultado com duração diferente da pedida.", code="swap_result")
        _ffmpeg(
            settings,
            [
                "-i",
                str(folder / "video.mp4"),
                "-vf",
                f"fps=1,scale=180:-2,tile=5x{(data['duration'] + 4) // 5}",
                "-frames:v",
                "1",
                "-q:v",
                "3",
                str(folder / "sheet.jpg"),
            ],
        )
        with db.transaction() as conn:
            conn.execute(
                "UPDATE influencer_swaps SET state='ready',error=NULL,updated_at=? WHERE id=?",
                (utc_now(), request_id),
            )
            log(
                conn,
                row,
                "ready_candidate",
                row["confirmed_by"],
                {"sha256": sha256_file(folder / "video.mp4")[0], "sheet_fps": 1},
            )
    except Exception as exc:
        # Mensagens externas, URLs e credenciais nunca chegam ao banco, logs ou respostas.
        ambiguous = row["engine"] == "genjutsu" and not isinstance(exc, DomainError)
        message = (
            "Comunicação interrompida; retome com a mesma intenção, sem novo gasto."
            if ambiguous
            else f"Falha na troca: {exc.message}"
            if isinstance(exc, DomainError)
            else "Falha na troca; confira fontes e ferramentas, ou refaça como nova intenção."
        )
        with db.transaction() as conn:
            conn.execute(
                "UPDATE influencer_swaps SET state=?,error=?,updated_at=? WHERE id=?",
                ("sent" if ambiguous else "failed", message, utc_now(), request_id),
            )
            log(conn, row, "interrupted" if ambiguous else "failed", row["confirmed_by"])
        if ambiguous:
            raise InvalidOperation(message, code="swap_resume") from None
    body.record_result(db, store, settings, request_id)
    return get(db, request_id)


def review(db, request_id, decision, note, actor, actor_kind):
    if actor_kind != "human":
        raise InvalidOperation("Conferência de identidade e decisão são humanas.", code="swap_human_only")
    with db.transaction() as conn:
        row = row_of(conn, request_id)
        if row["state"] != "ready":
            raise InvalidOperation("Só resultado pronto pode ser conferido.", code="swap_state")
        conn.execute(
            "UPDATE influencer_swaps SET review=?,reviewed_by=?,updated_at=? WHERE id=?",
            (decision, actor, utc_now(), request_id),
        )
        log(conn, row, "review_" + decision, actor, {"note": note})
    return get(db, request_id)


def result_file(db, store, request_id, which):
    with db.read() as conn:
        row = row_of(conn, request_id)
        folder = folder_of(store, row)
    names = {"video": "video.mp4", "sheet": "sheet.jpg"}
    if which.startswith("image-"):
        images = [image for p in json.loads(row["snapshot_json"])["people"] for image in p["images"]]
        names.update(
            {f"image-{i + 1}": f"image-{i + 1}{Path(image['path']).suffix}" for i, image in enumerate(images)}
        )
    if row["state"] != "ready" or which not in names or not (folder / names[which]).is_file():
        raise NotFound("Resultado não disponível.")
    return folder / names[which]


class SwapHandlers:
    def __init__(self, db, store, settings):
        self.db, self.store, self.settings = db, store, settings

    def as_dict(self):
        return {KIND: self.steps}

    def steps(self, job):
        def run(ctx):
            while True:
                ctx.check_cancel()
                result = process(self.db, self.store, self.settings, job.params["request_id"])
                if result["state"] in ("ready", "failed"):
                    return {"request_id": result["id"], "state": result["state"]}
                ctx.progress(0.5, "Aguardando resultado da troca.")
                time.sleep(3)

        # Interrupções pedem Retomar na UI; chave/corpo persistidos impedem envio duplicado.
        return [Step("swap", "Trocar a pessoa", run, manual_resume=True)]
