"""Linha do tempo canônica (etapa 6), calculada do estado atual; nada aqui altera blocos, falas ou resultados.

- Fonte de fala: o **áudio original inteiro**, sem corte nem mudança de velocidade.
- Imagem: por bloco, o resultado aprovado na página Produção. Vídeo maior que o bloco é cortado no fim do bloco;
  menor deixa uma lacuna (preto na prévia). Se uma fala continua dentro dessa lacuna, é **conflito**.
- Áudio do vídeo gerado, por bloco: resultado aprovado importado a partir da versão 0025 **preserva** o áudio
  aprovado do vídeo no lugar do original naquele bloco (nativo ou TTS com lip-sync); resultados anteriores ficam
  **mudos** (montagens existentes não mudam). A pessoa troca pela interface: mudo, preservar ou somar ao original
  (somar num bloco com fala é conflito de **dupla voz**). O áudio original nunca é sobreposto automaticamente.
  A origem e o tratamento do áudio vêm do recibo; sem recibo, aparecem como desconhecidos.
- Falta de resultado, resultado desatualizado, lacuna e conflito impedem marcar como final; a saída parcial se chama
  “prévia incompleta”.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

from ..authored.origin import project_origin
from ..domain.assembly import (
    AUDIO_POLICY_LABELS,
    CLIP_STATUS_LABELS,
    DECISION_LABELS,
    INCOMPLETE_LABEL,
    X_STEP_US,
    AssemblyOutputView,
    AudioChoice,
    BlockDecisionIn,
    SpeechItem,
    TimelineClip,
    TimelineIssue,
    TimelineView,
    unheard_in_mode,
)
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.models import ReviewState, Workspace
from ..domain.timecode import format_seconds_ptbr
from ..production.flow import _positions, _stale, approved_results
from ..production.returns import AUDIO_ORIGIN_LABELS, AUDIO_TREATMENT_LABELS, load_receipt
from ..projects.service import get_workspace
from ..storage.database import Database, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from ..storyboard.speech import Span, overlap, speech_owner
from .joins import apply_joins

# Diferença tolerada entre o clip e o bloco (pouco mais de um quadro a 30 fps): arredondamento, não lacuna.
TOLERANCE_US = 40_000

OUTPUT_LABELS = {
    "preview": "prévia",
    "capcut": "pacote CapCut",
    "final": "montagem final",
    "final_mp4": "MP4 final (720p)",
    "segment_final": "final do trecho",
    "segment_final_mp4": "MP4 final do trecho (720p)",
}


SMALL_CROSSING_US = 100_000


def _s(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


def _quote(text: str, limit: int = 50) -> str:
    text = " ".join(text.split())
    return f"“{text if len(text) <= limit else text[: limit - 1] + '…'}”"


def original_media(ws: Workspace):
    original = next((m for m in ws.media if m.role == "original"), None)
    if original is None:
        raise InvalidOperation(
            "O projeto não tem vídeo original: não há áudio para a linha do tempo.", code="no_media"
        )
    return original


def _choices(conn: sqlite3.Connection, project_id: str) -> dict[str, sqlite3.Row]:
    rows = conn.execute("SELECT * FROM timeline_audio_choices WHERE project_id = ?", (project_id,)).fetchall()
    return {row["block_id"]: row for row in rows}


def output_view(
    row: sqlite3.Row,
    current_sha: str | None = None,
    current_speech_sha: str | None = None,
    current_snapshots: dict[str, str] | None = None,
    store: MediaStore | None = None,
) -> AssemblyOutputView:
    """``current``:
    - saída com ``snapshot_sha256`` (Fase 2: marcação nova, MP4 e saídas da obra autoral): só se o snapshot de agora,
      no modo de áudio dela, for igual, a versão for a mesma, o arquivo não tiver sido feito durante uma mudança e —
      montagem fina, R-MF-10/MF-P3-C — o arquivo, se houver, estiver íntegro pelos bytes relidos agora (só nas
      compatíveis; ``store`` informado). Assim, restaurar exatamente uma montagem anterior reativa as saídas dela que
      passam nessas verificações, e saída de outra montagem nunca vira atual;
    - saída sem snapshot (anteriores à 0034; prévias e pacotes dos projetos com vídeo — D-F2-4): regra antiga — a
      prévia só depende da linha do tempo; o pacote CapCut (``falas.srt``) e o final também das falas."""
    from .snapshot import SNAPSHOT_VERSION  # noqa: PLC0415

    manifest = json.loads(row["manifest_json"])
    speech_sha = manifest.get("speech_sha256")
    snapshot = row["snapshot_sha256"] if "snapshot_sha256" in row.keys() else None  # noqa: SIM118 - sqlite3.Row
    changed = bool(manifest.get("changed_during_render"))
    file_state = None
    if snapshot:
        mode = manifest.get("audio_mode") or "original"
        current = (
            bool(current_snapshots)
            and current_snapshots.get(mode) == snapshot
            and manifest.get("snapshot_version", SNAPSHOT_VERSION) == SNAPSHOT_VERSION
            and not changed
        )
        if store is not None and row["relative_path"]:
            from .file_integrity import file_state as read_state  # noqa: PLC0415

            path = store.project_dir(row["project_id"]) / row["relative_path"]
            if current:
                file_state = read_state(path, row["size_bytes"], row["sha256"])
                current = file_state == "ok"
            elif not path.is_file():
                file_state = "ausente"
    else:
        same_timeline = current_sha is not None and row["timeline_sha256"] == current_sha
        same_speech = row["kind"] == "preview" or (speech_sha is not None and speech_sha == current_speech_sha)
        current = same_timeline and same_speech
    final_kind = None
    if row["kind"] == "final":
        final_kind = "marcacao_nova" if snapshot else "marcacao_antiga"
    elif row["kind"] == "final_mp4":
        final_kind = "mp4"
    complete = bool(row["complete"])
    base = OUTPUT_LABELS[row["kind"]]
    label = base if complete or row["kind"] not in ("preview", "capcut") else f"{base} ({INCOMPLETE_LABEL})"
    if final_kind == "marcacao_antiga":
        label += " (marcação anterior à conferência completa)"
    if row["kind"] == "preview" and not complete:
        label = INCOMPLETE_LABEL
    segment = manifest.get("segment")
    if row["kind"] in ("preview", "segment_final", "segment_final_mp4"):
        positions = (segment or {}).get("block_positions") or []
        if positions:
            first, last = positions[0], positions[-1]
            label += f" · bloco {first:02d}" if first == last else f" · blocos {first:02d}–{last:02d}"
        if row["kind"] != "preview" and (segment or {}).get("tail_silence_from_us") is not None:
            label += f" · original em silêncio a partir de {_s(segment['tail_silence_from_us'])}"
        if manifest.get("audio_mode") == "adaptation" and manifest.get("origin_kind") != "autoral":
            label += " · só áudio da adaptação"
    if changed:
        label += " · mudou durante a montagem"
    elif file_state in ("ausente", "alterado", "ilegivel"):
        label += {"ausente": " · arquivo ausente", "alterado": " · arquivo alterado",
                  "ilegivel": " · arquivo ilegível"}[file_state]  # fmt: skip
        if snapshot and current_snapshots and current_snapshots.get(manifest.get("audio_mode") or "original") != snapshot:
            label += " · desatualizada"
    elif snapshot and not current:
        label += " · desatualizada"
    return AssemblyOutputView(
        id=row["id"],
        project_id=row["project_id"],
        kind=row["kind"],
        complete=complete,
        label=label,
        timeline_sha256=row["timeline_sha256"],
        speech_sha256=speech_sha,
        current=current,
        snapshot_sha256=snapshot,
        final_kind=final_kind,
        actor_kind=manifest.get("actor_kind"),
        changed_during_render=changed,
        provisional_blocks=manifest.get("provisional_blocks") or [],
        checks=manifest.get("checks") or {},
        loudness=manifest.get("loudness"),
        audio_cleanup=manifest.get("audio_cleanup"),
        file_state=file_state,
        file_name=manifest.get("file_name"),
        sha256=row["sha256"],
        size_bytes=row["size_bytes"],
        job_id=row["job_id"],
        audio_mode=manifest.get("audio_mode") or "original",
        segment=segment,
        silent_blocks=manifest.get("silent_blocks") or [],
        speech_notes=manifest.get("speech_notes") or [],
        measured=manifest.get("measured") or {},
        actor=row["actor"],
        created_at=row["created_at"],
    )


def compatible_final(outputs: list[AssemblyOutputView]) -> AssemblyOutputView | None:
    """R-MF-9: a marcação de final mostrada é a nova (com snapshot) mais recente que é atual; sem nenhuma, a mais
    recente, como antes. ``outputs`` vem do mais novo para o mais antigo."""
    marks = [o for o in outputs if o.kind == "final"]
    return next((o for o in marks if o.snapshot_sha256 and o.current), marks[0] if marks else None)


def _hash(duration_us: int, clips: list[TimelineClip], joins: list[list[Any]] | None = None) -> str:
    data: list[Any] = [duration_us] + [
        [c.block_id, c.block_revision, c.timeline_start_us, c.timeline_end_us, c.result_id, c.result_sha256,
         c.source_out_us, c.audio_policy]
        for c in clips
    ]  # fmt: skip
    if joins:  # F2-34: só com continuação (o hash dos projetos sem continuação não muda)
        data.append(joins)
    return hashlib.sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()


def _unusable(row: sqlite3.Row, store: MediaStore, code: str) -> TimelineIssue | None:
    """Aprovado que não pode entrar na montagem: arquivo fora da pasta do projeto ou mídia inválida/não conferida."""
    name = row["original_name"]
    try:
        path = store.resolve(
            project_id=row["project_id"],
            storage="project",
            relative_path=row["relative_path"],
            linked_root=None,
        )
        present = path.is_file()
    except (OSError, ValueError):
        present = False
    if not present:
        return TimelineIssue(
            kind="file_missing", severity="conflict", block_id=None, block_position=None,
            message=f"{code}: o arquivo aprovado “{name}” não está mais na pasta do projeto; o bloco fica de fora.",
            options=["Importar o arquivo de novo e aprovar", "Aprovar outro resultado deste bloco"],
        )  # fmt: skip
    check = row["media_check"]
    if check == "invalid":
        return TimelineIssue(
            kind="invalid_media", severity="conflict", block_id=None, block_position=None,
            message=f"{code}: o arquivo aprovado “{name}” não é um vídeo válido; o bloco fica de fora. "
            f"{row['media_problem'] or ''}".rstrip(),
            options=["Substituir por um arquivo válido e aprovar", "Aprovar outro resultado deste bloco"],
        )  # fmt: skip
    if check != "ok":
        return TimelineIssue(
            kind="invalid_media", severity="conflict", block_id=None, block_position=None,
            message=f"{code}: o vídeo aprovado “{name}” ainda não foi conferido (FFprobe indisponível na importação); "
            "o bloco fica de fora até a conferência. Montar a prévia ou o pacote confere de novo.",
            options=["Instalar o FFmpeg (com FFprobe) e montar a prévia de novo"],
        )  # fmt: skip
    return None


def speech_items(ws: Workspace) -> tuple[list[SpeechItem], str]:
    """Falas como saem no ``falas.srt`` (mesma ordem de ``srt_text``) e o hash do que muda o arquivo."""
    ordered = sorted(ws.segments, key=lambda s: (s.start_us, s.end_us))
    items = [
        SpeechItem(
            id=s.id, number=n, revision=s.revision, start_us=s.start_us, end_us=s.end_us, text=s.text,
            text_sha256=hashlib.sha256(s.text.encode("utf-8")).hexdigest(),
        )
        for n, s in enumerate(ordered, start=1)
    ]  # fmt: skip
    data = [[i.id, i.start_us, i.end_us, i.text_sha256] for i in items]
    return items, hashlib.sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()


def build_timeline(conn: sqlite3.Connection, ws: Workspace, store: MediaStore) -> TimelineView:
    project_id = ws.project.id
    if project_origin(conn, project_id) == "autoral":
        # Obra autoral (Fase 2): sem vídeo original; o caminho com vídeo abaixo não muda.
        from .authored import build_authored_timeline  # noqa: PLC0415 - authored importa deste módulo

        return build_authored_timeline(conn, ws, store)
    original = original_media(ws)
    duration = original.duration_us
    positions = _positions(conn, project_id)
    # Desatualizado entra só para mostrar o motivo ao lado do bloco; nunca é usado.
    approved = approved_results(conn, project_id, include_stale=True)
    choices = _choices(conn, project_id)
    segments = sorted(ws.segments, key=lambda s: s.start_us)
    clips: list[TimelineClip] = []
    issues: list[TimelineIssue] = []

    blocks = sorted(ws.blocks, key=lambda b: b.source_start_us)
    cursor = 0
    for block in blocks:
        if block.source_start_us != cursor:
            issues.append(
                TimelineIssue(
                    kind="coverage", severity="conflict", block_id=block.id, block_position=block.position,
                    message=f"Os blocos não cobrem o vídeo sem buraco ou sobreposição em {_s(cursor)}.",
                    options=["Ajustar os limites dos blocos no Estúdio"],
                )
            )  # fmt: skip
        cursor = block.source_end_us
    # Fala que atravessa um limite (corte em J/L): texto e intervalo originais preservados; gerada só no bloco dono.
    # Passar por menos de 0,1 s é ajuste fino dos tempos: essas vão juntas num aviso só (com o texto completo).
    spans = [Span(b.id, b.position, b.source_start_us, b.source_end_us) for b in blocks]
    tiny: list[str] = []
    for seg in segments:
        touched = [b for b in spans if overlap(seg.start_us, seg.end_us, b.start_us, b.end_us) > 0]
        if len(touched) < 2:
            continue
        owner = speech_owner(seg.start_us, seg.end_us, spans)
        others = [b for b in touched if b.id != owner.id]
        if all(overlap(seg.start_us, seg.end_us, b.start_us, b.end_us) < SMALL_CROSSING_US for b in others):
            tiny.append(f"“{seg.text}” ({_s(seg.start_us)}–{_s(seg.end_us)}, gerada no bloco {owner.position:02d})")
            continue
        parts = ", ".join(
            f"{_s(overlap(seg.start_us, seg.end_us, b.start_us, b.end_us))} no bloco {b.position:02d}" for b in touched
        )
        names = " e ".join(f"{b.position:02d}" for b in others)
        not_here = f"o bloco {names} não a gera" if len(others) == 1 else f"os blocos {names} não a geram"
        issues.append(
            TimelineIssue(
                kind="speech_crosses", severity="info", block_id=owner.id, block_position=owner.position,
                message=f"A fala “{seg.text}” ({_s(seg.start_us)}–{_s(seg.end_us)}) atravessa o limite: {parts}. "
                f"O texto vai inteiro no prompt do bloco {owner.position:02d} (onde fica a maior parte); {not_here}. "
                "Com o áudio original ela toca uma vez, no tempo original; no modo adaptação a voz entra no bloco "
                f"{owner.position:02d} (sem repetir).",
            )
        )  # fmt: skip
    if tiny:
        issues.append(
            TimelineIssue(
                kind="speech_crosses", severity="info", block_id=None, block_position=None,
                message=f"{len(tiny)} fala(s) passam o limite por menos de {_s(SMALL_CROSSING_US)} (ajuste fino dos "
                "tempos): cada uma é gerada inteira no bloco onde está quase toda, sem repetir: " + "; ".join(tiny) + ".",
            )
        )  # fmt: skip
    if blocks and cursor < duration:
        issues.append(
            TimelineIssue(
                kind="coverage", severity="info", block_id=None, block_position=None,
                message=f"Os últimos {_s(duration - cursor)} do áudio original não estão em nenhum bloco "
                "(ficam de preto na prévia; o áudio continua).",
            )
        )  # fmt: skip

    for block in sorted(ws.blocks, key=lambda b: b.position):
        start, end = block.source_start_us, block.source_end_us
        length = end - start
        code = f"Bloco {block.position:02d}"
        speech = [s for s in segments if s.start_us < end and s.end_us > start]
        row = approved.get(block.id)
        choice = choices.get(block.id)
        default, why = default_policy(row)
        policy = choice["policy"] if choice else default
        receipt = (
            load_receipt(row["receipt_json"]) if row is not None and row["media_kind"] == "video" else None
        )
        video = row is not None and row["media_kind"] == "video"
        common: dict[str, Any] = {
            "block_id": block.id, "block_position": block.position, "block_revision": block.revision,
            "block_title": block.title, "timeline_start_us": start, "timeline_end_us": end,
            "audio_policy": policy, "audio_policy_label": AUDIO_POLICY_LABELS[policy],
            "audio_policy_is_default": choice is None,
            "audio_policy_reason": why if choice is None else f"escolhido por {choice['actor']}"
            + (f" — {choice['note']}" if choice["note"] else ""),
            "audio_origin": AUDIO_ORIGIN_LABELS[receipt.audio_origin or "desconhecida"] if receipt
            else (AUDIO_ORIGIN_LABELS["desconhecida"] if video else None),
            "audio_treatment": AUDIO_TREATMENT_LABELS[receipt.audio_treatment or "desconhecido"] if receipt
            else (AUDIO_TREATMENT_LABELS["desconhecido"] if video else None),
            "speech_segment_ids": [s.id for s in speech],
        }  # fmt: skip
        stale = problem = None
        if row is not None:
            item = conn.execute(
                "SELECT * FROM flow_export_items WHERE export_id = ? AND item_code = ?",
                (row["export_id"], row["item_code"]),
            ).fetchone()
            stale = _stale(conn, item, positions)
            if not stale:
                problem = _unusable(row, store, code)
        if row is None or stale or problem:
            status = "missing" if row is None else "stale" if stale else "unusable"
            clips.append(
                TimelineClip(
                    **common, status=status, status_label=CLIP_STATUS_LABELS[status],
                    result_id=row["id"] if row is not None else None,
                    result_name=row["original_name"] if row is not None else None,
                    result_sha256=row["sha256"] if row is not None else None,
                    media_kind=row["media_kind"] if row is not None else None,
                    clip_duration_us=row["duration_us"] if row is not None else None,
                    source_out_us=0, fill_us=length, trimmed_us=0, has_generated_audio=False,
                )
            )  # fmt: skip
            if row is None:
                issues.append(
                    TimelineIssue(
                        kind="missing", severity="conflict", block_id=block.id, block_position=block.position,
                        message=f"{code} sem resultado aprovado: a cena falta ({_s(length)}).",
                        options=[
                            "Gerar no Flow e aprovar um resultado na página Produção",
                            "Unir este bloco a um vizinho no Estúdio",
                        ],
                    )
                )  # fmt: skip
            elif stale:
                issues.append(
                    TimelineIssue(
                        kind="stale", severity="conflict", block_id=block.id, block_position=block.position,
                        message=f"{code}: o resultado aprovado está desatualizado. {stale}",
                        options=["Exportar de novo, gerar outra vez e aprovar o novo resultado"],
                    )
                )  # fmt: skip
            else:
                issues.append(
                    problem.model_copy(update={"block_id": block.id, "block_position": block.position})
                )
            continue

        has_audio = bool(row["has_audio"]) and row["media_kind"] == "video"
        if row["media_kind"] == "image":
            used, fill, trimmed, status = length, 0, 0, "ready"
            issues.append(
                TimelineIssue(
                    kind="image_still", severity="info", block_id=block.id, block_position=block.position,
                    message=f"{code}: imagem parada durante o bloco inteiro ({_s(length)}).",
                )
            )  # fmt: skip
        else:
            clip_us = row["duration_us"] or 0
            used = min(clip_us, length)
            fill = length - used
            trimmed = max(0, clip_us - length)
            if fill <= TOLERANCE_US:
                used, fill = length, 0
            status = "short" if fill else "ready"
            if fill:
                hole_start = start + used
                uncovered = [s for s in speech if s.end_us > hole_start]
                needed = f"Gerar de novo com pelo menos {_s(length)}"
                if uncovered:
                    first = uncovered[0]
                    issues.append(
                        TimelineIssue(
                            kind="speech_uncovered", severity="conflict", block_id=block.id,
                            block_position=block.position,
                            message=f"{code}: o clip tem {_s(clip_us)} e acaba em {_s(hole_start)}, mas a fala "
                            f"{_quote(first.text)} vai até {_s(min(first.end_us, end))}. A fala não é esticada: "
                            f"faltam {_s(fill)} de imagem.",
                            options=[needed, "Ajustar os limites do bloco no Estúdio", "Aprovar outro resultado mais longo"],
                        )
                    )  # fmt: skip
                else:
                    issues.append(
                        TimelineIssue(
                            kind="short", severity="warning", block_id=block.id, block_position=block.position,
                            message=f"{code}: o clip tem {_s(clip_us)}; faltam {_s(fill)} de imagem no fim do bloco "
                            "(sem fala nesse trecho; preto na prévia).",
                            options=[needed, "Ajustar os limites do bloco no Estúdio", "Aprovar outro resultado mais longo"],
                        )
                    )  # fmt: skip
        spoken_until = row["speech_end_us"] if has_audio else None
        if spoken_until is not None and spoken_until > used + TOLERANCE_US:
            # A fala gerada continua depois do trecho usado: não cortar a frase sem avisar.
            issues.append(
                TimelineIssue(
                    kind="speech_cut", severity="conflict", block_id=block.id, block_position=block.position,
                    message=f"{code}: a fala do vídeo gerado vai até {_s(spoken_until)}, mas o bloco usa só {_s(used)}: "
                    "a última fala seria cortada na montagem.",
                    options=[
                        f"Aumentar o bloco para pelo menos {_s(spoken_until)} no Estúdio (a adaptação pode ter outro ritmo)",
                        "Aprovar outro resultado cuja fala caiba no bloco",
                        f"Gerar de novo pedindo que as falas terminem até {_s(used)}",
                    ],
                )
            )  # fmt: skip
        if policy == "generated" and has_audio and speech:
            issues.append(
                TimelineIssue(
                    kind="double_voice", severity="conflict", block_id=block.id, block_position=block.position,
                    message=f"{code}: o áudio do vídeo gerado foi liberado num bloco com fala original "
                    f"({len(speech)} fala(s)): risco de dupla voz.",
                    options=["Voltar o áudio gerado para mudo neste bloco"],
                )
            )  # fmt: skip
        clips.append(
            TimelineClip(
                **common, status=status, status_label=CLIP_STATUS_LABELS[status], result_id=row["id"],
                result_name=row["original_name"], result_sha256=row["sha256"], media_kind=row["media_kind"],
                clip_duration_us=row["duration_us"] if row["media_kind"] == "video" else None,
                source_out_us=used, fill_us=fill, trimmed_us=trimmed, has_generated_audio=has_audio,
                speech_end_us=row["speech_end_us"] if has_audio else None,
            )
        )  # fmt: skip

    joins = apply_joins(conn, project_id, clips, issues)  # F2-34: emendas de continuação, sem clarão
    complete = bool(clips) and not any(i.severity in ("conflict", "warning") for i in issues)
    approved_speech = sum(1 for s in ws.segments if s.review.state == ReviewState.APPROVED)
    blockers = [i.message for i in issues if i.severity in ("conflict", "warning")]
    if approved_speech < len(ws.segments):
        blockers.append(
            f"Falas: {approved_speech} de {len(ws.segments)} aprovadas. Revise todas na aba Transcrição do Estúdio."
        )
    by_mode = {
        mode: [b for b in blockers if b not in {i.message for i in issues if unheard_in_mode(i, clips, mode)}]
        for mode in ("original", "adaptation")
    }  # C12: a ocorrência bruta fica em `issues`/`final_blockers`; por modo sai o que não é ouvido naquele modo
    sha = _hash(duration, clips, joins)
    items, speech_sha = speech_items(ws)
    # Snapshot de agora por modo (Fase 2): só a marcação nova e o MP4 o usam; o hash acima não muda.
    from .snapshot import assembly_snapshot  # noqa: PLC0415

    snapshots = {
        mode: assembly_snapshot(conn, ws, clips=clips, duration_us=duration, origin_kind="video",
                                script_revision=None, junction_keys=[], audio_mode=mode)[0]
        for mode in ("original", "adaptation")
    }  # fmt: skip
    rows = conn.execute(
        "SELECT * FROM assembly_outputs WHERE project_id = ? ORDER BY created_at DESC", (project_id,)
    ).fetchall()
    from .segment_final import SEGMENT_KINDS, current_segment_snapshots  # noqa: PLC0415

    # F2-20: a saída de um trecho é atual pelo snapshot DO TRECHO (no modo dela), não pelo do projeto inteiro.
    segment_now = current_segment_snapshots(conn, ws, clips, rows)
    outputs = [
        output_view(r, sha, speech_sha, segment_now.get(r["id"], {}) if r["kind"] in SEGMENT_KINDS else snapshots,
                    store)
        for r in rows
    ]  # fmt: skip
    final = compatible_final(outputs)
    return TimelineView(
        project_id=project_id,
        duration_us=duration,
        audio_source={
            "media_id": original.id,
            "file_name": original.file_name,
            "duration_us": duration,
            "has_audio": original.audio_codec is not None,
            "policy": "áudio original inteiro, sem corte nem mudança de velocidade",
        },
        clips=clips,
        issues=issues,
        complete=complete,
        label="completa" if complete else INCOMPLETE_LABEL,
        speech={"total": len(ws.segments), "approved": approved_speech},
        final_blockers=blockers,
        final_blockers_by_mode=by_mode,
        timeline_sha256=sha,
        speech_items=items,
        speech_sha256=speech_sha,
        outputs=outputs,
        final=final,
        snapshots=snapshots,
    )


def default_policy(row: sqlite3.Row | None) -> tuple[str, str]:
    """Política padrão do bloco pelo resultado aprovado: novo (com áudio) preserva; anterior fica mudo."""
    if row is None or row["media_kind"] != "video":
        return "mute", "sem vídeo aprovado: fica o áudio original"
    if row["audio_default"] == "preserve":
        if row["has_audio"]:
            return "preserve", "padrão para resultado novo: preservar o áudio aprovado do vídeo"
        return "mute", "o vídeo aprovado não tem áudio: fica o áudio original"
    if row["audio_default"] == "mute":
        return "mute", "vídeo da fila do Flow: fica o áudio original da cena (o áudio do vídeo ficou registrado)"
    return (
        "mute",
        "padrão de resultado anterior a esta versão: áudio do vídeo mudo (montagem existente não muda)",
    )


def get_timeline(db: Database, store: MediaStore, project_id: str) -> TimelineView:
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        return build_timeline(conn, ws, store)


def set_audio_choice(
    db: Database, store: MediaStore, project_id: str, block_id: str, choice: AudioChoice, actor: str
) -> TimelineView:
    """Decisão do áudio do vídeo num bloco. Escolher o padrão do resultado aprovado (ou “default”) volta ao padrão."""
    now = utc_now()
    with db.transaction() as conn:
        block = conn.execute(
            "SELECT id FROM storyboard_blocks WHERE id = ? AND project_id = ?", (block_id, project_id)
        ).fetchone()
        if block is None:
            raise NotFound("Bloco não encontrado neste projeto.", block_id=block_id)
        position = _positions(conn, project_id).get(block_id)
        if project_origin(conn, project_id) == "autoral":
            from .authored import authored_default_policy  # noqa: PLC0415

            if choice.policy == "generated":
                raise InvalidOperation(
                    "Na obra autoral não há áudio original para somar: escolha preservar o áudio do clipe ou mudo.",
                    code="policy_not_available",
                )
            default, _ = authored_default_policy(
                approved_results(conn, project_id, include_stale=True).get(block_id)
            )
        else:
            default, _ = default_policy(approved_results(conn, project_id, include_stale=True).get(block_id))
        if choice.policy in ("default", default):
            conn.execute(
                "DELETE FROM timeline_audio_choices WHERE project_id = ? AND block_id = ?",
                (project_id, block_id),
            )
        else:
            conn.execute(
                "INSERT INTO timeline_audio_choices (project_id, block_id, policy, note, actor, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (project_id, block_id) DO UPDATE SET policy = excluded.policy, "
                "note = excluded.note, actor = excluded.actor, updated_at = excluded.updated_at",
                (project_id, block_id, choice.policy, choice.note, actor, now),
            )
        label = AUDIO_POLICY_LABELS[default if choice.policy == "default" else choice.policy]
        record_history(
            conn, project_id, "timeline_audio_changed",
            f"Bloco {position:02d}: {label}." if position else label, actor,
            subject_type="storyboard_block", subject_id=block_id,
            details={"policy": choice.policy, "note": choice.note}, now=now,
        )  # fmt: skip
    return get_timeline(db, store, project_id)


def decide_block(
    db: Database,
    store: MediaStore,
    project_id: str,
    block_id: str,
    data: BlockDecisionIn,
    actor: str,
    actor_kind: str,
) -> TimelineView:
    """Decisão por bloco da obra autoral (D-F2-1, D-F2-2; MF4). Confere a linha do tempo vista, a aplicabilidade e os
    limites; grava com a impressão dos insumos de agora e supera a decisão anterior da mesma família."""
    from .authored import BlockState, build_authored_timeline  # noqa: PLC0415
    from .decisions import limits_problem, record_decision  # noqa: PLC0415

    if not actor.strip():
        raise InvalidOperation("Decisões precisam identificar quem decidiu.")
    kind = "agent" if actor_kind == "agent" else "human"
    ws = get_workspace(db, store, project_id)
    now = utc_now()
    with db.transaction() as conn:
        if project_origin(conn, project_id) != "autoral":
            raise InvalidOperation("Decisões por bloco são da montagem da obra autoral.", code="not_authored")
        states: dict[str, BlockState] = {}
        timeline = build_authored_timeline(conn, ws, store, states)
        if timeline.timeline_sha256 != data.expected_timeline_sha256:
            raise RevisionConflict(
                "A montagem mudou desde que você a viu. Nada foi gravado; confira de novo.",
                current=timeline.timeline_sha256,
            )
        state = states.get(block_id)
        if state is None:
            raise NotFound("Cena não encontrada neste projeto.", block_id=block_id)
        if state.inputs is None or not state.usable_video:
            raise InvalidOperation(
                "Esta cena não tem vídeo aprovado utilizável: não há o que decidir.", code="decision_not_applicable"
            )
        # Os limites valem para o X recebido E para o arredondado (−1 µs não pode virar 0 e passar).
        value = data.value_us
        problem = limits_problem(data.kind, value, data.note, state.clip_us)
        if problem is None and data.kind == "not_speech_after" and value is not None:
            value = round(value / X_STEP_US) * X_STEP_US
            problem = limits_problem(data.kind, value, data.note, state.clip_us)
        if problem:
            raise InvalidOperation(f"Decisão recusada: {problem}.", code="decision_invalid")
        status = state.measure.status if state.measure else None
        applicable = {
            "fill_freeze": state.fill_us > 0 and not state.uncovered,
            "fill_black": state.fill_us > 0 and not state.uncovered,
            "not_speech_after": status in ("som_ate", "continuo"),
            "speech_checked": state.has_planned_speech and status in ("continuo", "nao_medido", None),
        }[data.kind]
        if state.cut_key is not None and data.kind in ("fill_freeze", "fill_black", "not_speech_after"):
            # Montagem fina (R-MF-4): com corte não há preenchimento, e o som retirado é confirmado no próprio corte.
            raise InvalidOperation(
                "Esta decisão não se aplica a uma cena com corte de montagem: o trecho escolhido não é preenchido e o "
                "som retirado é confirmado no próprio corte.",
                code="decision_not_applicable",
            )
        if not applicable:
            why = {
                "fill_freeze": "só vale para vídeo mais curto que a cena, sem fala planejada depois do fim dele",
                "fill_black": "só vale para vídeo mais curto que a cena, sem fala planejada depois do fim dele",
                "not_speech_after": "só vale quando há som medido (som detectado ou som contínuo)",
                "speech_checked": "só vale para cena com fala planejada e som contínuo ou não medido",
            }[data.kind]
            raise InvalidOperation(f"Esta decisão não se aplica aqui: {why}.", code="decision_not_applicable")
        record_decision(
            conn, project_id=project_id, block_id=block_id, kind=data.kind, value_us=value, note=data.note,
            inputs=state.inputs, actor=actor, actor_kind=kind, now=now,
        )  # fmt: skip
        record_history(
            conn, project_id, "timeline_block_decided",
            f"Cena {state.position:02d}: {DECISION_LABELS[data.kind]}"
            + (f" (X = {format_seconds_ptbr(value)} s)" if value is not None else "")
            + (f" — {data.note.strip()}" if data.note and data.note.strip() else "") + ".",
            actor, subject_type="storyboard_block", subject_id=block_id,
            details={"kind": data.kind, "value_us": value, "actor_kind": kind, "inputs": state.inputs.model_dump()},
            now=now,
        )  # fmt: skip
    return get_timeline(db, store, project_id)
