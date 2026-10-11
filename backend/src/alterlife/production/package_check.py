"""Conferência do pacote exportado contra o roteiro aprovado (F2-21; F2-25 também nos pacotes de imagem e de quadro), no
lugar do grep à mão.

Confere, pelo texto EXATO do zip (``prompts/<prefixo>.txt``, o mesmo que a fila manda ao Flow), cada item com
``ok`` / ``falta`` / ``diverge`` e o trecho exato:

- as linhas obrigatórias do roteiro aprovado: identidade dos essenciais, Ação, Câmera, Continuidade, Falas e a duração
  planejada (no pacote de imagem e de quadro, a Continuidade), com a mesma limpeza da exportação (sem numeração de
  imagens escrita à mão; na imagem parada, sem texto de clipe);
- a linha INPUTS do Estúdio contra os anexos do item (``inputs:ordem``) e base × variante na Identidade
  (``identidade:contradicao``);
- o modo (Elementos/Frames) e a abertura de Elementos (na continuação, F2-34, a abertura de continuação; em Frames o
  Fim é opcional);
- as imagens esperadas × anexadas (ids e SHA-256 do manifesto e dos arquivos do zip) e o limite do modelo;
- a escolha das imagens do vídeo (cena com personagens indo só com o Quadro A sem escolha de ninguém é divergência); a
  duração que cabe (com a tolerância de 40 ms da linha do tempo); a aprovação ainda em dia; os avisos do pacote.

Só leitura: não grava, não gera, não envia. A parte que decide (``check_item``) é pura; ``check_flow_export`` só junta
as evidências do banco e do zip.
"""

from __future__ import annotations

import hashlib
import zipfile

from ..domain.errors import NotFound
from ..domain.library import EntityKind
from ..domain.production import (
    CheckStatus,
    FlowExportItem,
    FlowPackageCheck,
    PackageCheckEntry,
    PackageItemCheck,
)
from ..domain.prompts import FIELD_LABELS, PromptDependencies, PromptFields, VideoReferenceChoice
from ..domain.speech_budget import DEFAULT_SPEECH_RATE, production_lines, speech_budget
from ..domain.timecode import format_seconds_ptbr
from ..prompts.flow_refs import default_video_choice, essential_ids, essential_lines, video_selection
from ..prompts.package_text import (
    INPUTS_PREFIX,
    VARIANT_OVERRIDES,
    attachment_labels,
    clean_block,
    empty_phrases,
    empty_setting_lines,
    inputs_line,
    numbered,
    scene_settings,
    strip_empty,
    variant_conflicts,
)
from ..prompts.service import cast_specs, prompt_snapshot, prompt_view_in, video_choice_origin
from ..storage.database import Database
from ..storage.media import MediaStore
from .flow import (
    CONTINUATION_FROM_START,
    ELEMENTS_FROM_START,
    PACKAGE_OPENINGS,
    _export_view,
    _mark_stale,
    flow_export_file,
)
from .returns import DURATION_TOLERANCE_US

ESSENTIAL_HEADER = "Essencial nesta cena (não pode faltar nem mudar):"
DIRECTION_FIELDS = ("action", "camera", "continuity", "dialogue")
_LABEL_LINES = tuple(FIELD_LABELS.values())
_FRAME_FILES = {"inicio": "quadro-inicial-aprovado", "fim": "quadro-final-aprovado"}
_RANK = {"ok": 0, "falta": 1, "diverge": 2, "impedimento": 3}


def _worst(statuses) -> CheckStatus:
    return max(statuses, key=_RANK.__getitem__, default="ok")


def _is_label(line: str) -> bool:
    return any(line == f"{label}:" or line.startswith(f"{label}: ") for label in _LABEL_LINES)


def field_block(label: str, value: str) -> str:
    """O campo como o texto de geração o escreve (mesma regra de ``template.assemble_text``)."""
    return f"{label}:\n{value}" if value and "\n" in value else f"{label}: {value or '(a definir)'}"


def _contiguous(lines: list[str], wanted: list[str]) -> bool:
    n = len(wanted)
    return any(lines[i : i + n] == wanted for i in range(len(lines) - n + 1))


def _found_block(lines: list[str], label: str) -> str | None:
    """O bloco do campo no texto do pacote: da linha do rótulo até o próximo rótulo de campo."""
    for i, line in enumerate(lines):
        if line == f"{label}:" or line.startswith(f"{label}: "):
            end = next((j for j in range(i + 1, len(lines)) if _is_label(lines[j])), len(lines))
            return "\n".join(lines[i:end])
    return None


