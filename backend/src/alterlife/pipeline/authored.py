"""Trilha da Esteira para a obra autoral (``origin_kind = "autoral"``): a cena vem do roteiro autoral APROVADO, não de
uma leitura. Só lê: não grava, não renova e não aprova nada.

Regras (plano da Esteira autoral, rev. 2; contrato EA1):
- vale a revisão aprovada; uma revisão proposta depois dela é aviso até ser aprovada;
- a classificação das fontes vem da vista do roteiro (``approved_changes`` / ``approved_approval_updates``), a mesma
  que a página Roteiro mostra: a Esteira não reclassifica;
- fonte alterada trava só as cenas que citam o item ou a aparência; as outras seguem, com aviso;
- aprovação atualizada é aviso;
- Ação e Câmera vêm do roteiro autoral (D-P3): vazias, a cena volta ao Roteiro, sem pergunta de direção na Esteira.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from ..authored.script import script_view_in
from ..domain.authored import AuthoredScriptRevision, AuthoredSourceChange, PlannedScene

SCRIPT_FIELDS = ("action", "camera")  # vêm do roteiro autoral; Identidade e Estilo vêm das fichas


@dataclass(frozen=True)
class AuthoredOrigin:
    approved: AuthoredScriptRevision | None
    altered: list[AuthoredSourceChange]  # fontes alteradas da revisão aprovada
    updated: list[AuthoredSourceChange]  # aprovações atualizadas da revisão aprovada (aviso)
    proposed: int | None = None  # revisão proposta depois da aprovada, aguardando decisão
    proposed_ok: bool = False  # a proposta foi escrita sobre as fontes de agora (sem fonte alterada)

    def scene(self, key: str | None) -> PlannedScene | None:
        if self.approved is None or key is None:
            return None
        return next((s for s in self.approved.scenes if s.key == key), None)


@dataclass(frozen=True)
class OriginState:
    status: str  # "ok" | "bloqueado"
    summary: str
    details: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    why: str | None = None


def load_origin(conn: sqlite3.Connection, project_id: str) -> AuthoredOrigin:
    view = script_view_in(conn, project_id)
    current = view.current
    proposed = current.revision if current is not None and current.status == "proposed" else None
    return AuthoredOrigin(
        view.approved,
        view.approved_changes,
        view.approved_approval_updates,
        proposed,
        proposed is not None and not view.needs_review,
    )


def _cited(scene: PlannedScene) -> set[str]:
    refs = [*scene.cast, *scene.props, *([scene.setting] if scene.setting else [])]
    return {r.entity_id for r in refs} | {r.variant_id for r in refs if r.variant_id}


def origin_state(origin: AuthoredOrigin, scene_key: str | None) -> OriginState:
    scene = origin.scene(scene_key)
    if scene is None or origin.approved is None:
        why = "Cena fora do roteiro autoral aprovado: confira o Roteiro autoral"
        return OriginState("bloqueado", why, why=why)
    rev = origin.approved.revision
    cited = _cited(scene)
    stop = [c for c in origin.altered if c.ref_id in cited]
    if stop:
        if any(c.kind == "retirado" for c in stop):
            how = (
                "Tire o item da cena ou escolha outro no Roteiro autoral (renovar com o mesmo texto não serve: o "
                "item saiu da Biblioteca)."
            )
        elif origin.proposed_ok:
            how = (
                f"Aprove no Roteiro autoral a revisão {origin.proposed} proposta (escrita sobre as fontes "
                "atuais), ou recuse e renove."
            )
        else:
            how = "Renove as fontes no Roteiro autoral (mesmo texto) e aprove, ou ajuste a cena."
        messages = [c.message for c in stop]
        return OriginState(
            "bloqueado",
            f"Fonte alterada desde a aprovação (rev. {rev}): veja o Roteiro autoral",
            details=[*messages, how],
            why="Roteiro autoral: " + " ".join(messages[:3]) + " " + how,
        )
    warnings = [f"Aprovação atualizada: {c.message}" for c in origin.updated if c.ref_id in cited]
    elsewhere = [c.label for c in origin.altered if c.ref_id not in cited]
    if elsewhere:
        warnings.append(
            "O roteiro autoral aprovado tem fonte alterada que esta cena não cita ("
            + ", ".join(elsewhere)
            + "); esta cena segue."
        )
    if origin.proposed is not None:
        warnings.append(
            f"Revisão {origin.proposed} proposta aguardando decisão no Roteiro autoral; a Esteira segue a rev. {rev}."
        )
    who = f", decidido por {origin.approved.decided_by}" if origin.approved.decided_by else ""
    return OriginState("ok", f"Roteiro autoral aprovado (rev. {rev}{who})", warnings=warnings)


def unapproved_items(cast) -> list[str]:
    """Itens da cena ainda sem aprovação: entram na aprovação em conjunto (a Esteira não aprova sozinha)."""
    out = []
    for m in cast:
        if getattr(m.entity_state, "value", m.entity_state) != "approved":
            out.append(f"{m.name}: cadastro ainda sem aprovação — vai na aprovação em conjunto.")
        if m.variant_id and getattr(m.variant_state, "value", m.variant_state) != "approved":
            out.append(
                f"{m.name} [{m.variant_name}]: aparência ainda sem aprovação — vai na aprovação em conjunto."
            )
    return out


def script_gaps(prompt) -> list[str]:
    """Campos do roteiro de produção que vêm do roteiro autoral e estão vazios."""
    return [name for name in SCRIPT_FIELDS if not getattr(prompt.fields, name).strip()]
