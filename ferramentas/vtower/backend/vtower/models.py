"""Esquema do catalogo."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from vtower.states import Estado, FailureKind


def _agora() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "project"
    __table_args__ = (UniqueConstraint("categoria", "nome", name="uq_project_categoria_nome"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str]
    categoria: Mapped[str] = mapped_column(default="Sem categoria")
    plataforma: Mapped[str]
    origem_url: Mapped[str | None] = mapped_column(default=None)
    precisa_reautenticar: Mapped[bool] = mapped_column(default=False)
    #: Rotulo curto de qualidade. Vazio = herda o formato global de Settings.
    qualidade: Mapped[str] = mapped_column(default="")
    criado_em: Mapped[datetime] = mapped_column(default=_agora)

    modules: Mapped[list[Module]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Module.ordem",
    )


class Module(Base):
    __tablename__ = "module"
    __table_args__ = (UniqueConstraint("project_id", "ordem", name="uq_module_project_ordem"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"))
    ordem: Mapped[int]
    nome: Mapped[str]

    project: Mapped[Project] = relationship(back_populates="modules")
    items: Mapped[list[Item]] = relationship(
        back_populates="module",
        cascade="all, delete-orphan",
        order_by="Item.ordem",
    )


class Item(Base):
    __tablename__ = "item"
    __table_args__ = (
        UniqueConstraint("module_id", "source_url", name="uq_item_module_source_url"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("module.id", ondelete="CASCADE"))
    ordem: Mapped[int]
    titulo: Mapped[str]
    source_url: Mapped[str]
    duracao_s: Mapped[int | None] = mapped_column(default=None)

    estado: Mapped[Estado] = mapped_column(default=Estado.PENDING)
    failure_kind: Mapped[FailureKind | None] = mapped_column(default=None)
    failure_msg: Mapped[str | None] = mapped_column(default=None)
    tentativas: Mapped[int] = mapped_column(default=0)

    local_path: Mapped[str | None] = mapped_column(default=None)
    remote_path: Mapped[str | None] = mapped_column(default=None)
    bytes_local: Mapped[int | None] = mapped_column(default=None)
    bytes_remote: Mapped[int | None] = mapped_column(default=None)
    hash_local: Mapped[str | None] = mapped_column(default=None)

    removida_na_origem: Mapped[bool] = mapped_column(default=False)
    atualizado_em: Mapped[datetime] = mapped_column(default=_agora, onupdate=_agora)

    module: Mapped[Module] = relationship(back_populates="items")


class Job(Base):
    __tablename__ = "job"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("item.id", ondelete="CASCADE"))
    tipo: Mapped[str]  # 'download' | 'upload'
    estado: Mapped[str] = mapped_column(default="queued")
    progresso: Mapped[float] = mapped_column(default=0.0)
    velocidade_bps: Mapped[int | None] = mapped_column(default=None)
    eta_s: Mapped[int | None] = mapped_column(default=None)
    criado_em: Mapped[datetime] = mapped_column(default=_agora)
    atualizado_em: Mapped[datetime] = mapped_column(default=_agora, onupdate=_agora)


class Setting(Base):
    __tablename__ = "setting"

    chave: Mapped[str] = mapped_column(primary_key=True)
    valor: Mapped[str]
