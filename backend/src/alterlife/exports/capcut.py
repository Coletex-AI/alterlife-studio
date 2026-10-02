"""Pacote inicial para montar no CapCut à mão (etapa 6). **Não é um draft nativo do CapCut**: o estúdio não abre,
não lê e não escreve projetos do CapCut. O pacote traz a mídia na ordem, o áudio original, as falas em SRT e um
manifesto com IDs e tempos; o mesmo pacote, conferido de volta, mostra se ainda bate com o projeto.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from .. import __version__
from ..domain.assembly import CAPCUT_FORMAT, INCOMPLETE_LABEL, PackageCheck, TimelineView
from ..domain.timecode import format_seconds, format_seconds_ptbr
from ..storage.database import utc_now

AUDIO_NAME = "audio/audio-original.m4a"

README = """Pacote para montar no CapCut — {name}
{status}

ISTO NÃO É UM PROJETO (DRAFT) DO CAPCUT. O estúdio não abriu nem alterou nenhum projeto seu do CapCut.
Monte à mão, num projeto NOVO (nunca sobrescreva um projeto existente):

1. Crie um projeto novo no CapCut, formato {aspect} (vertical se for 9:16).
2. Importe {audio} e ponha na trilha de áudio começando em 0 s. É a fala original inteira ({duration} s):
   não corte, não acelere e não estique.
3. Importe os arquivos de midia/ na ordem do nome (01_, 02_, ...). Ponha cada um na trilha de vídeo no
   início indicado em tempos.csv (coluna "inicio_s") e corte no "fim_s". "usar_do_clip_s" diz até onde usar
   o clip; o resto do clip sobra.
4. Áudio dos clips: deixe MUDO, a não ser onde tempos.csv diz "liberado" (decisão sua no estúdio).
5. Legendas: falas.srt tem as falas aprovadas com os tempos do áudio original; importe se a sua versão do
   CapCut aceitar arquivo .srt.
6. Confira: nenhuma fala cortada, sem voz dupla, sem buraco preto onde há fala.

