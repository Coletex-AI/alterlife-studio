"""Ajustes da montagem fina (corte de entrada/saída e ganho por cena da obra autoral; plano aceito em 628defa).

Regras (Contratos 2–5):
- entrada e saída em **quadros inteiros a 30 fps** (a grade da saída); a API usa µs; meio quadro arredonda para cima;
- os limites valem para o valor recebido **e** para o arredondado (−1 µs não vira 0 e passa); trecho de pelo menos
  15 quadros (0,5 s); só um lado informado → o outro assume o padrão; nenhum → ajuste só de ganho;
- ganho de −24 a +12 dB em passos de 0,5 dB, guardado em décimos; o teto pelo pico de AMOSTRA medido (−1 dBFS) vale
  só para **aumentar**; 0 dB e atenuação são sempre aceitos (com aviso se a fonte já passa do teto); sem medição,
  aumento recusado. O pico de amostra não é true peak nem garante ausência de saturação depois do AAC;
- riscos que exigem confirmação exata com nota: fala **planejada** cortada pela borda e som (energia) retirado (só com
  medição ``som_ate``); fala perto da borda e “ações e reações não são medidas” são só avisos;
- a impressão da proposta (MF-P1) junta a proposta normalizada, os insumos vistos e a medição: a confirmação de um
  corte nunca vale para outro, mesmo com a mesma chave de risco.
Nada aqui grava, salvo ``record_edit``.
"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import uuid
from collections.abc import Sequence
from dataclasses import asdict, dataclass

from ..domain.assembly import (
    FRAME_RATE,
    GAIN_MAX_TENTHS_DB,
    GAIN_MIN_TENTHS_DB,
    GAIN_STEP_TENTHS_DB,
    HEADROOM_DBFS,
    MIN_EDIT_FRAMES,
    MIN_SOUND_RUN_US,
    NEAR_EDGE_US,
    ClipEditProposal,
    ClipEditView,
    EditRisk,
    IntervalMeasure,
    TimelineClip,
)
from ..domain.authored import PlannedLine
from ..domain.models import Workspace
from ..domain.timecode import format_seconds_ptbr

ACTION_NOTICE = "Ações e reações não são medidas: assista à cena na prévia antes de gravar."


def frame_of(us: int) -> int:
    return (us * FRAME_RATE + 500_000) // 1_000_000


def us_of(frame: int) -> int:
    return (frame * 1_000_000 + FRAME_RATE // 2) // FRAME_RATE


def max_frame(clip_us: int) -> int:
    """Último quadro inteiro do clipe."""
    return clip_us * FRAME_RATE // 1_000_000


def _s(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


@dataclass(frozen=True)
class Norm:
    """Proposta normalizada: quadros (ou nulos = sem corte) e ganho em décimos de dB."""

    in_frame: int | None
    out_frame: int | None
    gain_tenths_db: int
    audio_shift_us: int = 0

    @property
    def cut(self) -> bool:
        return self.in_frame is not None

    @property
    def cut_key(self) -> str | None:
        return f"{self.in_frame}-{self.out_frame}" if self.cut else None

    @property
    def neutral(self) -> bool:
        return not self.cut and self.gain_tenths_db == 0 and self.audio_shift_us == 0

    def in_us(self) -> int:
        return us_of(self.in_frame) if self.in_frame is not None else 0

    def out_us(self, default_out_us: int) -> int:
        return us_of(self.out_frame) if self.out_frame is not None else default_out_us


@dataclass(frozen=True)
class EditInputs:
    """Insumos de agora de uma cena com vídeo aprovado utilizável (a impressão do ajuste)."""

    block_id: str
    result_id: str
    result_revision: int
    result_sha256: str
    clip_duration_us: int
    block_duration_us: int
    content_sha256: str


def gain_tenths(gain_db: float) -> int | None:
    """Décimos de dB, ou None se não for múltiplo de 0,5 dB na faixa (inclusive não finito ou enorme: MF-I4)."""
    if not math.isfinite(gain_db) or not GAIN_MIN_TENTHS_DB / 10 <= gain_db <= GAIN_MAX_TENTHS_DB / 10:
        return None
    tenths = round(gain_db * 10)
    if abs(gain_db * 10 - tenths) > 1e-6 or tenths % GAIN_STEP_TENTHS_DB:
        return None
    if not GAIN_MIN_TENTHS_DB <= tenths <= GAIN_MAX_TENTHS_DB:
        return None
    return tenths


def normalize(proposal: ClipEditProposal, clip_us: int, default_out_us: int) -> tuple[Norm | None, list[str]]:
    """Proposta → quadros e décimos de dB, com os limites no recebido e no arredondado."""
    problems: list[str] = []
    tenths = gain_tenths(proposal.gain_db)
    if tenths is None:
        problems.append("o ganho tem de ser múltiplo de 0,5 dB, de −24 a +12 dB")
    received_in, received_out = proposal.source_in_us, proposal.source_out_us
    if received_in is None and received_out is None:
        return (Norm(None, None, tenths, proposal.audio_shift_us) if tenths is not None else None), problems
    in_us = 0 if received_in is None else received_in
    out_us = default_out_us if received_out is None else received_out
    if in_us < 0:
        problems.append("a entrada não pode ser negativa")
    if out_us > clip_us:
        problems.append(f"a saída passa do fim do clipe ({_s(clip_us)})")
    if out_us <= in_us:
        problems.append("a saída tem de vir depois da entrada")
    in_frame, out_frame = frame_of(in_us), frame_of(out_us)
    last = max_frame(clip_us)
    if out_frame > last:
        problems.append(f"a saída arredondada passa do último quadro inteiro do clipe ({_s(us_of(last))})")
    if in_frame < 0:
        problems.append("a entrada arredondada fica antes do começo do clipe")
    if out_frame - in_frame < MIN_EDIT_FRAMES:
        problems.append(
            f"o trecho tem de ter pelo menos {MIN_EDIT_FRAMES} quadros ({_s(us_of(MIN_EDIT_FRAMES))})"
        )
    if problems:
        return None, problems
    return Norm(in_frame, out_frame, tenths, proposal.audio_shift_us), []  # type: ignore[arg-type]


def gain_ceiling_tenths(peak_dbfs: float | None) -> int | None:
    """Teto para AUMENTAR: maior múltiplo de 0,5 dB com pico + ganho ≤ −1 dBFS, limitado a +12 (pode ser negativo)."""
    if peak_dbfs is None:
        return None
    raw = (HEADROOM_DBFS - peak_dbfs) * 10
    return min(GAIN_MAX_TENTHS_DB, math.floor(raw / GAIN_STEP_TENTHS_DB + 1e-9) * GAIN_STEP_TENTHS_DB)


def gain_problems(
    gain_tenths_db: int, peak_dbfs: float | None, *, has_audio: bool, policy: str
) -> list[tuple[str, str]]:
    """(código, mensagem). 0 dB nunca tem problema; atenuação só exige áudio preservado; aumento exige medição e teto."""
    if gain_tenths_db == 0:
        return []
    if not has_audio or policy != "preserve":
        why = "o clipe não tem áudio" if not has_audio else "o áudio do clipe está mudo nesta cena"
        return [("gain_not_applicable", f"Ganho não se aplica: {why}.")]
    if gain_tenths_db < 0:
        return []
    ceiling = gain_ceiling_tenths(peak_dbfs)
    if ceiling is None:
        return [
            (
                "gain_unmeasured",
                "Sem medição do pico, o estúdio não aumenta o volume (0 dB e atenuação valem).",
            )
        ]
    if gain_tenths_db > ceiling:
        top = f"{ceiling / 10:+.1f} dB".replace(".", ",")
        return [(
            "gain_clips",
            f"Ganho acima do limite pelo pico medido ({top}; pico de amostra {format_db(peak_dbfs)}). O limite não "
            "mede o pico entre amostras nem garante ausência de saturação depois da codificação.",
        )]  # fmt: skip
    return []


def format_db(value: float) -> str:
    return f"{value:.1f} dBFS".replace(".", ",")


def edit_risks(
    norm: Norm,
    lines: Sequence[PlannedLine],
    *,
    default_out_us: int,
    sound_status: str | None,
    measure: IntervalMeasure | None,
) -> tuple[list[EditRisk], list[str]]:
    """Riscos (exigem confirmação exata + nota) e avisos de uma proposta. Sem corte, não há risco nem aviso."""
    if not norm.cut:
        return [], []
    in_us, out_us = norm.in_us(), norm.out_us(default_out_us)
    risks: list[EditRisk] = []
    notices: list[str] = []
    for line in lines:
        quote = f"“{' '.join(line.text.split())}”"
        if line.start_us < in_us:
            cut = min(in_us, line.end_us) - line.start_us
            risks.append(EditRisk(
                key=f"fala:{line.key}", kind="speech_planned",
                message=f"A fala {quote} começa em {_s(line.start_us)} (tempo planejado; o clipe pode não segui-lo); "
                f"a entrada em {_s(in_us)} corta {_s(cut)} do começo dela.",
            ))  # fmt: skip
        elif line.end_us > out_us:
            cut = line.end_us - max(out_us, line.start_us)
            risks.append(EditRisk(
                key=f"fala:{line.key}", kind="speech_planned",
                message=f"A fala {quote} termina em {_s(line.end_us)} (tempo planejado; o clipe pode não segui-lo); "
                f"a saída em {_s(out_us)} corta {_s(cut)} do fim dela.",
            ))  # fmt: skip
        else:
            if line.start_us - in_us < NEAR_EDGE_US:
                notices.append(
                    f"A fala {quote} começa perto da entrada ({_s(line.start_us - in_us)} depois dela)."
                )
            if out_us - line.end_us < NEAR_EDGE_US:
                notices.append(
                    f"A fala {quote} termina perto da saída ({_s(out_us - line.end_us)} antes dela)."
                )
    if sound_status == "som_ate" and measure is not None:
        if (measure.head_sound_us or 0) >= MIN_SOUND_RUN_US:
            risks.append(EditRisk(
                key="som:inicio", kind="sound_removed",
                message=f"Há som (medido por energia; não reconhece fala) em {_s(measure.head_sound_us)} da parte "
                "retirada do começo.",
            ))  # fmt: skip
        if (measure.tail_sound_us or 0) >= MIN_SOUND_RUN_US:
            risks.append(EditRisk(
                key="som:fim", kind="sound_removed",
                message=f"Há som (medido por energia; não reconhece fala) em {_s(measure.tail_sound_us)} da parte "
                "retirada do fim.",
            ))  # fmt: skip
    if in_us > 0 or out_us < default_out_us:
        notices.append(ACTION_NOTICE)
    return risks, notices


MEASURE_FAILED = (
    "A medição do som do trecho falhou: não dá para saber se o corte retira som (a falta de medição não conta como "
    "silêncio). Meça de novo; o volume sem corte e voltar ao padrão continuam possíveis."
)


def sound_measure_problem(
    norm: Norm, *, clip_us: int, sound_status: str | None, measure: IntervalMeasure | None
) -> str | None:
    """MF-I1: num clipe ``som_ate``, um corte que retira algo do clipe depende do envelope (som retirado do começo e do
    fim até o fim do arquivo); sem ele, recusa — a falta de medição nunca vira “sem som retirado”."""
    if not norm.cut or sound_status != "som_ate":
        return None
    if norm.in_frame == 0 and norm.out_frame >= max_frame(clip_us):
        return None
    if (
        measure is None
        or measure.reason is not None
        or measure.head_sound_us is None
        or measure.tail_sound_us is None
    ):
        return MEASURE_FAILED
    return None


def proposal_sha256(
    norm: Norm,
    inputs: EditInputs,
    timeline_sha256: str,
    base_edit_id: str | None,
    measure: IntervalMeasure | None,
) -> str:
    """MF-P1: a identidade do que foi conferido (proposta + insumos vistos + medição)."""
    doc = {
        "proposal": [norm.in_frame, norm.out_frame, norm.gain_tenths_db],
        "inputs": asdict(inputs),
        "timeline_sha256": timeline_sha256,
        "base_edit_id": base_edit_id,
        "measure": None if measure is None else [
            measure.version, measure.file_sha256, measure.in_us, measure.out_us, measure.peak_dbfs,
            measure.head_sound_us, measure.tail_sound_us, measure.reason,
        ],
    }  # fmt: skip
    if norm.audio_shift_us:
        doc["audio_shift_us"] = norm.audio_shift_us
    raw = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def montage_span(start_us: int, end_us: int, in_us: int, out_us: int) -> tuple[int, int] | None:
    """Fala (tempos relativos à cena) → tempos relativos ao começo do trecho montado; None se ficar inteira fora."""
    start, end = max(start_us, in_us), min(end_us, out_us)
    if end <= start:
        return None
    return start - in_us, end - in_us


def montage_workspace(ws: Workspace, clips: Sequence[TimelineClip]) -> Workspace:
    """As falas nos tempos da montagem (para o ``falas.srt`` e o hash das falas exportadas). Fala inteira fora do trecho
    cortado sai; as do banco (texto, tempos planejados, aprovação) não mudam. Sem nenhum deslocamento, devolve ``ws``."""
    if all(c.timeline_start_us == (c.planned_start_us or 0) and c.edit is None for c in clips):
        return ws
    spans = [
        (c.planned_start_us or 0, (c.planned_start_us or 0) + (c.planned_duration_us or 0), c) for c in clips
    ]
    moved = []
    for seg in ws.segments:
        clip = next((c for a, b, c in spans if a <= seg.start_us < b), None)
        if clip is None:
            moved.append(seg)
            continue
        planned_start = clip.planned_start_us or 0
        if clip.edit is not None and clip.edit.in_frame is not None:
            span = montage_span(seg.start_us - planned_start, seg.end_us - planned_start, clip.source_in_us,
                                clip.source_out_us)  # fmt: skip
            if span is None:
                continue
            start, end = clip.timeline_start_us + span[0], clip.timeline_start_us + span[1]
        else:
            shift = clip.timeline_start_us - planned_start
            start, end = seg.start_us + shift, seg.end_us + shift
        moved.append(seg.model_copy(update={"start_us": start, "end_us": end}))
    return ws.model_copy(update={"segments": moved})


# ------------------------------------------------------------------ linhas gravadas


def load_edits(conn: sqlite3.Connection, project_id: str) -> dict[str, list[sqlite3.Row]]:
    """Ajustes por bloco, do mais antigo ao mais novo."""
    rows = conn.execute(
        "SELECT * FROM timeline_clip_edits WHERE project_id = ? ORDER BY created_at, rowid", (project_id,)
    ).fetchall()
    out: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        out.setdefault(row["block_id"], []).append(row)
    return out


def current_row(rows: Sequence[sqlite3.Row]) -> sqlite3.Row | None:
    """O vigente: a linha mais nova não superada (``restore`` = sem ajuste)."""
    live = [r for r in rows if r["superseded_at"] is None]
    return live[-1] if live else None


def row_norm(row: sqlite3.Row) -> Norm:
    return Norm(row["in_frame"], row["out_frame"], row["gain_tenths_db"] or 0, row["audio_shift_us"])


def row_measure(row: sqlite3.Row) -> IntervalMeasure | None:
    return IntervalMeasure.model_validate_json(row["measure_json"]) if row["measure_json"] else None


def edit_view(row: sqlite3.Row, *, applied: bool, reason: str | None) -> ClipEditView:
    norm = row_norm(row)
    return ClipEditView(
        id=row["id"], block_id=row["block_id"], action=row["action"], in_frame=row["in_frame"],
        out_frame=row["out_frame"], source_in_us=us_of(row["in_frame"]) if row["in_frame"] is not None else None,
        source_out_us=us_of(row["out_frame"]) if row["out_frame"] is not None else None,
        gain_db=norm.gain_tenths_db / 10 if row["action"] == "set" else None, note=row["note"],
        acknowledged_risks=json.loads(row["acknowledged_risks_json"]), actor=row["actor"],
        actor_kind=row["actor_kind"], created_at=row["created_at"], superseded_at=row["superseded_at"],
        applied=applied, not_applied_reason=reason, result_id=row["result_id"],
        result_revision=row["result_revision"],
        audio_shift_us=norm.audio_shift_us,
    )  # fmt: skip


REASONS = {
    "result_id": "era de outro vídeo",
    "result_revision": "o resultado foi revisado ou decidido de novo",
    "result_sha256": "o arquivo do clipe mudou",
    "clip_duration_us": "a duração do clipe mudou",
    "block_duration_us": "a duração da cena mudou",
    "content_sha256": "a cena ou uma fala mudou no roteiro",
}


def mismatch(row: sqlite3.Row, inputs: EditInputs | None, unusable: str | None = None) -> str | None:
    """Por que um ``set`` não se aplica aos insumos de agora (None = mesmos insumos)."""
    if inputs is None:
        return unusable or "a cena não tem vídeo aprovado utilizável"
    changed = [why for key, why in REASONS.items() if row[key] != getattr(inputs, key)]
    return "; ".join(changed) or None


def record_edit(
    conn: sqlite3.Connection,
    *,
    project_id: str,
    block_id: str,
    action: str,
    norm: Norm | None,
    note: str | None,
    acknowledged: list[str],
    measure: IntervalMeasure | None,
    actor: str,
    actor_kind: str,
    now: str,
    base_edit_id: str | None,
    inputs: EditInputs | None,
    proposal: str | None,
) -> str:
    """Supera o vigente do bloco e grava o novo (nunca apaga)."""
    conn.execute(
        "UPDATE timeline_clip_edits SET superseded_at = ? WHERE project_id = ? AND block_id = ? "
        "AND superseded_at IS NULL",
        (now, project_id, block_id),
    )
    edit_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO timeline_clip_edits (id, project_id, block_id, action, frame_rate, in_frame, out_frame, "
        "gain_tenths_db, note, acknowledged_risks_json, measure_json, actor, actor_kind, created_at, superseded_at, "
        "base_edit_id, result_id, result_revision, result_sha256, clip_duration_us, block_duration_us, "
        "content_sha256, proposal_sha256, audio_shift_us) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (edit_id, project_id, block_id, action, FRAME_RATE,
         norm.in_frame if norm else None, norm.out_frame if norm else None,
         norm.gain_tenths_db if norm and action == "set" else None, (note or "").strip() or None,
         json.dumps(sorted(acknowledged), ensure_ascii=False),
         measure.model_dump_json() if measure is not None else None, actor, actor_kind, now, base_edit_id,
         inputs.result_id if inputs else None, inputs.result_revision if inputs else None,
         inputs.result_sha256 if inputs else None, inputs.clip_duration_us if inputs else None,
         inputs.block_duration_us if inputs else None, inputs.content_sha256 if inputs else None, proposal,
         norm.audio_shift_us if norm else 0),
    )  # fmt: skip
    return edit_id
