"""Configuracoes no SQLite, com o ambiente como base.

Precedencia: banco > ambiente > default. O banco vence porque a tela de
Ajustes precisa ser a fonte da verdade — uma variavel esquecida no perfil
sobrescrevendo a UI produziria o pior tipo de bug: mudar um valor na tela
e nada acontecer.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from vtower.config import Settings, gerar_token
from vtower.models import Setting

CHAVES = (
    "raiz_local",
    "rclone_remote",
    "rclone_prefixo",
    "concorrencia",
    "formato_preferido",
    "api_token",
)

CONCORRENCIA_MIN = 1
CONCORRENCIA_MAX = 32


class CampoDesconhecido(Exception):
    """Tentativa de gravar uma chave que nao existe."""


class ValorInvalido(Exception):
    """O valor nao serve para o campo."""


def _ler_cru(sessao: Session) -> dict[str, str]:
    return {s.chave: s.valor for s in sessao.scalars(select(Setting)).all()}


def carregar_settings(sessao: Session) -> Settings:
    base = Settings.from_env()
    guardado = _ler_cru(sessao)

    raiz = Path(guardado["raiz_local"]) if guardado.get("raiz_local") else base.raiz_local

    concorrencia = base.concorrencia
    if "concorrencia" in guardado:
        try:
            concorrencia = int(guardado["concorrencia"])
        except ValueError:
            # Banco editado a mao. O app nao pode quebrar por isso.
            concorrencia = base.concorrencia

    return dataclasses.replace(
        base,
        raiz_local=raiz,
        db_path=raiz / ".vtower" / "vtower.db",
        rclone_remote=guardado.get("rclone_remote", base.rclone_remote),
        rclone_prefixo=guardado.get("rclone_prefixo", base.rclone_prefixo),
        concorrencia=concorrencia,
        formato_preferido=guardado.get("formato_preferido", base.formato_preferido),
        api_token=guardado.get("api_token", base.api_token),
    )


def _validar(campo: str, valor: object) -> str:
    if campo == "concorrencia":
        try:
            n = int(valor)  # type: ignore[arg-type]
        except (TypeError, ValueError) as exc:
            raise ValorInvalido(f"concorrencia precisa ser um numero: {valor!r}") from exc
        if not CONCORRENCIA_MIN <= n <= CONCORRENCIA_MAX:
            raise ValorInvalido(
                f"concorrencia precisa ficar entre {CONCORRENCIA_MIN} e {CONCORRENCIA_MAX}: {n}"
            )
        return str(n)

    texto = str(valor)
    if campo == "raiz_local" and not texto.strip():
        raise ValorInvalido("raiz_local nao pode ficar vazia")
    return texto


def salvar_settings(sessao: Session, **campos) -> Settings:
    for campo, valor in campos.items():
        if campo not in CHAVES:
            raise CampoDesconhecido(f"campo desconhecido: {campo}")
        texto = _validar(campo, valor)

        linha = sessao.get(Setting, campo)
        if linha is None:
            sessao.add(Setting(chave=campo, valor=texto))
        else:
            linha.valor = texto

    sessao.flush()
    return carregar_settings(sessao)


def garantir_token(sessao: Session) -> str:
    """Cria o token na primeira execucao e o mantem estavel depois."""
    linha = sessao.get(Setting, "api_token")
    if linha is not None and linha.valor:
        return linha.valor

    token = gerar_token()
    salvar_settings(sessao, api_token=token)
    return token
