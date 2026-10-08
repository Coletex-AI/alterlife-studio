"""Retorno da geração externa: exportar a tarefa → executar fora → importar → revisar → seguir a Esteira.

Cada resultado importado (vídeo de um bloco ou imagem de um item/aparência) mostra três estados separados:

1. **Recebido**: o arquivo, a ligação ao pacote/item e à revisão, o que o pacote PEDIU e o RECIBO do que foi
   informado sobre a execução real. O previsto (modelo, referências) é só sugestão: não vira uso confirmado sozinho.
   Informação desconhecida é aceita e fica como desconhecida.
2. **Verificação técnica**: o arquivo contra o que AQUELA tarefa pediu (proporção do projeto, duração planejada do
   bloco, fala na cena). Exigência obrigatória bloqueia a aprovação, com o motivo; recomendação vira ressalva. Não há
   resolução nem duração universal do estúdio.
3. **Revisão audiovisual**: decisão de quem revisou (usuário ou agente, com o nome) e os critérios. Critério não
   avaliado fica pendente; ressalva exige nota. Nada aqui declara qualidade que ninguém conferiu.

O recibo pode vir de um formulário ou de um JSON (``alterlife.recibo-execucao/1``), validado contra projeto, pacote,
item, revisão e o SHA-256 do arquivo. O recibo nunca aprova nem rejeita.
"""

from __future__ import annotations

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from ..domain.errors import InvalidOperation
from ..domain.timecode import format_seconds_ptbr

RECEIPT_FORMAT = "alterlife.recibo-execucao/1"

AudioOrigin = Literal["modelo", "tts_externo", "voz_gravada", "audio_original", "sem_audio", "desconhecida"]
AUDIO_ORIGIN_LABELS: dict[str, str] = {
    "modelo": "gerado pelo modelo de vídeo",
    "tts_externo": "voz sintetizada fora (TTS)",
    "voz_gravada": "voz gravada",
    "audio_original": "áudio do vídeo original",
    "sem_audio": "sem áudio",
    "desconhecida": "origem desconhecida",
}
AudioTreatment = Literal["nativo", "lip_sync", "sobreposto", "desconhecido"]
AUDIO_TREATMENT_LABELS: dict[str, str] = {
    "nativo": "nativo do vídeo (gerado junto com a imagem)",
    "lip_sync": "lip-sync aplicado",
    "sobreposto": "apenas sobreposto (sem lip-sync)",
    "desconhecido": "tratamento desconhecido",
}
ReferencesStatus = Literal["informadas", "nenhuma", "desconhecidas"]
REFERENCES_LABELS: dict[str, str] = {
    "informadas": "informadas",
    "nenhuma": "nenhuma imagem de referência usada",
    "desconhecidas": "referências usadas desconhecidas",
}

CheckLevel = Literal["obrigatoria", "recomendada", "informativa"]
CheckStatus = Literal["ok", "falhou", "nao_conferida", "informativa"]
CriterionStatus = Literal["ok", "ressalva", "nao_avaliado"]

VIDEO_CRITERIA: tuple[tuple[str, str], ...] = (
    ("identidade", "Personagens e aparências conforme as fichas"),
    ("acao", "Ação e atuação da cena"),
    ("fala", "Fala em pt-BR (texto e voz)"),
    ("sincronia", "Sincronia labial"),
    ("continuidade", "Continuidade com as cenas vizinhas"),
)
SPEECH_CRITERIA = {"fala", "sincronia"}  # só quando a cena tem falas
IMAGE_CRITERIA: tuple[tuple[str, str], ...] = (
    ("identidade", "Identidade e aparência conforme a ficha"),
    ("enquadramento", "Enquadramento pedido"),
    ("acabamento", "Acabamento e direção de arte do pacote"),
    ("sem_texto", "Sem texto, legenda ou marca d'água"),
)
ASPECT_TOLERANCE = (
    0.02  # 2 %: arredondamento de tamanho (ex.: 768×1344 para 9:16 passa como ressalva, não bloqueio)
)
DURATION_TOLERANCE_US = 40_000  # pouco mais de um quadro a 30 fps
DIALOGUE_MARK = "Falas (pt-BR):"
ATTEMPT_RE = re.compile(r"tentativa[ _-]?(\d+)", re.IGNORECASE)


