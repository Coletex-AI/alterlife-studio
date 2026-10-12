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
from ..domain.assembly import CAPCUT_FORMAT, INCOMPLETE_LABEL, USABLE_STATUSES, PackageCheck, TimelineView
from ..domain.errors import InvalidOperation
from ..domain.timecode import format_seconds, format_seconds_ptbr
from ..storage.database import utc_now

AUDIO_NAME = "audio/audio-original.m4a"
AUTHORED_AUDIO_NOTE = "áudio nos próprios clipes (obra autoral)"
# Montagem fina: passo a mais do LEIA-ME quando há ajuste (o pacote continua com os arquivos aprovados inteiros).
EDITED_STEP = (
    '5b. Ajustes da montagem fina (tempos.csv): corte cada clip entre "entrada_do_clip_s" e "usar_do_clip_s"\n'
    '   (tempos dentro do clip) e aplique "ganho_db" ao volume do clip. Os arquivos de midia/ são os aprovados,\n'
    "   inteiros: o corte e o ganho são feitos à mão no CapCut, como estão na tabela.\n"
)
# Arquivos de apoio que todo pacote traz; o manifesto guarda o hash de cada um e a conferência exige todos.
SUPPORT_FILES = ("falas.srt", "tempos.csv", "LEIA-ME.txt")
# Obra autoral (Fase 2): não há vídeo original; os passos 2, 4 e 5 do LEIA-ME mudam (o resto é o mesmo).
AUTHORED_STEPS = {
    "2": "2. Não há áudio original (obra autoral): o som está nos próprios clipes. Duração total: {duration} s.\n",
    "4": '4. Áudio dos clips, pela coluna de áudio de tempos.csv (decisão no estúdio): "usar o áudio do clip" =\n'
    '   mantenha o som do clip; "mudo" = silencie o clip.\n',
    "5": "5. Legendas: falas.srt tem as falas do roteiro aprovado, nos tempos da montagem; importe se a sua versão\n"
    "   do CapCut aceitar arquivo .srt.\n",
}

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
4. Áudio dos clips, pela coluna de áudio de tempos.csv (decisão no estúdio): "mudo" = só a fala original;
   "preservado (no lugar do original)" = use o áudio do clip e silencie a fala original nesse trecho;
   "somado ao original" = os dois juntos (confira dupla voz).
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
    authored: bool = False,
) -> tuple[bytes, dict[str, Any]]:
    """Zip e manifesto. ``clip_files``: arquivo de cada resultado usado, pelo id. ``authored``: obra autoral — sem
    áudio original, o som fica nos clipes (nota no manifesto e no LEIA-ME)."""
    created_at = utc_now()
    entries: list[dict[str, Any]] = []
    # Montagem fina: com algum ajuste vigente, duas colunas a mais (entrada no clip e ganho); sem ajuste, o de hoje.
    edited = any(c.edit is not None for c in timeline.clips)
    synced = any(c.edit and c.edit.audio_shift_us for c in timeline.clips)
    header = "ordem;bloco;arquivo;inicio_s;fim_s;usar_do_clip_s;falta_imagem_s;audio_do_clip;situacao"
    csv_lines = [header + (";entrada_do_clip_s;ganho_db" if edited else "") + (";sincronia_audio_ms" if synced else "")]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        order = 0
        for clip in sorted(timeline.clips, key=lambda c: c.timeline_start_us):
            path = clip_files.get(clip.result_id or "")
            usable = clip.status in USABLE_STATUSES and path is not None
            name = None
            file_sha = None
            if usable:
                order += 1
                name = clip_entry_name(order, clip.block_position, clip.result_id or "", path)
                data = path.read_bytes()
                file_sha = _sha(data)
                # MF-I3: só entram os bytes aprovados. Os mesmos bytes conferidos são os escritos no zip (sem
                # reler o arquivo); divergência recusa o pacote inteiro, sem nada apresentado como atual.
                if file_sha != clip.result_sha256:
                    raise InvalidOperation(
                        f"Bloco {clip.block_position:02d}: o arquivo no disco não é o que foi aprovado (o conteúdo "
                        "mudou depois da aprovação). Nenhum pacote foi montado. Devolva o arquivo aprovado ao lugar, "
                        "ou importe o novo e aprove-o antes.",
                        code="input_changed",
                        results=[clip.result_id],
                    )
                archive.writestr(name, data, compress_type=zipfile.ZIP_STORED)
            labels = (
                {"preserve": "usar o áudio do clip"}
                if authored
                else {"generated": "somado ao original", "preserve": "preservado (no lugar do original)"}
            )
            audio = labels.get(clip.audio_policy, "mudo") if clip.has_generated_audio else "mudo"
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
                    **(
                        {
                            "edit_id": clip.edit.id,
                            "gain_tenths_db": round(clip.gain_db * 10) if clip.gain_applied else 0,
                            "audio_shift_us": clip.edit.audio_shift_us if clip.audio_policy == "preserve" else 0,
                        }
                        if clip.edit is not None
                        else {}
                    ),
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
                        *(
                            [
                                format_seconds_ptbr(clip.source_in_us) if usable else "-",
                                f"{clip.gain_db if clip.gain_applied else 0.0:.1f}".replace(".", ","),
                            ]
                            if edited
                            else []
                        ),
                        *([str((clip.edit.audio_shift_us if clip.edit and clip.audio_policy == "preserve" else 0) / 1000).replace(".", ",")] if synced else []),
                    ]
                )
            )
        audio_entry = None
        if audio_file is not None:
            data = audio_file.read_bytes()
            audio_entry = {"file": AUDIO_NAME, "sha256": _sha(data), "note": audio_note}
            archive.writestr(AUDIO_NAME, data, compress_type=zipfile.ZIP_STORED)
        csv_text = "\r\n".join(csv_lines) + "\r\n"
        pending = ""
        if not timeline.complete:
            lines = [i.message for i in timeline.issues if i.severity in ("conflict", "warning")]
            pending = "\nPENDÊNCIAS (por isso é uma prévia incompleta):\n" + "".join(
                f"- {m}\n" for m in lines
            )
        readme = README.format(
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
        )
        if authored:
            readme = _authored_readme(readme, format_seconds_ptbr(timeline.duration_us))
        if edited:
            readme = readme.replace("6. Confira:", EDITED_STEP + "6. Confira:", 1)
        if synced:
            readme += "\nSINCRONIA: em tempos.csv, sincronia_audio_ms desloca o áudio dentro do clipe ANTES do corte; negativo adianta, positivo atrasa. Separe o áudio, apare/preencha à duração do clipe e só depois faça o corte. As mídias do pacote continuam sendo as fontes sem alteração.\n"
        readme = readme.replace("\n", "\r\n")
        support = {
            "falas.srt": srt.encode("utf-8"),
            "tempos.csv": csv_text.encode("utf-8"),
            "LEIA-ME.txt": readme.encode("utf-8"),
        }
        manifest: dict[str, Any] = {
            "format": CAPCUT_FORMAT,
            "native_draft": False,
            "project_id": timeline.project_id,
            "project_name": project_name,
            "timeline_sha256": timeline.timeline_sha256,
            "complete": timeline.complete,
            "status": "completa" if timeline.complete else INCOMPLETE_LABEL,
            "duration_us": timeline.duration_us,
            "audio": {
                **timeline.audio_source,
                "packaged": audio_entry,
                **({"note": audio_note} if authored else {}),
            },
            **({"origin_kind": "autoral"} if authored else {}),
            "clips": entries,
            "speech": {
                "sha256": timeline.speech_sha256,
                "items": [
                    {
                        "id": i.id,
                        "number": i.number,
                        "revision": i.revision,
                        "start_us": i.start_us,
                        "end_us": i.end_us,
                        "text_sha256": i.text_sha256,
                    }
                    for i in timeline.speech_items
                ],
            },  # fmt: skip
            "files": {name: _sha(data) for name, data in support.items()},
            "issues": [i.model_dump(mode="json") for i in timeline.issues],
            "created_at": created_at,
            "generator": f"AlterLife Studio {__version__}",
        }
        archive.writestr("manifesto.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        for name, data in support.items():
            archive.writestr(name, data)
    return buffer.getvalue(), manifest


def _speech_differences(packaged: list[dict[str, Any]], timeline: TimelineView) -> list[str]:
    """Falas do ``falas.srt`` do pacote × falas atuais: texto, tempos, falas novas e removidas."""
    current = {i.id: i for i in timeline.speech_items}
    found: list[str] = []
    for entry in packaged:
        item = current.get(entry.get("id"))
        number = entry.get("number", 0)
        if item is None:
            found.append(f"Fala {number:02d}: não existe mais no projeto, mas está no falas.srt do pacote.")
            continue
        if item.text_sha256 != entry.get("text_sha256"):
            found.append(f"Fala {item.number:02d}: o texto mudou; agora é {_quote(item.text)}.")
        if (item.start_us, item.end_us) != (entry.get("start_us"), entry.get("end_us")):
            found.append(
                f"Fala {item.number:02d}: os tempos mudaram "
                f"({_span(entry.get('start_us'), entry.get('end_us'))} → {_span(item.start_us, item.end_us)} s)."
            )
    known = {e.get("id") for e in packaged}
    for item in timeline.speech_items:
        if item.id not in known:
            found.append(f"Fala {item.number:02d}: nova, fora do falas.srt do pacote.")
    if found:
        found.insert(0, "As falas mudaram desde o pacote: o falas.srt dele está desatualizado.")
    return found


def _quote(text: str, limit: int = 60) -> str:
    text = " ".join(text.split())
    return f"“{text if len(text) <= limit else text[: limit - 1] + '…'}”"


def _span(start: Any, end: Any) -> str:
    if not isinstance(start, int) or not isinstance(end, int):
        return "?"
    return f"{format_seconds_ptbr(start)}–{format_seconds_ptbr(end)}"


def _authored_readme(readme: str, duration: str) -> str:
    """Troca os passos 2, 4 e 5 (com as linhas de continuação) pelos da obra autoral."""
    out: list[str] = []
    skip = False
    for line in readme.splitlines(keepends=True):
        if line[:2] in ("2.", "4.", "5.") and line[2:3] == " ":
            out.append(AUTHORED_STEPS[line[0]].format(duration=duration))
            skip = True
            continue
        if skip and line.startswith("   "):
            continue
        skip = False
        out.append(line)
    return "".join(out)


def check_package(data: bytes | Path, timeline: TimelineView) -> PackageCheck:
    """Confere um pacote de volta: formato, projeto, IDs/revisões/tempos, falas e hashes de todos os arquivos."""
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
    recorded = manifest.get("files") or {}
    for name in SUPPORT_FILES:
        if name not in names:
            files_ok = False
            differences.append(f"Falta no pacote: {name}.")
        elif name not in recorded:
            files_ok = False
            differences.append(
                f"O manifesto não guarda o hash de {name} (pacote antigo): monte o pacote de novo."
            )
        elif _sha(archive.read(name)) != recorded[name]:
            files_ok = False
            differences.append(f"Arquivo alterado: {name}.")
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
        usable = clip.status in USABLE_STATUSES
        if (clip.result_id if usable else None) != entry.get("result_id"):
            differences.append(f"{code}: o resultado aprovado mudou.")
        elif usable and (
            clip.source_out_us != entry.get("source_out_us")
            or clip.source_in_us != entry.get("source_in_us", 0)
        ):
            differences.append(f"{code}: o trecho usado do clip mudou.")
        elif usable and (round(clip.gain_db * 10) if clip.gain_applied else 0) != entry.get(
            "gain_tenths_db", 0
        ):
            differences.append(f"{code}: o ganho do clip mudou.")
        if usable and (clip.edit.audio_shift_us if clip.edit and clip.audio_policy == "preserve" else 0) != entry.get("audio_shift_us", 0):
            differences.append(f"{code}: a sincronia do clip mudou.")
        if clip.audio_policy != entry.get("audio_policy"):
            differences.append(f"{code}: a decisão de áudio mudou.")
    missing_blocks = set(current) - {e.get("block_id") for e in packaged}
    for block_id in missing_blocks:
        differences.append(f"B{current[block_id].block_position:02d}: bloco novo, fora do pacote.")
    if manifest.get("duration_us") != timeline.duration_us:
        differences.append(
            "A duração da montagem mudou."
            if manifest.get("origin_kind") == "autoral"
            else "A duração do áudio original mudou."
        )
    speech = manifest.get("speech")
    if not isinstance(speech, dict):
        differences.append(
            "O pacote não registra as falas (pacote antigo): o falas.srt pode estar desatualizado."
        )
    else:
        differences.extend(_speech_differences(speech.get("items") or [], timeline))
    same = (
        project_ok
        and not differences
        and manifest.get("timeline_sha256") == timeline.timeline_sha256
        and isinstance(speech, dict)
        and speech.get("sha256") == timeline.speech_sha256
    )
    if project_ok and not differences and not same:
        differences.append("O hash da linha do tempo ou das falas mudou.")
    return PackageCheck(
        format_ok=True, project_matches=project_ok, same_timeline=same, files_ok=files_ok,
        clips_checked=len(packaged), differences=differences,
    )  # fmt: skip
