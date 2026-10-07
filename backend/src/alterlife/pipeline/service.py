"""Esteira do projeto por cena: o estado de cada etapa (Leitura → Título → Biblioteca → Prompt → Aprovação → Produção),
o bloqueio concreto e a próxima ação, executável em lote quando já há decisão suficiente.

Regras:
- A esteira não tem regra própria de negócio: lê e executa pelos mecanismos que já existem (títulos pela leitura, prévia
  da Biblioteca, proposta pela leitura, aceite de proposta, atualização do prompt, decisões de dúvida e de duração,
  revisão em conjunto, exportação para o Flow). Tudo o que esses mecanismos recusam continua recusado.
- Uma cena anda um passo por execução: o lote executa a PRÓXIMA ação de cada cena escolhida, a mesma que estava no
  resumo (se mudou, a cena fica de fora e o motivo aparece). Nada é encadeado sem ser mostrado antes.
- Quando falta decisão (item parecido na Biblioteca, campo de direção vazio, dúvida da leitura, duração), a escolha
  aparece na própria cena; a execução usa a escolha enviada e a registra.
- Aprovar só o que está pendente: a revisão em conjunto lista só itens sem aprovação na revisão atual.
- “Pacote pronto para gerar” (exportação atual do prompt aprovado) é diferente de “vídeo gerado e validado”
  (resultado importado e aprovado para a revisão atual).
- Cada execução fica registrada com quem executou (usuário ou agente), as escolhas e o resultado.
"""

from __future__ import annotations

import json
import uuid
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..adaptation.service import (
    ApplyIn,
    adaptation_view,
    apply_adaptation,
    desired_cast,
    is_adaptation,
    production_titles,
    scene_adaptation,
)
from ..domain.asset_prompts import AssetExportCreate, AssetExportRequestItem, ImageResultView
from ..domain.errors import DomainError, InvalidOperation
from ..domain.narrative import LibraryApply, PlanChoice
from ..domain.production import FlowExportCreate
from ..domain.prompts import (
    CastVersionRef,
    DoubtDecision,
    DurationDecision,
    PromptFieldsPatch,
    PromptRefresh,
    ProposalAccept,
)
from ..domain.timecode import format_seconds_ptbr
from ..library.appearance_refs import CHOICES as APPEARANCE_CHOICES
from ..library.appearance_refs import SHORT as APPEARANCE_SHORT
from ..library.appearance_refs import AppearanceReferenceDecide
from ..library.appearance_refs import decide as decide_appearance
from ..library.appearance_refs import load_decisions as load_appearance_decisions
from ..library.asset_prompts import (
    asset_prompts,
    blocked_references,
    create_asset_export,
    list_asset_exports,
    list_asset_results,
)
from ..library.service import library_view
from ..narrative.library_plan import apply_plan, build_plan, restrict_to_blocks
from ..narrative.prompt_proposals import propose_from_reading
from ..narrative.service import narrative_view
from ..narrative.titles import TitleChoice, TitlesApply, apply_titles, title_proposals
from ..production.flow import create_flow_export, list_flow_exports, list_results
from ..production.returns import TaskRequirements
from ..projects.service import get_workspace
from ..prompts import proposals as prompt_proposals
from ..prompts import service as prompts
from ..review.sets import ReviewSetApprove, ReviewSetChoice, approve_review_set, build_review_set
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from .authored import load_origin, origin_state, script_gaps, unapproved_items

StageStatus = Literal["ok", "pronto", "escolha", "bloqueado", "externo", "espera"]
ActionKind = Literal[
    "aplicar_titulo",
    "aplicar_adaptacao",
    "aplicar_biblioteca",
    "decidir_referencias",
    "atualizar_prompt",
    "propor_prompt",
    "aceitar_proposta",
    "decidir_prompt",
    "aprovar_conjunto",
    "exportar_imagens",
    "exportar_quadro",
    "exportar",
]
ORDER: tuple[str, ...] = (
    "aplicar_titulo",
    "aplicar_adaptacao",
    "aplicar_biblioteca",
    "decidir_referencias",
    "atualizar_prompt",
    "propor_prompt",
    "aceitar_proposta",
    "decidir_prompt",
    "aprovar_conjunto",
    "exportar_imagens",
    "exportar_quadro",
    "exportar",
)
FIELD_LABELS = {
    "identity": "Identidade",
    "style": "Estilo",
    "composition": "Composição",
    "action": "Ação",
    "camera": "Câmera",
    "dialogue": "Falas",
    "continuity": "Continuidade",
    "negatives": "Evitar",
}
READING_AGENT = "Estúdio — pela leitura narrativa"


class Stage(BaseModel):
    key: Literal["leitura", "titulo", "elenco", "biblioteca", "imagens", "prompt", "aprovacao", "producao"]
    label: str
    status: StageStatus
    blocking: bool = Field(
        default=True,
        description="Falso = a etapa espera algo de fora (ex.: gerar imagem) sem travar as seguintes.",
    )
    summary: str
    details: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    area: str | None = Field(
        default=None, description="Página onde a etapa é feita à mão (historia, prompts…)."
    )


class ChoiceOption(BaseModel):
    value: str
    label: str


class SceneChoice(BaseModel):
    kind: Literal["biblioteca", "campo", "duvida", "duracao", "referencia", "nota"]
    key: str = Field(description="Item da prévia, campo, dúvida, “duracao” ou “uso_provisorio”.")
    label: str
    question: str
    options: list[ChoiceOption] = Field(default_factory=list, description="Vazio = texto livre.")
    suggestion: str | None = Field(default=None, description="Valor sugerido (de onde vem, no contexto).")
    context: list[str] = Field(default_factory=list)


class NextAction(BaseModel):
    kind: ActionKind
    stage: str
    label: str
    summary: list[str] = Field(default_factory=list, description="O que será aplicado nesta cena.")
    needs_choice: bool = False
    items: list[str] = Field(
        default_factory=list, description="Itens da ação (ex.: chaves dos prompts de imagem a exportar)."
    )


class PackageInfo(BaseModel):
    export_id: str
    code: str
    item_code: str
    created_at: str
    model: str | None
    mode: str
    reference_mode: str
    identity_gaps: list[str]
    duration: str | None


class SceneView(BaseModel):
    block_id: str
    position: int
    title: str = Field(description="Título da cena na leitura (o original, numa adaptação).")
    production_title: str = Field(
        description="Título de produção: o que vai no texto de geração e no pacote (na adaptação, pelo glossário)."
    )
    start_us: int
    end_us: int
    stages: list[Stage]
    blocker: str | None = Field(description="O que trava a cena agora, em uma frase.")
    next: NextAction | None
    choices: list[SceneChoice] = Field(default_factory=list)
    production: Literal[
        "sem_pacote",
        "pacote_pronto",
        "pacote_desatualizado",
        "aguarda_quadro",
        "video_em_revisao",
        "video_provisorio",
        "video_validado",
    ]
    package: PackageInfo | None = None


class PastDecision(BaseModel):
    decision: str
    label: str
    actor: str
    at: str
    note: str = ""


class AppearanceDecisionView(BaseModel):
    """Uma aparência sem imagem própria com decisão sobre a imagem principal: o que vale e o que mudar afeta."""

    key: str = Field(description="entity_id:variant_id (a mesma chave da escolha na cena).")
    entity_id: str
    variant_id: str
    entity_name: str
    variant_name: str
    decision: Literal["apoio", "remover", "preparar"]
    decision_label: str
    actor: str
    actor_kind: str
    at: str
    note: str = ""
    images: list[str] = Field(default_factory=list, description="Imagens principais avaliadas (legendas).")
    scenes: list[int] = Field(default_factory=list, description="Cenas que usam esta aparência.")
    affected: list[str] = Field(
        default_factory=list,
        description="O que muda ao trocar a decisão (prompts e pacotes atuais destas cenas).",
    )
    options: list[ChoiceOption] = Field(default_factory=list)
    effects: dict[str, str] = Field(default_factory=dict, description="Opção → o que ela faz nestas cenas.")
    history: list[PastDecision] = Field(
        default_factory=list, description="Decisões anteriores, mais antiga primeiro."
    )


class PipelineView(BaseModel):
    project_id: str
    reading_version: str
    scenes: list[SceneView]
    export_defaults: dict
    counts: dict[str, int]
    adaptation: bool = Field(
        default=False, description="Projeto de adaptação (derivado ou com papéis decididos)."
    )
    image_packages: list[dict] = Field(
        default_factory=list, description="Pacotes de imagens exportados (mais novo primeiro)."
    )
    image_results: list[ImageResultView] = Field(
        default_factory=list,
        description="Tentativas de imagem importadas (mais nova primeiro), com os três estados.",
    )
    appearance_decisions: list[AppearanceDecisionView] = Field(
        default_factory=list,
        description="Decisões sobre a imagem principal por aparência, para rever: a escolha atual e o que ela afeta.",
    )


class PipelineChoiceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block_id: str
    kind: Literal["biblioteca", "campo", "duvida", "duracao", "referencia", "nota"]
    key: str = Field(min_length=1, max_length=300)
    value: str = Field(min_length=1, max_length=4000)
    note: str | None = Field(default=None, max_length=1000)


class PipelineRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block_ids: list[str] = Field(min_length=1, max_length=200)
    expected: dict[str, str] = Field(
        description="Cena → próxima ação vista no resumo (se mudou, a cena fica de fora)."
    )
    choices: list[PipelineChoiceIn] = Field(default_factory=list, max_length=500)
    export_model: str | None = Field(default=None, max_length=40)
    export_mode: Literal["reconstruction", "adaptation"] | None = None
    export_requirements: TaskRequirements | None = Field(
        default=None,
        description="Exigências do arquivo nos pacotes exportados neste lote (resolução exata; duração máxima no vídeo), "
        "quando o executor as tem. Vazio = nada exigido.",
    )
    export_together: bool = Field(
        default=True,
        description="Pacote único do trecho: a exportação leva também as cenas do trecho que já têm pacote atual.",
    )
    trecho_ids: list[str] | None = Field(
        default=None,
        max_length=200,
        description="Cenas do trecho (marcadas), inclusive as que não têm ação agora; vazio = as de block_ids.",
    )