def _clean(value: str | None) -> str | None:
    text = " ".join((value or "").split())
    return text or None


# ------------------------------------------------------------------ recibo


class ReceiptIn(BaseModel):
    """O que foi informado sobre a execução real. Campo vazio/None = desconhecido (aceito explicitamente)."""

    model_config = ConfigDict(extra="forbid")

    attempt: int | None = Field(default=None, ge=1, le=999, description="Tentativa; None = desconhecida.")
    executor: str | None = Field(
        default=None, max_length=120, description="Quem executou (ex.: Antigravity)."
    )
    model: str | None = Field(default=None, max_length=120, description="Modelo efetivamente usado.")
    workflow: str | None = Field(default=None, max_length=300, description="Workflow/configuração efetiva.")
    references: ReferencesStatus = "desconhecidas"
    references_used: list[str] = Field(
        default_factory=list, max_length=12, description="Arquivos de referência do pacote que foram usados."
    )
    other_references: str = Field(default="", max_length=500, description="Outras referências usadas.")
    audio_origin: AudioOrigin | None = Field(default=None, description="Vídeo: origem da voz/áudio.")
    audio_treatment: AudioTreatment | None = Field(default=None, description="Vídeo: tratamento do áudio.")
    note: str = Field(default="", max_length=1000)

    @field_validator("executor", "model", "workflow")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return _clean(value)

    @field_validator("other_references", "note")
    @classmethod
    def _free(cls, value: str) -> str:
        return " ".join(value.split())

    @model_validator(mode="after")
    def _coherent(self) -> ReceiptIn:
        if self.references != "informadas" and (self.references_used or self.other_references):
            raise ValueError("Referências listadas: marque “informadas” (ou deixe a lista vazia).")
        if self.references == "informadas" and not (self.references_used or self.other_references):
            raise ValueError(
                "“Informadas” sem nenhuma referência: escolha os arquivos usados ou descreva as outras."
            )
        return self


class Receipt(ReceiptIn):
    model_config = ConfigDict(extra="ignore")

    source: Literal["formulario", "json"]
    informed_by: str
    informed_kind: str
    at: str


def receipt_record(
    data: ReceiptIn,
    source: str,
    actor: str,
    actor_kind: str,
    at: str,
    media_kind: str,
    allowed_refs: list[str],
) -> Receipt:
    unknown_refs = [r for r in data.references_used if r not in allowed_refs]
    if unknown_refs:
        raise InvalidOperation(
            "Referência que não está no pacote: "
            + ", ".join(unknown_refs)
            + ". Use “outras referências” para ela.",
            code="unknown_reference",
        )
    if media_kind != "video" and (data.audio_origin or data.audio_treatment):
        raise InvalidOperation(
            "Imagem não tem áudio: deixe origem e tratamento do áudio vazios.", code="no_audio"
        )
    fields = data.model_dump()
    if media_kind == "video":  # vídeo: áudio sempre explícito (o vazio vira desconhecido)
        fields["audio_origin"] = data.audio_origin or "desconhecida"
        fields["audio_treatment"] = data.audio_treatment or "desconhecido"
    return Receipt(**fields, source=source, informed_by=actor, informed_kind=actor_kind, at=at)  # type: ignore[arg-type]


def unknown_fields(receipt: Receipt | None, media_kind: str) -> list[str]:
    if receipt is None:
        return ["recibo não informado"]
    out = []
    if receipt.attempt is None:
        out.append("tentativa")
    if receipt.executor is None:
        out.append("executor")
    if receipt.model is None:
        out.append("modelo")
    if receipt.workflow is None:
        out.append("workflow")
    if receipt.references == "desconhecidas":
        out.append("referências usadas")
    if media_kind == "video":
        if receipt.audio_origin in (None, "desconhecida"):
            out.append("origem do áudio")
        if receipt.audio_treatment in (None, "desconhecido"):
            out.append("tratamento do áudio")
    return out


def load_receipt(raw: str | None) -> Receipt | None:
    return Receipt(**json.loads(raw)) if raw else None


# ------------------------------------------------------------------ pedido × verificação técnica


