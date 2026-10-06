"""Materializar o roteiro autoral aprovado: origem planejada, cenas (blocos), falas (segmentos), itens de cada cena
(vínculos) e roteiros de produção, na mesma transação da aprovação. Falha em qualquer passo desfaz tudo.

Regras (plano autoral, pontos 2–4, e parecer 51f12ac):
- cena comparada pela chave: igual em conteúdo e posição → nada; só a posição mudou → revisão ``retimed`` (mesmo
  delta, mesma duração); conteúdo mudou → revisão ``authored``; chave nova → bloco novo; chave ausente → ``deleted``;
- falas pela chave da fala: o segmento grava o tempo absoluto; mesmo texto, locutor e tempo relativo na mesma cena com
  outro absoluto → ``retimed``; absoluto igual → nada (inclusive quando a fala passa para outra cena numa divisão);
- vínculos = personagens + cenário + objetos da cena, com a aparência;
- roteiro de produção: nasce do roteiro autoral; campos que só o modelo escreveu acompanham revisões novas; campo
  editado por alguém recebe proposta pendente (agente ``Estúdio — pelo roteiro autoral``), nunca é sobrescrito;
  mudança só de posição não cria revisão (o texto de geração da obra autoral não tem número nem tempo absoluto);
- D-P2: a aprovação do roteiro decide as cenas e as falas daquela revisão. Cada bloco e fala escritos ou deslocados
  recebem a aprovação, com o decisor e o tipo do roteiro e a nota da revisão. Biblioteca, roteiros de produção,
  geração e resultados continuam com aprovação própria."""

from __future__ import annotations

import json
import sqlite3
import uuid

from ..domain.authored import SCRIPT_SOURCE_METHOD, AuthoredScriptRevision, PlannedScene
from ..domain.models import Decision, ReviewState, SubjectType
from ..domain.prompts import PROPOSAL_FORMAT, PromptFields
from ..domain.timecode import format_seconds_ptbr
from ..library.queries import load_library
from ..prompts import service as prompts
from ..prompts.flow_refs import carry_selection
from ..prompts.proposals import refresh_superseded
from ..prompts.template import DEFAULT_NEGATIVES, draft_fields
from ..storage.approvals import insert_decision
from ..storage.database import dumps
from ..storage.history import record_history
from ..storyboard.content import RETIMED
from ..storyboard.service import _bump_storyboard, _bump_transcript, _write_block, _write_segment
from .origin import planned_source

AUTHORED_AGENT = "Estúdio — pelo roteiro autoral"
SCRIPT_FIELDS = ("action", "dialogue", "camera", "planned_duration_us")  # vêm do roteiro autoral (D-P3)
TEMPLATE_FIELDS = (
    "identity",
    "style",
    "composition",
    "continuity",
    "negatives",
)  # vêm das fichas e do modelo
POSITIONAL = {"block_revision", "block_position", "block_start_us", "block_end_us"}
NEGATIVES_WITH_SPEECH = (
    "Sem legendas, textos sobrepostos ou marcas d'água; falas só em português do Brasil; não mudar forma, cor nem o "
    "número dos personagens; não acrescentar personagens fora do elenco do bloco."
)
# R6: na obra autoral não há original para trazer as falas. Ausência de diálogo não é ausência de som: ambiente leve.
# Não pode conter “sem voz gerada” (o bloqueio Falas × Evitar continua só para o texto antigo e o da direção).
NEGATIVES_SILENT = (
    "Sem legendas, textos sobrepostos ou marcas d'água; ninguém fala nesta cena: sem diálogo e sem voz; som ambiente "
    "leve do lugar, sem música; não mudar forma, cor nem o número dos personagens; não acrescentar personagens fora do "
    "elenco do bloco."
)


def _s(us: int) -> str:
    return format_seconds_ptbr(us)


def scene_summary(scene: PlannedScene) -> str:
    return scene.what or scene.title


def _names(conn: sqlite3.Connection, project_id: str) -> tuple[dict[str, str], dict[str, str]]:
    lib = load_library(conn, project_id)
    return (
        {eid: row["name"] for eid, row in lib.entities.items()},
        {vid: row["name"] for vid, row in lib.variants.items()},
    )


