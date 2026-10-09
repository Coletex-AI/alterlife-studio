"""Edição profissional (F2-27): plano por revisões, trilhas locais, pedido do MP4 editado e revisão dos 7 itens.

Nada aqui altera a montagem, as saídas, as aprovações ou os arquivos do projeto: o MP4 editado é um arquivo novo em
``edicao/geradas/<tarefa>/``, feito a partir do MP4 final do projeto (conferido pelo hash registrado). “Pronto para
postar” é só uma marcação do revisor; nada é publicado.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import uuid
from pathlib import Path, PurePosixPath
from typing import Any

from ..config import Settings
from ..domain.assembly import AssemblyOutputView, PreviewStarted, TimelineView
from ..domain.editing import (
    LUFS_RANGE,
    MAX_PEAK_DBTP,
    REVIEW_ITEMS,
    EditDraft,
    EditingView,
    EditPlan,
    EditPlanRevision,
    EditPlanSave,
    EditRenderRequest,
    EditRenderView,
    EditReviewIn,
    EditSourceOption,
    EditTrackView,
    ReviewItemView,
)
from ..domain.errors import ImportRejected, InvalidOperation, NotFound, RevisionConflict, ToolUnavailable
from ..jobs import service as jobs
from ..jobs.process import ProcessTimeout, run_process
from ..library.images import clean_original_name
from ..media.probe import find_ffprobe
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore, sha256_file
from ..storyboard.queries import project_row
from ..timeline.service import get_timeline
from .draft import build_draft
from .render import to_edit_time

KIND_RENDER_EDIT = "render_edicao"
SOURCE_KINDS = ("final_mp4", "segment_final_mp4")
MAX_TRACK_BYTES = 200 * 1024 * 1024
AUDIO_SUFFIXES = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus"}
STATUS_LABELS = {"gerado": "gerado (a revisar)", "pronto_para_postar": "pronto para postar"}
RENDER_FILES = {"video", "folha", "folha-inicio", "legendas"}
TOLERANCE_S = 0.05


def render_folder(store: MediaStore, project_id: str, job_id: str) -> Path:
    return store.project_dir(project_id) / "edicao" / "geradas" / job_id


def sfx_folder(store: MediaStore, project_id: str) -> Path:
    from .render import SFX_VERSION  # noqa: PLC0415

    return store.project_dir(project_id) / "edicao" / f"efeitos-v{SFX_VERSION}"


def plan_dump(plan: EditPlan) -> dict[str, Any]:
    """O plano no formato do PLANO (sem campos vazios): o que o editor executa e o que fica congelado."""
    return plan.model_dump(mode="json", exclude_none=True)


# ------------------------------------------------------------------ leitura


def _sources(timeline: TimelineView) -> list[AssemblyOutputView]:
    return [o for o in timeline.outputs if o.kind in SOURCE_KINDS and o.file_name and o.sha256]


def _source_option(o: AssemblyOutputView) -> EditSourceOption:
    segment = o.segment or {}
    positions = segment.get("block_positions") or []
    where = f" · trecho {positions[0]:02d}–{positions[-1]:02d}" if positions else ""
    label = f"MP4 final{where} de {o.created_at[:16].replace('T', ' ')}" + (
        "" if o.current else " (montagem mudou)"
    )
    return EditSourceOption(
        output_id=o.id, kind=o.kind, label=label, file_name=o.file_name,
        duration_us=(o.measured or {}).get("video_us"), current=o.current, created_at=o.created_at,
    )  # fmt: skip


def _track_view(row: sqlite3.Row) -> EditTrackView:
    return EditTrackView(
        id=row["id"], name=row["name"], original_name=row["original_name"], sha256=row["sha256"],
        size_bytes=row["size_bytes"], duration_us=row["duration_us"], series_original=bool(row["series_original"]),
        origin_note=row["origin_note"], actor=row["actor"], created_at=row["created_at"],
    )  # fmt: skip


def _tracks(conn: sqlite3.Connection, project_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM edit_tracks WHERE project_id = ? ORDER BY created_at DESC", (project_id,)
    ).fetchall()


def plan_revision(row: sqlite3.Row) -> EditPlanRevision:
    return EditPlanRevision(
        revision=row["revision"], plan=EditPlan.model_validate(json.loads(row["plan_json"])), actor=row["actor"],
        actor_kind=row["actor_kind"], note=row["note"], created_at=row["created_at"],
    )  # fmt: skip


def _plans(conn: sqlite3.Connection, project_id: str, limit: int = 20) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM edit_plans WHERE project_id = ? ORDER BY revision DESC LIMIT ?", (project_id, limit)
    ).fetchall()


def on_target(medidas: dict[str, Any]) -> bool:
    level, peak = medidas.get("I_LUFS"), medidas.get("pico_dBTP")
    return (
        level is not None
        and LUFS_RANGE[0] <= level <= LUFS_RANGE[1]
        and peak is not None
        and peak <= MAX_PEAK_DBTP
    )


def _auto_checks(details: dict[str, Any]) -> dict[int, tuple[bool, str]]:
    """Itens 5 e 7 da revisão que dá para conferir pelas medidas e pelo plano (os outros são só no olho)."""
    m = details.get("medidas") or {}
    level, peak = m.get("I_LUFS"), m.get("pico_dBTP")
    audio = (
        on_target(m),
        f"medido: {level:.1f} LUFS, pico {peak:.1f} dBTP".replace(".", ",")
        if level is not None and peak is not None
        else "o volume não foi medido",
    )
    duration = details.get("duracao") or {}
    lost = duration.get("falas_cortadas") or []
    ok = duration.get("cabe", False) and not lost
    note = (
        f"{duration.get('editado_s', 0):.2f} s editado; master {duration.get('master_s', 0):.2f} s − corte "
        f"{duration.get('corte_s', 0):.2f} s".replace(".", ",")
    )
    if lost:
        note += f"; {len(lost)} fala(s) passam do fim: " + "; ".join(f"“{t}”" for t in lost[:3])
    return {5: audio, 7: (ok, note)}


def _review_items(review: dict[str, Any] | None, details: dict[str, Any] | None) -> list[ReviewItemView]:
    stored = {i["key"]: i for i in (review or {}).get("items", [])}
    auto = _auto_checks(details) if details is not None else {}
    out = []
    for key, title, description in REVIEW_ITEMS:
        item = stored.get(key) or {}
        check = auto.get(key)
        out.append(ReviewItemView(
            key=key, title=title, description=description, ok=item.get("ok"), note=item.get("note"),
            auto=check[0] if check else None, auto_note=check[1] if check else None,
        ))  # fmt: skip
    return out


def _file_ok(store: MediaStore, row: sqlite3.Row, *, by_hash: bool = False) -> bool:
    """O MP4 editado ainda está no disco: pelo tamanho na leitura; pelo hash ao marcar “pronto para postar”."""
    path = store.project_dir(row["project_id"]) / row["relative_path"]
    if not path.is_file() or path.stat().st_size != row["size_bytes"]:
        return False
    return not by_hash or sha256_file(path)[0] == row["sha256"]


def _render_view(store: MediaStore, row: sqlite3.Row, track_names: dict[str, str]) -> EditRenderView:
    details = json.loads(row["details_json"])
    review = json.loads(row["review_json"]) if row["review_json"] else None
    items = _review_items(review, details)
    file_ok = _file_ok(store, row)
    blockers = []
    if not file_ok:
        blockers.append("O arquivo do MP4 editado não está mais lá (ou mudou): gere de novo.")
    blockers += [f"Item {i.key} ({i.title}): a conferência automática não passou — {i.auto_note}."
                 for i in items if i.auto is False]  # fmt: skip
    blockers += [f"Item {i.key} ({i.title}): ainda não está ✔." for i in items if i.ok is not True]
    medidas = details.get("medidas") or {}
    return EditRenderView(
        id=row["id"], job_id=row["job_id"], plan_revision=row["plan_revision"], plan=json.loads(row["plan_json"]),
        source_output_id=row["source_output_id"], track_id=row["track_id"],
        track_name=track_names.get(row["track_id"] or ""), file_name=PurePosixPath(row["relative_path"]).name,
        sha256=row["sha256"], size_bytes=row["size_bytes"], duration_us=row["duration_us"], measures=medidas,
        on_target=on_target(medidas), file_ok=file_ok, review=items, review_note=(review or {}).get("note"),
        status=row["status"], status_label=STATUS_LABELS[row["status"]], ready_blockers=blockers,
        reviewed_by=row["reviewed_by"], reviewed_kind=row["reviewed_kind"], reviewed_at=row["reviewed_at"],
        actor=row["actor"], created_at=row["created_at"],
    )  # fmt: skip


def plan_problems(
    plan: EditPlan, sources: dict[str, AssemblyOutputView], tracks: dict[str, sqlite3.Row]
) -> list[str]:
    """O que impede gerar este plano (fonte, trilha e tempos dentro do vídeo editado)."""
    problems: list[str] = []
    source = sources.get(plan.fonte_id or "")
    if plan.fonte_id is None:
        problems.append("Escolha o MP4 final de origem (fonte).")
    elif source is None:
        problems.append(
            "A fonte do plano não é um MP4 final deste projeto (ou o arquivo não está registrado)."
        )
    if plan.musica.trilha_id and plan.musica.trilha_id not in tracks:
        problems.append("A trilha do plano não é uma trilha deste projeto.")
    dur = plan.duracao_s
    if source is not None:
        master_us = (source.measured or {}).get("video_us")
        if master_us and dur > master_us / 1_000_000 - plan.corte_inicio_s + TOLERANCE_S:
            problems.append(
                f"Duração {dur:g} s passa do MP4 final menos o corte inicial "
                f"({master_us / 1_000_000 - plan.corte_inicio_s:.2f} s)."
            )
    p = to_edit_time(plan_dump(plan))
    for f in p.get("falas", []):
        if f["fim"] <= 0:
            problems.append(f"A fala “{f['texto'][:40]}” fica antes do corte inicial: tire-a do plano.")
        elif f["inicio"] >= dur:
            problems.append(f"A fala “{f['texto'][:40]}” começa depois do fim do vídeo editado.")
    for lista, label in (("batidas", "Batida"), ("cortes", "Corte"), ("nomes", "Etiqueta")):
        for b in p.get(lista, []):
            if b["t"] < 0 or b["t"] >= dur:
                problems.append(f"{label} em {b['t']:g} s fica fora do vídeo editado (0 a {dur:g} s).")
    if p.get("cta_final") and not 0 <= p["cta_final"]["inicio"] < dur:
        problems.append("A chamada final começa fora do vídeo editado.")
    if p.get("gancho") and p["gancho"]["fim"] > dur:
        problems.append("O gancho passa do fim do vídeo editado.")
    return problems


def load_context(
    db: Database, store: MediaStore, project_id: str
) -> tuple[TimelineView, dict[str, AssemblyOutputView], dict[str, sqlite3.Row]]:
    """Linha do tempo, MP4 finais do projeto (id → saída) e trilhas (id → linha)."""
    timeline = get_timeline(db, store, project_id)
    sources = {o.id: o for o in _sources(timeline)}
    with db.read() as conn:
        tracks = {r["id"]: r for r in _tracks(conn, project_id)}
    return timeline, sources, tracks


def editing_view(db: Database, store: MediaStore, project_id: str) -> EditingView:
    timeline, sources, tracks = load_context(db, store, project_id)
    with db.read() as conn:
        plans = [plan_revision(r) for r in _plans(conn, project_id)]
        renders = conn.execute(
            "SELECT * FROM edit_renders WHERE project_id = ? ORDER BY created_at DESC", (project_id,)
        ).fetchall()
    names = {tid: r["name"] for tid, r in tracks.items()}
    latest = plans[0] if plans else None
    return EditingView(
        project_id=project_id, plan=latest, revisions=plans,
        sources=[_source_option(o) for o in sources.values()],
        tracks=[_track_view(r) for r in tracks.values()],
        renders=[_render_view(store, r, names) for r in renders],
        problems=plan_problems(latest.plan, sources, tracks) if latest else ["Ainda não há plano de edição."],
        review_items=_review_items(None, None),
    )  # fmt: skip


def draft_plan(db: Database, store: MediaStore, project_id: str, source_id: str | None) -> EditDraft:
    timeline, sources, tracks = load_context(db, store, project_id)
    if not sources:
        raise InvalidOperation(
            "Este projeto ainda não tem MP4 final: exporte o MP4 final na Montagem antes de editar.",
            code="no_final_mp4",
        )
    if source_id is not None and source_id not in sources:
        raise NotFound("MP4 final não encontrado neste projeto.", output_id=source_id)
    source = sources[source_id] if source_id else next(iter(sources.values()))
    series = next((tid for tid, r in tracks.items() if r["series_original"]), None)
    with db.read() as conn:
        return build_draft(conn, project_id, timeline, source, series)


# ------------------------------------------------------------------ plano


def save_plan(
    db: Database, store: MediaStore, project_id: str, body: EditPlanSave, actor: str, actor_kind: str
) -> EditingView:
    """Grava uma revisão nova do plano (a anterior fica no histórico). Recusa se outra revisão entrou depois da que
    a pessoa (ou o agente) viu. Plano com problema pode ser gravado; só não pode ser gerado."""
    kind = "agent" if actor_kind == "agent" else "human"
    now = utc_now()
    with db.transaction() as conn:
        project_row(conn, project_id)
        latest = (
            conn.execute(
                "SELECT MAX(revision) FROM edit_plans WHERE project_id = ?", (project_id,)
            ).fetchone()[0]
            or 0
        )
        if latest != body.expected_revision:
            raise RevisionConflict(
                f"O plano mudou (revisão {latest}) depois da revisão que você viu ({body.expected_revision}): nada "
                "foi gravado. Recarregue e confira.",
                current_revision=latest,
            )
        revision = latest + 1
        conn.execute(
            "INSERT INTO edit_plans (project_id, revision, plan_json, actor, actor_kind, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (project_id, revision, dumps(plan_dump(body.plan)), actor, kind, body.note, now),
        )
        p = body.plan
        record_history(
            conn, project_id, "edit_plan_saved",
            f"Plano de edição rev. {revision}: {len(p.falas)} fala(s), {len(p.batidas)} batida(s), "
            f"{len(p.cortes)} corte(s), {len(p.nomes)} etiqueta(s).",
            actor, subject_type="edit_plan", subject_id=project_id, subject_revision=revision,
            details={"actor_kind": kind}, now=now,
        )  # fmt: skip
    return editing_view(db, store, project_id)


# ------------------------------------------------------------------ trilhas


def _probe_audio(settings: Settings, path: Path) -> int:
    ffprobe = find_ffprobe(settings)
    if ffprobe is None:
        raise ToolUnavailable("ffprobe não encontrado (ele vem com o FFmpeg).", code="ffprobe_missing")
    try:
        run = run_process(
            [ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type:format=duration",
             "-of", "json", str(path)],
            timeout_s=60,
        )  # fmt: skip
    except ProcessTimeout as exc:
        raise ImportRejected("O ffprobe não terminou de ler a trilha.") from exc
    try:
        data = json.loads(run.stdout_tail or "{}")
    except json.JSONDecodeError:
        data = {}
    streams = data.get("streams") or []
    duration = (data.get("format") or {}).get("duration")
    if run.returncode != 0 or not streams or not duration:
        raise ImportRejected(
            "Este arquivo não é um áudio que o FFmpeg reconheça (sem trilha de som ou sem duração)."
        )
    return int(float(duration) * 1_000_000)


def import_track(
    db: Database, store: MediaStore, settings: Settings, project_id: str, file: Path, *, original_name: str | None,
    name: str, origin_note: str, series_original: bool, actor: str,
) -> EditTrackView:  # fmt: skip
    """Guarda a trilha como chegou (arquivo local enviado pelo usuário). Sem origem declarada, nada é gravado."""
    name, origin_note = name.strip(), origin_note.strip()
    if not name or not origin_note:
        raise InvalidOperation("Dê um nome à trilha e diga de onde ela vem (sem música de terceiros).",
                               code="track_fields")  # fmt: skip
    with db.read() as conn:
        project_row(conn, project_id)
    duration_us = _probe_audio(settings, file)
    track_id = str(uuid.uuid4())
    clean = clean_original_name(original_name)
    suffix = PurePosixPath(clean or "").suffix.lower()
    relative = (
        PurePosixPath("edicao") / "trilhas" / f"{track_id}{suffix if suffix in AUDIO_SUFFIXES else '.audio'}"
    )
    target = store.project_dir(project_id) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(file, target)
    digest, size = sha256_file(target)
    now = utc_now()
    try:
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO edit_tracks (id, project_id, name, original_name, relative_path, sha256, size_bytes, "
                "duration_us, series_original, origin_note, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (track_id, project_id, name[:120], clean, str(relative), digest, size, duration_us,
                 int(series_original), origin_note[:500], actor, now),
            )  # fmt: skip
            record_history(
                conn, project_id, "edit_track_imported",
                f"Trilha “{name[:120]}” enviada ({duration_us / 1_000_000:.1f} s"
                + (", trilha original da série" if series_original else "") + f"); origem: {origin_note[:200]}.",
                actor, subject_type="edit_track", subject_id=track_id, details={"sha256": digest}, now=now,
            )  # fmt: skip
            row = conn.execute("SELECT * FROM edit_tracks WHERE id = ?", (track_id,)).fetchone()
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return _track_view(row)


def track_file(db: Database, store: MediaStore, track_id: str) -> Path:
    with db.read() as conn:
        row = conn.execute("SELECT * FROM edit_tracks WHERE id = ?", (track_id,)).fetchone()
    if row is None:
        raise NotFound("Trilha não encontrada.", track_id=track_id)
    path = store.project_dir(row["project_id"]) / row["relative_path"]
    if not path.is_file():
        raise NotFound("O arquivo da trilha não está mais lá.", track_id=track_id)
    return path


# ------------------------------------------------------------------ pedido do MP4 editado


def start_render(
    db: Database, store: MediaStore, project_id: str, body: EditRenderRequest, actor: str, actor_kind: str
) -> PreviewStarted:
    """Põe o MP4 editado na fila, com a revisão do plano que a pessoa viu. O mesmo plano + a mesma fonte + a mesma
    trilha reaproveitam a tarefa (uma que falhou é tentada de novo)."""
    _, sources, tracks = load_context(db, store, project_id)
    with db.read() as conn:
        rows = _plans(conn, project_id, 1)
    if not rows:
        raise InvalidOperation("Grave o plano de edição antes de gerar.", code="no_plan")
    latest = plan_revision(rows[0])
    if latest.revision != body.expected_revision:
        raise RevisionConflict(
            f"O plano mudou (revisão {latest.revision}) depois da que você viu: confira antes de gerar.",
            current_revision=latest.revision,
        )
    problems = plan_problems(latest.plan, sources, tracks)
    if problems:
        raise InvalidOperation("O plano ainda não pode ser gerado: " + " ".join(problems), code="plan_problems",
                               problems=problems)  # fmt: skip
    source = sources[latest.plan.fonte_id or ""]
    track = tracks.get(latest.plan.musica.trilha_id or "")
    job, created = jobs.enqueue_job(
        db, kind=KIND_RENDER_EDIT, project_id=project_id, input_revision=latest.revision,
        idempotency_key=f"edicao:{project_id}:{latest.revision}:{source.id}:{source.sha256}:"
        f"{track['sha256'] if track else '-'}",
        params={"project_id": project_id, "plan_revision": latest.revision, "source_output_id": source.id,
                "actor": actor, "actor_kind": "agent" if actor_kind == "agent" else "human"},
    )  # fmt: skip
    return PreviewStarted(job_id=job.id, reused=not created)


# ------------------------------------------------------------------ revisão


def _render_row(conn: sqlite3.Connection, render_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM edit_renders WHERE id = ?", (render_id,)).fetchone()
    if row is None:
        raise NotFound("MP4 editado não encontrado.", render_id=render_id)
    return row


def get_render(db: Database, store: MediaStore, render_id: str) -> EditRenderView:
    with db.read() as conn:
        row = _render_row(conn, render_id)
        track = conn.execute(
            "SELECT id, name FROM edit_tracks WHERE id = ?", (row["track_id"] or "",)
        ).fetchone()
    return _render_view(store, row, {track["id"]: track["name"]} if track else {})


def review_render(
    db: Database, store: MediaStore, render_id: str, body: EditReviewIn, actor: str, actor_kind: str, *,
    reviewer: bool = True,
) -> EditRenderView:  # fmt: skip
    """Grava os ✔/✘ dos 7 itens (e a nota). “Pronto para postar” só com os 7 ✔, as conferências automáticas (áudio e
    duração) passando e o arquivo intacto; desmarcar volta para “gerado”. Um item que a conferência automática
    reprova não pode ser ✔. ``reviewer=False`` (agente pelo MCP): grava só a conferência; marcar ou desfazer “pronto
    para postar” é decisão do revisor (Claude ou Coletex)."""
    kind = "agent" if actor_kind == "agent" else "human"
    keys = [i.key for i in body.items]
    if len(set(keys)) != len(keys):
        raise InvalidOperation("Cada item da revisão aparece uma vez só.", code="review_items")
    if body.ready and not reviewer:
        raise InvalidOperation(
            "Marcar “pronto para postar” é decisão do revisor (Claude ou Coletex), na tela Edição ou na instância de "
            "agente do estúdio. Nada foi gravado.",
            code="reviewer_decision",
        )
    now = utc_now()
    with db.transaction() as conn:
        row = _render_row(conn, render_id)
        if not reviewer and row["status"] == "pronto_para_postar":
            raise InvalidOperation(
                f"Este MP4 editado já foi marcado como pronto para postar por {row['reviewed_by']}: só o revisor "
                "(Claude ou Coletex) muda a revisão dele. Nada foi gravado.",
                code="reviewer_decision",
            )
        details = json.loads(row["details_json"])
        auto = _auto_checks(details)
        stored = {
            i["key"]: i
            for i in (json.loads(row["review_json"]) if row["review_json"] else {}).get("items", [])
        }
        for item in body.items:
            if item.ok is True and item.key in auto and not auto[item.key][0]:
                raise InvalidOperation(
                    f"O item {item.key} não pode ser ✔: a conferência automática não passou ({auto[item.key][1]}). "
                    "Corrija o plano e gere de novo.",
                    code="review_auto_failed",
                )
            stored[item.key] = {"key": item.key, "ok": item.ok, "note": item.note}
        review = {"items": [stored[k] for k in sorted(stored)], "note": body.note}
        status, reviewed = "gerado", (None, None, None)
        if body.ready:
            missing = [k for k, *_ in REVIEW_ITEMS if (stored.get(k) or {}).get("ok") is not True]
            if missing:
                raise InvalidOperation(
                    "Pronto para postar só com os 7 itens ✔. Faltam: "
                    + ", ".join(str(k) for k in missing)
                    + ".",
                    code="review_incomplete",
                    missing=missing,
                )
            if not _file_ok(store, row, by_hash=True):
                raise InvalidOperation(
                    "O arquivo do MP4 editado não está mais lá (ou mudou): gere de novo.", code="file_missing"
                )
            status, reviewed = "pronto_para_postar", (actor, kind, now)
        conn.execute(
            "UPDATE edit_renders SET review_json = ?, status = ?, reviewed_by = ?, reviewed_kind = ?, reviewed_at = ? "
            "WHERE id = ?",
            (dumps(review), status, *reviewed, render_id),
        )
        ticks = " ".join(
            f"{k}{'✔' if (stored.get(k) or {}).get('ok') is True else '✘' if (stored.get(k) or {}).get('ok') is False else '·'}"
            for k, *_ in REVIEW_ITEMS
        )
        record_history(
            conn, row["project_id"], "edit_render_reviewed",
            f"Revisão do MP4 editado (plano rev. {row['plan_revision']}): {ticks}"
            + (" — pronto para postar." if status == "pronto_para_postar" else "."),
            actor, subject_type="edit_render", subject_id=render_id, details={"actor_kind": kind, "status": status},
            now=now,
        )  # fmt: skip
    return get_render(db, store, render_id)


def render_file(db: Database, store: MediaStore, render_id: str, which: str) -> tuple[Path, str, str]:
    """(arquivo, mime, nome para baixar) do MP4 editado, das folhas ou das legendas."""
    if which not in RENDER_FILES:
        raise NotFound("Arquivo desconhecido.", which=which)
    with db.read() as conn:
        row = _render_row(conn, render_id)
    details = json.loads(row["details_json"])
    files = details.get("arquivos") or {}
    video = store.project_dir(row["project_id"]) / row["relative_path"]
    name = {"video": video.name, "folha": files.get("sheet"), "folha-inicio": files.get("sheet_start"),
            "legendas": files.get("ass")}[which]  # fmt: skip
    if not name:
        raise NotFound("Arquivo não registrado.", which=which)
    path = video.parent / name
    if not path.is_file():
        raise NotFound("O arquivo não está mais lá: gere de novo.", which=which)
    mime = {"video": "video/mp4", "legendas": "text/plain; charset=utf-8"}.get(which, "image/jpeg")
    return path, mime, name