class TaskRequirements(BaseModel):
    """Exigências do ARQUIVO definidas na tarefa (no pacote), quando o executor as tem (ex.: um workflow que só entrega
    720×1280 e até 10 s). Sem exigência gravada, nada é exigido: o estúdio não impõe valores a todos os projetos nem
    inventa exigências para pacotes antigos."""

    model_config = ConfigDict(extra="forbid")

    width: int | None = Field(default=None, ge=16, le=8192, description="Largura exata exigida (px).")
    height: int | None = Field(default=None, ge=16, le=8192, description="Altura exata exigida (px).")
    max_duration_s: float | None = Field(
        default=None, gt=0, le=600, description="Duração máxima exigida (vídeo)."
    )

    @model_validator(mode="after")
    def _pair(self) -> TaskRequirements:
        if (self.width is None) != (self.height is None):
            raise ValueError("Resolução exigida: informe largura e altura (ou nenhuma).")
        return self

    def empty(self) -> bool:
        return self.width is None and self.max_duration_s is None

    def label(self) -> str:
        parts = []
        if self.width is not None:
            parts.append(f"{self.width}×{self.height}")
        if self.max_duration_s is not None:
            parts.append(f"até {format_seconds_ptbr(round(self.max_duration_s * 1_000_000))} s")
        return ", ".join(parts)


def load_requirements(raw: dict | None) -> TaskRequirements | None:
    req = TaskRequirements(**raw) if raw else None
    return None if req is None or req.empty() else req


class RequestedReference(BaseModel):
    file: str | None
    role: str


class Requested(BaseModel):
    """O que o pacote pediu (não é o que foi usado)."""

    package: str
    item: str
    target: str = Field(description="Bloco ou item/aparência do pacote.")
    revision: str = Field(description="Revisão a que o resultado se liga.")
    model_suggestion: str | None = Field(default=None, description="Modelo previsto no pacote (sugestão).")
    references: list[RequestedReference] = Field(default_factory=list)
    aspect_ratio: str | None = None
    duration_us: int | None = None
    has_dialogue: bool = False
    requirements: TaskRequirements | None = Field(
        default=None, description="Exigências do arquivo gravadas no pacote (None = a tarefa não exige)."
    )


class Check(BaseModel):
    key: str
    label: str
    level: CheckLevel
    status: CheckStatus
    detail: str


class Technical(BaseModel):
    status: Literal["ok", "ressalvas", "bloqueada", "nao_conferida"]
    status_label: str
    checks: list[Check]
    blocking: list[str] = Field(
        default_factory=list, description="Exigências obrigatórias que falharam (motivos)."
    )
    caveats: list[str] = Field(default_factory=list, description="Recomendações que falharam (ressalvas).")


TECHNICAL_LABELS = {
    "ok": "verificação técnica sem pendências",
    "ressalvas": "verificação técnica com ressalvas",
    "bloqueada": "verificação técnica bloqueia a aprovação",
    "nao_conferida": "verificação técnica incompleta (algo obrigatório não pôde ser conferido)",
}


def summarize(checks: list[Check]) -> Technical:
    blocking = [f"{c.label}: {c.detail}" for c in checks if c.level == "obrigatoria" and c.status == "falhou"]
    unchecked = [c for c in checks if c.level == "obrigatoria" and c.status == "nao_conferida"]
    caveats = [f"{c.label}: {c.detail}" for c in checks if c.level == "recomendada" and c.status == "falhou"]
    status = "bloqueada" if blocking else "nao_conferida" if unchecked else "ressalvas" if caveats else "ok"
    return Technical(status=status, status_label=TECHNICAL_LABELS[status], checks=checks, blocking=blocking,
                     caveats=caveats)  # fmt: skip


def _ratio(text: str | None) -> tuple[int, int] | None:
    match = re.fullmatch(r"\s*(\d+)\s*:\s*(\d+)\s*", text or "")
    return (int(match.group(1)), int(match.group(2))) if match and int(match.group(2)) else None


def aspect_from_text(text: str) -> str | None:
    """Proporção pedida no texto do prompt de imagem (ex.: “formato vertical 9:16”)."""
    match = re.search(r"\b(\d{1,2}:\d{1,2})\b", text or "")
    return match.group(1) if match else None


def _orientation(w: float, h: float) -> str:
    return "vertical" if h > w else "horizontal" if w > h else "quadrada"