def _line_entry(key: str, label: str, block: str, lines: list[str], field_label: str) -> PackageCheckEntry:
    wanted = block.split("\n")
    if _contiguous(lines, wanted):
        return PackageCheckEntry(key=key, label=label, status="ok", expected=block, found=block)
    found = _found_block(lines, field_label)
    if found is None:
        return PackageCheckEntry(
            key=key, label=label, status="falta", expected=block, detail=f"“{field_label}” não está no texto."
        )
    missing = [w for w in wanted if w not in lines]
    return PackageCheckEntry(
        key=key, label=label, status="diverge", expected=block, found=found,
        detail="Linhas do roteiro aprovado ausentes no texto: " + " | ".join(missing) if missing
        else "As linhas existem, mas não juntas e na ordem do roteiro aprovado.",
    )  # fmt: skip


def _text_entry(
    item: FlowExportItem, package_text: str | None, recorded_sha: str | None
) -> PackageCheckEntry:
    name = f"prompts/{item.file_prefix}.txt"
    if package_text is None:
        return PackageCheckEntry(
            key="texto", label="Texto exato do pacote", status="falta", expected=name,
            detail="O arquivo de texto do item não está no zip; a conferência abaixo usa o texto do manifesto.",
        )  # fmt: skip
    sha = hashlib.sha256(package_text.encode("utf-8")).hexdigest()
    if package_text != item.text:
        a, b = package_text.split("\n"), item.text.split("\n")
        i = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
        return PackageCheckEntry(
            key="texto", label="Texto exato do pacote", status="diverge",
            expected=b[i] if i < len(b) else "(fim do texto)", found=a[i] if i < len(a) else "(fim do texto)",
            detail=f"{name} difere do texto do manifesto na linha {i + 1}.",
        )  # fmt: skip
    if recorded_sha and recorded_sha != sha:
        return PackageCheckEntry(
            key="texto", label="Texto exato do pacote", status="diverge", expected=recorded_sha, found=sha,
            detail="SHA-256 do texto diferente do registrado na exportação.",
        )  # fmt: skip
    return PackageCheckEntry(
        key="texto", label="Texto exato do pacote", status="ok", found=name, detail=f"sha256 {sha}"
    )


def _continued(item: FlowExportItem) -> bool:
    """F2-34: o quadro inicial fixado é o último quadro do vídeo da cena anterior."""
    return any(p.role == "inicio" and p.continuation for p in item.pinned_frames)


def _mode_entry(
    text: str, video_mode: str | None, expected_mode: str | None, continued: bool = False
) -> PackageCheckEntry:
    label = "Modo do vídeo"
    if video_mode is None:
        return PackageCheckEntry(
            key="modo", label=label, status="falta", expected=expected_mode,
            detail="Pacote sem modo registrado (anterior a 04/10/2026): monte um pacote novo.",
        )  # fmt: skip
    if expected_mode and expected_mode != video_mode:
        return PackageCheckEntry(
            key="modo", label=label, status="diverge", expected=expected_mode, found=video_mode,
            detail="O pacote foi montado em outro modo.",
        )  # fmt: skip
    opening = text.split("\n")[1] if "\n" in text else ""
    if continued and opening != CONTINUATION_FROM_START:
        return PackageCheckEntry(
            key="modo", label=label, status="diverge", expected=CONTINUATION_FROM_START, found=opening,
            detail="Continuação sem a abertura “continua exatamente desta pose, sem corte” logo depois do título.",
        )  # fmt: skip
    if video_mode == "Elementos" and not continued and opening != ELEMENTS_FROM_START:
        return PackageCheckEntry(
            key="modo", label=label, status="diverge", expected=ELEMENTS_FROM_START, found=opening,
            detail="Elementos sem a abertura aprovada logo depois do título.",
        )  # fmt: skip
    if video_mode == "Frames" and ELEMENTS_FROM_START in text:
        return PackageCheckEntry(
            key="modo", label=label, status="diverge", expected="sem a abertura de Elementos",
            found=ELEMENTS_FROM_START, detail="Frames com a abertura de Elementos no texto.",
        )  # fmt: skip
    return PackageCheckEntry(key="modo", label=label, status="ok", expected=video_mode, found=video_mode)


