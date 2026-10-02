"""Relatório comparativo por vídeo (projeto): junta as análises gravadas e o estado atual da revisão.

Calculado na hora, a partir do que está no banco; nada é gravado nem alterado. Para cada análise:

- **método** (ferramenta, modelo, perfil, idioma) e **tempo** de cada passo, com a memória de pico da transcrição;
- **cobertura** visual (blocos do projeto com frame bom) e da fala (quanto do vídeo as falas cobrem);
- **concordância** com o conteúdo atual do projeto, aprovado ou não: distância, não erro;
- **precisão conferida**: a mesma medida restrita ao que está **aprovado por humano** na revisão atual. Sem nada
  aprovado, o relatório diz que a precisão não foi verificada; uma referência parcial nunca é chamada de humana;
- **falhas** e limitações; e, quando a análise criou o conteúdo do projeto, os **ajustes humanos** feitos depois.

As anotações de sons têm avaliação à parte (não são falas).
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from typing import Any

from ..domain.errors import NotFound
from ..domain.sounds import SOUND_KIND_LABELS
from ..domain.timecode import format_seconds_ptbr
from ..projects.service import get_workspace
from ..storage.database import Database, utc_now
from ..storage.media import MediaStore
from . import compare
from .sounds import annotations_in

SCHEMA = "alterlife.relatorio-comparativo/1"

STEP_LABELS = {
    "prepare": "Preparar a mídia",
    "audio": "Medir o áudio",
    "transcribe": "Transcrever (TVideo)",
    "scan": "Ler as imagens",
    "blocks": "Sugerir blocos",
    "frames": "Escolher e extrair os frames",
    "points": "Pontos de atenção",
    "save": "Gravar",
    "compare": "Comparar",
}
PROFILE_LABELS = {
    "basic": "básico (Whisper base pelo TVideo)",
    "precise": "preciso",
    "none": "sem transcrição",
    "keep": "manteve as falas do projeto",
}
CHANGE_LABELS = {
    "edited": "edições",
    "boundary_moved": "limites movidos",
    "split": "divisões",
    "merged": "uniões",
    "merged_into": "blocos absorvidos por união",
    "deleted": "exclusões",
    "created": "falas acrescentadas à mão",
}

INTEGRATION_LIMITATIONS = [
    "Perfil preciso indisponível: o TVideo instalado não recebe a escolha do modelo (limitação da integração "
    "atual, registrada por decisão do usuário em 01/10/2026).",
    "Tempos por palavra indisponíveis: o TVideo instalado não aceita word_timestamps (limitação da integração "
    "atual).",
    "Dispositivo efetivamente usado (CPU ou GPU) não é informado pelo TVideo: o relatório não o mede (limitação "
    "da integração atual).",
]
DEFERRED = [
    "Tradução sob pedido: adiada formalmente (decisão de 01/10/2026).",
    "OCR (texto na imagem): adiado formalmente (decisão de 01/10/2026).",
]
NOTES = [
    "Concordância compara com o conteúdo atual do projeto, aprovado ou não: diferença ali não é erro.",
    "Precisão conferida usa só o que está aprovado por humano na revisão atual; o que não foi revisado não é "
    "exigido nem contado como referência.",
    "Mais frames ou mais blocos não é sinal de qualidade maior.",
    "Uma amostra pequena não demonstra melhora: compare vídeos de tipos diferentes antes de concluir.",
]


def _s(us: int | None) -> str:
    return "—" if us is None else f"{format_seconds_ptbr(us)} s"


def _speech_coverage(segments: list[dict[str, Any]], duration_us: int | None) -> dict[str, Any]:
    spans = sorted((s["start_us"], s["end_us"]) for s in segments)
    covered = 0
    cursor = 0
    for a, b in spans:
        a = max(a, cursor)
        if b > a:
            covered += b - a
            cursor = b
    return {
        "segments": len(segments),
        "covered_us": covered,
        "duration_us": duration_us,
        "ratio": round(covered / duration_us, 4) if duration_us else None,
    }


def _visual_coverage(frames: list[dict[str, Any]], blocks: list[dict[str, Any]]) -> dict[str, Any]:
    def good(f: dict[str, Any]) -> bool:
        m = f["measures"]
        return not (m.get("dark") or m.get("blurry") or m.get("in_transition"))

    without = [
        position
        for position, b in enumerate(blocks, start=1)
        if not any(good(f) for f in frames if b["start_us"] <= f["time_us"] < b["end_us"])
    ]
    groups = {f["group"] for f in frames}
    return {
        "project_blocks": len(blocks),
        "blocks_with_good_frame": len(blocks) - len(without),
        "blocks_without_good_frame": without,
        "frames": len(frames),
        "groups": len(groups),
        "similar_extra": len(frames) - len(groups),
        "dark": sum(1 for f in frames if f["measures"].get("dark")),
        "blurry": sum(1 for f in frames if f["measures"].get("blurry")),
        "in_transition": sum(1 for f in frames if f["measures"].get("in_transition")),
    }


def _job_failures(conn: sqlite3.Connection, job_id: str | None) -> dict[str, Any] | None:
    if not job_id:
        return None
    job = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if job is None:
        return None
    steps = [
        {
            "step": r["step"],
            "label": r["label"],
            "status": r["status"],
            "message": r["message"],
            "attempt": r["attempt"],
        }
        for r in conn.execute(
            "SELECT * FROM job_steps WHERE job_id = ? AND status NOT IN ('done', 'running') ORDER BY position",
            (job_id,),
        )
    ]
    return {
        "attempts": job["attempt"],
        "status": job["status"],
        "steps_not_done": steps,
        "started_at": job["started_at"],
        "finished_at": job["finished_at"],
    }


def _human_adjustments(
    conn: sqlite3.Connection, project_id: str, run: sqlite3.Row, plan: dict[str, Any], ws_blocks: list[Any]
) -> dict[str, Any]:
    """Esforço de correção depois de uma análise que criou o conteúdo do projeto (modo inicial)."""
    since = run["created_at"]
    seg_changes = Counter(
        {
            r["change_kind"]: r["n"]
            for r in conn.execute(
                "SELECT r.change_kind, COUNT(*) AS n FROM transcript_segment_revisions r "
                "JOIN transcript_segments s ON s.id = r.segment_id WHERE s.project_id = ? AND r.created_at > ? "
                "AND r.change_kind <> 'imported' GROUP BY r.change_kind",
                (project_id, since),
            )
        }
    )
    block_changes = Counter(
        {
            r["change_kind"]: r["n"]
            for r in conn.execute(
                "SELECT r.change_kind, COUNT(*) AS n FROM storyboard_block_revisions r "
                "JOIN storyboard_blocks b ON b.id = r.block_id WHERE b.project_id = ? AND r.created_at > ? "
                "AND r.revision > 1 GROUP BY r.change_kind",
                (project_id, since),
            )
        }
    )
    decisions = Counter(
        (r["subject_type"], r["decision"])
        for r in conn.execute(
            "SELECT subject_type, decision FROM approvals WHERE project_id = ? AND created_at > ? "
            "AND subject_type IN ('storyboard_block', 'transcript_segment')",
            (project_id, since),
        )
    )
    # Palavras corrigidas: texto da análise × texto atual das falas que ela criou.
    words_changed = edited_segments = deleted_segments = analysis_words = 0
    for r in conn.execute(
        "SELECT a.text AS original, s.text AS current, s.deleted FROM analysis_segments a "
        "JOIN transcript_segments s ON s.id = a.segment_id WHERE a.run_id = ?",
        (run["id"],),
    ):
        before = compare._words(r["original"])
        analysis_words += len(before)
        if r["deleted"]:
            deleted_segments += 1
            continue
        d = compare.edit_distance(before, compare._words(r["current"]))
        if d:
            edited_segments += 1
            words_changed += d
    # Limites: sugeridos pela análise × bordas internas atuais dos blocos.
    proposed = [b["time_us"] for b in plan.get("boundaries", [])]
    current = sorted({b.source_start_us for b in ws_blocks if b.source_start_us > 0})
    kept = sum(1 for t in current if any(abs(t - p) <= 100_000 for p in proposed))
    return {
        "since": since,
        "segments": {
            "changes": {CHANGE_LABELS.get(k, k): v for k, v in sorted(seg_changes.items())},
            "analysis_words": analysis_words,
            "words_changed": words_changed,
            "words_changed_rate": round(words_changed / max(1, analysis_words), 4),
            "edited_text": edited_segments,
            "deleted": deleted_segments,
            "measure": "distância de edição em palavras entre o texto que a análise gravou e o texto atual de "
            "cada fala criada por ela",
        },
        "blocks": {
            "changes": {CHANGE_LABELS.get(k, k): v for k, v in sorted(block_changes.items())},
            "suggested_boundaries": len(proposed),
            "current_boundaries": len(current),
            "kept_boundaries": kept,
            "measure": "um limite atual conta como mantido se fica a até 0,10 s de um sugerido",
        },
        "decisions": {
            "blocks_approved": decisions[("storyboard_block", "approved")],
            "blocks_rejected": decisions[("storyboard_block", "rejected")],
            "segments_approved": decisions[("transcript_segment", "approved")],
            "segments_rejected": decisions[("transcript_segment", "rejected")],
        },
    }


def _run_report(
    conn: sqlite3.Connection,
    run: sqlite3.Row,
    *,
    ws: Any,
    reference: dict[str, Any],
    sounds: list[Any],
) -> dict[str, Any]:
    run_id = run["id"]
    params = json.loads(run["params_json"])
    speech = json.loads(run["speech_json"])
    media = json.loads(run["media_json"])
    plan = json.loads(run["blocks_json"])
    timings = json.loads(run["timings_json"])
    stored = json.loads(run["comparison_json"]) if run["comparison_json"] else None
    duration = media.get("duration_us") or ws.project.duration_us
    segments = [
        {"start_us": r["start_us"], "end_us": r["end_us"], "text": r["text"]}
        for r in conn.execute("SELECT * FROM analysis_segments WHERE run_id = ? ORDER BY position", (run_id,))
    ]
    frames = [
        {
            "time_us": r["time_us"],
            "measures": json.loads(r["measures_json"]),
            "group": r["group_index"],
        }
        for r in conn.execute("SELECT * FROM analysis_frames WHERE run_id = ?", (run_id,))
    ]
    boundaries = [
        {"time_us": r["time_us"], "method": r["method"]}
        for r in conn.execute(
            "SELECT * FROM analysis_boundaries WHERE run_id = ? ORDER BY position", (run_id,)
        )
    ]
    points = Counter(
        r["kind"] for r in conn.execute("SELECT kind FROM analysis_points WHERE run_id = ?", (run_id,))
    )
    ref_blocks = [
        {"start_us": b.source_start_us, "end_us": b.source_end_us, "state": b.review.state.value}
        for b in ws.blocks
    ]
    ref_segments = [
        {"start_us": s.start_us, "end_us": s.end_us, "text": s.text, "state": s.review.state.value}
        for s in ws.segments
    ]
    method = speech.get("method", {})
    profile = speech.get("profile") or params.get("transcription")
    transcribed = bool(speech.get("available")) and profile != "keep"
    is_initial = run["mode"] == "initial"

    # Concordância: contra tudo o que está no projeto agora, aprovado ou não.
    agreement_boundaries = compare.compare(
        reference_blocks=ref_blocks,
        reference_segments=[],
        proposed_blocks=[],
        proposed_boundaries=boundaries,
        frames=[],
        speech={"available": False},
        points=[],
        source_url=None,
    )["boundaries"]
    agreement_boundaries.pop("reference", None)
    verified_b = agreement_boundaries.pop("verified")
    if transcribed and ref_segments:
        ordered_ref = sorted(ref_segments, key=lambda s: s["start_us"])
        ref_words = [w for s in ordered_ref for w in compare._words(s["text"])]
        new_words = [w for s in segments for w in compare._words(s["text"])]
        edits = compare.edit_distance(ref_words, new_words)
        agreement_speech: dict[str, Any] = {
            "compared": True,
            "reference_words": len(ref_words),
            "analysis_words": len(new_words),
            "word_difference": edits,
            "word_difference_rate": round(edits / max(1, len(ref_words)), 4),
        }
        verified_s = compare.verified_speech([s for s in ref_segments if s["state"] == "approved"], segments)
    else:
        reason = (
            "Esta análise manteve as falas do projeto: não há transcrição nova para medir."
            if profile == "keep"
            else speech.get("reason") or "A análise não transcreveu."
            if not speech.get("available")
            else "O projeto não tem falas para comparar."
        )
        agreement_speech = {"compared": False, "reason": reason}
        verified_s = {"verified": False, "reason": reason}
    if is_initial:
        context = (
            "Esta análise criou o conteúdo do projeto. A concordância mostra quanto do que ela sugeriu continua igual "
            "depois da revisão; a precisão conferida usa só o que você aprovou."
        )
    else:
        context = "Esta análise ficou como proposta: o projeto não mudou. A comparação é contra o conteúdo atual do projeto."

    inspection = list(stored.get("inspection", [])) if stored else []
    if inspection:
        near = [
            s for s in sounds if s.start_us < 18_000_000 and s.end_us > 15_000_000 and s.status != "dismissed"
        ]
        if near:
            text = "; ".join(
                f"{s.kind_label} {format_seconds_ptbr(s.start_us)}–{format_seconds_ptbr(s.end_us)} s "
                f"({s.status_label}, {'marcado à mão' if s.origin == 'human' else 'sugestão da análise'})"
                for s in near
            )
            inspection.append(
                {
                    "id": "riso_anotacoes",
                    "title": "Anotações de som perto de 16 s (agora)",
                    "finding": f"No projeto: {text}. Fica fora das falas.",
                }
            )

    total_ms = sum(v for v in timings.values() if isinstance(v, int | float))
    report: dict[str, Any] = {
        "id": run_id,
        "created_at": run["created_at"],
        "mode": run["mode"],
        "context": context,
        "method": {
            "profile": profile,
            "profile_label": PROFILE_LABELS.get(profile or "", profile),
            "tool": method.get("tool") if transcribed else None,
            "model": method.get("model") if transcribed else None,
            "function": method.get("function") if transcribed else None,
            "language": speech.get("language") if transcribed else None,
            "language_source": speech.get("language_source") if transcribed else None,
            "words_available": bool(speech.get("words_available")),
            "visual": "FFmpeg: mudanças entre quadros, exposição, contraste e nitidez, relativos ao próprio vídeo",
            "params": {
                k: params.get(k)
                for k in ("min_block_s", "target_block_s", "max_block_s", "sample_interval_s")
            },
        },
        "time": {
            "steps_ms": {STEP_LABELS.get(k, k): v for k, v in timings.items()},
            "total_ms": int(total_ms),
            "transcription_s": speech.get("elapsed_s") if transcribed else None,
            "media_duration_us": duration,
        },
        "resources": {
            "peak_memory_bytes": speech.get("peak_memory_bytes") if transcribed else None,
            "device": None,
            "device_note": "Não informado: o TVideo decide e não informa (limitação da integração atual).",
        },
        "coverage": {
            "visual": _visual_coverage(frames, ref_blocks),
            "speech": _speech_coverage(segments, duration) if transcribed else None,
            "attention_points": dict(sorted(points.items())),
            "suggested_blocks": len(plan.get("blocks", [])),
        },
        "agreement": {
            "label": "Concordância com o conteúdo atual do projeto (aprovado ou não): não é taxa de erro.",
            "boundaries": agreement_boundaries,
            "speech": agreement_speech,
        },
        "verified": {
            "label": (
                "Precisão conferida: só o que está aprovado por humano na revisão atual."
                if reference["kind"] != "automatic"
                else "Precisão não verificada: nada está aprovado na revisão atual."
            ),
            "boundaries": verified_b,
            "speech": verified_s,
        },
        "inspection": inspection,
        "failures": {
            "limitations": json.loads(run["limitations_json"]),
            "job": _job_failures(conn, run["job_id"]),
        },
        "human_adjustments": _human_adjustments(conn, ws.project.id, run, plan, ws.blocks)
        if is_initial
        else None,
    }
    return report


def _sounds_section(sounds: list[Any]) -> dict[str, Any]:
    suggested = [s for s in sounds if s.origin == "analysis"]
    return {
        "label": "Anotações de sons: avaliação separada das falas.",
        "total": len(sounds),
        "human": sum(1 for s in sounds if s.origin == "human"),
        "suggestions": len(suggested),
        "suggestions_pending": sum(1 for s in suggested if s.status == "suggested"),
        "suggestions_confirmed": sum(1 for s in suggested if s.status == "confirmed"),
        "suggestions_dismissed": sum(1 for s in suggested if s.status == "dismissed"),
        "by_kind": dict(
            sorted(Counter(SOUND_KIND_LABELS[s.kind] for s in sounds if s.status == "confirmed").items())
        ),
        "note": "Uma sugestão confirmada só diz que havia um som ali; o tipo foi escolhido pela pessoa.",
    }


def project_report(db: Database, store: MediaStore, project_id: str) -> dict[str, Any]:
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        runs = conn.execute(
            "SELECT * FROM analysis_runs WHERE project_id = ? ORDER BY created_at, rowid", (project_id,)
        ).fetchall()
        sounds = annotations_in(conn, project_id, include_deleted=False)
        reference = compare._reference_kind(
            [{"state": b.review.state.value} for b in ws.blocks],
            [{"state": s.review.state.value} for s in ws.segments],
        )
        run_reports = [_run_report(conn, run, ws=ws, reference=reference, sounds=sounds) for run in runs]
        failed_jobs = [
            {
                "id": r["id"],
                "kind": r["kind"],
                "status": r["status"],
                "attempts": r["attempt"],
                "error_code": r["error_code"],
                "error_detail": r["error_detail"],
                "step_label": r["step_label"],
                "created_at": r["created_at"],
            }
            for r in conn.execute(
                "SELECT * FROM jobs WHERE project_id = ? AND (status IN ('failed', 'cancelled', 'interrupted') "
                "OR attempt > 1) ORDER BY created_at",
                (project_id,),
            )
        ]
    if not runs:
        raise NotFound(
            "Este projeto ainda não tem análise: o relatório comparativo usa as análises gravadas.",
            code="no_analysis",
        )
    source_url = next((m.source_url for m in ws.media if m.role == "original" and m.source_url), None)
    original = next((m for m in ws.media if m.role == "original"), None)
    return {
        "schema": SCHEMA,
        "generated_at": utc_now(),
        "project": {
            "id": ws.project.id,
            "name": ws.project.name,
            "duration_us": ws.project.duration_us,
            "source_url": source_url,
            "media_sha256": original.sha256 if original else None,
            "blocks": len(ws.blocks),
            "segments": len(ws.segments),
        },
        "reference": reference,
        "runs": run_reports,
        "jobs_with_problems": failed_jobs,
        "sounds": _sounds_section(sounds),
        "integration_limitations": INTEGRATION_LIMITATIONS,
        "deferred": DEFERRED,
        "notes": NOTES,
    }


# ------------------------------------------------------------------ Markdown


def _pct(rate: float | None) -> str:
    return "—" if rate is None else f"{rate * 100:.1f}".replace(".", ",") + "%"


def _mb(value: int | None) -> str:
    return "não medida" if not value else f"{value / 1_048_576:.0f} MB"


def report_markdown(report: dict[str, Any]) -> str:
    p = report["project"]
    ref = report["reference"]
    lines = [
        f"# Relatório comparativo — {p['name']}",
        "",
        f"Gerado em {report['generated_at']} (UTC). Vídeo de {_s(p['duration_us'])}"
        + (f", SHA-256 `{p['media_sha256']}`" if p["media_sha256"] else "")
        + (f", origem {p['source_url']}" if p["source_url"] else "")
        + ".",
        "",
        f"**Referência atual:** {ref['label']}",
        "",
    ]
    for note in report["notes"]:
        lines.append(f"> {note}")
    lines.append("")
    for index, run in enumerate(report["runs"], start=1):
        m, t, c = run["method"], run["time"], run["coverage"]
        lines += [
            f"## Análise {index} — {run['created_at']} ({'criou o conteúdo' if run['mode'] == 'initial' else 'proposta'})",
            "",
            run["context"],
            "",
            "### Método",
            "",
            f"- Falas: perfil {m['profile_label']}"
            + (
                f"; {m['tool']} · Whisper {m['model'] or 'modelo da configuração do TVideo'}"
                if m["tool"]
                else ""
            )
            + (f"; idioma {m['language']} ({m['language_source']})" if m["language"] else "")
            + ("; com tempos por palavra" if m["words_available"] else "; sem tempos por palavra")
            + ".",
            f"- Imagens: {m['visual']}.",
            "",
            "### Tempo e recursos",
            "",
            f"- Total dos passos: {t['total_ms'] / 1000:.1f} s".replace(".", ",")
            + (
                f"; transcrição: {t['transcription_s']:.1f} s".replace(".", ",")
                if t["transcription_s"]
                else ""
            )
            + ".",
            *(f"  - {k}: {v / 1000:.1f} s".replace(".", ",") for k, v in t["steps_ms"].items()),
            f"- Memória de pico da transcrição: {_mb(run['resources']['peak_memory_bytes'])}. "
            f"Dispositivo: {run['resources']['device_note']}",
            "",
            "### Cobertura",
            "",
        ]
        v = c["visual"]
        lines.append(
            f"- Visual: {v['blocks_with_good_frame']} de {v['project_blocks']} blocos do projeto com frame nítido, "
            f"bem exposto e fora de transição; {v['frames']} frames em {v['groups']} grupos ({v['dark']} escuros, "
            f"{v['blurry']} pouco nítidos, {v['in_transition']} em transição)."
        )
        if c["speech"]:
            sp = c["speech"]
            lines.append(
                f"- Fala: {sp['segments']} falas cobrindo {_s(sp['covered_us'])} de {_s(sp['duration_us'])} "
                f"({_pct(sp['ratio'])})."
            )
        if c["attention_points"]:
            lines.append(
                "- Pontos de atenção: "
                + ", ".join(f"{k}: {n}" for k, n in c["attention_points"].items())
                + "."
            )
        a, vf = run["agreement"], run["verified"]
        ab, asp = a["boundaries"], a["speech"]
        lines += [
            "",
            "### Concordância (não é precisão)",
            "",
            a["label"],
            "",
            f"- Limites: {ab['within_500ms']} de {ab['reference_count']} a até 0,5 s; mediana {_s(ab['median_abs_delta_us'])}.",
        ]
        if asp["compared"]:
            lines.append(
                f"- Falas: {asp['word_difference']} palavras de diferença sobre {asp['reference_words']} "
                f"({_pct(asp['word_difference_rate'])})."
            )
        else:
            lines.append(f"- Falas: não comparadas. {asp['reason']}")
        vb, vs = vf["boundaries"], vf["speech"]
        lines += ["", "### Precisão conferida", "", vf["label"], ""]
        if vb["verified"]:
            lines.append(
                f"- Limites de {vb['approved_blocks']} blocos aprovados: {vb['within_500ms']} de {vb['edges']} bordas a "
                f"até 0,5 s; mediana {_s(vb['median_abs_delta_us'])}."
            )
        else:
            lines.append(f"- Limites: {vb['reason']}")
        if vs["verified"]:
            lines.append(
                f"- Falas aprovadas ({vs['approved_segments']}): {vs['word_difference']} palavras de diferença sobre "
                f"{vs['reference_words']} ({_pct(vs['word_difference_rate'])}); {vs['segments_without_analysis']} "
                f"sem fala da análise; desvio mediano {_s(vs['median_start_delta_us'])} no início e "
                f"{_s(vs['median_end_delta_us'])} no fim."
            )
        else:
            lines.append(f"- Falas: {vs['reason']}")
        if run["inspection"]:
            lines += ["", "### Pontos de inspeção", ""]
            lines += [f"- **{i['title']}**: {i['finding']}" for i in run["inspection"]]
        h = run["human_adjustments"]
        if h:
            hs, hb, hd = h["segments"], h["blocks"], h["decisions"]
            lines += [
                "",
                "### Ajustes humanos depois da análise",
                "",
                f"- Falas: {hs['words_changed']} palavras corrigidas sobre {hs['analysis_words']} "
                f"({_pct(hs['words_changed_rate'])}) em {hs['edited_text']} falas; {hs['deleted']} excluídas"
                + ("; " + ", ".join(f"{k}: {n}" for k, n in hs["changes"].items()) if hs["changes"] else "")
                + ".",
                f"- Blocos: {hb['kept_boundaries']} de {hb['current_boundaries']} limites atuais mantidos da sugestão "
                f"({hb['suggested_boundaries']} sugeridos)"
                + ("; " + ", ".join(f"{k}: {n}" for k, n in hb["changes"].items()) if hb["changes"] else "")
                + ".",
                f"- Decisões: {hd['blocks_approved']} blocos e {hd['segments_approved']} falas aprovados; "
                f"{hd['blocks_rejected']} blocos e {hd['segments_rejected']} falas rejeitados.",
            ]
        f = run["failures"]
        lines += ["", "### Falhas e limitações", ""]
        job = f["job"]
        if job and (job["steps_not_done"] or job["attempts"] > 1):
            lines.append(f"- Tarefa: {job['attempts']} tentativa(s), situação {job['status']}.")
            lines += [
                f"  - {s['label']}: {s['status']}" + (f" — {s['message']}" if s["message"] else "")
                for s in job["steps_not_done"]
            ]
        lines += [f"- {item}" for item in f["limitations"]] or ["- Nenhuma registrada."]
        lines.append("")
    if report["jobs_with_problems"]:
        lines += ["## Tarefas com falha, cancelamento, interrupção ou nova tentativa", ""]
        lines += [
            f"- {j['created_at']} · {j['kind']} · {j['status']} · {j['attempts']} tentativa(s)"
            + (f" · {j['error_code']}: {j['error_detail']}" if j["error_code"] else "")
            for j in report["jobs_with_problems"]
        ]
        lines.append("")
    snd = report["sounds"]
    lines += [
        "## Anotações de sons (avaliação separada)",
        "",
        f"- {snd['total']} anotações: {snd['human']} marcadas à mão; {snd['suggestions']} sugestões da análise "
        f"({snd['suggestions_confirmed']} confirmadas, {snd['suggestions_dismissed']} descartadas, "
        f"{snd['suggestions_pending']} a conferir).",
    ]
    if snd["by_kind"]:
        lines.append(
            "- Conferidas por tipo: " + ", ".join(f"{k}: {n}" for k, n in snd["by_kind"].items()) + "."
        )
    lines += [
        f"- {snd['note']}",
        "",
        "## Limitações da integração atual",
        "",
        *(f"- {item}" for item in report["integration_limitations"]),
        "",
        "## Adiado formalmente",
        "",
        *(f"- {item}" for item in report["deferred"]),
    ]
    return "\n".join(lines).rstrip() + "\n"