def authored_fields(scene: PlannedScene, names: dict[str, str], variants: dict[str, str]) -> dict:
    """Ação, Falas, Câmera e duração do roteiro de produção, nos formatos que a leitura narrativa já produz."""
    lines: list[str] = []
    for label, value in (("Onde", scene.where), ("O que acontece", scene.what), ("Começa", scene.starts),
                         ("Termina", scene.ends)):  # fmt: skip
        if value:
            lines.append(f"{label}: {value.rstrip('.')}.")
    look = {ref.entity_id: variants.get(ref.variant_id or "") for ref in scene.cast}
    acting = []
    for note in scene.acting:
        parts = []
        if note.visible:
            parts.append(f"o que se vê: {note.visible.rstrip('.')}")
        if note.emotion:
            how = "pelo que se vê acima" if note.visible else "no rosto, no olhar e na postura, sem exagero"
            parts.append(f"emoção a transmitir {how}: {note.emotion.rstrip('.')}")
        if parts:
            label = f" [{look[note.entity_id]}]" if look.get(note.entity_id) else ""
            acting.append(f"• {names.get(note.entity_id, '?')}{label}: " + " · ".join(parts) + ".")
    if acting:
        lines.append("Atuação:")
        lines.extend(acting)
    if scene.objects:
        lines.append(f"Objetos: {scene.objects.rstrip('.')}.")
    dialogue = [
        f"{names.get(line.speaker_entity_id, '?') if line.speaker_entity_id else line.speaker_label}: "
        f"“{line.text}” ({_s(line.start_us)}–{_s(line.end_us)} s nesta cena)"
        for line in scene.lines
    ]
    if dialogue:
        dialogue.append("Falas em português do Brasil.")
    return {
        "action": "\n".join(lines),
        "dialogue": "\n".join(dialogue),
        "camera": scene.camera,
        "planned_duration_us": scene.planned_duration_us,
    }


def _block_state(scene: PlannedScene, start: int, end: int, deleted: bool = False) -> dict:
    return {
        "title": scene.title,
        "source_start_us": start,
        "source_end_us": end,
        "observed_visual": "",
        "narrative_inference": scene_summary(scene),
        "uncertainty_notes": "",
        "boundary_kind": "planned",
        "frame_asset_ids": [],
        "deleted": deleted,
    }


def _row_state(row: sqlite3.Row) -> dict:
    return {
        "title": row["title"],
        "source_start_us": row["source_start_us"],
        "source_end_us": row["source_end_us"],
        "observed_visual": row["observed_visual"],
        "narrative_inference": row["narrative_inference"],
        "uncertainty_notes": row["uncertainty_notes"],
        "boundary_kind": row["boundary_kind"],
        "frame_asset_ids": json.loads(row["frame_asset_ids_json"]),
        "deleted": bool(row["deleted"]),
    }


def _write_retimed_block(
    conn, row: sqlite3.Row, start: int, end: int, *, note: str, actor: str, now: str
) -> int:
    """Só a posição: mesmo delta no início e no fim, mesma duração e mesmo conteúdo — senão falha (e desfaz)."""
    old = _row_state(row)
    if end - start != row["source_end_us"] - row["source_start_us"]:
        raise AssertionError("retimed com duração diferente")
    new = {**old, "source_start_us": start, "source_end_us": end}
    if any(new[k] != old[k] for k in old if k not in ("source_start_us", "source_end_us")):
        raise AssertionError("retimed com conteúdo diferente")
    return _write_block(conn, row, new, change_kind=RETIMED, changed=["source_start_us", "source_end_us"],
                        actor=actor, note=note, now=now)  # fmt: skip


def _approve(conn, project_id: str, subject_type: SubjectType, subject_id: str, revision: int, what: str, *,
             actor: str, actor_kind: str, note: str, now: str) -> None:  # fmt: skip
    decision_id = insert_decision(
        conn, project_id=project_id, subject_type=subject_type.value, subject_id=subject_id,
        subject_revision=revision, decision=Decision.APPROVED, actor=actor, note=note,
        summary=f"{what} (rev {revision}) aprovado por {actor} — {note}.", now=now,
    )  # fmt: skip
    conn.execute(
        "INSERT OR REPLACE INTO decision_actor_kinds (decision_id, actor_kind) VALUES (?, ?)",
        (decision_id, actor_kind),
    )