def _frame_entries(
    item: FlowExportItem, roles: tuple[str, ...], files: dict[str, str], approved: dict[str, str | None]
) -> list[PackageCheckEntry]:
    out: list[PackageCheckEntry] = []
    for role in roles:
        key, label = f"imagem:quadro-{role}", f"Quadro {'inicial' if role == 'inicio' else 'final'} aprovado"
        now = approved.get(role)
        pin = next((p for p in item.pinned_frames if p.role == role), None)
        name = next(
            (n for n in files if n.startswith(f"referencias/{item.code}/") and _FRAME_FILES[role] in n), None
        )
        expected = f"sha256 {now}" if now else "nenhum quadro aprovado agora"
        if pin is None:
            out.append(PackageCheckEntry(key=key, label=label, status="falta", expected=expected,
                                         detail="O pacote não fixou este quadro."))  # fmt: skip
        elif name is None:
            out.append(PackageCheckEntry(key=key, label=label, status="falta", expected=f"sha256 {pin.sha256}",
                                         detail="Arquivo do quadro ausente no zip."))  # fmt: skip
        elif files[name] != pin.sha256:
            out.append(PackageCheckEntry(key=key, label=label, status="diverge", expected=f"sha256 {pin.sha256}",
                                         found=f"{name} sha256 {files[name]}",
                                         detail="Imagem trocada: o arquivo do zip não é o quadro fixado."))  # fmt: skip
        elif now != pin.sha256:
            out.append(PackageCheckEntry(key=key, label=label, status="diverge", expected=expected,
                                         found=f"sha256 {pin.sha256}",
                                         detail="O quadro aprovado mudou depois do pacote: monte outro."))  # fmt: skip
        else:
            out.append(PackageCheckEntry(key=key, label=label, status="ok", expected=expected,
                                         found=f"{name} sha256 {pin.sha256}"))  # fmt: skip
    return out


def _reference_entries(
    item: FlowExportItem, deps: PromptDependencies, files: dict[str, str]
) -> list[PackageCheckEntry]:
    pairs, problems = video_selection(deps)
    out = [
        PackageCheckEntry(key=f"escolha-pendente:{n}", label="Imagem escolhida indisponível", status="diverge",
                          detail=p)
        for n, p in enumerate(problems)
    ]  # fmt: skip
    sent = {r.reference_id: r for r in item.reference_versions}
    for cast, ref in pairs:
        key, label = f"imagem:{ref.reference_id}", f"Imagem de {cast.entity_name}"
        expected = f"{ref.reference_id} sha256 {ref.sha256}"
        got = sent.get(ref.reference_id)
        if got is None:
            out.append(PackageCheckEntry(key=key, label=label, status="falta", expected=expected,
                                         detail="Imagem escolhida para o vídeo não está no pacote."))  # fmt: skip
        elif got.sha256 != ref.sha256:
            out.append(PackageCheckEntry(key=key, label=label, status="diverge", expected=expected,
                                         found=f"{got.reference_id} sha256 {got.sha256}",
                                         detail="Versão da imagem diferente da revisão aprovada."))  # fmt: skip
        elif not got.file or got.file not in files:
            out.append(PackageCheckEntry(key=key, label=label, status="falta", expected=expected,
                                         detail=f"Arquivo ausente no zip ({got.file or 'sem nome'})."))  # fmt: skip
        elif files[got.file] != ref.sha256:
            out.append(PackageCheckEntry(key=key, label=label, status="diverge", expected=expected,
                                         found=f"{got.file} sha256 {files[got.file]}",
                                         detail="Imagem trocada: o arquivo do zip não é a imagem esperada."))  # fmt: skip
        else:
            out.append(PackageCheckEntry(key=key, label=label, status="ok", expected=expected,
                                         found=f"{got.file} sha256 {files[got.file]}"))  # fmt: skip
    expected_ids = [r.reference_id for _, r in pairs]
    sent_ids = [r.reference_id for r in item.reference_versions]
    for extra in (r for r in item.reference_versions if r.reference_id not in expected_ids):
        out.append(PackageCheckEntry(key=f"imagem:{extra.reference_id}", label=f"Imagem de {extra.entity_name}",
                                     status="diverge", found=f"{extra.reference_id} sha256 {extra.sha256}",
                                     detail="Imagem a mais: não está na escolha do vídeo da revisão aprovada."))  # fmt: skip
    common = [i for i in sent_ids if i in expected_ids]
    if common != [i for i in expected_ids if i in sent_ids]:
        out.append(PackageCheckEntry(key="imagens:ordem", label="Ordem das imagens", status="diverge",
                                     expected=", ".join(expected_ids), found=", ".join(sent_ids)))  # fmt: skip
    known = {r.file for r in item.reference_versions if r.file}
    for name in sorted(files):
        if (
            name.startswith(f"referencias/{item.code}/")
            and name not in known
            and not any(f in name for f in _FRAME_FILES.values())
        ):
            out.append(PackageCheckEntry(key=f"arquivo:{name}", label="Arquivo a mais no zip", status="diverge",
                                         found=f"{name} sha256 {files[name]}",
                                         detail="Arquivo de referência que o manifesto não lista."))  # fmt: skip
    return out


