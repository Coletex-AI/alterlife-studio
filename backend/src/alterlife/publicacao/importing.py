"""Importa arquivos Markdown como dados, sem executar planos Python nem copiar MP4s."""

from __future__ import annotations

import re
import sqlite3
import unicodedata
import uuid
from pathlib import Path

from ..domain.errors import ImportRejected
from ..domain.publicacao import PublicationDraft, ReadingCreate
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore, UnsafePath, safe_join
from .service import DEFAULT_TAGS, _insert_reading, _source, human_only


def _norm(text: str) -> str:
    return " ".join(
        re.sub(
            r"[^a-z0-9]+",
            " ",
            unicodedata.normalize("NFKD", text.casefold()).encode("ascii", "ignore").decode(),
        ).split()
    )


def _field(text: str, name: str) -> str:
    # As fichas existentes usam **Nome:** na mesma linha ou na linha anterior ao conteúdo.
    match = re.search(r"\*\*" + name + r"[^*]*:\*\*[ \t]*(.*?)(?=\n\s*\*\*|\Z)", text, re.S | re.I)
    return match.group(1).strip() if match else ""


def _draft(root: Path, series: str, number: int, title: str) -> tuple[PublicationDraft, dict, list[str]]:
    ep = safe_join(root, f"ep{number:02d}")
    postagem = ep / "POSTAGEM.md"
    text = postagem.read_text(encoding="utf-8-sig") if postagem.is_file() else ""
    script = ep / "ROTEIRO.md"
    script_text = script.read_text(encoding="utf-8-sig") if script.is_file() else ""
    hook = _field(text, "Texto na tela") or title
    caption = _field(text, "Legenda") or (
        title
        + (
            "\n"
            + next((s.strip() for s in script_text.splitlines() if s.strip() and not s.startswith("#")), "")
            if script_text
            else ""
        )
    )
    tags = re.findall(r"#[\w]+", _field(text, "Tags")) or DEFAULT_TAGS
    if len(tags) != 5:
        raise ImportRejected(f"{postagem}: a ficha deve ter 5 tags.")
    schedule = _field(text, "Horário")
    hour = re.search(r"\b(\d{1,2})(?:h|:)(\d{2})?", schedule)
    suggested_time = f"{int(hour[1]):02d}:{hour[2] or '00'}" if hour else "11:00"
    cover = _field(text, "Capa sugerida") or "Quadro do gancho: conferir a prova e a legibilidade."
    frame = re.search(r"(?:aos|de|volta de)\s+(\d+(?:[,.]\d+)?)\s*(?:[–−-]\s*\d+(?:[,.]\d+)?)?\s*s\b", cover)
    clock = re.search(r"(?:aos|volta de)\s+(\d+):([0-5]\d)\b", cover)
    draft = PublicationDraft(
        series=series,
        episode=number,
        hook=hook[:500],
        caption=caption[:4000],
        tags=tags,
        suggested_time=suggested_time,
        cover=cover[:2000],
        cover_seconds=int(clock[1]) * 60 + int(clock[2])
        if clock
        else float(frame[1].replace(",", "."))
        if frame
        else 0,
    )
    # A entrada pode ser a pasta da série, producao/, ou o diretório que contém producao/.
    production = root.parent
    media_root = production / "edicao"
    info = {
        "episode_root": str(ep),
        "media_root": str(media_root.resolve()),
        "pro_relative": f"ep{number:02d}/EP{number:02d}-edicao-pro.mp4",
        "final_relative": None,
    }
    warnings = []
    source = re.search(r"`([^`]+\.mp4)`", _field(text, "Fonte") or _field(text, "Arquivo"))
    if source:
        try:
            final = safe_join(ep, source[1])
        except UnsafePath as exc:
            raise ImportRejected(f"{postagem}: caminho de MP4 recusado: {exc}") from exc
        if final.is_file():
            info["final_relative"] = source[1]
    if info["final_relative"] is None and (ep / "final").is_dir():
        files = sorted((ep / "final").glob("*.mp4"))
        if len(files) == 1:
            info["final_relative"] = str(files[0].relative_to(ep)).replace("\\", "/")
        elif len(files) > 1:
            warnings.append(
                f"Ep. {number}: vários MP4 finais sem indicação válida em POSTAGEM.md; não escolhido automaticamente."
            )
    return draft, info, warnings