def _propose(conn, project_id: str, prompt_id: str, base_revision: int, fields: dict, script_revision: int,
             actor: str, now: str) -> str:  # fmt: skip
    """Proposta pendente para os campos que alguém editou: aceitar ou descartar fica com a pessoa."""
    doc = {
        "format": PROPOSAL_FORMAT, "project_id": project_id, "agent": AUTHORED_AGENT,
        "notes": f"Gerada pelo estúdio a partir do roteiro autoral aprovado (revisão {script_revision}).",
        "proposals": [{"prompt_id": prompt_id, "base_revision": base_revision, "fields": fields,
                       "rationale": "O roteiro autoral aprovado mudou estes campos, que tinham sido editados na direção: "
                                    "compare e decida (nada foi sobrescrito)."}],
    }  # fmt: skip
    raw = json.dumps(doc, ensure_ascii=False, sort_keys=True)
    import hashlib  # noqa: PLC0415

    import_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO prompt_proposal_imports (id, project_id, file_name, sha256, agent, notes, content_json, actor, "
        "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (import_id, project_id, f"roteiro-autoral-rev{script_revision}",
         hashlib.sha256((raw + import_id).encode("utf-8")).hexdigest(), AUTHORED_AGENT, doc["notes"], raw, actor, now),
    )  # fmt: skip
    proposal_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO prompt_proposals (id, import_id, project_id, prompt_id, base_revision, fields_json, rationale, "
        "status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
        (proposal_id, import_id, project_id, prompt_id, base_revision, dumps(fields),
         doc["proposals"][0]["rationale"], now),
    )  # fmt: skip
    refresh_superseded(conn, prompt_id, now)
    return proposal_id