def _attached_entries(item: FlowExportItem, files: dict[str, str]) -> list[PackageCheckEntry]:
    """Pacote de imagem ou de quadro: cada imagem do elenco do manifesto está no zip, com o SHA-256 dela."""
    out: list[PackageCheckEntry] = []
    for ref in item.reference_versions:
        key, label = f"imagem:{ref.reference_id}", f"Imagem de {ref.entity_name}"
        expected = f"{ref.reference_id} sha256 {ref.sha256}"
        if not ref.file or ref.file not in files:
            out.append(PackageCheckEntry(key=key, label=label, status="falta", expected=expected,
                                         detail=f"Arquivo ausente no zip ({ref.file or 'sem nome'})."))  # fmt: skip
        elif files[ref.file] != ref.sha256:
            out.append(PackageCheckEntry(key=key, label=label, status="diverge", expected=expected,
                                         found=f"{ref.file} sha256 {files[ref.file]}",
                                         detail="Imagem trocada: o arquivo do zip não é a imagem esperada."))  # fmt: skip
        else:
            out.append(PackageCheckEntry(key=key, label=label, status="ok", expected=expected,
                                         found=f"{ref.file} sha256 {files[ref.file]}"))  # fmt: skip
    return out


def inputs_entry(
    item: FlowExportItem, deps: PromptDependencies, lines: list[str], video_mode: str | None, frame: str | None
) -> PackageCheckEntry:
    """A linha INPUTS do texto bate com os anexos do item (quadros fixados, depois as imagens do elenco, na ordem do
    manifesto), e nenhuma outra linha numera imagens."""
    key, label = "inputs:ordem", "Linha INPUTS × anexos"
    expected = inputs_line(attachment_labels(
        deps, [p.role for p in item.pinned_frames], item.reference_versions, video_mode=video_mode, frame=frame,
        continuation=_continued(item),
    ))  # fmt: skip
    found = [x for x in lines if x.startswith(INPUTS_PREFIX)]
    if not found:
        return PackageCheckEntry(
            key=key, label=label, status="falta", expected=expected,
            detail="Texto sem a linha INPUTS do Estúdio (pacote anterior à F2-25): monte um pacote novo.",
        )  # fmt: skip
    if len(found) > 1 or found[0] != expected:
        return PackageCheckEntry(
            key=key, label=label, status="diverge", expected=expected, found=" | ".join(found),
            detail="A linha INPUTS não bate com a ordem e o papel dos anexos deste item.",
        )  # fmt: skip
    stray = [x for x in lines[1:] if x not in PACKAGE_OPENINGS and not x.startswith(INPUTS_PREFIX) and numbered(x)]
    if stray:
        return PackageCheckEntry(
            key=key, label=label, status="diverge", expected=expected, found=stray[0],
            detail="Numeração de imagens fora da linha INPUTS: o gerador recebe duas numerações.",
        )  # fmt: skip
    return PackageCheckEntry(key=key, label=label, status="ok", expected=expected, found=found[0])