def _project(conn: sqlite3.Connection, ep: Path, title: str, series: str, number: int) -> str:
    imported = {
        r["project_id"]
        for r in conn.execute("SELECT project_id, package_root FROM imports")
        if Path(r["package_root"]).resolve() == ep.resolve()
    }
    if not imported:
        # Um nome com título exato OU epNN/título evita tomar um projeto genérico por episódio.
        title_key = _norm(title)
        imported = {
            r["id"]
            for r in conn.execute("SELECT id, name FROM projects")
            if _norm(r["name"]) == title_key
            or (
                re.search(rf"\b(?:ep(?:isodio)?|parte)\s*0?{number}\b", _norm(r["name"]))
                and (title_key in _norm(r["name"]) or _norm(series) in _norm(r["name"]))
            )
        }
    if len(imported) > 1:
        raise ImportRejected(
            f"Ep. {number}: mais de um projeto corresponde. Renomeie para identificar unicamente; nada foi importado."
        )
    if imported:
        return next(iter(imported))
    pid, now = str(uuid.uuid4()), utc_now()
    conn.execute(
        "INSERT INTO projects (id, name, language, aspect_ratio, created_at, updated_at) VALUES (?, ?, 'pt-BR', '9:16', ?, ?)",
        (pid, f"{series} — Ep. {number:02d} — {title}", now, now),
    )
    record_history(
        conn,
        pid,
        "project_created",
        "Projeto de publicação importado (metadados; nenhuma cena criada).",
        "importação local",
        now=now,
    )
    return pid


def import_folder(db: Database, store: MediaStore, folder: Path, *, actor_kind: str = "human") -> dict:
    human_only(actor_kind)
    root = folder.expanduser().resolve()
    if not root.is_dir():
        raise ImportRejected("A pasta de importação não existe.")
    queues = sorted(root.rglob("FILA-DE-EPISODIOS.md"))
    if not queues:
        raise ImportRejected("Nenhum FILA-DE-EPISODIOS.md encontrado na pasta.")
    entries = []
    for queue in queues:
        if not queue.resolve().is_relative_to(root):
            raise ImportRejected("A fila não pode apontar para fora da pasta de importação.")
        text = queue.read_text(encoding="utf-8-sig")
        heading = next(
            (line.lstrip("# ").strip() for line in text.splitlines() if line.startswith("# ")),
            queue.parent.name,
        )
        series = re.split(r"\s+[—–-]\s+fila\b", heading, flags=re.I)[0]
        for line in text.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 4 or not cells[0].isdigit():
                continue
            number = int(cells[0])
            key = str(queue.parent.resolve()) + f"::ep{number:02d}"
            entries.append((key, queue.parent, cells[1], series, number))
    if not entries:
        raise ImportRejected("A fila não contém episódios.")
    created, skipped, warnings = [], [], []
    with db.transaction() as conn:
        for key, series_root, title, series, number in entries:
            previous = conn.execute(
                "SELECT project_id FROM publications WHERE import_key = ?", (key,)
            ).fetchone()
            if previous:
                skipped.append(previous[0])
                continue
            ep = safe_join(series_root, f"ep{number:02d}")
            pid = _project(conn, ep, title, series, number)
            if conn.execute("SELECT 1 FROM publications WHERE project_id = ?", (pid,)).fetchone():
                skipped.append(pid)
                continue
            draft, info, notes = _draft(series_root, series, number, title)
            historical = draft.episode == 1 and _norm(series_root.name) == "heranca seu abacaxi"
            now = utc_now()
            file = _source(conn, store, pid, info)
            conn.execute(
                "INSERT INTO publications (project_id, series, episode, revision, draft_json, status, file_json, import_key, import_json, "
                "ready_by, ready_at, posted_at, actor, actor_kind, created_at, updated_at) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'human', ?, ?)",
                (
                    pid,
                    draft.series,
                    draft.episode,
                    draft.model_dump_json(),
                    "postado" if historical else "rascunho",
                    file.model_dump_json() if file and historical else None,
                    key,
                    dumps(info),
                    "registro histórico de Coletex" if historical else None,
                    "2026-10-08T14:01:00Z" if historical else None,
                    "2026-10-08T14:01:00Z" if historical else None,
                    "importação local",
                    now,
                    now,
                ),
            )
            if historical:
                _insert_reading(
                    conn,
                    pid,
                    ReadingCreate(
                        reading_date="2026-10-08", views=229, completion_pct=9.2, average_seconds=20.9
                    ),
                    "registro histórico de Coletex",
                )
            record_history(
                conn,
                pid,
                "publication_imported",
                "Ficha importada; estados de pronto da fila não são aprovação humana no Estúdio.",
                "importação local",
                subject_type="publication",
                subject_id=pid,
                details={"import_key": key, "historical": historical},
            )
            warnings.extend(notes)
            created.append(pid)
    return {"created": created, "skipped": skipped, "warnings": warnings}