class StepResult(BaseModel):
    kind: str
    scenes: list[int]
    ok: bool
    message: str
    details: list[str] = Field(default_factory=list)


class PipelineRunResult(BaseModel):
    run_id: str
    steps: list[StepResult]
    skipped: list[str]
    message: str


# ------------------------------------------------------------------------------------------------------------- leitura


def _pad(position: int) -> str:
    return f"{position:02d}"


def _s(us: int) -> str:
    return f"{format_seconds_ptbr(us, 2)} s"


def _plan_scope(item, block_id: str, position: int) -> list[str]:
    """O que a prévia da Biblioteca ainda aplicaria nesta cena (vazio = nada)."""
    lines: list[str] = []
    links = [link for link in item.links if link.block_id == block_id]
    if not links:
        return lines
    if item.action == "decide":  # a ficha sugerida só vale se for a escolhida: o resumo não a nomeia antes
        return [f"Vincular “{item.name}” à cena (conforme a escolha)"]
    if item.action == "create":
        lines.append(f"Criar “{item.name}” em rascunho")
    elif item.action == "skip":
        return lines
    for v in item.variants:
        if position in v.blocks and (v.action == "create" or item.action == "create"):
            lines.append(f"Nova aparência “{v.label}” de “{item.entity_name or item.name}”")
    for link in links:
        if link.action == "add":
            look = f" (aparência “{link.variant_label}”)" if link.variant_label else ""
            lines.append(f"Vincular “{item.entity_name or item.name}” à cena{look}")
    return lines


def _missing_references(cast) -> list[str]:
    out = []
    for m in cast:
        if getattr(m.kind, "value", m.kind) not in ("character", "setting"):
            continue
        usable = [
            r
            for r in m.references
            if getattr(r.state, "value", r.state) == "approved" and r.variant_id in (None, m.variant_id)
        ]
        if not usable:
            look = f" [{m.variant_name}]" if m.variant_name else ""
            out.append(f"{m.name}{look}: sem imagem aprovada — vai só pelo texto (referência ausente).")
    return out


def _approved_styles(board) -> list[tuple[str, list[int]]]:
    """Estilos já aprovados no projeto, cada um com as cenas que o usam: direção existente, não invenção."""
    found: dict[str, list[int]] = {}
    for e in board.entries:
        if (
            e.prompt is not None
            and e.prompt.fields.style.strip()
            and e.prompt.review.approved_revision is not None
        ):
            found.setdefault(e.prompt.fields.style, []).append(e.position)
    return sorted(found.items(), key=lambda kv: kv[1])


def _style_choice(styles: list[tuple[str, list[int]]]) -> SceneChoice:
    """Um estilo aprovado: vem sugerido. Mais de um: a esteira mostra todos e não escolhe sozinha."""

    def where(positions: list[int]) -> str:
        return ("cena " if len(positions) == 1 else "cenas ") + ", ".join(_pad(p) for p in positions)

    base = {
        "kind": "campo",
        "key": "style",
        "label": FIELD_LABELS["style"],
        "question": "Estilo está vazio (campo de direção).",
    }
    if len(styles) == 1:
        text, positions = styles[0]
        return SceneChoice(**base, suggestion=text, context=[f"Estilo já aprovado ({where(positions)})."])
    if styles:
        return SceneChoice(
            **base,
            options=[
                ChoiceOption(value=text, label=f"Estilo aprovado na {where(positions)}: {text}")
                for text, positions in styles
            ],
            context=[
                "Há mais de um estilo aprovado no projeto: escolha o que vale para esta cena (compare luz, lugar e clima)."
            ],
        )
    return SceneChoice(
        **base, context=["Nenhum estilo aprovado no projeto ainda: escreva (decisão de direção)."]
    )


def _new_images(prompt, cast) -> list[str]:
    """Elenco com imagem aprovada (da aparência usada) que esta revisão do prompt ainda não usa: atualizar o prompt
    faz o pacote levar a imagem nova (senão ele seguiria “pronto”, só pelo texto)."""
    used = {c.entity_id: {r.reference_id for r in c.references} for c in prompt.dependencies.cast}
    out = []
    for m in cast:
        approved = {
            r.id for r in m.references
            if getattr(r.state, "value", r.state) == "approved" and r.variant_id in (None, m.variant_id)
        }  # fmt: skip
        if approved - used.get(m.entity_id, set()):
            out.append(m.name + (f" [{m.variant_name}]" if m.variant_name else ""))
    return out


def _principal_refs(entity) -> list:
    """Imagens da aparência principal de um item (EntityView) que podem ir à geração."""
    return [
        r for r in entity.references
        if r.variant_id is None and getattr(r.review.state, "value", r.review.state) != "rejected"
    ]  # fmt: skip


