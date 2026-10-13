"""Banco de movimentos (drivers): vídeo curto local de dança ou gesto, guardado como chegou, com o trecho escolhido,
os direitos e a compatibilidade básica. Os derivados (trecho, miniatura e folha de quadros) saem sempre do original
pelo FFmpeg local e têm o número da revisão no nome; os de revisões anteriores ficam na pasta (histórico).

“Só pesquisa” é guardado e visível, mas nunca vai para um post (aqui e no banco, por gatilho)."""

from __future__ import annotations

import json
import math
import shutil
import sqlite3
import uuid
from pathlib import Path, PurePosixPath

from ..arquivo import archived_ids
from ..config import Settings
from ..domain.errors import (
    ImportRejected,
    InvalidOperation,
    NotFound,
    RevisionConflict,
    ToolFailed,
    ToolUnavailable,
)
from ..domain.influencer import (
    KIND_LABELS,
    MAX_TRIM_US,
    MIN_TRIM_US,
    RATIO_TOLERANCE,
    RIGHTS_LABELS,
    VERTICAL_RATIO,
    MotionChecks,
    MotionCompat,
    MotionDerived,
    MotionKind,
    MotionPatch,
    MotionView,
    RevisionLog,
    Rights,
)
from ..library.images import clean_original_name
from ..media.ffmpeg import ToolTimeout, run_ffmpeg
from ..media.probe import find_ffmpeg, probe_media
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore, sha256_file
from ..storyboard.queries import project_row

MAX_MOTION_BYTES = 300 * 1024 * 1024
MAX_ORIGINAL_US = 180_000_000  # banco de trechos curtos: o original passa de 3 min → recusado
MIN_EDIT_US = 500_000
SHEET_FPS = 2
SHEET_COLUMNS = 6
VIDEO_SUFFIXES = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
FILES = {"original", "trecho", "miniatura", "folha"}
CHECK_COLUMNS = (("full_body", "check_full_body"), ("single_person", "check_single_person"),
                 ("no_cuts", "check_no_cuts"), ("anonymous_person", "check_anonymous_person"))  # fmt: skip
PUBLIC_FIGURE_UNCHECKED = (
    "Pessoa anônima? Ainda não conferido: o Flow Omni recusa trocar figura pública (atleta de uniforme oficial, "
    "celebridade, palco de evento real)."
)
PUBLIC_FIGURE = "Figura pública no vídeo: o Flow Omni recusa trocar a pessoa."


def _folder(motion_id: str) -> PurePosixPath:
    return PurePosixPath("influencer") / "movimentos" / motion_id


def _seconds(us: int) -> str:
    return f"{us / 1_000_000:.6f}"


def _ratio_label(width: int | None, height: int | None) -> str:
    if not width or not height:
        return "desconhecido"
    for label, ratio in (
        ("9:16", 9 / 16),
        ("16:9", 16 / 9),
        ("1:1", 1.0),
        ("4:5", 4 / 5),
        ("3:4", 3 / 4),
        ("4:3", 4 / 3),
    ):
        if abs(width / height - ratio) / ratio <= RATIO_TOLERANCE:
            return label
    return f"{width}×{height}"


def _ffmpeg(settings: Settings, args: list[str]) -> None:
    executable = find_ffmpeg(settings)
    if executable is None:
        raise ToolUnavailable(
            "FFmpeg não encontrado: o trecho, a miniatura e a folha do movimento são feitos por ele. Instale o FFmpeg "
            "ou informe o caminho em alterlife.toml ([ferramentas] ffmpeg).",
            code="ffmpeg_missing",
        )
    try:
        run = run_ffmpeg(executable, ["-hide_banner", "-nostdin", "-loglevel", "error", "-y", *args],
                         settings.ffmpeg_timeout_s)  # fmt: skip
    except ToolTimeout as exc:
        raise ToolFailed(str(exc), code="ffmpeg_timeout") from exc
    if run.returncode != 0:
        raise ToolFailed(
            "O FFmpeg não conseguiu preparar o movimento.", code="ffmpeg_failed", detail=run.stderr_tail
        )


