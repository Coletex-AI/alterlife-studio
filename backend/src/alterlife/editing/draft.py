"""Rascunho automático do PLANO de edição a partir do projeto (não grava nada; o revisor ajusta e salva).

- Falas: as da linha do tempo da montagem (``speech_items``), no tempo do MP4 final escolhido.
- Cortes com clarão: só nas trocas de cenário, pela variação de cenário (item + aparência) de cada cena do roteiro
  autoral aprovado que a montagem usa; nunca na emenda de uma continuação (F2-34).
- Etiquetas de nome: na primeira aparição de cada personagem, pelo elenco das cenas (duas no mesmo instante: uma de
  cada lado).
- Gancho: a “Promessa na tela” do roteiro autoral (logline ou sinopse), se houver, em duas linhas e sem emoji.
- Batidas: zoom curto no começo de cada fala; na cena marcada como revelação (título ou “o que acontece” começando
  com “Revelação”), o pacote da skill: silêncio da música 0,5 s antes, subida até 0,1 s antes, clarão e zoom 0,16.
- Trilha: a trilha original da série do projeto, se existir; sem trilha, sem música.
"""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from typing import Any

from ..authored.script import approved_revisions
from ..domain.assembly import AssemblyOutputView, TimelineView
from ..domain.authored import PlannedScene
from ..domain.editing import MAX_ZOOM, EditDraft, EditPlan

SPEECH_ZOOM_S = 0.8
SPEECH_ZOOM_FORCE = 0.10
NAME_SPACING_S = 2.8
REVEAL_ZOOM_S = 2.4
# “**Promessa na tela (0–2 s):** “…”” (texto corrido) ou “| **Promessa na tela (TikTok)** | “…” |” (tabela)
_PROMISE = re.compile(r"promessa na tela[^:|\n]*[:|]\**\s*(?P<text>[^\n|]+)", re.IGNORECASE)
_QUOTES = "“”\"'«»*"


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).casefold()


def is_reveal(scene: PlannedScene) -> bool:
    """Cena marcada como revelação: o título ou “o que acontece” começa com “Revelação” (como nos roteiros da série:
    ``**Revelação.** Plano: …``)."""
    return any(re.match(r"^\W*revelacao\b", _plain(text)) for text in (scene.title, scene.what))


def _no_emoji(text: str) -> str:
    out = []
    for c in text:
        cat = unicodedata.category(c)
        if ord(c) > 0xFFFF or cat in ("So", "Cs", "Co") or 0xFE00 <= ord(c) <= 0xFE0F or c == "\u200d":
            continue
        out.append(c)
    return " ".join("".join(out).split())


def two_lines(text: str) -> str:
    """Mais de 4 palavras: quebra em duas linhas (``\\N``) no ponto que deixa as duas mais parecidas."""
    words = text.split()
    if len(words) <= 4:
        return text
    best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
    return " ".join(words[:best]) + "\\N" + " ".join(words[best:])


def screen_promise(texts: list[str]) -> str | None:
    for text in texts:
        found = _PROMISE.search(text or "")
        if found:
            value = _no_emoji(found["text"].strip().strip(_QUOTES).strip()).strip(_QUOTES).strip()
            if value:
                return two_lines(value)
    return None


def _scenes(conn: sqlite3.Connection, project_id: str, timeline: TimelineView) -> dict[str, PlannedScene]:
    """Cena do roteiro autoral de cada bloco (block_id → cena), da revisão aprovada que a montagem usa."""
    if timeline.origin_kind != "autoral" or timeline.script_revision is None:
        return {}
    script = next(
        (r for r in approved_revisions(conn, project_id) if r.revision == timeline.script_revision), None
    )
    if script is None:
        return {}
    by_key = {s.key: s for s in script.scenes}
    rows = conn.execute(
        "SELECT id, scene_key FROM storyboard_blocks WHERE project_id = ? AND scene_key IS NOT NULL",
        (project_id,),
    ).fetchall()
    return {r["id"]: by_key[r["scene_key"]] for r in rows if r["scene_key"] in by_key}


def _story_texts(conn: sqlite3.Connection, project_id: str, timeline: TimelineView) -> list[str]:
    if timeline.origin_kind != "autoral" or timeline.script_revision is None:
        return []
    script = next(
        (r for r in approved_revisions(conn, project_id) if r.revision == timeline.script_revision), None
    )
    if script is None:
        return []
    return [script.story.logline, script.story.synopsis] + [s.what for s in script.scenes]


def _names(conn: sqlite3.Connection, ids: set[str]) -> dict[str, str]:
    if not ids:
        return {}
    marks = ",".join("?" for _ in ids)
    rows = conn.execute(f"SELECT id, name FROM library_entities WHERE id IN ({marks})", sorted(ids))  # noqa: S608
    return {r["id"]: r["name"] for r in rows}


def _sec(us: int) -> float:
    return round(us / 1_000_000, 2)