def _images_stage(push, block, cast, asset_items: dict, image_exports: list, library: dict, decisions: dict,
                  choices: list, uses: dict, blocked: dict | None = None) -> None:  # fmt: skip
    """Preparar referências da cena: o que pode ser gerado agora (inclusive a imagem principal de que uma aparência
    depende), o que aguarda uma referência aprovada, o que está fora do estúdio e o que falta aprovar. Imagem principal
    no lugar de outra aparência pede decisão (uma vez por aparência). Esperar a geração não trava as etapas seguintes."""
    exported: dict[str, tuple] = {}
    for x in image_exports:  # mais novo primeiro
        for i in x.items:
            key = f"{i.entity_id}:{i.variant_id}" if i.variant_id else i.entity_id
            exported.setdefault(key, (x.code, i.code, i.file_prefix, i.text))
    now: list[str] = []
    now_keys: list[str] = []
    waiting: list[str] = []
    outside: list[str] = []
    # No pacote, ainda não gerados: o pacote novo leva de novo (o antigo fica substituído).
    outside_keys: list[str] = []
    to_approve: list[str] = []
    decided: list[str] = []
    fix: list[str] = []
    blocked = blocked or {}  # imagem importada que a verificação técnica bloqueia (referência → motivo)
    refused: list[str] = []

    def short(entity_id: str, variant_name: str | None) -> str:
        name = library[entity_id].name if entity_id in library else entity_id
        return f"{name} [{variant_name or 'principal'}]"

    def offer(key: str, suffix: str = "") -> None:
        """Um prompt de imagem: no pacote (gerar fora), pronto para exportar, ou esperando a dependência."""
        item = asset_items.get(key)
        if item is None:
            waiting.append(f"Aguarda referência aprovada: {key} — sem prompt de imagem")
            return
        label = short(item.entity_id, item.variant_name)
        if item.conflicts:  # contradição da ficha: só a Biblioteca corrige (o estúdio não reescreve a ficha)
            fix.append(f"Corrigir a ficha: {label} — " + " ".join(item.conflicts))
            return
        done = exported.get(key)
        if done is not None and done[3] == item.text:
            outside.append(
                f"Gerar fora e importar: {label} — {done[1]} do pacote de imagens {done[0]} ({done[2]}_…)"
            )
            if key not in outside_keys:
                outside_keys.append(key)
            return
        if item.ready:
            if key not in now_keys:
                now_keys.append(key)
                changed = f" (o prompt mudou depois do pacote {done[0]})" if done is not None else ""
                now.append(f"Pode gerar agora: {item.label}{suffix}{changed}")
            return
        for dep in item.depends_on:  # a aparência depende da principal: a principal entra no percurso
            imported = [
                r for r in (_principal_refs(library[dep]) if dep in library else [])
                if getattr(r.review.state, "value", r.review.state) != "approved"
            ]  # fmt: skip
            for r in imported:
                if r.id in blocked:
                    refused.append(f"Importada, não aprova: {short(dep, None)} — {blocked[r.id]}")
            imported = [r for r in imported if r.id not in blocked]
            if imported:
                to_approve.append(f"Importada, aprovar no conjunto: {short(dep, None)}")
            else:
                offer(dep, f" — dela depende a aparência “{item.variant_name}”")
        waiting.append(f"Aguarda referência aprovada: {label} — " + " ".join(item.blockers))

    for m in cast:
        if getattr(m.kind, "value", m.kind) not in ("character", "setting"):
            continue
        key = f"{m.entity_id}:{m.variant_id}" if m.variant_id else m.entity_id
        own = [r for r in m.references if r.variant_id == m.variant_id]
        if any(getattr(r.state, "value", r.state) == "approved" for r in own):
            continue
        label = short(m.entity_id, m.variant_name)
        refused += [f"Importada, não aprova: {label} — {blocked[r.id]}" for r in own if r.id in blocked]
        if [r for r in own if r.id not in blocked and getattr(r.state, "value", r.state) != "rejected"]:
            to_approve.append(f"Importada, aprovar no conjunto: {label}")
            continue
        if any(
            r.id in blocked for r in own
        ):  # a imagem importada não serve: o prompt de imagem volta a valer
            offer(key)
            continue
        entity = library.get(m.entity_id)
        # Imagem principal que não pode ser aprovada (verificação técnica) não vira pergunta de uso.
        principal = (
            [r for r in _principal_refs(entity) if r.id not in blocked]
            if entity is not None and m.variant_id
            else []
        )
        if principal:  # a única imagem é da principal: não é a imagem desta aparência
            row = decisions.get((m.entity_id, m.variant_id))
            if row is None:
                variant = next((v for v in entity.variants if v.id == m.variant_id), None)
                captions = ", ".join(f"“{r.caption}”" if r.caption else "sem legenda" for r in principal)
                others = [p for p in uses.get(key, []) if p != block.position]
                own_prompt = asset_items.get(key)  # o prompt de imagem DESTA aparência
                obtainable = own_prompt is not None and (own_prompt.ready or bool(own_prompt.depends_on))
                choices.append(SceneChoice(
                    kind="referencia", key=key, label=f"Imagem de “{m.name}” — aparência “{m.variant_name}”",
                    question=(f"A única imagem de “{m.name}” é da aparência principal, não da aparência "
                              f"“{m.variant_name}”. Ela não é a imagem desta aparência: o que fazer com ela?"),
                    options=[ChoiceOption(value=k, label=v) for k, v in APPEARANCE_CHOICES.items()],
                    context=[
                        f"Imagem disponível: {captions} — aparência principal de “{m.name}”.",
                        f"Aparência pedida na cena: “{m.variant_name}”"
                        + (f" — {variant.variant_spec}" if variant is not None and variant.variant_spec else ""),
                        *([f"Aparência principal: {entity.style_spec}"] if entity.style_spec else []),
                        "Idade, roupa, estatura e proporções da imagem principal podem não ser as desta aparência; "
                        "a decisão não valida a consistência visual.",
                        *([f"A decisão vale também para as cenas {', '.join(_pad(p) for p in others)} (mesma aparência)."]
                          if others else []),
                        *([("Sugestão: preparar a imagem certa — o prompt de imagem desta aparência "
                            + ("já está pronto." if own_prompt.ready else "fica pronto quando a imagem principal for aprovada."))]
                          if obtainable else []),
                    ],
                    suggestion="preparar" if obtainable else None,
                ))  # fmt: skip
                continue
            decided.append(
                f"{label}: {APPEARANCE_SHORT[row['decision']]} (imagem principal; decisão de {row['actor']})"
            )
            if row["decision"] != "preparar":
                continue
        offer(key)
    details = list(dict.fromkeys([*fix, *refused, *now, *waiting, *outside, *to_approve, *decided]))
    pending = [c for c in choices if c.kind == "referencia"]
    if pending:
        push(Stage(key="imagens", label="Imagens", status="escolha", area="biblioteca",
                   summary=f"{len(pending)} imagem(ns) de outra aparência: decidir o uso", details=details),
             NextAction(kind="decidir_referencias", stage="imagens", label="Decidir o uso da imagem principal",
                        summary=[c.label for c in pending], needs_choice=True),
             "Imagens: a imagem principal não é a da aparência — " + ", ".join(c.label for c in pending))  # fmt: skip
    elif now_keys:
        # Pacote único de imagens: leva também o que está num pacote anterior e ainda não foi gerado (com o mesmo
        # texto), para o pacote anterior ficar substituído em vez de valer pela metade.
        again = [k for k in outside_keys if k not in now_keys]
        push(Stage(key="imagens", label="Imagens", status="pronto", area="biblioteca",
                   summary=f"{len(now_keys)} prompt(s) de imagem prontos para o pacote", details=details, warnings=fix),
             NextAction(kind="exportar_imagens", stage="imagens", label="Exportar o pacote de imagens (gerar fora do estúdio)",
                        summary=[*(f"Prompt de imagem: {asset_items[k].label}" for k in now_keys),
                                 *(f"Vai de novo (de um pacote anterior, ainda não gerado): {asset_items[k].label}" for k in again)],
                        items=[*now_keys, *again]))  # fmt: skip
    elif fix or refused:
        # Ficha contraditória (só a Biblioteca corrige) ou imagem importada que não pode ser aprovada (a pessoa ou o
        # agente rejeita a tentativa, que fica no histórico, e importa outra): o estúdio não decide sozinho.
        why = [*fix, *(f"{r} — rejeite esta tentativa (fica no histórico) e importe outra" for r in refused)]
        push(Stage(key="imagens", label="Imagens", status="bloqueado", area="biblioteca",
                   summary="Ficha contraditória: corrigir na Biblioteca antes do prompt de imagem" if fix
                   else "Imagem importada que não pode ser aprovada", details=details),
             None, "Imagens: " + " ".join(why))  # fmt: skip
    elif outside:
        push(Stage(key="imagens", label="Imagens", status="externo", blocking=False, area="biblioteca",
                   summary="Imagens a gerar fora do estúdio (o resto da cena segue)", details=details,
                   warnings=["Sem estas imagens o pacote de vídeo vai só pelo texto para elas; consistência visual não validada."]))  # fmt: skip
    elif waiting:
        push(Stage(key="imagens", label="Imagens", status="espera", blocking=False, area="biblioteca",
                   summary="Imagens aguardando uma referência aprovada", details=details))  # fmt: skip
    elif to_approve:
        push(Stage(key="imagens", label="Imagens", status="ok", area="biblioteca",
                   summary="Imagens importadas; a aprovação vai no conjunto", details=details))  # fmt: skip
    else:
        push(Stage(key="imagens", label="Imagens", status="ok", area="biblioteca",
                   summary="Imagens do elenco aprovadas" if not decided else "Imagens decididas", details=details))  # fmt: skip


def _appearance_decisions(db: Database, project_id: str, library: dict, decisions: dict, uses: dict, board: dict,
                          exports: list, image_exports: list) -> list[AppearanceDecisionView]:  # fmt: skip
    """Decisões vigentes sobre a imagem principal, para rever na Esteira: a escolha atual, quem decidiu, as cenas que
    usam a aparência e o que uma mudança desatualiza (prompts que levam a imagem principal, pacotes atuais). A mudança
    passa pelo mesmo registro da decisão; as anteriores ficam no histórico."""
    with db.read() as conn:
        past: dict[str, list[PastDecision]] = {}
        for row in conn.execute(
            "SELECT subject_id, details_json, actor, created_at FROM history WHERE project_id = ? "
            "AND event_kind = 'appearance_reference_decided' ORDER BY id",
            (project_id,),
        ):
            details = json.loads(row["details_json"] or "{}")
            decision = details.get("decision", "")
            past.setdefault(row["subject_id"], []).append(PastDecision(
                decision=decision, label=APPEARANCE_SHORT.get(decision, decision), actor=row["actor"],
                at=row["created_at"], note=details.get("note") or "",
            ))  # fmt: skip
    by_position = {e.position: e for e in board.values()}
    out: list[AppearanceDecisionView] = []
    for (entity_id, variant_id), row in decisions.items():
        entity = library.get(entity_id)
        variant = next((v for v in entity.variants if v.id == variant_id), None) if entity else None
        principal = _principal_refs(entity) if entity else []
        own = [
            r for r in (entity.references if entity else [])
            if r.variant_id == variant_id and getattr(r.review.state, "value", r.review.state) != "rejected"
        ]  # fmt: skip
        if variant is None or not principal or own:
            continue  # com imagem própria (ou sem a principal) não há o que decidir: a decisão não vale agora
        key = f"{entity_id}:{variant_id}"
        positions = sorted(set(uses.get(key, [])))
        where = ("cena " if len(positions) == 1 else "cenas ") + ", ".join(_pad(p) for p in positions)
        affected: list[str] = []
        for position in positions:
            entry = by_position.get(position)
            prompt = entry.prompt if entry else None
            if prompt is None:
                continue
            carries = any(
                c.entity_id == entity_id and c.variant_id == variant_id and any(r.scope == "principal" for r in c.references)
                for c in prompt.dependencies.cast
            )  # fmt: skip
            affected.append(
                f"Cena {_pad(position)}: prompt revisão {prompt.revision} — "
                + (
                    "fica desatualizado (leva a imagem principal); a Esteira atualiza e pede a aprovação de novo"
                    if carries
                    else "não leva a imagem principal; não muda"
                )
            )
            current = next(
                (
                    (x, i) for x in exports if not x.superseded_by
                    for i in x.items if i.block_id == entry.block_id and not i.stale_reason
                ),
                None,
            )  # fmt: skip
            if current is not None and carries:
                affected.append(
                    f"Cena {_pad(position)}: pacote {current[0].code} ({current[1].code}) fica desatualizado; o pacote "
                    "novo o substitui (nada é apagado)"
                )
        for x in image_exports:
            if x.superseded_by_code:
                continue
            for i in x.items:
                if i.entity_id == entity_id and i.variant_id == variant_id and not i.stale_reason:
                    affected.append(
                        f"Pacote de imagens {x.code} ({i.code}, {i.label}): fica desatualizado se a mudança entrar ou "
                        "sair de “preparar a imagem certa” (o prompt de imagem desta aparência muda)"
                    )
        history = past.get(variant_id, [])
        out.append(AppearanceDecisionView(
            key=key, entity_id=entity_id, variant_id=variant_id, entity_name=entity.name, variant_name=variant.name,
            decision=row["decision"], decision_label=APPEARANCE_SHORT[row["decision"]], actor=row["actor"],
            actor_kind=row["actor_kind"], at=row["created_at"], note=row["note"] or "",
            images=[r.caption or "sem legenda" for r in principal], scenes=positions, affected=affected,
            options=[ChoiceOption(value=k, label=v) for k, v in APPEARANCE_CHOICES.items()],
            effects={
                "apoio": f"A imagem principal vai ao vídeo ({where}) só como apoio de identidade: rosto, cores e "
                         "acabamento; idade, roupa e proporções pelo texto. O vídeo não espera.",
                "remover": f"A imagem principal sai: a aparência vai só pelo texto ({where}). O vídeo não espera.",
                "preparar": "O prompt de imagem desta aparência sai pela ficha (a principal só como apoio de identidade); "
                            f"o vídeo ({where}) espera a imagem certa aprovada.",
            },
            history=history[:-1] if history and history[-1].decision == row["decision"] else history,
        ))  # fmt: skip
    return sorted(out, key=lambda d: (d.scenes[:1] or [0], d.entity_name, d.variant_name))