def shape_checks(
    width: int | None, height: int | None, requested: str | None, required: TaskRequirements | None = None
) -> list[Check]:
    """Proporção contra a pedida (orientação oposta obrigatória; proporção exata recomendada) e resolução: exigida
    quando a tarefa grava uma (obrigatória: fora dela o arquivo é não conforme, mesmo que dê para montar com faixas);
    senão, só informativa."""
    wanted = _ratio(requested)
    if not width or not height:
        return [Check(key="proporcao", label="Proporção", level="obrigatoria", status="nao_conferida",
                      detail="largura e altura do arquivo não foram medidas")]  # fmt: skip
    size = f"{width}×{height}"
    out: list[Check] = []
    if wanted is None:
        out.append(Check(key="proporcao", label="Proporção", level="informativa", status="informativa",
                         detail=f"a tarefa não pede proporção; o arquivo tem {size}"))  # fmt: skip
    else:
        rw, rh = wanted
        got, asked = _orientation(width, height), _orientation(rw, rh)
        if got != asked and "quadrada" not in (got, asked):  # horizontal × vertical: não serve à tarefa
            out.append(Check(key="orientacao", label="Orientação", level="obrigatoria", status="falhou",
                             detail=f"a tarefa pediu {requested} ({asked}); o arquivo é {size} ({got})"))  # fmt: skip
        elif got != asked:  # quadrada × retangular: a montagem completa com faixas
            out.append(Check(key="orientacao", label="Orientação", level="recomendada", status="falhou",
                             detail=f"a tarefa pediu {requested} ({asked}); o arquivo é {size} ({got}): a "
                                    "montagem completa com faixas"))  # fmt: skip
        else:
            out.append(Check(key="orientacao", label="Orientação", level="obrigatoria", status="ok",
                             detail=f"{_orientation(width, height)}, como a tarefa pediu ({requested})"))  # fmt: skip
            diff = abs(width / height - rw / rh) / (rw / rh)
            out.append(Check(
                key="proporcao", label="Proporção", level="recomendada", status="ok" if diff <= ASPECT_TOLERANCE else "falhou",
                detail=(f"{size} ≈ {requested}" if diff <= ASPECT_TOLERANCE else
                        f"{size} difere {diff * 100:.1f} % de {requested}: a montagem completa com faixas"),
            ))  # fmt: skip
    if required is not None and required.width is not None:
        exact = (width, height) == (required.width, required.height)
        out.append(Check(key="resolucao", label="Resolução exigida", level="obrigatoria", status="ok" if exact else "falhou",
                         detail=f"a tarefa exige {required.width}×{required.height}; o arquivo tem {size}"
                                + ("" if exact else ": não conforme (mesmo que dê para montar com faixas)")))  # fmt: skip
    else:
        out.append(Check(key="resolucao", label="Resolução", level="informativa", status="informativa",
                         detail=f"a tarefa não exige resolução; o arquivo tem {size}"))  # fmt: skip
    return out


def max_duration_check(duration_us: int | None, required: TaskRequirements | None) -> Check | None:
    """Duração máxima exigida pela tarefa (obrigatória). None quando a tarefa não exige."""
    if required is None or required.max_duration_s is None:
        return None
    limit = round(required.max_duration_s * 1_000_000)
    if duration_us is None:
        return Check(key="duracao_maxima", label="Duração máxima exigida", level="obrigatoria",
                     status="nao_conferida", detail=f"a tarefa exige até {_s(limit)}; duração não medida")  # fmt: skip
    ok = duration_us <= limit + DURATION_TOLERANCE_US
    return Check(key="duracao_maxima", label="Duração máxima exigida", level="obrigatoria", status="ok" if ok else "falhou",
                 detail=f"a tarefa exige até {_s(limit)}; o clipe tem {_s(duration_us)}" + ("" if ok else ": não conforme"))  # fmt: skip