def build_draft(
    conn: sqlite3.Connection,
    project_id: str,
    timeline: TimelineView,
    source: AssemblyOutputView,
    series_track_id: str | None,
) -> EditDraft:
    notes: list[str] = []
    offset_us = int((source.segment or {}).get("start_us") or 0) if source.kind == "segment_final_mp4" else 0
    duration_us = (source.measured or {}).get("video_us") or timeline.duration_us
    dur = round(duration_us / 1_000_000, 2)
    end_us = offset_us + duration_us

    def at(us: int) -> float:
        return _sec(us - offset_us)

    # falas da linha do tempo, no tempo do MP4 escolhido
    speech = [s for s in timeline.speech_items if s.start_us < end_us and s.end_us > offset_us]
    falas = [
        {"inicio": max(0.0, at(s.start_us)), "fim": min(dur, at(s.end_us)), "texto": s.text}
        for s in speech
        if min(dur, at(s.end_us)) > max(0.0, at(s.start_us))
    ]
    notes.append(f"{len(falas)} fala(s) da linha do tempo da montagem.")
    if not source.current:
        notes.append(
            "O MP4 escolhido não é o da montagem de agora: as falas são as de agora e podem não bater com o vídeo."
        )

    clips = sorted(
        (c for c in timeline.clips if c.timeline_start_us < end_us and c.timeline_end_us > offset_us),
        key=lambda c: c.timeline_start_us,
    )
    scenes = _scenes(conn, project_id, timeline)
    cortes: list[dict[str, Any]] = []
    nomes: list[dict[str, Any]] = []
    destaques: list[str] = []
    reveal_t: float | None = None
    if not scenes:
        notes.append(
            "Sem roteiro autoral aprovado ligado à montagem: sem clarões, etiquetas nem revelação automáticos."
        )
    else:
        previous: tuple[str, str | None] | None = None
        seen: set[str] = set()
        cast_ids = {r.entity_id for s in scenes.values() for r in s.cast}
        names = _names(conn, cast_ids)
        for clip in clips:
            scene = scenes.get(clip.block_id)
            if scene is None:
                continue
            t = max(0.0, at(clip.timeline_start_us))
            setting = (scene.setting.entity_id, scene.setting.variant_id) if scene.setting else None
            # F2-34: a cena que continua da anterior (último quadro) nunca recebe clarão na emenda.
            continued = clip.continues_from is not None
            if previous is not None and setting is not None and setting != previous and 0 < t < dur and not continued:
                cortes.append({"t": t, "tipo": "flash"})
            if setting is not None:
                previous = setting
            fresh = [r.entity_id for r in scene.cast if r.entity_id not in seen and r.entity_id in names]
            for k, entity_id in enumerate(fresh):
                seen.add(entity_id)
                tag: dict[str, Any] = {
                    "t": round(t + (k // 2) * NAME_SPACING_S, 2),
                    "nome": names[entity_id].upper(),
                }
                if k % 2 == 1:
                    tag["lado"] = "direita"
                if tag["t"] < dur:
                    nomes.append(tag)
            if reveal_t is None and is_reveal(scene):
                reveal_t = t
        for entity_id in sorted(seen, key=lambda e: names[e]):
            word = max(names[entity_id].split(), key=len)
            if word not in destaques:
                destaques.append(word)
        notes.append(
            f"{len(cortes)} clarão(ões) nas trocas de cenário; {len(nomes)} etiqueta(s) de nome (o papel fica para o "
            "revisor)."
        )
        when = f"{reveal_t:.2f}".replace(".", ",") if reveal_t is not None else None
        notes.append(
            f"Revelação na cena que começa em {when} s: confira o instante exato na folha e ajuste."
            if when is not None
            else "Nenhuma cena marcada como revelação no roteiro: o pacote da revelação fica para o revisor."
        )

    promise = screen_promise(_story_texts(conn, project_id, timeline))
    notes.append(
        "Gancho = a “Promessa na tela” do roteiro autoral."
        if promise
        else "Sem “Promessa na tela” no roteiro: escreva o gancho (≤ 8 palavras, sem contar o final)."
    )

    batidas: list[dict[str, Any]] = []
    silencios: list[list[float]] = []
    riser: list[float] = []
    busy: tuple[float, float] | None = None
    if reveal_t is not None:
        busy = (reveal_t - 0.3, reveal_t + REVEAL_ZOOM_S)
        if not any(abs(c["t"] - reveal_t) <= 0.1 for c in cortes):
            batidas.append({"t": reveal_t, "tipo": "flash", "dur": 0.1})
        batidas.append({"t": reveal_t, "tipo": "zoom", "dur": REVEAL_ZOOM_S, "forca": MAX_ZOOM, "sfx": "brilho",
                        "sfx_db": -6})  # fmt: skip
        if reveal_t >= 0.5:
            silencios.append([round(reveal_t - 0.5, 2), 0.5])
        riser.append(round(max(0.0, reveal_t - 0.1), 2))
    starts = [f["inicio"] for f in falas]
    for i, start in enumerate(starts):
        nxt = starts[i + 1] if i + 1 < len(starts) else dur
        length = round(min(SPEECH_ZOOM_S, nxt - start - 0.05), 2)
        if length < 0.3 or (busy and start < busy[1] and start + length > busy[0]):
            continue
        batidas.append({"t": start, "tipo": "zoom", "dur": length, "forca": SPEECH_ZOOM_FORCE})
    batidas.sort(key=lambda b: (b["t"], b["tipo"] != "flash"))
    notes.append(
        "Batidas: zoom curto no começo de cada fala; o revisor troca por zoom lento, tremor e efeitos."
    )
    notes.append(
        "Trilha: a trilha original da série do projeto."
        if series_track_id
        else "Sem trilha original da série no projeto: sem música (envie a trilha e escolha-a no plano)."
    )
    notes.append("Chamada final: escreva a do próximo episódio (últimos ~1,5–2 s).")

    plan = EditPlan.model_validate({
        "fonte_id": source.id, "tempo": "edicao", "corte_inicio_s": 0, "duracao_s": dur, "falas": falas,
        "destaques": destaques, "gancho": {"texto": promise, "fim": 2.0} if promise else None, "cta_final": None,
        "nomes": nomes, "cortes": cortes, "batidas": batidas,
        "musica": {"trilha_id": series_track_id, "ganho_db": -4, "silencios": silencios, "riser_ate": riser},
    })  # fmt: skip
    return EditDraft(plan=plan, notes=notes)