class _Track:
    """Etapas de uma cena, na ordem; a primeira que não está em dia define o bloqueio e a próxima ação."""

    def __init__(self) -> None:
        self.stages: list[Stage] = []
        self.next: NextAction | None = None
        self.blocker: str | None = None

    def push(self, stage: Stage, action: NextAction | None = None, why: str | None = None) -> None:
        self.stages.append(stage)
        if (
            self.next is None
            and self.blocker is None
            and stage.blocking
            and stage.status not in ("ok", "espera")
        ):
            self.next = action
            self.blocker = why or stage.summary


def build_pipeline(db: Database, store: MediaStore, project_id: str) -> PipelineView:
    ws = get_workspace(db, store, project_id)
    view = narrative_view(db, project_id)
    titles = {t.block_id: t for t in title_proposals(db, project_id)}
    plan = build_plan(db, store, project_id)
    board_all = prompts.prompts_board(db, project_id)  # uma vez só (P64): era calculado duas vezes seguidas
    board = {e.block_id: e for e in board_all.entries}
    styles = _approved_styles(board_all)
    proposals = prompt_proposals.list_proposals(db, project_id, status="pending")
    with db.read() as conn:
        from_reading = {
            r["prompt_proposal_id"]: r["reading_proposal_id"]
            for r in conn.execute(
                "SELECT prompt_proposal_id, reading_proposal_id FROM reading_prompt_proposals WHERE block_id IN "
                "(SELECT id FROM storyboard_blocks WHERE project_id = ?)",
                (project_id,),
            )
        }
    # Quadros das cenas (para o vídeo em Frames) não são o pacote nem o resultado da cena na Esteira.
    all_exports = list_flow_exports(db, project_id)
    exports = [x for x in all_exports if not x.frame]
    all_results = list_results(db, project_id)
    results = [r for r in all_results if not r.frame]
    # O pacote de vídeo fixa o quadro inicial APROVADO (04/10/2026): sem ele, a Esteira monta antes o pacote do quadro
    # (imagem; nada é gerado) e reaproveita o quadro que já estiver aprovado.
    frame_exports = [x for x in all_exports if x.frame == "inicio" and not x.superseded_by]
    frames_approved = {r.block_id for r in all_results if r.frame == "inicio" and r.status == "approved"}
    entries = {e.block_id: e for e in view.blocks}
    adapt = is_adaptation(db, project_id)
    aview = adaptation_view(db, store, project_id) if adapt else None
    asset_view = asset_prompts(db, store, project_id)
    asset_items = {i.key: i for i in asset_view.items}
    image_exports = list_asset_exports(db, store, project_id)
    image_results = list_asset_results(db, store, project_id)
    blocked = blocked_references(db, store, project_id)
    library = {e.id: e for e in library_view(db, store, project_id).entities}
    with db.read() as conn:
        decisions = load_appearance_decisions(conn, project_id)
        ptitles = production_titles(conn, project_id, {b.id: b.title for b in ws.blocks})
    authored = ws.project.origin_kind == "autoral"
    if authored:
        with db.read() as conn:
            origin = load_origin(conn, project_id)
    uses: dict[str, list[int]] = {}  # aparência → cenas que a usam (a decisão sobre a imagem vale para todas)
    for e in board.values():
        for m in e.cast:
            uses.setdefault(f"{m.entity_id}:{m.variant_id}" if m.variant_id else m.entity_id, []).append(
                e.position
            )
    scenes: list[SceneView] = []
    ready_for_set: list[str] = []
    partial: dict[str, dict] = {}

    for block in ws.blocks:
        entry = entries[block.id]
        track = _Track()
        stages, push = track.stages, track.push
        choices: list[SceneChoice] = []

        # 1. Leitura
        if entry.reading is not None:
            warn = [f"{o.field}: frame de {o.time} {o.mark}" for o in entry.other_shot_evidence]
            if entry.pending_proposals:
                warn.append("Há leitura nova desta cena aguardando decisão na História.")
            push(Stage(key="leitura", label="Leitura", status="ok",
                       summary=f"Aceita ({(entry.proposal_id or '')[:8]}, {entry.agent})", warnings=warn, area="historia"))  # fmt: skip
        elif authored:
            # Obra autoral: a cena vem do roteiro autoral aprovado (não há leitura). Daqui em diante valem os
            # mecanismos de hoje (plano da Esteira autoral).
            state = origin_state(origin, block.scene_key)
            push(Stage(key="leitura", label="Roteiro autoral", status=state.status, area="roteiro",  # type: ignore[arg-type]
                       summary=state.summary, details=state.details, warnings=state.warnings), None, state.why)  # fmt: skip
            if state.status != "ok":
                for key, label in (("titulo", "Título"), ("biblioteca", "Biblioteca"), ("prompt", "Prompt"),
                                   ("aprovacao", "Aprovação"), ("producao", "Produção")):  # fmt: skip
                    stages.append(Stage(key=key, label=label, status="espera", summary="Depende do roteiro autoral"))  # type: ignore[arg-type]
                scenes.append(SceneView(block_id=block.id, position=block.position, title=block.title,
                                        production_title=ptitles[block.id], start_us=block.source_start_us,
                                        end_us=block.source_end_us, stages=stages, blocker=track.blocker, next=None,
                                        production="sem_pacote"))  # fmt: skip
                continue
        else:
            waiting = entry.pending_proposals > 0
            push(
                Stage(
                    key="leitura", label="Leitura", status="bloqueado", area="historia",
                    summary="Leitura aguardando decisão na História" if waiting
                    else "Sem leitura aceita: a esteira não inventa a cena (leia pelo MCP ou por pacote)",
                ),
            )  # fmt: skip
            for key, label in (("titulo", "Título"), ("biblioteca", "Biblioteca"), ("prompt", "Prompt"),
                               ("aprovacao", "Aprovação"), ("producao", "Produção")):  # fmt: skip
                stages.append(Stage(key=key, label=label, status="espera", summary="Depende da leitura"))  # type: ignore[arg-type]
            scenes.append(SceneView(block_id=block.id, position=block.position, title=block.title,
                                    production_title=ptitles[block.id], start_us=block.source_start_us,
                                    end_us=block.source_end_us, stages=stages, blocker=track.blocker, next=None,
                                    production="sem_pacote"))  # fmt: skip
            continue

        # 2. Título
        title = titles.get(block.id)
        if title is not None:
            line = f"“{title.current}” → “{title.proposed}”"
            push(Stage(key="titulo", label="Título", status="pronto", summary="Título da leitura por aplicar",
                       details=[line], area="historia"),
                 NextAction(kind="aplicar_titulo", stage="titulo", label="Aplicar o título da leitura", summary=[line]))  # fmt: skip
        else:
            original = (
                [f"Título original (leitura): {block.title}"] if ptitles[block.id] != block.title else []
            )
            push(
                Stage(key="titulo", label="Título", status="ok", summary=ptitles[block.id], details=original)
            )

        # 3. Elenco (adaptação) ou Biblioteca (pela leitura)
        cast = board[block.id].cast if block.id in board else []
        cast_line = "Elenco: " + (
            ", ".join(f"{m.name} [{m.variant_name}]" if m.variant_name else m.name for m in cast) or "vazio"
        )
        if aview is not None:
            missing_roles, needs_apply = scene_adaptation(
                aview, entry.reading, block.id, {m.entity_id: m.variant_id for m in cast}
            )
            if missing_roles:
                push(Stage(key="elenco", label="Elenco da adaptação", status="escolha", area="esteira",
                           summary=f"{len(missing_roles)} papel(éis) sem decisão", details=[cast_line]),
                     None, "Elenco: decida os papéis " + ", ".join(f"“{m}”" for m in missing_roles)
                     + " (seção “Elenco da adaptação”)")  # fmt: skip
            elif needs_apply:
                wanted, _ = desired_cast(aview, entry.reading, block.id)
                lines = []
                for eid, vid in wanted.items():
                    e = library.get(eid)
                    look = next((v.name for v in e.variants if v.id == vid), None) if e and vid else None
                    lines.append(
                        f"“{e.name if e else eid}”" + (f" [{look}]" if look else " [aparência principal]")
                    )
                push(Stage(key="elenco", label="Elenco da adaptação", status="pronto", area="esteira",
                           summary="Decisões por aplicar à cena", details=lines),
                     NextAction(kind="aplicar_adaptacao", stage="elenco", label="Aplicar a adaptação à cena",
                                summary=["Elenco com a aparência mapeada: " + ", ".join(lines),
                                         "Nomes e locutores no texto passam a ser os da adaptação (a leitura não muda)"]))  # fmt: skip
            else:
                push(Stage(key="elenco", label="Elenco da adaptação", status="ok", summary="Elenco da adaptação aplicado",
                           details=[cast_line], area="esteira"))  # fmt: skip
            _images_stage(
                push, block, cast, asset_items, image_exports, library, decisions, choices, uses, blocked
            )
        scoped = restrict_to_blocks(plan.items, {block.id}) if aview is None else []
        pending_lines: list[str] = []
        decide = []
        for item in scoped:
            if item.action == "decide":
                decide.append(item)
            pending_lines += _plan_scope(item, block.id, block.position)
        missing = _missing_references(cast)
        if aview is not None:
            pass  # adaptação: o elenco vem das decisões por papel (acima), não da prévia da Biblioteca
        elif decide:
            for item in decide:
                options = [ChoiceOption(value=f"reuse:{s.entity_id}", label=f"Usar a ficha “{s.name}” ({round(s.score * 100)}% parecido)")
                           for s in item.suggestions]  # fmt: skip
                options += [ChoiceOption(value="create", label=f"Criar “{item.name}” como item novo (rascunho)"),
                            ChoiceOption(value="skip", label="Ignorar (não vai para a Biblioteca)")]  # fmt: skip
                choices.append(SceneChoice(
                    kind="biblioteca", key=item.key, label=f"{item.name} ({'objeto' if item.kind == 'prop' else 'personagem' if item.kind == 'character' else 'cenário'})",
                    question=f"A leitura cita “{item.name}”. É a mesma coisa que uma ficha existente?",
                    options=options, context=[*item.differences, *item.warnings],
                ))  # fmt: skip
            push(Stage(key="biblioteca", label="Biblioteca", status="escolha", area="historia",
                       summary=f"{len(decide)} escolha(s) antes de aplicar a prévia", details=[*pending_lines, cast_line],
                       warnings=missing),
                 NextAction(kind="aplicar_biblioteca", stage="biblioteca", label="Escolher e aplicar a prévia da Biblioteca",
                            summary=pending_lines, needs_choice=True),
                 f"Biblioteca: decidir {', '.join(f'“{i.name}”' for i in decide)}")  # fmt: skip
        elif pending_lines:
            push(Stage(key="biblioteca", label="Biblioteca", status="pronto", area="historia",
                       summary="Prévia da Biblioteca por aplicar", details=[*pending_lines, cast_line], warnings=missing),
                 NextAction(kind="aplicar_biblioteca", stage="biblioteca", label="Aplicar a prévia da Biblioteca",
                            summary=pending_lines))  # fmt: skip
        else:
            push(Stage(key="biblioteca", label="Biblioteca", status="ok", summary="Elenco vinculado", details=[cast_line],
                       warnings=[*missing, *(unapproved_items(cast) if authored else [])], area="biblioteca"))  # fmt: skip
        if aview is None:
            _images_stage(
                push, block, cast, asset_items, image_exports, library, decisions, choices, uses, blocked
            )

        # 4. Prompt
        bentry = board.get(block.id)
        prompt = bentry.prompt if bentry else None
        mine = [
            p
            for p in proposals
            if prompt is not None and p.prompt_id == prompt.id and p.superseded_by is None
        ]
        # Obra autoral: não há leitura (entry.proposal_id é None, e uma proposta que não veio de leitura também daria
        # None == None); nenhuma proposta é “pela leitura”, e as dela vão para as de outra origem.
        current_reading = [] if authored else [p for p in mine if from_reading.get(p.id) == entry.proposal_id]
        others = [p for p in mine if p.id not in {x.id for x in current_reading}]
        authored_pending = [p for p in others if p.agent == prompts.AUTHORED_AGENT] if authored else []
        p_warn: list[str] = []
        if prompt is not None:
            for fit in prompt.duration_fits:
                if fit.get("status") not in (None, "cabe"):
                    p_warn.append(fit["message"])
            if prompt.missing_essentials:
                p_warn.append(
                    "Essenciais sem imagem (vão só pelo texto): " + ", ".join(prompt.missing_essentials)
                )
            default = prompt.video_reference_default
            if default is not None and default.candidates:
                p_warn.append(
                    "Imagens do vídeo sem escolha: em Elementos vai só o Quadro A. Escolha padrão disponível (regra do "
                    "agente): " + ", ".join(c.entity_name for c in default.candidates) + "."
                )
        kinds = {b.kind for b in prompt.blockers} if prompt else set()
        needs_reading = prompt is not None and (
            bool(prompt.reading_notice) or bool(prompt.technical_markers) or not prompt.fields.action.strip()
        )
        gaps = script_gaps(prompt) if authored and prompt is not None else []
        if prompt is None and authored:
            push(Stage(key="prompt", label="Prompt", status="bloqueado", area="roteiro",
                       summary="Sem roteiro de produção: ele nasce da aprovação do roteiro autoral"))  # fmt: skip
        elif prompt is None:
            push(Stage(key="prompt", label="Prompt", status="pronto", summary="Sem prompt", area="prompts"),
                 NextAction(kind="propor_prompt", stage="prompt", label="Criar o prompt pela leitura",
                            summary=["Prompt novo com Ação e Falas da leitura e Identidade e Estilo das fichas"]))  # fmt: skip
        elif current_reading:
            p = current_reading[0]
            line = (
                "Aceitar "
                + ", ".join(FIELD_LABELS.get(f, f) for f in p.fields)
                + f" (proposta {p.id[:8]}, pela leitura)"
            )
            push(Stage(key="prompt", label="Prompt", status="pronto", summary="Proposta pela leitura por aceitar",
                       details=[line], warnings=p_warn, area="prompts"),
                 NextAction(kind="aceitar_proposta", stage="prompt", label="Aceitar a proposta pela leitura", summary=[line]))  # fmt: skip
        elif "dependencies" in kinds or (new_images := _new_images(prompt, cast)):
            changes = [f"{c.label}: {c.message}" for c in prompt.changes][:6]
            if "dependencies" not in kinds:
                changes = [f"Imagem nova aprovada, ainda fora do prompt: {n}" for n in new_images]
            push(Stage(key="prompt", label="Prompt", status="pronto", area="prompts",
                       summary=f"Revisão {prompt.revision} usa versões antigas", details=changes, warnings=p_warn),
                 NextAction(kind="atualizar_prompt", stage="prompt", label="Atualizar o prompt para as versões atuais",
                            summary=["Mantém o texto editado; passa a usar as versões atuais da cena e do elenco "
                                     "(Identidade e Estilo que vieram só das fichas seguem as fichas atuais)", *changes]))  # fmt: skip
        elif authored_pending:
            p = authored_pending[0]
            names = ", ".join(FIELD_LABELS.get(f, "Duração planejada" if f == "planned_duration_us" else f)
                              for f in p.fields)  # fmt: skip
            push(Stage(key="prompt", label="Prompt", status="bloqueado", area="prompts",
                       summary="Proposta pelo roteiro autoral por decidir (campo editado na direção)",
                       details=[f"Campos: {names} (proposta {p.id[:8]})",
                                "Compare e aceite ou descarte na página Prompts: nada foi sobrescrito."],
                       warnings=p_warn),
                 None, f"Prompt: decida na página Prompts a proposta pelo roteiro autoral ({names})")  # fmt: skip
        elif gaps:
            names = ", ".join(FIELD_LABELS[g] for g in gaps)
            push(Stage(key="prompt", label="Prompt", status="bloqueado", area="roteiro",
                       summary=f"{names} vazia(s) no roteiro autoral", warnings=p_warn),
                 None, f"Prompt: complete {names} da cena no Roteiro autoral (fonte da verdade, D-P3)")  # fmt: skip
        elif needs_reading and not authored:
            why = prompt.reading_notice or (
                "O texto tem notas da análise: " + ", ".join(prompt.technical_markers)
                if prompt.technical_markers
                else "Ação vazia"
            )
            stale = [
                p for p in others if from_reading.get(p.id) and from_reading.get(p.id) != entry.proposal_id
            ]
            summary = ["Proposta nova pela leitura atual (Ação, Falas, Identidade e Estilo)"]
            if stale:
                summary.append(f"Descartar {len(stale)} proposta(s) de leitura antiga desta cena")
            push(Stage(key="prompt", label="Prompt", status="pronto", summary="Texto não vem da leitura atual",
                       details=[why], warnings=p_warn, area="prompts"),
                 NextAction(kind="propor_prompt", stage="prompt", label="Propor o texto pela leitura atual", summary=summary))  # fmt: skip
        elif others:
            push(Stage(key="prompt", label="Prompt", status="bloqueado", area="prompts",
                       summary=f"{len(others)} proposta(s) de outra origem pendente(s): revise na página Prompts",
                       warnings=p_warn))  # fmt: skip
        else:
            if "field" in kinds:
                missing_fields = [
                    name
                    for name in ("identity", "style", "action", "camera")
                    if not getattr(prompt.fields, name).strip()
                ]
                for name in missing_fields:
                    if name == "style":
                        choices.append(_style_choice([(t, p) for t, p in styles if block.position not in p]))
                        continue
                    choices.append(SceneChoice(
                        kind="campo", key=name, label=FIELD_LABELS[name],
                        question=f"{FIELD_LABELS[name]} está vazio (campo de direção).",
                        context=(["Descreva pelo que os frames da cena mostram (enquadramento, movimento)."]
                                 if name == "camera" else []),
                    ))  # fmt: skip
            for d in prompt.reading_doubts:
                if d["decision"] is None:
                    choices.append(SceneChoice(
                        kind="duvida", key=d["key"], question=d["text"],
                        label="Dúvida da leitura" if d["label"] == "Dúvida da leitura" else f"Dúvida da leitura — {d['label']}",
                        options=[ChoiceOption(value="assumida", label="Assumir como está (fica registrado)"),
                                 ChoiceOption(value="resolvida", label="Resolvida no texto")],
                    ))  # fmt: skip
            div = prompt.duration_divergence
            if div is not None and div.get("decision") is None:
                choices.append(SceneChoice(
                    kind="duracao", key="duracao", label="Duração planejada × cena",
                    question=div.get("message", "Duração planejada diferente da cena."),
                    options=[ChoiceOption(value="usar_cena", label=f"Usar a duração da cena ({_s(div['scene_us'])})"),
                             ChoiceOption(value="adaptar", label="Manter e adaptar o ritmo"),
                             ChoiceOption(value="dividir", label="Manter e dividir no Estúdio")],
                ))  # fmt: skip
            prompt_choices = [c for c in choices if c.kind in ("campo", "duvida", "duracao")]
            if prompt_choices:
                push(Stage(key="prompt", label="Prompt", status="escolha", area="prompts",
                           summary=f"{len(prompt_choices)} decisão(ões) de direção antes de aprovar",
                           details=[f"Revisão {prompt.revision}"], warnings=p_warn),
                     NextAction(kind="decidir_prompt", stage="prompt", label="Decidir e gravar no prompt",
                                summary=[f"{c.label}" for c in prompt_choices], needs_choice=True),
                     "Prompt: " + ", ".join(c.label for c in prompt_choices))  # fmt: skip
            else:
                state = prompt.review.state.value
                push(Stage(key="prompt", label="Prompt", status="ok", area="prompts",
                           summary=f"Revisão {prompt.revision} ({'aprovada' if state == 'approved' else 'pronta para aprovar'})",
                           warnings=p_warn))  # fmt: skip
                ready_for_set.append(block.id)
        partial[block.id] = {
            "entry": entry, "block": block, "track": track, "choices": choices,
            "prompt": prompt,
        }  # fmt: skip

    # 5. Aprovação (uma revisão em conjunto para as cenas prontas: só itens pendentes)
    review = build_review_set(db, store, project_id, ready_for_set) if ready_for_set else None
    by_position: dict[int, list] = {}
    excluded: dict[int, str] = {}
    if review is not None:
        for item in review.items:
            for pos in item.blocks:
                by_position.setdefault(pos, []).append(item)
        for ex in review.excluded:
            tail = ex.label.rsplit(" ", 1)[-1]
            if tail.isdigit():
                excluded[int(tail)] = ex.reason

    for block in ws.blocks:
        if block.id not in partial:
            continue
        data = partial[block.id]
        track = data["track"]
        stages, push = track.stages, track.push
        prompt = data["prompt"]

        if block.id not in ready_for_set:
            push(Stage(key="aprovacao", label="Aprovação", status="espera", summary="Depende do prompt"))
        elif block.position in excluded and prompt.review.state.value != "approved":
            push(Stage(key="aprovacao", label="Aprovação", status="bloqueado", area="prompts",
                       summary=f"Prompt fora da aprovação: {excluded[block.position]}"))  # fmt: skip
        elif by_position.get(block.position):
            pending_items = by_position[block.position]
            lines = [
                f"{i.label} (revisão {i.revision})"
                + (
                    " — entra em uso provisório (revisão audiovisual não feita no conjunto)"
                    if i.provisional
                    else ""
                )
                for i in pending_items
            ]
            provisional = any(i.provisional for i in pending_items)
            if provisional:  # imagem gerada no conjunto: a regra do uso provisório pede uma nota
                data["choices"].append(SceneChoice(
                    kind="nota", key="uso_provisorio", label="Nota do uso provisório",
                    question="Há imagem gerada no conjunto: ela entra em uso provisório (a revisão audiovisual fica "
                             "pendente). Por que usar assim?",
                    context=[line for line in lines if "uso provisório" in line],
                ))  # fmt: skip
            push(Stage(key="aprovacao", label="Aprovação", status="pronto", area="prompts",
                       summary=f"{len(lines)} item(ns) sem aprovação na revisão atual", details=lines),
                 NextAction(kind="aprovar_conjunto", stage="aprovacao", label="Aprovar em conjunto (só o pendente)",
                            summary=lines, needs_choice=provisional))  # fmt: skip
        else:
            who = prompt.review.last_decision
            by = (
                f" por {who.actor_name} ({'agente' if who.actor_kind == 'agent' else 'usuário' if who.actor_kind == 'human' else 'tipo não registrado'})"
                if who
                else ""
            )
            push(Stage(key="aprovacao", label="Aprovação", status="ok",
                       summary=f"Tudo aprovado; prompt revisão {prompt.revision}{by}"))  # fmt: skip

        # 6. Produção
        production = "sem_pacote"
        package: PackageInfo | None = None
        approved = prompt is not None and prompt.review.state.value == "approved"
        for export in exports:
            if export.superseded_by:
                continue  # substituído: só vale o pacote mais novo
            item = next((i for i in export.items if i.block_id == block.id), None)
            if item is None:
                continue
            current = (
                approved
                and item.prompt_id == prompt.id
                and item.prompt_revision == prompt.revision
                and not item.stale_reason
            )
            production = "pacote_pronto" if current else "pacote_desatualizado"
            if current:
                fit = item.duration_fit or {}
                package = PackageInfo(
                    export_id=export.id, code=export.code, item_code=item.code, created_at=export.created_at,
                    model=(export.flow_model or {}).get("label"), mode=export.mode, reference_mode=item.reference_mode,
                    identity_gaps=item.identity_gaps, duration=fit.get("message"),
                )  # fmt: skip
            break
        mine = [r for r in results if r.block_id == block.id and not r.stale and r.status != "rejected"]
        done = next((r for r in mine if r.status == "approved"), None)
        if production == "pacote_pronto" and done is not None:
            # Validado só com a revisão audiovisual concluída; uso provisório (ou aprovação sem critérios) não é.
            concluded = done.stages is not None and done.stages.review.status == "aprovado"
            production = "video_validado" if concluded else "video_provisorio"
        elif production == "pacote_pronto" and any(r.status == "needs_review" for r in mine):
            production = "video_em_revisao"
        waiting = [
            c for c in (prompt.dependencies.cast if prompt is not None else [])
            if c.support is not None and c.support.decision == "preparar"
        ]  # fmt: skip
        if not approved or (stages[-1].status != "ok"):
            push(Stage(key="producao", label="Produção", status="espera", summary="Depende da aprovação"))
        # “preparar a imagem certa”: o vídeo desta cena espera a imagem (gerada fora do estúdio)
        elif waiting:
            why = (
                "Aguarda a imagem certa de "
                + ", ".join(f"“{c.entity_name}” na aparência “{c.variant_name}”" for c in waiting)
                + " (decisão: preparar a imagem certa); o vídeo desta cena espera"
            )
            push(Stage(key="producao", label="Produção", status="externo", area="producao", summary=why,
                       details=["Gere a imagem pelo pacote de imagens, importe e aprove: a esteira atualiza o prompt."]),
                 None, why + ": gere a imagem pelo pacote de imagens, importe e aprove")  # fmt: skip
        elif production in ("sem_pacote", "pacote_desatualizado") and block.id not in frames_approved:
            frame_pack = any(
                any(i.block_id == block.id and not i.stale_reason for i in x.items) for x in frame_exports
            )
            if not frame_pack:
                push(Stage(key="producao", label="Produção", status="pronto", area="producao",
                           summary="Falta o quadro inicial: o vídeo (Elementos) parte dele"),
                     NextAction(kind="exportar_quadro", stage="producao",
                                label="Montar o pacote do quadro inicial (imagem; nada é gerado)",
                                summary=[f"Quadro inicial da cena {_pad(block.position)} a partir do roteiro aprovado "
                                         f"(revisão {prompt.revision})"]))  # fmt: skip
            else:
                production = "aguarda_quadro"
                push(Stage(key="producao", label="Produção", status="externo", area="producao",
                           summary="Gere o quadro inicial no Flow e aprove na tela da cena",
                           details=["O pacote de vídeo fixa o quadro aprovado; ele é montado depois."]),
                     None, "Gere o quadro inicial (Fila do Flow) e aprove na tela da cena")  # fmt: skip
        elif production in ("sem_pacote", "pacote_desatualizado"):
            what = (
                "Pacote antigo desatualizado"
                if production == "pacote_desatualizado"
                else "Sem pacote para o Flow"
            )
            push(Stage(key="producao", label="Produção", status="pronto", summary=what, area="producao"),
                 NextAction(kind="exportar", stage="producao", label="Exportar o pacote para o Flow",
                            summary=[f"Item B{_pad(block.position)} com o texto da revisão {prompt.revision} aprovada; nada é gerado"]))  # fmt: skip
        elif production == "pacote_pronto":
            gaps = package.identity_gaps if package else []
            push(Stage(key="producao", label="Produção", status="externo", area="producao",
                       summary=f"Pacote pronto para gerar ({package.code}, {package.item_code}) — vídeo ainda não gerado",
                       details=[f"Referências: {package.reference_mode}", *( [package.duration] if package.duration else [])],
                       warnings=gaps),
                 None, "Gerar no Flow (fora do estúdio) e importar o vídeo na tela da cena")  # fmt: skip
        elif production == "video_em_revisao":
            review = next((r for r in mine if r.status == "needs_review"), None)
            tech = review.stages.technical if review is not None and review.stages else None
            push(Stage(key="producao", label="Produção", status="externo", area="producao",
                       summary="Vídeo importado aguardando a revisão audiovisual (na tela da cena)",
                       details=[f"Verificação técnica: {tech.status_label}", *tech.blocking, *tech.caveats] if tech else []),
                 None, "Revisar o vídeo importado na tela da cena")  # fmt: skip
        elif production == "video_provisorio":
            rv = done.stages.review if done is not None and done.stages else None
            pending = rv.pending if rv else []
            why = "Vídeo em uso provisório: revisão audiovisual não concluída" + (
                f" ({', '.join(pending)} não avaliados)" if pending else ""
            )
            push(Stage(key="producao", label="Produção", status="externo", area="producao",
                       summary=f"{why} — {rv.status_label}" if rv else why,
                       details=[*([f"Nota: {rv.note}"] if rv and rv.note else []),
                                *([f"Ressalvas: {'; '.join(rv.caveats)}"] if rv and rv.caveats else [])],
                       warnings=["Entra na montagem, mas não conta como vídeo validado."]),
                 None, why + ": conclua a revisão audiovisual na tela da cena")  # fmt: skip
        else:
            rv = done.stages.review if done is not None and done.stages else None
            push(Stage(key="producao", label="Produção", status="ok",
                       summary=f"Vídeo validado — {rv.status_label}" if rv else "Vídeo validado",
                       details=[f"Ressalvas: {'; '.join(rv.caveats)}"] if rv and rv.caveats else []))  # fmt: skip
        scenes.append(SceneView(
            block_id=block.id, position=block.position, title=block.title, production_title=ptitles[block.id],
            start_us=block.source_start_us,
            end_us=block.source_end_us, stages=stages, blocker=track.blocker, next=track.next, choices=data["choices"],
            production=production, package=package,
        ))  # fmt: skip
    scenes.sort(key=lambda s: s.position)
    last = exports[0] if exports else None
    counts = Counter(s.production for s in scenes)
    counts["com_acao"] = sum(1 for s in scenes if s.next is not None)
    return PipelineView(
        project_id=project_id,
        reading_version=plan.reading_version,
        scenes=scenes,
        export_defaults={
            "model": (last.flow_model or {}).get("key") if last else None,
            "mode": "adaptation" if adapt else (last.mode if last else "reconstruction"),
            "from_export": last.code if last else None,
        },
        counts=dict(counts),
        adaptation=adapt,
        image_packages=[
            {
                "id": x.id,
                "code": x.code,
                "created_at": x.created_at,
                "actor": x.actor,
                "superseded_by_code": x.superseded_by_code,
                "superseded_at": x.superseded_at,
                "items": [
                    {
                        "code": i.code,
                        "file_prefix": i.file_prefix,
                        "label": i.label,
                        "entity_id": i.entity_id,
                        "variant_id": i.variant_id,
                        "stale_reason": i.stale_reason,
                        "replaced_by": i.replaced_by,
                    }
                    for i in x.items
                ],
            }
            for x in image_exports
        ],
        appearance_decisions=_appearance_decisions(
            db, project_id, library, decisions, uses, board, exports, image_exports
        ),
        image_results=image_results,
    )


