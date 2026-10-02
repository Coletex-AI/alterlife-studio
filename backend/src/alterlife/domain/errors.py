"""Erros de domínio com código estável e mensagem em português para a interface."""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """Erro previsto pelas regras do estúdio. `code` é estável; `message` é para o usuário."""

    code = "domain_error"
    http_status = 400

    def __init__(self, message: str, *, code: str | None = None, **details: Any) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, **self.details}


class NotFound(DomainError):
    code = "not_found"
    http_status = 404


class RevisionConflict(DomainError):
    """A revisão esperada não é a atual: nada foi gravado."""

    code = "revision_conflict"
    http_status = 409


class InvalidOperation(DomainError):
    """Dados ou operação incompatíveis com as regras (intervalo inválido, aprovação sem revisão...)."""

    code = "invalid_operation"
    http_status = 422


class ImportRejected(DomainError):
    """O pacote foi recusado antes de qualquer gravação."""

    code = "import_rejected"
    http_status = 422


class ToolUnavailable(DomainError):
    """Ferramenta local ausente ou inutilizável. É um resultado legítimo, nunca um sucesso fictício."""

    code = "tool_unavailable"
    http_status = 503


class ToolFailed(DomainError):
    """A ferramenta local rodou e falhou; o erro dela é mostrado, nada é registrado como sucesso."""

    code = "tool_failed"
    http_status = 502


class PayloadTooLarge(DomainError):
    """O arquivo enviado passa do limite configurado; nada foi gravado."""

    code = "body_too_large"
    http_status = 413


class Unauthorized(DomainError):
    """Pedido da extensão sem vínculo válido (token ausente, revogado ou de outra origem). Nada foi feito."""

    code = "unauthorized"
    http_status = 401