def identity_entry(
    deps: PromptDependencies, lines: list[str], specs: dict[str, tuple[str, str | None]]
) -> PackageCheckEntry:
    """Base × variante na Identidade do texto. Cenário com variante: só a descrição da variante (falta se ela estiver
    vazia; diverge se a base vier junto). Personagem e objeto: base + variante com a marca “a variante substitui o que
    contradiz a base” (sem a marca: diverge se a variante nega o que a base afirma, falta nos outros casos, porque
    oposição de cor ou forma não se detecta pelo texto)."""
    key, label = "identidade:contradicao", "Base × variante na Identidade"
    expected = f"cenário com variante: só a variante; personagem e objeto: base + variante marcada “{VARIANT_OVERRIDES}”"
    checked: list[str] = []
    problems: list[tuple[CheckStatus, str]] = []
    for cast in deps.cast:
        if not cast.variant_id:
            continue
        base, variant = specs.get(cast.entity_id, ("", ""))
        name, look, variant = cast.entity_name, cast.variant_name, variant or ""
        checked.append(f"{name} — “{look}”")
        line = next((x for x in lines if x.startswith(f"• {name} (")), None)
        if line is None:
            problems.append(("falta", f"{name}: sem linha na Identidade do texto."))
            continue
        base = strip_empty(base)[0].strip()
        # O trecho da base que a variante não repete (as duas costumam abrir igual: “Sala de jantar de mansão, à
        # noite: …”), para não tomar o começo comum como “a base veio junto”.
        same = next((i for i, (a, b) in enumerate(zip(base, variant, strict=False)) if a != b), len(base))
        rest = base[same:].strip()
        probe = (rest if len(rest) >= 12 else base)[:40]
        has_base = bool(probe) and probe in line
        conflicts = variant_conflicts(base, variant) if has_base else []
        opposed = f" A variante nega {', '.join(conflicts)}, que a base afirma." if conflicts else ""
        if cast.entity_kind == EntityKind.SETTING:
            if not variant.strip():
                problems.append(("falta", f"{name}: a variante “{look}” não tem descrição, e a Identidade fica com a "
                                 "base. Escreva a descrição completa da variante na Biblioteca."))  # fmt: skip
            elif has_base:
                problems.append(("diverge", f"{name}: a Identidade junta a base e a variante “{look}”; cenário com "
                                 f"variante usa só a descrição da variante.{opposed} Atualize o roteiro."))  # fmt: skip
        elif has_base and VARIANT_OVERRIDES not in line:
            problems.append((
                "diverge" if conflicts else "falta",
                f"{name}: base e variante “{look}” sem a marca “{VARIANT_OVERRIDES}”."
                + (opposed or " Oposição de cor ou forma não se detecta pelo texto.")
                + " Atualize o roteiro.",
            ))  # fmt: skip
    if not checked:
        return PackageCheckEntry(key=key, label=label, status="ok", expected=expected,
                                 detail="Nenhum item com variante nesta cena.")  # fmt: skip
    return PackageCheckEntry(
        key=key, label=label, status=_worst(s for s, _ in problems), expected=expected, found="; ".join(checked),
        detail=" ".join(m for _, m in problems),
    )  # fmt: skip


def empty_setting_entry(deps: PromptDependencies, lines: list[str]) -> PackageCheckEntry:
    """Cenário da cena com oração de cenário VAZIO (“sem personagens”, “cenário vazio”…) na Identidade ou nos
    essenciais: a descrição foi escrita para a imagem da Biblioteca e contradiz os personagens da cena."""
    key, label = "identidade:cenario-vazio", "Cenário vazio na Identidade da cena"
    settings = scene_settings(deps)
    expected = "a Identidade do cenário sem “sem personagens”, “sem pessoas”, “cenário vazio”, “nenhum personagem”"
    if not settings:
        return PackageCheckEntry(key=key, label=label, status="ok", expected=expected,
                                 detail="Nenhum cenário no elenco desta cena.")  # fmt: skip
    left = empty_setting_lines(lines, settings)
    if left:
        phrases = ", ".join(dict.fromkeys(p for line in left for p in empty_phrases(line)))
        return PackageCheckEntry(
            key=key, label=label, status="diverge", expected=expected, found=left[0],
            detail=f"Sobrou pedido de cenário vazio ({phrases}): contradiz os personagens da cena. Monte o pacote de "
            "novo (o Estúdio retira) ou atualize o roteiro.",
        )  # fmt: skip
    return PackageCheckEntry(key=key, label=label, status="ok", expected=expected, found=", ".join(settings))


def duration_entry(fit: dict | None) -> PackageCheckEntry:
    """Duração que cabe no clipe. Até 40 ms acima do máximo do modelo cabe pela tolerância da linha do tempo (o clipe
    fica no máximo um quadro mais curto que o bloco, como na Parte 1 com 10,03 s e 10,04 s)."""
    label = "Duração que cabe no clipe"
    if not fit:
        return PackageCheckEntry(
            key="duracao", label=label, status="falta", detail="Pacote sem conferência de duração."
        )
    detail = fit.get("message", "")
    if fit.get("fits") is True:
        return PackageCheckEntry(
            key="duracao", label=label, status="ok", found=fit.get("status"), detail=detail
        )
    if fit.get("fits") is False:
        over = (fit.get("planned_us") or 0) - (fit.get("max_clip_us") or 0)
        if fit.get("max_clip_us") and 0 < over <= DURATION_TOLERANCE_US:
            return PackageCheckEntry(
                key="duracao", label=label, status="ok", found=fit.get("status"),
                detail=f"{over / 1000:.0f} ms acima do máximo do modelo: cabe pela tolerância de "
                f"{DURATION_TOLERANCE_US // 1000} ms da linha do tempo.",
            )  # fmt: skip
        return PackageCheckEntry(
            key="duracao", label=label, status="diverge", found=fit.get("status"), detail=detail
        )
    return PackageCheckEntry(
        key="duracao", label=label, status="falta", found=fit.get("status"),
        detail=detail or "Duração do clipe não confirmada para o modelo do pacote.",
    )  # fmt: skip


