"""Agregador “Para aprovar” sobre os registros que já existem. Só lê: nenhuma rota de decisão nova, nada gravado.

Fontes: Biblioteca pendente (mesmo sem ficha) e fichas de influencer em rascunho, sem duplicar as fontes que elas
apontam; decisões pelas rotas individuais existentes. Paradas da Esteira (checkpoint do histórico), Publicação e vagas da agenda, “Trocar a
pessoa”, Fila do Flow e fichas propostas do Laboratório (banco próprio, aberto só para leitura). Mais as decisões de
hoje, lidas do histórico, para a pessoa saber no que clicou.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from ..arquivo import archived_ids
from ..config import Settings
from ..domain.caixa import DECIDER_LABELS, DecidedToday, PendingAction, PendingDecisions, PendingItem
from ..domain.errors import DomainError
from ..domain.library import KIND_LABELS, EntityKind
from ..domain.models import SubjectType
from ..influencer import profiles
from ..influencer.swaps import sent_kind
from ..laboratory.service import obter_estatisticas
from ..library.candidates import provenance_line
from ..library.queries import LibraryData, image_available, load_library
from ..production.queue_sources import SOURCE_LABELS
from ..publicacao.service import BRASILIA
from ..routine import episode_state
from ..storage.database import Database
from ..storage.media import MediaStore
from .decisoes import decisoes

# Post nos últimos 30 dias (a janela da meta) sem leitura de números há este tanto de dias entra na caixa.
READING_DAYS = 3
GOAL_WINDOW = 30
OPEN_LABELS = {
    "esteira": "Esteira do episódio",
    "publicacao": "Publicação do projeto",
    "influencer": "Influencer · Trocar a pessoa",
    "fila": "Fila do Flow",
    "laboratorio": "Laboratório · Acervo",
    "biblioteca": "Biblioteca · Itens de teste",
    "personagens": "Personagens novos",
    "roteiro": "Roteiro",
    "prompts": "Prompts",
    "item_biblioteca": "Item da Biblioteca",
    "vozes": "Vozes",
    "estudio": "Estúdio",
}
SOURCE_ORDER = ("biblioteca", "influencer", "personagens_novos", "esteira", "publicacao", "agenda", "trocar_pessoa", "fila_flow", "laboratorio", "arquivo_teste", "roteiro",
                "cena", "prompt", "ficha_dramatica", "voz")  # fmt: skip
# Fonte da ficha → (tipo de decisão na Biblioteca, palavra do título).
SOURCE_SUBJECTS = {
    "identidade": ("library_entity", "Cadastro"),
    "aparencia": ("library_variant", "Aparência"),
    "imagem": ("library_reference", "Imagem"),
}
DECIDED_TODAY_LIMIT = 50


def _day(iso: str) -> date:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(BRASILIA).date()


def _when(day: date, hhmm: str) -> datetime:
    hour, minute = (int(part) for part in hhmm.split(":"))
    return datetime.combine(day, time(hour, minute), BRASILIA)


def _who(name: str | None, kind: str | None) -> str | None:
    if not name:
        return None
    return f"{name} ({'agente' if kind == 'agent' else 'pessoa'})" if kind in ("agent", "human") else name


class _Box:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.items: list[PendingItem] = []
        self.projects = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM projects")}
        self.episodes = {
            r["project_id"]: f"Ep. {r['episode']} · {r['series']}"
            for r in conn.execute("SELECT project_id, series, episode FROM publications")
        }

    def add(self, source: str, key: str, title: str, decider: str, open_: str, project_id: str | None = None,
            open_label: str | None = None, **extra) -> None:  # fmt: skip
        self.items.append(PendingItem(
            key=f"{source}:{key}", source=source, title=title, decider=decider, decider_label=DECIDER_LABELS[decider],
            open=open_, open_label=open_label or OPEN_LABELS[open_], project_id=project_id,
            project_name=self.projects.get(project_id) if project_id else None,
            episode=self.episodes.get(project_id) if project_id else None, **extra,
        ))  # fmt: skip


def _thumbnail(store: MediaStore, lib: LibraryData, reference_id: str | None) -> str | None:
    ref = lib.references.get(reference_id) if reference_id else None
    asset = lib.assets.get(ref["asset_id"]) if ref is not None else None
    if asset is None or image_available(store, asset).value != "available":
        return None
    return asset["id"]


def _influencer(box: _Box, conn: sqlite3.Connection, store: MediaStore) -> None:
    """Fichas de influencer em rascunho: primeiro as fontes ainda sem decisão (cadastro, aparência, imagens), depois
    a ficha, que espera por elas. Nomes claros e a revisão exata a decidir."""
    rows = conn.execute(
        "SELECT e.* FROM influencer_profiles p JOIN library_entities e ON e.id = p.entity_id AND e.deleted = 0 "
        "WHERE p.status = 'draft' AND p.revision = "
        "(SELECT MAX(revision) FROM influencer_profiles q WHERE q.entity_id = p.entity_id) ORDER BY p.created_at"
    ).fetchall()
    libraries: dict[str, LibraryData] = {}
    for entity in rows:
        pid, name = entity["project_id"], entity["name"]
        if pid not in libraries:
            libraries[pid] = load_library(conn, pid)
        lib = libraries[pid]
        view = profiles.view_in(conn, store, entity, lib)
        current = view.current
        available = profiles.available_sources(lib, entity)
        look = current.look
        roles = {v.reference_id: profiles.view_label(v.view) for v in look.views}
        if look.master_reference_id:
            roles[look.master_reference_id] = "imagem-mestra"
        common = {"since": current.created_at, "entity_id": entity["id"], "entity_name": name, "open_label": f"Ficha de {name}",
                  "requested_by": _who(current.author, current.author_kind)}  # fmt: skip
        waits: list[str] = []
        for recorded in current.sources:
            now = available.get((recorded.kind, recorded.ref_id))
            if now is None or now.state not in profiles.UNDECIDED:
                continue
            subject_type, word = SOURCE_SUBJECTS[recorded.kind]
            key = f"{entity['id']}:{recorded.kind}:{recorded.ref_id}"
            detail = now.label + (f" · {roles[recorded.ref_id]} da ficha" if recorded.ref_id in roles else "")
            box.add("influencer", key, f"{word} de {name}", "pessoa", "influencer", pid, detail=detail,
                    thumbnail_asset_id=_thumbnail(store, lib, recorded.ref_id) if recorded.kind == "imagem" else None,
                    action=PendingAction(kind="biblioteca", subject_type=subject_type, subject_id=recorded.ref_id,
                                         revision=now.revision), **common)  # fmt: skip
            waits.append(f"influencer:{key}")
        blockers = profiles.content_blockers(current)
        if view.changes:
            blockers.append(
                "As fontes mudaram depois desta revisão: abra a ficha e grave uma revisão nova. "
                + " ".join(c.message for c in view.changes[:4])
            )
        box.add("influencer", f"{entity['id']}:ficha", f"Ficha de {name}", "pessoa", "influencer", pid,
                detail=f"Ficha de influencer, revisão {current.revision}.", waits_for=waits, blockers=blockers,
                thumbnail_asset_id=_thumbnail(store, lib, look.master_reference_id),
                action=PendingAction(kind="ficha_influencer", subject_id=entity["id"], revision=current.revision),
                **common)  # fmt: skip

def _biblioteca(box: _Box, conn: sqlite3.Connection, store: MediaStore) -> None:
    """Inclui fontes pendentes mesmo sem ficha em rascunho; não duplica as fontes já listadas da ficha."""
    listed = {(i.action.subject_type, i.action.subject_id) for i in box.items if i.action}
    for pid in box.projects:
        lib = load_library(conn, pid)
        for subject, rows, word in (
            (SubjectType.LIBRARY_ENTITY, lib.entities, "Cadastro"),
            (SubjectType.LIBRARY_VARIANT, lib.variants, "Aparência"),
            (SubjectType.LIBRARY_REFERENCE, lib.references, "Imagem"),
        ):
            for row in rows.values():
                if (subject.value, row["id"]) in listed or lib.review(subject, row).state not in profiles.UNDECIDED:
                    continue
                entity = row if subject == SubjectType.LIBRARY_ENTITY else lib.entities[row["entity_id"]]
                detail = (row["identity_spec"] if subject == SubjectType.LIBRARY_ENTITY
                          else row["variant_spec"] if subject == SubjectType.LIBRARY_VARIANT else row["caption"])
                thumbnail = _thumbnail(store, lib, row["id"]) if subject == SubjectType.LIBRARY_REFERENCE else None
                blockers = ["O arquivo da imagem não está disponível."] if subject == SubjectType.LIBRARY_REFERENCE and not thumbnail else []
                box.add("biblioteca", f"{subject.value}:{row['id']}", f"{word} de {entity['name']}",
                        "pessoa", "biblioteca", pid, entity_id=entity["id"], entity_name=entity["name"],
                        detail=detail, since=row["created_at"], thumbnail_asset_id=thumbnail, blockers=blockers,
                        action=PendingAction(kind="biblioteca", subject_type=subject.value,
                                             subject_id=row["id"], revision=row["revision"]))



def _decided_today(
    conn: sqlite3.Connection, projects: dict[str, str], moment: datetime
) -> list[DecidedToday]:
    """Decisões gravadas hoje (Brasília), da mais nova para a mais antiga, com o nome claro do que foi decidido."""
    start = datetime.combine(moment.date(), time(0), BRASILIA).astimezone(UTC)
    rows = conn.execute(
        "SELECT * FROM history WHERE created_at >= ? AND (event_kind = 'decision_recorded' OR event_kind LIKE "
        "'%\\_decided' ESCAPE '\\') AND event_kind != 'agent_autonomy_decided' ORDER BY id DESC LIMIT ?",
        (start.isoformat(timespec="milliseconds").replace("+00:00", "Z"), DECIDED_TODAY_LIMIT),
    ).fetchall()
    out: list[DecidedToday] = []
    for row in rows:
        kind, subject = row["subject_type"], row["subject_id"]
        title, decision = row["summary"], None
        if row["event_kind"] == "decision_recorded":
            decision = json.loads(row["details_json"] or "{}").get("decision")
        entity = None
        if kind == "library_entity" or kind == "influencer_profile":
            entity = conn.execute("SELECT name FROM library_entities WHERE id = ?", (subject,)).fetchone()
        elif kind in ("library_reference", "library_variant"):
            table = "library_references" if kind == "library_reference" else "library_variants"
            entity = conn.execute(
                f"SELECT e.name FROM {table} x JOIN library_entities e ON e.id = x.entity_id WHERE x.id = ?",  # noqa: S608
                (subject,),
            ).fetchone()
        if kind == "influencer_profile":
            status = conn.execute(
                "SELECT status FROM influencer_profiles WHERE entity_id = ? AND revision = ?",
                (subject, row["subject_revision"]),
            ).fetchone()
            decision = status["status"] if status and status["status"] in ("approved", "rejected") else None
        if entity is not None:
            word = {"library_entity": "Cadastro", "library_reference": "Imagem", "library_variant": "Aparência",
                    "influencer_profile": "Ficha"}[kind]  # fmt: skip
            title = f"{word} de {entity['name']}"
        out.append(DecidedToday(
            at=row["created_at"], title=title, summary=row["summary"],
            decision=decision if decision in ("approved", "rejected", "revoked") else None, actor=row["actor"],
            project_id=row["project_id"], project_name=projects.get(row["project_id"]),
        ))  # fmt: skip
    return out


def _esteira(box: _Box, db: Database, store: MediaStore, conn: sqlite3.Connection, notes: list[str]) -> None:
    rows = conn.execute(
        "SELECT project_id, actor, created_at, details_json FROM history WHERE id IN "
        "(SELECT MAX(id) FROM history WHERE event_kind = ? GROUP BY project_id)",
        (episode_state.EVENT,),
    ).fetchall()
    for row in rows:
        state = json.loads(row["details_json"])["state"]
        try:
            waiting = episode_state.current_waiting(db, store, state)
        except DomainError as exc:
            notes.append(
                f"Esteira de {box.projects.get(row['project_id'], row['project_id'])}: {exc.message}"
            )
            continue
        if not waiting:
            continue
        gate = waiting.get("gate")
        title = (
            f"Esteira: {episode_state.GATES[gate]}"
            if gate
            else f"Esteira parada: {waiting.get('code', 'espera')}"
        )
        box.add("esteira", row["project_id"], title, "revisor", "esteira", row["project_id"],
                detail=waiting.get("message"), since=row["created_at"], requested_by=row["actor"])  # fmt: skip


def _publicacao(box: _Box, conn: sqlite3.Connection, moment: datetime) -> None:
    today = moment.date()
    for row in conn.execute("SELECT * FROM publications ORDER BY series COLLATE NOCASE, episode"):
        pid = row["project_id"]
        if row["status"] == "rascunho":
            box.add("publicacao", f"{pid}:pronto", "Ficha em rascunho: conferir e marcar pronta para postar", "pessoa",
                    "publicacao", pid, since=row["updated_at"], requested_by=_who(row["actor"], row["actor_kind"]),
                    detail="Gancho, legenda, tags, capa e o MP4. Marcar pronto é decisão humana.")  # fmt: skip
        if row["status"] != "postado":
            continue
        if not row["posted_url"]:
            box.add("publicacao", f"{pid}:url", "Post sem URL: completar o registro", "pessoa", "publicacao", pid,
                    since=row["posted_at"], detail="Postagem registrada sem o endereço do TikTok.")  # fmt: skip
        posted = _day(row["posted_at"])
        if posted <= today - timedelta(days=GOAL_WINDOW):
            continue
        last = conn.execute(
            "SELECT MAX(reading_date) FROM publication_readings WHERE project_id = ?", (pid,)
        ).fetchone()[0]
        base = date.fromisoformat(last) if last else posted
        if (today - base).days >= READING_DAYS:
            box.add("publicacao", f"{pid}:leitura", "Post sem leitura de números", "pessoa", "publicacao", pid,
                    since=last or row["posted_at"],
                    detail=(f"Última leitura em {base:%d/%m}." if last else "Nenhuma leitura desde o post.")
                    + f" Lance as views e os números do TikTok (leitura a cada {READING_DAYS} dias nos 30 dias da meta).")  # fmt: skip


def _agenda(box: _Box, conn: sqlite3.Connection, moment: datetime) -> None:
    today = moment.date()
    tomorrow = today + timedelta(days=1)
    rows = conn.execute(
        "SELECT s.*, p.status AS publication_status FROM publication_slots s "
        "JOIN publications p ON p.project_id = s.project_id "
        "WHERE p.status <> 'postado' AND s.state IN ('planejado', 'agendado') ORDER BY s.planned_date, s.planned_time"
    ).fetchall()
    for row in rows:
        pid, day = row["project_id"], date.fromisoformat(row["planned_date"])
        when = f"{day:%d/%m} às {row['planned_time']}"
        passed = _when(day, row["planned_time"]) <= moment
        if row["state"] == "agendado":
            if passed:
                box.add("agenda", f"{pid}:postado", f"Agendado para {when}: confirmar o post e colar a URL", "pessoa",
                        "publicacao", pid, since=row["scheduled_at"], requested_by=_who(row["scheduled_by"], "human"),
                        detail="Confira no TikTok se saiu e registre a URL e a data do post.")  # fmt: skip
            continue
        if day not in (today, tomorrow):
            continue
        if passed:
            detail = "A vaga passou sem ser agendada: replaneje ou registre o post."
        elif row["publication_status"] == "rascunho":
            detail = "A ficha ainda é rascunho: marque pronta e agende no TikTok Studio."
        else:
            detail = "Agende no TikTok Studio e marque “Agendei” na Publicação."
        label = "hoje" if day == today else "amanhã"
        box.add("agenda", f"{pid}:agendar", f"Vaga de {label}, {when}, ainda não agendada", "pessoa", "publicacao", pid,
                since=row["updated_at"], requested_by=_who(row["planned_by"], row["planned_kind"]), detail=detail)  # fmt: skip


def _trocas(box: _Box, conn: sqlite3.Connection) -> None:
    rows = conn.execute(
        "SELECT * FROM influencer_swaps WHERE state = 'awaiting_confirmation' OR (state = 'ready' AND review = 'candidate') "
        "ORDER BY created_at"
    ).fetchall()
    for row in rows:
        pid, author = row["project_id"], _who(row["author"], row["author_kind"])
        if row["state"] == "ready":
            sent = row["confirmed_by"] and _who(row["confirmed_by"], sent_kind(conn, row))
            box.add("trocar_pessoa", f"{row['id']}:conferir", "Trocar a pessoa: conferir o resultado (candidato)",
                    "pessoa", "influencer", pid, since=row["updated_at"], requested_by=author,
                    detail="Rosto, cabelo, corpo, roupa e traço-marca em todos os quadros; aprovar ou refazer é humano."
                    + (f" Enviado por {sent}." if sent else ""))  # fmt: skip
        elif row["engine"] == "genjutsu":
            box.add("trocar_pessoa", f"{row['id']}:confirmar",
                    f"Trocar a pessoa: confirmar gasto de USD {row['estimate_cents'] / 100:.2f} (Genjutsu)", "pessoa",
                    "influencer", pid, since=row["created_at"], requested_by=author,
                    detail="Motor pago: só a pessoa confirma, digitando o valor estimado.")  # fmt: skip
        elif row["engine"] == "flow_omni":
            box.add("trocar_pessoa", f"{row['id']}:confirmar",
                    f"Trocar a pessoa: confirmar {row['estimate_credits']} créditos (Flow Omni)", "pessoa",
                    "influencer", pid, since=row["created_at"], requested_by=author,
                    detail="Só a pessoa confirma; preço estimado por trecho, não confirmado.")  # fmt: skip
        else:
            box.add("trocar_pessoa", f"{row['id']}:enviar", "Trocar a pessoa: executar o simulado (sem custo)",
                    "pessoa_ou_agente", "influencer", pid, since=row["created_at"], requested_by=author,
                    detail="Simulado grátis: não é confirmação de gasto.")  # fmt: skip


def _fila(box: _Box, conn: sqlite3.Connection) -> None:
    for row in conn.execute(
        "SELECT * FROM asset_runs WHERE status IN ('ready', 'paused', 'turn', 'running') ORDER BY updated_at"
    ):
        pid, source = row["project_id"], SOURCE_LABELS[row["source"]]
        turn = json.loads(row["turn_json"] or "{}")
        if row["status"] in ("turn", "running"):
            if turn.get("human_wait"):
                box.add("fila_flow", row["id"], f"Fila do Flow ({source}) espera a pessoa", "pessoa", "fila", pid,
                        since=row["updated_at"], detail=turn["human_wait"],
                        requested_by=_who(turn.get("requested_by"), turn.get("requested_kind")))  # fmt: skip
            continue
        if row["status"] == "paused":
            title, detail = (
                f"Fila do Flow ({source}) pausada",
                row["pause_reason"] or "Pausada, sem motivo registrado.",
            )
        else:
            title, detail = (
                f"Fila do Flow ({source}) criada, não iniciada",
                "Iniciar exige a confirmação de gasto.",
            )
        box.add("fila_flow", row["id"], title, "revisor", "fila", pid, since=row["updated_at"], detail=detail,
                requested_by=_who(turn.get("requested_by"), turn.get("requested_kind")) or row["actor"])  # fmt: skip
    for row in conn.execute(
        "SELECT * FROM flow_runs WHERE status IN ('ready', 'paused') ORDER BY updated_at"
    ):
        paused = row["status"] == "paused"
        box.add("fila_flow", row["id"], "Fila de cenas antiga " + ("pausada" if paused else "criada, não iniciada"),
                "revisor", "fila", row["project_id"], since=row["updated_at"], requested_by=row["actor"],
                detail=(row["pause_reason"] if paused else None) or "Termine ou pare: ela impede criar outra fila no projeto.")  # fmt: skip


def _laboratorio(box: _Box, path: Path, notes: list[str]) -> None:
    if not path.is_file():
        notes.append("Laboratório: banco ainda não criado; nenhuma ficha a revisar.")
        return
    # Somente leitura: abrir a caixa não cria nem migra o banco do Laboratório.
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        conn.row_factory = sqlite3.Row
        stats = obter_estatisticas(conn)
    except sqlite3.Error:
        notes.append("Laboratório: não foi possível ler as fichas.")
        return
    finally:
        conn.close()
    if stats.ficha_proposta:
        box.add("laboratorio", "fichas", f"{stats.ficha_proposta} fichas do Laboratório propostas, não revisadas",
                "pessoa", "laboratorio", count=stats.ficha_proposta,
                detail=f"Fichas dramáticas propostas por estudo; {stats.ficha_revisada} já revisadas por humano.")  # fmt: skip


def _without_archived(conn: sqlite3.Connection, items: list[PendingItem]) -> list[PendingItem]:
    """T67: o que a pessoa arquivou não pede decisão (projeto, influencer, pedido de vídeo, rascunho de publicação)."""
    projects, people = archived_ids(conn, "projeto"), archived_ids(conn, "influencer")
    requests, drafts = archived_ids(conn, "pedido_video"), archived_ids(conn, "publicacao")

    def hidden(item: PendingItem) -> bool:
        if item.project_id in projects or item.entity_id in people:
            return True
        if item.source == "trocar_pessoa":
            return item.key.split(":")[1] in requests
        return item.source in ("publicacao", "agenda") and item.project_id in drafts

    return [item for item in items if not hidden(item)]


def pending(
    db: Database, store: MediaStore, settings: Settings, *, now: datetime | None = None
) -> PendingDecisions:
    moment = (now or datetime.now(BRASILIA)).astimezone(BRASILIA)
    notes: list[str] = []
    with db.read() as conn:
        box = _Box(conn)
        _influencer(box, conn, store)
        _biblioteca(box, conn, store)
        _esteira(box, db, store, conn, notes)
        _publicacao(box, conn, moment)
        _agenda(box, conn, moment)
        _trocas(box, conn)
        _fila(box, conn)
        decisoes(box, conn)
        for row in conn.execute(
            "SELECT a.*, e.name, e.project_id FROM library_test_archives a "
            "JOIN library_entities e ON e.id = a.entity_id WHERE a.state = 'pending' ORDER BY a.created_at, a.id"
        ):
            box.add("arquivo_teste", row["id"], f"Arquivar item de teste: {row['name']}", "pessoa", "biblioteca",
                    row["project_id"], since=row["created_at"], requested_by=row["requested_by"],
                    detail=row["reason"] + " Arquivar é reversível; nada será apagado.",
                    action=PendingAction(kind="arquivo_teste", subject_id=row["id"], revision=row["expected_revision"]))
        for row in conn.execute("SELECT * FROM library_candidates WHERE state = 'pending' ORDER BY created_at, id"):
            views = len(json.loads(row["views_json"]))
            box.add("personagens_novos", row["id"], f"{KIND_LABELS[EntityKind(row['kind'])]} novo: {row['name']}",
                    "pessoa", "personagens", row["suggested_project_id"], since=row["created_at"],
                    requested_by=_who(row["submitted_by"], row["submitted_kind"]),
                    detail=f"{provenance_line(row)}. {views} vistas, estilo {row['style']}. Confira ficha e vistas para aprovar ou recusar aqui; pedir variação continua em Personagens novos.")  # fmt: skip
        decided = _decided_today(conn, box.projects, moment)
        box.items = _without_archived(conn, box.items)
    _laboratorio(box, settings.laboratory_db_path, notes)
    order = {name: i for i, name in enumerate(SOURCE_ORDER)}
    # Sort estável: os itens de influencer mantêm a ordem em que entraram (fontes antes da ficha que espera por elas).
    items = sorted(
        box.items,
        key=lambda item: (order[item.source], "" if item.source == "influencer" else item.since or ""),
    )
    by_decider: dict[str, int] = {}
    for item in items:
        by_decider[item.decider] = by_decider.get(item.decider, 0) + 1
    return PendingDecisions(
        today=moment.date(), total=len(items), by_decider=by_decider, items=items, notes=notes,
        decided_today=decided,
    )  # fmt: skip