def _s(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


def duration_check(duration_us: int | None, planned_us: int | None) -> Check:
    if duration_us is None:
        return Check(key="duracao", label="Duração", level="recomendada", status="nao_conferida",
                     detail="duração não medida")  # fmt: skip
    if planned_us is None:
        return Check(key="duracao", label="Duração", level="informativa", status="informativa",
                     detail=f"a tarefa não pede duração; o clipe tem {_s(duration_us)}")  # fmt: skip
    if duration_us + DURATION_TOLERANCE_US < planned_us:
        return Check(key="duracao", label="Duração", level="recomendada", status="falhou",
                     detail=f"a tarefa pediu {_s(planned_us)}; o clipe tem {_s(duration_us)}: faltam "
                            f"{_s(planned_us - duration_us)} de imagem na montagem")  # fmt: skip
    if duration_us > planned_us + DURATION_TOLERANCE_US:
        return Check(key="duracao", label="Duração", level="recomendada", status="ok",
                     detail=f"a tarefa pediu {_s(planned_us)}; o clipe tem {_s(duration_us)} e é usado até "
                            f"{_s(planned_us)}")  # fmt: skip
    return Check(key="duracao", label="Duração", level="recomendada", status="ok",
                 detail=f"{_s(duration_us)}, como a tarefa pediu")  # fmt: skip


def audio_check(has_audio: bool | None, has_dialogue: bool, speech_end_us: int | None, planned_us: int | None,
                receipt: Receipt | None) -> Check:  # fmt: skip
    """Áudio contra a cena. Não confere voz, idioma nem sincronia: isso é da revisão audiovisual."""
    origin = receipt.audio_origin if receipt else None
    said = f" (recibo: {AUDIO_ORIGIN_LABELS[origin]})" if origin else " (origem não informada)"
    if has_audio is None:
        return Check(key="audio", label="Áudio", level="recomendada", status="nao_conferida",
                     detail="faixas de áudio não medidas")  # fmt: skip
    if has_dialogue and not has_audio:
        return Check(key="audio", label="Áudio", level="recomendada", status="falhou",
                     detail="a cena tem falas e o arquivo não tem áudio" + said)  # fmt: skip
    if (
        has_audio
        and speech_end_us is not None
        and planned_us is not None
        and speech_end_us > planned_us + DURATION_TOLERANCE_US
    ):
        return Check(key="audio", label="Áudio", level="recomendada", status="falhou",
                     detail=f"a última fala termina em {_s(speech_end_us)}, depois do bloco ({_s(planned_us)})" + said)  # fmt: skip
    if has_audio:
        end = f"; última fala até {_s(speech_end_us)}" if speech_end_us is not None else ""
        return Check(key="audio", label="Áudio", level="recomendada", status="ok",
                     detail="o arquivo tem áudio" + end + said)  # fmt: skip
    return Check(key="audio", label="Áudio", level="recomendada", status="ok",
                 detail="sem áudio; a cena não tem falas" + said)  # fmt: skip


# ------------------------------------------------------------------ revisão audiovisual


class CriterionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: CriterionStatus = "nao_avaliado"
    note: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def _explained(self) -> CriterionIn:
        self.note = " ".join(self.note.split())
        if self.status == "ressalva" and not self.note:
            raise ValueError("Ressalva precisa de nota (o que foi visto).")
        return self


class Criterion(BaseModel):
    key: str
    label: str
    status: CriterionStatus
    note: str = ""


IdentityStatus = Literal["ok", "falha"]


class IdentityCheckIn(BaseModel):
    """Conferência de identidade de UM personagem do elenco contra a referência aprovada dele (F2-24)."""

    model_config = ConfigDict(extra="forbid")

    entity_id: str = Field(min_length=1, max_length=64)
    status: IdentityStatus
    note: str = Field(
        max_length=500, description="O que foi comparado: formato da cabeça, rosto, cor, roupa (obrigatória)."
    )

    @model_validator(mode="after")
    def _noted(self) -> IdentityCheckIn:
        self.note = " ".join(self.note.split())
        if not self.note:
            raise ValueError("A conferência de identidade precisa de nota (formato da cabeça, rosto, cor, roupa).")
        return self


class IdentityCheck(BaseModel):
    entity_id: str
    entity_name: str
    status: IdentityStatus
    note: str


class ReviewView(BaseModel):
    status: Literal["pendente", "aprovado", "provisorio", "rejeitado", "substituido"] = Field(
        description="aprovado = revisão audiovisual concluída (todos os critérios avaliados); provisorio = uso "
        "provisório autorizado com nota, com critérios pendentes."
    )
    status_label: str
    by: str | None = None
    kind: str | None = Field(
        default=None, description="human | agent | None (decisão antiga, tipo não registrado)"
    )
    at: str | None = None
    note: str | None = None
    agent: str | None = Field(
        default=None, description="Agente que fez o pedido (cabeçalho X-Alterlife-Agente), quando informado."
    )
    criteria: list[Criterion] = Field(default_factory=list)
    identity: list[IdentityCheck] = Field(
        default_factory=list,
        description="Imagem de cena (quadro): conferência de identidade de cada personagem do elenco (F2-24).",
    )
    pending: list[str] = Field(default_factory=list, description="Critérios não avaliados.")
    caveats: list[str] = Field(default_factory=list, description="Critérios com ressalva (com a nota).")


def criteria_keys(media_kind: str, has_dialogue: bool) -> list[tuple[str, str]]:
    if media_kind == "video":
        return [(k, label) for k, label in VIDEO_CRITERIA if has_dialogue or k not in SPEECH_CRITERIA]
    return list(IMAGE_CRITERIA)


def check_criteria(given: dict[str, CriterionIn], media_kind: str, has_dialogue: bool) -> dict[str, dict]:
    keys = dict(criteria_keys(media_kind, has_dialogue))
    unknown = [k for k in given if k not in keys]
    if unknown:
        raise InvalidOperation("Critério que não vale para este resultado: " + ", ".join(unknown) + ".",
                               code="unknown_criterion")  # fmt: skip
    return {k: given[k].model_dump() if k in given else {"status": "nao_avaliado", "note": ""} for k in keys}


def stored_review(raw: dict | None) -> tuple[str | None, dict]:
    """(modo, critérios) da revisão gravada. Formato da rodada anterior (só critérios): o modo sai dos critérios."""
    if not raw:
        return None, {}
    if "criteria" in raw:
        return raw.get("mode"), raw["criteria"]
    complete = all(c.get("status") != "nao_avaliado" for c in raw.values())
    return ("concluido" if complete else "provisorio"), raw


def review_view(status: str, by: str | None, kind: str | None, at: str | None, note: str | None,
                stored: dict | None, media_kind: str, has_dialogue: bool) -> ReviewView:  # fmt: skip
    """``status`` aprovado vira “provisorio” quando a revisão não foi concluída (critérios pendentes, uso provisório
    autorizado, ou aprovação sem critérios registrados, como as anteriores a esta versão)."""
    mode, given = stored_review(stored)
    if status == "aprovado" and mode != "concluido":
        status = "provisorio"
    criteria = [
        Criterion(key=k, label=label, **(given.get(k) or {"status": "nao_avaliado", "note": ""}))
        for k, label in criteria_keys(media_kind, has_dialogue)
    ]
    decided = status != "pendente"
    author = ((stored or {}).get("author") or {}) if decided else {}
    agent = author.get("agent") if kind == "agent" else None
    identity = [IdentityCheck(**c) for c in (stored or {}).get("identity") or []] if decided else []
    who = None
    if by:
        who = f"{by} ({'agente' if kind == 'agent' else 'usuário' if kind == 'human' else 'tipo não registrado'}"
        who += f": {agent})" if agent else ")"
    labels = {
        "pendente": "revisão audiovisual pendente",
        "aprovado": f"revisão concluída e aprovada por {who}" if who else "revisão concluída e aprovada",
        "provisorio": (
            f"uso provisório autorizado por {who}"
            if who
            else "uso provisório (aprovado sem revisão concluída)"
        )
        + " — revisão audiovisual não concluída",
        "rejeitado": f"rejeitado por {who}" if who else "rejeitado",
        "substituido": "substituído por outro resultado aprovado",
    }
    return ReviewView(
        status=status, status_label=labels[status], by=by, kind=kind, at=at, note=note, agent=agent,  # type: ignore[arg-type]
        criteria=criteria, identity=identity,
        pending=[c.label for c in criteria if c.status == "nao_avaliado"] if status not in ("pendente", "rejeitado") else [],
        caveats=[f"{c.label}: {c.note}" for c in criteria if c.status == "ressalva"],
    )  # fmt: skip


class ReviewIn(BaseModel):
    """Revisão audiovisual: decisão e critérios (os omitidos ficam “não avaliado”)."""

    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    decision: Literal["approved", "provisional", "rejected"] = Field(
        description="approved: revisão concluída (todos os critérios avaliados); provisional: uso provisório com nota "
        "(critérios podem ficar pendentes; não conta como validado); rejected."
    )
    criteria: dict[str, CriterionIn] = Field(default_factory=dict)
    note: str | None = Field(default=None, max_length=1000)
    replace: bool = Field(
        default=False, description="Vídeo: aprovar mesmo havendo outro aprovado para o bloco."
    )


def decide_review(decision: str, given: dict[str, CriterionIn], note: str | None, media_kind: str,
                  has_dialogue: bool) -> dict:  # fmt: skip
    """Valida a decisão e devolve o que gravar: aprovar (concluída) exige todos os critérios avaliados; uso
    provisório exige nota; rejeitar não exige nada."""
    criteria = check_criteria(given, media_kind, has_dialogue)
    labels = dict(criteria_keys(media_kind, has_dialogue))
    pending = [labels[k] for k, c in criteria.items() if c["status"] == "nao_avaliado"]
    if decision == "approved" and pending:
        raise InvalidOperation(
            "Revisão não concluída — critérios não avaliados: " + ", ".join(pending) + ". Avalie todos para aprovar, "
            "ou autorize uso provisório com uma nota (não conta como validado).",
            code="criteria_pending", pending=pending,
        )  # fmt: skip
    if decision == "provisional" and not (note or "").strip():
        raise InvalidOperation("Uso provisório precisa de uma nota (por que usar antes da revisão concluída).",
                               code="note_required")  # fmt: skip
    mode = {"approved": "concluido", "provisional": "provisorio"}.get(decision, "rejeitado")
    return {"mode": mode, "criteria": criteria}


# ------------------------------------------------------------------ três estados


class Received(BaseModel):
    file_name: str | None
    sha256: str
    width: int | None = None
    height: int | None = None
    duration_us: int | None = None
    has_audio: bool | None = None
    link: Literal["prefixo", "manual", "sem_item"]
    link_label: str
    requested: Requested | None = None
    receipt: Receipt | None = None
    receipt_status: Literal["informado", "nao_informado"]
    unknown: list[str] = Field(default_factory=list, description="O que o recibo deixou como desconhecido.")
    name_attempt: int | None = Field(
        default=None, description="Tentativa escrita no nome do arquivo (sugestão)."
    )


class ResultStages(BaseModel):
    received: Received
    technical: Technical
    review: ReviewView


# ------------------------------------------------------------------ recibo em JSON


class ReceiptFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=300)
    sha256: str = Field(pattern=r"^[0-9a-fA-F]{64}$")