def _choice_entry(
    choice: VideoReferenceChoice | None, characters: list[str], default_names: list[str]
) -> PackageCheckEntry:
    """Escolha das imagens do vídeo em Elementos. Cena com personagens que vai só com o Quadro A é divergência, a menos
    que alguém tenha escolhido isso na cena (escolha explícita, mesmo “só o Quadro A”): é a lição da humanização da
    C11, em que personagens sem imagem própria no vídeo viraram pessoas."""
    label = "Escolha das imagens do vídeo"
    if choice is not None:
        who = (
            f"escolha padrão (regra do agente), pedida por {choice.requested_by or 'não registrado'}"
            if choice.origin == "regra_padrao"
            else f"escolha de {choice.actor}"
        )
        return PackageCheckEntry(key="escolha", label=label, status="ok", found=who,
                                 detail="; ".join(choice.reasons))  # fmt: skip
    expected = "escolha padrão: " + ", ".join(default_names) if default_names else None
    if characters:
        return PackageCheckEntry(
            key="escolha", label=label, status="diverge",
            expected=expected or "imagens dos personagens ou “só o Quadro A” escolhido na cena",
            found="sem escolha: vai só o Quadro A",
            detail=f"Cena com personagens ({', '.join(characters)}) indo só com o Quadro A sem ninguém ter escolhido "
            "isso (lição da humanização da C11). "
            + ("Aplique a escolha padrão (regra do agente) ou escolha na tela da cena"
               if default_names else "Nenhum essencial tem imagem utilizável: aprove uma imagem ou escolha na tela "
               "da cena (inclusive “só o Quadro A”)")
            + ", aprove e monte o pacote de novo.",
        )  # fmt: skip
    if default_names:
        return PackageCheckEntry(
            key="escolha", label=label, status="falta", expected=expected,
            found="sem escolha: vai só o Quadro A",
            detail="A cena tem essenciais com imagem e nenhuma escolha: aplique a escolha padrão (regra do agente) ou "
            "escolha na tela da cena, aprove e monte o pacote de novo.",
        )  # fmt: skip
    return PackageCheckEntry(key="escolha", label=label, status="ok", found="sem escolha: só o Quadro A",
                             detail="Cena sem personagens e sem essencial com imagem utilizável.")  # fmt: skip