def make_derived(
    settings: Settings,
    folder: Path,
    original: Path,
    revision: int,
    start_us: int,
    end_us: int,
    keep_audio: bool,
) -> dict:
    """Trecho (H.264, vertical como veio, com ou sem o áudio), miniatura no meio do trecho e folha a 2 quadros/s."""
    duration_us = end_us - start_us
    trim = folder / f"trecho-r{revision}.mp4"
    thumb = folder / f"miniatura-r{revision}.jpg"
    sheet = folder / f"folha-r{revision}.jpg"
    audio = ["-map", "0:a:0", "-c:a", "aac", "-b:a", "128k"] if keep_audio else ["-an"]
    _ffmpeg(settings, [
        "-ss", _seconds(start_us), "-i", str(original), "-t", _seconds(duration_us), "-map", "0:v:0", *audio,
        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(trim),
    ])  # fmt: skip
    _ffmpeg(settings, ["-ss", _seconds(duration_us // 2), "-i", str(trim), "-frames:v", "1", "-vf", "scale=360:-2",
                       "-q:v", "3", str(thumb)])  # fmt: skip
    frames = max(1, math.ceil(round(duration_us / 1_000_000 * SHEET_FPS, 6)))
    rows = math.ceil(frames / SHEET_COLUMNS)
    _ffmpeg(settings, ["-i", str(trim), "-vf", f"fps={SHEET_FPS},scale=180:-2,tile={SHEET_COLUMNS}x{rows}",
                       "-frames:v", "1", "-q:v", "3", str(sheet)])  # fmt: skip
    digest, size = sha256_file(trim)
    return {
        "revision": revision, "trim_sha256": digest, "trim_bytes": size, "trim_has_audio": keep_audio,
        "sheet_frames": frames, "sheet_fps": SHEET_FPS,
    }  # fmt: skip


def compat_of(row: sqlite3.Row, derived: MotionDerived | None) -> MotionCompat:
    duration = row["trim_end_us"] - row["trim_start_us"]
    aspect = _ratio_label(row["width"], row["height"])
    duration_ok = MIN_TRIM_US <= duration <= MAX_ORIGINAL_US
    aspect_ok = bool(row["width"] and row["height"]) and (
        abs(row["width"] / row["height"] - VERTICAL_RATIO) / VERTICAL_RATIO <= RATIO_TOLERANCE
    )
    blockers: list[str] = []
    warnings: list[str] = []
    rights = row["rights"]
    if rights == "research_only":
        blockers.append("Só pesquisa: guardado para estudo, nunca vai para um post.")
    elif rights == "licensed" and not row["rights_note"].strip():
        blockers.append("Licenciado sem a licença registrada: diga qual é e o que ela permite.")
    elif rights == "own" and not row["performer"].strip():
        blockers.append("Gravado por nós: diga quem aparece (adulto que autorizou o uso).")
    if derived is None:
        blockers.append("O trecho não foi preparado (FFmpeg): ajuste o trecho para refazer.")
    if not duration_ok:
        blockers.append(f"O trecho tem {duration / 1_000_000:.1f} s: precisa ter de 3 a 180 s.")
    if duration > MAX_TRIM_US:
        warnings.append("Trecho maior que 10 s: use Flow Omni em Trocar a pessoa; outros motores exigem corte até 10 s.")
    if not aspect_ok:
        blockers.append(f"O vídeo é {aspect}: precisa ser vertical 9:16.")
    full_body = row["check_full_body"]
    if full_body is None:
        blockers.append("Confira se o corpo inteiro aparece no trecho (cabeça aos pés).")
    elif not full_body:
        blockers.append("O corpo inteiro não aparece no trecho.")
    if row["check_single_person"] is None:
        warnings.append("Uma pessoa só? Ainda não conferido (o Motion Control pede uma pessoa).")
    elif not row["check_single_person"]:
        warnings.append("Mais de uma pessoa no trecho: o Motion Control pede uma pessoa só.")
    if row["check_no_cuts"] is None:
        warnings.append("Sem cortes? Ainda não conferido (a performance precisa ser contínua).")
    elif not row["check_no_cuts"]:
        warnings.append("O trecho tem corte: a performance precisa ser contínua.")
    if row["check_anonymous_person"] is None:
        warnings.append(PUBLIC_FIGURE_UNCHECKED)
    elif not row["check_anonymous_person"]:
        warnings.append(PUBLIC_FIGURE)
    return MotionCompat(
        trim_duration_us=duration, duration_ok=duration_ok, aspect_label=aspect, aspect_ok=aspect_ok,
        blockers=blockers, warnings=warnings, usable=not blockers,
    )  # fmt: skip


def _bool(value: int | None) -> bool | None:
    return None if value is None else bool(value)


def motion_view(row: sqlite3.Row) -> MotionView:
    derived = MotionDerived(**json.loads(row["derived_json"])) if row["derived_json"] else None
    return MotionView(
        id=row["id"], project_id=row["project_id"], title=row["title"], kind=row["kind"],
        kind_label=KIND_LABELS[row["kind"]], original_name=row["original_name"],
        original_sha256=row["original_sha256"], original_bytes=row["original_bytes"], duration_us=row["duration_us"],
        width=row["width"], height=row["height"], fps=row["fps"], has_audio=bool(row["has_audio"]),
        origin=row["origin"], performer=row["performer"], rights=row["rights"], rights_label=RIGHTS_LABELS[row["rights"]],
        rights_note=row["rights_note"], keep_audio=bool(row["keep_audio"]), trim_start_us=row["trim_start_us"],
        trim_end_us=row["trim_end_us"],
        checks=MotionChecks(**{field: _bool(row[column]) for field, column in CHECK_COLUMNS}),
        notes=row["notes"], derived=derived, compat=compat_of(row, derived), revision=row["revision"],
        created_at=row["created_at"], updated_at=row["updated_at"],
    )  # fmt: skip


def motion_row(conn: sqlite3.Connection, motion_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM influencer_motions WHERE id = ?", (motion_id,)).fetchone()
    if row is None:
        raise NotFound("Movimento não encontrado no banco de movimentos.", motion_id=motion_id)
    return row


def list_motions(db: Database, project_id: str) -> list[MotionView]:
    with db.read() as conn:
        project_row(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM influencer_motions WHERE project_id = ? ORDER BY created_at DESC", (project_id,)
        ).fetchall()
        # T67: arquivado pela pessoa sai do banco de vídeos; abrir pelo id continua.
        hidden = archived_ids(conn, "movimento")
        return [motion_view(r) for r in rows if r["id"] not in hidden]


def get_motion(db: Database, motion_id: str) -> MotionView:
    with db.read() as conn:
        return motion_view(motion_row(conn, motion_id))


_SNAPSHOT = (
    "title", "kind", "origin", "performer", "rights", "rights_note", "keep_audio", "trim_start_us", "trim_end_us",
    "check_full_body", "check_single_person", "check_no_cuts", "check_anonymous_person", "notes", "derived_json",
)  # fmt: skip


def _snapshot(values: dict) -> dict:
    return {k: values[k] for k in _SNAPSHOT}


def _log(conn, motion_id, revision, change_kind, changed, snapshot, actor, note, now) -> None:  # noqa: ANN001
    conn.execute(
        "INSERT INTO influencer_motion_revisions (motion_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (motion_id, revision, change_kind, dumps(sorted(changed)), dumps(snapshot), actor, note, now),
    )


def import_motion(
    db: Database, store: MediaStore, settings: Settings, project_id: str, file: Path, *, original_name: str | None,
    title: str, kind: MotionKind, rights: Rights, origin: str, performer: str, rights_note: str, actor: str,
) -> MotionView:  # fmt: skip
    """Guarda o original (como chegou), escolhe o trecho inicial (até 10 s do começo) e prepara os derivados. Nada
    é gravado se o arquivo não for vídeo ou se o FFmpeg falhar."""
    title = title.strip()
    if not title:
        raise InvalidOperation("Dê um nome ao movimento.", code="motion_title")
    with db.read() as conn:
        project_row(conn, project_id)
    probe = probe_media(file, settings)
    if probe.duration_us > MAX_ORIGINAL_US:
        raise ImportRejected(
            f"O vídeo tem {probe.duration_us / 1_000_000:.0f} s: o banco guarda trechos curtos (até 3 min no original "
            "e 3–10 s no trecho). Corte antes e importe de novo.",
        )
    motion_id = str(uuid.uuid4())
    name = clean_original_name(original_name)
    suffix = PurePosixPath(name or "").suffix.lower()
    relative = _folder(motion_id) / f"original{suffix if suffix in VIDEO_SUFFIXES else '.mp4'}"
    folder = store.project_dir(project_id) / _folder(motion_id)
    folder.mkdir(parents=True, exist_ok=True)
    target = store.project_dir(project_id) / relative
    try:
        shutil.copyfile(file, target)
        digest, size = sha256_file(target)
        end_us = min(probe.duration_us, MAX_TRIM_US)
        has_audio = bool(probe.audio_tracks)
        derived = make_derived(settings, folder, target, 1, 0, end_us, False)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    now = utc_now()
    values = {
        "title": title[:120], "kind": kind, "origin": origin.strip(), "performer": performer.strip(), "rights": rights,
        "rights_note": rights_note.strip(), "keep_audio": 0, "trim_start_us": 0, "trim_end_us": end_us,
        "check_full_body": None, "check_single_person": None, "check_no_cuts": None, "check_anonymous_person": None,
        "notes": "",
        "derived_json": dumps(derived),
    }  # fmt: skip
    try:
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO influencer_motions (id, project_id, title, kind, original_relative_path, original_name, "
                "original_sha256, original_bytes, duration_us, width, height, fps, has_audio, origin, performer, "
                "rights, rights_note, keep_audio, trim_start_us, trim_end_us, check_full_body, check_single_person, "
                "check_no_cuts, notes, derived_json, revision, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)",
                (motion_id, project_id, values["title"], kind, str(relative), name, digest, size, probe.duration_us,
                 probe.width, probe.height, probe.fps, int(has_audio), values["origin"], values["performer"], rights,
                 values["rights_note"], 0, 0, end_us, None, None, None, "", values["derived_json"], now, now),
            )  # fmt: skip
            _log(conn, motion_id, 1, "create", list(values), _snapshot(values), actor, None, now)
            record_history(
                conn, project_id, "influencer_motion_imported",
                f"Movimento “{values['title']}” importado ({KIND_LABELS[kind]}, {probe.duration_us / 1_000_000:.1f} s, "
                f"{RIGHTS_LABELS[rights]}); trecho inicial de {end_us / 1_000_000:.1f} s.",
                actor, subject_type="influencer_motion", subject_id=motion_id, subject_revision=1,
                details={"original_sha256": digest, "trim_sha256": derived["trim_sha256"]}, now=now,
            )  # fmt: skip
            return motion_view(motion_row(conn, motion_id))
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def update_motion(
    db: Database, store: MediaStore, settings: Settings, motion_id: str, patch: MotionPatch, actor: str
) -> MotionView:
    """Revisão nova com os campos alterados. Trecho ou áudio novos refazem trecho, miniatura e folha a partir do
    original. Direito mudado para “só pesquisa” tira o movimento de qualquer post novo; os posts que já o usam
    deixam de estar prontos (calculado na leitura)."""
    with db.read() as conn:
        row = motion_row(conn, motion_id)
    if row["revision"] != patch.expected_revision:
        raise RevisionConflict(
            f"O movimento está na revisão {row['revision']} (o pedido esperava a {patch.expected_revision}). "
            "Nada foi gravado.",
            current_revision=row["revision"],
        )
    old = {k: row[k] for k in _SNAPSHOT}
    new = dict(old)
    sent = patch.model_dump(exclude_unset=True)
    for key in ("title", "kind", "origin", "performer", "rights", "rights_note", "notes"):
        if key in sent and sent[key] is not None:
            new[key] = sent[key].strip() if isinstance(sent[key], str) else sent[key]
    if not new["title"]:
        raise InvalidOperation("Dê um nome ao movimento.", code="motion_title")
    if sent.get("keep_audio") is not None:
        if sent["keep_audio"] and not row["has_audio"]:
            raise InvalidOperation("O vídeo original não tem áudio.", code="motion_no_audio")
        new["keep_audio"] = int(sent["keep_audio"])
    if sent.get("trim_start_us") is not None:
        new["trim_start_us"] = sent["trim_start_us"]
    if sent.get("trim_end_us") is not None:
        new["trim_end_us"] = sent["trim_end_us"]
    if not 0 <= new["trim_start_us"] < new["trim_end_us"] <= row["duration_us"]:
        raise InvalidOperation(
            f"O trecho precisa ficar dentro do vídeo (0 a {row['duration_us'] / 1_000_000:.2f} s), com o fim depois "
            "do início.",
            code="motion_trim",
        )
    if new["trim_end_us"] - new["trim_start_us"] < MIN_EDIT_US:
        raise InvalidOperation("O trecho precisa ter pelo menos 0,5 s.", code="motion_trim")
    if patch.checks is not None:
        for field, column in CHECK_COLUMNS:
            if field in patch.checks.model_fields_set:
                value = getattr(patch.checks, field)
                new[column] = None if value is None else int(value)
    changed = [k for k in _SNAPSHOT if k != "derived_json" and new[k] != old[k]]
    if not changed:
        return motion_view(row)
    revision = row["revision"] + 1
    retrim = any(k in changed for k in ("trim_start_us", "trim_end_us", "keep_audio"))
    folder = store.project_dir(row["project_id"]) / _folder(motion_id)
    if retrim:
        original = store.resolve(project_id=row["project_id"], storage="project",
                                 relative_path=row["original_relative_path"], linked_root=None)  # fmt: skip
        if not original.is_file():
            raise NotFound(
                "O arquivo original do movimento sumiu da pasta do projeto.", code="motion_file_missing"
            )
        new["derived_json"] = dumps(make_derived(
            settings, folder, original, revision, new["trim_start_us"], new["trim_end_us"], bool(new["keep_audio"])
        ))  # fmt: skip
        # Conferência visual era do trecho anterior: o trecho novo volta a “não conferido”, salvo o que veio agora.
        sent_checks = patch.checks.model_fields_set if patch.checks is not None else set()
        for field, column in CHECK_COLUMNS:
            if field not in sent_checks and new[column] is not None and column not in changed:
                new[column] = None
                changed.append(column)
    now = utc_now()
    with db.transaction() as conn:
        current = motion_row(conn, motion_id)
        if current["revision"] != row["revision"]:
            raise RevisionConflict("O movimento mudou durante a gravação. Nada foi gravado.",
                                   current_revision=current["revision"])  # fmt: skip
        conn.execute(
            "UPDATE influencer_motions SET title = ?, kind = ?, origin = ?, performer = ?, rights = ?, rights_note = ?, "
            "keep_audio = ?, trim_start_us = ?, trim_end_us = ?, check_full_body = ?, check_single_person = ?, "
            "check_no_cuts = ?, check_anonymous_person = ?, notes = ?, derived_json = ?, revision = ?, updated_at = ? "
            "WHERE id = ?",
            (new["title"], new["kind"], new["origin"], new["performer"], new["rights"], new["rights_note"],
             new["keep_audio"], new["trim_start_us"], new["trim_end_us"], new["check_full_body"],
             new["check_single_person"], new["check_no_cuts"], new["check_anonymous_person"], new["notes"],
             new["derived_json"], revision, now, motion_id),
        )  # fmt: skip
        note = (patch.note or "").strip() or None
        _log(conn, motion_id, revision, "update", changed, _snapshot(new), actor, note, now)
        what = []
        if "rights" in changed:
            what.append(f"direitos: {RIGHTS_LABELS[old['rights']]} → {RIGHTS_LABELS[new['rights']]}")
        if retrim:
            what.append(f"trecho {new['trim_start_us'] / 1_000_000:.2f}–{new['trim_end_us'] / 1_000_000:.2f} s"
                        + (" com áudio" if new["keep_audio"] else " sem áudio"))  # fmt: skip
        rest = [k for k in changed if k not in ("rights", "trim_start_us", "trim_end_us", "keep_audio")]
        if rest:
            what.append(f"{len(rest)} outro(s) campo(s)")
        record_history(
            conn, row["project_id"], "influencer_motion_updated",
            f"Movimento “{new['title']}”: revisão {revision} ({'; '.join(what)}).",
            actor, subject_type="influencer_motion", subject_id=motion_id, subject_revision=revision, now=now,
        )  # fmt: skip
        return motion_view(motion_row(conn, motion_id))


def replace_original(
    db: Database, store: MediaStore, settings: Settings, motion_id: str, file: Path, *, original_name: str,
    tolerance_us: int, actor: str, note: str,
) -> MotionView:  # fmt: skip
    """Revisão nova com outro arquivo do MESMO vídeo (ex.: o original em alta no lugar da cópia leve). A duração
    precisa bater (± ``tolerance_us``): o trecho e as conferências continuam valendo; só trecho, miniatura e folha são
    refeitos a partir do arquivo novo. O original anterior fica na pasta (histórico)."""
    with db.read() as conn:
        row = motion_row(conn, motion_id)
    probe = probe_media(file, settings)
    if abs(probe.duration_us - row["duration_us"]) > tolerance_us:
        raise InvalidOperation(
            f"O arquivo novo tem {probe.duration_us / 1_000_000:.2f} s e o movimento "
            f"{row['duration_us'] / 1_000_000:.2f} s: não é o mesmo vídeo. Nada foi gravado.",
            code="motion_original_duration",
        )
    has_audio = bool(probe.audio_tracks)
    if row["keep_audio"] and not has_audio:
        raise InvalidOperation(
            "O trecho usa o áudio e o arquivo novo não tem áudio. Nada foi gravado.", code="motion_no_audio"
        )
    # Até 0,2 s mais curto: o fim do trecho encosta no fim do vídeo novo; o resto do trecho fica igual.
    trim_end = min(row["trim_end_us"], probe.duration_us)
    if trim_end - row["trim_start_us"] < MIN_EDIT_US:
        raise InvalidOperation("O trecho ficaria com menos de 0,5 s no arquivo novo. Nada foi gravado.",
                               code="motion_trim")  # fmt: skip
    revision = row["revision"] + 1
    suffix = PurePosixPath(clean_original_name(original_name) or "").suffix.lower()
    relative = _folder(motion_id) / f"original-r{revision}{suffix if suffix in VIDEO_SUFFIXES else '.mp4'}"
    folder = store.project_dir(row["project_id"]) / _folder(motion_id)
    target = store.project_dir(row["project_id"]) / relative
    made = [target, *(folder / f"{n}-r{revision}.{e}" for n, e in (("trecho", "mp4"), ("miniatura", "jpg"),
                                                                     ("folha", "jpg")))]  # fmt: skip
    try:
        shutil.copyfile(file, target)
        digest, size = sha256_file(target)
        derived = make_derived(settings, folder, target, revision, row["trim_start_us"], trim_end,
                               bool(row["keep_audio"]))  # fmt: skip
    except Exception:
        for path in made:
            path.unlink(missing_ok=True)
        raise
    new = {k: row[k] for k in _SNAPSHOT} | {"trim_end_us": trim_end, "derived_json": dumps(derived)}
    changed = ["original", *(["trim_end_us"] if trim_end != row["trim_end_us"] else [])]
    now = utc_now()
    try:
        with db.transaction() as conn:
            current = motion_row(conn, motion_id)
            if current["revision"] != row["revision"]:
                raise RevisionConflict("O movimento mudou durante a troca do arquivo. Nada foi gravado.",
                                       current_revision=current["revision"])  # fmt: skip
            conn.execute(
                "UPDATE influencer_motions SET original_relative_path = ?, original_name = ?, original_sha256 = ?, "
                "original_bytes = ?, duration_us = ?, width = ?, height = ?, fps = ?, has_audio = ?, trim_end_us = ?, "
                "derived_json = ?, revision = ?, updated_at = ? WHERE id = ?",
                (str(relative), clean_original_name(original_name), digest, size, probe.duration_us, probe.width,
                 probe.height, probe.fps, int(has_audio), trim_end, new["derived_json"], revision, now, motion_id),
            )  # fmt: skip
            snapshot = _snapshot(new) | {"original_relative_path": str(relative), "original_sha256": digest}
            _log(conn, motion_id, revision, "original", changed, snapshot, actor, note, now)
            record_history(
                conn, row["project_id"], "influencer_motion_updated",
                f"Movimento “{row['title']}”: revisão {revision} (arquivo original trocado: {probe.width}×{probe.height}, "
                f"{probe.duration_us / 1_000_000:.2f} s; trecho e conferências mantidos).",
                actor, subject_type="influencer_motion", subject_id=motion_id, subject_revision=revision,
                details={"original_sha256_anterior": row["original_sha256"], "original_sha256": digest,
                         "trim_sha256": derived["trim_sha256"]}, now=now,
            )  # fmt: skip
            return motion_view(motion_row(conn, motion_id))
    except Exception:
        for path in made:
            path.unlink(missing_ok=True)
        raise


def motion_revisions(db: Database, motion_id: str) -> list[RevisionLog]:
    with db.read() as conn:
        motion_row(conn, motion_id)
        rows = conn.execute(
            "SELECT * FROM influencer_motion_revisions WHERE motion_id = ? ORDER BY revision DESC",
            (motion_id,),
        ).fetchall()
    return [
        RevisionLog(revision=r["revision"], change_kind=r["change_kind"],
                    changed_fields=json.loads(r["changed_fields_json"]), actor=r["actor"], note=r["note"],
                    created_at=r["created_at"])
        for r in rows
    ]  # fmt: skip


def motion_file(db: Database, store: MediaStore, motion_id: str, which: str) -> tuple[Path, str]:
    """Arquivo do movimento por ID: o original ou um derivado da revisão atual."""
    if which not in FILES:
        raise NotFound("Arquivo desconhecido.", code="motion_file_unknown")
    with db.read() as conn:
        row = motion_row(conn, motion_id)
    return file_of(store, row, which)


def file_of(store: MediaStore, row: sqlite3.Row, which: str) -> tuple[Path, str]:
    motion_id = row["id"]
    if which == "original":
        relative, mime = row["original_relative_path"], "video/mp4"
        suffix = PurePosixPath(relative).suffix
        mime = {".webm": "video/webm", ".mov": "video/quicktime", ".mkv": "video/x-matroska"}.get(
            suffix, mime
        )
    else:
        if not row["derived_json"]:
            raise NotFound("O trecho deste movimento não foi preparado.", code="motion_file_missing")
        revision = json.loads(row["derived_json"])["revision"]
        name = {"trecho": f"trecho-r{revision}.mp4", "miniatura": f"miniatura-r{revision}.jpg",
                "folha": f"folha-r{revision}.jpg"}[which]  # fmt: skip
        relative, mime = str(_folder(motion_id) / name), "video/mp4" if which == "trecho" else "image/jpeg"
    path = store.resolve(
        project_id=row["project_id"], storage="project", relative_path=relative, linked_root=None
    )
    if not path.is_file():
        raise NotFound("O arquivo do movimento sumiu da pasta do projeto.", code="motion_file_missing")
    return path, mime