class ReceiptDocument(BaseModel):
    """Recibo opcional ao lado do arquivo. Liga ao resultado pelo SHA-256 e confere pacote, item e revisão."""

    model_config = ConfigDict(extra="forbid")

    format: Literal["alterlife.recibo-execucao/1"]
    project_id: str
    package: str = Field(min_length=6, max_length=6)
    item: str = Field(pattern=r"^[RBrb]\d{2}$")
    revision: dict[Literal["prompt", "entity", "variant"], int]
    file: ReceiptFile
    receipt: ReceiptIn


class ReceiptApplied(BaseModel):
    media_kind: Literal["image", "video"]
    result_id: str
    message: str


def parse_document(raw: bytes) -> ReceiptDocument:
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidOperation(f"Recibo não é um JSON legível: {exc}.", code="receipt_invalid") from None
    if not isinstance(data, dict):
        raise InvalidOperation("Recibo inválido: esperado um objeto JSON.", code="receipt_invalid")
    forbidden = sorted(
        {"status", "decision", "approved", "approval", "review", "aprovado"}
        & {*data, *(data.get("receipt") or {})}
    )
    if forbidden:
        raise InvalidOperation(
            "O recibo não aprova nem rejeita resultados (campo não aceito: " + ", ".join(forbidden) + "). "
            "A revisão audiovisual é feita no estúdio.",
            code="receipt_cannot_decide",
        )
    try:
        return ReceiptDocument(**data)
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()[:6])
        raise InvalidOperation(f"Recibo inválido — {problems}.", code="receipt_invalid") from None