def check_item(
    item: FlowExportItem,
    *,
    video_mode: str | None,
    expected_mode: str | None,
    confirmed_references: int,
    model_label: str,
    package_text: str | None,
    recorded_text_sha: str | None,
    package_files: dict[str, str],
    fields: PromptFields,
    deps: PromptDependencies,
    approved_frames: dict[str, str | None],
    choice: VideoReferenceChoice | None,
    superseded_by: str | None = None,
    media_kind: str = "video",
    frame: str | None = None,
    specs: dict[str, tuple[str, str | None]] | None = None,
    speech_rate: float = DEFAULT_SPEECH_RATE,
) -> PackageItemCheck:
    """Confere um item do pacote (vídeo, imagem ou quadro). Puro: recebe o texto exato do zip, os SHA-256 dos arquivos
    do zip, a revisão aprovada do roteiro (campos, dependências e as descrições base/variante do elenco) e os quadros
    aprovados agora. No pacote de imagem e de quadro: texto, aprovação, essenciais, Continuidade, INPUTS, base ×
    variante e as imagens do zip (modo, câmera, falas, escolha do vídeo e duração são do vídeo)."""
    still = media_kind == "image"
    text = package_text if package_text is not None else item.text
    lines = text.split("\n")
    entries = [_text_entry(item, package_text, recorded_text_sha)]
    if superseded_by:
        entries.append(PackageCheckEntry(
            key="substituido", label="Pacote em vigor", status="diverge", found=f"substituído por {superseded_by}",
            detail="Há um pacote mais novo com esta cena: não use este para gerar.",
        ))  # fmt: skip
    entries.append(PackageCheckEntry(
        key="aprovacao", label="Roteiro aprovado em dia", status="diverge" if item.stale_reason else "ok",
        expected=f"revisão {item.prompt_revision} aprovada", detail=item.stale_reason or "",
    ))  # fmt: skip
    if not still:
        entries.append(_mode_entry(text, video_mode, expected_mode, _continued(item)))
    essentials = [c for i in essential_ids(deps) for c in deps.cast if c.entity_id == i]
    for n, (cast, line) in enumerate(zip(essentials, essential_lines(deps, fields), strict=True)):
        line = clean_block(line, still=still, settings=scene_settings(deps))
        if n == 0 and ESSENTIAL_HEADER not in lines:
            entries.append(PackageCheckEntry(key="essencial:titulo", label="Bloco dos essenciais", status="falta",
                                             expected=ESSENTIAL_HEADER))  # fmt: skip
        found = next((x for x in lines if x.startswith("•") and cast.entity_name in x), None)
        status: CheckStatus = "ok" if line in lines else "diverge" if found else "falta"
        entries.append(PackageCheckEntry(key=f"essencial:{cast.entity_id}", label=f"Identidade do essencial: "
                                         f"{cast.entity_name}", status=status, expected=line,
                                         found=line if status == "ok" else found))  # fmt: skip
    for name in ("continuity",) if still else DIRECTION_FIELDS:
        value = getattr(fields, name)
        if name == "dialogue" and not value:
            continue  # sem falas no roteiro: o texto não tem a linha
        label = FIELD_LABELS[name]
        block = clean_block(field_block(label, value), still=still)
        entries.append(_line_entry(f"campo:{name}", label, block, lines, label))
    if not still:
        duration_label = FIELD_LABELS["planned_duration_us"]
        entries.append(_line_entry(
            "campo:planned_duration_us", duration_label,
            f"{duration_label}: {format_seconds_ptbr(fields.planned_duration_us)} s", lines, duration_label,
        ))  # fmt: skip
    entries.append(inputs_entry(item, deps, lines, video_mode, frame))
    entries.append(identity_entry(deps, lines, specs or {}))
    entries.append(empty_setting_entry(deps, lines))
    if still:
        entries += _attached_entries(item, package_files)
    elif video_mode == "Frames":
        # F2-34: na continuação, o Fim é opcional (só é conferido se o pacote o fixou)
        roles = ("inicio",) if _continued(item) and not any(p.role == "fim" for p in item.pinned_frames) else (
            "inicio", "fim")  # fmt: skip
        entries += _frame_entries(item, roles, package_files, approved_frames)
        if item.reference_versions:
            entries.append(PackageCheckEntry(key="imagens:frames", label="Imagens do elenco em Frames",
                                             status="diverge", found=str(len(item.reference_versions)),
                                             detail="Frames leva só os quadros Início e Fim."))  # fmt: skip
    else:
        entries += _frame_entries(item, ("inicio",), package_files, approved_frames)
        entries += _reference_entries(item, deps, package_files)
        total = 1 + len(item.reference_versions)
        entries.append(PackageCheckEntry(
            key="imagens:limite", label=f"Limite de {model_label}",
            status="ok" if total <= confirmed_references else "diverge",
            expected=f"até {confirmed_references} (o Quadro A conta)", found=str(total),
        ))  # fmt: skip
        characters = [c.entity_name for c in deps.cast if c.entity_kind == EntityKind.CHARACTER]
        defaults = [] if choice else [c.entity_name for c, _, _ in default_video_choice(deps).chosen]
        entries.append(_choice_entry(choice, characters, defaults))
    if not still:
        entries.append(duration_entry(item.duration_fit))
        budget = speech_budget(production_lines(fields.dialogue), fields.planned_duration_us,
                               speech_rate, item.block_position)
        entries.append(PackageCheckEntry(
            key="orcamento_fala", label="Falas cabem na cena",
            status="impedimento" if budget.excess_words else "ok",
            expected=f"até {budget.max_words} palavras", found=f"{budget.words} palavras",
            detail=budget.message or "Falas dentro da estimativa editorial.",
        ))
    return PackageItemCheck(
        item_code=item.code, file_prefix=item.file_prefix, block_position=item.block_position,
        prompt_id=item.prompt_id, prompt_revision=item.prompt_revision,
        status=_worst(e.status for e in entries), entries=entries,
        warnings=[*item.reference_warnings, *item.identity_gaps],
    )  # fmt: skip