def materialize(
    conn: sqlite3.Connection,
    project_id: str,
    rev: AuthoredScriptRevision,
    previous: AuthoredScriptRevision | None,
    *,
    actor: str,
    actor_kind: str,
    now: str,
) -> dict:
    note = f"pela aprovação do roteiro autoral rev. {rev.revision}"
    report: dict[str, list] = {k: [] for k in ("criadas", "conteudo", "posicao", "removidas", "falas_novas",
                                               "falas_conteudo", "falas_posicao", "falas_removidas", "vinculos",
                                               "roteiros_novos", "roteiros_revisados", "propostas",
                                               "fichas_pendentes")}  # fmt: skip
    total = sum(s.planned_duration_us for s in rev.scenes)
    source = planned_source(conn, project_id)
    if source is None:
        source_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO planned_sources (id, project_id, script_revision, duration_us, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (source_id, project_id, rev.revision, total, now, now),
        )
    else:
        source_id = source["id"]
        conn.execute(
            "UPDATE planned_sources SET script_revision = ?, duration_us = ?, updated_at = ? WHERE id = ?",
            (rev.revision, total, now, source_id),
        )
    names, variant_names = _names(conn, project_id)
    prev_scenes = {s.key: s for s in previous.scenes} if previous else {}
    prev_lines = {line.key: (s.key, line) for s in previous.scenes for line in s.lines} if previous else {}
    blocks = {
        r["scene_key"]: r
        for r in conn.execute(
            "SELECT * FROM storyboard_blocks WHERE project_id = ? AND deleted = 0 AND scene_key IS NOT NULL",
            (project_id,),
        )
    }
    segments = {
        r["line_key"]: r
        for r in conn.execute(
            "SELECT * FROM transcript_segments WHERE project_id = ? AND deleted = 0 AND line_key IS NOT NULL",
            (project_id,),
        )
    }
    approve_blocks: list[tuple[str, int, str]] = []
    approve_segments: list[tuple[str, int, str]] = []
    block_of: dict[str, str] = {}
    starts: dict[str, int] = {}

    # ---- cenas
    offset = 0
    for scene in rev.scenes:
        start, end = offset, offset + scene.planned_duration_us
        offset = end
        starts[scene.key] = start
        row = blocks.get(scene.key)
        label = f"Cena {scene.key}"
        if row is None:
            block_id = str(uuid.uuid4())
            state = _block_state(scene, start, end)
            conn.execute(
                "INSERT INTO storyboard_blocks (id, project_id, source_media_id, planned_source_id, scene_key, "
                "original_label, title, source_start_us, source_end_us, observed_visual, narrative_inference, "
                "uncertainty_notes, boundary_kind, frame_asset_ids_json, base_state, revision, deleted, created_at, "
                "updated_at) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, '', ?, '', 'planned', '[]', 'draft', 1, 0, ?, ?)",
                (block_id, project_id, source_id, scene.key, scene.key, scene.title, start, end, scene_summary(scene),
                 now, now),
            )  # fmt: skip
            origin = f"; derivada de {', '.join(scene.derived_from)}" if scene.derived_from else ""
            conn.execute(
                "INSERT INTO storyboard_block_revisions (block_id, revision, change_kind, changed_fields_json, "
                "snapshot_json, actor, note, created_at) VALUES (?, 1, 'authored', ?, ?, ?, ?, ?)",
                (block_id, dumps(sorted(state)), dumps(state), actor, f"criada {note}{origin}", now),
            )
            approve_blocks.append((block_id, 1, label))
            report["criadas"].append({"key": scene.key, "derived_from": scene.derived_from})
        else:
            block_id = row["id"]
            prev = prev_scenes.get(scene.key)
            same_content = prev is not None and prev.content() == scene.content()
            same_time = row["source_start_us"] == start and row["source_end_us"] == end
            if same_content and same_time:
                pass
            elif same_content:
                revision = _write_retimed_block(
                    conn, row, start, end, actor=actor, now=now,
                    note=f"só a posição mudou: começa em {_s(start)} s (antes {_s(row['source_start_us'])} s), {note}",
                )  # fmt: skip
                approve_blocks.append((block_id, revision, label))
                report["posicao"].append(scene.key)
            else:
                state = _block_state(scene, start, end)
                old = _row_state(row)
                changed = sorted(k for k in state if state[k] != old[k]) or ["conteúdo da cena"]
                revision = _write_block(conn, row, state, change_kind="authored", changed=changed, actor=actor,
                                        note=f"conteúdo mudou {note}", now=now)  # fmt: skip
                approve_blocks.append((block_id, revision, label))
                report["conteudo"].append(scene.key)
        block_of[scene.key] = block_id
    keys = {s.key for s in rev.scenes}
    for key, row in blocks.items():
        if key not in keys:
            _write_block(conn, row, {**_row_state(row), "deleted": True}, change_kind="authored_removed",
                         changed=["deleted"], actor=actor, note=f"cena retirada {note}", now=now)  # fmt: skip
            report["removidas"].append(key)

    # ---- falas
    line_keys = set()
    for scene in rev.scenes:
        for line in scene.lines:
            line_keys.add(line.key)
            a, b = starts[scene.key] + line.start_us, starts[scene.key] + line.end_us
            speaker = names.get(line.speaker_entity_id, "?") if line.speaker_entity_id else line.speaker_label
            row = segments.get(line.key)
            label = f"Fala {line.key}"
            if row is None:
                seg_id = str(uuid.uuid4())
                state = {
                    "start_us": a,
                    "end_us": b,
                    "text": line.text,
                    "speaker_label": speaker,
                    "deleted": False,
                }
                conn.execute(
                    "INSERT INTO transcript_segments (id, project_id, source_media_id, planned_source_id, line_key, "
                    "source_index, start_us, end_us, text, speaker_label, source_method, base_state, revision, deleted, "
                    "created_at, updated_at) VALUES (?, ?, NULL, ?, ?, NULL, ?, ?, ?, ?, ?, 'draft', 1, 0, ?, ?)",
                    (seg_id, project_id, source_id, line.key, a, b, line.text, speaker, SCRIPT_SOURCE_METHOD, now, now),
                )  # fmt: skip
                conn.execute(
                    "INSERT INTO transcript_segment_revisions (segment_id, revision, change_kind, changed_fields_json, "
                    "snapshot_json, actor, note, created_at) VALUES (?, 1, 'authored', ?, ?, ?, ?, ?)",
                    (
                        seg_id,
                        dumps(sorted(state)),
                        dumps(state),
                        actor,
                        f"criada {note} (cena {scene.key})",
                        now,
                    ),
                )
                approve_segments.append((seg_id, 1, label))
                report["falas_novas"].append(line.key)
                continue
            same_words = row["text"] == line.text and row["speaker_label"] == speaker
            if same_words and row["start_us"] == a and row["end_us"] == b:
                continue
            before = prev_lines.get(line.key)
            moved_only = (
                same_words and before is not None and before[0] == scene.key
                and before[1].start_us == line.start_us and before[1].end_us == line.end_us
                and row["end_us"] - row["start_us"] == b - a
                and a - row["start_us"] == starts[scene.key] - (row["start_us"] - before[1].start_us)
            )  # fmt: skip
            state = {
                "start_us": a,
                "end_us": b,
                "text": line.text,
                "speaker_label": speaker,
                "deleted": False,
            }
            old = {"start_us": row["start_us"], "end_us": row["end_us"], "text": row["text"],
                   "speaker_label": row["speaker_label"], "deleted": False}  # fmt: skip
            changed = [k for k in state if state[k] != old[k]]
            revision = _write_segment(
                conn, row, state, change_kind=RETIMED if moved_only else "authored", changed=changed, actor=actor,
                note=(f"só a posição mudou (cena {scene.key}), {note}" if moved_only else f"mudou {note}"), now=now,
            )  # fmt: skip
            approve_segments.append((row["id"], revision, label))
            report["falas_posicao" if moved_only else "falas_conteudo"].append(line.key)
    for key, row in segments.items():
        if key not in line_keys:
            state = {"start_us": row["start_us"], "end_us": row["end_us"], "text": row["text"],
                     "speaker_label": row["speaker_label"], "deleted": True}  # fmt: skip
            _write_segment(conn, row, state, change_kind="authored_removed", changed=["deleted"], actor=actor,
                           note=f"fala retirada {note}", now=now)  # fmt: skip
            report["falas_removidas"].append(key)

    # ---- itens de cada cena (personagens, cenário, objetos), com a aparência
    for scene in rev.scenes:
        block_id = block_of[scene.key]
        wanted = {
            r.entity_id: r.variant_id
            for r in [*scene.cast, *scene.props, *([scene.setting] if scene.setting else [])]
        }
        have = {r["entity_id"]: r["variant_id"] for r in
                conn.execute("SELECT entity_id, variant_id FROM block_library_links WHERE block_id = ?", (block_id,))}  # fmt: skip
        if wanted == have:
            continue
        for entity_id in have.keys() - wanted.keys():
            conn.execute(
                "DELETE FROM block_library_links WHERE block_id = ? AND entity_id = ?", (block_id, entity_id)
            )
        for entity_id, variant_id in wanted.items():
            if entity_id not in have:
                conn.execute(
                    "INSERT INTO block_library_links (project_id, block_id, entity_id, variant_id, created_at, "
                    "updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (project_id, block_id, entity_id, variant_id, now, now),
                )
            elif have[entity_id] != variant_id:
                conn.execute(
                    "UPDATE block_library_links SET variant_id = ?, updated_at = ? WHERE block_id = ? AND entity_id = ?",
                    (variant_id, now, block_id, entity_id),
                )
        report["vinculos"].append(scene.key)

    # ---- D-P2: aprovação das cenas e falas escritas ou deslocadas, pela decisão do roteiro
    for block_id, revision, label in approve_blocks:
        _approve(conn, project_id, SubjectType.STORYBOARD_BLOCK, block_id, revision, label,
                 actor=actor, actor_kind=actor_kind, note=note, now=now)  # fmt: skip
    for seg_id, revision, label in approve_segments:
        _approve(conn, project_id, SubjectType.TRANSCRIPT_SEGMENT, seg_id, revision, label,
                 actor=actor, actor_kind=actor_kind, note=note, now=now)  # fmt: skip
    structure = approve_blocks or report["removidas"]
    speech = approve_segments or report["falas_removidas"]
    if structure:
        _bump_storyboard(conn, project_id, now)
    if speech:
        _bump_transcript(conn, project_id, now)
    project = conn.execute("SELECT storyboard_revision, transcript_revision FROM projects WHERE id = ?",
                           (project_id,)).fetchone()  # fmt: skip
    if structure:
        _approve(conn, project_id, SubjectType.STORYBOARD, project_id, project["storyboard_revision"], "Storyboard",
                 actor=actor, actor_kind=actor_kind, note=note, now=now)  # fmt: skip
    if (
        speech
        and conn.execute(
            "SELECT 1 FROM transcript_segments WHERE project_id = ? AND deleted = 0", (project_id,)
        ).fetchone()
    ):
        _approve(conn, project_id, SubjectType.TRANSCRIPT, project_id, project["transcript_revision"], "Transcrição",
                 actor=actor, actor_kind=actor_kind, note=note, now=now)  # fmt: skip

    # ---- roteiros de produção
    # Campos do modelo (identidade, estilo, composição, continuidade) só são refeitos nas cenas que mudaram de
    # conteúdo ou de itens: a continuidade cita as aparências das OUTRAS cenas, e mudar a c02 não deve revisar a c01
    # (plano, ponto 4). O conteúdo do roteiro (Ação, Falas, Câmera, duração) é sempre conferido.
    # M1: nas outras cenas, uma ficha ou aparência com revisão nova só entra nas dependências com o texto: Identidade e
    # Estilo do modelo seguem a ficha (a regra do refresh); campo editado pela direção fica, e o item fica na revisão
    # gravada até o refresh explícito (prompts.hold_unreconciled).
    touched = {c["key"] for c in report["criadas"]} | set(report["conteudo"]) | set(report["vinculos"])
    ctx = prompts._context(conn, project_id)
    for scene in rev.scenes:
        block = ctx.block_by_id[block_of[scene.key]]
        wanted = authored_fields(scene, names, variant_names)
        template = draft_fields(prompts._template_input(ctx, block))
        negatives = NEGATIVES_WITH_SPEECH if wanted["dialogue"] else NEGATIVES_SILENT
        prompt = conn.execute("SELECT * FROM prompts WHERE block_id = ?", (block.id,)).fetchone()
        if prompt is None:
            fields = template.model_copy(update={**wanted, "negatives": negatives})
            prompts.create_prompt_in(
                conn, ctx, block, fields, actor=actor, now=now,
                provenance={"method": "authored_script", "script_revision": rev.revision, "human_fields": []},
            )  # fmt: skip
            report["roteiros_novos"].append(scene.key)
            continue
        fields, _, deps = prompts._snapshot(prompts._current_revision_row(conn, prompt))
        current_deps = carry_selection(
            deps, prompts._dependencies(ctx, block, prompts._current_cast(ctx, block.id))
        )
        new_deps = prompts.hold_unreconciled(conn, prompt["id"], deps, current_deps)
        desired = {**wanted, "negatives": negatives}
        if (
            scene.key not in touched
            and not wanted["dialogue"]
            and not fields.dialogue.strip()
            and fields.negatives == DEFAULT_NEGATIVES
        ):
            # R6 sem reescrita: cena sem fala materializada antes, intacta nesta revisão, fica com o texto que tem; o
            # novo vem com uma decisão sobre ela (conteúdo, itens ou falas novos) ou com a edição do “Evitar”.
            del desired["negatives"]
        synced: list[str] = []
        if scene.key in touched:
            desired.update({name: getattr(template, name) for name in TEMPLATE_FIELDS if name != "negatives"})
        elif prompts.cast_revised(deps, current_deps):
            synced = prompts.sync_from_fichas(conn, prompt["id"], fields, template)
            desired.update({name: getattr(template, name) for name in synced})
        if new_deps != current_deps:
            report["fichas_pendentes"].append(scene.key)
        direct: dict = {}
        pending: dict = {}
        for name, value in desired.items():
            if getattr(fields, name) == value:
                continue
            if prompts.template_owned(conn, prompt["id"], name):
                direct[name] = value
            elif name in SCRIPT_FIELDS:
                pending[name] = value
        content_deps = new_deps.model_dump(exclude=POSITIONAL) != deps.model_dump(exclude=POSITIONAL)
        revision = prompt["revision"]
        if direct or content_deps:
            new_fields = PromptFields(**{**fields.model_dump(), **direct})
            revision = prompts._write_revision(
                conn, prompt, new_fields, new_deps, change_kind="authored_script", changed=sorted(direct),
                provenance={"method": "authored_script", "script_revision": rev.revision, "fields": sorted(direct),
                            **({"from_fichas": synced} if synced else {})},
                base_state=ReviewState.NEEDS_REVIEW, actor=actor, note=note, now=now,
            )  # fmt: skip
            record_history(
                conn, project_id, "prompt_refreshed",
                f"Roteiro de produção da cena {scene.key} atualizado pelo roteiro autoral rev. {rev.revision}"
                + (f" ({', '.join(sorted(direct))})" if direct else " (versões do elenco e da cena)") + ".",
                actor, subject_type=SubjectType.PROMPT.value, subject_id=prompt["id"], subject_revision=revision,
                details={"direct": sorted(direct), "deps": content_deps}, now=now,
            )  # fmt: skip
            report["roteiros_revisados"].append(scene.key)
        if pending:
            proposal_id = _propose(
                conn, project_id, prompt["id"], revision, pending, rev.revision, actor, now
            )
            report["propostas"].append(
                {"key": scene.key, "proposal_id": proposal_id, "fields": sorted(pending)}
            )

    record_history(
        conn, project_id, "authored_script_materialized",
        f"Roteiro autoral rev. {rev.revision} materializado: {len(rev.scenes)} cenas ({total / 1e6:.1f} s); "
        f"{len(report['criadas'])} criada(s), {len(report['conteudo'])} com conteúdo novo, "
        f"{len(report['posicao'])} só com posição nova, {len(report['removidas'])} retirada(s).",
        actor, subject_type="authored_script", subject_id=project_id, subject_revision=rev.revision,
        details=report, now=now,
    )  # fmt: skip
    return report