# ------------------------------------------------------------------------------------------------------------ execução


def run_pipeline(
    db: Database, store: MediaStore, project_id: str, data: PipelineRun, actor: str, actor_kind: str
) -> PipelineRunResult:
    if actor_kind not in ("human", "agent"):
        raise InvalidOperation("Tipo de ator inválido.", code="invalid_actor_kind")
    view = build_pipeline(db, store, project_id)
    by_id = {s.block_id: s for s in view.scenes}
    unknown = [b for b in data.block_ids if b not in by_id]
    if unknown:
        raise InvalidOperation("Cena inexistente neste projeto.", code="unknown_block", blocks=unknown)
    skipped: list[str] = []
    groups: dict[str, list[SceneView]] = {}
    for block_id in data.block_ids:
        scene = by_id[block_id]
        seen = data.expected.get(block_id)
        if scene.next is None:
            skipped.append(
                f"Cena {_pad(scene.position)}: nada a executar ({scene.blocker or 'tudo em dia'})."
            )
            continue
        if seen != scene.next.kind:
            skipped.append(
                f"Cena {_pad(scene.position)}: a próxima ação mudou depois do resumo ({seen} → {scene.next.kind}); "
                "veja de novo antes de executar."
            )
            continue
        given = [c for c in data.choices if c.block_id == block_id]
        if scene.next.needs_choice:
            wanted = {(c.kind, c.key) for c in scene.choices}
            if scene.next.kind in ("aplicar_biblioteca", "decidir_referencias"):
                kind = "biblioteca" if scene.next.kind == "aplicar_biblioteca" else "referencia"
                wanted = {w for w in wanted if w[0] == kind}
                have = {(c.kind, c.key) for c in given}
                if not wanted <= have:
                    skipped.append(f"Cena {_pad(scene.position)}: falta escolher " + ", ".join(
                        c.label for c in scene.choices if (c.kind, c.key) not in have and c.kind == kind))  # fmt: skip
                    continue
            elif not given:
                skipped.append(f"Cena {_pad(scene.position)}: nenhuma decisão enviada.")
                continue
        groups.setdefault(scene.next.kind, []).append(scene)

    if data.export_together and groups.get("exportar"):
        # Pacote único do trecho: as cenas marcadas que já têm pacote atual vão no mesmo pacote novo.
        trecho = [b for b in (data.trecho_ids or data.block_ids) if b in by_id]
        packed = [
            by_id[b]
            for b in trecho
            if by_id[b].production == "pacote_pronto" and by_id[b] not in groups["exportar"]
        ]
        groups["exportar"] += packed
        names = {f"Cena {_pad(s.position)}:" for s in packed}
        skipped = [m for m in skipped if not any(m.startswith(n) for n in names)]
    steps: list[StepResult] = []
    for kind in ORDER:
        scenes = groups.get(kind)
        if not scenes:
            continue
        positions = [s.position for s in scenes]
        try:
            steps.append(_execute(db, store, project_id, kind, scenes, data, view, actor, actor_kind))
        except DomainError as exc:
            steps.append(StepResult(kind=kind, scenes=positions, ok=False, message=str(exc)))
    done = sum(1 for s in steps if s.ok)
    who = "agente" if actor_kind == "agent" else "usuário"
    message = f"Esteira executada por {actor} ({who}): {done} de {len(steps)} passo(s) feito(s)" + (
        f"; {len(skipped)} cena(s) de fora." if skipped else "."
    )
    run_id = str(uuid.uuid4())
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO pipeline_runs (id, project_id, actor, actor_kind, request_json, result_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (run_id, project_id, actor, actor_kind, dumps(data.model_dump()),
             dumps({"steps": [s.model_dump() for s in steps], "skipped": skipped}), utc_now()),
        )  # fmt: skip
        record_history(
            conn, project_id, "pipeline_run", message, actor, subject_type="pipeline_run", subject_id=run_id,
            details={"actor_kind": actor_kind, "steps": [f"{s.kind}: {s.message}" for s in steps], "skipped": skipped,
                     "choices": [c.model_dump() for c in data.choices]},
        )  # fmt: skip
    return PipelineRunResult(run_id=run_id, steps=steps, skipped=skipped, message=message)


