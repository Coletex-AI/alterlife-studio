"""Prompts de IMAGEM para os itens da Biblioteca (personagem, aparência, cenário, objeto) e o pacote para gerar no Flow.

O texto sai da ficha aprovada (Quem é + aparência) e de uma direção de arte comum, gravada em cada pacote. Nada é
gerado pelo estúdio: o pacote vai para geração manual e as imagens voltam pela importação, ligadas ao item pelo
prefixo AL-<código>-R<nn>.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..production.returns import ResultStages, TaskRequirements
from .library import EntityKind

MAX_SUPPORT_IMAGES = 3

# Ficha de 3 painéis do influencer (T40): texto FIXO, sem paráfrase nem direção de arte. A imagem aprovada do
# personagem vai anexada; as costas e o corpo inteiro ajudam o motor a acertar roupa e silhueta.
AssetPreset = Literal["ficha_3_paineis"]
CHARACTER_SHEET_PROMPT = (
    "create a realistic character sheet of this person using 3 panels against a studio background: full-body front "
    "view with no head, full-body back view with the head visible, close-up shot of the face"
)


class SupportImage(BaseModel):
    """Imagem aprovada da Biblioteca que vai anexada ao pedido (rosto da mesma personagem, figura de um retrato…)."""

    reference_id: str
    reference_revision: int
    asset_id: str
    sha256: str
    entity_id: str
    entity_name: str
    variant_id: str | None = None
    variant_name: str | None = None
    role_label: str
    generated: bool = Field(
        description="Imagem gerada a partir de um pacote de referências (não um desenho provisório)."
    )
    file: str | None = None


class AssetPromptItem(BaseModel):
    """Uma imagem a gerar: o item todo (aparência principal) ou uma aparência (variante)."""

    key: str = Field(
        description="entity_id, ou entity_id:variant_id para uma aparência (entity_id:preset para um texto fixo)."
    )
    preset: AssetPreset | None = Field(default=None, description="Texto fixo (ex.: ficha de 3 painéis).")
    entity_id: str
    entity_name: str
    entity_kind: EntityKind
    entity_revision: int
    variant_id: str | None = None
    variant_name: str | None = None
    variant_revision: int | None = None
    label: str
    text: str = Field(
        description="Prompt de imagem em pt-BR, como vai no pacote (com as imagens de apoio sugeridas)."
    )
    support: list[SupportImage] = Field(default_factory=list, description="Imagens de apoio sugeridas.")
    generated_count: int = Field(description="Imagens geradas e aprovadas que este item já tem.")
    ready: bool
    blockers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(
        default_factory=list,
        description="Itens (chaves) que precisam de imagem gerada e aprovada antes deste (ex.: a aparência principal).",
    )
    conflicts: list[str] = Field(
        default_factory=list,
        description="Contradições da ficha que só a Biblioteca corrige (ex.: “Quem é” fixa uma idade que a aparência "
        "contradiz). Também estão em blockers.",
    )


class AssetSupportCandidate(BaseModel):
    reference_id: str
    entity_id: str
    entity_name: str
    variant_id: str | None = None
    variant_name: str | None = None
    caption: str
    asset_id: str
    generated: bool


class AssetPromptsView(BaseModel):
    project_id: str
    art_direction: str = Field(description="Direção de arte do último pacote (ou a padrão).")
    items: list[AssetPromptItem]
    candidates: list[AssetSupportCandidate] = Field(description="Imagens aprovadas que podem ir como apoio.")


class AssetExportRequestItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_id: str
    variant_id: str | None = None
    support_reference_ids: list[str] | None = Field(
        default=None,
        max_length=MAX_SUPPORT_IMAGES,
        description="Imagens de apoio, na ordem; vazio = a sugestão do estúdio.",
    )
    preset: AssetPreset | None = Field(
        default=None,
        description="ficha_3_paineis: texto fixo da ficha de 3 painéis, com UMA imagem aprovada do personagem como "
        "apoio (obrigatória). Sem preset: o prompt sai da ficha aprovada.",
    )


class AssetExportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    art_direction: str = Field(min_length=10, max_length=2000)
    items: list[AssetExportRequestItem] = Field(min_length=1, max_length=20)
    requirements: TaskRequirements | None = Field(
        default=None,
        description="Resolução exata exigida das imagens nesta tarefa, quando o executor a tem. Vazio = nada exigido.",
    )

    @field_validator("art_direction")
    @classmethod
    def _clean(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("requirements")
    @classmethod
    def _image_only(cls, value: TaskRequirements | None) -> TaskRequirements | None:
        if value is not None and value.max_duration_s is not None:
            raise ValueError("Duração máxima não se aplica a imagem.")
        return value


class AssetExportItem(BaseModel):
    code: str
    file_prefix: str
    entity_id: str
    entity_name: str
    entity_kind: EntityKind
    entity_revision: int
    variant_id: str | None = None
    variant_name: str | None = None
    variant_revision: int | None = None
    label: str
    text: str
    support: list[SupportImage]
    warnings: list[str] = Field(default_factory=list)
    preset: AssetPreset | None = None
    stale_reason: str | None = Field(
        default=None,
        description="Calculado ao ler: o prompt deste item mudou depois do pacote (não use este item para gerar).",
    )
    replaced_by: str | None = Field(
        default=None, description="Calculado ao ler: pacote mais novo que leva este item com o texto atual."
    )


class AssetExportView(BaseModel):
    id: str
    project_id: str
    code: str
    created_at: str
    actor: str
    art_direction: str
    items: list[AssetExportItem]
    package_sha256: str
    superseded_by: str | None = Field(default=None, description="Pacote que substituiu este (nada é apagado).")
    superseded_at: str | None = None
    superseded_by_code: str | None = None
    requirements: TaskRequirements | None = Field(default=None, description="Exigências gravadas no pacote.")
    note: str = "Pacote de imagens de referência para gerar fora do estúdio: nada foi gerado e nenhum crédito foi gasto."


class AssetImportResult(BaseModel):
    export_code: str
    item_code: str
    entity_id: str
    entity_name: str
    variant_id: str | None = None
    variant_name: str | None = None
    reference_id: str
    created: bool = Field(description="Falso quando a mesma imagem já estava ligada a este item.")
    model: str | None = Field(default=None, description="Modelo usado no Flow, como informado por quem gerou.")
    message: str
    result_id: str | None = Field(default=None, description="A tentativa registrada (asset_results).")
    link: str = Field(
        default="prefix", description="prefix (pelo nome do arquivo) ou manual (escolhido na importação)."
    )


class ImageResultView(BaseModel):
    """Uma tentativa de imagem gerada fora, ligada ao item/aparência do pacote e à revisão da ficha."""

    id: str
    project_id: str
    export_id: str
    export_code: str
    item_code: str
    label: str
    entity_id: str
    variant_id: str | None = None
    reference_id: str
    reference_revision: int | None = Field(
        description="Revisão atual da imagem na Biblioteca (None = saiu dela)."
    )
    asset_id: str
    attempt: int | None
    link: str
    actor: str
    created_at: str
    stages: ResultStages