def check_flow_export(
    db: Database,
    store: MediaStore,
    export_id: str,
    item_code: str | None = None,
    expected_mode: str | None = None,
) -> FlowPackageCheck:
    """Confere o pacote (vídeo, imagem ou quadro; todos os itens ou um) contra o roteiro aprovado. Só leitura."""
    from .queue_sources import approved_frame  # noqa: PLC0415 - evita ciclo

    with db.read() as conn:
        row = conn.execute("SELECT * FROM flow_exports WHERE id = ?", (export_id,)).fetchone()
        if row is None:
            raise NotFound("Exportação não encontrada.", export_id=export_id)
        view = _mark_stale(conn, _export_view(row))
        speech_rate = conn.execute("SELECT speech_rate FROM projects WHERE id = ?", (view.project_id,)).fetchone()[0]
        items = [i for i in view.items if item_code is None or i.code == item_code]
        if not items:
            raise NotFound("Item não encontrado neste pacote.", code="item_not_found", item_code=item_code)
        newer = (
            conn.execute("SELECT code FROM flow_exports WHERE id = ?", (view.superseded_by,)).fetchone()
            if view.superseded_by
            else None
        )
        evidence = []
        for item in items:
            snap = prompt_snapshot(conn, item.prompt_id, item.prompt_revision)
            if snap is None:
                raise NotFound("Revisão do roteiro do pacote não encontrada.", prompt_id=item.prompt_id)
            fields, _, deps = snap
            try:
                current = prompt_view_in(conn, item.prompt_id)
            except NotFound:
                current = None
            if current is not None and current.revision == item.prompt_revision:
                deps = current.dependencies  # com os escopos das imagens resolvidos, como na exportação
            frames = {
                role: (r["sha256"] if (r := approved_frame(conn, item.block_id, role)) else None)
                for role in ("inicio", "fim")
            }
            sha = conn.execute(
                "SELECT prompt_text_sha256 FROM flow_export_items WHERE export_id = ? AND item_code = ?",
                (export_id, item.code),
            ).fetchone()
            choice = video_choice_origin(conn, item.prompt_id, item.prompt_revision, deps)
            evidence.append(
                (item, fields, deps, frames, sha["prompt_text_sha256"] if sha else None, choice, cast_specs(conn, deps))
            )
    files: dict[str, str] = {}
    texts: dict[str, str] = {}
    package_file: CheckStatus = "falta"
    try:
        path, _ = flow_export_file(db, store, export_id)
    except NotFound:
        path = None
    if path is not None:
        content = path.read_bytes()
        package_file = "ok" if hashlib.sha256(content).hexdigest() == view.package_sha256 else "diverge"
        try:
            with zipfile.ZipFile(path) as archive:
                for name in archive.namelist():
                    if name.startswith("referencias/"):
                        files[name] = hashlib.sha256(archive.read(name)).hexdigest()
                    elif name.startswith("prompts/") and name.endswith(".txt"):
                        raw = archive.read(name).decode("utf-8")
                        texts[name] = raw[:-1] if raw.endswith("\n") else raw  # o zip grava o texto + "\n"
        except (zipfile.BadZipFile, UnicodeDecodeError):
            package_file = "diverge"  # zip ilegível: os itens abaixo ficam sem texto e sem arquivos (falta)
    model = view.flow_model or {}
    checks = [
        check_item(
            item, video_mode=view.video_mode, expected_mode=expected_mode,
            confirmed_references=int(model.get("confirmed_references") or 0),
            model_label=model.get("label") or "modelo não informado",
            package_text=texts.get(f"prompts/{item.file_prefix}.txt"), recorded_text_sha=sha,
            package_files=files, fields=fields, deps=deps, approved_frames=frames, choice=choice,
            superseded_by=(newer["code"] if newer else view.superseded_by), media_kind=view.media_kind,
            frame=view.frame, specs=specs, speech_rate=speech_rate,
        )
        for item, fields, deps, frames, sha, choice, specs in evidence
    ]  # fmt: skip
    return FlowPackageCheck(
        export_id=view.id, code=view.code, video_mode=view.video_mode, flow_model=model.get("key"),
        package_sha256=view.package_sha256, package_file=package_file,
        status=_worst([package_file, *(c.status for c in checks)]), items=checks,
    )  # fmt: skip