manifesto.json guarda IDs, revisões e tempos (em microssegundos) de cada bloco. Para conferir se o pacote
ainda bate com o projeto, use "Conferir pacote" na página Produção.
{pending}
Gerado pelo AlterLife Studio {version} em {created_at}.
"""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clip_entry_name(order: int, position: int, result_id: str, source: Path) -> str:
    return f"midia/{order:02d}_B{position:02d}_{result_id[:8]}{source.suffix.lower()}"


def package_bytes(
    *,
    project_name: str,
    timeline: TimelineView,
    clip_files: dict[str, Path],
    audio_file: Path | None,
    audio_note: str,
    srt: str,
    aspect: str,
) -> tuple[bytes, dict[str, Any]]:
    """Zip e manifesto. ``clip_files``: arquivo de cada resultado usado, pelo id."""
    created_at = utc_now()
    entries: list[dict[str, Any]] = []
    csv_lines = ["ordem;bloco;arquivo;inicio_s;fim_s;usar_do_clip_s;falta_imagem_s;audio_do_clip;situacao"]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        order = 0
        for clip in sorted(timeline.clips, key=lambda c: c.timeline_start_us):
            path = clip_files.get(clip.result_id or "")
            usable = clip.status not in ("missing", "stale") and path is not None
            name = None
            file_sha = None
            if usable:
                order += 1
                name = clip_entry_name(order, clip.block_position, clip.result_id or "", path)
                data = path.read_bytes()
                file_sha = _sha(data)
                archive.writestr(name, data, compress_type=zipfile.ZIP_STORED)
            audio = "liberado" if clip.audio_policy == "generated" and clip.has_generated_audio else "mudo"
            entries.append(
                {
                    "order": order if usable else None,
                    "block_id": clip.block_id,
                    "block_position": clip.block_position,
                    "block_revision": clip.block_revision,
                    "block_title": clip.block_title,
                    "status": clip.status,
                    "file": name,
                    "file_sha256": file_sha,
                    "result_id": clip.result_id if usable else None,
                    "result_sha256": clip.result_sha256 if usable else None,
                    "media_kind": clip.media_kind if usable else None,
                    "timeline_start_us": clip.timeline_start_us,
                    "timeline_end_us": clip.timeline_end_us,
                    "source_in_us": clip.source_in_us,
                    "source_out_us": clip.source_out_us if usable else 0,
                    "fill_us": clip.fill_us,
                    "audio_policy": clip.audio_policy,
                    "speech_segment_ids": clip.speech_segment_ids,
                    "start_s": format_seconds(clip.timeline_start_us),
                    "end_s": format_seconds(clip.timeline_end_us),
                }
            )
            csv_lines.append(
                ";".join(
                    [
                        str(order) if usable else "-",
                        f"B{clip.block_position:02d}",
                        PurePosixPath(name).name if name else "(falta)",
                        format_seconds_ptbr(clip.timeline_start_us),
                        format_seconds_ptbr(clip.timeline_end_us),
                        format_seconds_ptbr(clip.source_out_us) if usable else "-",
                        format_seconds_ptbr(clip.fill_us),
                        audio if usable else "-",
                        clip.status_label,
                    ]
                )
            )
        audio_entry = None
        if audio_file is not None:
            data = audio_file.read_bytes()
            audio_entry = {"file": AUDIO_NAME, "sha256": _sha(data), "note": audio_note}
            archive.writestr(AUDIO_NAME, data, compress_type=zipfile.ZIP_STORED)
        manifest: dict[str, Any] = {
            "format": CAPCUT_FORMAT,
            "native_draft": False,
            "project_id": timeline.project_id,
            "project_name": project_name,
            "timeline_sha256": timeline.timeline_sha256,
            "complete": timeline.complete,
            "status": "completa" if timeline.complete else INCOMPLETE_LABEL,
            "duration_us": timeline.duration_us,
            "audio": {**timeline.audio_source, "packaged": audio_entry},
            "clips": entries,
            "issues": [i.model_dump(mode="json") for i in timeline.issues],
            "created_at": created_at,
            "generator": f"AlterLife Studio {__version__}",
        }
        archive.writestr("manifesto.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        archive.writestr("tempos.csv", "\r\n".join(csv_lines) + "\r\n")
        archive.writestr("falas.srt", srt)
        pending = ""
        if not timeline.complete:
            lines = [i.message for i in timeline.issues if i.severity in ("conflict", "warning")]
            pending = "\nPENDÊNCIAS (por isso é uma prévia incompleta):\n" + "".join(
                f"- {m}\n" for m in lines
            )
        archive.writestr(
            "LEIA-ME.txt",
            README.format(
                name=project_name,
                status="Montagem completa."
                if timeline.complete
                else "PRÉVIA INCOMPLETA: faltam cenas ou há conflitos.",
                aspect=aspect,
                audio=AUDIO_NAME
                if audio_entry
                else "o áudio do vídeo original (não veio no pacote: " + audio_note + ")",
                duration=format_seconds_ptbr(timeline.duration_us),
                pending=pending,
                version=__version__,
                created_at=created_at,
            ).replace("\n", "\r\n"),
        )
    return buffer.getvalue(), manifest


def check_package(data: bytes | Path, timeline: TimelineView) -> PackageCheck:
    """Confere um pacote de volta: formato, projeto, IDs/revisões/tempos e hashes dos arquivos."""
    differences: list[str] = []
    try:
        archive = zipfile.ZipFile(io.BytesIO(data) if isinstance(data, bytes) else data)
        manifest = json.loads(archive.read("manifesto.json"))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, UnicodeDecodeError):
        return PackageCheck(
            format_ok=False, project_matches=False, same_timeline=False, files_ok=False, clips_checked=0,
            differences=["Não é um pacote do estúdio (zip com manifesto.json)."],
        )  # fmt: skip
    if manifest.get("format") != CAPCUT_FORMAT:
        return PackageCheck(
            format_ok=False, project_matches=False, same_timeline=False, files_ok=False, clips_checked=0,
            differences=[f"Formato desconhecido: {manifest.get('format')!r}."],
        )  # fmt: skip
    project_ok = manifest.get("project_id") == timeline.project_id
    if not project_ok:
        differences.append("O pacote é de outro projeto.")
    files_ok = True
    names = set(archive.namelist())
    for entry in manifest.get("clips", []):
        if entry.get("file"):
            if entry["file"] not in names:
                files_ok = False
                differences.append(f"Falta no pacote: {entry['file']}.")
            elif _sha(archive.read(entry["file"])) != entry.get("file_sha256"):
                files_ok = False
                differences.append(f"Arquivo alterado: {entry['file']}.")
    audio = (manifest.get("audio") or {}).get("packaged")
    if audio and (audio["file"] not in names or _sha(archive.read(audio["file"])) != audio.get("sha256")):
        files_ok = False
        differences.append("O áudio original do pacote está ausente ou alterado.")
    current = {c.block_id: c for c in timeline.clips}
    packaged = manifest.get("clips", [])
    for entry in packaged:
        clip = current.get(entry.get("block_id"))
        code = f"B{entry.get('block_position', 0):02d}"
        if clip is None:
            differences.append(f"{code}: o bloco não existe mais no projeto.")
            continue
        if clip.block_revision != entry.get("block_revision"):
            differences.append(
                f"{code}: o bloco mudou (revisão {entry.get('block_revision')} → {clip.block_revision})."
            )
        if (clip.timeline_start_us, clip.timeline_end_us) != (
            entry.get("timeline_start_us"),
            entry.get("timeline_end_us"),
        ):
            differences.append(f"{code}: os tempos do bloco mudaram.")
        usable = clip.status not in ("missing", "stale")
        if (clip.result_id if usable else None) != entry.get("result_id"):
            differences.append(f"{code}: o resultado aprovado mudou.")
        elif usable and clip.source_out_us != entry.get("source_out_us"):
            differences.append(f"{code}: o trecho usado do clip mudou.")
        if clip.audio_policy != entry.get("audio_policy"):
            differences.append(f"{code}: a decisão de áudio mudou.")
    missing_blocks = set(current) - {e.get("block_id") for e in packaged}
    for block_id in missing_blocks:
        differences.append(f"B{current[block_id].block_position:02d}: bloco novo, fora do pacote.")
    if manifest.get("duration_us") != timeline.duration_us:
        differences.append("A duração do áudio original mudou.")
    same = project_ok and not differences and manifest.get("timeline_sha256") == timeline.timeline_sha256
    if project_ok and not differences and not same:
        differences.append("O hash da linha do tempo mudou.")
    return PackageCheck(
        format_ok=True, project_matches=project_ok, same_timeline=same, files_ok=files_ok,
        clips_checked=len(packaged), differences=differences,
    )  # fmt: skip