def _execute(
    db: Database, store: MediaStore, project_id: str, kind: str, scenes: list[SceneView], data: PipelineRun,
    view: PipelineView, actor: str, actor_kind: str,
) -> StepResult:  # fmt: skip
    positions = [s.position for s in scenes]
    ids = [s.block_id for s in scenes]
    board = {e.block_id: e for e in prompts.prompts_board(db, project_id).entries}
    if kind == "aplicar_adaptacao":
        out = apply_adaptation(db, store, project_id, ApplyIn(block_ids=ids), actor, actor_kind)
        return StepResult(
            kind=kind, scenes=positions, ok=True, message=out.message, details=out.links + out.unlinked
        )
    if kind == "decidir_referencias":
        details = []
        seen: set[str] = set()
        for c in data.choices:
            if c.kind != "referencia" or c.block_id not in ids or c.key in seen:
                continue
            seen.add(c.key)  # a mesma aparência em várias cenas: uma decisão só
            entity_id, _, variant_id = c.key.partition(":")
            decided = decide_appearance(
                db, project_id,
                AppearanceReferenceDecide(entity_id=entity_id, variant_id=variant_id, decision=c.value, note=c.note),
                actor, actor_kind,
            )  # fmt: skip
            label = next((ch.label for s in scenes for ch in s.choices if ch.key == c.key), c.key)
            details.append(
                f"{label}: {APPEARANCE_SHORT[decided.decision]}" + (f" — {c.note}" if c.note else "")
            )
        if not details:
            raise InvalidOperation("Nenhuma decisão sobre imagem enviada.", code="nothing_to_decide")
        return StepResult(kind=kind, scenes=positions, ok=True,
                          message=f"{len(details)} decisão(ões) sobre a imagem principal registrada(s) por {actor}; "
                                  "a consistência visual não é validada por isso.", details=details)  # fmt: skip
    if kind == "exportar_quadro":
        mode = data.export_mode or view.export_defaults.get("mode") or "reconstruction"
        export = create_flow_export(
            db, store, project_id,
            FlowExportCreate(media_kind="image", frame="inicio", block_ids=ids, mode=mode),
            actor, actor_kind,
        )  # fmt: skip
        return StepResult(
            kind=kind, scenes=positions, ok=True,
            message=f"Pacote do quadro inicial {export.code} montado ({len(export.items)} cena(s)). Gere no Flow e "
            "aprove na tela da cena. Nada foi gerado.",
            details=[f"{i.code} ({i.file_prefix}): quadro inicial" for i in export.items],
        )  # fmt: skip
    if kind == "exportar_imagens":
        assets = asset_prompts(db, store, project_id)
        ready = {i.key for i in assets.items if i.ready}
        wanted: list[str] = []
        for s in scenes:
            for key in s.next.items if s.next else []:
                if key in ready and key not in wanted:
                    wanted.append(key)
        if not wanted:
            raise InvalidOperation(
                "Nenhum prompt de imagem pronto para estas cenas.", code="nothing_to_export"
            )
        items = [next(i for i in assets.items if i.key == k) for k in wanted][:20]
        export = create_asset_export(
            db, store, project_id,
            AssetExportCreate(art_direction=assets.art_direction,
                              requirements=data.export_requirements.model_copy(update={"max_duration_s": None})
                              if data.export_requirements else None,
                              items=[AssetExportRequestItem(entity_id=i.entity_id, variant_id=i.variant_id) for i in items]),
            actor,
        )  # fmt: skip
        return StepResult(
            kind=kind, scenes=positions, ok=True,
            message=f"Pacote de imagens {export.code} exportado ({len(export.items)} prompt(s)); gere fora do estúdio e importe. Nada foi gerado.",
            details=[f"{i.code} ({i.file_prefix}): {i.label}" for i in export.items],
        )  # fmt: skip
    if kind == "aplicar_titulo":
        titles = {t.block_id: t for t in title_proposals(db, project_id)}
        out = apply_titles(
            db, project_id,
            TitlesApply(items=[TitleChoice(block_id=b, expected_revision=titles[b].block_revision, title=titles[b].proposed)
                               for b in ids if b in titles]),
            actor, actor_kind,
        )  # fmt: skip
        return StepResult(
            kind=kind,
            scenes=positions,
            ok=not out.failed,
            message=out.message,
            details=out.changed + out.failed,
        )
    if kind == "aplicar_biblioteca":
        plan = build_plan(db, store, project_id)
        if plan.reading_version != view.reading_version:
            raise InvalidOperation(
                "A leitura aceita mudou depois do resumo: veja a esteira de novo.", code="reading_changed"
            )
        picked = {c.key: c.value for c in data.choices if c.kind == "biblioteca" and c.block_id in ids}
        choices = []
        for item in restrict_to_blocks(plan.items, set(ids)):
            value = picked.get(item.key)
            if value is None:
                choices.append(PlanChoice(key=item.key, action=item.action, entity_id=item.entity_id))
            elif value.startswith("reuse:"):
                choices.append(PlanChoice(key=item.key, action="reuse", entity_id=value[6:]))
            else:
                choices.append(PlanChoice(key=item.key, action=value, entity_id=None))  # type: ignore[arg-type]
        out = apply_plan(db, store, project_id, LibraryApply(reading_version=plan.reading_version, choices=choices,
                                                              block_ids=ids), actor, actor_kind)  # fmt: skip
        return StepResult(kind=kind, scenes=positions, ok=not out.errors, message=out.message,
                          details=[*(f"criado: {x}" for x in out.created), *(f"reaproveitado: {x}" for x in out.reused),
                                   *(f"ignorado: {x}" for x in out.skipped), *out.errors])  # fmt: skip
    if kind == "atualizar_prompt":
        details = []
        for s in scenes:
            entry = board[s.block_id]
            p = entry.prompt
            prompts.refresh_prompt(
                db, p.id,
                PromptRefresh(
                    expected_revision=p.revision, expected_block_revision=entry.revision, mode="keep_fields",
                    entity_versions=[CastVersionRef(entity_id=c.entity_id, entity_revision=c.entity_revision,
                                                    variant_id=c.variant_id, variant_revision=c.variant_revision)
                                     for c in entry.cast],
                ),
                actor,
            )  # fmt: skip
            details.append(
                f"Cena {_pad(s.position)}: prompt passou a usar as versões atuais (texto mantido)."
            )
        return StepResult(
            kind=kind,
            scenes=positions,
            ok=True,
            message=f"{len(details)} prompt(s) atualizado(s).",
            details=details,
        )
    if kind == "propor_prompt":
        out = propose_from_reading(db, project_id, actor, ids)
        details = [
            f"Cena {_pad(i.position)}: " + (f"proposta {i.proposal_id[:8]} ({', '.join(i.fields)})" if i.proposal_id else (i.skipped or ""))
            + (f" — {'; '.join(i.warnings)}" if i.warnings else "")
            for i in out.items
        ]  # fmt: skip
        # Propostas pela leitura ANTERIOR desta cena: superadas pela leitura atual (ficam no histórico).
        current = {e.block_id: e.proposal_id for e in narrative_view(db, project_id).blocks}
        with db.read() as conn:
            old = [
                row
                for row in conn.execute(
                    "SELECT p.id, r.block_id FROM prompt_proposals p JOIN reading_prompt_proposals r "
                    "ON r.prompt_proposal_id = p.id WHERE p.status = 'pending' AND r.reading_proposal_id != ''"
                )
                if row["block_id"] in ids
            ]
            readings = {r["prompt_proposal_id"]: r["reading_proposal_id"] for r in conn.execute(
                "SELECT prompt_proposal_id, reading_proposal_id FROM reading_prompt_proposals")}  # fmt: skip
        for row in old:
            if readings.get(row["id"]) != current.get(row["block_id"]):
                prompt_proposals.discard_proposal(db, row["id"], actor)
                details.append(
                    f"Proposta {row['id'][:8]} (leitura anterior) descartada: superada pela leitura atual."
                )
        return StepResult(kind=kind, scenes=positions, ok=True, message=out.message, details=details)
    if kind == "aceitar_proposta":
        pending = prompt_proposals.list_proposals(db, project_id, status="pending")
        with db.read() as conn:
            readings = {r["prompt_proposal_id"]: r["reading_proposal_id"] for r in conn.execute(
                "SELECT prompt_proposal_id, reading_proposal_id FROM reading_prompt_proposals")}  # fmt: skip
        current = {e.block_id: e.proposal_id for e in narrative_view(db, project_id).blocks}
        details = []
        for s in scenes:
            p = board[s.block_id].prompt
            proposal = next(x for x in pending if x.prompt_id == p.id and x.superseded_by is None
                            and readings.get(x.id) == current.get(s.block_id))  # fmt: skip
            prompt_proposals.accept_proposal(
                db,
                proposal.id,
                ProposalAccept(expected_prompt_revision=p.revision, fields=list(proposal.fields)),
                actor,
            )
            details.append(
                f"Cena {_pad(s.position)}: proposta {proposal.id[:8]} aceita ({', '.join(FIELD_LABELS.get(f, f) for f in proposal.fields)})."
            )
        return StepResult(
            kind=kind,
            scenes=positions,
            ok=True,
            message=f"{len(details)} proposta(s) aceita(s).",
            details=details,
        )
    if kind == "decidir_prompt":
        details = []
        for s in scenes:
            entry = board[s.block_id]
            p = entry.prompt
            div = p.duration_divergence
            given = [
                c
                for c in data.choices
                if c.block_id == s.block_id and c.kind in ("campo", "duvida", "duracao")
            ]
            patch: dict = {}
            for c in given:
                if c.kind == "campo":
                    patch[c.key] = c.value
                elif c.kind == "duracao" and c.value == "usar_cena":
                    patch["planned_duration_us"] = s.end_us - s.start_us
            if patch:
                p = prompts.update_prompt(db, p.id, p.revision, PromptFieldsPatch(**patch), actor)
                details.append(f"Cena {_pad(s.position)}: " + ", ".join(
                    FIELD_LABELS.get(k, "Duração planejada" if k == "planned_duration_us" else k) for k in patch) + " gravado(s).")  # fmt: skip
            for c in given:
                if c.kind == "duvida":
                    prompts.decide_doubt(
                        db,
                        p.id,
                        DoubtDecision(doubt_key=c.key, decision=c.value, note=c.note),
                        actor,
                        actor_kind,
                    )  # type: ignore[arg-type]
                    details.append(
                        f"Cena {_pad(s.position)}: dúvida “{c.key.split(':')[0]}” {c.value}"
                        + (f" — {c.note.rstrip('.')}" if c.note else "")
                        + "."
                    )
                elif c.kind == "duracao" and c.value in ("adaptar", "dividir"):
                    prompts.decide_duration(db, p.id, DurationDecision(strategy=c.value, expected_planned_us=div["planned_us"],
                                                                       expected_scene_us=div["scene_us"], note=c.note), actor, actor_kind)  # type: ignore[arg-type]  # fmt: skip
                    details.append(f"Cena {_pad(s.position)}: duração — {c.value}.")
        return StepResult(
            kind=kind,
            scenes=positions,
            ok=True,
            message=f"Decisões gravadas em {len(scenes)} cena(s).",
            details=details,
        )
    if kind == "aprovar_conjunto":
        review = build_review_set(db, store, project_id, ids)
        if not review.items:
            return StepResult(
                kind=kind, scenes=positions, ok=True, message="Nada pendente: nenhuma aprovação repetida."
            )
        note = next(
            (c.value for c in data.choices if c.kind == "nota" and c.block_id in ids and c.value.strip()),
            None,
        )
        out = approve_review_set(
            db, store, project_id,
            ReviewSetApprove(block_ids=ids, items=[ReviewSetChoice(subject_type=i.subject_type, subject_id=i.subject_id,
                                                                    revision=i.revision) for i in review.items],
                             note=note),
            actor, actor_kind,
        )  # fmt: skip
        return StepResult(
            kind=kind,
            scenes=positions,
            ok=not out.failed,
            message=out.message,
            details=out.approved + out.failed,
        )
    if kind == "exportar":
        model = data.export_model or view.export_defaults.get("model")
        mode = data.export_mode or view.export_defaults.get("mode") or "reconstruction"
        # Pacote único do trecho: a cena que espera a imagem certa (decisão “preparar”) vai como “fora do pacote”, com o
        # motivo — a decisão fica registrada no pacote em vez de a cena sumir dele.
        waiting = [
            s.block_id
            for s in view.scenes
            if data.export_together
            and s.block_id in (data.trecho_ids or [])
            and s.block_id not in ids
            and any(
                st.key == "producao" and st.summary.startswith("Aguarda a imagem certa") for st in s.stages
            )
        ]
        export = create_flow_export(
            db,
            store,
            project_id,
            FlowExportCreate(
                media_kind="video",
                block_ids=[*ids, *waiting],
                model=model,
                mode=mode,
                requirements=data.export_requirements,
            ),
            actor,
            actor_kind,
        )
        details = [
            f"{i.code}: texto da revisão {i.prompt_revision} · referências {i.reference_mode}"
            + (f" · {len(i.identity_gaps)} só pelo texto" if i.identity_gaps else "")
            for i in export.items
        ] + [
            f"De fora: cena {_pad(s.block_position)} — {s.reason}"
            for s in export.skipped
            if s.block_id in ids or s.block_id in waiting
        ]
        return StepResult(kind=kind, scenes=positions, ok=bool(export.items),
                          message=f"Pacote {export.code} exportado ({len(export.items)} item(ns)); nada foi gerado.",
                          details=details)  # fmt: skip
    raise InvalidOperation(f"Ação desconhecida: {kind}.", code="unknown_action")


def pipeline_runs(db: Database, project_id: str, limit: int = 20) -> list[dict]:
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM pipeline_runs WHERE project_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (project_id, limit),
        ).fetchall()
    return [
        {"id": r["id"], "actor": r["actor"], "actor_kind": r["actor_kind"], "created_at": r["created_at"],
         **json.loads(r["result_json"])}
        for r in rows
    ]  # fmt: skip
